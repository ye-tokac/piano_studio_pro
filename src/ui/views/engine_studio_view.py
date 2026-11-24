"""Ses Motoru & Efekt Stüdyosu sekmesi (sol yönlendirme + sağ akustik/FX alt sekmeleri)."""

from typing import Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.ui.views.acoustic_design_panel import AcousticDesignPanel
from src.ui.views.engine_routing_panel import EngineRoutingPanel
from src.ui.views.fx_rack_panel import FxRackPanel


class EngineStudioView(QWidget):
    """Ses motoru yönlendirme, fiziksel akustik tasarım ve Pedalboard FX rafını birleştirir."""

    def __init__(
        self,
        sfz_path: str,
        midi_ports: List[str],
        sound_profiles: List[str],
        active_sound_profile: str,
        fx_profiles: List[str],
        active_fx_profile: str,
        has_v2: bool,
        v2_enabled: bool,
        acoustic_params: Dict[str, int],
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
            sfz_path=sfz_path,
            midi_ports=midi_ports,
            sound_profiles=sound_profiles,
            active_sound_profile=active_sound_profile,
            fx_profiles=fx_profiles,
            active_fx_profile=active_fx_profile,
            has_v2=has_v2,
            v2_enabled=v2_enabled,
        )
        left_scroll.setWidget(self.routing_panel)

        self.right_subtabs = QTabWidget()
        self.right_subtabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        phys_scroll = QScrollArea()
        phys_scroll.setWidgetResizable(True)
        phys_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.acoustic_panel = AcousticDesignPanel(acoustic_params)
        phys_scroll.setWidget(self.acoustic_panel)

        fx_scroll = QScrollArea()
        fx_scroll.setWidgetResizable(True)
        fx_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.fx_panel = FxRackPanel(fx_params)
        fx_scroll.setWidget(self.fx_panel)

        self.right_subtabs.addTab(phys_scroll, "🎹 1. Fiziksel Piyano & Mekanik Tasarım")
        self.right_subtabs.addTab(fx_scroll, "🎛️ 2. Pedalboard Stüdyo Efektleri (Ortak DSP)")

        eng_splitter.addWidget(left_scroll)
        eng_splitter.addWidget(self.right_subtabs)
        eng_splitter.setStretchFactor(0, 1)
        eng_splitter.setStretchFactor(1, 2)
        tab_layout.addWidget(eng_splitter)
