"""Presentational About, Licenses & Attributions dialog."""

from html import escape
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.utils.i18n import t


def _make_rich_label(text: str = "") -> QLabel:
    """Create a word-wrapped QLabel supporting clickable external links."""
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setOpenExternalLinks(True)
    lbl.setTextFormat(Qt.TextFormat.RichText)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
    return lbl


def _format_active_pack_text(pack_status: Optional[Dict[str, Any]]) -> str:
    """Build formatted attribution text for the currently loaded `.pspk` pack."""
    if not pack_status or not (pack_status.get("loaded") or pack_status.get("total_clips", 0) > 0):
        return t("about.no_active_pack")

    name = escape(str(pack_status.get("name") or t("engine.pack_default_name")))
    lic = escape(str(pack_status.get("license") or "").strip())
    attrib = escape(str(pack_status.get("attribution") or "").strip())
    lines = [f"<b>{name}</b>"]
    if lic:
        lines.append(t("engine.pack_license", lic=lic))
    if attrib:
        lines.append(t("engine.pack_attrib", attrib=attrib))
    return "<br>".join(lines)


class AboutLicensesDialog(QDialog):
    """Modal dialog displaying application license, sound pack attributions, and library credits."""

    def __init__(
        self,
        pack_status: Optional[Dict[str, Any]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("about.title"))
        self.setMinimumWidth(560)
        self.setMinimumHeight(460)
        self.setStyleSheet(
            "QDialog { background-color: #11151d; color: #e2e8f0; }"
            "QGroupBox { font-weight: bold; color: #93c5fd; border: 1px solid #2b3548; "
            "border-radius: 6px; margin-top: 10px; padding-top: 12px; }"
            "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }"
            "QLabel { color: #cbd5e1; font-size: 12px; }"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        lbl_title = QLabel("Piano Studio Pro")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #f8fafc;")
        root.addWidget(lbl_title)

        lbl_sub = QLabel(t("about.subtitle"))
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("color: #94a3b8; font-size: 12px;")
        root.addWidget(lbl_sub)

        self.lbl_app_meta = _make_rich_label(
            f"<b>{escape(t('about.app_license_label'))}</b> "
            "<a href=\"https://www.gnu.org/licenses/agpl-3.0.en.html\" style=\"color:#60a5fa;\">"
            "GNU Affero General Public License v3.0 (AGPL-3.0)</a><br>"
            f"<b>{escape(t('about.repo_label'))}</b> "
            "<a href=\"https://github.com/ye-tokac/piano_studio_pro\" style=\"color:#60a5fa;\">"
            "github.com/ye-tokac/piano_studio_pro</a>"
        )
        root.addWidget(self.lbl_app_meta)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        body_vl = QVBoxLayout(body)
        body_vl.setContentsMargins(0, 0, 4, 0)
        body_vl.setSpacing(10)

        grp_active = QGroupBox(t("about.active_pack_group"))
        vl_active = QVBoxLayout(grp_active)
        self.lbl_active_pack = _make_rich_label(_format_active_pack_text(pack_status))
        vl_active.addWidget(self.lbl_active_pack)
        body_vl.addWidget(grp_active)

        grp_samples = QGroupBox(t("about.samples_group"))
        vl_samples = QVBoxLayout(grp_samples)
        vl_samples.setSpacing(8)
        self.lbl_bitklavier = _make_rich_label(t("about.bitklavier_desc"))
        self.lbl_salamander = _make_rich_label(t("about.salamander_desc"))
        vl_samples.addWidget(self.lbl_bitklavier)
        vl_samples.addWidget(self.lbl_salamander)
        body_vl.addWidget(grp_samples)

        grp_libs = QGroupBox(t("about.libs_group"))
        vl_libs = QVBoxLayout(grp_libs)
        self.lbl_libs = QLabel(t("about.libs_body"))
        self.lbl_libs.setWordWrap(True)
        vl_libs.addWidget(self.lbl_libs)
        body_vl.addWidget(grp_libs)
        body_vl.addStretch()

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        hl_btn = QHBoxLayout()
        hl_btn.addStretch()
        self.btn_close = QPushButton(t("about.close"))
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_close.setStyleSheet(
            "background-color: #1e293b; color: #f8fafc; border: 1px solid #334155; "
            "border-radius: 5px; padding: 6px 18px; font-weight: bold;"
        )
        self.btn_close.clicked.connect(self.accept)
        hl_btn.addWidget(self.btn_close)
        root.addLayout(hl_btn)
