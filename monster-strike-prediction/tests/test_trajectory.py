import unittest

from trajectory import trace_reflections


class TraceReflectionsTests(unittest.TestCase):
    def test_horizontal_path_alternates_between_left_and_right_walls(self):
        segments = trace_reflections((0, 0, 100, 100), (50, 40), (1, 0), 3)

        self.assertEqual(
            segments,
            [
                ((50, 40), (100, 40)),
                ((100, 40), (0, 40)),
                ((0, 40), (100, 40)),
            ],
        )

    def test_corner_hit_reflects_both_axes(self):
        segments = trace_reflections((0, 0, 100, 100), (50, 50), (1, 1), 2)

        self.assertEqual(
            segments,
            [
                ((50, 50), (100, 100)),
                ((100, 100), (0, 0)),
            ],
        )

    def test_reflects_from_internal_block_then_outer_walls(self):
        segments = trace_reflections(
            (0, 0, 100, 100),
            (20, 50),
            (1, 0),
            3,
            blocks=((40, 30, 60, 70),),
        )

        self.assertEqual(
            segments,
            [
                ((20, 50), (40, 50)),
                ((40, 50), (0, 50)),
                ((0, 50), (40, 50)),
            ],
        )

    def test_block_corner_reflects_both_axes(self):
        segments = trace_reflections(
            (0, 0, 100, 100),
            (20, 20),
            (1, 1),
            2,
            blocks=((40, 40, 60, 60),),
        )

        self.assertEqual(
            segments,
            [
                ((20, 20), (40, 40)),
                ((40, 40), (0, 0)),
            ],
        )

    def test_rejects_launch_point_inside_block(self):
        with self.assertRaisesRegex(ValueError, "must not be inside"):
            trace_reflections(
                (0, 0, 100, 100),
                (50, 50),
                (1, 0),
                1,
                blocks=((40, 40, 60, 60),),
            )

    def test_rejects_blocks_outside_wall_bounds_or_overlapping(self):
        with self.assertRaisesRegex(ValueError, "inside the wall bounds"):
            trace_reflections(
                (0, 0, 100, 100),
                (20, 20),
                (1, 1),
                1,
                blocks=((90, 90, 110, 110),),
            )
        with self.assertRaisesRegex(ValueError, "must not overlap"):
            trace_reflections(
                (0, 0, 100, 100),
                (10, 10),
                (1, 1),
                1,
                blocks=((20, 20, 50, 50), (40, 40, 60, 60)),
            )

    def test_rejects_zero_direction_and_start_outside_bounds(self):
        with self.assertRaises(ValueError):
            trace_reflections((0, 0, 100, 100), (50, 50), (0, 0), 1)
        with self.assertRaises(ValueError):
            trace_reflections((0, 0, 100, 100), (101, 50), (1, 0), 1)


if __name__ == "__main__":
    unittest.main()
