"""Headless PyQt6 (QT_QPA_PLATFORM=offscreen) pure widget and signal/slot wiring tests."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication

from src.ui.widgets.about_dialog import AboutLicensesDialog
from src.ui.widgets.fx_graphs import (
    InteractiveCompressorGraphWidget,
    InteractiveEQGraphWidget,
    InteractiveXYPadWidget,
)
from src.ui.widgets.pedal_indicator import PedalIndicatorWidget
from src.ui.widgets.piano_keyboard import Piano88Widget
from src.ui.widgets.slider_factory import build_extreme_slider_row, format_fx_value
from src.ui.widgets.velocity_curve_graph import VelocityCurveGraphWidget
from src.ui.widgets.waterfall_canvas import WaterfallCanvasWidget
from src.utils.constants import DEFAULT_PEDALBOARD_FX_PARAMS


class TestUiWidgetsHeadless(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(["piano_studio_test"])

    def test_velocity_curve_graph_widget_presets_and_signal(self) -> None:
        widget = VelocityCurveGraphWidget()
        fired: list[bool] = []
        widget.curve_changed.connect(lambda: fired.append(True))

        widget.apply_preset("soft")
        self.assertEqual(len(fired), 1)
        soft_val = int(widget.lut[64])
        self.assertGreater(soft_val, 64)

        widget.apply_preset("linear")
        widget.set_all_slopes(-0.8)
        self.assertEqual(len(fired), 3)
        self.assertLess(int(widget.lut[64]), 64)

        exported: dict = {}
        widget.export_to_profile_dict(exported)
        self.assertEqual(len(exported["y_points"]), 5)
        self.assertEqual(len(exported["slopes"]), 6)

    def test_piano_keyboard_and_pedal_indicator_headless(self) -> None:
        kb = Piano88Widget()
        kb.set_note_state(60, 100, True)
        self.assertIn(60, kb.active_notes)
        kb.set_note_state(60, 0, False)
        self.assertNotIn(60, kb.active_notes)

        ped = PedalIndicatorWidget("UNA CORDA", "UC")
        ped.set_pedal_state(True, 0.75)
        self.assertTrue(ped.active)
        self.assertAlmostEqual(ped.level, 0.75, places=3)
        full_min_w = ped.minimumWidth()
        ped.set_compact(True, 1.0)
        self.assertTrue(ped._compact)
        self.assertLess(ped.minimumWidth(), full_min_w)
        ped.set_compact(False, 1.0)
        self.assertFalse(ped._compact)
        self.assertEqual(ped.minimumWidth(), full_min_w)

    def test_waterfall_canvas_and_fx_graphs_instantiate(self) -> None:
        kb = Piano88Widget()
        canvas = WaterfallCanvasWidget(kb)
        self.assertEqual(canvas.lookahead_sec, 2.8)

        fx_params = DEFAULT_PEDALBOARD_FX_PARAMS.copy()
        eq = InteractiveEQGraphWidget(fx_params)
        comp = InteractiveCompressorGraphWidget(fx_params)
        xy = InteractiveXYPadWidget(
            fx_params, "reverb_room_size", "reverb_wet_level",
            (0, 100), (0, 100), "Reverb", "Room", "Wet",
            DEFAULT_PEDALBOARD_FX_PARAMS, QColor(72, 202, 228),
        )
        self.assertIsNotNone(eq)
        self.assertIsNotNone(comp)
        self.assertIsNotNone(xy)

    def test_slider_factory_extreme_toggle_and_formatting(self) -> None:
        self.assertEqual(format_fx_value(24, 0.1, "dB"), "2.4 dB")
        self.assertEqual(format_fx_value(85, 1.0, "%"), "85 %")

        changes: list[int] = []
        _, sld, lbl, btn = build_extreme_slider_row(
            70, 0, 100, -100, 300, "%",
            lambda v, label: (changes.append(v), label.setText(f"{v} %")),
        )
        self.assertFalse(btn.isChecked())
        btn.setChecked(True)
        self.assertEqual(sld.maximum(), 300)
        sld.setValue(220)
        self.assertEqual(changes[-1], 220)
        self.assertEqual(lbl.text(), "220 %")

    def test_about_licenses_dialog_headless(self) -> None:
        dlg_empty = AboutLicensesDialog(pack_status=None)
        self.assertIn("AGPL-3.0", dlg_empty.lbl_app_meta.text())
        self.assertIn("ye-tokac/piano_studio_pro", dlg_empty.lbl_app_meta.text())
        self.assertIn("CC BY 4.0", dlg_empty.lbl_bitklavier.text())
        self.assertIn("CC BY 3.0", dlg_empty.lbl_salamander.text())
        self.assertIn("No .pspk", dlg_empty.lbl_active_pack.text())

        dlg_loaded = AboutLicensesDialog(
            pack_status={
                "loaded": True,
                "name": "The bitKlavier Grand (Steinway D)",
                "license": "CC BY 4.0",
                "attribution": "Dan Trueman & Princeton University",
            }
        )
        self.assertIn("The bitKlavier Grand", dlg_loaded.lbl_active_pack.text())
        self.assertIn("Dan Trueman", dlg_loaded.lbl_active_pack.text())
        self.assertIn("CC BY 4.0", dlg_loaded.lbl_active_pack.text())


if __name__ == "__main__":
    unittest.main()
