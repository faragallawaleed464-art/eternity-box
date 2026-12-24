"""The pear AI: finds the pear in a photo, measures its skin, and says if it is fresh.

1. find_pear   outlines the pear on paper, on a table or on the box's foil.
2. measure     four numbers from the skin: green share, dull share, how strong
               the colour is, and how strong it is on the dullest part.
3. check_photo compares them with what was learned (pear_model.json). In the box
               it also looks for black patches, the clearest sign of rot there.

Two states: fresh or not fresh. A school demonstration, not a food-safety check.
"""
import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


def _components(mask: np.ndarray, side: int):
    k = max(3, int(side * 0.05) | 1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    k = max(3, int(side * 0.03) | 1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    return cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]


def _best(strength: np.ndarray, levels: tuple, edge_weight: float) -> np.ndarray | None:
    """The most pear-like region: compact, near the middle, away from the edges."""
    h, w = strength.shape
    otsu, _ = cv2.threshold(np.clip(strength * 2, 0, 255).astype(np.uint8), 0, 255, cv2.THRESH_OTSU)
    best, best_score = None, 1.0
    for level in sorted({otsu / 2, *levels}):
        for c in _components((strength > level).astype(np.uint8) * 255, min(h, w)):
            area = cv2.contourArea(c)
            if not 0.015 < area / (h * w) < 0.85:
                continue
            solidity = area / max(cv2.contourArea(cv2.convexHull(c)), 1)
            _, (a, b), _ = cv2.minAreaRect(c)
            if solidity < 0.85 or max(a, b) / max(min(a, b), 1) > 2.6:
                continue
            m = np.zeros((h, w), np.uint8)
            cv2.drawContours(m, [c], -1, 255, cv2.FILLED)
            on = m > 0
            edge = (on[0].sum() + on[-1].sum() + on[:, 0].sum() + on[:, -1].sum()) / cv2.arcLength(c, True)
            ring = (cv2.dilate(m, np.ones((15, 15), np.uint8)) > 0) & ~on
            contrast = strength[on].mean() - (strength[ring].mean() if ring.any() else 0)
            M = cv2.moments(c)
            off = np.hypot(M["m10"] / M["m00"] / w - .5, M["m01"] / M["m00"] / h - .5)
            score = (max(contrast, 0) * solidity ** 3 * (1 - min(edge * 2 * edge_weight, .95))
                     * (1 - off) * (area / (h * w)) ** .25)
            if score > best_score:
                best, best_score = m, score
    return best


def _yellow_in_the_box(small: np.ndarray, found: np.ndarray | None) -> np.ndarray | None:
    """Correct find_pear when it outlined a finger or one spot instead of the pear.

    Under the box's flash paper, foil and hands look blue or purple, so the
    large yellow region is the pear even when it runs out of the photo or part
    of it is washed out to white.
    """
    h, w = small.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (5, 5), 0).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    yellow = lab[..., 2] > 8
    if not 0.12 < yellow.mean() < 0.9 or np.median(lab[..., 2][~yellow]) > -6:
        return found                                    # not the box's blue light
    parts = _components(yellow.astype(np.uint8) * 255, min(h, w))
    if not parts:
        return found
    pear = np.zeros((h, w), np.uint8)
    cv2.drawContours(pear, [cv2.convexHull(max(parts, key=cv2.contourArea))], -1, 255, cv2.FILLED)
    if found is None:
        return pear
    shared = cv2.countNonZero(cv2.bitwise_and(pear, found))
    if shared > 0.6 * cv2.countNonZero(found) and shared > 0.55 * cv2.countNonZero(pear):
        return found                                    # they agree
    return pear


