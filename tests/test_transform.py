"""Rotate / Flip and Scale: turn the selection as one group (or each island around its own
centre) and grow islands around their own centre."""
import math
import unittest

import bmesh
import bpy

import helpers

RECTS = [((0, 0, 0), (0.2, 0.3, 0.4, 0.1)),
         ((2, 0, 0), (1.5, 0.5, 0.2, 0.3))]


def boxes():
    return sorted(tuple(round(float(v), 5) for v in i.bounds()) for i in helpers.islands())


def centres():
    return sorted(tuple(round(float(v), 5) for v in i.center()) for i in helpers.islands())


class Transform(unittest.TestCase):
    def setUp(self):
        helpers.fresh()
        helpers.enter_edit([helpers.quads_object(RECTS)])

    def tearDown(self):
        helpers.leave_edit()

    def test_rotate_by_a_given_angle(self):
        # a quarter turn swaps width and height and keeps the centre
        c0 = centres()
        sizes0 = sorted((round(b[2] - b[0], 5), round(b[3] - b[1], 5)) for b in boxes())
        self.assertEqual(bpy.ops.uved.transform_islands(mode='ANGLE', angle=math.pi / 2, together=False), {'FINISHED'})
        self.assertEqual(centres(), c0)
        sizes = sorted((round(b[2] - b[0], 5), round(b[3] - b[1], 5)) for b in boxes())
        self.assertEqual(sizes, sorted((h, w) for w, h in sizes0))

    def test_the_angle_is_counter_clockwise(self):
        # the island 0.4 x 0.1 at (0.2, 0.3): its lower-left corner is (-0.2, -0.05) from the
        # centre; a counter-clockwise quarter turn puts it at (0.05, -0.2)
        bm = bmesh.from_edit_mesh(bpy.context.object.data)
        uv = bm.loops.layers.uv.active
        corner = min((l for f in bm.faces for l in f.loops),
                     key=lambda l: (l[uv].uv.x, l[uv].uv.y))
        self.assertAlmostEqual(corner[uv].uv.x, 0.2, places=5)
        bpy.ops.uved.transform_islands(mode='ANGLE', angle=math.pi / 2, together=False)
        self.assertAlmostEqual(corner[uv].uv.x, 0.4 + 0.05, places=5)
        self.assertAlmostEqual(corner[uv].uv.y, 0.35 - 0.2, places=5)

    def test_flips_keep_the_box(self):
        before = boxes()
        for mode in ('FLIP_H', 'FLIP_V', 'ROT180'):
            with self.subTest(mode=mode):
                self.assertEqual(bpy.ops.uved.transform_islands(mode=mode, together=False), {'FINISHED'})
                self.assertEqual(boxes(), before)

    def test_together_turns_the_selection_as_one_group(self):
        # a quarter turn of two islands side by side: the pair ends up stacked, not
        # each turned in place, and the whole box rotates around its own centre
        x0, y0, x1, y1 = (min(b[0] for b in boxes()), min(b[1] for b in boxes()),
                          max(b[2] for b in boxes()), max(b[3] for b in boxes()))
        self.assertEqual(bpy.ops.uved.transform_islands(mode='CCW90'), {'FINISHED'})
        bx = boxes()
        nx0, ny0, nx1, ny1 = (min(b[0] for b in bx), min(b[1] for b in bx),
                              max(b[2] for b in bx), max(b[3] for b in bx))
        self.assertAlmostEqual(nx1 - nx0, y1 - y0, places=5)
        self.assertAlmostEqual(ny1 - ny0, x1 - x0, places=5)
        self.assertAlmostEqual((nx0 + nx1) / 2, (x0 + x1) / 2, places=5)
        self.assertAlmostEqual((ny0 + ny1) / 2, (y0 + y1) / 2, places=5)

    def test_together_keeps_the_distance_between_islands(self):
        (ax, ay), (bx, by) = centres()
        gap = math.hypot(ax - bx, ay - by)
        bpy.ops.uved.transform_islands(mode='CW90')
        (ax, ay), (bx, by) = centres()
        self.assertAlmostEqual(math.hypot(ax - bx, ay - by), gap, places=5)

    def test_together_flip_mirrors_the_layout(self):
        # flipping left to right swaps which island is on the left
        left = min(helpers.islands(), key=lambda i: i.center()[0]).center()
        bpy.ops.uved.transform_islands(mode='FLIP_H')
        right = max(helpers.islands(), key=lambda i: i.center()[0]).center()
        self.assertAlmostEqual(left[1], right[1], places=5)
        self.assertNotAlmostEqual(left[0], right[0], places=3)

    def test_a_single_island_gives_the_same_result_both_ways(self):
        helpers.leave_edit()
        helpers.fresh()
        helpers.enter_edit([helpers.quads_object(RECTS[:1])])
        bpy.ops.uved.transform_islands(mode='CW90', together=True)
        a = boxes()
        bpy.ops.uved.transform_islands(mode='CCW90', together=False)
        bpy.ops.uved.transform_islands(mode='CW90', together=False)
        self.assertEqual(boxes(), a)

    def test_scale_keeps_the_centre(self):
        c0 = centres()
        w0 = sorted(round(b[2] - b[0], 5) for b in boxes())
        self.assertEqual(bpy.ops.uved.scale_islands(scale_u=2.0, scale_v=0.5), {'FINISHED'})
        self.assertEqual(centres(), c0)
        self.assertEqual(sorted(round(b[2] - b[0], 5) for b in boxes()),
                         sorted(round(w * 2, 5) for w in w0))

if __name__ == "__main__":
    unittest.main()
