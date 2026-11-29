"""Pencere çerçevesi: tam ekran, klavye gizleme, kenar kaydırma, UI ölçekleme ve çift tık sıfırlama."""

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np
from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSlider,
    QSpinBox,
    QWidget,
)

from src.utils.constants import DEFAULT_PROFILE
from src.utils.i18n import t

_THEME_QSS_PATH = Path(__file__).resolve().parent / "assets" / "studio_theme.qss"


class WindowChromeManager:
    """Ana pencerenin tam ekran, kenar hover çekmeceleri, ölçek ve varsayılan sıfırlama yöneticisi."""

    def __init__(
        self,
        window: QMainWindow,
        global_settings: Dict[str, Any],
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.window = window
        self.global_settings = global_settings
        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb

        self.fullscreen_buttons: List[QPushButton] = []
        self.piano_toggle_buttons: List[QPushButton] = []
        self.canvas_fullscreen_active: bool = False
        self.fs_piano_visible: bool = True
        self._defaults_registered: bool = False
        self._theme_template: str = _THEME_QSS_PATH.read_text(encoding="utf-8")

        # Görünüm/çekmece referansları (attach_views ile atanır)
        self.workspace_stack: Any = None
        self.piano_group: Any = None
        self.piano_widget: Any = None
        self.sidebar_frame: Any = None
        self.top_bar: Any = None
        self.education_view: Any = None
        self.waterfall_view: Any = None
        self.performance_view: Any = None
        self.midi_calib_view: Any = None
        self.dockable_sidebar: Any = None
        self.dockable_top_bar: Any = None

    def attach_views(
        self,
        *,
        workspace_stack: Any,
        piano_group: Any,
        piano_widget: Any,
        sidebar_frame: Any,
        top_bar: Any,
        education_view: Any,
        waterfall_view: Any,
        performance_view: Any,
        midi_calib_view: Any,
        dockable_sidebar: Any,
        dockable_top_bar: Any,
    ) -> None:
        """Kurulum tamamlandıktan sonra ilgili görünüm ve çekmece referanslarını bağlar."""
        self.workspace_stack = workspace_stack
        self.piano_group = piano_group
        self.piano_widget = piano_widget
        self.sidebar_frame = sidebar_frame
        self.top_bar = top_bar
        self.education_view = education_view
        self.waterfall_view = waterfall_view
        self.performance_view = performance_view
        self.midi_calib_view = midi_calib_view
        self.dockable_sidebar = dockable_sidebar
        self.dockable_top_bar = dockable_top_bar

    def register_all_widget_defaults(self) -> None:
        """Uygulamadaki tüm ayar bileşenlerinin kendi varsayılan değerlerini kaydeder."""
        if self._defaults_registered:
            return
        self._defaults_registered = True

        explicit_defaults = {
            self.top_bar.spn_ui_scale if self.top_bar else None: 100,
            self.performance_view.spn_octave if self.performance_view else None: DEFAULT_PROFILE["octave"],
            self.performance_view.spn_transpose if self.performance_view else None: DEFAULT_PROFILE["transpose"],
            self.performance_view.spn_def_vel if self.performance_view else None: DEFAULT_PROFILE["default_velocity"],
            self.performance_view.spn_humanize if self.performance_view else None: DEFAULT_PROFILE["humanize"],
            self.performance_view.spn_bpm if self.performance_view else None: 120,
            self.performance_view.cmb_signature if self.performance_view else None: "4/4",
            self.performance_view.spn_perf_tempo_pct if self.performance_view else None: 100,
            self.education_view.spn_edu_tempo_pct if self.education_view else None: 100,
            self.education_view.cmb_edu_root if self.education_view else None: "C",
            self.education_view.spn_edu_octave if self.education_view else None: 4,
            self.midi_calib_view.sld_global_slope if self.midi_calib_view else None: 0,
        }
        if self.waterfall_view is not None:
            explicit_defaults[self.waterfall_view.spn_lookahead] = 2800
            explicit_defaults[self.waterfall_view.spn_tempo] = 100
            explicit_defaults[self.waterfall_view.spn_wf_target_tempo] = 100

        for widget, def_val in explicit_defaults.items():
            if widget is not None:
                widget.setProperty("default_val", def_val)
                prefix = widget.toolTip() + "\n" if widget.toolTip() else ""
                widget.setToolTip(f"{prefix}{t('chrome.dbl_default_val', val=def_val)}")

        for widget in self.window.findChildren((QSlider, QSpinBox, QComboBox, QCheckBox)):
            if widget.property("default_val") is None:
                if isinstance(widget, (QSlider, QSpinBox)):
                    dv: Any = widget.value()
                elif isinstance(widget, QComboBox):
                    dv = widget.currentIndex()
                elif isinstance(widget, QCheckBox):
                    dv = widget.isChecked()
                else:
                    continue
                widget.setProperty("default_val", dv)
                prefix = widget.toolTip() + "\n" if widget.toolTip() else ""
                widget.setToolTip(f"{prefix}{t('chrome.dbl_reset')}")

        for fl in self.window.findChildren(QFormLayout):
            for row in range(fl.rowCount()):
                lbl_item = fl.itemAt(row, QFormLayout.ItemRole.LabelRole)
                fld_item = fl.itemAt(row, QFormLayout.ItemRole.FieldRole)
                if not (lbl_item and fld_item and lbl_item.widget()):
                    continue
                target_w = fld_item.widget()
                if target_w is None and fld_item.layout():
                    for idx in range(fld_item.layout().count()):
                        cand = fld_item.layout().itemAt(idx).widget()
                        if isinstance(cand, (QSlider, QSpinBox, QComboBox, QCheckBox)):
                            target_w = cand
                            break
                if target_w is not None:
                    lbl_w = lbl_item.widget()
                    lbl_w.setProperty("linked_control", target_w)
                    lbl_w.setToolTip(t("chrome.dbl_label"))

    def reset_single_widget_to_default(self, widget: Optional[QWidget]) -> bool:
        """Çift tıklanan kontrolü veya bağlı olduğu etiketin kontrolünü varsayılan değerine döndürür."""
        if not self._defaults_registered:
            self.register_all_widget_defaults()
        if widget is None:
            return False
        if isinstance(widget, QLabel) and widget.property("linked_control") is not None:
            widget = widget.property("linked_control")
        if isinstance(widget, QLineEdit) and isinstance(widget.parentWidget(), QAbstractSpinBox):
            widget = widget.parentWidget()

        def_val = widget.property("default_val")
        if def_val is None:
            return False

        if isinstance(widget, QSlider):
            norm_min = widget.property("norm_min")
            norm_max = widget.property("norm_max")
            btn_ext = widget.property("ext_button")
            if btn_ext is not None and btn_ext.isChecked():
                btn_ext.setChecked(False)
            if norm_min is not None and norm_max is not None:
                widget.setRange(int(norm_min), int(norm_max))
            widget.setValue(int(def_val))
            return True
        if isinstance(widget, QSpinBox):
            widget.setValue(int(def_val))
            self._clear_focus_cb()
            return True
        if isinstance(widget, QComboBox):
            if isinstance(def_val, str):
                idx = widget.findText(def_val)
                if idx >= 0:
                    widget.setCurrentIndex(idx)
            else:
                widget.setCurrentIndex(int(def_val))
            self._clear_focus_cb()
            return True
        if isinstance(widget, QCheckBox):
            widget.setChecked(bool(def_val))
            self._clear_focus_cb()
            return True
        return False

    def adjust_ui_scale(self, delta: int) -> None:
        cur = int(self.global_settings.get("ui_scale_pct", 100))
        new_pct = int(np.clip(cur + delta, 75, 145))
        if self.top_bar is not None:
            self.top_bar.spn_ui_scale.setValue(new_pct)
        else:
            self.apply_ui_scale(new_pct)

    def apply_ui_scale(self, pct: int) -> None:
        pct = int(np.clip(pct, 75, 145))
        self.global_settings["ui_scale_pct"] = pct
        self._save_settings_cb()
        s = pct / 100.0

        base_font_px = max(9, int(round(12 * s)))
        sm_font_px = max(8, int(round(10 * s)))
        lg_font_px = max(11, int(round(14 * s)))
        pad_v = max(2, int(round(5 * s)))
        pad_h = max(5, int(round(10 * s)))
        rad_sz = max(12, int(round(17 * s)))

        qss = self._theme_template
        for token, val in (
            ("{base_font_px}", str(base_font_px)),
            ("{sm_font_px}", str(sm_font_px)),
            ("{group_margin_top}", str(max(6, int(round(8 * s))))),
            ("{group_padding_top}", str(max(8, int(round(10 * s))))),
            ("{pad_v}", str(pad_v)),
            ("{pad_h}", str(pad_h)),
            ("{input_pad}", str(max(2, int(round(4 * s))))),
            ("{tab_pad_v}", str(pad_v + 1)),
            ("{tab_pad_h}", str(pad_h + 2)),
            ("{radio_pad}", str(max(3, int(round(5 * s))))),
            ("{radio_spacing}", str(max(4, int(round(7 * s))))),
            ("{rad_sz}", str(rad_sz)),
        ):
            qss = qss.replace(token, val)
        self.window.setStyleSheet(qss)

        if self.sidebar_frame is not None:
            self.sidebar_frame.setMinimumWidth(max(130, int(round(150 * s))))
            self.sidebar_frame.setMaximumWidth(max(210, int(round(285 * s))))
            self.sidebar_frame.setStyleSheet(
                f"QFrame {{ background-color: #16161c; border: 1px solid #2e2e3a; border-radius: 8px; }}"
                f"QPushButton {{ text-align: left; padding: {max(6, int(round(10 * s)))}px {max(8, int(round(11 * s)))}px; "
                f"font-size: {lg_font_px - 1}px; font-weight: bold; "
                f"border: 1px solid transparent; border-radius: 6px; background-color: transparent; color: #b8b8c8; }}"
                f"QPushButton:hover {{ background-color: #252530; color: #ffffff; }}"
                f"QPushButton:checked {{ background-color: #0078d7; color: #ffffff; border: 1px solid #48cae4; }}"
            )

        if self.top_bar is not None:
            for pw in self.top_bar.lbl_pedals.values():
                pw.setMinimumSize(max(96, int(round(130 * s))), max(24, int(round(29 * s))))

        if self.piano_group is not None and self.piano_widget is not None:
            self.piano_widget.setMinimumHeight(max(85, int(round(105 * s))))
            self.piano_group.setMinimumHeight(max(105, int(round(130 * s))))
            self.piano_group.setMaximumHeight(max(280, int(round(410 * s))))

    def toggle_canvas_fullscreen(self) -> None:
        self.canvas_fullscreen_active = not self.canvas_fullscreen_active
        ws_idx = self.workspace_stack.currentIndex() if self.workspace_stack else 0
        edu = self.education_view
        wf = self.waterfall_view
        notation = edu.notation_view if edu is not None else None

        if self.canvas_fullscreen_active:
            for dock in (self.dockable_sidebar, self.dockable_top_bar):
                if dock is not None:
                    dock.in_fullscreen = True
                    dock.set_pinned(False)
            if ws_idx == 1 and edu is not None:
                edu.dockable_edu_left.in_fullscreen = True
                edu.dockable_edu_left.set_pinned(False)
                if notation is not None:
                    notation.dockable_ctrl_bar.in_fullscreen = True
                    notation.dockable_ctrl_bar.set_pinned(False)
                    notation.btn_notation_piano.setVisible(True)
            elif ws_idx == 2 and wf is not None:
                wf.dockable_wf_controls.in_fullscreen = True
                wf.dockable_wf_controls.set_pinned(False)
                wf.btn_wf_piano.setVisible(True)
            self.piano_group.setVisible(self.fs_piano_visible)
            self.window.showFullScreen()
        else:
            sb_pref = bool(self.global_settings.get("sidebar_pinned", True))
            tb_pref = bool(self.global_settings.get("top_bar_pinned", True))
            if self.dockable_sidebar is not None:
                self.dockable_sidebar.in_fullscreen = False
                self.dockable_sidebar.set_pinned(sb_pref)
            if self.dockable_top_bar is not None:
                self.dockable_top_bar.in_fullscreen = False
                self.dockable_top_bar.set_pinned(tb_pref)
            if edu is not None:
                edu.dockable_edu_left.in_fullscreen = False
                edu.dockable_edu_left.set_pinned(True)
                if notation is not None:
                    notation.dockable_ctrl_bar.in_fullscreen = False
                    notation.dockable_ctrl_bar.set_pinned(True)
                    notation.btn_notation_piano.setVisible(False)
                cw = self.window.centralWidget()
                tot_w = max(1000, edu.edu_splitter.width() or (cw.width() if cw else 1200))
                edu.edu_splitter.setSizes([310, max(200, tot_w - 310)])
            if wf is not None:
                wf.dockable_wf_controls.in_fullscreen = False
                wf.dockable_wf_controls.set_pinned(True)
                wf.btn_wf_piano.setVisible(False)
            self.piano_group.setVisible(True)
            self.window.showNormal()

        self.retranslate_ui()
        self._clear_focus_cb()

    def toggle_piano_visibility(self) -> None:
        if not self.canvas_fullscreen_active:
            self.piano_group.setVisible(True)
            return
        new_state = not self.piano_group.isVisible()
        self.fs_piano_visible = new_state
        self.piano_group.setVisible(new_state)
        self.retranslate_ui()
        self._clear_focus_cb()

    def retranslate_ui(self) -> None:
        """Tam ekran ve klavye görünürlük düğmelerinin metinlerini aktif dile göre günceller."""
        fs_txt = t("common.exit_fullscreen") if self.canvas_fullscreen_active else t("common.fullscreen")
        for btn in self.fullscreen_buttons:
            btn.setText(fs_txt)
        kb_txt = t("common.show_keyboard") if not self.fs_piano_visible else t("common.hide_keyboard")
        for btn in self.piano_toggle_buttons:
            btn.setText(kb_txt)
        for lbl in self.window.findChildren(QLabel):
            if lbl.property("linked_control") is not None:
                lbl.setToolTip(t("chrome.dbl_label"))

    def _update_edge_dock(self, dock: Any, coord: int, span_ok: bool, size: int) -> None:
        if dock is None or dock.is_pinned:
            return
        if coord <= 16 and span_ok:
            dock.slide_in()
        elif dock.is_open:
            if coord > size + 25:
                dock.start_hide_timer()
            else:
                dock.cancel_hide_timer()

    def handle_edge_hover(self, lp: QPoint) -> None:
        edu = self.education_view
        wf = self.waterfall_view
        notation = edu.notation_view if edu is not None else None
        all_docks = (
            self.dockable_sidebar,
            self.dockable_top_bar,
            edu.dockable_edu_left if edu else None,
            wf.dockable_wf_controls if wf else None,
            notation.dockable_ctrl_bar if notation else None,
        )
        if QApplication.activePopupWidget() is not None:
            for dock in all_docks:
                if dock is not None:
                    dock.cancel_hide_timer()
            return

        cw = self.window.centralWidget()
        if cw is None or self.workspace_stack is None:
            return
        w, h = cw.width(), cw.height()
        ws_idx = self.workspace_stack.currentIndex()
        in_fs = self.canvas_fullscreen_active

        if ws_idx == 1 and in_fs and edu is not None:
            self._update_edge_dock(edu.dockable_edu_left, lp.x(), 0 <= lp.y() <= h, edu.dockable_edu_left.overlay_frame.width())
            if notation is not None:
                self._update_edge_dock(notation.dockable_ctrl_bar, lp.y(), 0 <= lp.x() <= w, notation.dockable_ctrl_bar.overlay_frame.height())
        elif ws_idx == 2 and in_fs and wf is not None:
            self._update_edge_dock(wf.dockable_wf_controls, lp.y(), 0 <= lp.x() <= w, wf.dockable_wf_controls.overlay_frame.height())

        if (not in_fs) or (ws_idx != 1):
            if self.dockable_sidebar is not None:
                self._update_edge_dock(self.dockable_sidebar, lp.x(), 0 <= lp.y() <= h, self.dockable_sidebar.overlay_frame.width())
        if (not in_fs) or (ws_idx not in (1, 2)):
            if self.dockable_top_bar is not None:
                self._update_edge_dock(self.dockable_top_bar, lp.y(), 0 <= lp.x() <= w, self.dockable_top_bar.overlay_frame.height())
