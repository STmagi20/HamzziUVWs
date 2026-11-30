"""Stitch Selected: islands that share mesh edges end up as one island with no gap,
whatever shape they have and whichever options are on."""
import math
import random
import unittest

import bmesh
import bpy

import helpers
from HamzziUVToolkit import core


def transform(ang, k, dx, dy, mirror=False):
    c, s = math.cos(ang) * k, math.sin(ang) * k

    def fn(x, y):
        if mirror:
            x = -x
        return (x * c - y * s + dx, x * s + y * c + dy)
    return fn


def build_grid(nx, ny, xforms, group):
    """A flat grid of nx*ny faces; each face takes the UV transform of its group."""
    me = bpy.data.meshes.new("g")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new((x, y, 0)) for x in range(nx + 1)] for y in range(ny + 1)]
    for y in range(ny):
        for x in range(nx):
            f = bm.faces.new((vs[y][x], vs[y][x + 1], vs[y + 1][x + 1], vs[y + 1][x]))
            fn = xforms[group(x, y)]
            for l in f.loops:
                l[uv].uv = fn(l.vert.co.x * 0.2, l.vert.co.y * 0.2)
    bm.to_mesh(me)
    bm.free()
    return helpers.link(bpy.data.objects.new("g", me))


def state():
    o = core.gather(bpy.context)[0]
    gap = 0.0
    for e in o.bm.edges:
        if len(e.link_faces) == 2:
            a = core._edge_uvs(e.link_faces[0], e, o.uv)
            b = core._edge_uvs(e.link_faces[1], e, o.uv)
            gap = max(gap, max((a[v] - b[v]).length for v in a))
    return len(o.islands()), gap


def build_ring(shift_both, shift_start_only=None):
    """Eight faces around an empty middle: one island. One edge, between the bottom left
    and bottom middle face, is cut apart in UV space by a small shift of the bottom
    middle face's corners; the island stays whole through the rest of the ring."""
    me = bpy.data.meshes.new("r")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new((x, y, 0)) for x in range(4)] for y in range(4)]
    for y in range(3):
        for x in range(3):
            if (x, y) == (1, 1):
                continue
            f = bm.faces.new((vs[y][x], vs[y][x + 1], vs[y + 1][x + 1], vs[y + 1][x]))
            for l in f.loops:
                l[uv].uv = (l.vert.co.x * 0.2, l.vert.co.y * 0.2)
    f = next(f for f in bm.faces if tuple(round(v.co.x) for v in f.verts if v.co.y == 0) == (1, 2))
    for l in f.loops:
        if l.vert.co.x == 1 and l.vert.co.y in (0, 1):
            d = shift_both
            if shift_start_only is not None:
                d = shift_start_only if l.vert.co.y == 0 else (0, 0)
            l[uv].uv = (l[uv].uv.x + d[0], l[uv].uv.y + d[1])
    bm.to_mesh(me)
    bm.free()
    return helpers.link(bpy.data.objects.new("r", me))


class StitchSameIsland(unittest.TestCase):
    """An edge whose two sides are in one island but a little apart is closed."""

    def tearDown(self):
        helpers.leave_edit()

    def run_ring(self, obj, **kw):
        helpers.fresh()
        helpers.enter_edit([obj()])
        islands, gap = state()
        self.assertEqual(islands, 1)
        self.assertGreater(gap, 1e-4)
        return bpy.ops.uved.stitch_selected(**kw)

    def test_both_ends_apart(self):
        self.assertEqual(self.run_ring(lambda: build_ring((0.004, 0.002)), bias=0.0), {'FINISHED'})
        self.assertEqual(state()[0], 1)
        self.assertLess(state()[1], 1e-5)

    def test_one_end_apart(self):
        self.assertEqual(self.run_ring(lambda: build_ring(None, (0.003, -0.002)), bias=0.5), {'FINISHED'})
        self.assertEqual(state()[0], 1)
        self.assertLess(state()[1], 1e-5)

    def test_every_bias_closes_it(self):
        for bias in (0.0, 0.5, 1.0):
            with self.subTest(bias=bias):
                self.assertEqual(self.run_ring(lambda: build_ring((0.004, 0.002)), bias=bias), {'FINISHED'})
                self.assertLess(state()[1], 1e-5)
                helpers.leave_edit()

    def test_a_wide_gap_is_left_alone(self):
        before = None
        helpers.fresh()
        helpers.enter_edit([build_ring((0.2, 0.1))])
        before = state()
        self.assertEqual(bpy.ops.uved.stitch_selected(), {'CANCELLED'})
        self.assertEqual(state(), before)

    def test_a_wide_gap_can_be_allowed(self):
        helpers.fresh()
        helpers.enter_edit([build_ring((0.2, 0.1))])
        self.assertEqual(bpy.ops.uved.stitch_selected(max_gap=0.5), {'FINISHED'})
        self.assertLess(state()[1], 1e-5)

    def test_nothing_to_do_says_why(self):
        from HamzziUVToolkit.operators.stitch import _why_nothing
        none = {"open": 0, "hidden": 0, "joined": 0, "gap": 0}
        self.assertIn("Select UV edges", _why_nothing(none))
        self.assertIn("2 with no neighbouring face", _why_nothing({**none, "open": 2}))
        self.assertIn("1 already joined", _why_nothing({**none, "joined": 1}))
        self.assertIn("wider than Max Gap", _why_nothing({**none, "gap": 3}))


class StitchSelected(unittest.TestCase):
    def setUp(self):
        random.seed(2)
        self.rand = {i: transform(random.uniform(-1, 1), random.uniform(0.5, 1.6),
                                  random.uniform(0, 3), random.uniform(0, 3)) for i in range(9)}

    def tearDown(self):
        helpers.leave_edit()

    def run_case(self, nx, ny, xforms, group, align=True, scale=True):
        for bias in (0.0, 0.5, 1.0):
            with self.subTest(bias=bias):
                helpers.fresh()
                helpers.enter_edit([build_grid(nx, ny, xforms, group)])
                self.assertGreater(state()[0], 1)
                self.assertEqual(bpy.ops.uved.stitch_selected(bias=bias, align=align, scale=scale), {'FINISHED'})
                islands, gap = state()
                self.assertEqual(islands, 1)
                self.assertLess(gap, 1e-5)
                helpers.leave_edit()

    def test_chain_of_three(self):
        self.run_case(3, 1, self.rand, lambda x, y: x)

    def test_grid_of_nine_islands(self):
        self.run_case(3, 3, self.rand, lambda x, y: x + 3 * y)

    def test_grid_with_align_and_scale_off(self):
        self.run_case(3, 3, self.rand, lambda x, y: x + 3 * y, align=False, scale=False)

    def test_loop_of_four(self):
        self.run_case(2, 2, self.rand, lambda x, y: x + 2 * y)

    def test_mirrored_middle_island(self):
        mir = dict(self.rand)
        mir[1] = transform(0.4, 1.3, 0.5, 0.5, mirror=True)
        self.run_case(3, 1, mir, lambda x, y: x)


if __name__ == "__main__":
    unittest.main()
