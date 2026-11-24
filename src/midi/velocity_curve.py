"""5-noktalı ve 6-segment eğimli (slope) MIDI velocity eğrisi matematik modeli."""

from __future__ import annotations

from typing import Any

import numpy as np

LEVEL_NAMES: tuple[str, ...] = ("En Hafif", "Hafif", "Normal", "Ağır", "En Ağır")
DEFAULT_X_POINTS: list[int] = [15, 45, 75, 105, 127]
DEFAULT_Y_POINTS: list[int] = [15, 45, 75, 105, 127]

VELOCITY_PRESETS: dict[str, tuple[list[int], list[int], list[float]]] = {
    "linear": ([15, 45, 75, 105, 127], [15, 45, 75, 105, 127], [0.0] * 6),
    "soft": ([15, 42, 72, 102, 127], [28, 64, 92, 114, 127], [0.65, 0.55, 0.45, 0.35, 0.25, 0.0]),
    "hard": ([18, 48, 78, 108, 127], [10, 30, 58, 92, 127], [-0.65, -0.55, -0.45, -0.35, -0.25, 0.0]),
    "scurve": ([18, 46, 75, 104, 127], [12, 36, 75, 112, 127], [-0.75, -0.45, 0.55, 0.75, 0.40, 0.0]),
}


class VelocityCurveModel:
    """Saf Python/NumPy MIDI velocity eğrisi ve 128-elemanlı LUT hesaplayıcısı."""

    def __init__(self) -> None:
        self.x_points: list[int] = list(DEFAULT_X_POINTS)
        self.y_points: list[int] = list(DEFAULT_Y_POINTS)
        self.slopes: list[float] = [0.0] * 6
        self.lut: np.ndarray = np.arange(128, dtype=int)
        self.recompute_lut()

    def load_from_profile_dict(self, data: dict[str, Any]) -> None:
        x_raw = [int(data.get(k, d)) for k, d in zip(LEVEL_NAMES, DEFAULT_X_POINTS)]
        for i in range(5):
            low = 2 if i == 0 else (x_raw[i - 1] + 2)
            high = 127 - (4 - i) * 2
            x_raw[i] = int(np.clip(x_raw[i], low, high))
        self.x_points = x_raw

        y_raw = data.get("y_points", DEFAULT_Y_POINTS)
        if not isinstance(y_raw, list) or len(y_raw) != 5:
            y_raw = list(DEFAULT_Y_POINTS)
        self.y_points = [int(np.clip(v, 1, 127)) for v in y_raw]

        s_raw = data.get("slopes", [0.0] * 6)
        if not isinstance(s_raw, list) or len(s_raw) != 6:
            s_raw = [0.0] * 6
        self.slopes = [float(np.clip(v, -2.5, 2.5)) for v in s_raw]
        self.recompute_lut()

    def export_to_profile_dict(self, target_dict: dict[str, Any]) -> None:
        for i, name in enumerate(LEVEL_NAMES):
            target_dict[name] = int(self.x_points[i])
        target_dict["y_points"] = [int(y) for y in self.y_points]
        target_dict["slopes"] = [round(float(s), 3) for s in self.slopes]

    def set_node_x(self, level_name: str, new_x: int) -> bool:
        if level_name not in LEVEL_NAMES:
            return False
        idx = LEVEL_NAMES.index(level_name)
        low = 2 if idx == 0 else (self.x_points[idx - 1] + 2)
        high = 127 if idx == 4 else (self.x_points[idx + 1] - 2)
        self.x_points[idx] = int(np.clip(new_x, low, high))
        self.recompute_lut()
        return True

    def set_all_slopes(self, slope_val: float) -> None:
        s = float(np.clip(slope_val, -2.5, 2.5))
        self.slopes = [s] * 6
        self.recompute_lut()

    def apply_preset(self, preset_name: str) -> bool:
        preset = VELOCITY_PRESETS.get(preset_name)
        if preset is None:
            return False
        xs, ys, sl = preset
        self.x_points = list(xs)
        self.y_points = list(ys)
        self.slopes = list(sl)
        self.recompute_lut()
        return True

    def get_full_anchors(self) -> tuple[list[int], list[int]]:
        return [0] + list(self.x_points) + [127], [0] + list(self.y_points) + [127]

    @staticmethod
    def eval_segment(t: float, slope: float) -> float:
        t = float(np.clip(t, 0.0, 1.0))
        if t <= 0.0 or t >= 1.0:
            return t
        gamma = 2.0 ** (-float(np.clip(slope, -2.5, 2.5)))
        return float(t ** gamma)

    def recompute_lut(self) -> np.ndarray:
        xs, ys = self.get_full_anchors()
        lut = np.zeros(128, dtype=float)
        for seg_i in range(6):
            xa, xb = xs[seg_i], xs[seg_i + 1]
            ya, yb = ys[seg_i], ys[seg_i + 1]
            slope = self.slopes[seg_i]
            if xb <= xa:
                if 0 <= xa <= 127:
                    lut[xa] = yb
                continue
            for x in range(xa, xb + 1):
                t = (x - xa) / float(xb - xa)
                lut[x] = ya + (yb - ya) * self.eval_segment(t, slope)
        lut[0] = 0
        lut[1:] = np.clip(np.round(lut[1:]), 1, 127)
        self.lut = lut.astype(int)
        return self.lut

    def map_velocity(self, raw_velocity: int) -> int:
        idx = int(np.clip(raw_velocity, 0, 127))
        return int(self.lut[idx])
