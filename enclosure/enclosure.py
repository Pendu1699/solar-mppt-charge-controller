"""
Parametric 3D-printable enclosure for the Solar MPPT Charge Controller.

Builds two support-free parts in Blender (1 Blender unit = 1 mm):
  base  - tub with PCB standoffs, two PG7 cable-gland holes lined up with the
          J1/J2 screw terminals, a USB port in line with the plugged-in ESP32
          DevKit, vents above the LM2596, mounting ears
  lid   - screw-down lid with a locating skirt
  tray  - battery tray that bolts under the base and boxes in a 3S 18650 pack,
          so the battery is held on all six sides and nothing moves inside
  lid-inlay - the lid artwork as a separate body that fills its recess, for
          two-colour printing (AMS / MMU, or a filament swap)

The lid carries a stencil of a Nihang, traced from a 19th-century painting by
art/make_stencil.py, and the sun of the Sikh Empire, inside a floral border in
the style of Indo-Persian manuscript borders (art/make_motifs.py).

Run headless to (re)generate the STL files:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        -P enclosure/enclosure.py

Every dimension lives in the PARAMETERS block below. The PCB numbers come
straight from hardware/kicad (board outline and the four M3 holes).
"""

import json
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
CORNER_R = 9.0        # outer corner radius
EDGE_CH = 0.8         # chamfer on every outer horizontal edge: V-grooves where the parts meet
LID_CH = 1.2          # bigger chamfer round the top of the lid

# PCB (from the KiCad board outline)
PCB_W, PCB_D, PCB_T = 105.69, 72.03, 1.6
PCB_HOLES = [(3.02, 3.03), (102.66, 3.03), (3.02, 69.0), (102.66, 69.0)]
PCB_OFFSET = (12.0, 12.0)      # PCB corner inside the cavity: room for the wires to J1 (left) and J2 (front)
STANDOFF_H = 6.0               # clearance under the board for THT leads
STANDOFF_R = 3.25
PILOT_R = 1.25                 # 2.5 mm: self-tapping M3. Use 2.0 for M3 heat-set inserts (4.0 mm hole)

# ESP32 DevKit plugged into J3 on the board (USB end at the board's back edge).
# Positions are in board coords (mm from the PCB's front-left corner).
DEVKIT_USB_X = 84.46              # centre of the DevKit = middle of the two socket rows
SOCKET_H, SPACER_H = 8.5, 2.5     # female socket height + the DevKit's male-pin spacer
USB_Z = STANDOFF_H + PCB_T + SOCKET_H + SPACER_H + 1.6 + 1.5   # micro-USB centre above the floor

# Board coords of the screw terminals' wire entries (from the KiCad layout)
J1_Y = 58.49                      # J1 on the left edge, centre between its two pads
J2_X = 50.20                      # J2 on the front edge

# Cavity: board + 12 mm on the wiring sides, 8 mm elsewhere (clears the corner bosses)
INNER_W, INNER_D, INNER_H = 126.0, 92.0, 32.0
INNER_R = CORNER_R - WALL

# Openings (cavity coords; z measured from the floor top)
GLAND_R = 6.3                       # PG7 cable gland: 12.5 mm hole (M12)
GLAND_Z = 12.0                      # level with the terminal wire entries; inner nut clears the floor
SOLAR_GLAND = ("left", PCB_OFFSET[1] + J1_Y, GLAND_Z)   # (wall, position along wall, z)
LOAD_GLAND = ("front", PCB_OFFSET[0] + J2_X, GLAND_Z)
USB_CUT = ("back", PCB_OFFSET[0] + DEVKIT_USB_X, USB_Z, 13.0, 9.0)  # (wall, u, z, w, h): fits a moulded plug
VENTS = ("back", 35.0, 5, 5.0, 2.5, 13.0, 10.0)   # (wall, u0, n, pitch, w, z0, h) over the LM2596

# Lid
LID_CLEAR = 0.3       # skirt-to-wall clearance per side
SKIRT_T, SKIRT_H = 1.6, 4.0
BOSS_R, BOSS_INSET = 4.5, 4.0   # boss overlaps the walls by 0.5 mm (tangent = non-manifold)
SCREW_CLEAR_R, CBORE_R, CBORE_D = 1.7, 3.1, 1.8

# Battery tray under the base (set BATTERY_TRAY = False for an external battery)
BATTERY_TRAY = True
TRAY_INNER_H = 23.0            # 21 mm pack + 2 mm foam pad; the base floor closes the top
BAT_POCKET = (80.0, 64.0)      # fits a 3S 18650 pack with BMS, or a 3 x 18650 holder up to 78 x 62 mm
POCKET_T = 2.0                 # pocket wall
LEAD_NOTCH = (14.0, 10.0)      # (w, h) gap in the pocket's front wall for the battery lead
FEED_SLOT = (PCB_OFFSET[0] + J2_X, 6.0, 13.0, 7.5)   # (x, y, w, d) cavity coords: lead up into the base, passes an XT30 plug
TRAY_CBORE_D = 3.0             # screw head recess under the tray; M3 x 35 from below into the base's corner bosses
TRAY_PILOT_D = 15.0            # pilot depth up into the base's corner bosses

