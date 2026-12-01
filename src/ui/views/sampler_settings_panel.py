"""Multi-Sample piano engine real-time tone, envelope, and stereo perspective settings panel."""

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
from src.utils.i18n import t
from src.utils.ui_specs import SAMPLER_SLIDERS, SamplerSliderSpec


class SamplerSettingsPanel(QWidget):
    """Lightweight real-time tone/envelope/stereo controls for the Multi-Sample piano engine."""

    param_changed = pyqtSignal(str, int)
    perspective_changed = pyqtSignal(int)
    test_stereo_stage_requested = pyqtSignal()
    reset_sampler_requested = pyqtSignal()

    def __init__(self, sampler_params: Dict[str, int], parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(420)
        self._sampler_params = sampler_params
        self.sampler_sliders: Dict[str, Tuple[QSlider, QLabel, str]] = {}
        self._slider_title_labels: Dict[str, QLabel] = {}

        root_vl = QVBoxLayout(self)

        self.grp_main = QGroupBox()
        fl_main = QFormLayout(self.grp_main)
        for spec in SAMPLER_SLIDERS:
            self._add_slider(fl_main, spec)

        self._add_perspective_row(fl_main)
        root_vl.addWidget(self.grp_main)

        self.grp_info = QGroupBox()
        vl_info = QVBoxLayout(self.grp_info)
        self.lbl_info = QLabel()
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet("color: #8ecae6; font-size: 12px;")
        vl_info.addWidget(self.lbl_info)

        self.btn_reset = QPushButton()
        self.btn_reset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reset.clicked.connect(self.reset_sampler_requested.emit)
        vl_info.addWidget(self.btn_reset)
        root_vl.addWidget(self.grp_info)
        root_vl.addStretch()
        self.retranslate_ui()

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
        sld.setToolTip(f"💡 Double-Click: Reset to Default ({def_val} {unit})")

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
        self._slider_title_labels[key] = lbl_title

    def _add_perspective_row(self, form: QFormLayout) -> None:
        hl_persp = QHBoxLayout()
        hl_persp.setSpacing(6)
        self.cmb_stereo_perspective = QComboBox()
        self.cmb_stereo_perspective.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_stereo_perspective.addItems(["", ""])
        saved_persp = int(self._sampler_params.get("stereo_perspective", 0))
        self.cmb_stereo_perspective.setCurrentIndex(1 if saved_persp == 1 else 0)
        self.cmb_stereo_perspective.setProperty("default_val", 0)
        self.cmb_stereo_perspective.currentIndexChanged.connect(self.perspective_changed.emit)
        hl_persp.addWidget(self.cmb_stereo_perspective, 1)

        self.btn_test_stage = QPushButton()
        self.btn_test_stage.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_test_stage.setStyleSheet("background-color: #3a506b; color: white; font-weight: bold;")
        self.btn_test_stage.clicked.connect(self.test_stereo_stage_requested.emit)
        hl_persp.addWidget(self.btn_test_stage)

        self.lbl_perspective = QLabel()
        self.lbl_perspective.setProperty("linked_control", self.cmb_stereo_perspective)
        form.addRow(self.lbl_perspective, hl_persp)

    def retranslate_ui(self) -> None:
        """Update Multi-Sample settings panel texts for the active language."""
        self.grp_main.setTitle(t("sampler.main_group"))
        self.grp_info.setTitle(t("sampler.info_group"))
        self.lbl_info.setText(t("sampler.info_text"))
        self.btn_reset.setText(t("sampler.reset"))
        self.lbl_perspective.setText(t("sampler.perspective"))
        self.cmb_stereo_perspective.setItemText(0, t("sampler.perspective_0"))
        self.cmb_stereo_perspective.setItemText(1, t("sampler.perspective_1"))
        self.btn_test_stage.setText(t("sampler.test_stage"))
        for key, lbl in self._slider_title_labels.items():
            lbl.setText(t(f"sampler.sliders.{key}"))
        for key, (sld, _val_lbl, unit) in self.sampler_sliders.items():
            def_val = int(DEFAULT_SAMPLER_PARAMS.get(key, 100))
            sld.setToolTip(t("sampler.double_click_tip", val=def_val, unit=unit))

    def apply_params_dict(self, params: Dict[str, int]) -> None:
        """Apply the given multi-sample parameter dictionary to all sliders and controls."""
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
