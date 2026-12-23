"""Pear image analysis: color measurements + exploratory dark-spot detection.

IMPORTANT: "dark spot" here only means "pixels noticeably darker than the
rest of this pear". Such pixels can be bruises, rot, natural speckles
(lenticels), shadows, stem, dirt, or camera noise. This module measures;
it does NOT decide whether a pear is spoiled.
"""
from dataclasses import dataclass, field

import cv2
import numpy as np

from color_utils import (
    ColorStats, color_stats, hsv_histograms, largest_saturated_region, rgb_histograms,
    rgb_to_hsv, validate_rgb_image,
)


@dataclass
class SpotSettings:
    """Tunable knobs. Defaults were chosen by eye on the sample images only;
    they must be re-checked on real ESP32-CAM photos."""
    darkness_ratio: float = 0.75   # spot if brightness < ratio x pear's median brightness
    max_hue_deg: float = 50.0      # ...and hue is brown/orange/yellow (not green)
    min_spot_area_pct: float = 0.05  # ignore regions smaller than this % of the pear
    edge_margin_pct: float = 8.0   # shrink pear mask to skip shadowed edges


@dataclass
class PearAnalysis:
    fruit_found: bool
    fruit_mask: np.ndarray | None
    fruit_area_pct: float                       # % of image covered by the pear
    stats: ColorStats | None                    # colors inside pear only
    hsv_hist: dict = field(default_factory=dict)
    rgb_hist: dict = field(default_factory=dict)
    spot_mask: np.ndarray | None = None
    spot_count: int = 0
    spot_area_pct: float = 0.0                  # % of pear area flagged as dark spots
    overlay: np.ndarray | None = None           # image with outline + spots drawn
    notes: list[str] = field(default_factory=list)


def detect_dark_spots(image_rgb: np.ndarray, fruit_mask: np.ndarray,
                      settings: SpotSettings = SpotSettings()) -> tuple[np.ndarray, int, float]:
    """Return (spot_mask, number_of_regions, spot_area_pct_of_fruit).

    Method: compare each pixel to the pear's own median brightness, so the
    rule adapts to the lighting of each photo instead of using one fixed
    brightness value.
    """
    hsv = rgb_to_hsv(image_rgb)
    hue_deg = hsv[:, :, 0].astype(np.float32) * 2
    value = hsv[:, :, 2].astype(np.float32)

    # Skip the outer rim of the fruit where the photo naturally gets darker
    k = max(3, int(np.sqrt(fruit_mask.sum() / 255) * settings.edge_margin_pct / 100) | 1)
    inner = cv2.erode(fruit_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    inside = inner > 0
    if not inside.any():
        return np.zeros_like(fruit_mask), 0, 0.0

    median_v = float(np.median(value[inside]))
    candidate = inside & (value < settings.darkness_ratio * median_v) & (hue_deg <= settings.max_hue_deg)
    candidate = candidate.astype(np.uint8) * 255
    candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

    # Keep only regions big enough to matter (drops tiny natural speckles)
    fruit_pixels = int(inside.sum())
    min_area = settings.min_spot_area_pct / 100 * fruit_pixels
    n, labels, stats, _ = cv2.connectedComponentsWithStats(candidate, connectivity=8)
    spot_mask = np.zeros_like(candidate)
    count = 0
    for i in range(1, n):  # label 0 is background
        if stats[i, cv2.CC_STAT_AREA] >= min_area:
            spot_mask[labels == i] = 255
            count += 1
    area_pct = float((spot_mask > 0).sum() / fruit_pixels * 100)
    return spot_mask, count, area_pct


def make_overlay(image_rgb: np.ndarray, fruit_mask: np.ndarray, spot_mask: np.ndarray) -> np.ndarray:
    """Draw the pear outline in cyan and flagged spots in magenta."""
    overlay = image_rgb.copy()
    overlay[spot_mask > 0] = (0.4 * overlay[spot_mask > 0] + 0.6 * np.array([255, 0, 255])).astype(np.uint8)
    contours, _ = cv2.findContours(fruit_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    thickness = max(2, min(image_rgb.shape[:2]) // 200)
    cv2.drawContours(overlay, contours, -1, (0, 255, 255), thickness)
    return overlay


def analyze_pear(image_rgb: np.ndarray, settings: SpotSettings = SpotSettings()) -> PearAnalysis:
    validate_rgb_image(image_rgb)
    # A large smoothing kernel removes the thin stem, which is brown and
    # would otherwise always be flagged as a "dark spot".
    mask = largest_saturated_region(image_rgb, smooth_fraction=0.08)
    if mask is None:
        return PearAnalysis(False, None, 0.0, None, notes=[
            "Could not separate the pear from the background. This method expects one pear "
            "on a plain, low-color (white/grey) background."
        ])

    spot_mask, count, area_pct = detect_dark_spots(image_rgb, mask, settings)
    notes = []
    fruit_area_pct = float((mask > 0).sum() / mask.size * 100)
    if fruit_area_pct > 90:
        notes.append("The detected pear covers almost the whole image; the background may not have been separated correctly.")

    return PearAnalysis(
        fruit_found=True,
        fruit_mask=mask,
        fruit_area_pct=fruit_area_pct,
        stats=color_stats(image_rgb, mask),
        hsv_hist=hsv_histograms(image_rgb, mask),
        rgb_hist=rgb_histograms(image_rgb, mask),
        spot_mask=spot_mask,
        spot_count=count,
        spot_area_pct=area_pct,
        overlay=make_overlay(image_rgb, mask, spot_mask),
        notes=notes,
    )
