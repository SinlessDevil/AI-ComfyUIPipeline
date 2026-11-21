"""Tests for the BlenderProps toolkit parts that run without Blender."""
import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "Pipelines" / "BlenderProps" / "lib"
EXAMPLE = ROOT / "Examples" / "PuzzleMemoriesBook"
sys.path.insert(0, str(LIB))

import bpp_math as M  # noqa: E402

HAS_IMAGE_LIBS = all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "cv2", "PIL"))


class MathTests(unittest.TestCase):
    def test_smootherstep(self):
        self.assertEqual(M.smootherstep(-1), 0.0)
        self.assertEqual(M.smootherstep(2), 1.0)
        self.assertAlmostEqual(M.smootherstep(0.5), 0.5)
        values = [M.smootherstep(i / 20) for i in range(21)]
        self.assertEqual(values, sorted(values))

    def test_ranges(self):
        self.assertEqual(M.lin(0, 1, 3), [0, 0.5, 1])
        self.assertEqual(M.merge_sorted([0, 0.5], [0.5000001, 1]), [0, 0.5, 1])

    def test_strip_curls_to_the_closed_gap(self):
        gap, n = 0.032, 8
        width = M.semicircle_strip_width(gap, n)
        heads = M.chain_heads((0.0, 0.0), [width / n] * n, M.curl_angles(n))
        self.assertAlmostEqual(heads[-1][0], 0.0, places=9)
        self.assertAlmostEqual(heads[-1][1], gap, places=9)

    def test_path_and_chain_round_trip(self):
        pts, angs = M.integrate_path((0.1, 0.0), 0.05, lambda u: -0.3 * math.sin(2 * math.pi * u))
        self.assertAlmostEqual(pts[-1][1], 0.0, places=6)      # symmetric sag returns to the start height
        self.assertTrue(0.1 - 0.05 < pts[-1][0] < 0.1 - 0.045)  # advanced along -X, a bit less than the length
        heads = [M.sample_path(pts, angs, k / 8)[:2] for k in range(9)]
        lengths, angles = M.chain_from_points(heads)
        rebuilt = M.chain_heads(heads[0], lengths, angles)
        for a, b in zip(heads, rebuilt):
            self.assertAlmostEqual(a[0], b[0], places=9)
            self.assertAlmostEqual(a[1], b[1], places=9)

    def test_chain_weights(self):
        w = M.ChainWeights([(1.0, "A"), (0.0, "B"), (-1.0, "C")])
        self.assertEqual(w(5), {"A": 1.0})
        self.assertEqual(w(-5), {"C": 1.0})
        mid = w(0.5)
        self.assertAlmostEqual(mid["A"], 0.5)
        self.assertAlmostEqual(sum(mid.values()), 1.0)

    def test_pendulum(self):
        n = 90
        still = M.pendulum([0.0] * n, [0.05] * n, [1.0] * n, 30)
        self.assertTrue(all(abs(a) < 1e-12 for a in still))
        xs = [0.0] * 10 + [0.002 * i * i for i in range(10)] + [0.18 + 0.04 * i for i in range(10)] + [0.58] * 60
        swing = M.pendulum(xs, [0.05] * n, [1.0] * n, 30, limit=0.6)
        self.assertGreater(max(abs(a) for a in swing), 0.01)
        self.assertLessEqual(max(abs(a) for a in swing), 0.6 + 1e-9)
        self.assertLess(abs(swing[-1]), 0.2 * max(abs(a) for a in swing))  # damped out
        resting = M.pendulum(xs, [0.05] * n, [0.0] * n, 30)
        self.assertTrue(all(a == 0 for a in resting))


