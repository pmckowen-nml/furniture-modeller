"""Shop tools and the scale figure, built in Blender and exported as .glb.

    blender --background --python game/tools/blender/build_tools.py -- [--only ID ...] [--out DIR]

Each model: real size in metres, origin at the bottom centre, operator side toward -Y in Blender (+Z in glTF),
bevelled edges, PBR materials. Output: game/assets/models/own/<id>/<id>.glb plus sizes.json (bounding box per
model, read by the asset lint and the smoke). Deterministic: no random numbers, no timestamps.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models", "own"))

# name: (base colour, metallic, roughness)
MATS = {
    "cast_iron": ((0.19, 0.20, 0.21), 0.9, 0.38),
    "steel": ((0.46, 0.47, 0.48), 1.0, 0.42),
    "steel_dark": ((0.12, 0.125, 0.13), 0.9, 0.5),
    "blade": ((0.72, 0.73, 0.74), 1.0, 0.22),
    "aluminium": ((0.78, 0.79, 0.80), 1.0, 0.36),
    "galvanised": ((0.62, 0.65, 0.66), 0.9, 0.48),
    "paint_teal": ((0.05, 0.27, 0.27), 0.1, 0.42),
    "paint_yellow": ((0.86, 0.60, 0.05), 0.1, 0.45),
    "paint_red": ((0.62, 0.07, 0.05), 0.1, 0.4),
    "paint_cream": ((0.80, 0.76, 0.62), 0.05, 0.4),
    "paint_black": ((0.03, 0.03, 0.035), 0.2, 0.45),
    "paint_grey": ((0.36, 0.38, 0.40), 0.1, 0.5),
    "rubber": ((0.025, 0.025, 0.025), 0.0, 0.85),
    "plastic_dark": ((0.07, 0.07, 0.08), 0.0, 0.55),
    "abrasive": ((0.16, 0.10, 0.07), 0.0, 0.95),
    "wood": ((0.62, 0.45, 0.27), 0.0, 0.6),
    "mdf": ((0.55, 0.43, 0.30), 0.0, 0.8),
    "thread": ((0.75, 0.12, 0.12), 0.0, 0.8),
    "wire": ((0.85, 0.80, 0.70), 1.0, 0.3),
    "figure": ((0.48, 0.36, 0.24), 0.0, 0.55),
    "figure_joint": ((0.30, 0.30, 0.31), 0.2, 0.5),
    "filter": ((0.88, 0.88, 0.84), 0.0, 0.95),
    "lamp": ((1.0, 0.96, 0.88), 0.0, 0.3),
    "hot_wire": ((1.0, 0.45, 0.12), 0.0, 0.4),
    "foam": ((0.90, 0.84, 0.62), 0.0, 0.95),
}


def mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    colour, metallic, rough = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1.0)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if name in ("lamp", "hot_wire"):
        b.inputs["Emission Color"].default_value = (*colour, 1.0)
        b.inputs["Emission Strength"].default_value = 4.0
    return m


def _finish(obj, material, bevel, smooth):
    obj.data.materials.append(mat(material))
    if bevel > 0:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(40)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def box(name, size, at, material, bevel=0.003, rot=(0, 0, 0)):
    """Box of `size` centred at `at`."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=at, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return _finish(o, material, bevel, bevel > 0)


def cyl(name, radius, depth, at, material, axis="z", bevel=0.002, verts=40, rot=None):
    r = {"z": (0, 0, 0), "x": (0, 90, 0), "y": (90, 0, 0)}[axis] if rot is None else rot
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=at,
                                        rotation=[math.radians(a) for a in r])
    o = bpy.context.object
    o.name = name
    return _finish(o, material, bevel, True)


def cone(name, r1, r2, depth, at, material, axis="z", verts=40, rot=None):
    r = {"z": (0, 0, 0), "x": (0, 90, 0), "y": (90, 0, 0)}[axis] if rot is None else rot
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=at,
                                    rotation=[math.radians(a) for a in r])
    o = bpy.context.object
    o.name = name
    return _finish(o, material, 0.0, True)


def ball(name, radius, at, material, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius, location=at)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return _finish(o, material, 0.0, True)