# Mounting ears
EAR_LEN, EAR_W, EAR_T, EAR_SLOT_R = 10.0, 24.0, 4.0, 2.25

# Lid artwork, debossed into the lid's top face
ART = True
ART_D = 0.6                     # recess depth: 3 layers at 0.2 mm
NIHANG_H = 55.0                 # stencil height
NIHANG_X = 0.695                # centre, as a fraction of the lid width
SUN_X, SUN_R = 0.318, 21.0      # Sikh Empire sun: centre (fraction of width) and outer radius
HERE = os.path.dirname(os.path.abspath(__file__))

LABEL = "SOLAR MPPT  V1.3"
LABEL_SIZE, LABEL_DEPTH = 6.0, 0.6

OUTER_W, OUTER_D = INNER_W + 2 * WALL, INNER_D + 2 * WALL
BASE_H = FLOOR + INNER_H
TRAY_H = FLOOR + TRAY_INNER_H   # the tray sits below z = 0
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


def slab(name, w, d, r, z0, z1, ch_bot=0.0, ch_top=0.0, x0=0.0, y0=0.0, seg=12):
    """Rounded-rectangle block with 45-degree chamfers on its bottom and top edges."""
    rings = []
    if ch_bot:
        rings.append((z0, ch_bot))
    rings.append((z0 + ch_bot, 0.0))
    rings.append((z1 - ch_top, 0.0))
    if ch_top:
        rings.append((z1, ch_top))
    bm = bmesh.new()
    loops = []
    for z, inset in rings:
        pts = rrect(w - 2 * inset, d - 2 * inset, r - inset, x0 + inset, y0 + inset, seg)
        loops.append([bm.verts.new((x, y, z)) for x, y in pts])
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])
    for a, b in zip(loops, loops[1:]):
        k = len(a)
        for i in range(k):
            j = (i + 1) % k
            bm.faces.new((a[i], a[j], b[j], b[i]))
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
# lid artwork (2D loops in world x/y, filled even-odd: a loop inside a loop is a hole)
# --------------------------------------------------------------------------
def load_art(name):
    with open(os.path.join(HERE, "art", name + ".json")) as f:
        return json.load(f)


def sun(cx, cy, R):
    return [[(cx + x * R, cy + y * R) for x, y in lp] for lp in load_art("sun")["loops"]]


def nihang(cx, cy, h):
    return [[(cx + x * h, cy + y * h) for x, y in lp] for lp in load_art("nihang")["loops"]]


def lid_art_loops():
    frame = load_art("frame")
    if [round(v, 1) for v in frame["lid"]] != [round(OUTER_W, 1), round(OUTER_D, 1)]:
        sys.exit("art/frame.json was drawn for a different lid size: update art/make_motifs.py and rerun it")
    loops = [[tuple(p) for p in lp] for lp in frame["loops"]]
    loops += sun(OUTER_W * SUN_X, OUTER_D / 2, SUN_R)
    loops += nihang(OUTER_W * NIHANG_X, OUTER_D / 2, NIHANG_H)
    return loops


