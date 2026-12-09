# 3D-printed enclosure

This is a three-part, support-free enclosure for the v1.3 board, with the ESP32 DevKit plugged into its sockets and a 3S 18650 battery pack in a tray underneath. The pack sits in a pocket whose walls run up to the base's floor, so it is held on all six sides and can't rattle around. Its lead comes up through a slot in the floor and plugs into a short XT30 pigtail on J2, so the pack can be swapped without unscrewing anything on the board. The solar lead comes in through a PG7 cable gland lined up with J1. A USB port in the back wall lines up with the DevKit, so a laptop can read telemetry. There are no jumper wires inside.

To use an external battery instead, set `BATTERY_TRAY = False` in `enclosure.py`. That drops the tray, puts the mounting ears back on the base, and the battery lead uses the front gland.

<p align="center">
  <img src="../images/enclosure-hero.png" width="820" alt="Concept render: enclosure wired to a solar panel and a laptop, with the battery in the tray underneath">
</p>
<p align="center">
  <img src="../images/enclosure-exploded.png" width="620" alt="Exploded render: battery tray with a 3S 18650 pack on the left, base with the board and DevKit in the middle, lid behind">
</p>

*These are concept renders. The board model is the real KiCad 3D export of v1.3. The laptop screen shows [`render/dashboard.html`](render/dashboard.html) with simulated data, since the firmware isn't written yet.*

## Files

| File | What it is |
|---|---|
| [`stl/enclosure-base.stl`](stl/enclosure-base.stl) | Base, already in print orientation (open side up) |
| [`stl/enclosure-lid.stl`](stl/enclosure-lid.stl) | Lid, already flipped top-face-down for printing |
| [`stl/enclosure-tray.stl`](stl/enclosure-tray.stl) | Battery tray, already in print orientation (open side up) |
| [`enclosure.py`](enclosure.py) | Parametric source. All dimensions are in one block at the top. |
| [`render/render_scene.py`](render/render_scene.py) | Blender scene for the renders above |

GitHub shows the STL files in a 3D viewer, so you can rotate the parts in the browser.

## Overview

| | |
|---|---|
| Outside size | 130.8 × 96.8 × 62.8 mm closed, with the battery tray (150.8 mm wide including the mounting ears). 37.4 mm tall without the tray. |
| Wall / floor / lid | 2.4 / 2.4 / 3.0 mm |
| Board mounting | 4 standoffs at the PCB's M3 holes, 6 mm tall for THT lead clearance |
| ESP32 DevKit | Plugs into J3 on the board, with its USB end at the board's back edge, about 7.5 mm from the back wall |
| Battery tray | Pocket 80 × 64 × 23 mm for a 3S 18650 pack with BMS (about 70 × 56 × 20 mm), or a plastic 3 × 18650 holder up to 78 × 62 × 21 mm. A 2 mm foam pad on top takes up the slack. A notch in the pocket wall lets the lead out. |
| Battery lead | 13 × 7.5 mm slot in the base floor next to J2, big enough to pass an XT30 plug |
| Tray fixing | 4 × M3 × 35 mm screws from underneath, through the tray's corner columns into the base's corner bosses |
| Openings | Left wall: solar gland, level with J1. Front wall: spare gland, level with J2, for an optional 12 V load lead (or a blanking plug). Back wall: USB port (13 × 9 mm, fits a moulded plug) and 5 vent slots above the LM2596. |
| Lid | 4 × M3 screws into corner bosses, with a skirt that locates it inside the walls |
| Mounting | Two slotted ears on the bottom part (the tray, or the base without it), for M4 screws or cable ties |
| Label | "SOLAR MPPT V1.3" debossed into the right wall |

## Printing

All three parts print **without supports**. The horizontal holes are teardrop-shaped, and the only overhangs are short bridges over the vents and the USB port.

| Setting | Recommendation |
|---|---|
| Material | **PETG** or **ASA** if it will sit in the sun. PLA softens around 55 °C, and a dark box in direct sun gets hotter than that. PLA is fine for bench use. |
| Layer height | 0.2 mm |
| Walls | 4 perimeters (the 2.4 mm walls are 6 lines at 0.4 mm, so the slicer will fill them solid) |
| Infill | 20 % gyroid |
| Orientation | Use the STLs as exported: base and tray open side up, lid top face down |
| Bed size | 151 × 97 mm footprint. Fits Prusa MK4/Mini, Bambu A1/P1/X1, Ender 3 and Ultimaker. |
| Material use | About 150–190 g total |