def cut(obj, size, at):
    """Remove the part of `obj` inside a box (boolean difference), e.g. to open a blade guard."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=at)
    cutter = bpy.context.object
    cutter.scale = size
    bpy.ops.object.transform_apply(scale=True)
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    # Booleans go before the bevel so the cut edge is bevelled too.
    bpy.context.view_layer.objects.active = obj
    while obj.modifiers[0].name != "cut":
        bpy.ops.object.modifier_move_up(modifier="cut")
    bpy.ops.object.modifier_apply(modifier="cut")
    bpy.data.objects.remove(cutter)
    return obj


def limb(name, a, b, r1, r2, material):
    """Tapered round limb from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r1, radius2=r2, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return _finish(o, material, 0.0, True)


# --- models -----------------------------------------------------------------------------------------------

def mitre_saw():
    """Sliding compound mitre saw, 10 in blade. About 0.62 wide, 0.78 deep, 0.52 high (head down)."""
    box("base", (0.62, 0.36, 0.05), (0, 0, 0.025), "cast_iron", 0.006)
    for x in (-0.25, 0.25):
        box("foot", (0.10, 0.44, 0.03), (x, 0.0, 0.015), "cast_iron", 0.005)
    cyl("turntable", 0.16, 0.022, (0, -0.02, 0.061), "aluminium")
    box("kerf_plate", (0.03, 0.30, 0.004), (0, -0.02, 0.073), "paint_yellow", 0.001)
    box("mitre_arm", (0.06, 0.20, 0.03), (0, -0.25, 0.055), "cast_iron", 0.005)
    cyl("mitre_knob", 0.022, 0.05, (0, -0.37, 0.055), "plastic_dark", axis="y")
    for x in (-0.19, 0.19):
        box("fence", (0.24, 0.022, 0.085), (x, 0.11, 0.112), "aluminium", 0.003)
    box("pivot_block", (0.12, 0.09, 0.14), (0, 0.22, 0.12), "cast_iron", 0.008)
    for x in (-0.035, 0.035):
        cyl("rail", 0.012, 0.42, (x, 0.34, 0.17), "steel", axis="y")
    box("rail_end", (0.11, 0.03, 0.05), (0, 0.55, 0.17), "cast_iron", 0.005)
    # Head, tilted forward and down over the table.
    cyl("blade", 0.127, 0.0025, (0.0, 0.02, 0.215), "blade", axis="x", bevel=0.0, verts=64)
    cyl("arbor", 0.022, 0.03, (0.0, 0.02, 0.215), "steel_dark", axis="x")
    guard = cyl("guard_upper", 0.14, 0.035, (-0.004, 0.02, 0.235), "paint_teal", axis="x", bevel=0.004)
    cut(guard, (0.1, 0.4, 0.2), (-0.004, 0.02, 0.125))
    cyl("motor", 0.058, 0.17, (0.11, 0.03, 0.235), "paint_teal", axis="x", bevel=0.008)
    cyl("motor_cap", 0.05, 0.03, (0.205, 0.03, 0.235), "plastic_dark", axis="x", bevel=0.006)
    box("head_arm", (0.05, 0.26, 0.06), (0.0, 0.15, 0.27), "cast_iron", 0.008, rot=(18, 0, 0))
    box("handle_stem", (0.035, 0.04, 0.16), (0.03, -0.07, 0.36), "plastic_dark", 0.008, rot=(-25, 0, 0))
    box("handle_grip", (0.13, 0.04, 0.045), (0.03, -0.11, 0.44), "plastic_dark", 0.014)
    box("trigger", (0.04, 0.012, 0.02), (0.03, -0.11, 0.415), "paint_red", 0.003)
    cyl("dust_port", 0.022, 0.09, (-0.03, 0.17, 0.33), "plastic_dark", axis="y", rot=(60, 0, 0))


