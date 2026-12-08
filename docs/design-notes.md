# Design notes

Engineering notes for the solar MPPT charge controller: operating limits, component calculations, and the Rev A design review that led to Rev B. See the [README](../README.md) for an overview.

## Operating limits

| Parameter | Limit | Set by |
|---|---|---|
| Panel open-circuit voltage | ≤ 36 V | INA226 bus-voltage maximum (36 V). The LM2596 allows 40 V. |
| Output current | ≤ 3 A | LM2596 rating, 1N5822 (3 A) |
| Measurable current | ±4.1 A | 81.92 mV INA226 full scale ÷ 20 mΩ shunt (Rev A: 0.82 A with 0.1 Ω) |
| Logic supply | 3.3 V from ESP32 DevKit | No on-board regulator yet |

## Output setpoint vs. digipot code

The LM2596-ADJ regulates its `FB` pin to V<sub>ref</sub> = 1.23 V. R1 (100 kΩ) is the top of the divider. The bottom leg is the MCP4131 between P0A and the grounded wiper P0W:

```
R_WB(n) = n/128 · 10 kΩ + R_wiper (≈ 75 Ω),   n = 0 … 128

V_out(n) = 1.23 V · (1 + 100 kΩ / R_WB(n))
```

| Code n | R<sub>WB</sub> | V<sub>out</sub> |
|---|---|---|
| 128 | 10.08 kΩ | 13.4 V |
| 120 | 9.45 kΩ | 14.3 V |
| 110 | 8.67 kΩ | 15.4 V |
| 96 | 7.58 kΩ | 17.5 V |
| 64 | 5.08 kΩ | 25.5 V |

Implications:

- **The lowest output setpoint is about 13.4 V.** That suits 12 V lead-acid and 4S LiFePO₄ charging (13.6–14.6 V) but rules out lower-voltage batteries.
- **The setpoint response is nonlinear.** Each step is about 0.1 V near 14 V but much larger at low codes. Firmware should clamp `n` to a safe window, for example 100–128, so a runaway perturb-and-observe loop cannot drive the output toward V<sub>in</sub>.
- **The MCP4131 powers up at mid-scale (n = 64, about 25 V setpoint).** Until firmware writes a code, the converter tries to push the output well above a 12 V battery. In Rev B, add a series resistor or swap R1 and the pot so the default fails low.

## MPPT approach

The LM2596 is a voltage-mode regulator, so MPPT here works by moving the output voltage setpoint. With a battery on the output, raising the setpoint draws more current from the panel, which pulls the panel's operating voltage down its I–V curve. The firmware loop:

```
loop every T (≈ 100–500 ms, long enough for the converter to settle):
    P = INA226_panel.power()
    if P < P_prev: direction = -direction
    n = clamp(n + direction · step, N_MIN, N_MAX)
    MCP4131.write(n)
    P_prev = P
```

The output-side INA226 provides P<sub>out</sub> for efficiency logging and a charge-current limit.

## Rev A design review

These findings come from reading the Rev A netlist against the LM2596 and INA226 datasheet reference circuits. The PCB matched the schematic, so DRC passed. The errors were in the schematic itself. Each section ends with what Rev B changed.

### 1. Freewheel diode on the wrong node (critical)

Netlist: `Net-(U1-OUT) = {U1.2, L1.2}` and `VOUT = {L1.1, D2.K, C2, …}`.

In a buck converter the catch diode must clamp the **switch node**, between U1 OUT and the inductor input. While the switch is off, inductor current then flows through the diode. In Rev A the diode sits after L1. The switch node has no current path, it rings to a large negative voltage at every turn-off, and U1 is likely to fail.

**Fixed in Rev B:** the D2 cathode is on the switch node and the anode on GND. In the schematic, L1 moved one grid step right so D2 hangs directly off the U1 OUT → L1 wire. On the PCB, D2 sits parallel to L1 with a 1.5 mm stub off the switch-node trace. The anode lands on the B.Cu GND pour.

