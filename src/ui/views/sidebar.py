"""Left workspace mode navigation menu (Sidebar)."""

from typing import List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


from src.utils.i18n import t


class SidebarView(QFrame):
    """Left navigation menu switching between the 4 main workspaces."""

    workspace_selected = pyqtSignal(int)
    about_requested = pyqtSignal()
    _ITEM_KEYS = ("sidebar.free_play", "sidebar.classic_edu", "sidebar.flow_mode", "sidebar.studio_settings")

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(145)
        self.setMaximumWidth(280)
        sb_layout = QVBoxLayout(self)
        sb_layout.setContentsMargins(8, 10, 8, 10)
        sb_layout.setSpacing(6)

        hl_sb_head = QHBoxLayout()
        self.lbl_sb_title = QLabel()
        self.lbl_sb_title.setStyleSheet("color: #6ab0f3; font-weight: bold; padding-left: 4px; border: none;")
        self.btn_sidebar_pin = QPushButton()
        self.btn_sidebar_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_sidebar_pin.setStyleSheet("font-size: 11px; padding: 2px 6px; font-weight: bold;")
        hl_sb_head.addWidget(self.lbl_sb_title)
        hl_sb_head.addStretch()
        hl_sb_head.addWidget(self.btn_sidebar_pin)
        sb_layout.addLayout(hl_sb_head)

        self.sidebar_btn_group = QButtonGroup(self)
        self.sidebar_btn_group.setExclusive(True)
        self.sidebar_buttons: List[QPushButton] = []
        for idx, _key in enumerate(self._ITEM_KEYS):
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if idx == 0:
                btn.setChecked(True)
            self.sidebar_btn_group.addButton(btn, idx)
            sb_layout.addWidget(btn)
            self.sidebar_buttons.append(btn)

        self.sidebar_btn_group.idClicked.connect(self.workspace_selected.emit)
        sb_layout.addStretch()

        self.btn_about = QPushButton()
        self.btn_about.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_about.setStyleSheet(
            "font-size: 11px; padding: 6px 8px; color: #94a3b8; "
            "background-color: transparent; border: 1px solid #2b3548; border-radius: 5px; text-align: left;"
        )
        self.btn_about.clicked.connect(self.about_requested.emit)
        sb_layout.addWidget(self.btn_about)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        """Update sidebar header and workspace mode buttons for the active language."""
        self.lbl_sb_title.setText(t("sidebar.title"))
        self.btn_sidebar_pin.setText(t("common.pin"))
        for btn, key in zip(self.sidebar_buttons, self._ITEM_KEYS):
            btn.setText(t(key))
        self.btn_about.setText(t("sidebar.about"))
