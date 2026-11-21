"""Export an asset's rig and skinned meshes to FBX, then verify by re-importing into a fresh scene.

blender --background <asset>/<blend> --python-exit-code 1 --python export_verify.py -- <asset_dir>

asset.json keys used: rig, fbx, verify_frames. Writes <asset>/Verification.json with triangle
counts, bones, shape keys, UV layers, images and the per-frame geometry error. The comparison
is spatial (nearest neighbour both ways), because FBX splits vertices at UV and normal seams.
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import kdtree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    raise SystemExit("usage: -- <asset_dir>")
ASSET = Path(argv[0]).resolve()
CFG = json.loads((ASSET / "asset.json").read_text(encoding="utf-8"))
FBX = ASSET / CFG["fbx"]
REPORT = ASSET / "Verification.json"


def evaluated_points(names):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for n in names:
        ev = bpy.data.objects[n].evaluated_get(dg)
        me = ev.to_mesh()
        pts += [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    return pts


def max_distance(a, b):
    tree = kdtree.KDTree(len(b))
    for i, p in enumerate(b):
        tree.insert(p, i)
    tree.balance()
    return max(tree.find(p)[2] for p in a)


def main():
    sc = bpy.context.scene
    rig = bpy.data.objects[CFG["rig"]]
    meshes = sorted(o.name for o in bpy.data.objects if o.type == 'MESH' and o.parent == rig)
    frames = CFG.get("verify_frames") or list(range(sc.frame_start, sc.frame_end + 1, 8))
    source = {}
    for f in frames:
        sc.frame_set(f)
        source[f] = evaluated_points(meshes)
    objs = [bpy.data.objects[n] for n in meshes]
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs}

    bpy.ops.object.select_all(action='DESELECT')
    for o in objs + [rig]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    FBX.parent.mkdir(parents=True, exist_ok=True)
    sc.frame_set(frames[0])
    has_keys = any(o.data.shape_keys for o in objs)
    bpy.ops.export_scene.fbx(
        filepath=str(FBX), use_selection=True, object_types={'MESH', 'ARMATURE'},
        axis_forward='-Z', axis_up='Y', apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
        use_mesh_modifiers=not has_keys, mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False,
        primary_bone_axis='Y', secondary_bone_axis='X', armature_nodetype='NULL',
        bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
        path_mode='COPY', embed_textures=True)

    fps, start, end = sc.render.fps, sc.frame_start, sc.frame_end
    bones = [b.name for b in rig.data.bones]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = start, end
    bpy.ops.import_scene.fbx(filepath=str(FBX), use_anim=True, anim_offset=0)
    imported = [o for o in bpy.data.objects if o.type == 'MESH']
    names = sorted(o.name for o in imported)
    irig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    report = {
        "fbx": CFG["fbx"], "fps": fps, "frames_checked": frames,
        "triangles": tris, "triangles_total": sum(tris.values()), "bones": bones,
        "imported_meshes": names, "imported_bones": [b.name for b in irig.data.bones],
        "imported_shape_keys": {o.name: [k.name for k in o.data.shape_keys.key_blocks]
                                for o in imported if o.data.shape_keys},
        "imported_uv_layers": {o.name: [u.name for u in o.data.uv_layers] for o in imported},
        "imported_images": sorted(i.name for i in bpy.data.images),
        "per_frame_max_error_m": {},
        "engine_verified": False,
    }
    worst = 0.0
    for f in frames:
        sc.frame_set(f)
        got = evaluated_points(names)
        err = max(max_distance(source[f], got), max_distance(got, source[f]))
        report["per_frame_max_error_m"][f] = err
        worst = max(worst, err)
    report["max_error_m"] = worst
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"VERIFY max_error_m={worst:.3e} meshes={names}")
    print("EXPORT_DONE")


main()