def chop_saw():
    """Abrasive cut-off saw for steel, 14 in disc. About 0.50 wide, 0.30 deep... 0.55 x 0.34 x 0.42."""
    box("base", (0.50, 0.30, 0.03), (0, 0, 0.03), "steel_dark", 0.004)
    for x in (-0.2, 0.2):
        for y in (-0.12, 0.12):
            cyl("foot", 0.018, 0.015, (x, y, 0.0075), "rubber")
    box("vise_fixed", (0.16, 0.02, 0.07), (-0.08, 0.02, 0.08), "cast_iron", 0.003, rot=(0, 0, 0))
    box("vise_moving", (0.12, 0.02, 0.06), (-0.08, -0.07, 0.075), "cast_iron", 0.003)
    cyl("vise_screw", 0.009, 0.16, (-0.08, -0.15, 0.07), "steel", axis="y")
    cyl("vise_handle", 0.007, 0.09, (-0.08, -0.235, 0.07), "steel", axis="x")
    box("pivot", (0.10, 0.06, 0.12), (0.03, 0.13, 0.105), "cast_iron", 0.006)
    cyl("disc", 0.178, 0.003, (0.0, -0.02, 0.235), "abrasive", axis="x", bevel=0.0, verts=64)
    cyl("flange", 0.035, 0.012, (0.0, -0.02, 0.235), "steel", axis="x")
    guard = cyl("guard", 0.19, 0.05, (0.0, -0.02, 0.24), "paint_yellow", axis="x", bevel=0.005)
    cut(guard, (0.1, 0.5, 0.3), (0.0, -0.02, 0.07))
    cyl("motor", 0.07, 0.16, (0.12, 0.0, 0.25), "paint_yellow", axis="x", bevel=0.01)
    cyl("motor_cap", 0.06, 0.03, (0.215, 0.0, 0.25), "plastic_dark", axis="x", bevel=0.006)
    box("arm", (0.05, 0.22, 0.05), (0.03, 0.08, 0.2), "cast_iron", 0.008, rot=(25, 0, 0))
    box("handle", (0.035, 0.16, 0.04), (0.08, -0.14, 0.41), "plastic_dark", 0.012, rot=(-15, 0, 0))
    box("handle_post", (0.03, 0.035, 0.1), (0.08, -0.08, 0.36), "plastic_dark", 0.006)


def table_saw():
    """Cabinet table saw with extension wing and rip fence. About 1.35 wide, 0.95 deep, 0.90 to the table."""
    box("cabinet", (0.50, 0.50, 0.70), (-0.2, 0, 0.42), "paint_teal", 0.008)
    box("plinth", (0.52, 0.52, 0.07), (-0.2, 0, 0.035), "paint_black", 0.005)
    box("top", (0.70, 0.69, 0.045), (-0.2, 0, 0.7925), "cast_iron", 0.003)
    box("wing", (0.62, 0.69, 0.035), (0.46, 0, 0.7975), "paint_cream", 0.003)
    for x in (0.62, 0.74):
        for y in (-0.3, 0.3):
            box("wing_leg", (0.035, 0.035, 0.78), (x, y, 0.39), "paint_black", 0.004)
    box("insert", (0.09, 0.36, 0.004), (-0.2, 0, 0.815), "paint_red", 0.001)
    cyl("blade", 0.127, 0.003, (-0.2, 0.0, 0.775), "blade", axis="x", bevel=0.0, verts=64)
    box("riving_knife", (0.0025, 0.07, 0.11), (-0.2, 0.15, 0.865), "steel", 0.0)
    for x in (-0.35, -0.05):
        box("mitre_slot", (0.019, 0.69, 0.003), (x, 0, 0.8145), "steel_dark", 0.0)
    box("front_rail", (1.36, 0.05, 0.05), (0.09, -0.37, 0.775), "aluminium", 0.004)
    box("rear_rail", (1.36, 0.03, 0.04), (0.09, 0.36, 0.78), "aluminium", 0.003)
    box("fence", (0.065, 0.74, 0.07), (0.22, 0.0, 0.85), "aluminium", 0.004)
    box("fence_head", (0.14, 0.07, 0.06), (0.22, -0.37, 0.83), "paint_black", 0.006)
    cyl("fence_lever", 0.012, 0.11, (0.22, -0.44, 0.845), "paint_red", axis="y")
    cyl("wheel_height", 0.085, 0.018, (-0.2, -0.265, 0.47), "paint_black", axis="y", bevel=0.004)
    cyl("wheel_height_hub", 0.014, 0.05, (-0.2, -0.255, 0.47), "steel", axis="y")
    cyl("wheel_tilt", 0.075, 0.018, (-0.46, 0.0, 0.5), "paint_black", axis="x", bevel=0.004)
    box("switch", (0.09, 0.05, 0.13), (-0.42, -0.37, 0.69), "paint_black", 0.006)
    box("switch_on", (0.03, 0.01, 0.03), (-0.42, -0.4, 0.715), "paint_teal", 0.003)
    box("switch_stop", (0.07, 0.014, 0.06), (-0.42, -0.4, 0.665), "paint_red", 0.006)
    cyl("dust_port", 0.05, 0.06, (-0.2, 0.27, 0.2), "plastic_dark", axis="y")
    # Mitre gauge parked in the left slot.
    box("gauge_bar", (0.018, 0.40, 0.008), (-0.35, -0.12, 0.819), "steel", 0.001)
    box("gauge_head", (0.22, 0.02, 0.06), (-0.35, -0.25, 0.85), "cast_iron", 0.003)
    cyl("gauge_knob", 0.016, 0.05, (-0.35, -0.29, 0.86), "plastic_dark", axis="z")


