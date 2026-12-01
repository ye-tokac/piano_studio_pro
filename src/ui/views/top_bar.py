"""Top status, scene profile, metronome, UI scale, and 3-pedal indicator bar."""

from typing import Dict, List

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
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
from src.utils.i18n import available_languages, t


class TopBarView(QWidget):
    """Scene profile selector, metronome, UI scale, last note/chord readout, and 3 pedal indicators."""

    profile_changed = pyqtSignal(str)
    save_profile_requested = pyqtSignal()
    delete_profile_requested = pyqtSignal()
    reset_default_requested = pyqtSignal()
    open_profiles_folder_requested = pyqtSignal()
    bpm_changed = pyqtSignal(int)
    signature_changed = pyqtSignal(str)
    metronome_toggled = pyqtSignal(bool)
    scale_delta_requested = pyqtSignal(int)
    scale_value_changed = pyqtSignal(int)
    language_changed = pyqtSignal(str)

    def __init__(
        self,
        profiles: List[str],
        initial_scale_pct: int = 100,
        initial_language: str = "tr",
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        top_bar = QHBoxLayout(self)
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(5)

        self.btn_top_bar_pin = QPushButton()
        self.btn_top_bar_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_top_bar_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold;")
        top_bar.addWidget(self.btn_top_bar_pin)

        self._build_scene_controls(top_bar, profiles)
        top_bar.addWidget(self._create_separator())
        self._build_metronome_controls(top_bar)
        top_bar.addWidget(self._create_separator())
        self._build_scale_and_lang_controls(top_bar, initial_scale_pct, initial_language)
        self._build_status_and_pedals(top_bar)
        self.retranslate_ui()

    def _create_separator(self) -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        sep.setStyleSheet("color: #3a3a4c;")
        return sep

    def _build_scene_controls(self, layout: QHBoxLayout, profiles: List[str]) -> None:
        self.lbl_scene = QLabel()
        layout.addWidget(self.lbl_scene)
        self.cmb_profile = QComboBox()
        self.cmb_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_profile.addItems(profiles)
        self.cmb_profile.currentTextChanged.connect(self.profile_changed.emit)
        layout.addWidget(self.cmb_profile)

        self.btn_add_prof = QPushButton("+")
        self.btn_add_prof.setFixedWidth(28)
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

        btn_del_prof = QPushButton("🗑️")
        btn_del_prof.setFixedWidth(28)
        btn_del_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_prof.clicked.connect(self.delete_profile_requested.emit)
        layout.addWidget(btn_del_prof)

        self.btn_reset_def = QPushButton()
        self.btn_reset_def.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reset_def.clicked.connect(self.reset_default_requested.emit)
        layout.addWidget(self.btn_reset_def)

        btn_open_dir = QPushButton("📂")
        btn_open_dir.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_open_dir.clicked.connect(self.open_profiles_folder_requested.emit)
        layout.addWidget(btn_open_dir)

    def _build_metronome_controls(self, layout: QHBoxLayout) -> None:
        self.btn_metro_toggle = QPushButton()
        self.btn_metro_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_metro_toggle.setCheckable(True)
        self.btn_metro_toggle.clicked.connect(self.metronome_toggled.emit)
        layout.addWidget(self.btn_metro_toggle)

        self.spn_bpm = QSpinBox()
        self.spn_bpm.setRange(30, 300)
        self.spn_bpm.setValue(120)
        self.spn_bpm.setSuffix(" BPM")
        self.spn_bpm.setMaximumWidth(86)
        self.spn_bpm.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_bpm.valueChanged.connect(self.bpm_changed.emit)
        layout.addWidget(self.spn_bpm)

        self.cmb_signature = QComboBox()
        self.cmb_signature.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_signature.setMaximumWidth(58)
        self.cmb_signature.addItems(["4/4", "3/4", "2/4", "6/8", "5/4", "7/8"])
        self.cmb_signature.currentTextChanged.connect(self.signature_changed.emit)
        layout.addWidget(self.cmb_signature)

        self.lbl_metro_beat = QLabel()
        self.lbl_metro_beat.setStyleSheet("font-weight: bold; color: #06d6a0; min-width: 30px;")
        layout.addWidget(self.lbl_metro_beat)

    def _build_scale_and_lang_controls(
        self, layout: QHBoxLayout, initial_scale_pct: int, initial_language: str
    ) -> None:
        self.lbl_scale = QLabel()
        layout.addWidget(self.lbl_scale)
        btn_scale_down = QPushButton("-")
        btn_scale_down.setFixedWidth(26)
        btn_scale_down.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_scale_down.clicked.connect(lambda: self.scale_delta_requested.emit(-5))
        layout.addWidget(btn_scale_down)

        self.spn_ui_scale = QSpinBox()
        self.spn_ui_scale.setRange(75, 145)
        self.spn_ui_scale.setSingleStep(5)
        self.spn_ui_scale.setSuffix(" %")
        self.spn_ui_scale.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_ui_scale.setValue(int(initial_scale_pct))
        self.spn_ui_scale.valueChanged.connect(self.scale_value_changed.emit)
        layout.addWidget(self.spn_ui_scale)

        btn_scale_up = QPushButton("+")
        btn_scale_up.setFixedWidth(26)
        btn_scale_up.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_scale_up.clicked.connect(lambda: self.scale_delta_requested.emit(5))
        layout.addWidget(btn_scale_up)

        self.cmb_language = QComboBox()
        self.cmb_language.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_language.setMaximumWidth(64)
        self.cmb_language.setToolTip(t("language.tooltip"))
        for lang_code, lang_name in available_languages().items():
            self.cmb_language.addItem(lang_code.upper(), lang_code)
            idx = self.cmb_language.count() - 1
            self.cmb_language.setItemData(idx, lang_name, Qt.ItemDataRole.ToolTipRole)
        self.set_language(initial_language)
        self.cmb_language.currentIndexChanged.connect(self._on_language_index_changed)
        layout.addWidget(self.cmb_language)

    def _build_status_and_pedals(self, layout: QHBoxLayout) -> None:
        # Objects kept invisible for background references
        self.lbl_driver_badge = QLabel("")
        self.lbl_driver_badge.setVisible(False)
        self.btn_focus_mode = QPushButton("")
        self.btn_focus_mode.setVisible(False)

        self.lbl_last_note = QLabel("Last: --- | Vel: ---")
        self.lbl_last_note.setStyleSheet("color: #ffd166; font-weight: bold;")
        layout.addWidget(self.lbl_last_note)

        self.lbl_live_chord = QLabel("🎶 Chord: ---")
        self.lbl_live_chord.setStyleSheet(
            "background-color: #252532; color: #48cae4; font-weight: bold; "
            "padding: 3px 8px; border: 1px solid #3a3a4c; border-radius: 4px;"
        )
        layout.addWidget(self.lbl_live_chord)
        layout.addStretch()

        self.lbl_pedals: Dict[str, PedalIndicatorWidget] = {}
        for p_key, p_title in [("soft", "UNA CORDA"), ("sostenuto", "SOSTENUTO"), ("sustain", "SUSTAIN")]:
            lbl = PedalIndicatorWidget(p_title)
            layout.addWidget(lbl)
            self.lbl_pedals[p_key] = lbl

    def _open_add_scene_popup(self) -> None:
        anchor = self.btn_add_prof.mapToGlobal(QPoint(0, self.btn_add_prof.height() + 2))
        self.scene_add_popup.popup(anchor)
        self.inp_new_profile.setFocus()
        self.inp_new_profile.selectAll()

    def _submit_new_scene(self) -> None:
        self.scene_add_popup.close()
        self.save_profile_requested.emit()

    def retranslate_ui(self) -> None:
        """Update top bar labels, placeholders, and button texts for the active language."""
        self.btn_top_bar_pin.setText(t("common.pin"))
        self.lbl_scene.setText(t("top_bar.scene"))
        self.btn_add_prof.setToolTip(t("top_bar.add_scene_tooltip"))
        self.inp_new_profile.setPlaceholderText(t("top_bar.new_scene_placeholder"))
        self.btn_save_prof.setText(t("common.save"))
        self.btn_reset_def.setText(t("common.reset_icon"))
        self.btn_metro_toggle.setToolTip(t("top_bar.metro_tooltip"))
        if self.btn_metro_toggle.isChecked():
            self.btn_metro_toggle.setText(t("top_bar.metro_stop"))
        else:
            self.btn_metro_toggle.setText(t("top_bar.metro_start"))
        if "-" in self.lbl_metro_beat.text() or not self.lbl_metro_beat.text():
            self.lbl_metro_beat.setText(t("top_bar.metro_beat_empty"))
        self.lbl_scale.setText(t("top_bar.scale"))
        self.cmb_language.setToolTip(t("language.tooltip"))
        if "---" in self.lbl_last_note.text() or not self.lbl_last_note.text():
            self.lbl_last_note.setText(t("top_bar.last_note_empty"))
        if "---" in self.lbl_live_chord.text() or not self.lbl_live_chord.text():
            self.lbl_live_chord.setText(t("top_bar.live_chord_empty"))

    def set_language(self, lang_code: str) -> None:
        """Set the language selector box to the given language code without emitting signals."""
        idx = self.cmb_language.findData(str(lang_code or "").strip().lower())
        if idx < 0:
            idx = 0
        self.cmb_language.blockSignals(True)
        self.cmb_language.setCurrentIndex(idx)
        self.cmb_language.setToolTip(t("language.tooltip"))
        self.cmb_language.blockSignals(False)

    def _on_language_index_changed(self, index: int) -> None:
        lang_code = self.cmb_language.itemData(index)
        if isinstance(lang_code, str) and lang_code:
            self.language_changed.emit(lang_code)