class ExampleTests(unittest.TestCase):
    def test_asset_manifest(self):
        cfg = json.loads((EXAMPLE / "asset.json").read_text(encoding="utf-8"))
        for key in ("blend", "fbx", "rig", "build_script", "shots", "verify_frames"):
            self.assertIn(key, cfg)
        for key in ("build_script", "textures_script"):
            self.assertTrue((EXAMPLE / cfg[key]).is_file(), cfg[key])
        names = {s["name"] for s in cfg["shots"]}
        for c in cfg["compare"]:
            self.assertIn(c["render"], names)
            self.assertTrue(c["reference"].startswith("References/"))

    def test_book_config(self):
        sys.path.insert(0, str(EXAMPLE / "Source"))
        try:
            import book_config as C
        finally:
            sys.path.pop(0)
        self.assertAlmostEqual(C.S, M.semicircle_strip_width(C.DC, C.N_SPINE))
        self.assertEqual(C.COL_FRONT[1], C.ATLAS)
        self.assertLessEqual(C.RIBBON_RECT[3], C.ATLAS)
        cfg = json.loads((EXAMPLE / "asset.json").read_text(encoding="utf-8"))
        back = next(s for s in cfg["shots"] if s["name"] == "closed_back")
        pivot = back["rig_rotate_y"]["pivot"]
        self.assertAlmostEqual(pivot[0], C.S / 2 + C.W / 2, places=4)
        self.assertAlmostEqual(pivot[2], C.TB + C.TP, places=6)

    def test_no_machine_paths(self):
        for path in list(EXAMPLE.rglob("*")) + list((ROOT / "Pipelines" / "BlenderProps").rglob("*")):
            if path.is_file() and path.suffix in {".py", ".json", ".md", ".ps1"}:
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"[A-Za-z]:[\\/](Utilities|Users)[\\/]", path.name)


@unittest.skipUnless(HAS_IMAGE_LIBS, "numpy, scipy, OpenCV and Pillow are needed")
class TextureTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        import bpp_tex as T
        self.np, self.T = np, T

    def test_flat_height_gives_flat_normal(self):
        n = self.T.height_to_normal(self.np.zeros((8, 8), self.np.float32), 5.0)
        self.assertTrue(self.np.allclose(n, [0.5, 0.5, 1.0]))

    def test_raised_square_normals_point_outwards(self):
        h = self.np.zeros((40, 40), self.np.float32)
        h[10:30, 10:30] = 1.0
        n = self.T.height_to_normal(h, 1.0)
        self.assertLess(n[20, 9, 0], 0.5)    # left wall faces -X
        self.assertGreater(n[20, 30, 0], 0.5)
        self.assertGreater(n[9, 20, 1], 0.5)  # top wall faces +V (OpenGL)

    def test_fit_design_moves_the_frame_inwards(self):
        np, T = self.np, self.T
        img = np.zeros((200, 160, 3), np.float32)
        img[:] = (0.1, 0.4, 0.1)
        frame = np.zeros((200, 160), np.float32)
        frame[5:195, 5:8] = frame[5:195, 152:155] = 1
        frame[5:8, 5:155] = frame[192:195, 5:155] = 1
        img[frame > 0] = (0.95, 0.75, 0.1)
        bbox = T.frame_bbox(T.gold_mask(img))
        self.assertEqual(bbox, (5, 154, 5, 194))
        out, (sx, sy) = T.fit_design(img, bbox, (20, 25), np.full_like(img, (0.1, 0.4, 0.1)))
        moved = T.frame_bbox(T.gold_mask(out))
        self.assertAlmostEqual(moved[0], 20, delta=1)
        self.assertAlmostEqual(moved[2], 25, delta=1)
        self.assertLess(sx, 1.0)

    def test_mirror_side_rebuilds_the_left(self):
        np, T = self.np, self.T
        img = np.zeros((10, 100, 3), np.float32)
        img[:, 90:] = 1.0
        img[:, :5] = 0.5                       # occluder on the left
        out = T.mirror_side(img, 0.3, 0.05)
        self.assertTrue(np.allclose(out[:, :10], 1.0))
        self.assertTrue(np.allclose(out[:, 40:60], 0.0))


if __name__ == "__main__":
    unittest.main()
