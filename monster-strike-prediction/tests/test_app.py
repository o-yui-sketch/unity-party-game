import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import PredictorApp
from vision import GuideEndpoints, RankCenter


class SetLaunchPointTests(unittest.TestCase):
    def setUp(self):
        self.app = PredictorApp.__new__(PredictorApp)
        self.app.mode_text = Mock()
        self.app.status = Mock()
        self.app.origin = None
        self.app.direction = (1, 1)
        self.app.selected_rank = "2nd"
        self.app.mode = "rank"
        self.app.guide_tracking = False

    def test_selecting_rank_candidate_moves_to_direction_mode(self):
        self.app._set_launch_point((40, 60), "3rd")

        self.assertEqual(self.app.origin, (40, 60))
        self.assertIsNone(self.app.direction)
        self.assertEqual(self.app.selected_rank, "3rd")
        self.assertEqual(self.app.mode, "direction")
        self.app.mode_text.set.assert_called_once_with(
            "操作: 赤い発射位置から進行方向へドラッグ"
        )
        self.assertIn("3rdを発射位置に設定しました", self.app.status.set.call_args.args[0])

    def test_manual_launch_point_also_moves_to_direction_mode(self):
        self.app._set_launch_point((80, 90), None)

        self.assertEqual(self.app.origin, (80, 90))
        self.assertIsNone(self.app.direction)
        self.assertIsNone(self.app.selected_rank)
        self.assertEqual(self.app.mode, "direction")
        self.app.mode_text.set.assert_called_once_with(
            "操作: 赤い発射位置から進行方向へドラッグ"
        )


class BlockPlacementTests(unittest.TestCase):
    def setUp(self):
        self.app = PredictorApp.__new__(PredictorApp)
        self.app.frame = SimpleNamespace(width=100, height=100)
        self.app.source_canvas = Mock()
        self.app.source_canvas.canvasx.side_effect = lambda value: value
        self.app.source_canvas.canvasy.side_effect = lambda value: value
        self.app.preview_scale = 1
        self.app.preview_offset = (0, 0)
        self.app.board = (0, 0, 100, 100)
        self.app.blocks = []
        self.app.drag_start = (10, 10)
        self.app.mode = "block"
        self.app.mode_text = Mock()
        self.app.status = Mock()
        self.app.redraw_source = Mock()

    def test_drag_places_a_reflective_block_inside_the_stage(self):
        self.app.on_source_release(SimpleNamespace(x=40, y=50))

        self.assertEqual(self.app.blocks, [(10, 10, 40, 50)])
        self.assertEqual(self.app.mode, "block")
        self.assertIsNone(self.app.drag_start)
        self.assertIn("配置しました", self.app.status.set.call_args.args[0])

    def test_click_removes_the_selected_block(self):
        self.app.blocks = [(10, 10, 40, 50)]
        self.app.drag_start = None
        self.app.mode = "block-delete"

        self.app.on_source_release(SimpleNamespace(x=20, y=20))

        self.assertEqual(self.app.blocks, [])
        self.assertIn("削除しました", self.app.status.set.call_args.args[0])

    def test_rejects_overlapping_block_placement(self):
        self.app.blocks = [(20, 20, 60, 60)]

        self.app.on_source_release(SimpleNamespace(x=40, y=40))

        self.assertEqual(self.app.blocks, [(20, 20, 60, 60)])
        self.assertIn("重ねて配置できません", self.app.status.set.call_args.args[0])


