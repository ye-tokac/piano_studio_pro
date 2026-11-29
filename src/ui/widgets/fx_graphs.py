"""Pedalboard EQ, Kompresör ve 2B XY Pad interaktif grafik kontrol widget'ları."""
from typing import Any, Optional
import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from src.utils.i18n import t
from src.utils.constants import DEFAULT_PEDALBOARD_FX_PARAMS


def _draw_panel_box(painter: QPainter, r: QRectF) -> None:
    painter.setBrush(QColor(18, 18, 24))
    painter.setPen(QPen(QColor(58, 58, 72), 1.2))
    painter.drawRoundedRect(r, 6, 6)

def _norm_pos(pos: QPointF, r: QRectF) -> tuple[float, float]:
    return float(np.clip((pos.x() - r.left()) / max(1.0, r.width()), 0.0, 1.0)), float(np.clip((r.bottom() - pos.y()) / max(1.0, r.height()), 0.0, 1.0))

class InteractiveEQGraphWidget(QWidget):
    """6-Bant Pedalboard EQ için sürükle-bırak frekans/kazanç (Bode Plot) grafiği."""
    params_changed = pyqtSignal(str, int)
    BANDS: list[tuple[str, str, Optional[str], QColor, tuple[int, int]]] = [
        ("HPF", "eq_hpf_hz", None, QColor(239, 71, 111), (15, 400)), ("Low", "eq_low_shelf_hz", "eq_low_shelf_db", QColor(255, 159, 28), (40, 350)),
        ("LMid", "eq_low_mid_hz", "eq_low_mid_db", QColor(255, 209, 102), (150, 1000)), ("HMid", "eq_high_mid_hz", "eq_high_mid_db", QColor(6, 214, 160), (900, 6000)),
        ("High", "eq_high_shelf_hz", "eq_high_shelf_db", QColor(17, 138, 178), (3000, 15000)), ("LPF", "eq_lpf_hz", None, QColor(155, 93, 229), (2500, 20000)),
    ]
    def __init__(self, fx_params: dict[str, Any]) -> None:
        super().__init__()
        self.setMinimumSize(320, 170)
        self.setMouseTracking(True)
        self.p, self.drag_idx, self.hover_idx = fx_params, None, None
        self.freqs: np.ndarray = np.logspace(np.log10(20.0), np.log10(20000.0), 200)
    def _rect(self) -> QRectF:
        return QRectF(34, 10, max(80, self.width() - 44), max(70, self.height() - 28))
    @staticmethod
    def _f_to_x(f: float, r: QRectF) -> float:
        return r.left() + float(np.log10(np.clip(f, 20.0, 20000.0) / 20.0) / 3.0) * r.width()
    @staticmethod
    def _x_to_f(x: float, r: QRectF) -> float:
        return float(20.0 * (10.0 ** (float(np.clip((x - r.left()) / max(1.0, r.width()), 0.0, 1.0)) * 3.0)))
    @staticmethod
    def _db_to_y(db: float, r: QRectF) -> float:
        return r.center().y() - float(np.clip(db, -18.0, 18.0) / 18.0) * (r.height() * 0.5)
    @staticmethod
    def _y_to_db(y: float, r: QRectF) -> float:
        return float(np.clip(((r.center().y() - y) / max(1.0, r.height() * 0.5)) * 18.0, -18.0, 18.0))
    def _compute_curve(self) -> np.ndarray:
        f, resp = self.freqs, np.zeros_like(self.freqs)
        if not int(self.p.get("eq_enable", 1)):
            return resp
        resp -= 10.0 * np.log10(1.0 + (float(self.p.get("eq_hpf_hz", 28)) / np.maximum(1.0, f)) ** 4)
        resp += (float(self.p.get("eq_low_shelf_db", 15)) / 10.0) / (1.0 + (f / float(self.p.get("eq_low_shelf_hz", 95))) ** 2.2)
        resp += (float(self.p.get("eq_low_mid_db", 10)) / 10.0) * np.exp(-0.5 * (np.log2(f / float(self.p.get("eq_low_mid_hz", 320))) / 0.75) ** 2)
        resp += (float(self.p.get("eq_high_mid_db", 5)) / 10.0) * np.exp(-0.5 * (np.log2(f / float(self.p.get("eq_high_mid_hz", 2400))) / 0.70) ** 2)
        resp += (float(self.p.get("eq_high_shelf_db", 15)) / 10.0) / (1.0 + (float(self.p.get("eq_high_shelf_hz", 6500)) / f) ** 2.2)
        resp -= 10.0 * np.log10(1.0 + (f / float(self.p.get("eq_lpf_hz", 18500))) ** 4)
        return np.clip(resp, -18.0, 18.0)
    def _draw_eq_grid(self, painter: QPainter, r: QRectF) -> None:
        _draw_panel_box(painter, r)
        painter.setFont(QFont("Sans", 7))
        for f_m, lbl in [(50, "50"), (100, "100"), (500, "500"), (1000, "1k"), (5000, "5k"), (10000, "10k")]:
            x = self._f_to_x(f_m, r)
            painter.setPen(QPen(QColor(38, 38, 50), 1, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            painter.setPen(QColor(130, 130, 150))
            painter.drawText(QRectF(x - 14, r.bottom() + 2, 28, 12), Qt.AlignmentFlag.AlignCenter, lbl)
        for db_m in (-12, -6, 0, 6, 12):
            y = self._db_to_y(db_m, r)
            painter.setPen(QPen(QColor(65, 65, 82) if db_m == 0 else QColor(38, 38, 50), 1))
            painter.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            painter.setPen(QColor(130, 130, 150))
            painter.drawText(QRectF(2, y - 6, r.left() - 5, 12), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{db_m:+d}" if db_m else "0")
    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect()
        self._draw_eq_grid(painter, r)
        path, fill, y0 = QPainterPath(), QPainterPath(), self._db_to_y(0.0, r)
        fill.moveTo(QPointF(r.left(), y0))
        for i, (fv, dbv) in enumerate(zip(self.freqs, self._compute_curve())):
            pt = QPointF(self._f_to_x(float(fv), r), self._db_to_y(float(dbv), r))
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
            fill.lineTo(pt)
        fill.lineTo(QPointF(r.right(), y0))
        fill.closeSubpath()
        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        for pos, col in ((0.0, QColor(72, 202, 228, 65)), (0.5, QColor(72, 202, 228, 12)), (1.0, QColor(239, 71, 111, 65))):
            grad.setColorAt(pos, col)
        painter.fillPath(fill, grad)
        painter.setPen(QPen(QColor(72, 202, 228), 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        for idx, (name, fk, dbk, col, _) in enumerate(self.BANDS):
            pt = QPointF(self._f_to_x(float(self.p.get(fk, 100)), r), self._db_to_y((float(self.p.get(dbk, 0)) / 10.0) if dbk else 0.0, r))
            rad = 6.8 if idx in (self.drag_idx, self.hover_idx) else 5.2
            painter.setBrush(col)
            painter.setPen(QPen(QColor(255, 255, 255), 1.4))
            painter.drawEllipse(pt, rad, rad)
            painter.setPen(col.lighter(135))
            painter.drawText(QRectF(pt.x() - 20, pt.y() - 16, 40, 12), Qt.AlignmentFlag.AlignCenter, name)
    def _hit_band(self, pos: QPointF) -> Optional[int]:
        r = self._rect()
        for idx, (_, fk, dbk, _, _) in enumerate(self.BANDS):
            pt = QPointF(self._f_to_x(float(self.p.get(fk, 100)), r), self._db_to_y((float(self.p.get(dbk, 0)) / 10.0) if dbk else 0.0, r))
            if float(np.hypot(pos.x() - pt.x(), pos.y() - pt.y())) <= 10.0:
                return idx
        return None
    def mousePressEvent(self, event: Any) -> None:
        hit = self._hit_band(event.position())
        if event.button() == Qt.MouseButton.RightButton and hit is not None:
            _, fk, dbk, _, _ = self.BANDS[hit]
            self.params_changed.emit(fk, int(DEFAULT_PEDALBOARD_FX_PARAMS[fk]))
            if dbk:
                self.params_changed.emit(dbk, int(DEFAULT_PEDALBOARD_FX_PARAMS[dbk]))
            self.update()
        elif event.button() == Qt.MouseButton.LeftButton and hit is not None:
            self.drag_idx = hit
            self.update()
    def mouseMoveEvent(self, event: Any) -> None:
        if self.drag_idx is None:
            if (hov := self._hit_band(event.position())) != self.hover_idx:
                self.hover_idx = hov
                self.setCursor(Qt.CursorShape.PointingHandCursor if hov is not None else Qt.CursorShape.ArrowCursor)
                self.update()
            return
        r = self._rect()
        _, fk, dbk, _, (fmin, fmax) = self.BANDS[self.drag_idx]
        self.params_changed.emit(fk, int(np.clip(self._x_to_f(event.position().x(), r), fmin, fmax)))
        if dbk:
            self.params_changed.emit(dbk, int(np.clip(round(self._y_to_db(event.position().y(), r) * 10.0), -180, 180)))
        self.update()
    def mouseReleaseEvent(self, _event: Any) -> None:
        self.drag_idx = None
        self.update()

class _DragSurfaceWidget(QWidget):
    """Sol tık sürükleme ve sağ tık varsayılana sıfırlama destekli temel 2B yüzey."""
    params_changed = pyqtSignal(str, int)
    def __init__(self, params_ref: dict[str, Any], min_w: int, min_h: int) -> None:
        super().__init__()
        self.setMinimumSize(min_w, min_h)
        self.p, self.dragging = params_ref, False
    def _apply_pos(self, pos: QPointF) -> None:
        raise NotImplementedError
    def _reset_defaults(self) -> None:
        raise NotImplementedError
    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self._apply_pos(event.position())
        elif event.button() == Qt.MouseButton.RightButton:
            self._reset_defaults()
            self.update()
    def mouseMoveEvent(self, event: Any) -> None:
        if self.dragging:
            self._apply_pos(event.position())
    def mouseReleaseEvent(self, _event: Any) -> None:
        self.dragging = False


class InteractiveCompressorGraphWidget(_DragSurfaceWidget):
    """Kompresör eşik (Threshold) ve oran (Ratio) grafik kontrolcüsü."""
    def __init__(self, fx_params: dict[str, Any]) -> None:
        super().__init__(fx_params, 170, 150)

    def _rect(self) -> QRectF:
        return QRectF(26, 10, max(70, self.width() - 36), max(70, self.height() - 26))

    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect()
        _draw_panel_box(painter, r)
        painter.setPen(QPen(QColor(65, 65, 85), 1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(r.left(), r.bottom()), QPointF(r.right(), r.top()))
        thresh = float(np.clip(self.p.get("comp_threshold_db", -18), -55.0, 0.0))
        ratio = float(np.clip(self.p.get("comp_ratio", 25) / 10.0, 1.0, 15.0))
        knee = QPointF(r.left() + ((thresh + 55.0) / 55.0) * r.width(), r.bottom() - ((thresh + 55.0) / 55.0) * r.height())
        path = QPainterPath(QPointF(r.left(), r.bottom()))
        path.lineTo(knee)
        path.lineTo(QPointF(r.right(), r.bottom() - ((thresh + (0.0 - thresh) / ratio + 55.0) / 55.0) * r.height()))
        painter.setPen(QPen(QColor(6, 214, 160), 2.3))
        painter.drawPath(path)
        painter.setBrush(QColor(255, 209, 102))
        painter.setPen(QPen(QColor(20, 20, 28), 1.4))
        painter.drawEllipse(knee, 6.0, 6.0)
        painter.setPen(QColor(220, 220, 235))
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        painter.drawText(
            QRectF(r.left() + 5, r.top() + 3, r.width() - 10, 26),
            Qt.AlignmentFlag.AlignLeft,
            t("graphs.comp_label", thresh=int(thresh), ratio=ratio),
        )

    def _apply_pos(self, pos: QPointF) -> None:
        nx, ny = _norm_pos(pos, self._rect())
        self.params_changed.emit("comp_threshold_db", int(round(-55.0 + nx * 55.0)))
        self.params_changed.emit("comp_ratio", int(np.clip(round((1.0 + (1.0 - ny) * 14.0) * 10.0), 10, 150)))
        self.update()

    def _reset_defaults(self) -> None:
        self.params_changed.emit("comp_threshold_db", int(DEFAULT_PEDALBOARD_FX_PARAMS["comp_threshold_db"]))
        self.params_changed.emit("comp_ratio", int(DEFAULT_PEDALBOARD_FX_PARAMS["comp_ratio"]))


class InteractiveXYPadWidget(_DragSurfaceWidget):
    """2 Boyutlu XY kontrol yüzeyi (Reverb, Eko veya Stereo Sahne için)."""
    def __init__(self, params_ref: dict[str, Any], x_key: str, y_key: str, x_range: tuple[int, int], y_range: tuple[int, int], title: str, x_lbl: str, y_lbl: str, defaults: dict[str, Any], accent: QColor) -> None:
        super().__init__(params_ref, 165, 145)
        self.xk, self.yk, self.xmin, self.xmax, self.ymin, self.ymax = x_key, y_key, x_range[0], x_range[1], y_range[0], y_range[1]
        self.title, self.xlbl, self.ylbl, self.defaults, self.accent = title, x_lbl, y_lbl, defaults, accent

    def _rect(self) -> QRectF:
        return QRectF(10, 20, max(60, self.width() - 20), max(60, self.height() - 36))

    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect()
        _draw_panel_box(painter, r)
        painter.setPen(QPen(QColor(42, 42, 55), 1, Qt.PenStyle.DotLine))
        painter.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
        painter.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))
        xv = float(np.clip(self.p.get(self.xk, self.defaults.get(self.xk, 0)), self.xmin, self.xmax))
        yv = float(np.clip(self.p.get(self.yk, self.defaults.get(self.yk, 0)), self.ymin, self.ymax))
        pt = QPointF(r.left() + ((xv - self.xmin) / max(1.0, float(self.xmax - self.xmin))) * r.width(), r.bottom() - ((yv - self.ymin) / max(1.0, float(self.ymax - self.ymin))) * r.height())
        painter.setPen(QPen(self.accent, 1.2, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(pt.x(), r.bottom()), pt)
        painter.drawLine(QPointF(r.left(), pt.y()), pt)
        painter.setBrush(self.accent)
        painter.setPen(QPen(QColor(255, 255, 255), 1.5))
        painter.drawEllipse(pt, 6.5, 6.5)
        painter.setPen(QColor(210, 210, 230))
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        painter.drawText(QRectF(r.left(), 2, r.width(), 16), Qt.AlignmentFlag.AlignCenter, self.title)
        painter.setPen(QColor(150, 150, 170))
        painter.drawText(QRectF(r.left(), r.bottom() + 2, r.width(), 14), Qt.AlignmentFlag.AlignCenter, f"{self.xlbl}: {int(xv)} | {self.ylbl}: {int(yv)}")

    def _apply_pos(self, pos: QPointF) -> None:
        nx, ny = _norm_pos(pos, self._rect())
        self.params_changed.emit(self.xk, int(round(self.xmin + nx * (self.xmax - self.xmin))))
        self.params_changed.emit(self.yk, int(round(self.ymin + ny * (self.ymax - self.ymin))))
        self.update()

    def _reset_defaults(self) -> None:
        self.params_changed.emit(self.xk, int(self.defaults.get(self.xk, 0)))
        self.params_changed.emit(self.yk, int(self.defaults.get(self.yk, 0)))
