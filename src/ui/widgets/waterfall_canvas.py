"""Synthesia benzeri Waterfall / Falling Notes (Kayan Notalar) çizim tuvali."""

from typing import Any

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from src.ui.widgets.piano_keyboard import Piano88Widget
from src.utils.music_theory import midi_to_spn


class WaterfallCanvasWidget(QWidget):
    """Kayan nota bloklarını, oktav kılavuzlarını ve sustain pedal şeritlerini çizen tuval."""

    seek_delta_requested = pyqtSignal(float)
    clicked_anywhere = pyqtSignal()

    WHITE_SEMITONES: set[int] = {0, 2, 4, 5, 7, 9, 11}

    def __init__(self, piano_widget: Piano88Widget) -> None:
        super().__init__()
        self.piano_widget: Piano88Widget = piano_widget
        self.setMinimumHeight(200)
        self.lookahead_sec: float = 2.8
        self.current_time: float = 0.0
        self.total_duration: float = 1.0
        self.note_bars: list[dict[str, Any]] = []
        self.pedal_spans: list[dict[str, Any]] = []
        self.active_user_notes: set[int] = set()
        self.waiting_target_notes: set[int] = set()
        self.wrong_user_notes: set[int] = set()
        self.tolerance_sec: float = 0.20

    def set_visual_data(
        self, note_bars: list[dict[str, Any]], pedal_spans: list[dict[str, Any]], total_dur: float
    ) -> None:
        self.note_bars = note_bars
        self.pedal_spans = pedal_spans
        self.total_duration = max(1.0, float(total_dur))
        self.current_time = 0.0
        self.update()

    def _compute_key_geometry(self) -> dict[int, tuple[QRectF, bool]]:
        if self.piano_widget and self.piano_widget.key_rects:
            return self.piano_widget.key_rects
        w = float(self.width())
        w_width = w / 52.0
        b_width = w_width * 0.64
        rects: dict[int, tuple[QRectF, bool]] = {}
        w_idx = 0
        white_pos: dict[int, float] = {}
        for m in range(21, 109):
            if (m % 12) in self.WHITE_SEMITONES:
                x = w_idx * w_width
                rects[m] = (QRectF(x, 0, w_width - 1.0, 100.0), False)
                white_pos[m] = x
                w_idx += 1
        for m in range(21, 109):
            if (m % 12) not in self.WHITE_SEMITONES:
                x = white_pos.get(m - 1, 0.0) + w_width - (b_width / 2.0)
                rects[m] = (QRectF(x, 0, b_width, 60.0), True)
        return rects

    def _draw_background_and_grids(
        self, painter: QPainter, w: float, h: float, hit_y: float,
        px_per_sec: float, key_rects: dict[int, tuple[QRectF, bool]],
    ) -> None:
        """Arka plan gradyanı, dikey oktav şeritleri, zaman ızgarası ve pedal şeritlerini çizer."""
        bg_grad = QLinearGradient(0, 0, 0, h)
        bg_grad.setColorAt(0.0, QColor(14, 14, 20))
        bg_grad.setColorAt(1.0, QColor(22, 22, 32))
        painter.fillRect(self.rect(), bg_grad)

        for m in range(21, 109):
            if m not in key_rects:
                continue
            kr, is_black = key_rects[m]
            if is_black:
                painter.fillRect(QRectF(kr.left(), 0, kr.width(), hit_y), QColor(255, 255, 255, 4))
            if m % 12 == 0:
                painter.setPen(QPen(QColor(110, 130, 165, 55), 1.0, Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(kr.left(), 0), QPointF(kr.left(), hit_y))
                painter.setPen(QColor(120, 140, 175, 110))
                painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
                painter.drawText(QRectF(kr.left() + 2, 4, 28, 14), Qt.AlignmentFlag.AlignLeft, midi_to_spn(m))

        t_g = float(np.ceil(self.current_time * 2.0) / 2.0)
        painter.setPen(QPen(QColor(255, 255, 255, 15), 1.0))
        while t_g <= self.current_time + self.lookahead_sec:
            gy = hit_y - (t_g - self.current_time) * px_per_sec
            if 0 <= gy <= hit_y:
                painter.drawLine(QPointF(0, gy), QPointF(w, gy))
            t_g += 0.5

        vis_start, vis_end = self.current_time - 0.1, self.current_time + self.lookahead_sec
        for sp in self.pedal_spans:
            if sp.get("pedal") == "sustain" and sp["end"] >= vis_start and sp["start"] <= vis_end:
                y_bot = hit_y - max(0.0, sp["start"] - self.current_time) * px_per_sec
                y_top = hit_y - min(self.lookahead_sec, sp["end"] - self.current_time) * px_per_sec
                painter.setBrush(QColor(255, 209, 102, 130))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(QRectF(w - 10.0, y_top, 6.0, max(4.0, y_bot - y_top)), 3, 3)

    @staticmethod
    def _resolve_note_bar_colors(
        staff: int, is_black: bool, is_hitting: bool, is_waiting: bool
    ) -> tuple[QColor, QColor, QColor]:
        """Nota bloğunun el (sağ/sol), siyah/beyaz ve vuruş durumuna göre renklerini döndürür."""
        if is_waiting:
            return QColor(255, 225, 120), QColor(245, 158, 11), QColor(255, 255, 255)
        if staff == 1:
            if is_black:
                c_top = QColor(144, 224, 239) if is_hitting else QColor(0, 150, 199)
                c_bot = QColor(0, 180, 216) if is_hitting else QColor(2, 62, 138)
            else:
                c_top = QColor(202, 240, 248) if is_hitting else QColor(72, 202, 228)
                c_bot = QColor(72, 202, 228) if is_hitting else QColor(0, 119, 182)
            return c_top, c_bot, (QColor(180, 245, 255) if is_hitting else QColor(15, 25, 40))
        if is_black:
            c_top = QColor(152, 245, 225) if is_hitting else QColor(4, 167, 119)
            c_bot = QColor(6, 214, 160) if is_hitting else QColor(2, 95, 70)
        else:
            c_top = QColor(195, 255, 235) if is_hitting else QColor(6, 214, 160)
            c_bot = QColor(6, 214, 160) if is_hitting else QColor(15, 138, 105)
        return c_top, c_bot, (QColor(210, 255, 240) if is_hitting else QColor(15, 35, 25))

    def _draw_falling_notes(
        self, painter: QPainter, hit_y: float, px_per_sec: float,
        key_rects: dict[int, tuple[QRectF, bool]],
    ) -> None:
        """Görünür zaman penceresindeki tüm beyaz ve siyah nota bloklarını çizer."""
        vis_start, vis_end = self.current_time - 0.1, self.current_time + self.lookahead_sec
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        tol_sec = getattr(self, "tolerance_sec", 0.20)

        for pass_black in (False, True):
            for nb in self.note_bars:
                if nb["end"] < vis_start or nb["start"] > vis_end or nb["is_black"] != pass_black:
                    continue
                m = nb["note"]
                if m not in key_rects:
                    continue
                kr, is_black = key_rects[m]
                y_bot = min(hit_y, hit_y - (nb["start"] - self.current_time) * px_per_sec)
                y_top = max(-10.0, hit_y - (nb["end"] - self.current_time) * px_per_sec)
                box_h = max(7.0, y_bot - y_top)
                pad_x = 0.6 if is_black else 1.2
                n_rect = QRectF(kr.left() + pad_x, y_top, max(4.0, kr.width() - 2 * pad_x), box_h)

                is_hit = nb["start"] <= self.current_time + 0.03 and nb["end"] >= self.current_time - 0.02
                is_wait = m in self.waiting_target_notes and abs(nb["start"] - self.current_time) <= tol_sec
                c_top, c_bot, border_col = self._resolve_note_bar_colors(nb["staff"], is_black, is_hit, is_wait)

                grad = QLinearGradient(n_rect.left(), n_rect.top(), n_rect.right(), n_rect.bottom())
                grad.setColorAt(0.0, c_top)
                grad.setColorAt(1.0, c_bot)
                painter.setBrush(grad)
                painter.setPen(QPen(border_col, 1.5 if (is_hit or is_wait) else 1.0))
                painter.drawRoundedRect(n_rect, 4.0, 4.0)

                if box_h >= 16.0 and n_rect.width() >= 10.0:
                    painter.setPen(QColor(10, 15, 20) if (is_hit or is_wait) else QColor(245, 250, 255))
                    painter.drawText(n_rect.adjusted(1, 1, -1, -3), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, midi_to_spn(m))

    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        hit_y = h - 6.0
        px_per_sec = hit_y / max(0.4, self.lookahead_sec)
        key_rects = self._compute_key_geometry()

        self._draw_background_and_grids(painter, w, h, hit_y, px_per_sec, key_rects)
        self._draw_falling_notes(painter, hit_y, px_per_sec, key_rects)

        strike_grad = QLinearGradient(0, hit_y - 3, 0, h)
        strike_grad.setColorAt(0.0, QColor(72, 202, 228, 190))
        strike_grad.setColorAt(1.0, QColor(0, 119, 182, 60))
        painter.fillRect(QRectF(0, hit_y - 2, w, 6.0), strike_grad)

        for m in self.active_user_notes:
            if m in key_rects:
                kr, _ = key_rects[m]
                glow = QColor(239, 71, 111, 210) if m in self.wrong_user_notes else QColor(6, 214, 160, 220)
                painter.setBrush(glow)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(QRectF(kr.left(), hit_y - 7.0, kr.width(), 10.0), 3, 3)

    def mousePressEvent(self, event: Any) -> None:
        self.clicked_anywhere.emit()
        super().mousePressEvent(event)

    def wheelEvent(self, event: Any) -> None:
        delta_sec = -0.35 if event.angleDelta().y() > 0 else 0.35
        self.seek_delta_requested.emit(delta_sec)
        event.accept()
