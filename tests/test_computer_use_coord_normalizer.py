import contextlib
import io
import json
import unittest
from computer_use_coord_normalizer import (
    CoordNormalizer,
    CoordTransformError,
    DisplayGeometry,
    RectZone,
    ViewportState,
)
from computer_use_coord_normalizer.cli import main


class TestComputerUseCoordNormalizer(unittest.TestCase):
    def test_retina_crop_and_scroll_roundtrip(self):
        disp = DisplayGeometry("retina", origin_x=0, origin_y=0, logical_width=1440, logical_height=900, scale_factor=2.0)
        vp = ViewportState(scroll_y=400.0, crop_x=100.0, crop_y=50.0, crop_width=800.0, crop_height=600.0)
        norm = CoordNormalizer()
        pt = norm.to_screen_logical(500.0, 500.0, disp, viewport=vp)
        self.assertEqual(pt.logical_x, 500.0)
        self.assertEqual(pt.logical_y, 350.0)
        self.assertEqual(pt.physical_x, 1000)
        self.assertEqual(pt.document_y, 750.0)
        nx, ny = norm.to_normalized(pt.logical_x, pt.logical_y, disp, viewport=vp)
        self.assertEqual((nx, ny), (500.0, 500.0))

    def test_multi_monitor_negative_origin_and_lookup(self):
        left = DisplayGeometry("left", origin_x=-1920, origin_y=0, logical_width=1920, logical_height=1080, scale_factor=1.0)
        main_disp = DisplayGeometry("main", origin_x=0, origin_y=0, logical_width=1920, logical_height=1080, scale_factor=1.5)
        pt = CoordNormalizer().to_screen_logical(500.0, 500.0, left)
        self.assertEqual(pt.logical_x, -960.0)
        found = CoordNormalizer.find_display_for_point(pt.logical_x, pt.logical_y, [left, main_disp])
        self.assertEqual(found.display_id, "left")

    def test_safe_margin_clamping_and_forbidden_zone(self):
        disp = DisplayGeometry("main", 0, 0, 1000, 800, 1.0)
        norm = CoordNormalizer()
        clamped = norm.to_screen_logical(0.0, 0.0, disp, clamp_margin=8.0)
        self.assertTrue(clamped.clamped)
        self.assertEqual((clamped.logical_x, clamped.logical_y), (8.0, 8.0))

        with self.assertRaises(CoordTransformError):
            norm.to_screen_logical(500.0, 10.0, disp, forbidden_zones=[RectZone(0, 0, 1000, 24, "top_bar")])

    def test_out_of_bounds_strict_vs_non_strict(self):
        disp = DisplayGeometry("main", 0, 0, 1000, 800, 1.0)
        norm = CoordNormalizer()
        with self.assertRaises(CoordTransformError):
            norm.to_screen_logical(1200.0, 500.0, disp, strict_bounds=True)
        pt = norm.to_screen_logical(1200.0, 500.0, disp, strict_bounds=False)
        self.assertTrue(pt.clamped)
        self.assertEqual(pt.logical_x, 999.0)

    def test_cli_main_success_and_error(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--x", "250", "--y", "500", "--width", "1000", "--height", "800", "--dpi-scale", "2"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["logical"], [250.0, 400.0])
        self.assertEqual(data["physical"], [500, 800])

        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            rc2 = main(["--x", "1500"])
        self.assertEqual(rc2, 1)


if __name__ == "__main__":
    unittest.main()
