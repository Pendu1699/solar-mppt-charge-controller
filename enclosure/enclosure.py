"""
Parametric 3D-printable enclosure for the Solar MPPT Charge Controller.

Builds two support-free parts in Blender (1 Blender unit = 1 mm):
  base  - tub with PCB standoffs, ESP32 DevKit cradle, two PG7 cable-gland
          holes, a USB port for the laptop cable, side vents, mounting ears
  lid   - screw-down lid with a locating skirt

Run headless to (re)generate the STL files:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        -P enclosure/enclosure.py

Every dimension lives in the PARAMETERS block below. The PCB numbers come
straight from hardware/kicad (board outline and the four M3 holes).
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

# --------------------------------------------------------------------------
# PARAMETERS (mm)
# --------------------------------------------------------------------------
WALL = 2.4            # side walls: 6 perimeters at 0.4 mm
FLOOR = 2.4           # base floor
LID_T = 3.0           # lid plate
CORNER_R = 5.0        # outer corner radius

# PCB (from the KiCad board outline)
PCB_W, PCB_D, PCB_T = 105.69, 72.03, 1.6
PCB_HOLES = [(3.02, 3.03), (102.66, 3.03), (3.02, 69.0), (102.66, 69.0)]
PCB_OFFSET = (4.0, 5.0)        # PCB corner inside the cavity
STANDOFF_H = 6.0               # clearance under the board for THT leads
STANDOFF_R = 3.25
PILOT_R = 1.25                 # 2.5 mm: self-tapping M3. Use 2.0 for M3 heat-set inserts (4.0 mm hole)

# ESP32 DevKit (30-pin, ~51.5 x 28.3 mm) cradle beside the PCB
DEVKIT_W, DEVKIT_L = 28.6, 51.8   # pocket incl. 0.3 mm clearance
DEVKIT_X = 131.0                  # pocket centre (cavity coords)
DEVKIT_Y0 = 2.0                   # USB end towards the front wall
DEVKIT_LEDGE = 24.0               # PCB rests here: 2.5 spacer + 14 mm Dupont housings + wire bend below it
DEVKIT_RIM = 2.5

# Cavity
INNER_W, INNER_D, INNER_H = 152.0, 82.0, 38.0
INNER_R = CORNER_R - WALL

# Openings (cavity coords; z measured from the floor top)
GLAND_R = 6.3                       # PG7 cable gland: 12.5 mm hole (M12)
SOLAR_GLAND = ("left", 64.0, 24.0)  # (wall, position along wall, z)
LOAD_GLAND = ("front", 99.0, 24.0)
USB_CUT = ("front", DEVKIT_X, DEVKIT_LEDGE + 3.2, 12.0, 8.0)  # (wall, u, z, w, h)
VENTS = ("back", 25.0, 5, 5.0, 2.5, 20.0, 12.0)   # (wall, u0, n, pitch, w, z0, h) over the LM2596

# Lid
LID_CLEAR = 0.3       # skirt-to-wall clearance per side
SKIRT_T, SKIRT_H = 1.6, 4.0
BOSS_R, BOSS_INSET = 4.5, 4.0   # boss overlaps the walls by 0.5 mm (tangent = non-manifold)
SCREW_CLEAR_R, CBORE_R, CBORE_D = 1.7, 3.1, 1.8

# Mounting ears
EAR_LEN, EAR_W, EAR_T, EAR_SLOT_R = 10.0, 24.0, 4.0, 2.25

LABEL = "SOLAR MPPT  REV B"
LABEL_SIZE, LABEL_DEPTH = 6.0, 0.6

OUTER_W, OUTER_D = INNER_W + 2 * WALL, INNER_D + 2 * WALL
BASE_H = FLOOR + INNER_H
# cavity origin in world space: outer box sits on z=0 with its corner at (0,0)
CX, CY, CZ = WALL, WALL, FLOOR


# --------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------
def rrect(w, d, r, x0=0.0, y0=0.0, seg=12):
    """CCW rounded rectangle polygon with its lower-left corner at (x0, y0)."""
    r = max(0.01, min(r, w / 2 - 0.01, d / 2 - 0.01))
    pts = []
    for cx, cy, a0 in ((x0 + w - r, y0 + r, -90), (x0 + w - r, y0 + d - r, 0),
                       (x0 + r, y0 + d - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def circle(r, cx=0.0, cy=0.0, seg=48):
    return [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]


def teardrop(r, seg=40):
    """Support-free horizontal hole: circle with a 45-degree roof (apex up)."""
    pts = []
    for i in range(seg + 1):          # 45 deg -> -225 deg, the long way round the bottom
        a = math.radians(45 - 270 * i / seg)
        pts.append((r * math.cos(a), r * math.sin(a)))
    pts.append((0.0, r * math.sqrt(2)))
    return pts


def mesh_from_polygon(name, pts, origin, u, v, n, depth):
    """Extrude a 2D polygon (in the u/v plane at origin) along n by depth."""
    origin, u, v, n = Vector(origin), Vector(u), Vector(v), Vector(n)
    bm = bmesh.new()
    bot = [bm.verts.new(origin + u * p[0] + v * p[1]) for p in pts]
    top = [bm.verts.new(origin + u * p[0] + v * p[1] + n * depth) for p in pts]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    k = len(pts)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def prism(name, pts, z0, z1):
    return mesh_from_polygon(name, pts, (0, 0, z0), (1, 0, 0), (0, 1, 0), (0, 0, 1), z1 - z0)


def boolean(target, tool, op, solver="MANIFOLD"):
    m = target.modifiers.new("b", "BOOLEAN")
    m.operation, m.object, m.solver = op, tool, solver
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def wall_frame(wall):
    """origin, u (along wall), v (up), n (outward normal) for an outer wall face, cavity coords for u."""
    if wall == "front":
        return (CX, 0.0, CZ), (1, 0, 0), (0, 0, 1), (0, -1, 0)
    if wall == "back":
        return (CX, OUTER_D, CZ), (1, 0, 0), (0, 0, 1), (0, 1, 0)
    if wall == "left":
        return (0.0, CY, CZ), (0, 1, 0), (0, 0, 1), (-1, 0, 0)
    if wall == "right":
        return (OUTER_W, CY, CZ), (0, 1, 0), (0, 0, 1), (1, 0, 0)
    raise ValueError(wall)


def wall_cut(name, wall, pts):
    """Cutter through a wall; pts are (u, z) in cavity coords."""
    o, u, v, n = wall_frame(wall)
    o = Vector(o) + Vector(n) * 1.0          # start 1 mm outside, go 2 walls deep
    return mesh_from_polygon(name, pts, o, u, v, -Vector(n), WALL + 2.0)


# --------------------------------------------------------------------------
# parts
# --------------------------------------------------------------------------
def boss_xy():
    i = BOSS_INSET
    return [(CX + i, CY + i), (CX + INNER_W - i, CY + i), (CX + i, CY + INNER_D - i), (CX + INNER_W - i, CY + INNER_D - i)]


def build_base():
    base = prism("base", rrect(OUTER_W, OUTER_D, CORNER_R), 0, BASE_H)
    boolean(base, prism("cavity", rrect(INNER_W, INNER_D, INNER_R, CX, CY), FLOOR, BASE_H + 1), "DIFFERENCE")

    # lid screw bosses in the corners
    for k, (x, y) in enumerate(boss_xy()):
        boolean(base, prism(f"boss{k}", circle(BOSS_R, x, y), FLOOR - 0.01, BASE_H), "UNION")
        boolean(base, prism(f"bosspilot{k}", circle(PILOT_R, x, y, 24), BASE_H - 12, BASE_H + 1), "DIFFERENCE")

    # PCB standoffs
    px, py = CX + PCB_OFFSET[0], CY + PCB_OFFSET[1]
    for k, (hx, hy) in enumerate(PCB_HOLES):
        x, y = px + hx, py + hy
        boolean(base, prism(f"so{k}", circle(STANDOFF_R, x, y), FLOOR - 0.01, FLOOR + STANDOFF_H), "UNION")
        boolean(base, prism(f"sop{k}", circle(PILOT_R, x, y, 24), FLOOR - 1.2, FLOOR + STANDOFF_H + 1), "DIFFERENCE")

    # ESP32 DevKit cradle: two end blocks with a ledge + rim, open sides for jumper wires
    x0 = CX + DEVKIT_X - DEVKIT_W / 2
    y0 = CY + DEVKIT_Y0
    cw, cl = DEVKIT_W + 2 * DEVKIT_RIM, DEVKIT_L + 2 * DEVKIT_RIM
    top = FLOOR + DEVKIT_LEDGE + 3.0
    cradle = prism("cradle", rrect(cw, cl, 1.5, x0 - DEVKIT_RIM, y0 - DEVKIT_RIM), FLOOR - 0.01, top)
    boolean(cradle, prism("pocket", rrect(DEVKIT_W, DEVKIT_L, 0.8, x0, y0), FLOOR + DEVKIT_LEDGE, top + 1), "DIFFERENCE")
    end = 7.0  # ledge depth under each end of the DevKit
    boolean(cradle, prism("wires", [(x0 - DEVKIT_RIM - 1, y0 + end), (x0 + DEVKIT_W + DEVKIT_RIM + 1, y0 + end),
                                     (x0 + DEVKIT_W + DEVKIT_RIM + 1, y0 + DEVKIT_L - end), (x0 - DEVKIT_RIM - 1, y0 + DEVKIT_L - end)],
                                     FLOOR, top + 1), "DIFFERENCE")
    boolean(base, cradle, "UNION")

    # cable glands (teardrop holes print without supports)
    for nm, (wall, u, z) in (("solar", SOLAR_GLAND), ("load", LOAD_GLAND)):
        boolean(base, wall_cut(f"gland_{nm}", wall, [(u + p[0], z + p[1]) for p in teardrop(GLAND_R)]), "DIFFERENCE")

    # USB port for the laptop cable
    wall, u, z, w, h = USB_CUT
    boolean(base, wall_cut("usb", wall, rrect(w, h, 2.0, u - w / 2, z - h / 2)), "DIFFERENCE")

    # convection vents above the LM2596
    wall, u0, n, pitch, w, z0, h = VENTS
    for i in range(n):
        u = u0 + i * pitch
        boolean(base, wall_cut(f"vent{i}", wall, rrect(w, h, w / 2 - 0.01, u, z0)), "DIFFERENCE")

    # mounting ears on both short sides
    for k, side in enumerate((-1, 1)):
        x = -EAR_LEN if side < 0 else OUTER_W - 2.0
        ear = prism(f"ear{k}", rrect(EAR_LEN + 2.0, EAR_W, 3.0, x, OUTER_D / 2 - EAR_W / 2), 0, EAR_T)
        sx = x + (EAR_LEN / 2 if side < 0 else EAR_LEN / 2 + 2.0)
        boolean(ear, prism(f"slot{k}", rrect(2 * EAR_SLOT_R, 2 * EAR_SLOT_R + 4, EAR_SLOT_R - 0.01,
                                              sx - EAR_SLOT_R, OUTER_D / 2 - EAR_SLOT_R - 2), -1, EAR_T + 1), "DIFFERENCE")
        boolean(base, ear, "UNION")

    # debossed label on the right wall
    bpy.ops.object.text_add()
    txt = bpy.context.object
    txt.data.body = LABEL
    txt.data.size = LABEL_SIZE
    txt.data.align_x, txt.data.align_y = "CENTER", "CENTER"
    txt.data.extrude = LABEL_DEPTH + 0.5
    bpy.ops.object.convert(target="MESH")
    txt.rotation_euler = (math.radians(90), 0, math.radians(90))
    txt.location = (OUTER_W - LABEL_DEPTH + 0.0, OUTER_D / 2, BASE_H * 0.62)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    boolean(base, txt, "DIFFERENCE", solver="EXACT")
    return base


def build_lid():
    z = BASE_H
    lid = prism("lid", rrect(OUTER_W, OUTER_D, CORNER_R), z, z + LID_T)
    # locating skirt that drops inside the walls, notched around the corner bosses
    ow, od = INNER_W - 2 * LID_CLEAR, INNER_D - 2 * LID_CLEAR
    skirt = prism("skirt", rrect(ow, od, INNER_R, CX + LID_CLEAR, CY + LID_CLEAR), z - SKIRT_H, z + 0.01)
    boolean(skirt, prism("skirt_in", rrect(ow - 2 * SKIRT_T, od - 2 * SKIRT_T, max(0.5, INNER_R - SKIRT_T),
                                            CX + LID_CLEAR + SKIRT_T, CY + LID_CLEAR + SKIRT_T), z - SKIRT_H - 1, z + 1), "DIFFERENCE")
    notch = 2 * (BOSS_INSET + BOSS_R) - 1.0
    for k, (x, y) in enumerate(boss_xy()):
        boolean(skirt, prism(f"notch{k}", circle(BOSS_R + 1.5, x, y), z - SKIRT_H - 1, z + 1), "DIFFERENCE")
    boolean(lid, skirt, "UNION")
    for k, (x, y) in enumerate(boss_xy()):
        boolean(lid, prism(f"hole{k}", circle(SCREW_CLEAR_R, x, y, 24), z - 1, z + LID_T + 1), "DIFFERENCE")
        boolean(lid, prism(f"cb{k}", circle(CBORE_R, x, y, 32), z + LID_T - CBORE_D, z + LID_T + 1), "DIFFERENCE")
    return lid


def check(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    vol = bm.calc_volume()
    bm.free()
    d = ob.dimensions
    return nonman, vol, (round(d.x, 1), round(d.y, 1), round(d.z, 1))


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return build_base(), build_lid()


def export_stl(ob, path, flip=False):
    """Export one part in its print orientation (lid flipped top-down)."""
    dup = ob.copy()
    dup.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    if flip:
        dup.rotation_euler = (math.pi, 0, 0)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.ops.object.transform_apply(rotation=True)
        zmin = min((dup.matrix_world @ v.co).z for v in dup.data.vertices)
        dup.location.z -= zmin
        bpy.ops.object.transform_apply(location=True)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, ascii_format=False)
    bpy.data.objects.remove(dup, do_unlink=True)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "stl")
    os.makedirs(out, exist_ok=True)
    base, lid = build()
    for ob, flip in ((base, False), (lid, True)):
        nonman, vol, dims = check(ob)
        print(f"[enclosure] {ob.name}: {dims} mm, non-manifold edges={nonman}, solid volume={vol / 1000:.1f} cm3")
        export_stl(ob, os.path.join(out, f"enclosure-{ob.name}.stl"), flip)
    print("[enclosure] wrote", out)