def art_solid(name, loops, z0, z1):
    """Extrude even-odd-filled loops between z0 and z1 (via a filled 2D curve)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    for lp in loops:
        sp = cu.splines.new("POLY")
        sp.points.add(len(lp) - 1)
        for p, (x, y) in zip(sp.points, lp):
            p.co = (x, y, 0.0, 1.0)
        sp.use_cyclic_u = True
    cu.extrude = (z1 - z0) / 2
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location.z = (z0 + z1) / 2
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=True)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


# --------------------------------------------------------------------------
# parts
# --------------------------------------------------------------------------
def boss_xy():
    i = BOSS_INSET
    return [(CX + i, CY + i), (CX + INNER_W - i, CY + i), (CX + i, CY + INNER_D - i), (CX + INNER_W - i, CY + INNER_D - i)]


def add_ears(part, z0):
    """Mounting ears on both short sides, on the bottom face at z0."""
    for k, side in enumerate((-1, 1)):
        x = -EAR_LEN if side < 0 else OUTER_W - 2.0
        ear = prism(f"ear{k}", rrect(EAR_LEN + 2.0, EAR_W, 3.0, x, OUTER_D / 2 - EAR_W / 2), z0, z0 + EAR_T)
        sx = x + (EAR_LEN / 2 if side < 0 else EAR_LEN / 2 + 2.0)
        boolean(ear, prism(f"slot{k}", rrect(2 * EAR_SLOT_R, 2 * EAR_SLOT_R + 4, EAR_SLOT_R - 0.01,
                                              sx - EAR_SLOT_R, OUTER_D / 2 - EAR_SLOT_R - 2), z0 - 1, z0 + EAR_T + 1), "DIFFERENCE")
        boolean(part, ear, "UNION")


def build_base():
    base = slab("base", OUTER_W, OUTER_D, CORNER_R, 0, BASE_H, EDGE_CH, EDGE_CH)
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

    # cable glands (teardrop holes print without supports)
    for nm, (wall, u, z) in (("solar", SOLAR_GLAND), ("load", LOAD_GLAND)):
        boolean(base, wall_cut(f"gland_{nm}", wall, [(u + p[0], z + p[1]) for p in teardrop(GLAND_R)]), "DIFFERENCE")

    # USB port for the laptop cable, in line with the DevKit's micro-USB
    wall, u, z, w, h = USB_CUT
    boolean(base, wall_cut("usb", wall, rrect(w, h, 2.0, u - w / 2, z - h / 2)), "DIFFERENCE")

    # convection vents above the LM2596
    wall, u0, n, pitch, w, z0, h = VENTS
    for i in range(n):
        u = u0 + i * pitch
        boolean(base, wall_cut(f"vent{i}", wall, rrect(w, h, w / 2 - 0.01, u, z0)), "DIFFERENCE")

    if BATTERY_TRAY:
        # lead from the battery tray comes up through the floor next to J2
        x, y, w, d = FEED_SLOT
        boolean(base, prism("feed", rrect(w, d, d / 2 - 0.01, CX + x - w / 2, CY + y - d / 2), -1, FLOOR + 1), "DIFFERENCE")
        # pilots from below into the corner bosses for the tray screws
        for k, (x, y) in enumerate(boss_xy()):
            boolean(base, prism(f"traypilot{k}", circle(PILOT_R, x, y, 24), -1, TRAY_PILOT_D), "DIFFERENCE")
    else:
        add_ears(base, 0.0)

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
    lid = slab("lid", OUTER_W, OUTER_D, CORNER_R, z, z + LID_T, EDGE_CH, LID_CH)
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
    if ART:
        top = z + LID_T
        boolean(lid, art_solid("art_cut", lid_art_loops(), top - ART_D, top + 1), "DIFFERENCE")
    return lid


def build_inlay():
    """The artwork as its own body, exactly filling the lid's recess."""
    top = BASE_H + LID_T
    return art_solid("lid-inlay", lid_art_loops(), top - ART_D, top)


def build_tray():
    """Open-top tub under the base. The pocket walls run up to the base floor, so the pack is boxed in."""
    z0 = -TRAY_H
    tray = slab("tray", OUTER_W, OUTER_D, CORNER_R, z0, 0, EDGE_CH, EDGE_CH)
    boolean(tray, prism("tcav", rrect(INNER_W, INNER_D, INNER_R, CX, CY), z0 + FLOOR, 1), "DIFFERENCE")

    # battery pocket, centred
    pw, pd = BAT_POCKET
    px, py = CX + (INNER_W - pw) / 2, CY + (INNER_D - pd) / 2
    ring = prism("pocket", rrect(pw + 2 * POCKET_T, pd + 2 * POCKET_T, 2.0, px - POCKET_T, py - POCKET_T), z0 + FLOOR - 0.01, 0)
    boolean(ring, prism("pocket_in", rrect(pw, pd, 1.0, px, py), z0, 1), "DIFFERENCE")
    nw, nh = LEAD_NOTCH
    nx = CX + FEED_SLOT[0]
    boolean(ring, prism("notch", rrect(nw, 3 * POCKET_T, 0.5, nx - nw / 2, py - 2 * POCKET_T), -nh, 1), "DIFFERENCE")
    boolean(tray, ring, "UNION")

    # corner columns under the base's bosses, with screw holes from below
    for k, (x, y) in enumerate(boss_xy()):
        boolean(tray, prism(f"col{k}", circle(BOSS_R, x, y), z0 + FLOOR - 0.01, 0), "UNION")
        boolean(tray, prism(f"colh{k}", circle(SCREW_CLEAR_R, x, y, 24), z0 - 1, 1), "DIFFERENCE")
        boolean(tray, prism(f"colcb{k}", circle(CBORE_R, x, y, 32), z0 - 1, z0 + TRAY_CBORE_D), "DIFFERENCE")

    add_ears(tray, z0)
    return tray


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
    parts = [build_base(), build_lid()]
    if BATTERY_TRAY:
        parts.append(build_tray())
    if ART:
        parts.append(build_inlay())
    return parts


def export_stl(ob, path, flip=False):
    """Export one part in its print orientation. The lid and its inlay are flipped
    top-down about the lid's top face, so the two files stay registered."""
    dup = ob.copy()
    dup.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    if flip:
        dup.rotation_euler = (math.pi, 0, 0)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.ops.object.transform_apply(rotation=True)
        dup.location.z += BASE_H + LID_T
        bpy.ops.object.transform_apply(location=True)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, ascii_format=False)
    bpy.data.objects.remove(dup, do_unlink=True)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "stl")
    os.makedirs(out, exist_ok=True)
    parts = build()
    for ob in parts:
        flip = ob.name.startswith("lid")
        nonman, vol, dims = check(ob)
        print(f"[enclosure] {ob.name}: {dims} mm, non-manifold edges={nonman}, solid volume={vol / 1000:.1f} cm3")
        export_stl(ob, os.path.join(out, f"enclosure-{ob.name}.stl"), flip)
    print("[enclosure] wrote", out)
