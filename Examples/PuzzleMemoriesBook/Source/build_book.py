"""Build the Puzzle Memories book in Blender with the BlenderProps library.

blender --background --factory-startup --python-exit-code 1 --python Source/build_book.py

Rest pose is the open book. One open amount t (0 closed .. 1 open) drives every bone,
the page shape keys and the ribbon drape keys; the clip Book_Open_Close is a bake of
that function. Units are metres, Z up, spine along Y, head at +Y. Parts are modelled in
parameter space (s across the spread, y along the spine, n through the thickness) and
mapped onto the open rest pose, whose spine sags a little below the boards.
"""
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent


def _add_toolkit():
    candidates = [os.environ.get("BLENDER_PROPS_LIB", ""),
                  HERE.parents[2] / "Pipelines" / "BlenderProps" / "lib"]
    for c in candidates:
        if c and (Path(c) / "bpp_mesh.py").exists():
            sys.path.insert(0, str(c))
            return
    raise SystemExit("BlenderProps lib not found: set BLENDER_PROPS_LIB")


_add_toolkit()
sys.path.insert(0, str(HERE))
import book_config as C  # noqa: E402
import bpp_blender as B  # noqa: E402
import bpp_math as M  # noqa: E402
import bpp_mesh as G  # noqa: E402

ROOT = HERE.parent
TEX = ROOT / "Textures"
BLEND = ROOT / "Blender" / "PuzzleMemories_V2.blend"

H, W, TB, TP, OV, N, S = C.H, C.W, C.TB, C.TP, C.PAGE_OVERHANG, C.N_SPINE, C.S
ZM = TB / 2                    # case mid-surface height on the boards
SMAX = S / 2 + W               # fore-edge coordinate of a board
PMAX = SMAX - OV               # fore-edge coordinate of a page block
YP = H / 2 - OV                # page block half height
DELTA = math.radians(16)       # spine sag of the open book
FPS = 30
FRAMES = 97

# ---------------------------------------------------------------- rest path and chain
PATH, PATH_A = M.integrate_path((S / 2, ZM), S, lambda u: -DELTA * math.sin(2 * math.pi * u))
XE, ZE = PATH[-1]


def frame_at(s):
    """Point (x, z) and tangent angle of the case mid-surface at coordinate s."""
    if s >= S / 2:
        return s, ZM, 0.0
    if s <= -S / 2:
        return XE + (s + S / 2), ZE, 0.0
    return M.sample_path(PATH, PATH_A, (S / 2 - s) / S)


def to_world(s, y, n):
    x, z, a = frame_at(s)
    return Vector((x + n * math.sin(a), y, z + n * math.cos(a)))


SPINE_HEADS = [frame_at(S / 2 - k * S / N)[:2] for k in range(N + 1)]
SPINE_LEN, SPINE_REST_A = M.chain_from_points(SPINE_HEADS)
SPINE_CLOSED_A = M.curl_angles(N)
SPINE_NAMES = [f"Spine_{k + 1:02d}" for k in range(N)]
WEIGHTS = M.ChainWeights([(S / 2 + S / (2 * N), "Board_Back")]
                         + [(S / 2 - (k + 0.5) * S / N, SPINE_NAMES[k]) for k in range(N)]
                         + [(-S / 2 - S / (2 * N), "Board_Front")])


def skin(i, p):
    return WEIGHTS(p.x)


# ---------------------------------------------------------------- parts
def build_case(mat_leather):
    bm = bmesh.new()
    sv = M.merge_sorted(M.lin(-SMAX, -S / 2, 5), M.lin(-S / 2, S / 2, 6 * N + 1), M.lin(S / 2, SMAX, 5))
    last = len(sv) - 1
    G.slab(bm, sv, [-H / 2, H / 2], [-TB / 2, TB / 2], [(0, 0), (0, 1), (last, 0), (last, 1)], 0.004, 4)
    G.bevel_sharp(bm, 0.0012, 3)
    x0, y0, x1, y1 = C.PLAIN_RECT
    A = C.ATLAS

    def uv(f, p):
        nz = f.normal.z
        if nz < -0.7:      # outer wrap: back | spine | front, read from outside
            col = (SMAX - p.x) / (2 * SMAX) * A
            row = (H / 2 - p.y) * C.PX_PER_M
        elif nz > 0.7:     # inside of the boards: plain leather
            col = x0 + (p.x + SMAX) / (2 * SMAX) * (x1 - x0)
            row = y0 + (H / 2 - p.y) / H * (y1 - y0)
        else:              # thin edges
            along = p.y / H + 0.5 if abs(f.normal.x) > abs(f.normal.y) else (p.x + SMAX) / (2 * SMAX)
            col = x0 + along * (x1 - x0)
            row = y0 + 20 + (p.z + TB / 2) / TB * 12
        return (col / A, 1 - row / A)

    return G.finish_object("Book_Case", bm, to_world, uv, [mat_leather], weight_fn=skin)


