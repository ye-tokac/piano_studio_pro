"""Top status, scene profile, metronome, live telemetry, and 3-pedal indicator bar."""

from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QResizeEvent
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSpinBox,
    QWidget,
    QWidgetAction,
)

from src.ui.widgets.pedal_indicator import PedalIndicatorWidget
from src.utils.i18n import t


class TopBarView(QWidget):
    """Scene profile selector, metronome, last note/chord readout, and responsive 3-pedal indicators."""

    profile_changed = pyqtSignal(str)
    save_profile_requested = pyqtSignal()
    delete_profile_requested = pyqtSignal()
    reset_default_requested = pyqtSignal()
    open_profiles_folder_requested = pyqtSignal()
    bpm_changed = pyqtSignal(int)
    signature_changed = pyqtSignal(str)
    metronome_toggled = pyqtSignal(bool)

    def __init__(
        self,
        profiles: List[str],
        initial_scale_pct: int = 100,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._ui_scale: float = max(0.75, float(initial_scale_pct) / 100.0)
        self._responsive_tier: str = "wide"
        self._metronome_active: bool = False

        top_bar = QHBoxLayout(self)
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(6)

        self.btn_top_bar_pin = QPushButton()
        self.btn_top_bar_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_top_bar_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold;")
        top_bar.addWidget(self.btn_top_bar_pin)

        self._build_scene_controls(top_bar, profiles)
        self._build_metronome_controls(top_bar)
        self._build_status_controls(top_bar)
        top_bar.addStretch(1)
        self._build_pedal_controls(top_bar)

        self.retranslate_ui()
        self.update_scale(self._ui_scale)

    def _create_group(self) -> Tuple[QFrame, QHBoxLayout]:
        frame = QFrame()
        frame.setObjectName("topBarGroup")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(4)
        return frame, layout

    def _build_scene_controls(self, parent_layout: QHBoxLayout, profiles: List[str]) -> None:
        grp, layout = self._create_group()
        self.lbl_scene = QLabel()
        layout.addWidget(self.lbl_scene)

        self.cmb_profile = QComboBox()
        self.cmb_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_profile.setMinimumWidth(84)
        self.cmb_profile.setMaximumWidth(140)
        self.cmb_profile.addItems(profiles)
        self.cmb_profile.currentTextChanged.connect(self.profile_changed.emit)
        layout.addWidget(self.cmb_profile)

        self.btn_add_prof = QPushButton("+")
        self.btn_add_prof.setFixedWidth(26)
        self.btn_add_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_add_prof.clicked.connect(self._open_add_scene_popup)
        layout.addWidget(self.btn_add_prof)

        self.scene_add_popup = QMenu(self)
        self.scene_add_popup.setStyleSheet(
            "QMenu { background-color: #1e1e24; border: 1px solid #454555; border-radius: 6px; padding: 2px; }"
        )
        popup_container = QWidget(self.scene_add_popup)
        popup_layout = QHBoxLayout(popup_container)
        popup_layout.setContentsMargins(6, 6, 6, 6)
        popup_layout.setSpacing(6)

        self.inp_new_profile = QLineEdit()
        self.inp_new_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_profile.setMinimumWidth(150)
        self.inp_new_profile.returnPressed.connect(self._submit_new_scene)
        popup_layout.addWidget(self.inp_new_profile)

        self.btn_save_prof = QPushButton()
        self.btn_save_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_save_prof.clicked.connect(self._submit_new_scene)
        popup_layout.addWidget(self.btn_save_prof)

        popup_action = QWidgetAction(self.scene_add_popup)
        popup_action.setDefaultWidget(popup_container)
        self.scene_add_popup.addAction(popup_action)

        self.btn_scene_menu = QPushButton("⋯")
        self.btn_scene_menu.setFixedWidth(26)
        self.btn_scene_menu.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scene_actions_menu = QMenu(self)
        self.scene_actions_menu.setStyleSheet(
            "QMenu { background-color: #1e1e24; border: 1px solid #454555; border-radius: 6px; padding: 4px; }"
            "QMenu::item { padding: 5px 12px; border-radius: 4px; }"
            "QMenu::item:selected { background-color: #0078d7; color: #ffffff; }"
        )
        self.act_delete_scene = QAction(self)
        self.act_delete_scene.triggered.connect(self.delete_profile_requested.emit)
        self.act_reset_default = QAction(self)
        self.act_reset_default.triggered.connect(self.reset_default_requested.emit)
        self.act_open_folder = QAction(self)
        self.act_open_folder.triggered.connect(self.open_profiles_folder_requested.emit)
        self.scene_actions_menu.addAction(self.act_delete_scene)
        self.scene_actions_menu.addAction(self.act_reset_default)
        self.scene_actions_menu.addAction(self.act_open_folder)
        self.btn_scene_menu.clicked.connect(self._open_scene_actions_menu)
        layout.addWidget(self.btn_scene_menu)

        parent_layout.addWidget(grp)

    def _build_metronome_controls(self, parent_layout: QHBoxLayout) -> None:
        grp, layout = self._create_group()
        self.btn_metro_toggle = QPushButton()
        self.btn_metro_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_metro_toggle.setCheckable(True)
        self.btn_metro_toggle.clicked.connect(self.metronome_toggled.emit)
        layout.addWidget(self.btn_metro_toggle)

        self.spn_bpm = QSpinBox()
        self.spn_bpm.setRange(30, 300)
        self.spn_bpm.setValue(120)
        self.spn_bpm.setSuffix(" BPM")
        self.spn_bpm.setMaximumWidth(80)
        self.spn_bpm.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_bpm.valueChanged.connect(self.bpm_changed.emit)
        layout.addWidget(self.spn_bpm)

        self.cmb_signature = QComboBox()
        self.cmb_signature.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_signature.setMaximumWidth(56)
        self.cmb_signature.addItems(["4/4", "3/4", "2/4", "6/8", "5/4", "7/8"])
        self.cmb_signature.currentTextChanged.connect(self.signature_changed.emit)
        layout.addWidget(self.cmb_signature)

        self.lbl_metro_beat = QLabel()
        self.lbl_metro_beat.setStyleSheet("font-weight: bold; color: #06d6a0; min-width: 28px;")
        layout.addWidget(self.lbl_metro_beat)

        parent_layout.addWidget(grp)

    def _build_status_controls(self, parent_layout: QHBoxLayout) -> None:
        # Objects kept invisible for background references
        self.lbl_driver_badge = QLabel("")
        self.lbl_driver_badge.setVisible(False)
        self.btn_focus_mode = QPushButton("")
        self.btn_focus_mode.setVisible(False)

        grp, layout = self._create_group()
        self.lbl_last_note = QLabel("Last: --- | Vel: ---")
        self.lbl_last_note.setStyleSheet("color: #ffd166; font-weight: bold;")
        layout.addWidget(self.lbl_last_note)

        self.lbl_live_chord = QLabel("🎶 Chord: ---")
        self.lbl_live_chord.setStyleSheet(
            "background-color: #1c1c26; color: #48cae4; font-weight: bold; "
            "padding: 2px 8px; border: 1px solid #353548; border-radius: 4px;"
        )
        layout.addWidget(self.lbl_live_chord)
        parent_layout.addWidget(grp)

    def _build_pedal_controls(self, parent_layout: QHBoxLayout) -> None:
        grp, layout = self._create_group()
        layout.setSpacing(4)
        self.lbl_pedals: Dict[str, PedalIndicatorWidget] = {}
        for p_key, p_title, p_short in [
            ("soft", "UNA CORDA", "UC"),
            ("sostenuto", "SOSTENUTO", "SOS"),
            ("sustain", "SUSTAIN", "SUS"),
        ]:
            lbl = PedalIndicatorWidget(p_title, p_short)
            layout.addWidget(lbl)
            self.lbl_pedals[p_key] = lbl
        parent_layout.addWidget(grp)

    def _open_add_scene_popup(self) -> None:
        anchor = self.btn_add_prof.mapToGlobal(QPoint(0, self.btn_add_prof.height() + 2))
        self.scene_add_popup.popup(anchor)
        self.inp_new_profile.setFocus()
        self.inp_new_profile.selectAll()

    def _open_scene_actions_menu(self) -> None:
        anchor = self.btn_scene_menu.mapToGlobal(QPoint(0, self.btn_scene_menu.height() + 2))
        self.scene_actions_menu.popup(anchor)

    def _submit_new_scene(self) -> None:
        self.scene_add_popup.close()
        self.save_profile_requested.emit()

    def set_metronome_active(self, active: bool) -> None:
        """Update metronome running state and refresh button presentation."""
        self._metronome_active = bool(active)
        self.btn_metro_toggle.setChecked(self._metronome_active)
        self._refresh_metronome_button()
        self.lbl_metro_beat.setVisible(self._responsive_tier != "narrow" or self._metronome_active)

    def _refresh_metronome_button(self) -> None:
        if self._responsive_tier == "wide":
            key = "top_bar.metro_stop" if self._metronome_active else "top_bar.metro_start"
            self.btn_metro_toggle.setText(t(key))
        else:
            self.btn_metro_toggle.setText("⏹" if self._metronome_active else "🥁")

    def update_scale(self, scale: float) -> None:
        """Apply UI scale to pedal badges and recompute responsive tier."""
        self._ui_scale = max(0.75, float(scale))
        self.apply_responsive_layout(self.width())

    def apply_responsive_layout(self, width: Optional[int] = None) -> None:
        """Switch top bar elements between wide, compact, and narrow tiers based on effective width."""
        raw_w = self.width() if width is None else int(width)
        if raw_w <= 0:
            tier = "wide"
        else:
            effective_w = raw_w / self._ui_scale
            if effective_w >= 1180:
                tier = "wide"
            elif effective_w >= 980:
                tier = "compact"
            else:
                tier = "narrow"

        self._responsive_tier = tier
        is_compact = tier in ("compact", "narrow")
        self.lbl_scene.setVisible(not is_compact)
        self._refresh_metronome_button()
        self.lbl_metro_beat.setVisible(tier != "narrow" or self._metronome_active)
        for pw in self.lbl_pedals.values():
            pw.set_compact(is_compact, self._ui_scale)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.apply_responsive_layout(event.size().width())

    def retranslate_ui(self) -> None:
        """Update top bar labels, placeholders, menu actions, and button texts for the active language."""
        self.btn_top_bar_pin.setText(t("common.pin"))
        self.lbl_scene.setText(t("top_bar.scene"))
        self.btn_add_prof.setToolTip(t("top_bar.add_scene_tooltip"))
        self.inp_new_profile.setPlaceholderText(t("top_bar.new_scene_placeholder"))
        self.btn_save_prof.setText(t("common.save"))
        self.btn_scene_menu.setToolTip(t("top_bar.scene_menu_tooltip"))
        self.act_delete_scene.setText(f"🗑️ {t('top_bar.delete_scene')}")
        self.act_reset_default.setText(t("common.reset_icon"))
        self.act_open_folder.setText(f"📂 {t('top_bar.open_folder')}")
        self.btn_metro_toggle.setToolTip(t("top_bar.metro_tooltip"))
        self._refresh_metronome_button()
        if "-" in self.lbl_metro_beat.text() or not self.lbl_metro_beat.text():
            self.lbl_metro_beat.setText(t("top_bar.metro_beat_empty"))
        if "---" in self.lbl_last_note.text() or not self.lbl_last_note.text():
            self.lbl_last_note.setText(t("top_bar.last_note_empty"))
        if "---" in self.lbl_live_chord.text() or not self.lbl_live_chord.text():
            self.lbl_live_chord.setText(t("top_bar.live_chord_empty"))
