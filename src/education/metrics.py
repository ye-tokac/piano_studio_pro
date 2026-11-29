"""Gerçek zamanlama (ms) ve dinamik (velocity) performans karnesi hesaplayıcısı."""

import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from src.utils.i18n import t


class PerformanceMetricsTracker:
    """Gerçek Zamanlama (ms) ve Dinamik (Velocity) Karnesi Hesaplayıcısı."""

    def __init__(self) -> None:
        self.timing_deltas_ms: List[float] = []
        self.vel_Target_pairs: List[Tuple[int, int]] = []
        self.correct_hits: int = 0
        self.wrong_hits: int = 0
        self.perfect_count: int = 0
        self.early_count: int = 0
        self.late_count: int = 0
        self.last_step_ready_clock: float = time.perf_counter()
        self.reset()

    def reset(self) -> None:
        self.timing_deltas_ms = []
        self.vel_Target_pairs = []
        self.correct_hits = 0
        self.wrong_hits = 0
        self.perfect_count = 0
        self.early_count = 0
        self.late_count = 0
        self.last_step_ready_clock = time.perf_counter()

    def mark_step_ready(self) -> None:
        self.last_step_ready_clock = time.perf_counter()

    def record_hit(
        self,
        is_correct: bool,
        user_vel: int,
        target_vel: int = 85,
        timing_delta_ms: Optional[float] = None,
    ) -> str:
        if not is_correct:
            self.wrong_hits += 1
            return t("report.wrong_note")

        self.correct_hits += 1
        target_vel = max(1, min(127, int(target_vel or 85)))
        user_vel = max(1, min(127, int(user_vel or 85)))
        self.vel_Target_pairs.append((user_vel, target_vel))

        if timing_delta_ms is None:
            react_ms = (time.perf_counter() - self.last_step_ready_clock) * 1000.0
            timing_delta_ms = float(np.clip(react_ms - 180.0, -250.0, 250.0))

        self.timing_deltas_ms.append(float(timing_delta_ms))
        abs_dt = abs(timing_delta_ms)
        if abs_dt <= 45.0:
            self.perfect_count += 1
            t_tag = t("report.on_time")
        elif timing_delta_ms < -45.0:
            self.early_count += 1
            t_tag = t("report.early_ms", ms=int(timing_delta_ms))
        else:
            self.late_count += 1
            t_tag = t("report.late_ms", ms=int(timing_delta_ms))

        vel_diff = user_vel - target_vel
        if abs(vel_diff) <= 14:
            v_tag = t("report.balanced_vel", u=user_vel, t=target_vel)
        elif vel_diff > 14:
            v_tag = t("report.hard_vel", diff=vel_diff)
        else:
            v_tag = t("report.soft_vel", diff=vel_diff)

        return f"{t_tag}  |  {v_tag}"

    def build_summary_dict(self) -> Dict[str, object]:
        total_attempts = self.correct_hits + self.wrong_hits
        note_acc = (
            (self.correct_hits / max(1, total_attempts)) * 100.0
            if total_attempts > 0
            else 100.0
        )

        if self.timing_deltas_ms:
            avg_abs_ms = float(np.mean(np.abs(self.timing_deltas_ms)))
            rhythm_score = float(np.clip(100.0 - (avg_abs_ms / 2.2), 0.0, 100.0))
        else:
            avg_abs_ms = 0.0
            rhythm_score = 100.0

        if self.vel_Target_pairs:
            avg_vel_err = float(
                np.mean([abs(u - t) for u, t in self.vel_Target_pairs])
            )
            dyn_score = float(np.clip(100.0 - (avg_vel_err * 1.4), 0.0, 100.0))
        else:
            avg_vel_err = 0.0
            dyn_score = 100.0

        overall = 0.50 * note_acc + 0.30 * rhythm_score + 0.20 * dyn_score
        if overall >= 94:
            grade = t("report.grade_s")
        elif overall >= 85:
            grade = t("report.grade_a")
        elif overall >= 72:
            grade = t("report.grade_b")
        elif overall >= 58:
            grade = t("report.grade_c")
        else:
            grade = t("report.grade_d")

        return {
            "total_attempts": total_attempts,
            "correct_hits": self.correct_hits,
            "wrong_hits": self.wrong_hits,
            "note_acc": note_acc,
            "avg_abs_ms": avg_abs_ms,
            "rhythm_score": rhythm_score,
            "perfect_count": self.perfect_count,
            "early_count": self.early_count,
            "late_count": self.late_count,
            "avg_vel_err": avg_vel_err,
            "dyn_score": dyn_score,
            "overall": overall,
            "grade": grade,
        }
