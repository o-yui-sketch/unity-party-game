import unittest

from PIL import Image, ImageDraw

from vision import detect_rank_centers, detect_stage_bounds, fit_stage_bounds


class DetectStageBoundsTests(unittest.TestCase):
    def test_prefers_red_wall_rectangle_with_an_eight_to_nine_ratio(self):
        image = Image.new("RGB", (560, 800), "#080808")
        draw = ImageDraw.Draw(image)
        draw.rectangle((60, 120, 500, 615), outline="#ff2020", width=6)
        draw.rectangle((20, 650, 540, 760), fill="#512080")

        bounds = detect_stage_bounds(image)

        self.assertIsNotNone(bounds)
        left, top, right, bottom = bounds
        self.assertAlmostEqual(left, 60, delta=5)
        self.assertAlmostEqual(top, 120, delta=5)
        self.assertAlmostEqual(right, 500, delta=5)
        self.assertAlmostEqual(bottom, 615, delta=5)
        self.assertAlmostEqual((right - left) / (bottom - top), 8 / 9, places=2)

    def test_selects_largest_colorful_region_over_phone_bars_and_hud(self):
        image = Image.new("RGB", (240, 600), "#080808")
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 80, 229, 419), fill="#512080")
        draw.rectangle((20, 450, 220, 500), fill="#d0a000")
        draw.rectangle((30, 20, 60, 32), fill="#b03050")

        bounds = detect_stage_bounds(image)

        self.assertIsNotNone(bounds)
        left, top, right, bottom = bounds
        self.assertAlmostEqual((right - left) / (bottom - top), 8 / 9)
        self.assertAlmostEqual((left + right) / 2, 120)
        self.assertAlmostEqual((top + bottom) / 2, 250)

    def test_returns_none_for_a_uniform_dark_screen(self):
        image = Image.new("RGB", (240, 600), "#080808")

        self.assertIsNone(detect_stage_bounds(image))


class FitStageBoundsTests(unittest.TestCase):
    def test_fits_selection_to_fixed_ratio_and_keeps_it_inside_image(self):
        bounds = fit_stage_bounds((180, 130, 420, 470), (500, 500))
        left, top, right, bottom = bounds

        self.assertAlmostEqual((right - left) / (bottom - top), 8 / 9)
        self.assertAlmostEqual((left + right) / 2, 300)
        self.assertAlmostEqual((top + bottom) / 2, 300)
        self.assertGreaterEqual(left, 0)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(right, 500)
        self.assertLessEqual(bottom, 500)

    def test_moves_stage_box_inside_image_without_changing_ratio(self):
        bounds = fit_stage_bounds((-30, -40, 150, 210), (400, 400))
        left, top, right, bottom = bounds

        self.assertAlmostEqual((right - left) / (bottom - top), 8 / 9)
        self.assertGreaterEqual(left, 0)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(right, 400)
        self.assertLessEqual(bottom, 400)


class DetectRankCentersTests(unittest.TestCase):
    def test_reads_rank_labels_and_maps_estimated_centers_to_full_image(self):
        image = Image.new("RGB", (200, 200), "#080808")

        class FakeOcr:
            input_shape = None

            def __call__(self, pixels):
                self.input_shape = pixels.shape
                return (
                    [
                        [[[30, 60], [60, 60], [60, 78], [30, 78]], "1st", 0.8],
                        [[[30, 60], [60, 60], [60, 78], [30, 78]], "1st", 0.3],
                        [[[75, 60], [105, 60], [105, 78], [75, 78]], "znd", 0.9],
                        [[[120, 60], [150, 60], [150, 78], [120, 78]], "3rd", 0.95],
                        [[[165, 60], [195, 60], [195, 78], [165, 78]], "4th", 0.98],
                    ],
                    0.01,
                )

        engine = FakeOcr()
        candidates = detect_rank_centers(image, (10, 20, 110, 120), engine)

        self.assertEqual(
            [candidate.rank for candidate in candidates],
            ["1st", "2nd", "3rd", "4th"],
        )
        self.assertEqual(engine.input_shape, (300, 300, 3))
        self.assertEqual(candidates[0].label_bounds, (20.0, 40.0, 30.0, 46.0))
        self.assertAlmostEqual(candidates[0].center[0], 25.0)
        self.assertAlmostEqual(candidates[0].center[1], 50.0)
        self.assertEqual(candidates[0].confidence, 0.8)


if __name__ == "__main__":
    unittest.main()
