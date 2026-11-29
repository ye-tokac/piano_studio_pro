"""Spotify Pedalboard efekt grafikleri ve bildirimsel sürgü/anahtar rafı paneli."""

from typing import Dict, Tuple

import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.ui.widgets.fx_graphs import (
    InteractiveCompressorGraphWidget,
    InteractiveEQGraphWidget,
    InteractiveXYPadWidget,
)
from src.ui.widgets.slider_factory import format_fx_value
from src.utils.constants import DEFAULT_PEDALBOARD_FX_PARAMS
from src.utils.i18n import t
from src.utils.ui_specs import FX_RACK_GROUPS, FxSliderSpec


class FxRackPanel(QWidget):
    """Pedalboard EQ/Compressor/XY grafikleri ve tüm efekt sürgülerini barındıran panel."""

    fx_param_changed = pyqtSignal(str, int)
    reset_fx_requested = pyqtSignal()

    def __init__(self, fx_params: Dict[str, int], parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(440)
        self._fx_params = fx_params
        self.fx_sliders: Dict[str, Tuple[QSlider, QLabel, str, float]] = {}
        self.fx_checkboxes: Dict[str, QCheckBox] = {}
        self._fx_groups: list[QGroupBox] = []
        self._fx_slider_labels: Dict[str, QLabel] = {}

        fx_vl = QVBoxLayout(self)
        fx_vl.addWidget(self._build_graphs_group())

        for group_title, sub_blocks in FX_RACK_GROUPS:
            grp = QGroupBox(group_title)
            self._fx_groups.append(grp)
            vl_g = QVBoxLayout(grp)
            for checkboxes, sliders in sub_blocks:
                for ck_key, ck_title in checkboxes:
                    self._add_fx_checkbox(vl_g, ck_key, ck_title)
                if sliders:
                    fl = QFormLayout()
                    for spec in sliders:
                        self._add_fx_slider(fl, spec)
                    vl_g.addLayout(fl)
            fx_vl.addWidget(grp)

        fx_vl.addStretch()
        self.retranslate_ui()

    def _build_graphs_group(self) -> QGroupBox:
        self.grp_fx_graphs = QGroupBox()
        vl_fxg = QVBoxLayout(self.grp_fx_graphs)

        self.eq_graph_widget = InteractiveEQGraphWidget(self._fx_params)
        vl_fxg.addWidget(self.eq_graph_widget)

        hl_sub_graphs = QHBoxLayout()
        self.comp_graph_widget = InteractiveCompressorGraphWidget(self._fx_params)
        self.reverb_xy_pad = InteractiveXYPadWidget(
            self._fx_params,
            "reverb_room_size",
            "reverb_wet_level",
            (0, 100),
            (0, 100),
            t("fx.reverb_pad"),
            t("fx.reverb_room"),
            "Wet %",
            DEFAULT_PEDALBOARD_FX_PARAMS,
            QColor(72, 202, 228),
        )
        self.delay_xy_pad = InteractiveXYPadWidget(
            self._fx_params,
            "delay_seconds_ms",
            "delay_mix",
            (20, 2000),
            (0, 100),
            t("fx.delay_pad"),
            "ms",
            "Mix %",
            DEFAULT_PEDALBOARD_FX_PARAMS,
            QColor(155, 93, 229),
        )
        hl_sub_graphs.addWidget(self.comp_graph_widget, 1)
        hl_sub_graphs.addWidget(self.reverb_xy_pad, 1)
        hl_sub_graphs.addWidget(self.delay_xy_pad, 1)
        vl_fxg.addLayout(hl_sub_graphs)

        for graph in (self.eq_graph_widget, self.comp_graph_widget, self.reverb_xy_pad, self.delay_xy_pad):
            graph.params_changed.connect(self._sync_fx_graph_to_slider)

        hl_graphs_ctrl = QHBoxLayout()
        self.btn_reset_graphs = QPushButton()
        self.btn_reset_graphs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reset_graphs.setStyleSheet("background-color: #2b2b36; color: #ffb703; font-weight: bold; padding: 6px;")
        self.btn_reset_graphs.clicked.connect(self.reset_fx_requested.emit)
        hl_graphs_ctrl.addStretch()
        hl_graphs_ctrl.addWidget(self.btn_reset_graphs)
        vl_fxg.addLayout(hl_graphs_ctrl)
        return self.grp_fx_graphs

    def _sync_fx_graph_to_slider(self, key: str, val: int) -> None:
        if key in self.fx_sliders:
            self.fx_sliders[key][0].setValue(int(val))

    def _add_fx_checkbox(self, parent_layout: QVBoxLayout, key: str, title: str) -> QCheckBox:
        def_v = int(DEFAULT_PEDALBOARD_FX_PARAMS.get(key, 1))
        curr_v = int(self._fx_params.get(key, def_v))
        chk = QCheckBox(title)
        chk.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        chk.setChecked(bool(curr_v))
        chk.setProperty("default_val", bool(def_v))
        chk.setStyleSheet("color: #06d6a0; font-weight: bold;")
        chk.toggled.connect(lambda checked, k=key: self.fx_param_changed.emit(k, 1 if checked else 0))
        parent_layout.addWidget(chk)
        self.fx_checkboxes[key] = chk
        return chk

    def _add_fx_slider(self, form_layout: QFormLayout, spec: FxSliderSpec) -> None:
        key, title, min_v, max_v, unit, scale = spec
        def_val = int(DEFAULT_PEDALBOARD_FX_PARAMS.get(key, 0))
        val = int(self._fx_params.get(key, def_val))
        hl = QHBoxLayout()
        hl.setSpacing(6)
        sld = QSlider(Qt.Orientation.Horizontal)
        sld.setRange(min_v, max_v)
        sld.setValue(int(np.clip(val, min_v, max_v)))
        sld.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        lbl_val = QLabel(format_fx_value(sld.value(), scale, unit))
        lbl_val.setMinimumWidth(82)
        lbl_val.setStyleSheet("color: #48cae4; font-weight: bold;")

        sld.setProperty("default_val", def_val)
        sld.setProperty("norm_min", min_v)
        sld.setProperty("norm_max", max_v)
        lbl_val.setProperty("linked_control", sld)

        def on_fx_slide(v: int, k: str = key, l: QLabel = lbl_val, u: str = unit, sc: float = scale) -> None:
            l.setText(format_fx_value(v, sc, u))
            self.fx_param_changed.emit(k, int(v))

        sld.valueChanged.connect(on_fx_slide)
        lbl_title = QLabel(title)
        lbl_title.setProperty("linked_control", sld)
        hl.addWidget(sld, 1)
        hl.addWidget(lbl_val)
        form_layout.addRow(lbl_title, hl)
        self.fx_sliders[key] = (sld, lbl_val, unit, scale)
        self._fx_slider_labels[key] = lbl_title

    def retranslate_ui(self) -> None:
        """Pedalboard FX rafı başlık, onay kutusu ve sürgü etiketlerini aktif dile göre günceller."""
        self.grp_fx_graphs.setTitle(t("fx.graphs_group"))
        self.btn_reset_graphs.setText(t("fx.reset_graphs"))
        self.reverb_xy_pad.title = t("fx.reverb_pad")
        self.reverb_xy_pad.xlbl = t("fx.reverb_room")
        self.delay_xy_pad.title = t("fx.delay_pad")
        for idx, grp in enumerate(self._fx_groups):
            grp.setTitle(t(f"fx.groups.{idx}"))
        for key, chk in self.fx_checkboxes.items():
            chk.setText(t(f"fx.checkboxes.{key}"))
        for key, lbl in self._fx_slider_labels.items():
            lbl.setText(t(f"fx.sliders.{key}"))
        self.refresh_graphs()

    def apply_params_dict(self, params: Dict[str, int]) -> None:
        """Verilen FX parametre sözlüğünü tüm onay kutularına, sürgülere ve grafiklere uygular."""
        for key, chk in self.fx_checkboxes.items():
            chk.blockSignals(True)
            chk.setChecked(bool(params.get(key, DEFAULT_PEDALBOARD_FX_PARAMS.get(key, 0))))
            chk.blockSignals(False)
        for key, (sld, lbl, unit, scale) in self.fx_sliders.items():
            val = int(params.get(key, DEFAULT_PEDALBOARD_FX_PARAMS.get(key, 0)))
            sld.blockSignals(True)
            sld.setValue(int(np.clip(val, sld.minimum(), sld.maximum())))
            sld.blockSignals(False)
            lbl.setText(format_fx_value(sld.value(), scale, unit))
        self.refresh_graphs()

    def refresh_graphs(self) -> None:
        for graph in (self.eq_graph_widget, self.comp_graph_widget, self.reverb_xy_pad, self.delay_xy_pad):
            graph.update()