def foam_cutter():
    """Hot-wire foam cutter (bench top): a bow frame holding a taut wire through a slotted table, with a block of
    foam part-way through the cut. About 0.90 wide, 0.66 deep, 0.74 high."""
    box("bed", (0.90, 0.60, 0.04), (0, 0, 0.02), "mdf", 0.003)
    box("bed_top", (0.88, 0.58, 0.004), (0, 0, 0.042), "paint_cream", 0.001)
    box("slot", (0.012, 0.30, 0.001), (0.0, -0.05, 0.0446), "paint_black", 0.0)
    for i in range(1, 8):
        box("grid", (0.002, 0.58, 0.0006), (-0.44 + i * 0.11, 0, 0.0445), "paint_grey", 0.0)
    box("fence", (0.86, 0.03, 0.05), (0, 0.15, 0.069), "aluminium", 0.003)
    for x in (-0.3, 0.3):
        cyl("fence_knob", 0.015, 0.03, (x, 0.15, 0.108), "plastic_dark")
    # The bow: a C-shaped tube frame, back post, top arm reaching over the table, and a short drop to the wire.
    box("bow_post", (0.045, 0.045, 0.70), (0.0, 0.305, 0.39), "paint_red", 0.006)
    box("bow_arm", (0.045, 0.40, 0.045), (0.0, 0.125, 0.7175), "paint_red", 0.006)
    box("bow_foot", (0.20, 0.07, 0.03), (0.0, 0.305, 0.055), "paint_red", 0.005)
    cyl("tensioner", 0.016, 0.06, (0.0, -0.05, 0.705), "aluminium")
    cyl("tension_knob", 0.024, 0.02, (0.0, -0.05, 0.75), "plastic_dark", bevel=0.004)
    cyl("wire", 0.003, 0.64, (0.0, -0.05, 0.36), "hot_wire", bevel=0.0, verts=10)
    cyl("wire_bottom", 0.012, 0.012, (0.0, -0.05, 0.048), "aluminium")
    # Foam block being cut: two pieces with the kerf between them.
    box("foam_left", (0.30, 0.22, 0.20), (-0.158, -0.05, 0.144), "foam", 0.006)
    box("foam_right", (0.20, 0.22, 0.20), (0.108, -0.05, 0.144), "foam", 0.006)
    box("psu", (0.16, 0.11, 0.08), (0.34, 0.24, 0.084), "paint_grey", 0.006)
    cyl("psu_dial", 0.02, 0.016, (0.34, 0.185, 0.09), "plastic_dark", axis="y")
    box("psu_light", (0.014, 0.004, 0.014), (0.39, 0.185, 0.105), "paint_red", 0.001)
    cyl("psu_cable", 0.004, 0.22, (0.17, 0.28, 0.07), "rubber", axis="x", verts=10)
    box("scale", (0.80, 0.02, 0.002), (0, -0.27, 0.045), "aluminium", 0.0)


