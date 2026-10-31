"""Check map semantics at source/model boundaries and projection landmarks."""
import unittest
import numpy as np
from build_maps import (MISSING, GRAY, BIV, BIV_ANCHORS, add_fallback,
                        colourise, joint_origin, orthographic_coordinates)


class MapChecks(unittest.TestCase):
    def test_class_breaks_enter_upper_bin_and_missing_is_not_zero(self):
        values = np.array([[[799, 99], [800, 100], [1600, 300], [1800, 600],
                            [2000, 900], [MISSING, 0], [0, 0]]], dtype=np.uint16)
        out = colourise(values, np.ones_like(values), 'bivariate')[0]
        np.testing.assert_equal(out[:5], BIV[np.arange(5), np.arange(5)])
        np.testing.assert_equal(out[5], GRAY)
        np.testing.assert_equal(out[6], BIV[0, 0])
        self.assertFalse(np.array_equal(GRAY, BIV[0, 0]))

    def test_interpolated_palette_preserves_original_anchors(self):
        np.testing.assert_equal(BIV[::2, ::2], BIV_ANCHORS)

    def test_native_channel_always_wins_and_prediction_is_coarse(self):
        native = np.full((1, 1440, 2), MISSING, dtype=np.uint16)
        native[0, 0] = [1800, MISSING]
        field = np.full((720, 1440, 2), 9.25, dtype='<f4')
        quality = np.full((720, 1440, 2), 2, dtype='u1')
        quality[360, 1, 0] = 1  # A coarse original is not a fine-grid fill.
        quality[360, 2, 0] = 3  # Extrapolation stays unavailable.
        values, origins = add_fallback(native, field, quality, 360, 720)
        np.testing.assert_equal(values[0, 0], [1800, 925])
        np.testing.assert_equal(origins[0, 0], [1, 2])
        self.assertEqual(values[0, 1, 0], MISSING)
        self.assertEqual(origins[0, 2, 0], 3)
        polar, q = add_fallback(native, field, quality, 0, 720)
        self.assertEqual(polar[0, 0, 1], MISSING)
        self.assertEqual(q[0, 0, 1], 0)

    def test_joint_provenance_retains_both_channel_limits(self):
        np.testing.assert_equal(joint_origin(np.array([[1, 1], [1, 2], [2, 0], [3, 2], [0, 3]])), [1, 2, 0, 3, 3])

    def test_orthographic_landmarks_are_north_up_and_east_right(self):
        lon, lat, inside = orthographic_coordinates(101, 0)
        self.assertAlmostEqual(lon[50, 50], 0)
        self.assertAlmostEqual(lat[50, 50], 0)
        self.assertGreater(lon[50, 75], 0)
        self.assertGreater(lat[25, 50], 0)
        self.assertFalse(inside[0, 0])
        far, _, _ = orthographic_coordinates(101, 180)
        self.assertAlmostEqual(abs(far[50, 50]), 180)


if __name__ == '__main__':
    unittest.main()
