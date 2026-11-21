"""Mesh construction helpers for BlenderProps build scripts (needs bpy and bmesh).

The pattern: build a part in its own parameter space (s, y, n), where s runs along the
bending direction, y across it and n through the thickness. finish_object assigns UVs,
weights and shape keys from those parameters, then maps every vertex to the rest pose
with a to_world(s, y, n) function. A flat slab can then follow a curved spine exactly.
"""
import math

import bmesh
import bpy


def grid_box(bm, svals, yvals, nvals):
    """Closed box surface on a structured grid (no rounded corners)."""
    verts = {}
    I, J, K = len(svals), len(yvals), len(nvals)

    def v(i, j, k):
        key = (i, j, k)
        if key not in verts:
            verts[key] = bm.verts.new((svals[i], yvals[j], nvals[k]))
        return verts[key]

    for k in (0, K - 1):
        for i in range(I - 1):
            for j in range(J - 1):
                bm.faces.new([v(i, j, k), v(i + 1, j, k), v(i + 1, j + 1, k), v(i, j + 1, k)])
    for i in (0, I - 1):
        for j in range(J - 1):
            for k in range(K - 1):
                bm.faces.new([v(i, j, k), v(i, j + 1, k), v(i, j + 1, k + 1), v(i, j, k + 1)])
    for j in (0, J - 1):
        for i in range(I - 1):
            for k in range(K - 1):
                bm.faces.new([v(i, j, k), v(i + 1, j, k), v(i + 1, j, k + 1), v(i, j, k + 1)])


def slab(bm, svals, yvals, nvals, corners=(), radius=0.0, segments=4):
    """Closed solid: a 2D grid, optionally with rounded corners, extruded through the n layers.

    corners: grid indices (i, j) of outline vertices to round. Rounding the 2D outline
    before extruding keeps the solid manifold; beveling the vertical corner edges of a
    finished box afterwards produced open edges and flipped normals in Blender 5.3.
    """
    verts = {}
    for i, s in enumerate(svals):
        for j, y in enumerate(yvals):
            verts[i, j] = bm.verts.new((s, y, nvals[0]))
    for i in range(len(svals) - 1):
        for j in range(len(yvals) - 1):
            bm.faces.new([verts[i, j], verts[i + 1, j], verts[i + 1, j + 1], verts[i, j + 1]])
    if corners:
        bmesh.ops.bevel(bm, geom=[verts[c] for c in corners], offset=radius, segments=segments,
                        affect='VERTICES', profile=0.5)
    top = list(bm.faces)
    for k in range(1, len(nvals)):
        ext = bmesh.ops.extrude_face_region(bm, geom=top)
        new_verts = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
        if k > 1:  # the previous top is now inside the solid
            bmesh.ops.delete(bm, geom=top, context='FACES')
        top = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMFace)]
        bmesh.ops.translate(bm, verts=new_verts, vec=(0, 0, nvals[k] - nvals[k - 1]))


def extruded_outline(outline, z0, z1):
    """Closed prism from a 2D outline [(x, y), ...] between heights z0 and z1."""
    tmp = bmesh.new()
    face = tmp.faces.new([tmp.verts.new((x, y, z0)) for x, y in outline])
    ext = bmesh.ops.extrude_face_region(tmp, geom=[face])
    top = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(tmp, verts=top, vec=(0, 0, z1 - z0))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    return tmp


def merge_bmesh(bm, other):
    """Append another bmesh into bm and free it."""
    me = bpy.data.meshes.new("_merge_tmp")
    other.to_mesh(me)
    other.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def bevel_sharp(bm, offset, segments, min_angle=0.8, filt=None):
    """Bevel every manifold edge sharper than min_angle radians."""
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > min_angle
             and (filt is None or filt(e))]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=offset, segments=segments, affect='EDGES',
                        profile=0.5, clamp_overlap=True)


def open_edge_count(bm):
    return sum(1 for e in bm.edges if not e.is_manifold)


def orient_outward(bm):
    """Make every connected shell's faces point outwards (positive signed volume)."""
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    seen = set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        shell, stack = [], [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            shell.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        vol = 0.0
        for f in shell:
            vs = [v.co for v in f.verts]
            for i in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[i].cross(vs[i + 1]))
        if vol < 0:
            bmesh.ops.reverse_faces(bm, faces=shell)
    bm.normal_update()


def finish_object(name, bm, to_world, uv_fn, materials, mat_fn=lambda f: 0, weight_fn=None,
                  shape_fns=None, smooth_angle=35, uv2_fn=None, uv2_name="UV2", collection=None):
    """Turn a parameter-space bmesh into a linked mesh object.

    uv_fn(face, param_co) -> (u, v) and optional uv2_fn: UVs from parameter coordinates,
    using face normals in parameter space. weight_fn(index, param_co) -> {bone: weight}.
    shape_fns: {key_name: fn(param_co) -> world Vector}. to_world(s, y, n) -> Vector.
    Returns (object, parameter coordinates per vertex, open edge count).
    """
    bm.normal_update()
    open_edges = open_edge_count(bm)
    print(f"{name:14s} open edges={open_edges}")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    orient_outward(bm)
    uv = bm.loops.layers.uv.new("UVMap")
    uv2 = bm.loops.layers.uv.new(uv2_name) if uv2_fn else None
    for f in bm.faces:
        f.material_index = mat_fn(f)
        for loop in f.loops:
            loop[uv].uv = uv_fn(f, loop.vert.co)
            if uv2:
                loop[uv2].uv = uv2_fn(f, loop.vert.co)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4],
                          quad_method='BEAUTY', ngon_method='EAR_CLIP')
    params = [v.co.copy() for v in bm.verts]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for v, p in zip(me.vertices, params):
        v.co = to_world(p.x, p.y, p.z)
    for m in materials:
        me.materials.append(m)
    me.update()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(smooth_angle))
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if weight_fn:
        groups = {}
        for i, p in enumerate(params):
            for bone, w in weight_fn(i, p).items():
                if w <= 1e-5:
                    continue
                if bone not in groups:
                    groups[bone] = ob.vertex_groups.new(name=bone)
                groups[bone].add([i], w, 'REPLACE')
    if shape_fns:
        ob.shape_key_add(name="Basis", from_mix=False)
        for key_name, fn in shape_fns.items():
            kb = ob.shape_key_add(name=key_name, from_mix=False)
            for i, p in enumerate(params):
                kb.data[i].co = fn(p)
    return ob, params, open_edges


def triangle_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)
