"""5 Kontrol Noktalı ve 6 Segment Eğimli İnteraktif MIDI Velocity Grafiği Widget'ı."""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from src.midi.velocity_curve import DEFAULT_Y_POINTS, LEVEL_NAMES, VelocityCurveModel


class VelocityCurveGraphWidget(QWidget):
    """VelocityCurveModel üzerine kurulu saf görsel MIDI velocity eğri düzenleyici."""

    curve_changed = pyqtSignal()
    LEVEL_NAMES = list(LEVEL_NAMES)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(280, 230)
        self.setMouseTracking(True)
        self.model = VelocityCurveModel()
        self.drag_mode: Optional[tuple[str, int]] = None
        self.hover_item: Optional[tuple[str, int]] = None
        self.last_hit: Optional[tuple[int, int]] = None

    @property
    def x_points(self) -> list[int]:
        return self.model.x_points

    @x_points.setter
    def x_points(self, value: list[int]) -> None:
        self.model.x_points = value

    @property
    def y_points(self) -> list[int]:
        return self.model.y_points

    @y_points.setter
    def y_points(self, value: list[int]) -> None:
        self.model.y_points = value

    @property
    def slopes(self) -> list[float]:
        return self.model.slopes

    @slopes.setter
    def slopes(self, value: list[float]) -> None:
        self.model.slopes = value

    @property
    def lut(self) -> np.ndarray:
        return self.model.lut

    def load_from_profile_dict(self, data: dict[str, Any]) -> None:
        self.model.load_from_profile_dict(data)
        self.update()

    def export_to_profile_dict(self, target_dict: dict[str, Any]) -> None:
        self.model.export_to_profile_dict(target_dict)

    def set_node_x(self, level_name: str, new_x: int) -> None:
        if self.model.set_node_x(level_name, new_x):
            self.update()

    def set_all_slopes(self, slope_val: float) -> None:
        self.model.set_all_slopes(slope_val)
        self.curve_changed.emit()
        self.update()

    def apply_preset(self, preset_name: str) -> None:
        if self.model.apply_preset(preset_name):
            self.curve_changed.emit()
            self.update()

    def set_last_hit(self, raw_vel: int, out_vel: int) -> None:
        self.last_hit = (int(np.clip(raw_vel, 0, 127)), int(np.clip(out_vel, 0, 127)))
        self.update()

    def _recompute_lut(self) -> None:
        self.model.recompute_lut()

    def _plot_rect(self) -> QRectF:
        m_left, m_top, m_right, m_bottom = 42.0, 22.0, 16.0, 32.0
        return QRectF(
            m_left, m_top,
            max(80.0, self.width() - m_left - m_right),
            max(80.0, self.height() - m_top - m_bottom),
        )

    def _val_to_screen(self, vx: float, vy: float, r: QRectF) -> QPointF:
        return QPointF(r.left() + (vx / 127.0) * r.width(), r.bottom() - (vy / 127.0) * r.height())

    def _screen_to_val(self, pos: QPointF, r: QRectF) -> tuple[float, float]:
        vx = ((pos.x() - r.left()) / max(1.0, r.width())) * 127.0
        vy = ((r.bottom() - pos.y()) / max(1.0, r.height())) * 127.0
        return float(np.clip(vx, 0.0, 127.0)), float(np.clip(vy, 0.0, 127.0))

    def _get_midpoint_screen_pos(self, seg_i: int, r: QRectF) -> Optional[QPointF]:
        xs, ys = self.model.get_full_anchors()
        xa, xb = xs[seg_i], xs[seg_i + 1]
        ya, yb = ys[seg_i], ys[seg_i + 1]
        if xb - xa < 3:
            return None
        xm = 0.5 * (xa + xb)
        tc = self.model.eval_segment(0.5, self.slopes[seg_i])
        return self._val_to_screen(xm, ya + (yb - ya) * tc, r)

    def _paint_grid_and_curve(self, painter: QPainter, r: QRectF) -> None:
        painter.setBrush(QColor(18, 18, 24))
        painter.setPen(QPen(QColor(58, 58, 72), 1.2))
        painter.drawRoundedRect(r, 6, 6)

        grid_pen = QPen(QColor(40, 40, 52), 1, Qt.PenStyle.DotLine)
        painter.setFont(QFont("Sans", 7))
        for v in (0, 32, 64, 96, 127):
            p_pt = self._val_to_screen(v, v, r)
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(p_pt.x(), r.top()), QPointF(p_pt.x(), r.bottom()))
            painter.drawLine(QPointF(r.left(), p_pt.y()), QPointF(r.right(), p_pt.y()))
            painter.setPen(QColor(135, 135, 155))
            painter.drawText(QRectF(p_pt.x() - 16, r.bottom() + 3, 32, 14), Qt.AlignmentFlag.AlignCenter, str(v))
            painter.drawText(QRectF(2, p_pt.y() - 7, r.left() - 6, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(v))

        painter.setPen(QPen(QColor(75, 75, 95, 130), 1.2, Qt.PenStyle.DashLine))
        painter.drawLine(self._val_to_screen(0, 0, r), self._val_to_screen(127, 127, r))

        path = QPainterPath()
        fill_path = QPainterPath()
        p0 = self._val_to_screen(0, float(self.lut[0]), r)
        path.moveTo(p0)
        fill_path.moveTo(self._val_to_screen(0, 0, r))
        fill_path.lineTo(p0)
        for x in range(1, 128):
            pt = self._val_to_screen(x, float(self.lut[x]), r)
            path.lineTo(pt)
            fill_path.lineTo(pt)
        fill_path.lineTo(self._val_to_screen(127, 0, r))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        grad.setColorAt(0.0, QColor(6, 214, 160, 85))
        grad.setColorAt(1.0, QColor(17, 138, 178, 12))
        painter.fillPath(fill_path, grad)
        painter.setPen(QPen(QColor(6, 214, 160), 2.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    def _paint_handles_and_labels(self, painter: QPainter, r: QRectF) -> None:
        if self.last_hit is not None:
            rx, ry = self.last_hit
            hit_pt = self._val_to_screen(rx, ry, r)
            painter.setPen(QPen(QColor(239, 71, 111, 190), 1.3, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(hit_pt.x(), r.bottom()), hit_pt)
            painter.drawLine(QPointF(r.left(), hit_pt.y()), hit_pt)
            painter.setBrush(QColor(239, 71, 111))
            painter.setPen(QPen(QColor(255, 255, 255), 1.5))
            painter.drawEllipse(hit_pt, 5.5, 5.5)
            painter.setPen(QColor(255, 180, 195))
            painter.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            painter.drawText(
                QRectF(r.left() + 8, r.top() + 4, 175, 18),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"🎯 Son Vuruş: {rx} → {ry}",
            )

        for seg_i in range(6):
            mp = self._get_midpoint_screen_pos(seg_i, r)
            if mp is None:
                continue
            is_hov = self.hover_item == ("slope", seg_i) or self.drag_mode == ("slope", seg_i)
            rad = 6.0 if is_hov else 4.5
            diamond = QPolygonF([
                QPointF(mp.x(), mp.y() - rad), QPointF(mp.x() + rad, mp.y()),
                QPointF(mp.x(), mp.y() + rad), QPointF(mp.x() - rad, mp.y()),
            ])
            painter.setBrush(QColor(72, 202, 228) if is_hov else QColor(29, 112, 162))
            painter.setPen(QPen(QColor(255, 255, 255), 1.2))
            painter.drawPolygon(diamond)

        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        for i in range(5):
            pt = self._val_to_screen(self.x_points[i], self.y_points[i], r)
            is_hov = self.hover_item == ("node", i) or self.drag_mode == ("node", i)
            rad = 7.2 if is_hov else 5.6
            painter.setBrush(QColor(255, 209, 102) if not is_hov else QColor(255, 159, 28))
            painter.setPen(QPen(QColor(20, 20, 28), 1.8))
            painter.drawEllipse(pt, rad, rad)
            painter.setPen(QColor(255, 235, 185))
            painter.drawText(QRectF(pt.x() - 28, pt.y() - 20, 56, 14), Qt.AlignmentFlag.AlignCenter, f"{self.x_points[i]}→{self.y_points[i]}")

        painter.setPen(QColor(165, 165, 185))
        painter.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        painter.drawText(
            QRectF(r.left(), 2, r.width(), 18),
            Qt.AlignmentFlag.AlignCenter,
            "Giriş / Çıkış Eğrisi (🟡 Nokta: Konum | ♦ Elmas / Tekerlek: Eğim | Sağ Tık: Sıfırla)",
        )
        painter.drawText(
            QRectF(r.left(), self.height() - 15, r.width(), 14),
            Qt.AlignmentFlag.AlignCenter,
            "Donanım Giriş Şiddeti (Input Velocity 0 - 127)",
        )

    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._plot_rect()
        self._paint_grid_and_curve(painter, r)
        self._paint_handles_and_labels(painter, r)

    def _hit_test(self, pos: QPointF) -> Optional[tuple[str, int]]:
        r = self._plot_rect()
        for i in range(5):
            pt = self._val_to_screen(self.x_points[i], self.y_points[i], r)
            if np.hypot(pos.x() - pt.x(), pos.y() - pt.y()) <= 10.5:
                return ("node", i)
        for seg_i in range(6):
            mp = self._get_midpoint_screen_pos(seg_i, r)
            if mp is not None and np.hypot(pos.x() - mp.x(), pos.y() - mp.y()) <= 9.5:
                return ("slope", seg_i)
        return None

    def mousePressEvent(self, event: Any) -> None:
        pos = event.position()
        hit = self._hit_test(pos)
        if event.button() == Qt.MouseButton.RightButton:
            if hit and hit[0] == "slope":
                self.slopes[hit[1]] = 0.0
                self._recompute_lut()
                self.curve_changed.emit()
                self.update()
            elif hit and hit[0] == "node":
                idx = hit[1]
                self.y_points[idx] = DEFAULT_Y_POINTS[idx]
                self._recompute_lut()
                self.curve_changed.emit()
                self.update()
            return
        if event.button() == Qt.MouseButton.LeftButton and hit:
            self.drag_mode = hit
            self.update()

    def mouseMoveEvent(self, event: Any) -> None:
        pos = event.position()
        r = self._plot_rect()
        if self.drag_mode is None:
            new_hov = self._hit_test(pos)
            if new_hov != self.hover_item:
                self.hover_item = new_hov
                self.setCursor(Qt.CursorShape.PointingHandCursor if new_hov else Qt.CursorShape.ArrowCursor)
                self.update()
            return

        vx, vy = self._screen_to_val(pos, r)
        kind, idx = self.drag_mode
        if kind == "node":
            low_x = 2 if idx == 0 else (self.x_points[idx - 1] + 2)
            high_x = 127 if idx == 4 else (self.x_points[idx + 1] - 2)
            self.x_points[idx] = int(np.clip(round(vx), low_x, high_x))
            self.y_points[idx] = int(np.clip(round(vy), 1, 127))
            self._recompute_lut()
            self.curve_changed.emit()
            self.update()
        elif kind == "slope":
            _, ys = self.model.get_full_anchors()
            ya, yb = ys[idx], ys[idx + 1]
            span_y = yb - ya
            if abs(span_y) >= 4:
                m = float(np.clip((vy - ya) / float(span_y), 0.08, 0.92))
                gamma = np.log(m) / np.log(0.5)
                self.slopes[idx] = float(np.clip(-np.log2(max(0.15, gamma)), -2.5, 2.5))
                self._recompute_lut()
                self.curve_changed.emit()
                self.update()

    def mouseReleaseEvent(self, _event: Any) -> None:
        if self.drag_mode is not None:
            self.drag_mode = None
            self.update()

    def wheelEvent(self, event: Any) -> None:
        r = self._plot_rect()
        pos = event.position()
        if not r.contains(pos):
            return
        vx, _ = self._screen_to_val(pos, r)
        xs, _ = self.model.get_full_anchors()
        seg_idx = 0
        for i in range(6):
            if xs[i] <= vx <= xs[i + 1]:
                seg_idx = i
                break
        delta = 0.15 if event.angleDelta().y() > 0 else -0.15
        self.slopes[seg_idx] = float(np.clip(self.slopes[seg_idx] + delta, -2.5, 2.5))
        self._recompute_lut()
        self.curve_changed.emit()
        self.update()
        event.accept()