def sewing_machine():
    """Flat-bed sewing machine. About 0.44 wide, 0.19 deep, 0.31 high."""
    box("bed", (0.44, 0.18, 0.035), (0, 0, 0.0175), "paint_cream", 0.006)
    box("pillar", (0.085, 0.13, 0.20), (0.165, 0, 0.135), "paint_cream", 0.012)
    box("arm", (0.36, 0.105, 0.085), (0.02, 0, 0.255), "paint_cream", 0.02)
    box("head", (0.075, 0.115, 0.15), (-0.165, 0, 0.215), "paint_cream", 0.014)
    box("face_plate", (0.004, 0.09, 0.12), (-0.205, 0, 0.215), "aluminium", 0.002)
    cyl("needle_bar", 0.004, 0.07, (-0.165, -0.01, 0.115), "steel", bevel=0.0, verts=12)
    cyl("needle", 0.001, 0.04, (-0.165, -0.01, 0.06), "steel", bevel=0.0, verts=8)
    box("presser_foot", (0.014, 0.03, 0.006), (-0.165, -0.012, 0.041), "steel", 0.001)
    cyl("presser_bar", 0.003, 0.08, (-0.165, 0.008, 0.085), "steel", bevel=0.0, verts=12)
    box("needle_plate", (0.07, 0.10, 0.003), (-0.165, 0, 0.0365), "aluminium", 0.001)
    cyl("hand_wheel", 0.052, 0.022, (0.222, 0, 0.245), "steel_dark", axis="x", bevel=0.005)
    cyl("hand_wheel_hub", 0.02, 0.03, (0.23, 0, 0.245), "aluminium", axis="x")
    cyl("spool_pin", 0.003, 0.06, (0.08, 0.02, 0.325), "steel", bevel=0.0, verts=12)
    cyl("spool", 0.017, 0.04, (0.08, 0.02, 0.318), "thread", bevel=0.003)
    cyl("tension_dial", 0.016, 0.014, (-0.09, -0.056, 0.265), "plastic_dark", axis="y")
    cyl("stitch_dial", 0.022, 0.014, (0.165, -0.068, 0.17), "plastic_dark", axis="y")
    cyl("thread_guide", 0.004, 0.012, (-0.06, 0.0, 0.3), "steel", bevel=0.0, verts=12)
    cyl("motor", 0.03, 0.08, (0.165, 0.09, 0.09), "plastic_dark", axis="x", bevel=0.006)


def weld_table():
    """Welding table: 16 mm steel top with a hole grid, tube legs. 1.00 wide, 1.60 long, 0.90 high."""
    box("top", (1.0, 1.6, 0.016), (0, 0, 0.892), "steel", 0.002)
    for x in (-0.44, 0.44):
        for y in (-0.74, 0.74):
            box("leg", (0.06, 0.06, 0.884), (x, y, 0.442), "steel_dark", 0.004)
            cyl("leveller", 0.03, 0.012, (x, y, 0.006), "steel", bevel=0.001)
    for y in (-0.74, 0.74):
        box("stretcher_x", (0.82, 0.04, 0.04), (0, y, 0.22), "steel_dark", 0.003)
    for x in (-0.44, 0.44):
        box("stretcher_y", (0.04, 1.42, 0.04), (x, 0, 0.22), "steel_dark", 0.003)
        box("apron_y", (0.04, 1.42, 0.06), (x, 0, 0.854), "steel_dark", 0.003)
    box("shelf", (0.84, 1.44, 0.004), (0, 0, 0.242), "steel_dark", 0.0)
    # The fixture holes read as dark discs sitting a hair above the plate.
    for i in range(9):
        for j in range(15):
            cyl("hole", 0.013, 0.0006, (-0.4 + i * 0.1, -0.7 + j * 0.1, 0.9003), "paint_black", bevel=0.0, verts=12)
    # Ground clamp, a square and a chipping hammer left on the table.
    box("square_a", (0.30, 0.04, 0.004), (0.2, -0.45, 0.902), "blade", 0.0)
    box("square_b", (0.04, 0.20, 0.004), (0.07, -0.37, 0.902), "blade", 0.0)
    box("clamp_jaw", (0.035, 0.11, 0.02), (-0.3, 0.55, 0.91), "paint_red", 0.004, rot=(0, 0, 25))
    cyl("clamp_cable", 0.006, 0.5, (-0.4, 0.62, 0.906), "rubber", axis="x", rot=(0, 90, 20), verts=12)
    box("hammer_head", (0.02, 0.12, 0.02), (0.25, 0.3, 0.91), "steel_dark", 0.003, rot=(0, 0, 40))
    cyl("hammer_handle", 0.008, 0.24, (0.33, 0.21, 0.91), "steel", axis="x", rot=(0, 90, -50), verts=16)
    # A work piece in progress: two tubes tacked at a right angle.
    box("work_a", (0.5, 0.025, 0.025), (-0.05, -0.1, 0.9125), "steel_dark", 0.002)
    box("work_b", (0.025, 0.4, 0.025), (-0.2875, 0.1125, 0.9125), "steel_dark", 0.002)