def _wave(u):
    """Smooth arch across one half of the spread: 0 at the spine and the fore-edge."""
    u = min(max(u, 0.0), 1.0)
    return (1 - math.exp(-u / 0.10)) * (1 - u) ** 1.3


_WAVE_PEAK = max(_wave(i / 400) for i in range(401))


def pillow(sa):
    rise = 0.0110 * _wave(sa / PMAX) / _WAVE_PEAK
    crease = 0.0095 * math.exp(-(sa / 0.0050) ** 2)
    return rise - crease


def build_pages(side, mat_paper):
    sign = 1 if side == "Right" else -1
    bm = bmesh.new()
    s_in = M.merge_sorted(M.lin(0, S / 2, 13), M.lin(S / 2, 0.050, 10), M.lin(0.050, PMAX, 18))
    sv = sorted(sign * s for s in s_in)
    nb = TB / 2
    yv = M.lin(-YP, YP, 5)
    fi = len(sv) - 1 if sign > 0 else 0
    G.slab(bm, sv, yv, [nb, nb + TP * 0.5, nb + TP], [(fi, 0), (fi, len(yv) - 1)], 0.0030, 6)
    G.bevel_sharp(bm, 0.0007, 1, filt=lambda e: all(abs(v.co.z - (nb + TP)) < 1e-6 for v in e.verts))
    P = C.PAPER
    f0, f1 = C.PAPER_FACE_ROWS
    e0, e1 = C.PAPER_EDGE_ROWS

    def uv(f, p):
        if abs(f.normal.z) > 0.7:
            col = min(abs(p.x) / PMAX, 1) * (P - 1)
            row = f0 + (YP - p.y) / (2 * YP) * (f1 - f0 - 1)
        else:
            e = min(max((p.z - nb) / TP, 0), 1)
            along = (p.y / (2 * YP) + 0.5) if abs(f.normal.x) > abs(f.normal.y) else abs(p.x) / PMAX
            col = along * (P - 1)
            row = e0 + e * (e1 - e0 - 1)
        return (col / P, 1 - row / P)

    def uv_page(f, p):  # each page 0..1, for a UI RenderTexture
        a = min(abs(p.x) / PMAX, 1.0)
        return (a if sign > 0 else 1.0 - a, (p.y + YP) / (2 * YP))

    def key_open(p):
        frac = min(max((p.z - nb) / TP, 0), 1)
        return to_world(p.x, p.y, p.z + pillow(abs(p.x)) * frac)

    return G.finish_object(f"Pages_{side}", bm, to_world, uv, [mat_paper], weight_fn=skin,
                           shape_fns={"Pages_Open": key_open}, uv2_fn=uv_page, uv2_name="UV_Page")


BAND_Y = [H / 2 - f * H for f in (0.16, 0.34, 0.64, 0.87)]


def cap_outline(c=0.054, w=0.0165, r=0.0065, pad=0.0028, rf=0.0065, seg=8):
    """L-shaped corner bracket. p runs inward from the fore-edge, q from the head/tail edge."""
    R = (w + pad) / 2
    pts = []

    def arc(cx, cy, rad, a0, a1):
        for i in range(seg + 1):
            a = a0 + (a1 - a0) * i / seg
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))

    arc(r - pad, r - pad, r, math.pi, 1.5 * math.pi)                # outer corner
    arc(c - R, (w - pad) / 2, R, -0.5 * math.pi, 0.5 * math.pi)     # end of the edge arm
    arc(w + rf, w + rf, rf, -0.5 * math.pi, -math.pi)              # inner fillet
    arc((w - pad) / 2, c - R, R, 0.0, math.pi)                     # end of the other arm
    return pts


