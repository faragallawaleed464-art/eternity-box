"""Shared color-measurement helpers used by both pear and hibiscus analysis.

Units used everywhere in this project (so numbers are easy to read):
    RGB  -> 0..255 per channel
    Hue  -> degrees 0..360   (OpenCV stores 0..179, we multiply by 2)
    Sat  -> percent 0..100   (OpenCV stores 0..255)
    Val  -> percent 0..100   (OpenCV stores 0..255; "brightness")
"""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class ColorStats:
    mean_rgb: tuple[float, float, float]
    std_rgb: tuple[float, float, float]
    mean_hue_deg: float       # circular mean (see circular_mean_hue)
    mean_saturation_pct: float
    mean_value_pct: float
    std_saturation_pct: float
    std_value_pct: float
    pixel_count: int


def validate_rgb_image(image: np.ndarray) -> None:
    """Raise ValueError if the input is not a usable RGB uint8 image."""
    if not isinstance(image, np.ndarray):
        raise ValueError("Image must be a numpy array")
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(f"Image must have shape (height, width, 3), got {image.shape}")
    if image.dtype != np.uint8:
        raise ValueError(f"Image must be uint8, got {image.dtype}")
    if image.shape[0] < 2 or image.shape[1] < 2:
        raise ValueError("Image is too small to analyse")


def rgb_to_hsv(image_rgb: np.ndarray) -> np.ndarray:
    """OpenCV HSV (H 0..179, S 0..255, V 0..255)."""
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)


def circular_mean_hue(hue_opencv: np.ndarray) -> float:
    """Average hue correctly, in degrees 0..360.

    Hue is an angle on a color wheel: red sits at BOTH 0° and 360°.
    A plain average of 350° and 10° gives 180° (cyan), which is wrong;
    the correct answer is 0° (red). So we average the angles as unit
    vectors (cos, sin) and convert back.
    """
    if hue_opencv.size == 0:
        return float("nan")
    radians = np.deg2rad(hue_opencv.astype(np.float64) * 2.0)
    angle = np.rad2deg(np.arctan2(np.sin(radians).mean(), np.cos(radians).mean()))
    return float(angle % 360.0)


def color_stats(image_rgb: np.ndarray, mask: np.ndarray | None = None) -> ColorStats:
    """Mean and spread of RGB and HSV, using only pixels where mask > 0."""
    validate_rgb_image(image_rgb)
    if mask is None:
        mask = np.full(image_rgb.shape[:2], 255, dtype=np.uint8)
    selected = mask > 0
    count = int(selected.sum())
    if count == 0:
        raise ValueError("Mask selects no pixels")

    rgb = image_rgb[selected].astype(np.float64)
    hsv = rgb_to_hsv(image_rgb)[selected].astype(np.float64)
    sat_pct = hsv[:, 1] / 255 * 100
    val_pct = hsv[:, 2] / 255 * 100

    return ColorStats(
        mean_rgb=tuple(float(x) for x in rgb.mean(axis=0)),
        std_rgb=tuple(float(x) for x in rgb.std(axis=0)),
        mean_hue_deg=circular_mean_hue(hsv[:, 0]),
        mean_saturation_pct=float(sat_pct.mean()),
        mean_value_pct=float(val_pct.mean()),
        std_saturation_pct=float(sat_pct.std()),
        std_value_pct=float(val_pct.std()),
        pixel_count=count,
    )


def hsv_histograms(image_rgb: np.ndarray, mask: np.ndarray | None = None,
                   hue_bins: int = 90, bins: int = 50) -> dict[str, np.ndarray]:
    """Color distribution: share of pixels (0..1) in each bin for H, S and V.

    Hue gets 90 bins (4 degrees each) because fruit hues sit in a narrow range.
    """
    hsv = rgb_to_hsv(image_rgb)
    m = None if mask is None else (mask > 0).astype(np.uint8)
    out = {}
    for name, channel, upper, n in (("hue", 0, 180, hue_bins), ("saturation", 1, 256, bins), ("value", 2, 256, bins)):
        hist = cv2.calcHist([hsv], [channel], m, [n], [0, upper]).ravel()
        total = hist.sum()
        out[name] = hist / total if total > 0 else hist
    return out


