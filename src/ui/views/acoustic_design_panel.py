"""Fiziksel piyano akustiği, stereo perspektif ve mekanik tasarım sürgüleri paneli."""

from typing import Dict, Tuple

import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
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

from src.ui.widgets.fx_graphs import InteractiveXYPadWidget
from src.utils.constants import DEFAULT_ACOUSTIC_PARAMS
from src.utils.ui_specs import (
    ACOUSTIC_ENV_SLIDERS,
    ACOUSTIC_MECH_SLIDERS,
    ACOUSTIC_TONE_SLIDERS,
    AcousticSliderSpec,
)


class AcousticDesignPanel(QWidget):
    """Tel, zarf, stereo sahne ve mekanik tasarım parametre sürgüleri."""

    param_changed = pyqtSignal(str, int, bool)  # key, value, realtime_only
    perspective_changed = pyqtSignal(int)
    test_stereo_stage_requested = pyqtSignal()

    def __init__(self, acoustic_params: Dict[str, int], parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(440)
        self._acoustic_params = acoustic_params
        self.synth_sliders: Dict[str, Tuple] = {}

        right_vl = QVBoxLayout(self)

        grp_tone = QGroupBox("1. Tel, Gövde ve Tını (Timbre) Şekillendirici (Eksiye Çekilebilir)")
        fl_tone = QFormLayout(grp_tone)
        for spec in ACOUSTIC_TONE_SLIDERS:
            self._add_param_slider(fl_tone, spec)

        grp_env = QGroupBox("2. Zarf ve Yankı (Fiziksel Motor)")
        fl_env = QFormLayout(grp_env)
        for spec in ACOUSTIC_ENV_SLIDERS:
            self._add_param_slider(fl_env, spec)

        grp_mech = QGroupBox("3. Akustik Sahne Genişliği, Perspektif & Mekanik Tasarım")
        fl_mech = QFormLayout(grp_mech)
        self._add_perspective_row(fl_mech)
        for spec in ACOUSTIC_MECH_SLIDERS:
            self._add_param_slider(fl_mech, spec)

        self.stage_xy_pad = InteractiveXYPadWidget(
            self._acoustic_params,
            "pan_curve_tilt",
            "stereo_width",
            (-50, 50),
            (0, 100),
            "🪑 2B Akustik Sahne & Perspektif Pad'i",
            "Eksen",
            "Genişlik",
            DEFAULT_ACOUSTIC_PARAMS,
            QColor(255, 209, 102),
        )
        self.stage_xy_pad.params_changed.connect(self._on_stage_xy)
        fl_mech.addRow(self.stage_xy_pad)

        right_vl.addWidget(grp_tone)
        right_vl.addWidget(grp_env)
        right_vl.addWidget(grp_mech)
        right_vl.addStretch()

    def _add_perspective_row(self, fl_mech: QFormLayout) -> None:
        hl_persp = QHBoxLayout()
        hl_persp.setSpacing(6)
        self.cmb_stereo_perspective = QComboBox()
        self.cmb_stereo_perspective.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_stereo_perspective.addItems([
            "🎹 Piyanist Perspektifi (Baslar Soldan ↔ Tizler Sağdan)",
            "🎟️ İzleyici Perspektifi (Baslar Sağdan ↔ Tizler Soldan)",
        ])
        saved_persp = int(self._acoustic_params.get("stereo_perspective", 0))
        self.cmb_stereo_perspective.setCurrentIndex(1 if saved_persp == 1 else 0)
        self.cmb_stereo_perspective.setProperty("default_val", 0)
        self.cmb_stereo_perspective.setToolTip("💡 Çift Tıkla: Piyanist Perspektifine Dön")
        self.cmb_stereo_perspective.currentIndexChanged.connect(self.perspective_changed.emit)
        hl_persp.addWidget(self.cmb_stereo_perspective, 1)

        btn_test_stage = QPushButton("🔊 Sahneyi Test Et (Bas ➔ Tiz)")
        btn_test_stage.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_test_stage.setStyleSheet("background-color: #3a506b; color: white; font-weight: bold;")
        btn_test_stage.setToolTip(
            "Sol/Sağ sahne yerleşimini duymak için Bas (A1) -> Orta (C4) -> Tiz (C7) sırasıyla çalar"
        )
        btn_test_stage.clicked.connect(self.test_stereo_stage_requested.emit)
        hl_persp.addWidget(btn_test_stage)

        lbl_persp_title = QLabel("Dinleme Perspektifi (Sahne Yönü):")
        lbl_persp_title.setProperty("linked_control", self.cmb_stereo_perspective)
        fl_mech.addRow(lbl_persp_title, hl_persp)

    def _add_param_slider(self, form_layout: QFormLayout, spec: AcousticSliderSpec) -> None:
        key, title, norm_min, norm_max, ext_min, ext_max, unit, realtime_only = spec
        def_val = DEFAULT_ACOUSTIC_PARAMS.get(key, 50)
        val = self._acoustic_params.get(key, def_val)
        is_initially_ext = val < norm_min or val > norm_max
        curr_min = ext_min if is_initially_ext else norm_min
        curr_max = ext_max if is_initially_ext else norm_max

        hl = QHBoxLayout()
        hl.setSpacing(4)
        sld = QSlider(Qt.Orientation.Horizontal)
        sld.setRange(curr_min, curr_max)
        sld.setValue(int(np.clip(val, curr_min, curr_max)))
        sld.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        lbl_val = QLabel(f"{sld.value()} {unit}")
        lbl_val.setMinimumWidth(72)
        lbl_val.setStyleSheet("color: #ffd166; font-weight: bold;")

        btn_ext = QPushButton("🔥")
        btn_ext.setCheckable(True)
        btn_ext.setChecked(is_initially_ext)
        btn_ext.setFixedWidth(34)
        btn_ext.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_ext.setToolTip(
            f"Ekstrem Sınırları Aç! (Normal: [{norm_min}, {norm_max}]{unit} -> Ekstrem: [{ext_min}, {ext_max}]{unit})"
        )
        btn_ext.setStyleSheet(
            "QPushButton { background-color: #282832; border: 1px solid #454555; padding: 2px; } "
            "QPushButton:checked { background-color: #d62828; color: #fff; border: 1px solid #fcbf49; font-weight: bold; }"
        )

        sld.setProperty("default_val", def_val)
        sld.setProperty("norm_min", norm_min)
        sld.setProperty("norm_max", norm_max)
        sld.setProperty("ext_button", btn_ext)
        sld.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

        lbl_val.setProperty("linked_control", sld)
        lbl_val.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

        def on_change(v: int, k: str = key, l: QLabel = lbl_val, u: str = unit, rt: bool = realtime_only) -> None:
            l.setText(f"{v} {u}")
            self.param_changed.emit(k, int(v), rt)

        def on_toggle_ext(
            checked: bool,
            s: QSlider = sld,
            nmin: int = norm_min,
            nmax: int = norm_max,
            emin: int = ext_min,
            emax: int = ext_max,
        ) -> None:
            new_min = emin if checked else nmin
            new_max = emax if checked else nmax
            if not checked:
                if s.value() > nmax:
                    s.setValue(nmax)
                elif s.value() < nmin:
                    s.setValue(nmin)
            s.setRange(new_min, new_max)

        sld.valueChanged.connect(on_change)
        btn_ext.toggled.connect(on_toggle_ext)

        lbl_title = QLabel(title)
        lbl_title.setProperty("linked_control", sld)
        lbl_title.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

        hl.addWidget(sld, 1)
        hl.addWidget(lbl_val)
        hl.addWidget(btn_ext)
        form_layout.addRow(lbl_title, hl)
        self.synth_sliders[key] = (sld, lbl_val, unit, btn_ext, norm_min, norm_max, ext_min, ext_max)

    def _on_stage_xy(self, key: str, val: int) -> None:
        if key in self.synth_sliders:
            self.synth_sliders[key][0].setValue(val)

    def set_all_extreme(self, checked: bool) -> None:
        for item in self.synth_sliders.values():
            item[3].setChecked(bool(checked))

    def apply_params_dict(self, params: Dict[str, int]) -> None:
        """Verilen akustik parametre sözlüğünü tüm sürgü ve kontrollere uygular."""
        for key, (sld, lbl, unit, btn_ext, nmin, nmax, emin, emax) in self.synth_sliders.items():
            val = int(params.get(key, DEFAULT_ACOUSTIC_PARAMS.get(key, 50)))
            needs_ext = val < nmin or val > nmax
            btn_ext.blockSignals(True)
            btn_ext.setChecked(needs_ext)
            btn_ext.blockSignals(False)
            sld.blockSignals(True)
            sld.setRange(emin if needs_ext else nmin, emax if needs_ext else nmax)
            sld.setValue(int(np.clip(val, sld.minimum(), sld.maximum())))
            sld.blockSignals(False)
            lbl.setText(f"{sld.value()} {unit}")
        persp = int(params.get("stereo_perspective", 0))
        self.cmb_stereo_perspective.blockSignals(True)
        self.cmb_stereo_perspective.setCurrentIndex(1 if persp == 1 else 0)
        self.cmb_stereo_perspective.blockSignals(False)
        self.stage_xy_pad.update()