def build_gold(mat_gold):
    bm = bmesh.new()
    sv = M.lin(-S / 2 - 0.0015, S / 2 + 0.0015, 6 * N + 1)
    for yc in BAND_Y:                                    # spine bands
        G.grid_box(bm, sv, [yc - 0.0068, yc + 0.0068], [-TB / 2 - 0.0028, -TB / 2 + 0.0004])
    hv = M.lin(-S / 2 + 0.0006, S / 2 - 0.0006, 4 * N + 1)
    for sgn in (1, -1):                                  # headbands
        G.grid_box(bm, hv, sorted([sgn * (YP - 0.0022), sgn * (YP + 0.0012)]), [TB / 2, TB / 2 + 0.0034])
    G.bevel_sharp(bm, 0.0011, 3, min_angle=0.6)
    outline = cap_outline()
    for ss in (1, -1):                                   # corner caps on the fore-edge corners
        for sy in (1, -1):
            pts = [(ss * (SMAX - p), sy * (H / 2 - q)) for p, q in outline]
            cb = G.extruded_outline(pts, -TB / 2 - 0.0026, TB / 2 + 0.0011)
            G.bevel_sharp(cb, 0.0018, 4, min_angle=0.7)
            bmesh.ops.triangulate(cb, faces=[f for f in cb.faces if len(f.verts) > 4],
                                  quad_method='BEAUTY', ngon_method='EAR_CLIP')
            G.merge_bmesh(bm, cb)

    def uv(f, p):
        return ((p.x + SMAX) / (2 * SMAX), (p.y + H / 2) / H)

    return G.finish_object("Gold_Trim", bm, to_world, uv, [mat_gold], weight_fn=skin, smooth_angle=50)


# ---------------------------------------------------------------- ribbon
RIB_S0 = -0.060
RIB_W = 0.030


def ribbon_profile(z_ground):
    ye = -YP
    ztop = to_world(RIB_S0, 0, TB / 2 + TP).z
    board_top = to_world(RIB_S0, 0, TB / 2).z
    return [(ye + 0.022, ztop - 0.0015), (ye + 0.002, ztop - 0.0012), (ye - 0.002, ztop - 0.0030),
            (ye - 0.008, board_top + 0.0014), (ye - 0.011, z_ground + 0.0034),
            (ye - 0.014, z_ground + 0.0007), (ye - 0.019, z_ground + 0.0005), (ye - 0.052, z_ground + 0.0005)]


def build_ribbon(mat_leather, z_ground):
    """Two-sided strip: hidden between the pages, over the page edge, down to the table."""
    prof = ribbon_profile(z_ground)
    xc = to_world(RIB_S0, 0, 0).x
    xs = [xc - RIB_W / 2, xc, xc + RIB_W / 2]
    thick = 0.0006
    bm = bmesh.new()
    acc = [0.0]
    for a, b in zip(prof, prof[1:]):
        acc.append(acc[-1] + math.dist(a, b))
    vis0, vis1 = acc[1], acc[-1]
    rows = []
    for i, (y, z) in enumerate(prof):
        rows.append([(bm.verts.new((x, y + (0.008 if (i == len(prof) - 1 and j == 1) else 0.0), z + thick / 2)),
                      bm.verts.new((x, y + (0.008 if (i == len(prof) - 1 and j == 1) else 0.0), z - thick / 2)))
                     for j, x in enumerate(xs)])
    rx0, ry0, rx1, ry1 = C.RIBBON_RECT
    uvl = bm.loops.layers.uv.new("UVMap")

    def uvc(i, j):
        t = min(max((acc[i] - vis0) / (vis1 - vis0), 0), 1)
        if i == len(prof) - 1 and j == 1:   # swallowtail notch
            t -= 0.008 / (vis1 - vis0)
        col = rx0 + 3 + (j / 2) * (rx1 - rx0 - 6)
        row = ry0 + 4 + t * (ry1 - ry0 - 8)
        return (col / C.ATLAS, 1 - row / C.ATLAS)

    for i in range(len(prof) - 1):
        for j in range(2):
            for side in (0, 1):
                q = [rows[i][j][side], rows[i][j + 1][side], rows[i + 1][j + 1][side], rows[i + 1][j][side]]
                ids = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                if side:
                    q, ids = q[::-1], ids[::-1]
                f = bm.faces.new(q)
                for loop, (a, b) in zip(f.loops, ids):
                    loop[uvl].uv = uvc(a, b)
    for i in range(len(prof) - 1):
        for j in (0, 2):
            f = bm.faces.new([rows[i][j][0], rows[i + 1][j][0], rows[i + 1][j][1], rows[i][j][1]])
            for loop in f.loops:
                loop[uvl].uv = uvc(i, j)
    for i in (0, len(prof) - 1):
        for j in range(2):
            f = bm.faces.new([rows[i][j][0], rows[i][j + 1][0], rows[i][j + 1][1], rows[i][j][1]])
            for loop in f.loops:
                loop[uvl].uv = uvc(i, j)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    G.orient_outward(bm)
    me = bpy.data.meshes.new("Ribbon")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_leather)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    ob = bpy.data.objects.new("Ribbon", me)
    bpy.context.scene.collection.objects.link(ob)
    idx_row = [i for i in range(len(prof)) for _ in range(3) for _ in range(2)]
    g_front = ob.vertex_groups.new(name="Board_Front")
    g_drape = ob.vertex_groups.new(name="Ribbon_Drape")
    for vi, i in enumerate(idx_row):
        wd = {0: 0.0, 1: 0.0, 2: 0.5}.get(i, 1.0)
        if wd < 1:
            g_front.add([vi], 1 - wd, 'REPLACE')
        if wd > 0:
            g_drape.add([vi], wd, 'REPLACE')
    ob.shape_key_add(name="Basis", from_mix=False)
    for name, dz in (("Drape_Down", -0.10), ("Drape_Up", 0.010)):
        kb = ob.shape_key_add(name=name, from_mix=False)
        for vi, i in enumerate(idx_row):
            co = me.vertices[vi].co.copy()
            co.z += dz * {0: 0, 1: 0, 2: 0, 3: 0.5}.get(i, 1.0)
            kb.data[vi].co = co
    return ob, prof


