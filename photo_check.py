"""Decides whether a pear photo is good enough to be judged."""
import cv2
import numpy as np

# A photo is only judged when the pear can really be measured. Otherwise shiny
# foil or a cropped pear gets measured instead, and the answer means nothing.
MAX_EDGE = 0.15          # share of one photo side that the pear may touch
MAX_BACKGROUND = 45.0    # brightness variation of the background (white paper: about 15)


def photo_problem(image_rgb: np.ndarray, fruit_mask: np.ndarray) -> str | None:
    """Why this photo should not be judged, or None when it is usable."""
    pear = fruit_mask > 0
    if max(pear[0].mean(), pear[-1].mean(), pear[:, 0].mean(), pear[:, -1].mean()) > MAX_EDGE:
        return "The whole pear must be visible. Move the camera back a little and keep it in the middle."
    if image_rgb.max(axis=2)[~pear].std() > MAX_BACKGROUND:
        return "The background is not plain. Put a white paper behind and under the pear."
    return None


def shrink(image: np.ndarray, longest: int = 1200) -> np.ndarray:
    """Large phone photos take many seconds to measure; this size is enough."""
    scale = longest / max(image.shape[:2])
    return image if scale >= 1 else cv2.resize(image, None, fx=scale, fy=scale,
                                               interpolation=cv2.INTER_AREA)
