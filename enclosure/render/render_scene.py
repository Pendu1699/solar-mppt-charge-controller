"""
Concept render of the finished build: printed enclosure with the v1.2 board
inside, a 3S 18650 pack in the battery tray underneath, a 20 W panel, and a
laptop showing live telemetry.

    Blender -b --factory-startup -P enclosure/render/render_scene.py -- \
        --shot hero|exploded|lid [--samples 128] [--res 1920x1080] [--out file.png]

Needs enclosure/render/board.glb (KiCad 3D export, made by scripts/export.sh)
and enclosure/render/dashboard.png (screenshot of dashboard.html).
1 Blender unit = 1 mm.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import enclosure as E  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {"shot": "hero", "samples": "128", "res": "1920x1080", "out": ""}
for k, v in zip(argv[::2], argv[1::2]):
    opt[k.lstrip("-")] = v
SHOT = opt["shot"]
RES = tuple(int(x) for x in opt["res"].split("x"))


# ----------------------------------------------------------------- helpers
def mat(name, color, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return m


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def assign(ob, m):
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return ob


def box(name, size, loc, m=None, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 3
    if m:
        assign(ob, m)
    return ob


def cyl(name, r, h, loc, m=None, rot=(0, 0, 0), verts=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    ob = bpy.context.object
    ob.name = name
    bpy.ops.object.shade_smooth()
    if m:
        assign(ob, m)
    return ob


def cable(name, pts, r, m, res=16):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 4
    cu.resolution_u = res
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(m)
    return ob


def rod(name, p0, p1, r, m):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    ob = cyl(name, r, d.length, (p0 + p1) / 2, m, d.to_track_quat("Z", "Y").to_euler(), verts=16)
    return ob


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


base, lid, tray, inlay = E.build()    # resets the file, so build before making materials

# ----------------------------------------------------------------- materials
M = {
    "base": mat("PETG graphite", srgb("#2a2e35"), 0.55, **{"Coat Weight": 0.08}),
    "lid": mat("PETG Nihang blue", srgb("#173182"), 0.42, **{"Coat Weight": 0.15}),
    "inlay": mat("PETG saffron", srgb("#f39200"), 0.4, **{"Coat Weight": 0.15}),
    "clear": mat("PETG clear", (0.92, 0.95, 0.97), 0.18, **{"Transmission Weight": 1.0, "IOR": 1.57}),
    "nylon": mat("Nylon black", srgb("#141518"), 0.55),
    "alu": mat("Aluminium", srgb("#c9ccd1"), 0.3, 1.0),
    "alu_dark": mat("Anodised", srgb("#3a3d42"), 0.35, 1.0),
    "cell": mat("Cell", srgb("#0d1a33"), 0.22, 0.35, **{"Coat Weight": 1.0}),
    "busbar": mat("Busbar", srgb("#d6d8dc"), 0.3, 1.0),
    "backsheet": mat("Backsheet", srgb("#f1f1ef"), 0.6),
    "batt": mat("ABS battery", srgb("#24262b"), 0.5),
    "label": mat("Label", srgb("#1f6fd1"), 0.45),
    "red": mat("Red", srgb("#c62828"), 0.45),
    "black": mat("Black", srgb("#18191c"), 0.45),
    "copper": mat("Brass", srgb("#c8a24a"), 0.3, 1.0),
    "pcb_black": mat("PCB black", srgb("#16181c"), 0.4),
    "shield": mat("Shield", srgb("#b8bcc2"), 0.4, 1.0),
    "usb": mat("USB cable", srgb("#e9e9ea"), 0.5),
    "key": mat("Keys", srgb("#1b1c1f"), 0.6),
    "wire": [mat(f"wire{i}", srgb(c), 0.45) for i, c in enumerate(["#d32f2f", "#212121", "#fbc02d", "#43a047", "#1e88e5", "#fafafa", "#8e24aa", "#fb8c00"])],
}

# ----------------------------------------------------------------- scene
assign(base, M["base"])
assign(lid, M["lid"])
assign(tray, M["base"])
assign(inlay, M["inlay"])
inlay.parent = lid
if SHOT == "exploded":
    lid.location.z += 70
    lid.location.y += 55
    lid.location.x += 35
scene = bpy.context.scene

# --- PCB (KiCad GLB, metres, absolute KiCad coords with Y flipped)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "board.glb"))
roots = [o for o in bpy.context.selected_objects if o.parent is None]
pcb = bpy.data.objects.new("PCB", None)
scene.collection.objects.link(pcb)
for r in roots:
    r.parent = pcb
pcb.scale = (1000, 1000, 1000)
PX, PY, PZ = E.CX + E.PCB_OFFSET[0], E.CY + E.PCB_OFFSET[1], E.FLOOR + E.STANDOFF_H
pcb.location = (PX - 100.336, PY + 130.025, PZ)


def kicad(xk, yk, z=0.0):
    return Vector((PX + xk - 100.336, PY + 130.025 - yk, PZ + E.PCB_T + z))


# --- stand-ins for parts whose STEP models don't come through KiCad's GLB export
#     (the LM2596 and the inductor arrive as empty nodes, the fuse has no model)
box("U1_body", (10.2, 9.0, 4.4), kicad(133.5, 89.6, 2.2), M["black"], bevel=0.3)
box("U1_tab", (10.2, 2.0, 1.3), kicad(133.5, 94.6, 0.65), M["shield"])
for k in range(5):
    box("U1_lead", (0.8, 5.0, 0.5), kicad(133.5 + (k - 2) * 1.7, 82.8, 0.6), M["shield"])
box("L1_body", (12.5, 13.5, 6.2), kicad(108.5, 88.0, 3.1), mat("Ferrite", srgb("#2b2d31"), 0.7), bevel=0.6)
box("F1_body", (4.5, 3.2, 1.6), kicad(123.5, 69.5, 0.8), mat("PTC", srgb("#c9b458"), 0.5), bevel=0.2)

# --- ESP32 DevKit plugged into the J3 sockets (USB end at the board's back edge)
DKX, DKY = 184.8, 84.225                    # KiCad centre of the DevKit body
DKZ = 8.5 + 2.5                             # socket height + the DevKit's pin spacer
box("devkit_pcb", (28.3, 51.45, 1.6), kicad(DKX, DKY, DKZ + 0.8), M["pcb_black"])
box("esp32_shield", (16.0, 18.0, 3.0), kicad(DKX, 95.5, DKZ + 3.1), M["shield"], bevel=0.3)
box("esp32_ant", (18.0, 6.0, 0.8), kicad(DKX, 106.5, DKZ + 2.0), M["pcb_black"])
box("usb_micro", (7.6, 5.6, 2.6), kicad(DKX, 60.8, DKZ + 2.9), M["shield"], bevel=0.3)
for bx in (DKX - 9.0, DKX + 9.0):
    box("button", (4, 3, 1.4), kicad(bx, 65.0, DKZ + 2.3), M["shield"])
for col in (172.1, 197.5):
    box("dk_spacer", (2.5, 15 * 2.54, 2.5), kicad(col, 81.28, DKZ - 1.25), M["black"])

# --- cable glands (PG7) and their outside geometry
def gland(wall, u, z):
    o, uu, vv, n = E.wall_frame(wall)
    n = Vector(n)
    c = Vector(o) + Vector(uu) * u + Vector((0, 0, z))
    rot = n.to_track_quat("Z", "Y").to_euler()
    g = []
    g.append(cyl("gland_nut", 8.5, 3.0, c + n * 1.5, M["nylon"], rot, verts=6))
    g.append(cyl("gland_body", 6.8, 9.0, c + n * 7.5, M["nylon"], rot))
    g.append(cyl("gland_cap", 5.6, 5.0, c + n * 14.0, M["nylon"], rot, verts=6))
    g.append(cyl("gland_inner_nut", 8.5, 3.0, c - n * (E.WALL + 1.5), M["nylon"], rot, verts=6))
    return c + n * 16.5, -n


solar_exit, _ = gland(*E.SOLAR_GLAND)
gland(*E.LOAD_GLAND)   # spare: optional 12 V load lead, or a blanking plug
o, uu, vv, n = E.wall_frame("back")
usb_port = Vector(o) + Vector(uu) * E.USB_CUT[1] + Vector((0, 0, E.USB_CUT[2]))
box("usb_plug", (11, 18, 7), usb_port + Vector((0, 3, 0)), M["usb"], bevel=1.5)

# wires inside from the glands into the J1 / J2 screw terminals
s_in = Vector(E.wall_frame("left")[0]) + Vector((E.WALL + 6, E.SOLAR_GLAND[1], E.SOLAR_GLAND[2]))
for nm, a, b, m in (("solar_in_r", s_in + Vector((0, 1.3, 0)), kicad(101.2, 69.0, 4.5), M["red"]),
                    ("solar_in_b", s_in - Vector((0, 1.3, 0)), kicad(101.2, 74.08, 4.5), M["black"]),
                    ):
    cable(nm, [a, (a + b) / 2 + Vector((0, 0, -1.5)), b], 0.9, m)

# battery lead up through the floor slot into J2
fx, fy = E.CX + E.FEED_SLOT[0], E.CY + E.FEED_SLOT[1]
for nm, dx, xk, m in (("bat_in_r", -1.3, 148.0, M["red"]), ("bat_in_b", 1.3, 153.08, M["black"])):
    a = Vector((fx + dx, fy, E.FLOOR - 1.0))
    b = kicad(xk, 129.0, 4.5)
    cable(nm, [a, a + Vector((0, 0, 4)), Vector((b.x, fy + 2, E.FLOOR + 6)), b], 0.9, m)

# everything so far sits on top of the battery tray: lift it so the tray stands on the desk
TH = E.TRAY_H
for ob in list(scene.objects):
    if ob.parent is None:
        ob.location.z += TH
solar_exit.z += TH
usb_port.z += TH

# 3S 18650 pack (blue shrink wrap, BMS end toward the lead notch) in the tray pocket
pack = bpy.data.objects.new("Pack", None)
scene.collection.objects.link(pack)
PCX, PCY = E.CX + E.INNER_W / 2, E.CY + E.INNER_D / 2
pz = -E.TRAY_H + E.FLOOR + 10.0
pk = [box("pack", (72, 57, 19.5), (PCX, PCY, pz), mat("Shrink", srgb("#2a62b8"), 0.3, **{"Coat Weight": 0.4}), bevel=4),
      box("pack_label", (40, 30, 0.4), (PCX - 6, PCY + 4, pz + 9.8), mat("Pack label", srgb("#eef1f5"), 0.5))]
lead0 = Vector((fx, E.CY + (E.INNER_D - E.BAT_POCKET[1]) / 2 + 3, pz + 6))
for nm, dx, m in (("pack_r", -1.2, M["red"]), ("pack_b", 1.2, M["black"])):
    pk.append(cable(nm, [lead0 + Vector((dx, 0, 0)), lead0 + Vector((dx, -8, 2)), Vector((fx + dx, fy - 1, -6))], 0.9, m))
pk.append(box("xt30", (10.2, 5.2, 9), (fx, fy - 1, -2.5), mat("XT30", srgb("#e7c21a"), 0.45), bevel=0.6))
for p in pk:
    p.parent = pack
pack.parent = tray
if SHOT == "exploded":
    tray.location = (-150, -40, TH)   # tray (with the pack) beside the box, lid behind it

# --- desk
desk = box("desk", (2600, 1600, 30), (200, 150, -15))
wood = bpy.data.materials.new("Oak")
wood.use_nodes = True
nt = wood.node_tree
bsdf = nt.nodes["Principled BSDF"]
wave = nt.nodes.new("ShaderNodeTexWave")
wave.inputs["Scale"].default_value = 0.012
wave.inputs["Distortion"].default_value = 6
wave.inputs["Detail"].default_value = 3
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (*srgb("#c9a27a"), 1)
ramp.color_ramp.elements[1].color = (*srgb("#e3c7a3"), 1)
nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.55
assign(desk, wood)
box("cutting_mat", (620, 420, 2), (90, -10, 1), mat("Mat", srgb("#2f4a3a"), 0.8), bevel=1)

# --- solar panel (20 W, 4 x 9 cells) on a tilt stand, behind-left
panel = bpy.data.objects.new("Panel", None)
scene.collection.objects.link(panel)
PW, PL, PT = 340.0, 470.0, 25.0
parts = [box("frame", (PW, PL, PT), (0, 0, -PT / 2), M["alu"], bevel=1.2),
         box("glass_well", (PW - 16, PL - 16, 2), (0, 0, 0.2), M["backsheet"])]
for c in range(4):
    for r in range(9):
        cx, cy = (c - 1.5) * 80, (r - 4) * 51
        parts.append(box("cell", (77, 48, 0.6), (cx, cy, 1.4), M["cell"]))
        for bb in (-19, 0, 19):
            parts.append(box("bus", (1.0, 48, 0.2), (cx + bb, cy, 1.8), M["busbar"]))
parts.append(box("glass", (PW - 14, PL - 14, 0.8), (0, 0, 2.3), M["clear"]))
parts.append(box("jbox", (70, 55, 18), (0, PL / 2 - 70, -PT - 9), M["black"], bevel=2))
for p in parts:
    p.parent = panel
TILT = math.radians(60)
panel.rotation_euler = (TILT, 0, math.radians(14))
panel.location = (-300, 470, (PL / 2) * math.sin(TILT) + PT * math.cos(TILT) + 4)
bpy.context.view_layer.update()
for sx in (-1, 1):   # two rear legs from the frame back to the desk
    top = panel.matrix_world @ Vector((sx * (PW / 2 - 40), PL / 4, -PT))
    foot = top + Vector((0, 0, 0))
    foot.z = 0
    foot += (panel.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized() * 210 * Vector((1, 1, 0)).length
    foot.z = 4
    rod("leg", top, foot, 6, M["alu_dark"])
bpy.context.view_layer.update()
jbox_out = panel.matrix_world @ Vector((0, PL / 2 - 70, -PT - 18))

# MC4 pair halfway along the panel lead
mc4 = Vector((-175, 210, 5))
cable("pv_lead", [jbox_out, jbox_out + Vector((0, 60, -40)), Vector((jbox_out.x - 40, jbox_out.y + 90, 5)), Vector((-420, 360, 5)),
                   Vector((-330, 230, 5)), mc4 - Vector((40, 0, 0)), mc4 - Vector((8, 0, 0))], 2.6, M["black"])
cyl("mc4_a", 4.2, 26, mc4 + Vector((5, 0, 0)), M["black"], (0, math.radians(90), 0))
cyl("mc4_b", 4.2, 26, mc4 + Vector((30, 0, 0)), M["black"], (0, math.radians(90), 0))
cable("pv_to_box", [mc4 + Vector((44, 0, 0)), mc4 + Vector((80, -10, 0)), Vector((-90, 110, 5)), Vector((-55, solar_exit.y, 5)), solar_exit + Vector((-14, 0, -10)), solar_exit],
      2.6, M["black"])

# --- laptop, right, angled toward the camera
lap = bpy.data.objects.new("Laptop", None)
scene.collection.objects.link(lap)
LW, LD, LT = 313.0, 221.0, 14.0
lp = [box("lap_base", (LW, LD, LT), (0, 0, LT / 2), M["alu"], bevel=4),
      box("keys", (270, 95, 0.8), (0, 25, LT + 0.1), M["key"]),
      box("pad", (110, 68, 0.3), (0, -60, LT + 0.05), mat("pad", srgb("#b4b8bd"), 0.35, 0.8))]
screen = bpy.data.objects.new("Screen", None)
scene.collection.objects.link(screen)
screen.parent = lap
screen.location = (0, LD / 2 - 2, LT)
screen.rotation_euler = (math.radians(-18), 0, 0)
lid_l = box("lap_lid", (LW, 6, 212), (0, 3, 106), M["alu"], bevel=3)
bezel = box("bezel", (LW - 6, 0.5, 206), (0, -0.2, 106), M["black"])
lid_l.parent = bezel.parent = screen
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.6, 108), rotation=(math.radians(90), 0, 0))
disp = bpy.context.object
disp.scale = (290, 181.25, 1)
disp.parent = screen
dm = bpy.data.materials.new("Display")
dm.use_nodes = True
dn = dm.node_tree
for nd in list(dn.nodes):
    dn.nodes.remove(nd)
tex = dn.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(os.path.join(HERE, "dashboard.png"))
em = dn.nodes.new("ShaderNodeEmission")
em.inputs["Strength"].default_value = 1.6
gl = dn.nodes.new("ShaderNodeBsdfGlossy")
gl.inputs["Roughness"].default_value = 0.08
mix = dn.nodes.new("ShaderNodeMixShader")
mix.inputs["Fac"].default_value = 0.06
outn = dn.nodes.new("ShaderNodeOutputMaterial")
dn.links.new(tex.outputs["Color"], em.inputs["Color"])
dn.links.new(em.outputs[0], mix.inputs[1])
dn.links.new(gl.outputs[0], mix.inputs[2])
dn.links.new(mix.outputs[0], outn.inputs["Surface"])
assign(disp, dm)
for p in lp:
    p.parent = lap
lap.location = (370, 70, 0)
lap.rotation_euler = (0, 0, math.radians(-38))
bpy.context.view_layer.update()
lap_port = lap.matrix_world @ Vector((-LW / 2 - 1, -10, 7))
lap_in = lap.matrix_world @ Vector((-LW / 2 - 28, -10, 5))
cable("usb_cable", [usb_port + Vector((0, 12, 0)), usb_port + Vector((0, 32, -10)), Vector((usb_port.x + 25, usb_port.y + 48, 5)),
                    Vector((lap_in.x - 40, lap_in.y + 10, 5)), lap_in, lap_port], 1.9, M["usb"])
box("usb_a", (14, 8, 5), lap_port + Vector((-5, 0, 0)), M["usb"], bevel=1, rot=(0, 0, math.radians(-38)))

# ----------------------------------------------------------------- lights, camera
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*srgb("#dfe6ee"), 1)
bg.inputs["Strength"].default_value = 0.55

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.2
sun.data.angle = math.radians(3)
sun.rotation_euler = (math.radians(48), math.radians(-12), math.radians(-35))
scene.collection.objects.link(sun)
key = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "AREA"))
key.data.energy = 6.0e7
key.data.size = 900
key.location = (700, -900, 1200)
look_at(key, (0, 0, 0))
scene.collection.objects.link(key)

cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_end = 20000
cam.data.dof.use_dof = True
if SHOT == "lid":
    cam.data.lens = 60
    cam.location = (175, -165, 330)
    target = (64, 48, 60)
    cam.data.dof.aperture_fstop = 16
elif SHOT == "hero":
    cam.data.lens = 31
    cam.location = (330, -660, 360)
    target = (90, 120, 80)
    cam.data.dof.aperture_fstop = 11
else:
    cam.data.lens = 50
    cam.location = (190, -330, 540)
    target = (10, 70, 30)
    cam.data.dof.aperture_fstop = 8
look_at(cam, target)
cam.data.dof.focus_distance = (Vector(target) - cam.location).length

# ----------------------------------------------------------------- render
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:  # CPU fallback
    print("GPU unavailable:", e)
scene.cycles.samples = int(opt["samples"])
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = RES
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.film_transparent = False
out = opt["out"] or os.path.join(HERE, f"enclosure-{SHOT}.png")
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("[render] wrote", out)
