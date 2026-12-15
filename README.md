# Solar MPPT Charge Controller

An ESP32-controlled solar charge controller on a custom two-layer PCB. An LM2596 buck converter does the power conversion, a digital potentiometer in its feedback loop lets the ESP32 adjust its operating point, and two INA226 power monitors measure the panel and output sides. The goal is a perturb-and-observe maximum power point tracking (MPPT) loop that logs efficiency data over Wi-Fi.

![KiCad 10](https://img.shields.io/badge/KiCad-10.0-314cb0?logo=kicad&logoColor=white)
![Layers](https://img.shields.io/badge/PCB-2%20layer%20%C2%B7%20106%20%C3%97%2072%20mm-2e7d32)
![DRC](https://img.shields.io/badge/DRC-0%20violations-2e7d32)
![Status](https://img.shields.io/badge/status-v1.3%20%C2%B7%20unbuilt-yellow)
![License](https://img.shields.io/badge/license-MIT-blue)

<p align="center">
  <img src="images/pcb-3d-angle.png" width="720" alt="3D render of the v1.3 board">
</p>

> **v1.3** is the version to order. v1.1 fixed the circuit errors found in the v1.0 design review (the buck freewheel diode, both current shunts, the input fuse and the INA226 footprint). v1.2 made the board ready to build: a 4 A power inductor, screw terminals, an ESP32 DevKit that plugs straight into sockets on the board, rated parts throughout, and JLCPCB assembly files. v1.3 makes it safe to leave running: an on-board 5 V supply powers the DevKit from the battery, so no laptop is needed, and the output setpoint now fails *low* if the digipot is unpowered or not yet set. It passes ERC, DRC and the schematic-to-PCB parity check with zero issues, but it has not been built or bench-tested yet. See the [revision history](#revision-history).

---

## Contents

- [How it works](#how-it-works)
- [Hardware](#hardware)
- [Choosing a battery](#choosing-a-battery)
- [Enclosure](#enclosure)
- [Repository layout](#repository-layout)
- [Building the outputs](#building-the-outputs)
- [Ordering the board](#ordering-the-board)
- [Revision history](#revision-history)
- [Roadmap](#roadmap)
- [Design notes](docs/design-notes.md)

## How it works

```mermaid
flowchart LR
    PV["Solar panel<br/>J1"] --> F["Fuse F1<br/>+ reverse-polarity<br/>diode D1"]
    F --> S1["INA226 #1<br/>panel V/I<br/>0x40"]
    S1 --> BUCK["LM2596-ADJ<br/>buck converter"]
    BUCK --> S2["INA226 #2<br/>output V/I<br/>0x41"]
    S2 --> OUT["Battery / load<br/>J2"]
    POT["MCP4131<br/>10 kΩ digipot"] -- "sets FB divider" --> BUCK
    MCU["ESP32 DevKit<br/>J3"] -- SPI --> POT
    MCU <-- "I²C" --> S1
    MCU <-- "I²C" --> S2
    MCU -- "UART TX" --> DBG["Debug header J4"]
    OUT -. "battery side" .-> PSU["LMR50410<br/>5 V buck"]
    PSU -- "VIN" --> MCU
```

1. **Power stage.** An LM2596S-ADJ (3 A, 150 kHz) steps the panel voltage down to the battery or load voltage.
2. **Control.** The LM2596 regulates `FB` to 1.23 V. The bottom leg of its feedback divider is a fixed 9.1 kΩ resistor in series with an MCP4131 digital potentiometer wired as a rheostat, so the ESP32 can move the setpoint over SPI in 129 steps, between about 7.6 V and a hard ceiling of about 14.6 V. Turning the pot up only ever *lowers* the output, so a pot that is unpowered, mid-scale at power-up, or misbehaving can't push the battery above the ceiling.
3. **Sensing.** Two INA226 monitors on a shared I²C bus report bus voltage, shunt current and power on the panel side (`0x40`) and on the output side (`0x41`).
4. **Power.** An LMR50410 buck (U5) makes 5 V from the battery side and feeds the DevKit's VIN pin, so the ESP32 and both sensors run from the battery without a laptop.
5. **MPPT.** Firmware runs a perturb-and-observe loop: step the digipot, read panel power, keep stepping in the same direction if power rose, reverse if it fell. Output-side readings give live conversion efficiency, η = P<sub>out</sub> / P<sub>in</sub>.

## Hardware

| Ref | Part | Role |
|---|---|---|
| U1 | LM2596S-ADJ (TO-263-5) | 3 A buck regulator |
| U2 | MCP4131-103 (DIP-8) | 10 kΩ, 7-bit SPI digipot in the feedback divider |
| U3, U4 | INA226 (VSSOP-10) | Panel-side and output-side V/I/P monitors |
| U5 | LMR50410XDBVR (SOT-23-6) + L2 15 µH | 5 V, 1 A logic supply from the battery side, feeds DevKit VIN |
| R6 | 9.1 kΩ 0805 | Fixed part of the feedback divider's bottom leg, sets the 14.6 V ceiling |
| L1 | 100 µH, 13.5 × 12.6 mm molded (TAI-TECH TMPA1265SP-101MN-D) | Buck inductor, I<sub>sat</sub> 4 A |
| D1 | 1N5822 | Reverse-polarity protection |
| D2 | 1N5822 | Buck freewheel diode |
| R2, R3 | 20 mΩ 2512, 1 W | Current shunts, in series with the panel input and the load output (±4.1 A range) |
| C1 / C2 | 100 µF 50 V / 220 µF 35 V, low-ESR | Input and output bulk capacitance |
| F1 | 1812 PTC, 2 A hold / 4 A trip, 33 V | Resettable input overcurrent protection |
| J1, J2 | 2-pin screw terminals, 5.08 mm | Solar in, battery/load out |
| J3 | Two 1×15 female sockets, 25.4 mm apart | 30-pin ESP32 DevKit V1 plugs straight in |
| J4 | 1×3 header, 2.54 mm | UART debug |

The full BOM, with manufacturer part numbers, is in [`hardware/fabrication/bom.csv`](hardware/fabrication/bom.csv). The schematic is available as a [PDF](docs/schematic.pdf) or an [SVG](images/schematic.svg).

**Board:** 105.6 × 72.0 mm, 2 layers, 1.6 mm FR-4, 1.5 mm power traces, GND pour, four M3 mounting holes. It passes ERC, DRC (0 violations, 0 unconnected) and the schematic-to-PCB parity check.

**Back of the board:** a 46 mm silkscreen stencil of a Sikh horseman at full gallop, matchlock on his shoulder, traced from a 19th-century Company-school painting. [`hardware/art/make_pcb_art.py`](hardware/art/make_pcb_art.py) makes the stencil, finds the biggest spot on the back where no ink comes within 0.8 mm of a pad or via, mirrors it so it reads correctly from below, and writes it into the board as a group called "Horseman art". Strokes are at least 0.18 mm, above JLCPCB's 0.153 mm silkscreen minimum. Run it again after moving parts, then `scripts/export.sh`.

### ESP32 DevKit (J3) signal map

J3 takes a **30-pin DOIT ESP32 DevKit V1** (51.5 × 28.3 mm, pin rows 25.4 mm apart), plugged in component side up with its USB port at the board's back edge. Odd J3 pins are the DevKit's left row and even pins its right row, counted from the antenna end, so the signals land on the ESP32's default VSPI and I²C pins:

| J3 pin | DevKit pin | GPIO | Signal | Connects to |
|---|---|---|---|---|
| 2 | D23 | 23 | `SPI_MOSI` | U2 SDI/SDO |
| 14 | D18 | 18 | `SPI_SCK` | U2 SCK |
| 16 | D5 | 5 | `SPI_CS` | U2 CS |
| 4 | D22 | 22 | `I2C_SCL` | U3, U4 SCL |
| 10 | D21 | 21 | `I2C_SDA` | U3, U4 SDA |
| 6 | TX0 | 1 | `UART_TX` | J4 pin 1 (mirrors the USB serial console) |
| 29 | VIN | – | `+5V` | Powers the DevKit from U5 (on-board 5 V buck) |
| 30 | 3V3 | – | `+3.3V` | Logic supply for U2–U4, from the DevKit's regulator |
| 27, 28 | GND | – | `GND` | Ground |

The other pins are left unconnected. Clone DevKits are not all identical, so before ordering, check with a ruler that your DevKit's two pin rows are 25.4 mm (1.0 in) apart and that its pinout matches the table.

<details>
<summary><b>More renders</b></summary>

| Top | Bottom |
|---|---|
| ![top](images/pcb-3d-top.png) | ![bottom](images/pcb-3d-bottom.png) |

</details>

## Choosing a battery

The board doesn't need a big battery. It charges anything whose full-charge voltage sits inside its output range, about **7.6–14.6 V**, and a small pack simply takes less current. For a portable build, use a **3S 18650 pack with a built-in BMS**: it fits in the [enclosure's battery tray](#enclosure), and v1.3 needs no changes for it.

| Battery | Full charge | Works with v1.3? | Rough size |
|---|---|---|---|
| **3S Li-ion pack with BMS** (3 × 18650) | 12.6 V | ✅ Yes, recommended. Fits the battery tray. | ~150 g, 2.5–3.5 Ah |
| 4S LiFePO₄ pack with BMS (4 × 18650-size cells) | 14.4 V | ✅ Yes. Too long for the tray, so it goes outside. | ~170 g, ~1.5 Ah |
| Small 12 V sealed lead-acid (1.2–2.3 Ah) | 14.4–14.7 V | ✅ Yes, outside the enclosure | 0.6–1 kg |
| 2S Li-ion (2 × 18650) | 8.4 V | ⚠️ Only with R6 changed to 18 kΩ (below) | ~100 g |
| 1S Li-ion or a USB power bank | 4.2 V / 5 V | ❌ Below the board's lowest output | — |

Pair it with a "12 V" panel, roughly 10–20 W with V<sub>mp</sub> ≈ 17–18 V. A folding panel keeps the whole kit backpack-sized.

**Rules for a small lithium pack.** None of these need hardware changes, but the firmware has to follow them:
- **Cap the voltage.** The board can reach about 14.6 V, so the firmware must stop at the pack's full-charge voltage: 12.6 V for 3S (12.3 V gives longer cell life). The pack's BMS is the backup, and the reason the pack must have one.
- **Limit the current.** The converter can push 3 A, which is too much for a single string of 18650s. Limit the charge current to about 0.5 C, around 1.2 A for a 2.5 Ah pack, using the output-side INA226.
- **Sleep at night.** The ESP32 draws about 50 mA, which would empty a 2.5 Ah pack in about two days. Deep-sleep when the panel is dark.
- **Power-up is safe for 3S.** At power-up the setpoint is about 9.9 V, below a 3S pack's 11.1 V nominal, so nothing charges until the firmware takes over.

**2S Li-ion needs R6 = 18 kΩ.** The 9.9 V power-up setpoint is above a 2S pack's 8.4 V full charge, so on v1.3 as built a 2S pack would overcharge before the firmware starts. Fitting 18 kΩ (0805) in place of the 9.1 kΩ R6 moves the whole range down:

| | R6 = 9.1 kΩ (as built) | R6 = 18 kΩ (2S) |
|---|---|---|
| Ceiling (n = 128) | 14.6 V | 8.0 V (8.2 V worst case with the ±2 % reference) |
| Power-up (n = 64) | 9.9 V | 6.6 V |
| Floor (n = 0) | 7.6 V | 5.6 V |

The 8.0 V ceiling stops at about 4.0 V per cell, around 80–85 % of full capacity, which is easy on the cells. A board built with 18 kΩ can only charge 2S packs.

## Enclosure

A 3D-printable, support-free enclosure holds the board with the ESP32 DevKit plugged in, and a 3S 18650 pack in a **battery tray** bolted underneath. The lid is Nihang blue with saffron stencils traced from three sources: a Nihang from a 19th-century painting, the sun of the Sikh Empire, and an Indo-Persian arabesque border from Racinet's *L'Ornement polychrome* that runs all the way round. It prints in two colours, or in one with a paint pen. The pack is boxed in on all six sides and plugs in with an XT30 lead through the floor, so nothing is loose inside. A cable gland lines up with the solar screw terminal, and a USB port in the back wall lines up with the DevKit, so a laptop plugs straight in. It is generated by a parametric Blender script, and the STLs are ready to print.

<p align="center">
  <img src="images/enclosure-hero.png" width="760" alt="Concept render of the enclosure wired to a solar panel and a laptop, with the battery inside">
</p>

<p align="center">
  <img src="images/enclosure-lid.png" width="560" alt="Close-up of the lid: saffron Nihang, Sikh Empire sun and Indo-Persian arabesque border on blue">
</p>

Print settings, two-colour lid options, hardware list and assembly steps are in [`enclosure/`](enclosure/README.md). *This is a concept render: the laptop shows simulated telemetry.*

## Repository layout

```
.
├── hardware/
│   ├── kicad/solar-mppt-charge-controller/   KiCad 10 project (schematic + PCB)
│   └── fabrication/                          BOM, pick-and-place, generated gerbers
├── docs/
│   ├── schematic.pdf                         Printable schematic
│   └── design-notes.md                       Calculations, design decisions, review findings
├── enclosure/                                3D-printable enclosure: STLs, parametric source, renders
├── images/                                   3D renders and schematic SVG
└── scripts/export.sh                         Regenerates every output from source
```

## Building the outputs

Every file in `hardware/fabrication/`, `docs/schematic.pdf` and `images/` is generated from the KiCad source by one script, so the outputs always match the design.

Requirements: [KiCad 10](https://www.kicad.org/download/) or newer. The script finds `kicad-cli` on `PATH` or in the macOS app bundle, or you can set `KICAD_CLI=/path/to/kicad-cli`.

```bash
./scripts/export.sh              # ERC, DRC, gerbers + drill, BOM, CPL, schematic PDF/SVG, 3D renders
./scripts/export.sh --no-render  # same, without the 3D renders
```

Gerbers are written to `hardware/fabrication/gerbers/` and zipped as `hardware/fabrication/solar-mppt-charge-controller-gerbers.zip`, ready to upload to a PCB fab house. They are git-ignored on purpose: rebuild them from source instead of committing stale copies.

To open the design, launch KiCad and open `hardware/kicad/solar-mppt-charge-controller/solar-mppt-charge-controller.kicad_pro`. The project's own footprints (DevKit sockets, inductor) are in `mppt.pretty/`, registered in the project's `fp-lib-table`.

## Ordering the board

The board is set up for JLCPCB's PCB assembly service. `./scripts/export.sh` writes the three files it asks for:

| File | Upload as |
|---|---|
| `hardware/fabrication/solar-mppt-charge-controller-gerbers.zip` | Gerber files: 2 layers, 1.6 mm, any colour |
| `hardware/fabrication/jlcpcb-bom.csv` | Bill of materials |
| `hardware/fabrication/jlcpcb-cpl.csv` | Pick-and-place (CPL) |

- **LCSC part numbers** are filled in for the SMD parts that need precise placement: both INA226s, the LM2596, the LMR50410, both inductors, the PTC fuse, and the 0805/1206 resistors and capacitors. For the other rows, use JLCPCB's part search to match the value and footprint, using the MPN column in `bom.csv` as a guide. R2 and R3, the 20 mΩ 2512 current shunts, are surface-mount but have no LCSC number yet: match a 20 mΩ, 1 %, 1 W 2512 part there, or solder them by hand.
- **Through-hole parts** are D1, D2, C1, C2, U2, J1–J4 and the DevKit sockets. Either add JLCPCB's through-hole assembly, or solder them yourself. They're all large and easy to hand-solder.
- **Check the rotation preview.** JLCPCB's rotation conventions differ from KiCad's for some packages. Make sure every part on their placement preview lines up with its pads (pin 1 of U3 and U4, and the U1 tab, especially) before you confirm the order.

## Revision history

Versions are numbered *major.minor*. A minor bump is a revised board that keeps the same circuit idea. v1.0 and v1.1 were first called Rev A and Rev B, and older commits still use those names.

### v1.3 (current): runs without a laptop, fails safe

| Change | Why |
|---|---|
| R6 9.1 kΩ added in series with the digipot in the feedback divider | The output ceiling is now set by R1 and R6 alone (about 14.6 V). The pot can only lower the setpoint: about 9.9 V at its power-up mid-scale, about 7.6 V if it reads open. In v1.2 the power-up setpoint was about 25 V |
| U5 LMR50410 5 V buck (with L2, C7–C9, R4, R5) from `VOUT` to J3 pin 29 (VIN) | The ESP32, digipot and sensors run from the battery, so the board works with no laptop plugged in |

### v1.2: ready to order

| Change | Why |
|---|---|
| L1: 11 × 4.5 mm axial footprint → 13.5 × 12.6 mm molded power inductor, 100 µH, I<sub>sat</sub> 4 A | An axial inductor that size is rated for a few hundred mA and would saturate at the 1–3 A this converter carries |
| J3: 2×15 header (2.54 mm rows) → two 1×15 sockets 25.4 mm apart | The ESP32 DevKit plugs straight into the board, so there are no jumper wires |
| J3 pin 29: `GND` → unconnected, pin 27 → `GND`, pin 3 → unconnected | On the DevKit, pin 29 is VIN (USB 5 V) and pin 3 is a GPIO. Plugging a DevKit into the old mapping would have shorted USB 5 V to ground |
| J1, J2: pin headers → 5.08 mm screw terminals | Proper wire clamps for the solar and battery leads |
| F1 rated: 2 A hold / 4 A trip, 33 V PTC | Resettable, and sized for a 12 V panel up to about 35 W |
| C1 100 µF **50 V**, C2 220 µF **35 V**, low-ESR | Voltage ratings above the panel and battery voltages |
| MPN and LCSC fields, JLCPCB BOM/CPL export | So the board can be ordered with the SMD parts assembled |

### v1.1: design-review fixes

A netlist review of v1.0 against the LM2596 and INA226 datasheet reference circuits found errors that DRC could not catch, because the copper matched the schematic. The errors were in the schematic itself. v1.1 fixes them in both the schematic and the layout. Details are in [design-notes.md](docs/design-notes.md#v10-design-review).

| # | v1.0 problem | v1.1 fix |
|---|---|---|
| 1 | 🔴 D2 freewheel diode on `VOUT`, so the switch node had no freewheel path | D2 moved to the switch node (U1 OUT / L1) and placed next to L1, anode to the GND pour |
| 2 | 🔴 Shunts R2 and R3 only connected to the INA226 inputs, so current bypassed them | Both shunts now carry the full current: `PANEL_IN → R2 → PANEL_SENSE → U1` and `VOUT → R3 → LOAD_SENSE → J2`, with Kelvin sense traces to each INA226 |
| 3 | 🟠 F1 fuse shorted by a wire | Bypass removed: `SOLAR_POS → F1 → FUSE_OUT → D1` |
| 4 | 🟠 INA226 on a SOIC-10 footprint, a package the part isn't sold in | Changed to the VSSOP-10 land pattern (`MSOP-10_3x3mm_P0.5mm`) |
| 5 | 🟡 0.1 Ω shunts capped measurement at 0.82 A | Changed to 20 mΩ, giving a ±4.1 A range |
| 7 | ⚪ Mounting holes showed `REF**` and failed the parity check | Annotated `H1`–`H4` and marked board-only |

Power-path traces touched by the fixes are 1.5 mm wide, matching the board's power net class. The INA226 Vbus pins now measure after the shunt, so they read the voltage the converter and the load actually see.

### v1.0

First complete design: schematic, footprints, placement and routing, ERC and DRC clean.

### Still open

- **USB and battery at the same time.** With a battery connected, U5 feeds the DevKit's VIN. Most DevKits have a diode between USB 5 V and VIN, so plugging in a laptop as well is fine, but check yours before doing it (see [design notes](docs/design-notes.md#10-on-board-5-v-supply)).
- **Night-time drain.** The ESP32 draws tens of mA from the battery around the clock. Firmware should deep-sleep when the panel is dark. This matters more with a small pack (see [Choosing a battery](#choosing-a-battery)).
- **Feedback trace near the switch node.** The FB trace runs parallel to the switch node near U1, as in v1.0. It works, but moving it would reduce noise coupling.

## Roadmap

- [x] Schematic, ERC clean
- [x] Footprints, placement, routing, DRC clean
- [x] Reproducible fabrication outputs (`scripts/export.sh`)
- [x] v1.0 design review ([findings](docs/design-notes.md#v10-design-review))
- [x] v1.1: buck diode, shunts, fuse, INA226 footprint, shunt value ([changes](#revision-history))
- [x] 3D-printable enclosure ([enclosure/](enclosure/README.md))
- [x] Lid art: Nihang, Sikh Empire sun and Indo-Persian border stencils, two-colour print
- [x] Battery tray for a 3S 18650 pack, so the kit is portable ([choosing a battery](#choosing-a-battery))
- [x] v1.2: ready to order (power inductor, DevKit sockets, screw terminals, rated parts, JLCPCB files)
- [x] v1.3: on-board 5 V supply, fail-safe setpoint
- [ ] Order and assemble v1.3, print and test-fit the enclosure
- [ ] Firmware: INA226 and MCP4131 drivers, perturb-and-observe MPPT loop, Wi-Fi/serial telemetry
- [ ] Bench validation: efficiency vs. load, MPPT tracking under a simulated irradiance sweep
- [ ] Publish logged test data and plots

## License

[MIT](LICENSE) © 2026 Pendu1699
