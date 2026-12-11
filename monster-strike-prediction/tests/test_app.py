import unittest
from unittest.mock import Mock

from app import PredictorApp


class SetLaunchPointTests(unittest.TestCase):
    def setUp(self):
        self.app = PredictorApp.__new__(PredictorApp)
        self.app.mode_text = Mock()
        self.app.status = Mock()
        self.app.origin = None
        self.app.direction = (1, 1)
        self.app.selected_rank = "2nd"
        self.app.mode = "rank"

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


if __name__ == "__main__":
    unittest.main()
