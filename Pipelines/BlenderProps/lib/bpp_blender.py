"""Materials, studio scene, armature and pose helpers for BlenderProps build scripts (needs bpy)."""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


# ---------------------------------------------------------------- materials
def srgb(hex_color, alpha=1.0):
    """Linear RGBA from an sRGB hex colour (Blender colour sockets are linear)."""
    h = hex_color.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c) + (alpha,)


def load_image(folder, name, non_color=False):
    img = bpy.data.images.load(str(Path(folder) / name), check_existing=True)
    if non_color:
        img.colorspace_settings.name = 'Non-Color'
    return img


def principled(name, base=None, color=(1, 1, 1, 1), metallic=0.0, roughness=0.5, normal=None,
               normal_strength=1.0, rough_img=None, metal_img=None, uv_map=None):
    """Principled BSDF material with optional base colour, roughness, metallic and normal images."""
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    uv_node = None
    if uv_map:
        uv_node = nt.nodes.new("ShaderNodeUVMap")
        uv_node.uv_map = uv_map
        uv_node.location = (-1000, 0)

    def tex(image, y):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = image
        n.location = (-700, y)
        if uv_node:
            nt.links.new(uv_node.outputs["UV"], n.inputs["Vector"])
        return n

    if base:
        nt.links.new(tex(base, 300).outputs["Color"], bsdf.inputs["Base Color"])
    if metal_img:
        nt.links.new(tex(metal_img, 150).outputs["Color"], bsdf.inputs["Metallic"])
    if rough_img:
        nt.links.new(tex(rough_img, 0).outputs["Color"], bsdf.inputs["Roughness"])
    if normal:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.location = (-300, -300)
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex(normal, -300).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ---------------------------------------------------------------- studio
def studio(world_hex="#f6ece3", world_strength=0.30, lights=None):
    """World colour plus area lights. lights: [(name, location, rotation_deg, size, watts), ...].

    Small props in metres need far less power than Blender's defaults; calibrate the render
    exposure against reference pixel colours instead of judging by eye.
    """
    sc = bpy.context.scene
    world = bpy.data.worlds.new("Studio")
    if hasattr(world, "use_nodes") and not world.use_nodes:
        world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = srgb(world_hex)
    bg.inputs["Strength"].default_value = world_strength
    sc.world = world
    if lights is None:
        lights = [("Key softbox", (-0.45, -0.55, 0.95), (40, 0, -35), 0.9, 20),
                  ("Fill softbox", (0.65, -0.25, 0.55), (60, 0, 65), 0.8, 6),
                  ("Top softbox", (0.0, 0.25, 1.1), (-12, 0, 0), 1.2, 6)]
    for name, loc, rot, size, energy in lights:
        ld = bpy.data.lights.new(name, 'AREA')
        ld.size, ld.energy, ld.color = size, energy, (1, 0.97, 0.92)
        o = bpy.data.objects.new(name, ld)
        o.location = loc
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)


def add_ground(size=1.5, hex_color="#f3e3d4"):
    me = bpy.data.meshes.new("Ground")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(principled("Ground", color=srgb(hex_color), roughness=0.9))
    ob = bpy.data.objects.new("Ground", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def add_camera(name, location, target, lens=50):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    ob = bpy.data.objects.new(name, cd)
    ob.location = location
    ob.rotation_euler = (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------- armature and poses
def new_armature(name, bones):
    """bones: [(name, head, tail, parent_name or None), ...], roll 0, unconnected."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    for bname, head, tail, parent in bones:
        b = eb.new(bname)
        b.head, b.tail = head, tail
        b.roll = 0.0
        b.use_connect = False
        if parent:
            b.parent = eb[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    return ob


def skin_to(rig, objects):
    for ob in objects:
        ob.parent = rig
        mod = ob.modifiers.new("Armature", 'ARMATURE')
        mod.object = rig


def rot_y(beta):
    return Matrix.Rotation(beta, 4, 'Y')


def hinge_rigid(head_rest, head_target, angle_rest, angle_target, sign=-1):
    """World-space rigid transform that carries a hinge bone from its rest to its target state.

    Heads are (x, z); angles follow bpp_math (sign=-1: chain advancing along -X).
    """
    beta = -sign * (angle_target - angle_rest)
    hr = Vector((head_rest[0], 0, head_rest[1]))
    ht = Vector((head_target[0], 0, head_target[1]))
    return Matrix.Translation(ht) @ rot_y(beta) @ Matrix.Translation(-hr)


def set_pose(rig, world_mats, order):
    """Assign armature-space matrices parent-first ({bone: rigid @ rest} expected)."""
    for name in order:
        rig.pose.bones[name].matrix = world_mats[name]
        bpy.context.view_layer.update()


def key_pose(rig, order, frame):
    for name in order:
        pb = rig.pose.bones[name]
        pb.keyframe_insert("location", frame=frame)
        pb.keyframe_insert("rotation_quaternion", frame=frame)


def finish_scene(blend_path, objects, markers=()):
    """Timeline markers, packed textures, save; prints triangle counts."""
    sc = bpy.context.scene
    for name, frame in markers:
        sc.timeline_markers.new(name, frame=frame)
    for img in bpy.data.images:
        if img.source == 'FILE':
            img.pack()
    Path(blend_path).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    total = 0
    for ob in objects:
        n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        total += n
        print(f"{ob.name:14s} verts={len(ob.data.vertices):6d} tris={n:6d}")
    print(f"TOTAL tris={total}")
    return total
