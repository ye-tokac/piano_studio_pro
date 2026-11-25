"""Multi-Sample piyano motoru gerçek zamanlı ton, zarf ve stereo perspektif ayar paneli."""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.utils.constants import DEFAULT_SAMPLER_PARAMS
from src.utils.ui_specs import SAMPLER_SLIDERS, SamplerSliderSpec


class SamplerSettingsPanel(QWidget):
    """Multi-Sample piyano motoru için hafif, gerçek zamanlı ton/zarf/stereo kontrolleri."""

    param_changed = pyqtSignal(str, int)
    perspective_changed = pyqtSignal(int)
    test_stereo_stage_requested = pyqtSignal()
    reset_sampler_requested = pyqtSignal()

    def __init__(self, sampler_params: Dict[str, int], parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(420)
        self._sampler_params = sampler_params
        self.sampler_sliders: Dict[str, Tuple[QSlider, QLabel, str]] = {}

        root_vl = QVBoxLayout(self)

        grp_main = QGroupBox("🎹 Multi-Sample Piyano — Gerçek Zamanlı Ses & Zarf Ayarları")
        fl_main = QFormLayout(grp_main)
        for spec in SAMPLER_SLIDERS:
            self._add_slider(fl_main, spec)

        self._add_perspective_row(fl_main)
        root_vl.addWidget(grp_main)

        grp_info = QGroupBox("ℹ️ Mekanik Sesler & Akustik Not")
        vl_info = QVBoxLayout(grp_info)
        lbl_info = QLabel(
            "Eski sentetik fiziksel sentezleyici ve sentetik mekanik sesler kaldırıldı.\n"
            "bitKlavier Grand ses paketi indirildikten sonra gerçek Steinway D pedal ve\n"
            "tuş bırakma (hammer release) mekanik sesleri doğrudan bu motora eklenecektir."
        )
        lbl_info.setWordWrap(True)
        lbl_info.setStyleSheet("color: #8ecae6; font-size: 12px;")
        vl_info.addWidget(lbl_info)

        btn_reset = QPushButton("🔄 Multi-Sample Ayarlarını Varsayılana Sıfırla")
        btn_reset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset.clicked.connect(self.reset_sampler_requested.emit)
        vl_info.addWidget(btn_reset)
        root_vl.addWidget(grp_info)
        root_vl.addStretch()

    def _add_slider(self, form: QFormLayout, spec: SamplerSliderSpec) -> None:
        key, title, min_v, max_v, unit = spec
        def_val = int(DEFAULT_SAMPLER_PARAMS.get(key, 100))
        val = int(self._sampler_params.get(key, def_val))

        hl = QHBoxLayout()
        hl.setSpacing(6)
        sld = QSlider(Qt.Orientation.Horizontal)
        sld.setRange(min_v, max_v)
        sld.setValue(int(np.clip(val, min_v, max_v)))
        sld.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        sld.setProperty("default_val", def_val)
        sld.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

        lbl_val = QLabel(f"{sld.value()} {unit}")
        lbl_val.setMinimumWidth(68)
        lbl_val.setStyleSheet("color: #ffd166; font-weight: bold;")
        lbl_val.setProperty("linked_control", sld)

        def on_change(v: int, k: str = key, lbl: QLabel = lbl_val, u: str = unit) -> None:
            lbl.setText(f"{v} {u}")
            self.param_changed.emit(k, int(v))

        sld.valueChanged.connect(on_change)

        lbl_title = QLabel(title)
        lbl_title.setProperty("linked_control", sld)
        hl.addWidget(sld, 1)
        hl.addWidget(lbl_val)
        form.addRow(lbl_title, hl)
        self.sampler_sliders[key] = (sld, lbl_val, unit)

    def _add_perspective_row(self, form: QFormLayout) -> None:
        hl_persp = QHBoxLayout()
        hl_persp.setSpacing(6)
        self.cmb_stereo_perspective = QComboBox()
        self.cmb_stereo_perspective.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_stereo_perspective.addItems([
            "🎹 Piyanist Perspektifi (Baslar Soldan ↔ Tizler Sağdan)",
            "🎟️ İzleyici Perspektifi (Baslar Sağdan ↔ Tizler Soldan)",
        ])
        saved_persp = int(self._sampler_params.get("stereo_perspective", 0))
        self.cmb_stereo_perspective.setCurrentIndex(1 if saved_persp == 1 else 0)
        self.cmb_stereo_perspective.setProperty("default_val", 0)
        self.cmb_stereo_perspective.currentIndexChanged.connect(self.perspective_changed.emit)
        hl_persp.addWidget(self.cmb_stereo_perspective, 1)

        btn_test_stage = QPushButton("🔊 Sahneyi Test Et (Bas ➔ Tiz)")
        btn_test_stage.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_test_stage.setStyleSheet("background-color: #3a506b; color: white; font-weight: bold;")
        btn_test_stage.clicked.connect(self.test_stereo_stage_requested.emit)
        hl_persp.addWidget(btn_test_stage)

        lbl_title = QLabel("Dinleme Perspektifi (Sahne Yönü):")
        lbl_title.setProperty("linked_control", self.cmb_stereo_perspective)
        form.addRow(lbl_title, hl_persp)

    def apply_params_dict(self, params: Dict[str, int]) -> None:
        """Verilen multi-sample parametre sözlüğünü tüm sürgü ve kontrollere uygular."""
        for key, (sld, lbl, unit) in self.sampler_sliders.items():
            val = int(params.get(key, DEFAULT_SAMPLER_PARAMS.get(key, 100)))
            sld.blockSignals(True)
            sld.setValue(int(np.clip(val, sld.minimum(), sld.maximum())))
            sld.blockSignals(False)
            lbl.setText(f"{sld.value()} {unit}")
        persp = int(params.get("stereo_perspective", 0))
        self.cmb_stereo_perspective.blockSignals(True)
        self.cmb_stereo_perspective.setCurrentIndex(1 if persp == 1 else 0)
        self.cmb_stereo_perspective.blockSignals(False)
