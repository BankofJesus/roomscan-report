import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from roomscan.eval import evaluate, grade
from roomscan.pipeline import build_floorplan
from roomscan.schema import polygon_area
from roomscan.synth import make_case


class SchemaTest(unittest.TestCase):
    def test_area(self):
        self.assertAlmostEqual(polygon_area([(0, 0), (2, 0), (2, 3), (0, 3)]), 6.0)

    def test_degenerate(self):
        self.assertEqual(polygon_area([(0, 0), (1, 1)]), 0.0)


class EvalTest(unittest.TestCase):
    def test_identical_is_perfect(self):
        p = [(0, 0), (3, 0), (3, 3), (0, 3)]
        m = evaluate(p, p)
        self.assertEqual(m["iou"], 1.0)
        self.assertAlmostEqual(m["area_err_pct"], 0.0)

    def test_disjoint_is_zero(self):
        a = [(0, 0), (2, 0), (2, 2), (0, 2)]
        b = [(10, 10), (12, 10), (12, 12), (10, 12)]
        self.assertEqual(evaluate(a, b)["iou"], 0.0)

    def test_grade_thresholds(self):
        self.assertEqual(grade({"area_err_pct": 1, "wall_mean_cm": 1,
                                "corner_mean_cm": 1, "iou": 0.95})[0], "PASS")
        self.assertEqual(grade({"area_err_pct": 90, "wall_mean_cm": 90,
                                "corner_mean_cm": 90, "iou": 0.1})[0], "FAIL")


class PipelineTest(unittest.TestCase):
    def test_rect_recovers_room(self):
        for seed in (1, 4, 7):
            case = make_case(seed)
            fp = build_floorplan(case.points, case.gt.room_id)
            m = evaluate(fp.polygon, case.gt.polygon)
            self.assertEqual(grade(m)[0], "PASS", f"seed {seed}: {m}")
            self.assertLess(abs(fp.confidence), 1.01)

    def test_empty_cloud(self):
        import numpy as np
        from roomscan.schema import PointCloud
        fp = build_floorplan(PointCloud(xyz=np.zeros((0, 3))), "empty")
        self.assertEqual(fp.polygon, [])


if __name__ == "__main__":
    unittest.main()
