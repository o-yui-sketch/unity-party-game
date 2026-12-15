import unittest

from PIL import Image, ImageDraw

from vision import (
    GuideEndpoints,
    RankCenter,
    detect_guide_endpoints,
    detect_rank_centers,
    detect_stage_bounds,
    fit_stage_bounds,
    guide_direction_from_origin,
    match_rank_to_guide_axis,
)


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


class DetectGuideEndpointsTests(unittest.TestCase):
    def test_detects_direction_axis_of_a_colored_aiming_arrow(self):
        image = Image.new("RGB", (320, 360), "#151515")
        draw = ImageDraw.Draw(image)
        draw.polygon(
            ((60, 300), (230, 40), (185, 220)),
            fill="#7dbce8",
        )

        endpoints = detect_guide_endpoints(image, (20, 20, 280, 340))

        self.assertIsNotNone(endpoints)
        first, second = endpoints.first, endpoints.second
        axis_x, axis_y = second[0] - first[0], second[1] - first[1]
        arrow_x, arrow_y = 230 - 60, 40 - 300
        alignment = abs(
            (axis_x * arrow_x + axis_y * arrow_y)
            / ((axis_x**2 + axis_y**2) ** 0.5 * (arrow_x**2 + arrow_y**2) ** 0.5)
        )
        self.assertGreater(alignment, 0.95)

    def test_returns_no_guide_for_a_uniform_dark_image(self):
        image = Image.new("RGB", (320, 360), "#151515")

        self.assertIsNone(detect_guide_endpoints(image, (20, 20, 280, 340)))

    def test_orients_detected_axis_away_from_confirmed_origin(self):
        endpoints = GuideEndpoints((10, 10), (100, 100))

        self.assertEqual(guide_direction_from_origin((0, 0), endpoints), (100, 100))
        self.assertEqual(guide_direction_from_origin((110, 110), endpoints), (-100, -100))

    def test_matches_the_closest_rank_center_near_the_guide_axis(self):
        candidates = [
            RankCenter("1st", (40, 35, 60, 45), (50, 50), 0.9),
            RankCenter("2nd", (35, 55, 55, 65), (45, 60), 0.9),
        ]

        match = match_rank_to_guide_axis(
            GuideEndpoints((60, 40), (90, 10)), candidates, 100
        )

        self.assertIs(match, candidates[0])

    def test_rejects_rank_centers_far_from_the_guide_axis(self):
        candidate = RankCenter("1st", (40, 35, 60, 45), (50, 75), 0.9)

        match = match_rank_to_guide_axis(
            GuideEndpoints((60, 40), (90, 10)), [candidate], 100
        )

        self.assertIsNone(match)

    def test_rejects_ambiguous_rank_centers_near_the_guide_axis(self):
        candidates = [
            RankCenter("1st", (40, 35, 60, 45), (50, 50), 0.9),
            RankCenter("2nd", (39, 36, 59, 46), (49, 51), 0.9),
        ]

        match = match_rank_to_guide_axis(
            GuideEndpoints((60, 40), (90, 10)), candidates, 100
        )

        self.assertIsNone(match)

    def test_rejects_non_positive_stage_height(self):
        with self.assertRaises(ValueError):
            match_rank_to_guide_axis(GuideEndpoints((0, 0), (1, 1)), [], 0)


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