def finish_booth():
    """Open-front spray booth: three galvanised walls, a roof with a filter bank and a light, a turntable stand.
    1.80 wide, 1.50 deep, 2.20 high."""
    w, d, h, t = 1.8, 1.5, 2.2, 0.03
    box("back", (w, t, h), (0, d / 2 - t / 2, h / 2), "galvanised", 0.002)
    for x in (-1, 1):
        box("side", (t, d, h), (x * (w / 2 - t / 2), 0, h / 2), "galvanised", 0.002)
        box("post", (0.05, 0.05, h), (x * (w / 2 - 0.025), -d / 2 + 0.025, h / 2), "paint_grey", 0.004)
    box("roof", (w, d, t), (0, 0, h - t / 2), "galvanised", 0.002)
    box("header", (w, 0.05, 0.16), (0, -d / 2 + 0.025, h - 0.08), "paint_grey", 0.004)
    # Filter bank across the back wall, in a frame.
    box("filter_frame", (w - 0.2, 0.05, 1.25), (0, d / 2 - t - 0.025, 1.25), "paint_grey", 0.004)
    for i in range(3):
        box("filter", (0.48, 0.03, 1.15), (-0.52 + i * 0.52, d / 2 - t - 0.06, 1.25), "filter", 0.006)
    box("light", (1.2, 0.12, 0.04), (0, -0.1, h - t - 0.02), "lamp", 0.004)
    box("light_case", (1.26, 0.16, 0.03), (0, -0.1, h - t - 0.005), "paint_grey", 0.003)
    cyl("duct", 0.15, 0.3, (0.4, 0.3, h + 0.15), "galvanised", bevel=0.003)
    # Turntable stand.
    cyl("stand_base", 0.22, 0.02, (0, 0.05, 0.01), "steel_dark")
    cyl("stand_post", 0.025, 0.66, (0, 0.05, 0.35), "steel")
    cyl("stand_top", 0.3, 0.018, (0, 0.05, 0.689), "mdf", bevel=0.003)
    # Spray gun hanging on the left wall.
    cyl("gun_cup", 0.045, 0.09, (-0.82, -0.3, 1.36), "aluminium", bevel=0.006)
    box("gun_body", (0.035, 0.16, 0.04), (-0.82, -0.3, 1.29), "steel", 0.006)
    box("gun_grip", (0.03, 0.04, 0.12), (-0.82, -0.25, 1.22), "steel", 0.008, rot=(15, 0, 0))
    cyl("gun_nozzle", 0.012, 0.03, (-0.82, -0.395, 1.29), "steel_dark", axis="y")
    box("gun_hook", (0.05, 0.015, 0.015), (-0.855, -0.3, 1.42), "paint_grey", 0.002)


def bar_clamps():
    """Five bar clamps on a wall rack. 1.00 wide, 0.12 deep, 0.95 high; hangs with its top at the origin."""
    box("rack", (1.0, 0.02, 0.09), (0, 0.05, -0.045), "wood", 0.004)
    box("rack_lip", (1.0, 0.07, 0.02), (0, 0.005, -0.08), "wood", 0.004)
    for i in range(5):
        x = -0.4 + i * 0.2
        length = 0.9 - (i % 3) * 0.15
        box("bar", (0.03, 0.008, length), (x, -0.02, -0.08 - length / 2 + 0.03), "steel", 0.001)
        box("jaw_fixed", (0.035, 0.09, 0.04), (x, -0.055, -0.07), "paint_red", 0.006)
        box("jaw_slide", (0.035, 0.08, 0.045), (x, -0.05, -0.08 - length * 0.55), "paint_red", 0.006)
        cyl("screw", 0.006, 0.12, (x, -0.085, -0.08 - length * 0.55 - 0.07), "steel", bevel=0.0, verts=12)
        cyl("handle", 0.014, 0.09, (x, -0.085, -0.08 - length * 0.55 - 0.17), "wood", bevel=0.004, verts=20)