# ---------------------------------------------------------------- pose solver
def chain_state(t):
    """Absolute angles and head positions (x, z) for open amount t, before lift."""
    angs = [M.lerp(c, r, t) for c, r in zip(SPINE_CLOSED_A, SPINE_REST_A)]
    heads = M.chain_heads(SPINE_HEADS[0], SPINE_LEN, angs)
    return angs, heads, math.pi * (1 - t)


def lift_for(t):
    """Raise the book so its lowest outer point touches the table (z = 0)."""
    angs, heads, a_front = chain_state(t)
    zs = [0.0]
    for k in range(N):
        for (x, z) in (heads[k], heads[k + 1]):
            zs.append(z - (TB / 2) * math.cos(angs[k]))
    hx, hz = heads[-1]
    for d in (0.0, W):
        z = hz + d * math.sin(a_front)
        zs += [z - (TB / 2) * math.cos(a_front), z + (TB / 2) * math.cos(a_front)]
    return max(0.0, -min(zs))


LIFT_OPEN = lift_for(1.0)
RIBBON_PIVOT = None
ORDER = ["Book_Root", "Board_Back"] + SPINE_NAMES + ["Board_Front", "Ribbon_Drape"]


def front_rigid(t):
    _, heads, a_front = chain_state(t)
    return B.hinge_rigid((XE, ZE), heads[-1], 0.0, a_front)


def pose_matrices(rig, t, phi=0.0):
    angs, heads, _ = chain_state(t)
    L = Matrix.Translation((0, 0, lift_for(t)))
    bones = rig.data.bones
    mats = {"Book_Root": L @ bones["Book_Root"].matrix_local, "Board_Back": L @ bones["Board_Back"].matrix_local}
    for k in range(N):
        m = B.hinge_rigid(SPINE_HEADS[k], heads[k], SPINE_REST_A[k], angs[k])
        mats[SPINE_NAMES[k]] = L @ m @ bones[SPINE_NAMES[k]].matrix_local
    fr = front_rigid(t)
    mats["Board_Front"] = L @ fr @ bones["Board_Front"].matrix_local
    pr = Vector(RIBBON_PIVOT)
    mats["Ribbon_Drape"] = (L @ Matrix.Translation(fr @ pr) @ B.rot_y(phi) @ Matrix.Translation(-pr)
                            @ bones["Ribbon_Drape"].matrix_local)
    return mats


def ribbon_state(t):
    """Ribbon pivot in world space and the two drape key values that keep its tail on the table."""
    pr = Vector(RIBBON_PIVOT)
    pt = front_rigid(t) @ pr
    lift = lift_for(t)
    dz = pt.z - pr.z + lift - LIFT_OPEN
    return pt + Vector((0, 0, lift)), min(max(0.0, dz) / 0.10, 1.0), min(max(0.0, -dz) / 0.010, 1.0)


def open_amount(frame):
    if frame <= 1:
        return 0.0
    if frame <= 41:
        return M.smootherstep((frame - 1) / 40)
    if frame <= 57:
        return 1.0
    return 1.0 - M.smootherstep((frame - 57) / 40)