def find_pear(image_rgb: np.ndarray) -> np.ndarray | None:
    """Mask (255 = pear), or None.

    Colour strength (Lab chroma) separates a pear from white paper and from
    its own grey shadow. Several strengths are tried, and the most pear-like
    region wins: compact, away from the photo's edges, near the middle, and
    more colourful than its surroundings.
    """
    scale = min(1.0, 500 / max(image_rgb.shape[:2]))
    small = cv2.resize(image_rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (5, 5), 0).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    light, chroma, yellow = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2]), lab[..., 2]
    found = _best(chroma, (12, 18, 25, 32, 40, 48), 1.0)
    if found is None:           # pale pear in bluish light, as on the box's foil
        found = _best(yellow - np.percentile(yellow, 10), (10, 15, 20, 26, 32), 0.75)
    if found is None:           # black or mouldy pear on a light background
        rim = np.concatenate([light[0], light[-1], light[:, 0], light[:, -1]])
        if np.median(rim) > 60:
            found = _best(np.median(rim) - light, (15, 25, 35, 45), 1.0)
    found = _yellow_in_the_box(small, found)
    if found is None:
        return None
    return cv2.resize(found, (image_rgb.shape[1], image_rgb.shape[0]), interpolation=cv2.INTER_NEAREST)


def _true_colours(image_rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The box's foil is grey, so when it looks blue the light is blue: undo that.

    Without this a yellow pear under the flash is measured as a green one.
    Photos on paper or on a table are left as they are.
    """
    h, w = mask.shape
    k = max(3, int(min(h, w) * 0.05) | 1)
    around = cv2.dilate(mask, np.ones((k, k), np.uint8)) == 0
    level = image_rgb.max(axis=2)
    around &= (level > 40) & (level < 245)
    if around.mean() < 0.03:
        return image_rgb
    r, g, b = np.median(image_rgb[around], axis=0).astype(float)
    if b < 1.12 * r or b < 1.04 * g:
        return image_rgb
    grey = (r + g + b) / 3
    gain = np.clip(grey / np.array([r, g, b]), 0.6, 1.5)
    return np.clip(image_rgb * gain, 0, 255).astype(np.uint8)


def _whole_pear(image_rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Add the brown, faded parts that find_pear leaves out of a two-coloured pear.

    Keeps the first outline when the larger one is not pear-shaped, which
    happens when it runs into a hand or a wooden table.
    """
    lab = cv2.cvtColor(cv2.GaussianBlur(image_rgb, (5, 5), 0).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    colour = np.hypot(lab[..., 1], lab[..., 2])
    warm = lab[..., 2] > 4
    size = cv2.countNonZero(mask)
    best = mask
    for level in (26, 20, 15, 11):
        for c in _components((((colour > level) & warm) | (mask > 0)).astype(np.uint8) * 255, min(mask.shape)):
            m = np.zeros_like(mask)
            cv2.drawContours(m, [c], -1, 255, cv2.FILLED)
            area = cv2.countNonZero(m)
            if cv2.countNonZero(cv2.bitwise_and(m, mask)) < 0.8 * size:
                continue
            _, (a, b), _ = cv2.minAreaRect(c)
            solid = cv2.contourArea(c) / max(cv2.contourArea(cv2.convexHull(c)), 1)
            if (cv2.countNonZero(best) < area < min(4 * size, 0.85 * mask.size)
                    and solid > 0.9 and max(a, b) / max(min(a, b), 1) < 2.2):
                best = m
    return best


def measure(image_rgb: np.ndarray) -> np.ndarray | None:
    """Four numbers about the pear's skin, or None when no pear is found.

    green   share of green skin
    dull    share of dark skin that lost its colour
    colour  how strong the colour is in the middle of the range
    weakest how strong the colour is on the dullest fifth of the skin
    """
    scale = min(1.0, 600 / max(image_rgb.shape[:2]))
    if scale < 1:
        image_rgb = cv2.resize(image_rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    mask = find_pear(image_rgb)
    if mask is None:
        return None
    image_rgb = _true_colours(image_rgb, mask)
    mask = _whole_pear(image_rgb, mask)
    outline = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
    cv2.drawContours(mask, [cv2.convexHull(outline)], -1, 255, cv2.FILLED)   # brown patches at the rim count too
    k = max(3, int(np.sqrt((mask > 0).sum()) * 0.06) | 1)        # leave out the outline itself
    on = cv2.erode(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))) > 0
    if not on.any():
        return None
    lab = cv2.cvtColor(cv2.GaussianBlur(image_rgb, (5, 5), 0).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    light, a, b = (lab[..., i][on] for i in range(3))
    colour, hue = np.hypot(a, b), np.degrees(np.arctan2(b, a))
    relative = light / max(np.percentile(light, 85), 1)
    green = (relative >= 0.45) & (colour >= 12) & (hue >= 97)
    dull = (relative < 0.7) & (colour < 42)
    return np.array([green.mean(), dull.mean(), np.median(colour) / 100, np.percentile(colour, 20) / 100], float)


def black_patches(image_rgb: np.ndarray) -> float:
    """In a box photo: black skin compared with the pear's size. 0 for other photos.

    Only for the box, because on paper the pear's own black shadow looks the same.
    """
    scale = min(1.0, 600 / max(image_rgb.shape[:2]))
    if scale < 1:
        image_rgb = cv2.resize(image_rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    mask = find_pear(image_rgb)
    if mask is None:
        return 0.0
    fixed = _true_colours(image_rgb, mask)
    if fixed is image_rgb:                      # no blue light, so not the box
        return 0.0
    mask = _whole_pear(fixed, mask)
    outline = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
    pear = np.zeros_like(mask)
    cv2.drawContours(pear, [cv2.convexHull(outline)], -1, 255, cv2.FILLED)
    size = cv2.countNonZero(pear)

    def disc(share: float) -> np.ndarray:
        k = max(3, int(np.sqrt(size) * share) | 1)
        return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))

    lab = cv2.cvtColor(cv2.GaussianBlur(fixed, (5, 5), 0).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    light = lab[..., 0]
    black = light < 0.4 * np.percentile(light[pear > 0], 85)
    brownish = (lab[..., 2] > 1.5) & (lab[..., 1] > -1)           # the foil's own shadows are grey
    spots = (black & brownish & (cv2.dilate(pear, disc(0.5)) > 0)).astype(np.uint8)
    spots = cv2.morphologyEx(spots, cv2.MORPH_OPEN, disc(0.05))
    count, names = cv2.connectedComponents(spots)
    touching = np.unique(names[cv2.dilate(mask, np.ones((7, 7), np.uint8)) > 0])
    return float(np.isin(names, touching[touching > 0]).sum() / size)


@dataclass
class Answer:
    label: str | None = None        # None when no pear was found
    sure: bool = False
    chances: dict | None = None     # state -> share, adds up to 1
    problem: str | None = None


_model = json.loads(Path(__file__).with_name("pear_model.json").read_text(encoding="utf-8"))
BLACK_FROM = 0.05       # box photos: more black skin than this means not fresh


def check_photo(data: bytes) -> Answer:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        return Answer(problem="This file is not a photo.")
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    numbers = measure(image)
    if numbers is None:
        return Answer(problem="No pear was found in the photo.")
    x = (numbers - np.array(_model["mean"])) / np.array(_model["scale"])
    strength = np.array(_model["weights"]) @ x + np.array(_model["bias"])
    share = np.exp(strength - strength.max())
    share /= share.sum()
    rot = _model["states"].index("not fresh")
    black = black_patches(image)
    if black > 0:
        share[rot] = max(share[rot], 1 / (1 + np.exp(-(black - BLACK_FROM) / 0.015)))
        share[1 - rot] = 1 - share[rot]
    bad = float(share[rot])
    return Answer("not fresh" if bad >= 0.5 else "fresh", True, {"fresh": 1 - bad, "not fresh": bad})