def figure():
    """Scale figure, 1.80 m: a jointed artist's manikin standing at ease."""
    m, j = "figure", "figure_joint"
    ball("head", 0.105, (0, 0, 1.6866), m, scale=(0.9, 1.0, 1.08))
    limb("neck", (0, 0, 1.50), (0, 0, 1.60), 0.05, 0.045, m)
    ball("chest", 0.2, (0, 0, 1.30), m, scale=(0.95, 0.6, 1.0))
    ball("belly", 0.16, (0, 0, 1.08), m, scale=(0.95, 0.62, 0.9))
    ball("pelvis", 0.18, (0, 0, 0.93), m, scale=(0.95, 0.62, 0.75))
    for s in (-1, 1):
        ball("shoulder", 0.062, (s * 0.215, 0, 1.43), j)
        limb("upper_arm", (s * 0.225, 0, 1.42), (s * 0.255, 0.01, 1.14), 0.05, 0.042, m)
        ball("elbow", 0.045, (s * 0.257, 0.01, 1.125), j)
        limb("forearm", (s * 0.258, 0.01, 1.11), (s * 0.265, -0.03, 0.86), 0.042, 0.032, m)
        ball("wrist", 0.032, (s * 0.265, -0.032, 0.85), j)
        ball("hand", 0.05, (s * 0.265, -0.04, 0.775), m, scale=(0.45, 0.8, 1.25))
        ball("hip", 0.075, (s * 0.1, 0, 0.9), j)
        limb("thigh", (s * 0.1, 0, 0.88), (s * 0.105, 0, 0.52), 0.078, 0.055, m)
        ball("knee", 0.056, (s * 0.105, 0, 0.5), j)
        limb("shin", (s * 0.105, 0, 0.48), (s * 0.105, 0.005, 0.1), 0.055, 0.038, m)
        ball("ankle", 0.04, (s * 0.105, 0.005, 0.085), j)
        ball("foot", 0.06, (s * 0.105, -0.06, 0.035), m, scale=(0.75, 2.0, 0.58))


MODELS = {
    "mitre_saw": mitre_saw,
    "chop_saw": chop_saw,
    "table_saw": table_saw,
    "foam_cutter": foam_cutter,
    "sewing_machine": sewing_machine,
    "weld_table": weld_table,
    "finish_booth": finish_booth,
    "bar_clamps": bar_clamps,
    "figure": figure,
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export(model_id, out_dir):
    for o in bpy.data.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects[0]
    bpy.ops.object.convert(target="MESH")  # applies the bevels
    for o in bpy.data.objects:
        o.select_set(True)
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = model_id
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    folder = os.path.join(out_dir, model_id)
    os.makedirs(folder, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, model_id + ".glb"), export_format="GLB",
                              use_selection=True, export_apply=True, export_yup=True)
    return {"size_m": [round(hi[i] - lo[i], 4) for i in range(3)], "min_m": [round(v, 4) for v in lo],
            "triangles": tris}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only, out_dir = [], OUT
    i = 0
    while i < len(argv):
        if argv[i] == "--only":
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                only.append(argv[i])
                i += 1
            continue
        if argv[i] == "--out":
            out_dir = argv[i + 1]
            i += 1
        i += 1
    sizes_path = os.path.join(out_dir, "sizes.json")
    sizes = json.load(open(sizes_path)) if os.path.exists(sizes_path) else {}
    for model_id, build in MODELS.items():
        if only and model_id not in only:
            continue
        reset()
        build()
        sizes[model_id] = export(model_id, out_dir)
        print("BUILT", model_id, sizes[model_id])
    os.makedirs(out_dir, exist_ok=True)
    with open(sizes_path, "w") as f:
        json.dump(sizes, f, indent=1, sort_keys=True)
        f.write("\n")


main()
