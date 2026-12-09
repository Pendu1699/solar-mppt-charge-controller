# 3D-printed enclosure

This is a three-part, support-free enclosure for the v1.3 board, with the ESP32 DevKit plugged into its sockets and a 3S 18650 battery pack in a tray underneath. The pack sits in a pocket whose walls run up to the base's floor, so it is held on all six sides and can't rattle around. Its lead comes up through a slot in the floor and plugs into a short XT30 pigtail on J2, so the pack can be swapped without unscrewing anything on the board. The solar lead comes in through a PG7 cable gland lined up with J1. A USB port in the back wall lines up with the DevKit, so a laptop can read telemetry. There are no jumper wires inside.

The lid is Nihang blue with a saffron stencil of a **Nihang**, a Sikh warrior in his tall blue *dastar*, carrying a shield, talwar and staff. Beside him is the **sun of the Sikh Empire**: a disc, a ring of crosses and wavy flame rays. Round the edge runs an **Indo-Persian arabesque border**, a chain of lobed medallions with lily sprigs, looping all four sides, with a ring round each lid screw at the corners. All three are traced from real sources rather than drawn: the Nihang from a 19th-century Company-school painting, the sun from a photo of a gold Sikh Empire sun, and the border from the "Indo-Persan" plate in Auguste Racinet's *L'Ornement polychrome* (1869–1887, public domain). The body is graphite, with soft 9 mm corners and chamfered edges that leave a fine V-groove where each part meets the next.

<p align="center">
  <img src="../images/enclosure-lid.png" width="760" alt="Close-up of the blue lid: saffron Nihang, Sikh Empire sun and an Indo-Persian arabesque border all round">
</p>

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
| [`stl/enclosure-lid-inlay.stl`](stl/enclosure-lid-inlay.stl) | The lid artwork as a separate 0.6 mm body, registered to the lid STL, for two-colour printing |
| [`art/nihang.json`](art/nihang.json) | Traced stencil outlines (see [preview](art/nihang-preview.png)) |
| [`art/make_stencil.py`](art/make_stencil.py) | Turns a painting into the stencil outlines: thresholding, line detection, minimum stroke width, contour tracing |
| [`art/frame.json`](art/frame.json), [`art/sun.json`](art/sun.json) | Traced border and sun (previews: [frame](art/frame-preview.png), [sun](art/sun-preview.png)) |
| [`art/make_motifs.py`](art/make_motifs.py) | Traces the border and the sun. The border's repeats are aligned on their mirror axes and averaged to clean up print noise, then tiled round the lid with a whole number of medallions per side. |
| [`art/vectorize.py`](art/vectorize.py) | Shared raster-to-outline tracer |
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
| Lid | 4 × M3 screws into corner bosses, with a skirt that locates it inside the walls. Artwork debossed 0.6 mm into the top face. Strokes are at least 0.8 mm wide. |
| Mounting | Two slotted ears on the bottom part (the tray, or the base without it), for M4 screws or cable ties |
| Label | "SOLAR MPPT V1.3" debossed into the right wall |
| Styling | 9 mm corner radius, 0.8 mm chamfers on every outer edge, 1.6 mm round the lid top |

## Printing

All parts print **without supports**. The horizontal holes are teardrop-shaped, and the only overhangs are short bridges over the vents, the USB port and, on the lid, the 0.6 mm art recess (the widest gap there is the sun's face, about 16 mm). Print the lid on a smooth or textured PEI sheet: the bed side is its show face.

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

### Printing the lid art in two colours

The art is a 0.6 mm recess in the lid's top face, which prints against the bed. Gold strokes in the traces were widened to at least 0.5 mm, which a 0.4 mm nozzle can print, but the border's medallions are fine work: a 0.2 mm nozzle for the lid gives the crispest result. You can fill it in three ways:

- **Multi-colour printer (Bambu AMS, Prusa MMU and similar):** load `enclosure-lid.stl` and `enclosure-lid-inlay.stl` together and accept "load as a single object with multiple parts". The two files share coordinates, so the inlay drops into place. Give the lid blue and the inlay saffron.
- **Single-colour printer, filament swap:** slice the lid alone. Print the first 3 layers (0–0.6 mm, the lid's face) in blue, add a colour change (M600 or pause) at 0.6 mm to switch to saffron, and a second one at 1.0 mm to switch back to blue. Looking at the finished lid, you see the blue face, and the saffron layer shows through the recesses. The saffron also shows as a thin pinstripe round the lid's edge.
- **Paint it:** print the lid in one colour and fill the recess with an acrylic paint pen, wiping the face clean with a damp cloth before it dries.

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
- `ART = False` for a plain lid; `NIHANG_H`, `SUN_R` and the other `ART` settings to move or resize the art. The border's size is set in `art/make_motifs.py`.
- `CORNER_R`, `EDGE_CH`, `LID_CH` for the body styling

To trace a different picture, run `python3 enclosure/art/make_stencil.py picture.jpg enclosure/art/nihang.json` (needs numpy, scipy, Pillow and matplotlib) and regenerate. `make_motifs.py PLATE COIN` re-traces the border and the sun. The source images aren't in the repo, only the traced outlines. It is tuned for a figure on plain paper, so other images may need its thresholds adjusted. Check the preview PNG it writes before printing.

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