# ---------------------------------------------------------------- main
def main():
    global RIBBON_PIVOT
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, FRAMES

    leather = B.principled("Book leather", base=B.load_image(TEX, "Leather_BaseColor.png"),
                           normal=B.load_image(TEX, "Leather_Normal.png", True),
                           rough_img=B.load_image(TEX, "Leather_Roughness.png", True),
                           metal_img=B.load_image(TEX, "Leather_Metallic.png", True))
    paper = B.principled("Book paper", base=B.load_image(TEX, "Paper_BaseColor.png"),
                         normal=B.load_image(TEX, "Paper_Normal.png", True), roughness=0.78)
    gold = B.principled("Book gold", color=B.srgb("#ffb915"), metallic=0.55, roughness=0.30)

    case, _, _ = build_case(leather)
    pages_r, _, _ = build_pages("Right", paper)
    pages_l, _, _ = build_pages("Left", paper)
    trim, _, _ = build_gold(gold)
    ribbon, prof = build_ribbon(leather, -LIFT_OPEN)
    xc = to_world(RIB_S0, 0, 0).x
    RIBBON_PIVOT = (xc, (prof[1][0] + prof[2][0]) / 2, (prof[1][1] + prof[2][1]) / 2)

    bones = [("Book_Root", (0, 0, 0), (0, 0.06, 0), None),
             ("Board_Back", (SMAX, 0, ZM), (S / 2, 0, ZM), "Book_Root")]
    parent = "Board_Back"
    for k in range(N):
        bones.append((SPINE_NAMES[k], (SPINE_HEADS[k][0], 0, SPINE_HEADS[k][1]),
                      (SPINE_HEADS[k + 1][0], 0, SPINE_HEADS[k + 1][1]), parent))
        parent = SPINE_NAMES[k]
    bones.append(("Board_Front", (XE, 0, ZE), (XE - 0.05, 0, ZE), parent))
    p = RIBBON_PIVOT
    bones.append(("Ribbon_Drape", p, (p[0], p[1] - 0.02, p[2]), "Board_Front"))
    rig = B.new_armature("Book_Rig", bones)
    B.skin_to(rig, (case, pages_r, pages_l, trim, ribbon))

    frames = list(range(1, FRAMES + 1))
    states = [ribbon_state(open_amount(f)) for f in frames]
    swing = M.pendulum([s[0].x for s in states], [0.025 + s[1] * 0.10 for s in states],
                       [M.smootherstep(s[1] / 0.25) for s in states], FPS)
    print("ribbon swing deg max", round(math.degrees(max(abs(a) for a in swing)), 1))
    rig.animation_data_create()
    keys = ribbon.data.shape_keys.key_blocks
    for f, (_, down, up), phi in zip(frames, states, swing):
        sc.frame_set(f)
        t = open_amount(f)
        B.set_pose(rig, pose_matrices(rig, t, phi), ORDER)
        B.key_pose(rig, ORDER, f)
        pk = M.smootherstep((t - 0.03) / 0.62)
        for ob in (pages_r, pages_l):
            kb = ob.data.shape_keys.key_blocks["Pages_Open"]
            kb.value = pk
            kb.keyframe_insert("value", frame=f)
        keys["Drape_Down"].value, keys["Drape_Up"].value = down, up
        keys["Drape_Down"].keyframe_insert("value", frame=f)
        keys["Drape_Up"].keyframe_insert("value", frame=f)
    rig.animation_data.action.name = "Book_Open_Close"
    for ob in (pages_r, pages_l, ribbon):
        ob.data.shape_keys.animation_data.action.name = f"{ob.name}_Keys"

    B.studio()
    B.add_ground()
    cx = S / 2 + W / 2
    B.add_camera("Cam_Open_Top", (0.0, -0.13, 0.66), (0.0, -0.012, 0.0), 40)
    B.add_camera("Cam_Closed_Front", (cx - 0.07, -0.15, 0.62), (cx, -0.005, 0.02), 40)
    B.add_camera("Cam_Closed_Back", (cx + 0.07, -0.15, 0.62), (cx, -0.005, 0.02), 40)
    B.add_camera("Cam_Side", (-0.05, -0.75, 0.16), (0.07, 0.0, 0.04), 50)
    B.add_camera("Cam_Spine", (-0.45, -0.12, 0.20), (0.03, 0.0, 0.02), 50)
    sc.camera = sc.objects["Cam_Open_Top"]
    sc.frame_set(1)
    B.finish_scene(BLEND, (case, pages_r, pages_l, trim, ribbon),
                   markers=(("Closed", 1), ("Half open", 21), ("Open", 41), ("Closing", 57), ("Closed end", 97)))
    _, heads, _ = chain_state(0.0)
    print(f"S={S:.5f} DC={C.DC:.4f} lift_open={LIFT_OPEN:.4f} "
          f"closed hinge separation={math.dist(heads[0], heads[-1]):.5f}")
    print("BUILD_DONE")


main()