### 2. Shunt resistors bypassed (critical)

Netlist: `PANEL_SENSE = {R2.2, U3.Vin-}` and `LOAD_SENSE = {R3.2, U4.Vin-}`.

Nothing else connects to either sense net. Each shunt sits across its own INA226 inputs, but the load current runs directly from `PANEL_IN` to U1 VIN and from `VOUT` to J2. The INA226 sees 0 V across the shunt and reports about 0 A.

**Fixed in Rev B:** each shunt is now in the power path.
- Panel side: `PANEL_IN → R2 → PANEL_SENSE → U1 VIN, C1`. R2 moved in-line between D1 and C1.
- Output side: `VOUT → R3 → LOAD_SENSE → J2`. R3 was rotated so current enters at the top pad and leaves toward J2.

The power path is 1.5 mm copper. Each INA226 gets separate 0.3 mm Kelvin traces from the shunt pads. One leg of each pair drops to B.Cu briefly so the pair doesn't cross. Vbus (pin 8) now sits on the load side of each shunt, so it reports the voltage the converter or load actually sees.

### 3. Fuse shorted (major)

Netlist: `SOLAR_POS = {J1.1, F1.1, F1.2, D1.A}`. A wire joins both sides of F1, and the `FUSE_OUT` label on D1's anode is dangling, which is the single ERC error.

**Fixed in Rev B:** the bypass wire and copper are gone: `F1.2 → FUSE_OUT → D1.A`. ERC is now clean. Choose a fuse rated for about 1.25× the panel I<sub>sc</sub>, 3.15 A max for the 1N5822.

### 4. INA226 footprint (major)

U3 and U4 use `Package_SO:SOIC-10_3.9x4.9mm_P1mm`. The INA226 is available only in VSSOP-10 (DGS): 3 × 3 mm with 0.5 mm pitch.

**Fixed in Rev B:** `Package_SO:MSOP-10_3x3mm_P0.5mm`, which uses the same 3 × 3 mm, 0.5 mm-pitch land pattern as the INA226 DGS package. The library pads sit 0.15 mm apart, so these two footprints carry a 0.15 mm local clearance and the board minimum is 0.15 mm. The 0.2 mm netclass clearance still governs everything else. Pin escapes use 0.2 mm stubs.

### 5. Shunt value vs. current range (minor)

INA226 full scale is ±81.92 mV. With 0.1 Ω the limit is 0.82 A, well below the 3 A the converter can deliver.

**Fixed in Rev B:** 20 mΩ, 1 W, 2512 gives a 4.1 A full scale and 0.18 W dissipation at 3 A. The shunt-voltage LSB is 2.5 µV ÷ 0.02 Ω = 125 µA.

### 6. ESP32 header geometry (minor)

J3 is `PinHeader_2x15_P2.54mm`, two rows 2.54 mm apart. An ESP32 DevKit's two pin rows are roughly 23–26 mm apart, depending on the board variant, so the DevKit cannot plug in directly.

**Still open (Rev C):** use two `PinSocket_1x15` footprints at the spacing of the chosen DevKit, and update the schematic pin mapping to match its pinout.

### 7. Housekeeping

- **Fixed in Rev B:** the mounting holes are annotated `H1`–`H4`, marked board-only and excluded from the BOM, so the schematic-parity check passes.
- Fill in the datasheet and manufacturer part number fields so the BOM can be ordered directly.

### Suggested Rev B additions

- An on-board 3.3 V supply, either a small buck or LDO from `VOUT`, so the board runs without USB power.
- TVS diode across the panel input.
- Wire the INA226 `ALERT` pins to ESP32 GPIOs for hardware over-current trip.
- Test points on `PANEL_IN`, the switch node, `VOUT`, `FB`, and GND.
- A screw terminal or XT30 connector for solar and battery. A 2.54 mm header is rated for about 3 A at most.
