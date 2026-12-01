"""Unit tests for the VelocityCurveModel 5-point spline/LUT."""

from __future__ import annotations

import unittest

from src.midi.velocity_curve import LEVEL_NAMES, VelocityCurveModel


class TestVelocityCurveModel(unittest.TestCase):
    def test_linear_preset_is_identity(self) -> None:
        model = VelocityCurveModel()
        self.assertTrue(model.apply_preset("linear"))
        self.assertEqual(model.map_velocity(0), 0)
        for v in (1, 15, 45, 75, 105, 127):
            self.assertEqual(model.map_velocity(v), v)

    def test_soft_and_hard_presets_shape_mid_velocity(self) -> None:
        model = VelocityCurveModel()
        self.assertTrue(model.apply_preset("soft"))
        soft_mid = model.map_velocity(64)
        self.assertTrue(model.apply_preset("hard"))
        hard_mid = model.map_velocity(64)
        self.assertGreater(soft_mid, 64)
        self.assertLess(hard_mid, 64)

    def test_profile_roundtrip_and_monotonic_x_clamping(self) -> None:
        model = VelocityCurveModel()
        model.load_from_profile_dict({
            LEVEL_NAMES[0]: 50,
            LEVEL_NAMES[1]: 20,  # decreasing value should be monotonically clamped
            LEVEL_NAMES[2]: 80,
            LEVEL_NAMES[3]: 100,
            LEVEL_NAMES[4]: 127,
            "y_points": [20, 50, 80, 110, 127],
            "slopes": [0.5, 0.2, 0.0, -0.2, -0.5, 0.0],
        })
        self.assertGreater(model.x_points[1], model.x_points[0])
        exported: dict = {}
        model.export_to_profile_dict(exported)
        self.assertEqual(exported["y_points"], [20, 50, 80, 110, 127])
        self.assertEqual(len(exported["slopes"]), 6)

    def test_set_node_x_and_all_slopes(self) -> None:
        model = VelocityCurveModel()
        self.assertTrue(model.set_node_x("Normal", 82))
        self.assertEqual(model.x_points[2], 82)
        self.assertFalse(model.set_node_x("Invalid", 50))
        model.set_all_slopes(1.0)
        self.assertEqual(model.slopes, [1.0] * 6)
        self.assertGreater(model.map_velocity(60), 60)


if __name__ == "__main__":
    unittest.main()