The solid volume is 70 cm³ for the base, 40 cm³ for the lid and 74 cm³ for the tray. Your slicer will give the exact weight and print time.

## Hardware

| Qty | Part | Use |
|---|---|---|
| 4 | M3 × 8 mm screw | PCB to standoffs |
| 4 | M3 × 10 mm screw | Lid to base |
| 4 | M3 × 35 mm screw | Battery tray to base |
| 1 | PG7 nylon cable gland (M12 thread, 3–6.5 mm cable) | Solar lead |
| 1 | PG7 gland or M12 blanking plug | Front wall: optional load lead, otherwise plugged |
| 1 | 3S 18650 pack with BMS and XT30 lead (11.1 V, 2.5–3.5 Ah) | Battery. See [choosing a battery](../README.md#choosing-a-battery) |
| 1 | XT30 female pigtail, 18 AWG, ~10 cm | J2 to the battery |
| 1 | 2 mm foam pad, about 70 × 55 mm | Holds the pack down |
| 1 | Micro-USB (or USB-C, to match your DevKit) cable | ESP32 to laptop |
| — | Optional: 4 × M3 heat-set inserts | Set `PILOT_R = 2.0` in `enclosure.py`, which gives 4.0 mm holes for the inserts, and regenerate |

The standoffs and bosses have 2.5 mm pilot holes. M3 machine screws cut their own thread in PETG or PLA. Don't over-tighten.

## Assembly

1. Thread the glands (or the blanking plug) into the base and tighten the inner lock nuts.
2. Plug the DevKit into J3, component side up with its USB port at the board edge marked `USB`. Check the [signal map](../README.md#esp32-devkit-j3-signal-map).
3. Screw the board onto the standoffs, with the DevKit's USB port facing the back-wall opening.
4. Pass the solar lead through the **left** gland into J1, and screw the XT30 pigtail into J2. Feed the pigtail's plug down through the slot in the floor. Strip about 6 mm, tighten the terminal screws, then tighten the gland cap for strain relief. J1 pin 1 and J2 pin 1 are positive; they're the pins nearest the board's top-left and bottom-left corners. **Check the pigtail's polarity with a meter before you connect the pack.**
5. Put the pack in the tray's pocket with its lead toward the notch, and lay the foam pad on top. Plug the pack's XT30 into the pigtail and tuck the connector into the space in front of the pocket.
6. Set the base on the tray and screw them together from underneath with the four M3 × 35 screws.
7. Fit the lid and screw it down. Plug the laptop into the USB port on the back when you want telemetry. The board runs from the pack without it.

## Changing the design

Edit the parameters at the top of [`enclosure.py`](enclosure.py), then regenerate:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P enclosure/enclosure.py
```

The script reports each part's size and confirms the mesh is watertight (0 non-manifold edges) before writing the STLs. Useful parameters:
- `DEVKIT_USB_X`, `SOCKET_H` if the DevKit or socket height differs
- `GLAND_R` for PG9 glands (15.5 mm hole)
- `PILOT_R` for heat-set inserts
- `INNER_H` for taller parts
- `BATTERY_TRAY`, `BAT_POCKET`, `TRAY_INNER_H` for a different pack, or no tray

To regenerate the renders (Blender 4.2+ with Cycles):

```bash
./scripts/export.sh   # also writes enclosure/render/board.glb from KiCad
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P enclosure/render/render_scene.py -- --shot hero
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P enclosure/render/render_scene.py -- --shot exploded --res 1600x1200
```

## Limitations

- **Splash-resistant, not waterproof.** The vents and the USB port are open. For a permanent outdoor install, mount it under cover with the glands facing down, or tape over the vents and add a gasket.
- **Lithium pack in a closed box.** Only use a pack with a BMS, and keep the firmware's voltage and current limits (see [choosing a battery](../README.md#choosing-a-battery)). Don't leave it charging in a hot car or in direct sun on a dark surface.
- **Not yet test-printed.** The dimensions come from the KiCad board and typical DevKit, socket and gland sizes. Print the base first and check that the DevKit's USB port lines up with the back opening, since DevKit clones and socket heights vary slightly.
