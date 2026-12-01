"""PyQt6-WebEngine + OpenSheetMusicDisplay dynamic sheet music widget (zero reverse studio dependency)."""

from __future__ import annotations

import base64
import json
import os
import shutil
from typing import Any, Optional
import urllib.parse
import urllib.request

import numpy as np
from PyQt6.QtCore import Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from src.education.notation_cache import compute_xml_hash
from src.ui.widgets.overlays import DockableSlidePanel
from src.utils.constants import CONFIG_DIR
from src.utils.i18n import t
from src.utils.logger import logger

ASSETS_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


class SilentWebEnginePage(QWebEnginePage):
    """Page subclass that suppresses WebEngine JS console noise."""

    def javaScriptConsoleMessage(self, _level: Any, _message: str, _line_number: int, _source_id: str) -> None:
        return


class DynamicNotationWidget(QWidget):
    """Interactive sheet music viewer widget based on OpenSheetMusicDisplay."""

    OSMD_CDN_URL: str = "https://cdn.jsdelivr.net/npm/opensheetmusicdisplay@1.8.9/build/opensheetmusicdisplay.min.js"
    seek_requested = pyqtSignal(float)
    render_will_start = pyqtSignal(str)
    preferences_changed = pyqtSignal(int, bool, bool)
    piano_toggle_requested = pyqtSignal()
    fullscreen_toggle_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.osmd_js_path: str = os.path.join(CONFIG_DIR, "opensheetmusicdisplay.min.js")
        self.html_viewer_path: str = os.path.join(CONFIG_DIR, "osmd_dynamic_viewer.html")
        self.page_ready: bool = False
        self.pending_xml_str: Optional[tuple[str, str]] = None
        self.zoom_level: float = 0.92
        self.horizontal_mode: bool = False
        self.follow_cursor_enabled: bool = True
        self._last_synced_ql: float = -999.0
        self._last_synced_state: str = ""
        self._last_loaded_xml_hash: Optional[str] = None
        self._pending_ab_state: Optional[tuple[bool, float, float, str, str]] = None

        self._zoom_debounce_timer = QTimer(self)
        self._zoom_debounce_timer.setSingleShot(True)
        self._zoom_debounce_timer.timeout.connect(self._commit_zoom_to_web)

        self._ensure_osmd_assets()
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.main_layout = layout

        self.ctrl_bar_widget = QWidget()
        ctrl_bar = QHBoxLayout(self.ctrl_bar_widget)
        ctrl_bar.setContentsMargins(4, 2, 4, 2)
        ctrl_bar.setSpacing(5)

        self.lbl_engine = QLabel()
        self.lbl_engine.setStyleSheet("color: #ffd166; font-weight: bold;")
        ctrl_bar.addWidget(self.lbl_engine)
        ctrl_bar.addStretch()

        self.cmb_layout_mode = QComboBox()
        self.cmb_layout_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_layout_mode.addItems(["", ""])
        self.cmb_layout_mode.currentIndexChanged.connect(self._on_layout_mode_changed)
        ctrl_bar.addWidget(self.cmb_layout_mode)

        btn_zoom_out = QPushButton("🔍 -")
        btn_zoom_out.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_zoom_out.setFixedWidth(44)
        btn_zoom_out.clicked.connect(lambda: self.adjust_zoom(-0.12))
        ctrl_bar.addWidget(btn_zoom_out)

        self.lbl_zoom = QLabel("92%")
        self.lbl_zoom.setMinimumWidth(40)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_zoom.setStyleSheet("color: #8ecae6; font-weight: bold;")
        ctrl_bar.addWidget(self.lbl_zoom)

        btn_zoom_in = QPushButton("🔍 +")
        btn_zoom_in.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_zoom_in.setFixedWidth(44)
        btn_zoom_in.clicked.connect(lambda: self.adjust_zoom(0.12))
        ctrl_bar.addWidget(btn_zoom_in)

        self.btn_follow_cursor = QPushButton()
        self.btn_follow_cursor.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_follow_cursor.setCheckable(True)
        self.btn_follow_cursor.setChecked(True)
        self.btn_follow_cursor.setStyleSheet(
            "QPushButton:checked { background-color: #2a9d8f; color: #ffffff; font-weight: bold; } "
            "QPushButton:!checked { background-color: #3a3a48; color: #bbbbbb; }"
        )
        self.btn_follow_cursor.toggled.connect(self.toggle_follow_cursor)
        ctrl_bar.addWidget(self.btn_follow_cursor)

        self.btn_pin = QPushButton()
        self.btn_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold; background-color: #0077b6; color: white;")
        self.btn_pin.setVisible(False)
        ctrl_bar.addWidget(self.btn_pin)

        self.btn_notation_piano = QPushButton()
        self.btn_notation_piano.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_notation_piano.setVisible(False)
        self.btn_notation_piano.clicked.connect(self.piano_toggle_requested.emit)
        ctrl_bar.addWidget(self.btn_notation_piano)

        self.btn_notation_fs = QPushButton()
        self.btn_notation_fs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_notation_fs.clicked.connect(self.fullscreen_toggle_requested.emit)
        ctrl_bar.addWidget(self.btn_notation_fs)
        layout.addWidget(self.ctrl_bar_widget)
        self.retranslate_ui()

        self.web_view = QWebEngineView()
        self.web_view.setPage(SilentWebEnginePage(self.web_view))
        self.web_view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        self.web_view.titleChanged.connect(self._on_web_title_changed)
        self.web_view.loadFinished.connect(self._on_page_loaded)
        self.web_view.setUrl(QUrl.fromLocalFile(self.html_viewer_path))
        layout.addWidget(self.web_view, 1)

        self.dockable_ctrl_bar = DockableSlidePanel(
            self.ctrl_bar_widget, self.main_layout, "layout", 0, self, "top", self.btn_pin,
            initial_pinned=True, hide_pin_in_normal_mode=True,
        )

    def showEvent(self, event: Any) -> None:
        super().showEvent(event)
        if self.page_ready:
            self.web_view.page().runJavaScript("if (window.checkDeferredRender) window.checkDeferredRender();")

    def _on_web_title_changed(self, title: str) -> None:
        if title and title.startswith("OSMD_SEEK:"):
            parts = title.split(":")
            if len(parts) >= 2:
                try:
                    self.seek_requested.emit(max(0.0, float(parts[1])))
                except ValueError as exc:
                    logger.info(f"Invalid OSMD_SEEK position: {exc}")
        elif title and title.startswith("OSMD_ERROR:"):
            try:
                err_msg = urllib.parse.unquote(title[len("OSMD_ERROR:"):])
                logger.error(f"Dynamic Notation (OSMD) Error: {err_msg}")
            except Exception as exc:
                logger.warn(f"Failed to decode OSMD error title: {exc}")

    def _ensure_osmd_assets(self) -> None:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(self.osmd_js_path) or os.path.getsize(self.osmd_js_path) < 100000:
            try:
                req = urllib.request.Request(self.OSMD_CDN_URL, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = resp.read()
                if len(data) > 100000:
                    with open(self.osmd_js_path, "wb") as handle:
                        handle.write(data)
            except Exception as exc:
                logger.info(f"Could not download OSMD JS to offline cache (CDN will be used): {exc}")

        asset_copies = (
            ("osmd_viewer.css", os.path.join(CONFIG_DIR, "osmd_viewer.css")),
            ("osmd_viewer.js", os.path.join(CONFIG_DIR, "osmd_viewer.js")),
            ("osmd_viewer.html", self.html_viewer_path),
        )
        for src_name, dst_path in asset_copies:
            src_path = os.path.join(ASSETS_DIR, src_name)
            try:
                shutil.copyfile(src_path, dst_path)
            except OSError as exc:
                logger.warn(f"Could not copy OSMD asset ({src_name}): {exc}")

    def apply_saved_preferences(self, zoom_pct: int, horizontal: bool, follow_cursor: bool) -> None:
        self.zoom_level = float(np.clip(zoom_pct / 100.0, 0.45, 1.80))
        self.horizontal_mode = bool(horizontal)
        self.follow_cursor_enabled = bool(follow_cursor)
        self.lbl_zoom.setText(f"{int(round(self.zoom_level * 100))}%")
        self.cmb_layout_mode.blockSignals(True)
        self.cmb_layout_mode.setCurrentIndex(1 if self.horizontal_mode else 0)
        self.cmb_layout_mode.blockSignals(False)
        self.btn_follow_cursor.blockSignals(True)
        self.btn_follow_cursor.setChecked(self.follow_cursor_enabled)
        self.btn_follow_cursor.setText(t("notation.follow_on") if self.follow_cursor_enabled else t("notation.follow_off"))
        self.btn_follow_cursor.blockSignals(False)
        if self.page_ready:
            self._sync_prefs_to_js(trigger_render=True)

    def _sync_prefs_to_js(self, trigger_render: bool = False) -> None:
        if not self.page_ready:
            return
        hz_js = "true" if self.horizontal_mode else "false"
        fc_js = "true" if self.follow_cursor_enabled else "false"
        js_code = (
            f"window.currentZoom = {self.zoom_level:.2f}; "
            f"window.currentHorizontal = {hz_js}; "
            f"window.followCursorEnabled = {fc_js}; "
            f"if (window.osmd) {{ "
            f"  window.osmd.setOptions({{ "
            f"    renderSingleHorizontalStaffline: window.currentHorizontal, "
            f"    pageFormat: window.currentHorizontal ? 'Endless' : undefined "
            f"  }}); "
            f"  if (window.osmd.EngravingRules) {{ "
            f"    window.osmd.EngravingRules.RenderSingleHorizontalStaffline = window.currentHorizontal; "
            f"    window.osmd.EngravingRules.SheetMaximumWidth = window.currentHorizontal ? 50000000 : 32767; "
            f"  }} "
            f"}}"
        )
        if trigger_render:
            js_code += " if (window.scoreLoaded) { window.performSafeRender(); }"
        self.web_view.page().runJavaScript(js_code)

    def _emit_prefs(self) -> None:
        self.preferences_changed.emit(int(round(self.zoom_level * 100)), self.horizontal_mode, self.follow_cursor_enabled)

    def _on_page_loaded(self, _ok: bool) -> None:
        self.page_ready = True
        self._sync_prefs_to_js(trigger_render=False)
        if self.pending_xml_str:
            xml_s, title_s = self.pending_xml_str
            self.pending_xml_str = None
            self.load_musicxml(xml_s, title_s)

    def load_musicxml(self, xml_str: str, title: str = "") -> None:
        if not xml_str:
            return
        if not self.page_ready:
            self.pending_xml_str = (xml_str, title)
            return
        xml_hash = compute_xml_hash(xml_str)
        if self._last_loaded_xml_hash == xml_hash:
            return
        self._last_loaded_xml_hash = xml_hash
        self._last_synced_ql = -999.0
        self._last_synced_state = ""
        self._sync_prefs_to_js(trigger_render=False)
        b64_xml = base64.b64encode(xml_str.encode("utf-8")).decode("ascii")
        b64_title = base64.b64encode(str(title or t("notation.default_doc")).encode("utf-8")).decode("ascii")
        self.web_view.page().runJavaScript(f"window.loadScoreBase64('{b64_xml}', '{b64_title}');")
        if self._pending_ab_state:
            en, qa, qb, la, lb = self._pending_ab_state
            QTimer.singleShot(120, lambda: self.set_ab_loop_highlight(en, qa, qb, la, lb))

    def sync_to_ql(self, ql_val: float, state: str = "target", force: bool = False) -> None:
        if not self.page_ready:
            return
        q = round(max(0.0, float(ql_val)), 3)
        if not force and abs(q - self._last_synced_ql) < 0.008 and state == self._last_synced_state:
            return
        self._last_synced_ql = q
        self._last_synced_state = state
        self.web_view.page().runJavaScript(f"window.moveCursorToQL({q}, '{state}', {'true' if force else 'false'});")

    def set_cursor_state(self, state: str) -> None:
        if not self.page_ready or state == self._last_synced_state:
            return
        self._last_synced_state = state
        self.web_view.page().runJavaScript(f"window.setCursorColor('{state}');")

    def _on_layout_mode_changed(self, idx: int) -> None:
        self.horizontal_mode = idx == 1
        self._emit_prefs()
        self.render_will_start.emit(t("notation.reason_layout"))
        if self.page_ready:
            self.web_view.page().runJavaScript(f"window.setLayoutMode({'true' if self.horizontal_mode else 'false'});")

    def adjust_zoom(self, delta: float) -> None:
        self.zoom_level = float(np.clip(self.zoom_level + delta, 0.45, 1.80))
        pct = int(round(self.zoom_level * 100))
        self.lbl_zoom.setText(f"{pct}%")
        self._emit_prefs()
        self.render_will_start.emit(t("notation.reason_zoom", pct=pct))
        if self.page_ready:
            msg = t("notation.zoom_loading", pct=pct).replace("'", "\\'")
            sub = t("notation.zoom_sub").replace("'", "\\'")
            self.web_view.page().runJavaScript(f"window.showLoading('{msg}', '{sub}');")
            self._zoom_debounce_timer.start(180)

    def _commit_zoom_to_web(self) -> None:
        if self.page_ready:
            self.web_view.page().runJavaScript(f"window.setZoomLevel({self.zoom_level:.2f});")

    def toggle_follow_cursor(self, checked: bool) -> None:
        self.follow_cursor_enabled = bool(checked)
        self.btn_follow_cursor.setText(t("notation.follow_on") if checked else t("notation.follow_off"))
        self._emit_prefs()
        if self.page_ready:
            self.web_view.page().runJavaScript(f"window.setFollowCursor({'true' if checked else 'false'});")

    def retranslate_ui(self) -> None:
        """Updates labels and buttons in the sheet music control bar according to the active language."""
        self.lbl_engine.setText(t("notation.title"))
        self.cmb_layout_mode.setItemText(0, t("notation.layout_vertical"))
        self.cmb_layout_mode.setItemText(1, t("notation.layout_horizontal"))
        self.btn_follow_cursor.setText(t("notation.follow_on") if self.follow_cursor_enabled else t("notation.follow_off"))
        self.btn_pin.setText(t("common.pin"))
        self.btn_notation_piano.setText(t("common.hide_keyboard"))
        self.btn_notation_fs.setText(t("common.fullscreen"))

    def center_cursor(self) -> None:
        if self.page_ready:
            self.web_view.page().runJavaScript("window.scrollToCursor(true);")

    def set_ab_loop_highlight(self, enabled: bool, ql_a: float, ql_b: float, label_a: str = "A", label_b: str = "B") -> None:
        self._pending_ab_state = (bool(enabled), float(ql_a), float(ql_b), str(label_a), str(label_b))
        if not self.page_ready:
            return
        en_js = "true" if enabled else "false"
        la = json.dumps(str(label_a))
        lb = json.dumps(str(label_b))
        self.web_view.page().runJavaScript(
            f"if (window.setABLoopHighlight) window.setABLoopHighlight({en_js}, {ql_a:.4f}, {ql_b:.4f}, {la}, {lb});"
        )
