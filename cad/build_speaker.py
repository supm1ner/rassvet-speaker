#!/usr/bin/env python3
"""
Blender 5.3 parametric CAD, studio render & 3D-print STL generator for Rassvet Smart Speaker.
Run via:
  flatpak run org.blender.Blender --background --python cad/build_speaker.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAD_DIR = os.path.join(BASE_DIR, "cad")
PRINT_DIR = os.path.join(CAD_DIR, "3d_print")
RENDER_DIR = os.path.join(BASE_DIR, "renders")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, collection):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)


def rounded_rect_pts(cx, cy, w, h, r, segs=10):
    """Return 2D (x, y) points for a rounded rectangle CCW."""
    hw = w * 0.5
    hh = h * 0.5
    r = max(0.0, min(r, hw - 1e-5, hh - 1e-5))
    if r < 1e-5:
        return [(cx + hw, cy + hh), (cx - hw, cy + hh), (cx - hw, cy - hh), (cx + hw, cy - hh)]
    corners = [
        (cx + hw - r, cy + hh - r, 0.0, math.pi * 0.5),
        (cx - hw + r, cy + hh - r, math.pi * 0.5, math.pi),
        (cx - hw + r, cy - hh + r, math.pi, math.pi * 1.5),
        (cx + hw - r, cy - hh + r, math.pi * 1.5, math.pi * 2.0),
    ]
    pts = []
    for ox, oy, a0, a1 in corners:
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * (i / segs)
            pts.append((ox + math.cos(a) * r, oy + math.sin(a) * r))
    return pts


def u_cradle_pts(w, h_total, wall_x, floor_z, r_outer, r_inner, segs=10):
    """Return 2D (x, z) points for a U-shaped cradle profile (bottom at z=0, flat tops at z=h_total)."""
    hw = w * 0.5
    ihw = hw - wall_x
    pts = [
        (hw, h_total),
        (ihw, h_total),
    ]
    # Inner right bottom fillet
    cx, cz = ihw - r_inner, floor_z + r_inner
    for i in range(segs + 1):
        a = 0.0 - (math.pi * 0.5) * (i / segs)
        pts.append((cx + math.cos(a) * r_inner, cz + math.sin(a) * r_inner))
    # Inner left bottom fillet
    cx, cz = -ihw + r_inner, floor_z + r_inner
    for i in range(segs + 1):
        a = -math.pi * 0.5 - (math.pi * 0.5) * (i / segs)
        pts.append((cx + math.cos(a) * r_inner, cz + math.sin(a) * r_inner))
    pts.extend([
        (-ihw, h_total),
        (-hw, h_total),
    ])
    # Outer left bottom corner
    cx, cz = -hw + r_outer, r_outer
    for i in range(segs + 1):
        a = math.pi + (math.pi * 0.5) * (i / segs)
        pts.append((cx + math.cos(a) * r_outer, cz + math.sin(a) * r_outer))
    # Outer right bottom corner
    cx, cz = hw - r_outer, r_outer
    for i in range(segs + 1):
        a = math.pi * 1.5 + (math.pi * 0.5) * (i / segs)
        pts.append((cx + math.cos(a) * r_outer, cz + math.sin(a) * r_outer))
    return pts


def extrude_xz_profile(name, pts_xz, y_min, y_max, collection, mat=None, bevel_width=0.0, bevel_segs=3, smooth=True):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)

    bm = bmesh.new()
    v_front = [bm.verts.new((x, y_min, z)) for (x, z) in pts_xz]
    bm.faces.new(v_front)
    bm.normal_update()

    ret = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    verts_ext = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=verts_ext, vec=(0.0, y_max - y_min, 0.0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = bevel_segs
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)

    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    return obj


def extrude_xy_profile(name, pts_xy, z_min, z_max, collection, mat=None, bevel_width=0.0, bevel_segs=3, smooth=True):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)

    bm = bmesh.new()
    v_bot = [bm.verts.new((x, y, z_min)) for (x, y) in pts_xy]
    bm.faces.new(v_bot)
    bm.normal_update()

    ret = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    verts_ext = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=verts_ext, vec=(0.0, 0.0, z_max - z_min))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = bevel_segs
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)

    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    return obj


def make_cylinder(name, radius, depth, location, rotation_euler, collection, mat=None, segments=64, bevel_w=0.0005, inner_radius=0.0):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)

    bm = bmesh.new()
    if inner_radius > 0.0:
        # Hollow ring / collar
        r_out = radius
        r_in = inner_radius
        hz = depth * 0.5
        v_bot_out, v_bot_in, v_top_out, v_top_in = [], [], [], []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            ca, sa = math.cos(a), math.sin(a)
            v_bot_out.append(bm.verts.new((ca * r_out, sa * r_out, -hz)))
            v_bot_in.append(bm.verts.new((ca * r_in, sa * r_in, -hz)))
            v_top_out.append(bm.verts.new((ca * r_out, sa * r_out, hz)))
            v_top_in.append(bm.verts.new((ca * r_in, sa * r_in, hz)))
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new([v_bot_out[i], v_bot_out[j], v_top_out[j], v_top_out[i]])
            bm.faces.new([v_bot_in[j], v_bot_in[i], v_top_in[i], v_top_in[j]])
            bm.faces.new([v_top_out[i], v_top_out[j], v_top_in[j], v_top_in[i]])
            bm.faces.new([v_bot_in[i], v_bot_in[j], v_bot_out[j], v_bot_out[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    else:
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=radius, radius2=radius, depth=depth
        )
    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    obj.rotation_euler = rotation_euler
    if bevel_w > 0.0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_w
        bev.segments = 3
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(35)
    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def apply_boolean_diff(target_obj, cutter_obj):
    mod = target_obj.modifiers.new(name=f"Bool_{cutter_obj.name}", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT' if hasattr(mod, 'solver') else 'FLOAT'
    mod.object = cutter_obj


def apply_all_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass


def build_materials():
    mats = {}

    # 1. Speckled mineral grey (true stone grey, not over-bright white)
    m = bpy.data.materials.new("Mat_Speckled_Grey")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.54
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.30

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 460.0
    vor.feature = 'F1'

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.14
    ramp.color_ramp.elements[0].color = (0.30, 0.29, 0.28, 1.0)
    ramp.color_ramp.elements[1].position = 0.24
    ramp.color_ramp.elements[1].color = (0.64, 0.63, 0.61, 1.0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 220.0
    noise.inputs["Detail"].default_value = 6.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.045
    bump.inputs["Distance"].default_value = 0.001

    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["speckled_grey"] = m

    # 2. Matte Tangerine Orange (rich safety tangerine under AgX)
    m = bpy.data.materials.new("Mat_Tangerine_Orange")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.58, 0.062, 0.0002, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.62
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 380.0
    noise.inputs["Detail"].default_value = 5.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["orange"] = m

    # 3. Matte Charcoal Black
    m = bpy.data.materials.new("Mat_Matte_Black")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.010, 0.010, 0.012, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.44
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    mats["black"] = m

    # 4. Anodized Silver / Aluminum
    m = bpy.data.materials.new("Mat_Anodized_Silver")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.72, 0.73, 0.75, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Roughness"].default_value = 0.24
    mats["silver"] = m

    # 5. Matte White Ceramic/Silicone (MagSafe Puck)
    m = bpy.data.materials.new("Mat_MagSafe_White")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.85, 0.85, 0.84, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    mats["magsafe_white"] = m

    # 6. MagSafe Icon Grey
    m = bpy.data.materials.new("Mat_MagSafe_Icon")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.52, 0.53, 0.55, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.45
    bsdf.inputs["Roughness"].default_value = 0.30
    mats["magsafe_icon"] = m

    # 7. Acoustic Dark Mesh
    m = bpy.data.materials.new("Mat_Acoustic_Mesh")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    mats["acoustic"] = m

    # 8. Screen Display with UI Texture
    m = bpy.data.materials.new("Mat_Screen_Display")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.06
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.7
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.75

    ui_path = os.path.join(ASSETS_DIR, "screen_ui.png")
    if os.path.exists(ui_path):
        img = bpy.data.images.load(ui_path)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if "Emission Color" in bsdf.inputs:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.94, 1.0)
    mats["screen"] = m

    return mats


def build_shell_top_visual(col_top, mats, W=0.108, D=0.082, Z_SPLIT=0.078, Z_TOP=0.172):
    """Build upper shell with single-pass smooth R=11mm top & vertical fillets and FLUSH flat bottom at Z_SPLIT."""
    mesh = bpy.data.meshes.new("Shell_Top_Body")
    obj = bpy.data.objects.new("Shell_Top_Body", mesh)
    link_obj(obj, col_top)
    if "speckled_grey" in mats:
        obj.data.materials.append(mats["speckled_grey"])

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(W, D, Z_TOP - Z_SPLIT), verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=(0.0, 0.0, (Z_SPLIT + Z_TOP) * 0.5), verts=bm.verts[:])

    # Single-pass bevel with profile=0.5 on 4 vertical edges + 4 top edges -> smooth spherical corners!
    target_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.01
        or (e.verts[0].co.z > Z_TOP - 0.001 and e.verts[1].co.z > Z_TOP - 0.001)
    ]
    bmesh.ops.bevel(
        bm, geom=target_edges, offset=0.011, segments=12, profile=0.5,
        affect='EDGES', clamp_overlap=False, material=-1
    )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    # Tiny 0.3mm parting-line micro-bevel on sharp split edge only
    bev = obj.modifiers.new(name="SplitBevel", type='BEVEL')
    bev.width = 0.0003
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(45)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Top 4-petal geometric logo relief
    logo_offsets = [(-0.0095, 0.0095), (0.0095, 0.0095), (-0.0095, -0.0095), (0.0095, -0.0095)]
    for idx, (lx, ly) in enumerate(logo_offsets):
        pts = rounded_rect_pts(lx, ly, 0.016, 0.016, 0.0055, segs=6)
        extrude_xy_profile(
            f"Top_Logo_Petal_{idx}", pts, Z_TOP - 0.0004, Z_TOP + 0.0006,
            col_top, mat=mats.get("speckled_grey"), bevel_width=0.0003, bevel_segs=2
        )
    return obj


def build_shell_bottom_visual(col_bot, mats, W=0.108, D=0.082, Z_BASE_RING=0.0035, Z_SPLIT=0.078):
    """Build lower orange U-cradle with exact R=11mm matching outer fillets, slim 8mm legs, and MagSafe dock."""
    wall_x = 0.0080   # Slim 8mm legs matching upper white frame
    floor_z = 0.0090  # Slim 9mm bottom deck

    mesh = bpy.data.meshes.new("Shell_Bottom_Cradle")
    obj = bpy.data.objects.new("Shell_Bottom_Cradle", mesh)
    link_obj(obj, col_bot)
    # Append orange material BEFORE any Boolean so slot 0 is Mat_Tangerine_Orange!
    if "orange" in mats:
        obj.data.materials.append(mats["orange"])

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(W, D, Z_SPLIT - Z_BASE_RING), verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=(0.0, 0.0, (Z_BASE_RING + Z_SPLIT) * 0.5), verts=bm.verts[:])

    # Single-pass bevel with profile=0.5 on 4 vertical edges + 4 bottom edges -> exact match to Shell_Top R=11mm!
    target_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.01
        or (e.verts[0].co.z < Z_BASE_RING + 0.001 and e.verts[1].co.z < Z_BASE_RING + 0.001)
    ]
    bmesh.ops.bevel(
        bm, geom=target_edges, offset=0.011, segments=12, profile=0.5,
        affect='EDGES', clamp_overlap=False, material=-1
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    # Cut clean open U-bay through Y with square top corners and R=8mm rounded inner bottom corners
    ihw = W * 0.5 - wall_x
    z_floor_top = Z_BASE_RING + floor_z
    r_in = 0.0080
    bay_pts = [(ihw, Z_SPLIT + 0.005)]
    cx, cz = ihw - r_in, z_floor_top + r_in
    for i in range(11):
        a = 0.0 - (math.pi * 0.5) * (i / 10)
        bay_pts.append((cx + math.cos(a) * r_in, cz + math.sin(a) * r_in))
    cx, cz = -ihw + r_in, z_floor_top + r_in
    for i in range(11):
        a = -math.pi * 0.5 - (math.pi * 0.5) * (i / 10)
        bay_pts.append((cx + math.cos(a) * r_in, cz + math.sin(a) * r_in))
    bay_pts.append((-ihw, Z_SPLIT + 0.005))
    bay_cutter = extrude_xz_profile(
        "Cutter_UBay", bay_pts, -D * 0.5 - 0.005, D * 0.5 + 0.005,
        col_bot, mat=mats.get("orange")
    )
    apply_boolean_diff(obj, bay_cutter)
    apply_all_modifiers(obj)
    bpy.data.objects.remove(bay_cutter, do_unlink=True)

    # Gentle 0.4mm bevel on bay edges & parting line
    bev = obj.modifiers.new(name="CradleEdgeBevel", type='BEVEL')
    bev.width = 0.0004
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(45)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Base Silver Foot Ring
    make_cylinder(
        "Base_Foot_Ring", radius=0.032, depth=Z_BASE_RING,
        location=(0.0, 0.0, Z_BASE_RING * 0.5),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats.get("silver"), segments=64, bevel_w=0.0007
    )

    # MagSafe Qi2 Wireless Charging Pad (NO AirPods!)
    z_deck = Z_BASE_RING + floor_z
    make_cylinder(
        "MagSafe_Ring_Housing", radius=0.029, depth=0.0028,
        location=(0.0, 0.0, z_deck + 0.0014),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats.get("silver"), segments=64, bevel_w=0.0006
    )
    make_cylinder(
        "MagSafe_Pad_Surface", radius=0.0268, depth=0.0031,
        location=(0.0, 0.0, z_deck + 0.00155),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats.get("magsafe_white"), segments=64, bevel_w=0.0004
    )
    # Iconic MagSafe magnetic alignment ring + vertical bar
    make_cylinder(
        "MagSafe_Magnetic_Icon_Ring", radius=0.0155, depth=0.0003,
        location=(0.0, 0.0, z_deck + 0.00315),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats.get("magsafe_icon"), segments=64, bevel_w=0.0,
        inner_radius=0.0128
    )
    bar_pts = rounded_rect_pts(0.0, -0.0205, 0.0026, 0.0065, 0.0012, segs=4)
    extrude_xy_profile(
        "MagSafe_Alignment_Bar", bar_pts, z_deck + 0.0030, z_deck + 0.0033,
        col_bot, mat=mats.get("magsafe_icon"), bevel_width=0.0
    )
    return obj


def build_speaker(mats):
    W = 0.108
    D = 0.082
    Z_BASE_RING = 0.0035
    Z_SPLIT = 0.078
    Z_TOP = 0.172
    Y_MIN = -D * 0.5
    Y_MAX = D * 0.5

    col_top = get_or_create_collection("Shell_Top")
    col_bot = get_or_create_collection("Shell_Bottom")
    col_disp = get_or_create_collection("Display_Module")
    col_back = get_or_create_collection("Backplate_IO")
    col_side = get_or_create_collection("Side_Controls")

    build_shell_top_visual(col_top, mats, W, D, Z_SPLIT, Z_TOP)
    build_shell_bottom_visual(col_bot, mats, W, D, Z_BASE_RING, Z_SPLIT)

    # Slim Front Display Module (92 x 87.5 mm -> 8mm side border matching orange legs, flush bottom at Z_SPLIT=78mm)
    disp_w, disp_h = 0.092, 0.0875
    z_disp_center = Z_SPLIT + disp_h * 0.5  # 0.12175 -> bottom=0.078, top=0.1655
    bezel_pts = rounded_rect_pts(0.0, z_disp_center, disp_w, disp_h, 0.010, segs=10)
    extrude_xz_profile(
        "Display_Bezel", bezel_pts, Y_MIN - 0.0035, Y_MIN + 0.002, col_disp,
        mat=mats["black"], bevel_width=0.0010, bevel_segs=3
    )

    # Slim 2.2mm black screen bezel -> active screen 87.6 x 83.1 mm
    scr_w, scr_h = 0.0876, 0.0831
    scr_pts = rounded_rect_pts(0.0, z_disp_center, scr_w, scr_h, 0.0080, segs=10)
    scr_mesh = bpy.data.meshes.new("Display_Screen")
    scr_obj = bpy.data.objects.new("Display_Screen", scr_mesh)
    link_obj(scr_obj, col_disp)
    bm = bmesh.new()
    verts = [bm.verts.new((px, Y_MIN - 0.0036, pz)) for (px, pz) in scr_pts]
    face = bm.faces.new(verts)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop in face.loops:
        co = loop.vert.co
        u = (co.x / scr_w) + 0.5
        v = ((co.z - z_disp_center) / scr_h) + 0.5
        loop[uv_layer].uv = (u, v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    bm.to_mesh(scr_mesh)
    bm.free()
    scr_obj.data.materials.append(mats["screen"])

    # Side Controls (Left & Right rotary/push knobs)
    z_knob = 0.124
    for side_name, sx, rot_y in [("Left", -W * 0.5, -math.pi * 0.5), ("Right", W * 0.5, math.pi * 0.5)]:
        make_cylinder(
            f"Side_Collar_{side_name}", radius=0.0135, depth=0.003,
            location=(sx + (0.0005 if sx > 0 else -0.0005), 0.0, z_knob),
            rotation_euler=(0.0, rot_y, 0.0),
            collection=col_side, mat=mats["silver"], segments=48, bevel_w=0.0005
        )
        make_cylinder(
            f"Side_Knob_{side_name}", radius=0.0112, depth=0.006,
            location=(sx + (0.0025 if sx > 0 else -0.0025), 0.0, z_knob),
            rotation_euler=(0.0, rot_y, 0.0),
            collection=col_side, mat=mats["black"], segments=48, bevel_w=0.0010
        )

    # Backplate & I/O (94 x 88 mm matching front bezel & flush with Z_SPLIT=78mm)
    bp_pts = rounded_rect_pts(0.0, z_disp_center, disp_w, disp_h, 0.010, segs=10)
    bp_obj = extrude_xz_profile(
        "Backplate_Panel", bp_pts, Y_MAX - 0.002, Y_MAX + 0.0025, col_back,
        mat=mats["black"], bevel_width=0.0010, bevel_segs=3, smooth=False
    )

    # Acoustic mesh backing behind slots
    mesh_pts = rounded_rect_pts(0.0, 0.148, 0.072, 0.022, 0.003, segs=4)
    extrude_xz_profile(
        "Backplate_Acoustic_Backing", mesh_pts, Y_MAX - 0.0005, Y_MAX + 0.0012, col_back,
        mat=mats["acoustic"], bevel_width=0.0
    )

    # Cut 11 vertical speaker/vent slots into Backplate_Panel
    for i in range(-5, 6):
        sx = i * 0.0062
        slot_pts = rounded_rect_pts(sx, 0.148, 0.0026, 0.019, 0.0012, segs=4)
        cutter = extrude_xz_profile(
            f"Slot_Cutter_{i+5}", slot_pts, Y_MAX + 0.0008, Y_MAX + 0.004, col_back
        )
        apply_boolean_diff(bp_obj, cutter)
        cutter.hide_viewport = True
        cutter.hide_render = True

    # Two symmetrical rear rotary knobs
    for r_name, rx in [("Left", -0.022), ("Right", 0.022)]:
        make_cylinder(
            f"Rear_Knob_{r_name}", radius=0.0095, depth=0.007,
            location=(rx, Y_MAX + 0.0045, 0.112),
            rotation_euler=(math.pi * 0.5, 0.0, 0.0),
            collection=col_back, mat=mats["black"], segments=48, bevel_w=0.0012
        )

    # Recessed USB-C Port at bottom center of backplate
    z_usbc = 0.091
    usbc_bezel_pts = rounded_rect_pts(0.0, z_usbc, 0.017, 0.0095, 0.0045, segs=8)
    extrude_xz_profile(
        "USBC_Bezel", usbc_bezel_pts, Y_MAX + 0.001, Y_MAX + 0.0035, col_back,
        mat=mats["silver"], bevel_width=0.0006, bevel_segs=2
    )
    usbc_hole_pts = rounded_rect_pts(0.0, z_usbc, 0.011, 0.0046, 0.0022, segs=6)
    extrude_xz_profile(
        "USBC_Cavity", usbc_hole_pts, Y_MAX + 0.0015, Y_MAX + 0.0037, col_back,
        mat=mats["acoustic"], bevel_width=0.0002, bevel_segs=2
    )
    usbc_tongue_pts = rounded_rect_pts(0.0, z_usbc, 0.0068, 0.0012, 0.0005, segs=4)
    extrude_xz_profile(
        "USBC_Tongue", usbc_tongue_pts, Y_MAX + 0.002, Y_MAX + 0.0035, col_back,
        mat=mats["silver"], bevel_width=0.0001, bevel_segs=1
    )


def export_3d_printable_parts():
    """Generate separate hollow, tolerance-adjusted, bed-oriented STL files (in mm) in cad/3d_print/."""
    os.makedirs(PRINT_DIR, exist_ok=True)
    col_print = get_or_create_collection("Print_Parts_Temp")

    W, D = 0.108, 0.082
    Z_BASE_RING = 0.0035
    Z_SPLIT = 0.078
    Z_TOP = 0.172
    wall_x = 0.0080
    floor_z = 0.0090
    disp_w, disp_h = 0.092, 0.0875
    z_disp_center = Z_SPLIT + disp_h * 0.5
    tol = 0.00025  # 0.25 mm print clearance

    def export_stl_part(obj, filename, rot_euler=(0.0, 0.0, 0.0)):
        apply_all_modifiers(obj)
        if rot_euler != (0.0, 0.0, 0.0):
            obj.rotation_euler = rot_euler
            bpy.context.view_layer.update()
            # Bake rotation & drop bottom to Z=0
            mat_rot = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
            obj.data.transform(mat_rot)
            obj.rotation_euler = (0.0, 0.0, 0.0)
        # Drop min_z to 0 and center XY around 0
        xs = [v.co.x for v in obj.data.vertices]
        ys = [v.co.y for v in obj.data.vertices]
        zs = [v.co.z for v in obj.data.vertices]
        cx = (min(xs) + max(xs)) * 0.5
        cy = (min(ys) + max(ys)) * 0.5
        z0 = min(zs)
        obj.data.transform(Matrix.Translation((-cx, -cy, -z0)))

        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        out_path = os.path.join(PRINT_DIR, filename)
        bpy.ops.wm.stl_export(
            filepath=out_path,
            export_selected_objects=True,
            apply_modifiers=True,
            global_scale=1000.0,  # Export in millimeters for slicers!
        )
        print(f"Exported 3D print part: {filename}")

    # ------------------------------------------------------------------
    # 01_shell_top.stl: Hollow upper body with front/back bays, side encoder bores, alignment holes, debossed top logo
    # ------------------------------------------------------------------
    shell_top = build_shell_top_visual(col_print, {"speckled_grey": bpy.data.materials["Mat_Speckled_Grey"]}, W, D, Z_SPLIT, Z_TOP)
    shell_top.name = "Print_Shell_Top"

    # Deboss the 4-petal top logo (0.6mm deep) so printing top-face-down sits 100% flat on build plate!
    for o in list(col_print.objects):
        if o.name.startswith("Top_Logo_Petal_"):
            bpy.data.objects.remove(o, do_unlink=True)
    for idx, (lx, ly) in enumerate([(-0.0095, 0.0095), (0.0095, 0.0095), (-0.0095, -0.0095), (0.0095, -0.0095)]):
        p_cut = extrude_xy_profile(
            f"Cutter_Logo_{idx}", rounded_rect_pts(lx, ly, 0.016, 0.016, 0.0055, segs=6),
            Z_TOP - 0.0006, Z_TOP + 0.002, col_print
        )
        apply_boolean_diff(shell_top, p_cut)

    # Interior cavity (hollow out leaving ~3mm side/top/bottom walls)
    cav_pts = rounded_rect_pts(0.0, z_disp_center + 0.001, disp_w - 0.004, disp_h - 0.004, 0.008, segs=8)
    cav = extrude_xz_profile("Cutter_Cav", cav_pts, -D * 0.5 + 0.003, D * 0.5 - 0.003, col_print)
    apply_boolean_diff(shell_top, cav)

    # Front & Back stepped opening cutouts for Display Bezel & Backplate
    fb_pts = rounded_rect_pts(0.0, z_disp_center, disp_w + tol * 2, disp_h + tol * 2, 0.010, segs=10)
    fb_cut = extrude_xz_profile("Cutter_FB", fb_pts, -D * 0.5 - 0.005, D * 0.5 + 0.005, col_print)
    apply_boolean_diff(shell_top, fb_cut)

    # Side encoder bores (Ø10mm shaft hole + Ø27.5mm x 1.5mm collar counterbore)
    for sx in [-1.0, 1.0]:
        bore = make_cylinder("Cutter_SideBore", 0.0052, 0.020, (sx * (W * 0.5 - 0.004), 0.0, 0.124), (0.0, math.pi * 0.5, 0.0), col_print, segments=32, bevel_w=0.0)
        cbore = make_cylinder("Cutter_SideCBore", 0.0138, 0.003, (sx * (W * 0.5 - 0.0002), 0.0, 0.124), (0.0, math.pi * 0.5, 0.0), col_print, segments=32, bevel_w=0.0)
        apply_boolean_diff(shell_top, bore)
        apply_boolean_diff(shell_top, cbore)

    # Bottom alignment dowel holes (Ø4.2mm) & right-leg cable passage into the 7mm leg pads
    for sx in [-1.0, 1.0]:
        px = sx * (W * 0.5 - wall_x * 0.5)
        for py in [-0.022, 0.022]:
            pin_h = make_cylinder("Cutter_PinH", 0.0021, 0.016, (px, py, Z_SPLIT + 0.005), (0, 0, 0), col_print, segments=20, bevel_w=0.0)
            apply_boolean_diff(shell_top, pin_h)
    top_cable = extrude_xy_profile(
        "Cutter_TopCable", rounded_rect_pts(W * 0.5 - wall_x * 0.5, 0.0, 0.0034, 0.0044, 0.001, segs=4),
        Z_SPLIT - 0.002, Z_SPLIT + 0.014, col_print
    )
    apply_boolean_diff(shell_top, top_cable)

    # Print upside down (top face on build plate) so top dome & logo print cleanly
    export_stl_part(shell_top, "01_shell_top.stl", rot_euler=(math.pi, 0.0, 0.0))

    # ------------------------------------------------------------------
    # 02_shell_bottom_cradle.stl: U-cradle with MagSafe recess, cable channel, foot ring recess, dowel holes
    # ------------------------------------------------------------------
    cradle = build_shell_bottom_visual(
        col_print,
        {
            "orange": bpy.data.materials["Mat_Tangerine_Orange"],
            "silver": bpy.data.materials["Mat_Anodized_Silver"],
            "magsafe_white": bpy.data.materials["Mat_MagSafe_White"],
            "magsafe_icon": bpy.data.materials["Mat_MagSafe_Icon"],
        },
        W, D, Z_BASE_RING, Z_SPLIT
    )
    for o in list(col_print.objects):
        if o.name.startswith(("Base_Foot_Ring", "MagSafe_")) and o != cradle:
            bpy.data.objects.remove(o, do_unlink=True)

    z_deck = Z_BASE_RING + floor_z
    # Top MagSafe puck pocket (Ø58.5mm, 2.5mm deep) + central wire passthrough hole (Ø10mm)
    ms_pocket = make_cylinder("Cutter_MSPocket", 0.0293, 0.005, (0.0, 0.0, z_deck), (0, 0, 0), col_print, segments=48, bevel_w=0.0)
    apply_boolean_diff(cradle, ms_pocket)
    wire_hole = make_cylinder("Cutter_WireHole", 0.005, 0.010, (0.0, 0.0, z_deck - 0.003), (0, 0, 0), col_print, segments=24, bevel_w=0.0)
    apply_boolean_diff(cradle, wire_hole)

    # Internal cable tunnel inside bottom deck -> right leg -> top mating face
    rx_leg = W * 0.5 - wall_x * 0.5
    deck_chan = extrude_xy_profile(
        "Cutter_DeckChan", rounded_rect_pts(rx_leg * 0.5, 0.0, rx_leg + 0.003, 0.0042, 0.001, segs=4),
        Z_BASE_RING + 0.0025, Z_BASE_RING + 0.0065, col_print
    )
    apply_boolean_diff(cradle, deck_chan)
    leg_chan = extrude_xy_profile(
        "Cutter_LegChan", rounded_rect_pts(rx_leg, 0.0, 0.0034, 0.0044, 0.001, segs=4),
        Z_BASE_RING + 0.0025, Z_SPLIT + 0.002, col_print
    )
    apply_boolean_diff(cradle, leg_chan)

    # Matching top dowel holes (Ø4.2mm) on both legs
    for sx in [-1.0, 1.0]:
        px = sx * rx_leg
        for py in [-0.022, 0.022]:
            dowel = make_cylinder(f"Cutter_Dowel_{sx}_{py}", 0.0021, 0.016, (px, py, Z_SPLIT - 0.005), (0, 0, 0), col_print, segments=20, bevel_w=0.0)
            apply_boolean_diff(cradle, dowel)

    # Bottom foot ring recess (Ø64.5mm, 1.5mm deep)
    foot_pocket = make_cylinder("Cutter_FootPocket", 0.0323, 0.003, (0.0, 0.0, Z_BASE_RING), (0, 0, 0), col_print, segments=48, bevel_w=0.0)
    apply_boolean_diff(cradle, foot_pocket)

    # Print cradle lying flat on back face (Y+) for zero-support U-arch printing
    export_stl_part(cradle, "02_shell_bottom_cradle.stl", rot_euler=(math.pi * 0.5, 0.0, 0.0))

    # ------------------------------------------------------------------
    # 03_base_foot_ring.stl
    # ------------------------------------------------------------------
    foot = make_cylinder("Print_Foot", 0.032, 0.0035, (0, 0, 0), (0, 0, 0), col_print, segments=64, bevel_w=0.0007)
    export_stl_part(foot, "03_base_foot_ring.stl")

    # ------------------------------------------------------------------
    # 04_magsafe_ring.stl (hollow ring holding the pad)
    # ------------------------------------------------------------------
    ms_ring = make_cylinder("Print_MSRing", 0.029, 0.0032, (0, 0, 0), (0, 0, 0), col_print, segments=64, bevel_w=0.0005, inner_radius=0.0268 + tol)
    export_stl_part(ms_ring, "04_magsafe_ring.stl")

    # ------------------------------------------------------------------
    # 05_magsafe_pad.stl (white charging top with debossed MagSafe ring)
    # ------------------------------------------------------------------
    ms_pad = make_cylinder("Print_MSPad", 0.0268, 0.0030, (0, 0, 0), (0, 0, 0), col_print, segments=64, bevel_w=0.0004)
    icon_cut = make_cylinder("Cutter_MSIcon", 0.0155, 0.0010, (0, 0, 0.0014), (0, 0, 0), col_print, segments=48, bevel_w=0.0, inner_radius=0.0128)
    apply_boolean_diff(ms_pad, icon_cut)
    bar_cut = extrude_xy_profile("Cutter_MSBar", rounded_rect_pts(0.0, -0.0205, 0.0026, 0.0065, 0.0012, segs=4), 0.0009, 0.0020, col_print)
    apply_boolean_diff(ms_pad, bar_cut)
    export_stl_part(ms_pad, "05_magsafe_pad.stl")

    # ------------------------------------------------------------------
    # 06_display_bezel.stl (hollow front display frame)
    # ------------------------------------------------------------------
    bezel = extrude_xz_profile("Print_Bezel", rounded_rect_pts(0.0, 0.0, disp_w, disp_h, 0.010, segs=10), -0.003, 0.003, col_print, bevel_width=0.0008, bevel_segs=3)
    win_cut = extrude_xz_profile("Cutter_Win", rounded_rect_pts(0.0, 0.0, 0.0876, 0.0831, 0.008, segs=10), -0.005, 0.005, col_print)
    apply_boolean_diff(bezel, win_cut)
    export_stl_part(bezel, "06_display_bezel.stl", rot_euler=(math.pi * 0.5, 0.0, 0.0))

    # ------------------------------------------------------------------
    # 07_backplate.stl (11 vent slots, 2 encoder shaft holes, USB-C cutout)
    # ------------------------------------------------------------------
    bp = extrude_xz_profile("Print_Backplate", rounded_rect_pts(0.0, z_disp_center, disp_w, disp_h, 0.010, segs=10), -0.0025, 0.0025, col_print, bevel_width=0.0008, bevel_segs=3, smooth=False)
    for i in range(-5, 6):
        sc = extrude_xz_profile(f"Cut_Slot_{i}", rounded_rect_pts(i * 0.0062, 0.148, 0.0026, 0.019, 0.0012, segs=4), -0.005, 0.005, col_print)
        apply_boolean_diff(bp, sc)
    for rx in [-0.022, 0.022]:
        kh = make_cylinder(f"Cut_Knob_{rx}", 0.0038, 0.010, (rx, 0.0, 0.112), (math.pi * 0.5, 0.0, 0.0), col_print, segments=24, bevel_w=0.0)
        apply_boolean_diff(bp, kh)
    usbc_c = extrude_xz_profile("Cut_USBC", rounded_rect_pts(0.0, 0.091, 0.0114, 0.0050, 0.0024, segs=6), -0.005, 0.005, col_print)
    apply_boolean_diff(bp, usbc_c)
    export_stl_part(bp, "07_backplate.stl", rot_euler=(-math.pi * 0.5, 0.0, 0.0))

    # ------------------------------------------------------------------
    # 08_usbc_bezel.stl
    # ------------------------------------------------------------------
    u_bez = extrude_xz_profile("Print_USBCBez", rounded_rect_pts(0.0, 0.0, 0.017, 0.0095, 0.0045, segs=8), -0.0012, 0.0012, col_print, bevel_width=0.0004, bevel_segs=2)
    u_hole = extrude_xz_profile("Cut_USBCHole", rounded_rect_pts(0.0, 0.0, 0.0112, 0.0048, 0.0022, segs=6), -0.003, 0.003, col_print)
    apply_boolean_diff(u_bez, u_hole)
    export_stl_part(u_bez, "08_usbc_bezel.stl", rot_euler=(math.pi * 0.5, 0.0, 0.0))

    # ------------------------------------------------------------------
    # 09_side_collar.stl (print 2x)
    # ------------------------------------------------------------------
    s_col = make_cylinder("Print_SideCollar", 0.0135, 0.0026, (0, 0, 0), (0, 0, 0), col_print, segments=48, bevel_w=0.0004, inner_radius=0.0114)
    export_stl_part(s_col, "09_side_collar.stl")

    # ------------------------------------------------------------------
    # 10_side_knob.stl (print 2x, with Ø6.2mm encoder shaft bore on underside)
    # ------------------------------------------------------------------
    s_knob = make_cylinder("Print_SideKnob", 0.0112, 0.0065, (0, 0, 0), (0, 0, 0), col_print, segments=48, bevel_w=0.0009)
    s_bore = make_cylinder("Cut_SBore", 0.0031, 0.0050, (0, 0, -0.0015), (0, 0, 0), col_print, segments=24, bevel_w=0.0)
    apply_boolean_diff(s_knob, s_bore)
    export_stl_part(s_knob, "10_side_knob.stl", rot_euler=(math.pi, 0.0, 0.0))  # Flat top down

    # ------------------------------------------------------------------
    # 11_rear_knob.stl (print 2x, with Ø6.2mm encoder shaft bore on underside)
    # ------------------------------------------------------------------
    r_knob = make_cylinder("Print_RearKnob", 0.0095, 0.0075, (0, 0, 0), (0, 0, 0), col_print, segments=48, bevel_w=0.0010)
    r_bore = make_cylinder("Cut_RBore", 0.0031, 0.0055, (0, 0, -0.0015), (0, 0, 0), col_print, segments=24, bevel_w=0.0)
    apply_boolean_diff(r_knob, r_bore)
    export_stl_part(r_knob, "11_rear_knob.stl", rot_euler=(math.pi, 0.0, 0.0))

    # Clean up temporary print collection so .blend stays tidy
    for o in list(col_print.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(col_print)


def setup_studio_and_render():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.device = 'CPU'
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 1200
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.exposure = -0.35

    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.38, 0.39, 0.40, 1.0)
    bg.inputs["Strength"].default_value = 0.75

    col_studio = get_or_create_collection("Studio")

    def add_area_light(name, loc, target, energy, size):
        ldata = bpy.data.lights.new(name=name, type='AREA')
        ldata.energy = energy
        ldata.size = size
        lobj = bpy.data.objects.new(name, ldata)
        link_obj(lobj, col_studio)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return lobj

    target = (0.0, 0.0, 0.088)
    add_area_light("Key_Light", (-0.45, -0.55, 0.42), target, energy=26.0, size=0.45)
    add_area_light("Fill_Light", (0.50, -0.45, 0.22), target, energy=12.0, size=0.60)
    add_area_light("Rim_Light", (0.15, 0.55, 0.45), target, energy=20.0, size=0.40)

    cam_data = bpy.data.cameras.new("Render_Cam")
    cam_data.lens = 85.0
    cam_obj = bpy.data.objects.new("Render_Cam", cam_data)
    link_obj(cam_obj, col_studio)
    scene.camera = cam_obj

    views = [
        ("view_front.png", (0.0, -0.52, 0.088)),
        ("view_side.png", (0.52, 0.0, 0.088)),
        ("view_back.png", (0.0, 0.52, 0.088)),
        ("view_iso.png", (0.36, -0.38, 0.29)),
    ]

    for fname, cam_loc in views:
        cam_obj.location = cam_loc
        direction = Vector(target) - Vector(cam_loc)
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(RENDER_DIR, fname)
        bpy.ops.render.render(write_still=True)


def export_assets():
    os.makedirs(CAD_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)

    blend_path = os.path.join(CAD_DIR, "rassvet_speaker.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    bpy.ops.object.select_all(action='DESELECT')
    for col_name in ["Shell_Top", "Shell_Bottom", "Display_Module", "Backplate_IO", "Side_Controls"]:
        if col_name in bpy.data.collections:
            for obj in bpy.data.collections[col_name].objects:
                if not obj.hide_render:
                    obj.select_set(True)

    glb_path = os.path.join(CAD_DIR, "rassvet_speaker.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        use_selection=True,
        export_format='GLB',
        export_apply=True,
    )

    stl_path = os.path.join(CAD_DIR, "rassvet_speaker.stl")
    bpy.ops.wm.stl_export(
        filepath=stl_path,
        export_selected_objects=True,
        apply_modifiers=True,
        global_scale=1000.0,
    )


def main():
    clear_scene()
    mats = build_materials()
    build_speaker(mats)
    setup_studio_and_render()
    export_3d_printable_parts()
    export_assets()
    print("Successfully built, rendered, and exported Rassvet Smart Speaker + 3D print parts!")


if __name__ == "__main__":
    main()
