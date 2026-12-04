#!/usr/bin/env python3
"""
Blender 5.3 parametric CAD & studio render script for Rassvet Smart Speaker.
Run via:
  flatpak run org.blender.Blender --background --python cad/build_speaker.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAD_DIR = os.path.join(BASE_DIR, "cad")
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


def rounded_rect_pts(cx, cy, w, h, r, segs=8):
    """Return 2D (x, y) points for a rounded rectangle CCW."""
    hw = w * 0.5
    hh = h * 0.5
    r = min(r, hw - 1e-5, hh - 1e-5)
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


def u_cradle_pts(w, h_total, wall_x, floor_z, r_outer, r_inner, segs=8):
    """Return 2D (x, z) points for a U-shaped cradle profile (bottom at z=0)."""
    hw = w * 0.5
    ihw = hw - wall_x
    pts = []
    # Outer right top -> outer left top -> outer left bottom corner -> outer right bottom corner
    pts.append((hw, h_total))
    # Inner right top
    pts.append((ihw, h_total))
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
    # Inner left top
    pts.append((-ihw, h_total))
    # Outer left top
    pts.append((-hw, h_total))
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


def extrude_xz_profile(name, pts_xz, y_min, y_max, collection, mat=None, bevel_width=0.0, bevel_segs=3):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)

    bm = bmesh.new()
    v_front = [bm.verts.new((x, y_min, z)) for (x, z) in pts_xz]
    bm.faces.new(v_front)
    bm.normal_update()

    # Extrude along +Y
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
        bev.harden_normals = False

    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def make_cylinder(name, radius, depth, location, rotation_euler, collection, mat=None, segments=48, bevel_w=0.0006):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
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


def build_materials():
    mats = {}

    # 1. Speckled mineral grey
    m = bpy.data.materials.new("Mat_Speckled_Grey")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.50

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 420.0
    vor.feature = 'F1'

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.14
    ramp.color_ramp.elements[0].color = (0.38, 0.37, 0.36, 1.0)
    ramp.color_ramp.elements[1].position = 0.22
    ramp.color_ramp.elements[1].color = (0.83, 0.82, 0.80, 1.0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 180.0
    noise.inputs["Detail"].default_value = 6.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.001

    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["speckled_grey"] = m

    # 2. Matte Tangerine Orange (saturated linear RGB under AgX)
    m = bpy.data.materials.new("Mat_Tangerine_Orange")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.78, 0.035, 0.0005, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.54

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 350.0
    noise.inputs["Detail"].default_value = 5.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.035
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["orange"] = m

    # 3. Matte Charcoal Black
    m = bpy.data.materials.new("Mat_Matte_Black")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.008, 0.008, 0.010, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.44
    mats["black"] = m

    # 4. Anodized Silver / Aluminum
    m = bpy.data.materials.new("Mat_Anodized_Silver")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.76, 0.77, 0.79, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Roughness"].default_value = 0.24
    mats["silver"] = m

    # 5. Gloss White (Qi Pad & Earbuds Case)
    m = bpy.data.materials.new("Mat_Gloss_White")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.94, 0.94, 0.93, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.4
    mats["gloss_white"] = m

    # 6. Acoustic Dark Mesh
    m = bpy.data.materials.new("Mat_Acoustic_Mesh")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.008, 0.008, 0.01, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    mats["acoustic"] = m

    # 7. Screen Display with UI Texture
    m = bpy.data.materials.new("Mat_Screen_Display")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.06
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.7
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.9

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

    # 8. Internal PCB / Copper
    m = bpy.data.materials.new("Mat_PCB_Green")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.24, 0.10, 1.0)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.45
    mats["pcb"] = m

    m = bpy.data.materials.new("Mat_Copper_Coil")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.85, 0.42, 0.16, 1.0)
    m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.95
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.25
    mats["copper"] = m

    return mats


def build_speaker(mats):
    # Dimensions in meters (108mm W x 172mm H x 82mm D)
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
    col_props = get_or_create_collection("Props")
    col_int = get_or_create_collection("Internal_Electronics")

    # 1. Shell_Top (speckled grey upper housing)
    top_pts = rounded_rect_pts(0.0, (Z_SPLIT + Z_TOP) * 0.5, W, Z_TOP - Z_SPLIT, 0.014, segs=10)
    shell_top = extrude_xz_profile(
        "Shell_Top_Body", top_pts, Y_MIN, Y_MAX, col_top,
        mat=mats["speckled_grey"], bevel_width=0.0008, bevel_segs=3
    )

    # Top 4-petal geometric logo relief (4 rounded quadrants in 2x2)
    logo_offsets = [(-0.0095, 0.0095), (0.0095, 0.0095), (-0.0095, -0.0095), (0.0095, -0.0095)]
    for idx, (lx, ly) in enumerate(logo_offsets):
        mesh = bpy.data.meshes.new(f"Top_Logo_Petal_{idx}")
        petal = bpy.data.objects.new(f"Top_Logo_Petal_{idx}", mesh)
        link_obj(petal, col_top)
        bm = bmesh.new()
        pts = rounded_rect_pts(lx, ly, 0.016, 0.016, 0.0055, segs=6)
        verts = [bm.verts.new((px, py, Z_TOP - 0.0005)) for (px, py) in pts]
        bm.faces.new(verts)
        ret = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        verts_ext = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=verts_ext, vec=(0.0, 0.0, 0.0012))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(mesh)
        bm.free()
        bev = petal.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.0004
        bev.segments = 2
        petal.data.materials.append(mats["speckled_grey"])

    # 2. Shell_Bottom (orange U-shaped cradle)
    u_pts = u_cradle_pts(
        w=W, h_total=Z_SPLIT - Z_BASE_RING,
        wall_x=0.012, floor_z=0.011,
        r_outer=0.014, r_inner=0.010, segs=10
    )
    u_pts_shifted = [(x, z + Z_BASE_RING) for (x, z) in u_pts]
    extrude_xz_profile(
        "Shell_Bottom_Cradle", u_pts_shifted, Y_MIN, Y_MAX, col_bot,
        mat=mats["orange"], bevel_width=0.0008, bevel_segs=3
    )

    # Base Silver Foot Ring
    make_cylinder(
        "Base_Foot_Ring", radius=0.032, depth=Z_BASE_RING,
        location=(0.0, 0.0, Z_BASE_RING * 0.5),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats["silver"], segments=64, bevel_w=0.0008
    )

    # Qi2 Wireless Charging Pad on bottom deck (Z = Z_BASE_RING + 0.011 = 0.0145)
    z_deck = Z_BASE_RING + 0.011
    make_cylinder(
        "Qi_Pad_Ring", radius=0.0265, depth=0.0032,
        location=(0.0, 0.0, z_deck + 0.0016),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats["silver"], segments=64, bevel_w=0.0007
    )
    make_cylinder(
        "Qi_Pad_Surface", radius=0.024, depth=0.0036,
        location=(0.0, 0.0, z_deck + 0.0018),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_bot, mat=mats["gloss_white"], segments=64, bevel_w=0.0005
    )

    # Optional Earbuds Case Prop on Qi Pad
    mesh = bpy.data.meshes.new("Earbuds_Case_Prop")
    eb = bpy.data.objects.new("Earbuds_Case_Prop", mesh)
    link_obj(eb, col_props)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()
    eb.scale = (0.054, 0.024, 0.030)
    eb.location = (0.0, 0.0, z_deck + 0.0036 + 0.0145)
    sub = eb.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 3
    sub.render_levels = 3
    bev_eb = eb.modifiers.new(name="Bevel", type='BEVEL')
    bev_eb.width = 0.18
    bev_eb.segments = 4
    eb.modifiers.move(1, 0)  # Bevel before subsurf
    eb.data.materials.append(mats["gloss_white"])
    for poly in eb.data.polygons:
        poly.use_smooth = True

    # 3. Front Display Module
    z_disp_center = 0.125
    bezel_pts = rounded_rect_pts(0.0, z_disp_center, 0.096, 0.086, 0.011, segs=10)
    extrude_xz_profile(
        "Display_Bezel", bezel_pts, Y_MIN - 0.0035, Y_MIN + 0.002, col_disp,
        mat=mats["black"], bevel_width=0.0014, bevel_segs=3
    )

    # Display active screen face with proper UVs
    scr_w, scr_h = 0.088, 0.078
    scr_pts = rounded_rect_pts(0.0, z_disp_center, scr_w, scr_h, 0.0085, segs=10)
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
    # Flip normal to face -Y (front)
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    bm.to_mesh(scr_mesh)
    bm.free()
    scr_obj.data.materials.append(mats["screen"])

    # 4. Side Controls (Left & Right rotary/push knobs)
    z_knob = 0.124
    for side_name, sx, rot_y in [("Left", -W * 0.5, -math.pi * 0.5), ("Right", W * 0.5, math.pi * 0.5)]:
        make_cylinder(
            f"Side_Collar_{side_name}", radius=0.0135, depth=0.003,
            location=(sx + (0.0005 if sx > 0 else -0.0005), 0.0, z_knob),
            rotation_euler=(0.0, rot_y, 0.0),
            collection=col_side, mat=mats["silver"], segments=48, bevel_w=0.0005
        )
        make_cylinder(
            f"Side_Knob_{side_name}", radius=0.0115, depth=0.006,
            location=(sx + (0.0025 if sx > 0 else -0.0025), 0.0, z_knob),
            rotation_euler=(0.0, rot_y, 0.0),
            collection=col_side, mat=mats["black"], segments=48, bevel_w=0.0010
        )

    # 5. Backplate & I/O
    bp_pts = rounded_rect_pts(0.0, z_disp_center, 0.094, 0.082, 0.011, segs=10)
    bp_obj = extrude_xz_profile(
        "Backplate_Panel", bp_pts, Y_MAX - 0.002, Y_MAX + 0.0025, col_back,
        mat=mats["black"], bevel_width=0.0012, bevel_segs=3
    )
    for poly in bp_obj.data.polygons:
        poly.use_smooth = False

    # Acoustic mesh backing behind slots
    mesh_pts = rounded_rect_pts(0.0, 0.149, 0.072, 0.022, 0.003, segs=4)
    extrude_xz_profile(
        "Backplate_Acoustic_Backing", mesh_pts, Y_MAX - 0.0005, Y_MAX + 0.0012, col_back,
        mat=mats["acoustic"], bevel_width=0.0
    )

    # Cut 11 vertical speaker/vent slots into Backplate_Panel via Boolean
    for i in range(-5, 6):
        sx = i * 0.0062
        slot_pts = rounded_rect_pts(sx, 0.149, 0.0026, 0.019, 0.0012, segs=4)
        cutter = extrude_xz_profile(
            f"Slot_Cutter_{i+5}", slot_pts, Y_MAX + 0.0008, Y_MAX + 0.004, col_back
        )
        b_mod = bp_obj.modifiers.new(name=f"Cut_{i+5}", type='BOOLEAN')
        b_mod.operation = 'DIFFERENCE'
        b_mod.object = cutter
        cutter.hide_viewport = True
        cutter.hide_render = True

    # Two symmetrical rear rotary knobs
    for r_name, rx in [("Left", -0.022), ("Right", 0.022)]:
        make_cylinder(
            f"Rear_Knob_{r_name}", radius=0.0095, depth=0.007,
            location=(rx, Y_MAX + 0.0045, 0.114),
            rotation_euler=(math.pi * 0.5, 0.0, 0.0),
            collection=col_back, mat=mats["black"], segments=48, bevel_w=0.0012
        )

    # Recessed USB-C Port at bottom center of backplate
    z_usbc = 0.095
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

    # 6. Internal Electronics Concept (hidden in renders, visible in .blend if toggled)
    pcb_pts = rounded_rect_pts(0.0, 0.112, 0.080, 0.056, 0.003, segs=4)
    extrude_xz_profile(
        "Int_Main_PCB", pcb_pts, -0.008, -0.0064, col_int, mat=mats["pcb"], bevel_width=0.0002
    )
    make_cylinder(
        "Int_Speaker_Driver_45mm", radius=0.0225, depth=0.024,
        location=(0.0, 0.016, 0.142),
        rotation_euler=(math.pi * 0.5, 0.0, 0.0),
        collection=col_int, mat=mats["black"], segments=48, bevel_w=0.0005
    )
    make_cylinder(
        "Int_Qi2_Tx_Coil", radius=0.021, depth=0.0018,
        location=(0.0, 0.0, z_deck - 0.003),
        rotation_euler=(0.0, 0.0, 0.0),
        collection=col_int, mat=mats["copper"], segments=48, bevel_w=0.0002
    )
    fpc_pts = rounded_rect_pts(0.048, 0.056, 0.005, 0.095, 0.001, segs=2)
    extrude_xz_profile(
        "Int_FPC_Power_Ribbon", fpc_pts, -0.002, -0.0015, col_int, mat=mats["copper"], bevel_width=0.0
    )
    for o in col_int.objects:
        o.hide_viewport = True
        o.hide_render = True

    return shell_top


def setup_studio_and_render():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    # Use CPU if no GPU configured
    scene.cycles.device = 'CPU'
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 1200
    scene.render.image_settings.file_format = 'PNG'

    # Studio neutral grey world background matching reference
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.34, 0.35, 0.36, 1.0)
    bg.inputs["Strength"].default_value = 0.85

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
    add_area_light("Key_Light", (-0.45, -0.55, 0.42), target, energy=32.0, size=0.45)
    add_area_light("Fill_Light", (0.50, -0.45, 0.22), target, energy=16.0, size=0.60)
    add_area_light("Rim_Light", (0.15, 0.55, 0.45), target, energy=24.0, size=0.40)

    # Camera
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

    # Export GLB (excluding Studio lights/camera & hidden internal electronics)
    bpy.ops.object.select_all(action='DESELECT')
    for col_name in ["Shell_Top", "Shell_Bottom", "Display_Module", "Backplate_IO", "Side_Controls", "Props"]:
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
    )


def main():
    clear_scene()
    mats = build_materials()
    build_speaker(mats)
    setup_studio_and_render()
    export_assets()
    print("Successfully built, rendered, and exported Rassvet Smart Speaker!")


if __name__ == "__main__":
    main()