class GuideReflectionRouteTests(unittest.TestCase):
    def test_detected_guide_direction_is_used_to_calculate_wall_reflections(self):
        app = PredictorApp.__new__(PredictorApp)
        app.board = (0, 0, 100, 100)
        app.blocks = []
        app.origin = None
        app.direction = None
        app.selected_rank = "2nd"
        app.mode = "guide-origin"
        app.guide_tracking = False
        app.mode_text = Mock()
        app.status = Mock()
        app.route_error = ""
        app.bounce_count = Mock()
        app.bounce_count.get.return_value = 3

        app._set_guide_launch_point((50, 50), (40, -40))
        segments = app._trace_segments()

        self.assertEqual(app.origin, (50, 50))
        self.assertEqual(app.direction, (40, -40))
        self.assertEqual(app.mode, None)
        self.assertGreaterEqual(len(segments), 2)
        self.assertAlmostEqual(segments[0][1][0], 100)
        self.assertAlmostEqual(segments[0][1][1], 0)
        self.assertIn("壁反射ルート", app.status.set.call_args.args[0])


class ContinuousGuideTrackingTests(unittest.TestCase):
    def setUp(self):
        self.app = PredictorApp.__new__(PredictorApp)
        self.app.guide_tracking = True
        self.app.frame_image = object()
        self.app.board = (0, 0, 100, 100)
        self.app.blocks = []
        self.app.origin = (50, 50)
        self.app.direction = (1, 0)
        self.app.guide_endpoints = None
        self.app.mode = None
        self.app.mode_text = Mock()
        self.app.status = Mock()
        self.app.route_error = ""
        self.app.rank_centers = {}
        self.app.selected_rank = None
        self.app.redraw_source = Mock()
        self.app.bounce_count = Mock()
        self.app.bounce_count.get.return_value = 5

    def test_trace_includes_reflections_from_placed_blocks(self):
        self.app.origin = (20, 50)
        self.app.direction = (1, 0)
        self.app.blocks = [(40, 30, 60, 70)]
        self.app.bounce_count.get.return_value = 3

        segments = self.app._trace_segments()

        self.assertEqual(
            segments,
            [
                ((20, 50), (40, 50)),
                ((40, 50), (0, 50)),
                ((0, 50), (40, 50)),
            ],
        )

    @patch("app.detect_guide_endpoints")
    def test_each_frame_updates_direction_and_reflection_path_from_guide(self, detect):
        detect.side_effect = [
            GuideEndpoints((60, 40), (90, 10)),
            GuideEndpoints((70, 40), (100, 20)),
        ]

        self.app._refresh_actual_guide()
        first_direction = self.app.direction
        first_route = self.app._trace_segments()
        self.app._refresh_actual_guide()
        second_direction = self.app.direction
        second_route = self.app._trace_segments()

        self.assertEqual(detect.call_count, 2)
        self.assertEqual(first_direction, (40, -40))
        self.assertEqual(second_direction, (50, -30))
        self.assertNotEqual(first_route, second_route)
        self.app.redraw_source.assert_called()

    @patch(
        "app.detect_guide_endpoints",
        return_value=GuideEndpoints((60, 40), (90, 10)),
    )
    def test_auto_selects_rank_center_aligned_with_guide_and_draws_route(self, _detect):
        self.app.origin = None
        self.app.rank_centers = {
            "1st": RankCenter("1st", (40, 35, 60, 45), (50, 50), 0.9),
            "2nd": RankCenter("2nd", (35, 55, 55, 65), (45, 60), 0.9),
        }

        self.app._refresh_actual_guide()

        self.assertEqual(self.app.origin, (50, 50))
        self.assertEqual(self.app.direction, (40, -40))
        self.assertEqual(self.app.selected_rank, "1st")
        self.assertIsNone(self.app.mode)
        self.assertGreaterEqual(len(self.app._trace_segments()), 2)
        self.assertIn("自動選択", self.app.status.set.call_args.args[0])

    @patch("app.detect_guide_endpoints", return_value=None)
    def test_missing_guide_clears_old_route_instead_of_showing_stale_prediction(
        self, _detect
    ):
        self.app.direction = (10, 5)

        self.app._refresh_actual_guide()

        self.assertIsNone(self.app.direction)
        self.assertIn("検出できません", self.app.route_error)
        self.app.redraw_source.assert_called_once()


if __name__ == "__main__":
    unittest.main()
