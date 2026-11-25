"""Ses Motoru & Efekt Stüdyosu sekmesi (sol yönlendirme + sağ Multi-Sample/FX alt sekmeleri)."""

from __future__ import annotations

from typing import Any, Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.ui.views.engine_routing_panel import EngineRoutingPanel
from src.ui.views.fx_rack_panel import FxRackPanel
from src.ui.views.sampler_settings_panel import SamplerSettingsPanel


class EngineStudioView(QWidget):
    """Ses motoru yönlendirme, Multi-Sample ayarları ve Pedalboard FX rafını birleştirir."""

    def __init__(
        self,
        sample_pack_path: str,
        pack_status: Dict[str, Any],
        sfz_path: str,
        midi_ports: List[str],
        fx_profiles: List[str],
        active_fx_profile: str,
        sampler_params: Dict[str, int],
        fx_params: Dict[str, int],
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        eng_splitter = QSplitter(Qt.Orientation.Horizontal)
        eng_splitter.setChildrenCollapsible(False)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.routing_panel = EngineRoutingPanel(
            sample_pack_path=sample_pack_path,
            pack_status=pack_status,
            sfz_path=sfz_path,
            midi_ports=midi_ports,
            fx_profiles=fx_profiles,
            active_fx_profile=active_fx_profile,
        )
        left_scroll.setWidget(self.routing_panel)

        self.right_subtabs = QTabWidget()
        self.right_subtabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        sampler_scroll = QScrollArea()
        sampler_scroll.setWidgetResizable(True)
        sampler_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.sampler_panel = SamplerSettingsPanel(sampler_params)
        sampler_scroll.setWidget(self.sampler_panel)

        fx_scroll = QScrollArea()
        fx_scroll.setWidgetResizable(True)
        fx_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.fx_panel = FxRackPanel(fx_params)
        fx_scroll.setWidget(self.fx_panel)

        self.right_subtabs.addTab(sampler_scroll, "🎹 1. Multi-Sample Piyano Ayarları")
        self.right_subtabs.addTab(fx_scroll, "🎛️ 2. Pedalboard Stüdyo Efektleri (Ortak DSP)")

        eng_splitter.addWidget(left_scroll)
        eng_splitter.addWidget(self.right_subtabs)
        eng_splitter.setStretchFactor(0, 1)
        eng_splitter.setStretchFactor(1, 2)
        tab_layout.addWidget(eng_splitter)
