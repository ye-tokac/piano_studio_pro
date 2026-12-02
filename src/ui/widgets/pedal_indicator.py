"""Pedal indicator widget with hold duration fill bar."""

from typing import Any, Optional

import numpy as np
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class PedalIndicatorWidget(QWidget):
    """Visual indicator with education feedback for Sustain, Sostenuto, and Soft pedals."""

    def __init__(self, title: str, short_title: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.base_title: str = title
        self.short_title: str = short_title or title
        self._compact: bool = False
        self._ui_scale: float = 1.0
        self.setMinimumSize(94, 28)
        self.active: bool = False
        self.level: float = 0.0
        self.edu_target: bool = False
        self.edu_guide: bool = False
        self.edu_correct: bool = False
        self.edu_wrong: bool = False
        self.hold_progress: float = 0.0
        self.extra_text: str = ""

    def setText(self, txt: str) -> None:
        self.base_title = txt
        self.update()

    def set_compact(self, compact: bool, scale: Optional[float] = None) -> None:
        """Toggle compact short-label mode and update scaled minimum dimensions."""
        self._compact = bool(compact)
        if scale is not None:
            self._ui_scale = max(0.75, float(scale))
        s = self._ui_scale
        if self._compact:
            self.setMinimumSize(max(46, int(round(56 * s))), max(24, int(round(28 * s))))
        else:
            self.setMinimumSize(max(78, int(round(94 * s))), max(24, int(round(28 * s))))
        self.update()

    def setStyleSheet(self, _s: str) -> None:
        return None

    def reset_edu(self) -> None:
        if not (
            self.edu_target or self.edu_guide or self.edu_correct
            or self.edu_wrong or self.hold_progress > 0.0 or self.extra_text
        ):
            return
        self.edu_target = False
        self.edu_guide = False
        self.edu_correct = False
        self.edu_wrong = False
        self.hold_progress = 0.0
        self.extra_text = ""
        self.update()

    def set_pedal_state(self, active: bool, level: Optional[float] = None) -> None:
        self.active = bool(active)
        if level is not None:
            self.level = float(np.clip(level, 0.0, 1.0))
        else:
            self.level = 1.0 if active else 0.0
        self.update()

    def set_edu_visual(
        self,
        target: bool = False,
        guide: bool = False,
        correct: bool = False,
        wrong: bool = False,
        progress: float = 0.0,
        extra_text: str = "",
    ) -> None:
        self.edu_target = bool(target)
        self.edu_guide = bool(guide)
        self.edu_correct = bool(correct)
        self.edu_wrong = bool(wrong)
        self.hold_progress = float(np.clip(progress, 0.0, 1.0))
        self.extra_text = str(extra_text)
        self.update()

    def _resolve_colors(self) -> tuple[QColor, QPen, QColor]:
        """Returns background, border, and text colors based on the current pedal and education state."""
        if self.edu_wrong:
            return QColor(239, 71, 111), QPen(QColor(255, 180, 195), 2.0), QColor(255, 255, 255)
        if self.edu_correct and self.active:
            return QColor(6, 214, 160), QPen(QColor(180, 255, 230), 2.0), QColor(15, 20, 20)
        if self.edu_target:
            bg = QColor(95, 72, 18) if not self.active else QColor(125, 95, 20)
            return bg, QPen(QColor(255, 209, 102), 2.2), QColor(255, 235, 175)
        if self.active:
            alpha_g = int(110 + 145 * self.level)
            return QColor(6, alpha_g, int(alpha_g * 0.75)), QPen(QColor(6, 214, 160), 1.8), QColor(10, 15, 15)
        if self.edu_guide:
            return QColor(42, 56, 95), QPen(QColor(142, 202, 230), 1.8), QColor(210, 235, 255)
        return QColor(43, 43, 54), QPen(QColor(65, 65, 80), 1.2), QColor(150, 150, 165)

    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        bg_col, border_pen, text_col = self._resolve_colors()

        painter.setBrush(bg_col)
        painter.setPen(border_pen)
        painter.drawRoundedRect(rect, 5, 5)

        if self.hold_progress > 0.0 and not self.edu_wrong:
            fill_w = max(4.0, (rect.width() - 4.0) * min(1.0, self.hold_progress))
            fill_rect = QRectF(rect.left() + 2.0, rect.top() + 2.0, fill_w, rect.height() - 4.0)
            painter.setBrush(QColor(6, 214, 160, 215))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(fill_rect, 4, 4)
            if self.hold_progress > 0.45:
                text_col = QColor(15, 20, 20)

        display_title = self.short_title if self._compact else self.base_title
        label_str = display_title
        if self.extra_text:
            label_str = f"{display_title} {self.extra_text}"
        elif self.active and 0.05 < self.level < 0.96:
            label_str = f"{display_title} {int(self.level * 100)}%"

        painter.setPen(text_col)
        painter.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label_str)