def rgb_histograms(image_rgb: np.ndarray, mask: np.ndarray | None = None, bins: int = 32) -> dict[str, np.ndarray]:
    """Share of pixels (0..1) in each bin for R, G and B."""
    m = None if mask is None else (mask > 0).astype(np.uint8)
    out = {}
    for i, name in enumerate(("red", "green", "blue")):
        hist = cv2.calcHist([image_rgb], [i], m, [bins], [0, 256]).ravel()
        total = hist.sum()
        out[name] = hist / total if total > 0 else hist
    return out


def largest_saturated_region(image_rgb: np.ndarray, min_fraction: float = 0.01,
                             smooth_fraction: float = 0.03) -> np.ndarray | None:
    """Find the main colorful object on a dull background.

    Steps:
      1. Take the saturation channel (how "colorful" each pixel is).
      2. Otsu's method picks a threshold automatically, splitting
         dull background from colorful object.
      3. Morphological opening/closing removes specks and fills small holes.
      4. Keep only the largest connected region and fill it in.

    smooth_fraction sets the cleaning kernel size as a share of the image's
    shorter side. A bigger value also removes thin attached parts (like a
    pear stem).

    Returns a mask (255 = object) or None if nothing big enough is found.
    Works for photos with a plain grey/white background; it is NOT a
    general-purpose object detector.
    """
    validate_rgb_image(image_rgb)
    sat = rgb_to_hsv(image_rgb)[:, :, 1]
    sat = cv2.GaussianBlur(sat, (5, 5), 0)
    _, mask = cv2.threshold(sat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Kernel size scales with the image so results don't depend on resolution.
    # Opening (erode then dilate) removes anything thinner than the kernel.
    # Closing (dilate then erode) fills small holes; we keep it small so it
    # does not bridge the object to nearby shadows.
    shorter_side = min(image_rgb.shape[:2])
    k_open = max(3, int(shorter_side * smooth_fraction) | 1)  # "| 1" makes it odd
    k_close = max(3, int(shorter_side * 0.03) | 1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_open, k_open)))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_close, k_close)))

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    biggest = max(contours, key=cv2.contourArea)
    if cv2.contourArea(biggest) < min_fraction * mask.size:
        return None
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, [biggest], -1, 255, thickness=cv2.FILLED)
    return filled


def dominant_colors(image_rgb: np.ndarray, mask: np.ndarray | None = None, k: int = 3,
                    max_pixels: int = 20000) -> list[dict]:
    """Group pixels into k color clusters with k-means.

    Returns a list sorted by share, e.g.
        [{"rgb": (120, 40, 140), "hex": "#78288c", "share_pct": 61.2, "hue_deg": ..., ...}, ...]
    A fixed random seed makes the result the same on every run.
    """
    validate_rgb_image(image_rgb)
    pixels = image_rgb.reshape(-1, 3) if mask is None else image_rgb[mask > 0]
    if len(pixels) == 0:
        raise ValueError("No pixels to cluster")
    k = max(1, min(k, len(np.unique(pixels, axis=0))))

    rng = np.random.default_rng(0)
    if len(pixels) > max_pixels:  # sample for speed; enough to find main colors
        pixels = pixels[rng.choice(len(pixels), max_pixels, replace=False)]

    cv2.setRNGSeed(0)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    _, labels, centers = cv2.kmeans(pixels.astype(np.float32), k, None, criteria, 5, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)

    result = []
    for center, count in zip(centers, counts):
        rgb = tuple(int(round(c)) for c in np.clip(center, 0, 255))
        h, s, v = rgb_to_hsv(np.array([[rgb]], dtype=np.uint8))[0, 0]
        result.append({
            "rgb": rgb,
            "hex": "#{:02x}{:02x}{:02x}".format(*rgb),
            "share_pct": float(count / counts.sum() * 100),
            "hue_deg": float(h) * 2, "saturation_pct": float(s) / 255 * 100, "value_pct": float(v) / 255 * 100,
        })
    return sorted(result, key=lambda c: c["share_pct"], reverse=True)
