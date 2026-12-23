"""The same demonstration AI as the laptop website, without the training photos.

training_features.csv holds five numbers measured on each training photo. A new
photo gets the label of the closest training photo, or "not sure" when it is
unlike all of them. Not validated: a demonstration only.
"""
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from pear_analysis import analyze_pear
from photo_check import photo_problem, shrink

FEATURES = ["mean_hue_deg", "mean_saturation_pct", "mean_value_pct", "std_value_pct", "spot_area_pct"]

_table = pd.read_csv(Path(__file__).with_name("training_features.csv"))
_raw = _table[FEATURES].to_numpy(float)
_mean, _std = _raw.mean(axis=0), _raw.std(axis=0)
_std[_std == 0] = 1
_points = (_raw - _mean) / _std
_between = np.linalg.norm(_points[:, None] - _points[None], axis=2)
np.fill_diagonal(_between, np.inf)
LIMIT = float(_between.min(axis=1).max())    # farthest any training photo is from its neighbour


@dataclass
class Answer:
    label: str | None = None
    rejected: bool = False
    distance: float | None = None
    problem: str | None = None
    hard: bool = False            # cropped pear or busy background


def check_photo(data: bytes) -> Answer:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        return Answer(problem="This file is not a photo.")
    image = shrink(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    try:
        found = analyze_pear(image)
    except ValueError as e:
        return Answer(problem=f"The photo could not be checked: {e}")
    if not found.fruit_found:
        return Answer(problem="No pear could be separated from the background.")
    hard = photo_problem(image, found.fruit_mask) is not None
    s = found.stats
    x = np.array([s.mean_hue_deg, s.mean_saturation_pct, s.mean_value_pct, s.std_value_pct,
                  found.spot_area_pct], float)
    distances = np.linalg.norm(_points - (x - _mean) / _std, axis=1)
    i = int(distances.argmin())
    return Answer(str(_table["label"][i]), bool(distances[i] > LIMIT), float(distances[i]), hard=hard)
