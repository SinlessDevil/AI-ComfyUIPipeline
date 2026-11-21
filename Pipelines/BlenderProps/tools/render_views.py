"""Render review images of an asset's .blend as described by its asset.json. Does not save the .blend.

blender --background <asset>/<blend> --python-exit-code 1 --python render_views.py -- <asset_dir> <out_dir> [shots|anim|gif|all]

asset.json keys used: render {exposure, resolution, samples, view_transform}, shots
[{name, camera, frame, rig_rotate_y: {degrees, pivot}}], rig, anim {cameras, frames,
resolution}, gif {location, target, lens, frames: [start, end, step], resolution}.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(argv) < 2:
    raise SystemExit("usage: -- <asset_dir> <out_dir> [shots|anim|gif|all]")
ASSET = Path(argv[0]).resolve()
OUT = Path(argv[1]).resolve()
WHICH = argv[2] if len(argv) > 2 else "shots"
CFG = json.loads((ASSET / "asset.json").read_text(encoding="utf-8"))
OUT.mkdir(parents=True, exist_ok=True)

sc = bpy.context.scene
for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        sc.render.engine = engine
        break
    except TypeError:
        pass
render = CFG.get("render", {})
sc.view_settings.view_transform = render.get("view_transform", "Standard")
sc.view_settings.look = 'None'
sc.view_settings.exposure = render.get("exposure", 0.0)
sc.render.film_transparent = False
try:
    sc.eevee.taa_render_samples = render.get("samples", 48)
except AttributeError:
    pass
rig = bpy.data.objects.get(CFG.get("rig", ""))


def set_resolution(res):
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100


def shot(camera, frame, name, rig_rotate_y=None):
    sc.camera = bpy.data.objects[camera]
    sc.frame_set(frame)
    saved = rig.matrix_world.copy() if rig else None
    if rig_rotate_y and rig:
        p = Vector(rig_rotate_y["pivot"])
        rig.matrix_world = (Matrix.Translation(p) @ Matrix.Rotation(math.radians(rig_rotate_y["degrees"]), 4, 'Y')
                            @ Matrix.Translation(-p) @ saved)
    sc.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    if saved is not None:
        rig.matrix_world = saved


def shots():
    set_resolution(render.get("resolution", [1000, 1000]))
    for s in CFG.get("shots", []):
        shot(s["camera"], s["frame"], s["name"], s.get("rig_rotate_y"))


def anim():
    a = CFG.get("anim")
    if not a:
        return
    set_resolution(a.get("resolution", [640, 480]))
    for cam in a["cameras"]:
        for f in a["frames"]:
            shot(cam, f, f"{cam}_{f:03d}")


def gif():
    g = CFG.get("gif")
    if not g:
        return
    set_resolution(g.get("resolution", [560, 420]))
    cd = bpy.data.cameras.new("Cam_Gif")
    cd.lens = g.get("lens", 40)
    cam = bpy.data.objects.new("Cam_Gif", cd)
    sc.collection.objects.link(cam)
    cam.location = g["location"]
    cam.rotation_euler = (Vector(g["target"]) - Vector(g["location"])).to_track_quat('-Z', 'Y').to_euler()
    start, end, step = g.get("frames", [sc.frame_start, sc.frame_end, 2])
    for f in range(start, end + 1, step):
        shot("Cam_Gif", f, f"anim_{f:03d}")


if WHICH in ("shots", "all"):
    shots()
if WHICH in ("anim", "all"):
    anim()
if WHICH in ("gif", "all"):
    gif()
print("RENDER_DONE")
