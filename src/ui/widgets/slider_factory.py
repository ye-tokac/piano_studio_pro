"""Akustik tasarım ve Pedalboard FX slider satırları için yeniden kullanılabilir widget fabrikası."""

from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider

from src.utils.i18n import t


def format_fx_value(val: int, scale: float, unit: str) -> str:
    """Ölçekli tamsayı FX parametre değerini okunabilir metne çevirir."""
    if scale == 1.0:
        return f"{int(val)} {unit}".strip()
    return f"{val * scale:.1f} {unit}".strip()


def build_extreme_slider_row(
    val: int,
    norm_min: int,
    norm_max: int,
    ext_min: int,
    ext_max: int,
    unit: str,
    on_value_changed: Callable[[int, QLabel], None],
) -> tuple[QHBoxLayout, QSlider, QLabel, QPushButton]:
    """Normal/Aşırı (⚡) aralık anahtarlı akustik parametre slider satırı üretir."""
    row = QHBoxLayout()
    is_ext = val < norm_min or val > norm_max
    sld = QSlider(Qt.Orientation.Horizontal)
    sld.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    sld.setRange(ext_min if is_ext else norm_min, ext_max if is_ext else norm_max)
    sld.setValue(max(sld.minimum(), min(sld.maximum(), int(val))))

    lbl = QLabel(f"{sld.value()} {unit}".strip())
    lbl.setMinimumWidth(52)

    btn_ext = QPushButton("⚡")
    btn_ext.setCheckable(True)
    btn_ext.setChecked(is_ext)
    btn_ext.setFixedWidth(26)
    btn_ext.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    btn_ext.setToolTip(t("graphs.extreme_tip", min=ext_min, max=ext_max, unit=unit))

    def _on_ext_toggled(checked: bool) -> None:
        cur = sld.value()
        sld.blockSignals(True)
        sld.setRange(ext_min if checked else norm_min, ext_max if checked else norm_max)
        sld.setValue(max(sld.minimum(), min(sld.maximum(), cur)))
        sld.blockSignals(False)
        on_value_changed(sld.value(), lbl)

    btn_ext.toggled.connect(_on_ext_toggled)
    sld.valueChanged.connect(lambda v: on_value_changed(int(v), lbl))
    row.addWidget(sld, 1)
    row.addWidget(lbl)
    row.addWidget(btn_ext)
    return row, sld, lbl, btn_ext
