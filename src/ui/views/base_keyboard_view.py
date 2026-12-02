"""Base PC keyboard mapping, three-pedal settings, note tolerance, and ZIP backup view."""

from typing import Dict, Tuple

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


from src.utils.i18n import available_languages, t


class BaseKeyboardView(QWidget):
    """General PC keyboard mapping, 3-pedal settings, note tolerance, and data backup tab."""

    pc_active_changed = pyqtSignal(int)
    base_map_item_edited = pyqtSignal(QTableWidgetItem)
    pick_base_key_requested = pyqtSignal()
    add_or_update_base_requested = pyqtSignal()
    delete_base_requested = pyqtSignal()
    reset_base_requested = pyqtSignal()
    pedal_ui_changed = pyqtSignal(str)
    assign_pedal_key_requested = pyqtSignal(str, QPushButton)
    note_tolerance_changed = pyqtSignal(int)
    export_zip_requested = pyqtSignal()
    import_zip_requested = pyqtSignal()
    scale_delta_requested = pyqtSignal(int)
    scale_value_changed = pyqtSignal(int)
    language_changed = pyqtSignal(str)

    def __init__(
        self,
        pc_keyboard_active: bool,
        pedals_cfg: Dict[str, Dict],
        note_tolerance_ms: int,
        initial_scale_pct: int = 100,
        initial_language: str = "tr",
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self.pedal_ui_refs: Dict[str, Tuple] = {}
        self._pedal_labels: list[Tuple[QLabel, QLabel, QLabel]] = []
        self._pedals_cfg = pedals_cfg

        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        kb_splitter = QSplitter(Qt.Orientation.Horizontal)
        kb_splitter.setChildrenCollapsible(False)
        kb_splitter.addWidget(self._build_left_keymap_panel(pc_keyboard_active))
        kb_splitter.addWidget(
            self._build_right_settings_panel(
                pedals_cfg, note_tolerance_ms, initial_scale_pct, initial_language
            )
        )
        kb_splitter.setStretchFactor(0, 1)
        kb_splitter.setStretchFactor(1, 1)
        tab_layout.addWidget(kb_splitter)
        self.retranslate_ui()

    def _build_left_keymap_panel(self, pc_keyboard_active: bool) -> QWidget:
        left_w = QWidget()
        left_w.setMinimumWidth(260)
        left_vl = QVBoxLayout(left_w)

        self.chk_pc_active = QCheckBox()
        self.chk_pc_active.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_pc_active.setChecked(bool(pc_keyboard_active))
        self.chk_pc_active.stateChanged.connect(self.pc_active_changed.emit)
        left_vl.addWidget(self.chk_pc_active)

        self.lbl_keymap_hint = QLabel()
        left_vl.addWidget(self.lbl_keymap_hint)
        self.tbl_base_map = QTableWidget(0, 2)
        self.tbl_base_map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_base_map.itemChanged.connect(self.base_map_item_edited.emit)
        left_vl.addWidget(self.tbl_base_map)

        hl_ctrl = QHBoxLayout()
        self.btn_base_pick_key = QPushButton()
        self.btn_base_pick_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_base_pick_key.clicked.connect(self.pick_base_key_requested.emit)

        self.inp_base_spn = QLineEdit()
        self.inp_base_spn.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_base_spn.returnPressed.connect(self.add_or_update_base_requested.emit)

        self.btn_update_base = QPushButton()
        self.btn_update_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_update_base.clicked.connect(self.add_or_update_base_requested.emit)

        self.btn_del_base = QPushButton()
        self.btn_del_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_base.clicked.connect(self.delete_base_requested.emit)

        self.btn_reset_base = QPushButton()
        self.btn_reset_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reset_base.clicked.connect(self.reset_base_requested.emit)

        for w in (self.btn_base_pick_key, self.inp_base_spn, self.btn_update_base, self.btn_del_base, self.btn_reset_base):
            hl_ctrl.addWidget(w)
        left_vl.addLayout(hl_ctrl)
        return left_w

    def _build_appearance_group(
        self,
        right_vl: QVBoxLayout,
        initial_scale_pct: int,
        initial_language: str,
    ) -> None:
        self.grp_appearance = QGroupBox()
        fl_app = QFormLayout(self.grp_appearance)

        hl_scale = QHBoxLayout()
        hl_scale.setSpacing(4)
        self.btn_scale_down = QPushButton("-")
        self.btn_scale_down.setFixedWidth(28)
        self.btn_scale_down.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_scale_down.clicked.connect(lambda: self.scale_delta_requested.emit(-5))
        hl_scale.addWidget(self.btn_scale_down)

        self.spn_ui_scale = QSpinBox()
        self.spn_ui_scale.setRange(75, 145)
        self.spn_ui_scale.setSingleStep(5)
        self.spn_ui_scale.setSuffix(" %")
        self.spn_ui_scale.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.spn_ui_scale.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spn_ui_scale.setFixedWidth(68)
        self.spn_ui_scale.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_ui_scale.setValue(int(initial_scale_pct))
        self.spn_ui_scale.valueChanged.connect(self.scale_value_changed.emit)
        hl_scale.addWidget(self.spn_ui_scale)

        self.btn_scale_up = QPushButton("+")
        self.btn_scale_up.setFixedWidth(28)
        self.btn_scale_up.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_scale_up.clicked.connect(lambda: self.scale_delta_requested.emit(5))
        hl_scale.addWidget(self.btn_scale_up)
        hl_scale.addStretch()

        self.lbl_scale_row = QLabel()
        fl_app.addRow(self.lbl_scale_row, hl_scale)

        self.cmb_language = QComboBox()
        self.cmb_language.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for lang_code, lang_name in available_languages().items():
            self.cmb_language.addItem(f"{lang_code.upper()} — {lang_name}", lang_code)
            idx = self.cmb_language.count() - 1
            self.cmb_language.setItemData(idx, lang_name, Qt.ItemDataRole.ToolTipRole)
        self.set_language(initial_language)
        self.cmb_language.currentIndexChanged.connect(self._on_language_index_changed)

        self.lbl_lang_row = QLabel()
        fl_app.addRow(self.lbl_lang_row, self.cmb_language)
        right_vl.addWidget(self.grp_appearance)

    def _build_right_settings_panel(
        self,
        pedals_cfg: Dict[str, Dict],
        note_tolerance_ms: int,
        initial_scale_pct: int,
        initial_language: str,
    ) -> QScrollArea:
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)

        right_w = QWidget()
        right_w.setMinimumWidth(300)
        right_vl = QVBoxLayout(right_w)
        right_vl.setSpacing(10)

        self._build_appearance_group(right_vl, initial_scale_pct, initial_language)

        self.grp_pedals = QGroupBox()
        vl_ped = QVBoxLayout(self.grp_pedals)
        pedal_titles = {
            "sustain": "1. Sustain (Damper - CC 64)",
            "sostenuto": "2. Sostenuto (CC 66)",
            "soft": "3. Una Corda / Soft (CC 67)",
        }
        for p_key, title in pedal_titles.items():
            p_cfg = pedals_cfg[p_key]
            box = QGroupBox(title)
            hl = QHBoxLayout(box)

            chk_act = QCheckBox()
            chk_act.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chk_act.setChecked(bool(p_cfg["active"]))
            chk_act.stateChanged.connect(lambda _=0, pk=p_key: self.pedal_ui_changed.emit(pk))
            hl.addWidget(chk_act)

            cmb_mode = QComboBox()
            cmb_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            cmb_mode.addItems(["hold", "toggle"])
            cmb_mode.setCurrentText(str(p_cfg["mode"]))
            cmb_mode.currentTextChanged.connect(lambda _="", pk=p_key: self.pedal_ui_changed.emit(pk))
            lbl_mode = QLabel()
            hl.addWidget(lbl_mode)
            hl.addWidget(cmb_mode)

            btn_key = QPushButton()
            btn_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn_key.clicked.connect(lambda _=False, pk=p_key, b=btn_key: self.assign_pedal_key_requested.emit(pk, b))
            hl.addWidget(btn_key)

            spn_on = QSpinBox()
            spn_on.setRange(0, 127)
            spn_on.setValue(int(p_cfg["val_on"]))
            spn_on.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            spn_on.valueChanged.connect(lambda _=0, pk=p_key: self.pedal_ui_changed.emit(pk))
            lbl_on = QLabel()
            hl.addWidget(lbl_on)
            hl.addWidget(spn_on)

            spn_off = QSpinBox()
            spn_off.setRange(0, 127)
            spn_off.setValue(int(p_cfg["val_off"]))
            spn_off.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            spn_off.valueChanged.connect(lambda _=0, pk=p_key: self.pedal_ui_changed.emit(pk))
            lbl_off = QLabel()
            hl.addWidget(lbl_off)
            hl.addWidget(spn_off)

            self._pedal_labels.append((lbl_mode, lbl_on, lbl_off))
            self.pedal_ui_refs[p_key] = (chk_act, cmb_mode, btn_key, spn_on, spn_off)
            vl_ped.addWidget(box)
        right_vl.addWidget(self.grp_pedals)

        self.grp_tol = QGroupBox()
        vl_tol = QVBoxLayout(self.grp_tol)
        fl_tol = QFormLayout()
        self.spn_note_tolerance = QSpinBox()
        self.spn_note_tolerance.setRange(20, 1000)
        self.spn_note_tolerance.setSingleStep(10)
        self.spn_note_tolerance.setValue(int(note_tolerance_ms))
        self.spn_note_tolerance.setSuffix(" ms")
        self.spn_note_tolerance.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_note_tolerance.valueChanged.connect(self.note_tolerance_changed.emit)
        self.lbl_tol_row = QLabel()
        fl_tol.addRow(self.lbl_tol_row, self.spn_note_tolerance)
        vl_tol.addLayout(fl_tol)

        self.lbl_tol_info = QLabel()
        self.lbl_tol_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        self.lbl_tol_info.setWordWrap(True)
        vl_tol.addWidget(self.lbl_tol_info)
        right_vl.addWidget(self.grp_tol)

        self.grp_backup = QGroupBox()
        vl_backup = QVBoxLayout(self.grp_backup)
        self.lbl_bk_info = QLabel()
        self.lbl_bk_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        self.lbl_bk_info.setWordWrap(True)
        vl_backup.addWidget(self.lbl_bk_info)

        hl_backup = QHBoxLayout()
        self.btn_export_zip = QPushButton()
        self.btn_export_zip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_export_zip.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold; padding: 6px 14px;")
        self.btn_export_zip.clicked.connect(self.export_zip_requested.emit)

        self.btn_import_zip = QPushButton()
        self.btn_import_zip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_import_zip.setStyleSheet("background-color: #0077b6; color: white; font-weight: bold; padding: 6px 14px;")
        self.btn_import_zip.clicked.connect(self.import_zip_requested.emit)

        hl_backup.addWidget(self.btn_export_zip)
        hl_backup.addWidget(self.btn_import_zip)
        vl_backup.addLayout(hl_backup)
        right_vl.addWidget(self.grp_backup)

        right_vl.addStretch()
        right_scroll.setWidget(right_w)
        return right_scroll

    def retranslate_ui(self) -> None:
        """Update keyboard map, pedal settings, tolerance, and backup tab texts for the active language."""
        self.chk_pc_active.setText(t("base_kb.enable_pc"))
        self.lbl_keymap_hint.setText(t("base_kb.keymap_hint"))
        self.tbl_base_map.setHorizontalHeaderLabels([t("base_kb.col_key"), t("base_kb.col_note")])
        if not self.btn_base_pick_key.text() or self.btn_base_pick_key.text() in ("Tuş Yakala", "Capture Key"):
            self.btn_base_pick_key.setText(t("base_kb.capture_key"))
        self.inp_base_spn.setPlaceholderText(t("base_kb.ph_note"))
        self.btn_update_base.setText(t("base_kb.add_update"))
        self.btn_del_base.setText(t("common.delete"))
        self.btn_reset_base.setText(t("base_kb.reset_default"))
        self.grp_pedals.setTitle(t("base_kb.pedals_group"))
        for (p_key, (chk_act, _cmb, btn_key, _on, _off)), (lm, lo, lf) in zip(
            self.pedal_ui_refs.items(), self._pedal_labels
        ):
            chk_act.setText(t("common.active"))
            lm.setText(t("base_kb.mode"))
            lo.setText(t("base_kb.on"))
            lf.setText(t("base_kb.off"))
            btn_key.setText(t("common.key_prefix", key=self._pedals_cfg[p_key]["key"]))
        self.grp_tol.setTitle(t("base_kb.tol_group"))
        self.lbl_tol_row.setText(t("base_kb.tol_label"))
        self.spn_note_tolerance.setToolTip(t("base_kb.tol_tooltip"))
        self.lbl_tol_info.setText(t("base_kb.tol_info"))
        self.grp_backup.setTitle(t("base_kb.backup_group"))
        self.lbl_bk_info.setText(t("base_kb.backup_info"))
        self.btn_export_zip.setText(t("base_kb.export_zip"))
        self.btn_export_zip.setToolTip(t("base_kb.export_zip_tip"))
        self.btn_import_zip.setText(t("base_kb.import_zip"))
        self.btn_import_zip.setToolTip(t("base_kb.import_zip_tip"))
        self.grp_appearance.setTitle(t("base_kb.grp_appearance"))
        self.lbl_scale_row.setText(t("base_kb.scale_row"))
        self.lbl_lang_row.setText(t("base_kb.lang_row"))
        self.cmb_language.setToolTip(t("language.tooltip"))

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
