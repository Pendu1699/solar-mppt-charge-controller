# 3D-printed enclosure

This is a two-part, support-free enclosure for the Rev B board. It holds the ESP32 DevKit beside the board, takes the solar and battery leads through PG7 cable glands, and has a USB port so a laptop can read telemetry.

<p align="center">
  <img src="../images/enclosure-hero.png" width="820" alt="Concept render: enclosure wired to a solar panel, battery and laptop">
</p>
<p align="center">
  <img src="../images/enclosure-exploded.png" width="620" alt="Exploded render showing the board, DevKit and jumper wiring inside">
</p>

*These are concept renders. The board model is the real KiCad 3D export of Rev B. The laptop screen shows [`render/dashboard.html`](render/dashboard.html) with simulated data, since the firmware isn't written yet.*

## Files

| File | What it is |
|---|---|
| [`stl/enclosure-base.stl`](stl/enclosure-base.stl) | Base, already in print orientation (open side up) |
| [`stl/enclosure-lid.stl`](stl/enclosure-lid.stl) | Lid, already flipped top-face-down for printing |
| [`enclosure.py`](enclosure.py) | Parametric source. All dimensions are in one block at the top. |
| [`render/render_scene.py`](render/render_scene.py) | Blender scene for the renders above |

GitHub shows the STL files in a 3D viewer, so you can rotate the parts in the browser.

## Overview

| | |
|---|---|
| Outside size | 156.8 × 86.8 × 43.4 mm closed (176.8 mm wide including the mounting ears) |
| Wall / floor / lid | 2.4 / 2.4 / 3.0 mm |
| Board mounting | 4 standoffs at the PCB's M3 holes, 6 mm tall for THT lead clearance |
| ESP32 DevKit | Cradle with a 24 mm ledge, leaving room under the board for Dupont jumpers on the down-facing pins. The sides are open for wiring, and the USB end faces the front wall. |
| Openings | Left wall: solar gland. Front wall: battery/load gland and USB. Back wall: 5 vent slots above the LM2596. |
| Lid | 4 × M3 screws into corner bosses, with a skirt that locates it inside the walls |
| Mounting | Two slotted ears for M4 screws or cable ties |
| Label | "SOLAR MPPT REV B" debossed into the right wall |

## Printing

Both parts print **without supports**. The horizontal holes are teardrop-shaped, and the only overhangs are short bridges over the vents and the USB port.

| Setting | Recommendation |
|---|---|
| Material | **PETG** or **ASA** if it will sit in the sun. PLA softens around 55 °C, and a dark box in direct sun gets hotter than that. PLA is fine for bench use. |
| Layer height | 0.2 mm |
| Walls | 4 perimeters (the 2.4 mm walls are 6 lines at 0.4 mm, so the slicer will fill them solid) |
| Infill | 20 % gyroid |
| Orientation | Use the STLs as exported: base open side up, lid top face down |
| Bed size | 177 × 87 mm footprint. Fits Prusa MK4/Mini, Bambu A1/P1/X1, Ender 3 and Ultimaker. |
| Material use | About 100–140 g total |

The solid volume is 100 cm³ for the base and 43 cm³ for the lid. Your slicer will give the exact weight and print time.

## Hardware

| Qty | Part | Use |
|---|---|---|
| 4 | M3 × 8 mm screw | PCB to standoffs |
| 4 | M3 × 10 mm screw | Lid to base |
| 2 | PG7 nylon cable gland (M12 thread, 3–6.5 mm cable) | Solar lead and battery lead |
| 1 | Micro-USB (or USB-C, to match your DevKit) cable | ESP32 to laptop |
| 8 | Female–female Dupont jumpers, 10 cm | J3 to DevKit |
| — | Optional: 4 × M3 heat-set inserts | Set `PILOT_R = 2.0` in `enclosure.py`, which gives 4.0 mm holes for the inserts, and regenerate |

The standoffs and bosses have 2.5 mm pilot holes. M3 machine screws cut their own thread in PETG or PLA. Don't over-tighten.

## Assembly

1. Thread both glands into the base and tighten the inner lock nuts.
2. Pass the solar lead through the **left** gland to J1, and the battery lead through the **front** gland to J2. Leave a little slack inside, then tighten the gland caps for strain relief.
3. Screw the board onto the standoffs.
4. Drop the DevKit into the cradle with its USB end toward the front wall. Wire J3 to the DevKit using the [J3 signal map](../README.md#esp32-header-j3-signal-map).
5. Fit the lid and screw it down. Plug the laptop into the front USB port.

## Changing the design

Edit the parameters at the top of [`enclosure.py`](enclosure.py), then regenerate:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P enclosure/enclosure.py
```

The script reports each part's size and confirms the mesh is watertight (0 non-manifold edges) before writing the STLs. Useful parameters:
- `DEVKIT_*` for a different ESP32 board
- `GLAND_R` for PG9 glands (15.5 mm hole)
- `PILOT_R` for heat-set inserts
- `INNER_H` for taller parts

To regenerate the renders (Blender 4.2+ with Cycles):

```bash
./scripts/export.sh   # also writes enclosure/render/board.glb from KiCad
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P enclosure/render/render_scene.py -- --shot hero
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P enclosure/render/render_scene.py -- --shot exploded --res 1600x1200
```

## Limitations

- **Splash-resistant, not waterproof.** The vents and the USB port are open. For a permanent outdoor install, mount it under cover with the glands facing down, or tape over the vents and add a gasket.
- **Not yet test-printed.** The dimensions come from the KiCad board and typical DevKit and gland sizes. Print the base first and check the DevKit fit, since DevKit sizes vary by about 1 mm between brands.
