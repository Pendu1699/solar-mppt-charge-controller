# Solar MPPT Charge Controller

An ESP32-controlled solar charge controller on a custom two-layer PCB. An LM2596 buck converter does the power conversion, a digital potentiometer in its feedback loop lets the ESP32 adjust its operating point, and two INA226 power monitors measure the panel and output sides. The goal is a perturb-and-observe maximum power point tracking (MPPT) loop that logs efficiency data over Wi-Fi.

![KiCad 10](https://img.shields.io/badge/KiCad-10.0-314cb0?logo=kicad&logoColor=white)
![Layers](https://img.shields.io/badge/PCB-2%20layer%20%C2%B7%20106%20%C3%97%2072%20mm-2e7d32)
![DRC](https://img.shields.io/badge/DRC-0%20violations-2e7d32)
![Status](https://img.shields.io/badge/status-Rev%20B%20%C2%B7%20unbuilt-yellow)
![License](https://img.shields.io/badge/license-MIT-blue)

<p align="center">
  <img src="images/pcb-3d-angle.png" width="720" alt="3D render of the Rev B board">
</p>

> **Rev B** fixes the circuit errors found in the Rev A design review: the buck freewheel diode, both current shunts, the input fuse, and the INA226 footprint. It passes ERC, DRC and the schematic-to-PCB parity check with zero issues, but it has not been built or bench-tested yet. See the [revision history](#revision-history).

---

## Contents

- [How it works](#how-it-works)
- [Hardware](#hardware)
- [Repository layout](#repository-layout)
- [Building the outputs](#building-the-outputs)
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
```

1. **Power stage.** An LM2596S-ADJ (3 A, 150 kHz) steps the panel voltage down to the battery or load voltage.
2. **Control.** The LM2596 regulates `FB` to 1.23 V. The bottom leg of its feedback divider is an MCP4131 digital potentiometer wired as a rheostat, so the ESP32 can move the converter's setpoint over SPI in 129 steps.
3. **Sensing.** Two INA226 monitors on a shared I²C bus report bus voltage, shunt current and power on the panel side (`0x40`) and on the output side (`0x41`).
4. **MPPT.** Firmware runs a perturb-and-observe loop: step the digipot, read panel power, keep stepping in the same direction if power rose, reverse if it fell. Output-side readings give live conversion efficiency, η = P<sub>out</sub> / P<sub>in</sub>.

## Hardware

| Ref | Part | Role |
|---|---|---|
| U1 | LM2596S-ADJ (TO-263-5) | 3 A buck regulator |
| U2 | MCP4131-103 (DIP-8) | 10 kΩ, 7-bit SPI digipot in the feedback divider |
| U3, U4 | INA226 (VSSOP-10) | Panel-side and output-side V/I/P monitors |
| L1 | 100 µH | Buck inductor |
| D1 | 1N5822 | Reverse-polarity protection |
| D2 | 1N5822 | Buck freewheel diode |
| R2, R3 | 20 mΩ 2512, 1 W | Current shunts, in series with the panel input and the load output (±4.1 A range) |
| C1 / C2 | 100 µF / 220 µF | Input and output bulk capacitance |
| F1 | 1812 SMD fuse | Input overcurrent protection |
| J1–J4 | 2.54 mm headers | Solar in, load out, ESP32 DevKit, UART debug |

The full BOM is in [`hardware/fabrication/bom.csv`](hardware/fabrication/bom.csv). The schematic is available as a [PDF](docs/schematic.pdf) or an [SVG](images/schematic.svg).

**Board:** 105.6 × 72.0 mm, 2 layers, 1.6 mm FR-4, 1.5 mm power traces, GND pour, four M3 mounting holes. It passes ERC, DRC (0 violations, 0 unconnected) and the schematic-to-PCB parity check.

### ESP32 header (J3) signal map

| J3 pin | Signal | Connects to |
|---|---|---|
| 2 | `SPI_MOSI` | U2 SDI/SDO |
| 14 | `SPI_SCK` | U2 SCK |
| 16 | `SPI_CS` | U2 CS |
| 4 | `I2C_SCL` | U3, U4 SCL |
| 10 | `I2C_SDA` | U3, U4 SDA |
| 6 | `UART_TX` | J4 pin 1 |
| 30 | `+3.3V` | Logic supply, taken from the DevKit's 3V3 pin |
| 3, 28, 29 | `GND` | Ground |

The ESP32 GPIO assigned to each signal depends on how the DevKit is wired to J3. The firmware will define this mapping in one config header.

<details>
<summary><b>More renders</b></summary>

| Top | Bottom |
|---|---|
| ![top](images/pcb-3d-top.png) | ![bottom](images/pcb-3d-bottom.png) |

</details>

## Repository layout

```
.
├── hardware/
│   ├── kicad/solar-mppt-charge-controller/   KiCad 10 project (schematic + PCB)
│   └── fabrication/                          BOM, pick-and-place, generated gerbers
├── docs/
│   ├── schematic.pdf                         Printable schematic
│   └── design-notes.md                       Calculations, design decisions, review findings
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

To open the design, launch KiCad and open `hardware/kicad/solar-mppt-charge-controller/solar-mppt-charge-controller.kicad_pro`.

## Revision history

### Rev B (current)

A netlist review of Rev A against the LM2596 and INA226 datasheet reference circuits found errors that DRC could not catch, because the copper matched the schematic. The errors were in the schematic itself. Rev B fixes them in both the schematic and the layout. Details are in [design-notes.md](docs/design-notes.md#rev-a-design-review).

| # | Rev A problem | Rev B fix |
|---|---|---|
| 1 | 🔴 D2 freewheel diode on `VOUT`, so the switch node had no freewheel path | D2 moved to the switch node (U1 OUT / L1) and placed next to L1, anode to the GND pour |
| 2 | 🔴 Shunts R2 and R3 only connected to the INA226 inputs, so current bypassed them | Both shunts now carry the full current: `PANEL_IN → R2 → PANEL_SENSE → U1` and `VOUT → R3 → LOAD_SENSE → J2`, with Kelvin sense traces to each INA226 |
| 3 | 🟠 F1 fuse shorted by a wire | Bypass removed: `SOLAR_POS → F1 → FUSE_OUT → D1` |
| 4 | 🟠 INA226 on a SOIC-10 footprint, a package the part isn't sold in | Changed to the VSSOP-10 land pattern (`MSOP-10_3x3mm_P0.5mm`) |
| 5 | 🟡 0.1 Ω shunts capped measurement at 0.82 A | Changed to 20 mΩ, giving a ±4.1 A range |
| 7 | ⚪ Mounting holes showed `REF**` and failed the parity check | Annotated `H1`–`H4` and marked board-only |

Power-path traces touched by the fixes are 1.5 mm wide, matching the board's power net class. The INA226 Vbus pins now measure after the shunt, so they read the voltage the converter and the load actually see.

### Still open

- **J3 header geometry.** J3 is a 2×15 header with 2.54 mm row spacing, which doesn't match an ESP32 DevKit's row spacing. Fixing it depends on which DevKit is used, so it is planned for Rev C.
- **No on-board 3.3 V supply.** Logic power still comes from the DevKit's USB.
- **Feedback trace near the switch node.** The FB trace runs parallel to the switch node near U1, as in Rev A. It works, but moving it would reduce noise coupling.

## Roadmap

- [x] Schematic, ERC clean
- [x] Footprints, placement, routing, DRC clean
- [x] Reproducible fabrication outputs (`scripts/export.sh`)
- [x] Rev A design review ([findings](docs/design-notes.md#rev-a-design-review))
- [x] Rev B: buck diode, shunts, fuse, INA226 footprint, shunt value ([changes](#revision-history))
- [ ] Order and assemble Rev B
- [ ] Rev C: DevKit socket spacing, on-board 3.3 V supply so the board runs from the panel alone
- [ ] Firmware: INA226 and MCP4131 drivers, perturb-and-observe MPPT loop, Wi-Fi/serial telemetry
- [ ] Bench validation: efficiency vs. load, MPPT tracking under a simulated irradiance sweep
- [ ] Publish logged test data and plots

## License

[MIT](LICENSE) © 2026 Pendu1699
