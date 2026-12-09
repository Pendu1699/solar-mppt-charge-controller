# Design notes

Engineering notes for the solar MPPT charge controller: operating limits, component calculations, and the v1.0 design review that led to v1.1, v1.2 and v1.3. See the [README](../README.md) for an overview.

## Operating limits

| Parameter | Limit | Set by |
|---|---|---|
| Panel open-circuit voltage | ≤ 33 V | F1 PTC rating (33 V). The INA226 bus input allows 36 V and the LM2596 40 V. Fine for any "12 V" panel (V<sub>oc</sub> ≈ 21–23 V). |
| Panel input current | ≤ 2 A continuous | F1 hold current (trips at 4 A). About 35 W at a 17 V MPP. |
| Output current | ≤ 3 A | LM2596 rating, 1N5822 (3 A). L1 saturates at 4 A. |
| Measurable current | ±4.1 A | 81.92 mV INA226 full scale ÷ 20 mΩ shunt (v1.0: 0.82 A with 0.1 Ω) |
| Logic supply | 3.3 V from ESP32 DevKit | No on-board regulator yet |

## Output setpoint vs. digipot code

The LM2596-ADJ regulates its `FB` pin to V<sub>ref</sub> = 1.23 V. R1 (100 kΩ) is the top of the divider. Since v1.3 the bottom leg is R6 (9.1 kΩ) in series with the MCP4131, wired as a rheostat between P0A and the grounded wiper P0W:

```
R_AW(n) = (128 − n)/128 · 10 kΩ + R_wiper (≈ 75 Ω),   n = 0 … 128

V_out(n) = 1.23 V · (1 + 100 kΩ / (9.1 kΩ + R_AW(n)))
```

| Code n | R<sub>AW</sub> | V<sub>out</sub> |
|---|---|---|
| 128 | 75 Ω | 14.6 V (ceiling) |
| 120 | 0.70 kΩ | 13.8 V |
| 112 | 1.33 kΩ | 13.0 V |
| 96 | 2.58 kΩ | 11.8 V |
| 64 (power-up) | 5.08 kΩ | 9.9 V |
| 0 | 10.08 kΩ | 7.6 V |

Implications:

- **The setpoint can't go above about 14.6 V.** R_AW can't fall below the wiper resistance, so R1 and R6 set a hard ceiling. With the LM2596's ±2 % reference tolerance it is 14.3–14.9 V, which suits 12 V lead-acid and 4S LiFePO₄. Firmware should still stop at the battery's own absorption voltage.
- **The board powers up safe.** The MCP4131 starts at mid-scale (n = 64), about 9.9 V, below a 12 V battery, so the converter does not charge until firmware raises the setpoint. If the pot is unpowered or its terminals go high-impedance, R<sub>AW</sub> rises and the output falls toward the LM2596's minimum. v1.2 and earlier had the pot alone in the bottom leg, which powered up at about 25 V.
- **Each step near the top is about 0.1 V**, and steps grow larger at low codes. Firmware should clamp `n` to a window, for example 96–128, so a runaway perturb-and-observe loop stays near the battery voltage.
- v1.2 and earlier versions of this table used R<sub>WB</sub> for the P0A–P0W resistance. The wiper-to-A resistance is R<sub>AW</sub>, which falls as the code rises, so the code numbers in those tables ran the wrong way.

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

## v1.0 design review

These findings come from reading the v1.0 netlist against the LM2596 and INA226 datasheet reference circuits. The PCB matched the schematic, so DRC passed. The errors were in the schematic itself. Each section ends with what v1.1 or v1.2 changed.

### 1. Freewheel diode on the wrong node (critical)

Netlist: `Net-(U1-OUT) = {U1.2, L1.2}` and `VOUT = {L1.1, D2.K, C2, …}`.

In a buck converter the catch diode must clamp the **switch node**, between U1 OUT and the inductor input. While the switch is off, inductor current then flows through the diode. In v1.0 the diode sits after L1. The switch node has no current path, it rings to a large negative voltage at every turn-off, and U1 is likely to fail.

**Fixed in v1.1:** the D2 cathode is on the switch node and the anode on GND. In the schematic, L1 moved one grid step right so D2 hangs directly off the U1 OUT → L1 wire. On the PCB, D2 sits parallel to L1 with a 1.5 mm stub off the switch-node trace. The anode lands on the B.Cu GND pour.

### 2. Shunt resistors bypassed (critical)

Netlist: `PANEL_SENSE = {R2.2, U3.Vin-}` and `LOAD_SENSE = {R3.2, U4.Vin-}`.

Nothing else connects to either sense net. Each shunt sits across its own INA226 inputs, but the load current runs directly from `PANEL_IN` to U1 VIN and from `VOUT` to J2. The INA226 sees 0 V across the shunt and reports about 0 A.

**Fixed in v1.1:** each shunt is now in the power path.
- Panel side: `PANEL_IN → R2 → PANEL_SENSE → U1 VIN, C1`. R2 moved in-line between D1 and C1.
- Output side: `VOUT → R3 → LOAD_SENSE → J2`. R3 was rotated so current enters at the top pad and leaves toward J2.

The power path is 1.5 mm copper. Each INA226 gets separate 0.3 mm Kelvin traces from the shunt pads. One leg of each pair drops to B.Cu briefly so the pair doesn't cross. Vbus (pin 8) now sits on the load side of each shunt, so it reports the voltage the converter or load actually sees.

### 3. Fuse shorted (major)

Netlist: `SOLAR_POS = {J1.1, F1.1, F1.2, D1.A}`. A wire joins both sides of F1, and the `FUSE_OUT` label on D1's anode is dangling, which is the single ERC error.

**Fixed in v1.1:** the bypass wire and copper are gone: `F1.2 → FUSE_OUT → D1.A`. ERC is now clean. Choose a fuse rated for about 1.25× the panel I<sub>sc</sub>, 3.15 A max for the 1N5822.

### 4. INA226 footprint (major)

U3 and U4 use `Package_SO:SOIC-10_3.9x4.9mm_P1mm`. The INA226 is available only in VSSOP-10 (DGS): 3 × 3 mm with 0.5 mm pitch.

**Fixed in v1.1:** `Package_SO:MSOP-10_3x3mm_P0.5mm`, which uses the same 3 × 3 mm, 0.5 mm-pitch land pattern as the INA226 DGS package. The library pads sit 0.15 mm apart, so these two footprints carry a 0.15 mm local clearance and the board minimum is 0.15 mm. The 0.2 mm netclass clearance still governs everything else. Pin escapes use 0.2 mm stubs.

### 5. Shunt value vs. current range (minor)

INA226 full scale is ±81.92 mV. With 0.1 Ω the limit is 0.82 A, well below the 3 A the converter can deliver.

**Fixed in v1.1:** 20 mΩ, 1 W, 2512 gives a 4.1 A full scale and 0.18 W dissipation at 3 A. The shunt-voltage LSB is 2.5 µV ÷ 0.02 Ω = 125 µA.

### 6. ESP32 header geometry (minor)

J3 is `PinHeader_2x15_P2.54mm`, two rows 2.54 mm apart. An ESP32 DevKit's two pin rows are roughly 23–26 mm apart, depending on the board variant, so the DevKit cannot plug in directly.

**Fixed in v1.2:** J3 is now the project footprint `mppt:ESP32_DevKit_V1_30pin_Socket`: two 1×15 female sockets 25.4 mm apart for the 30-pin DOIT ESP32 DevKit V1. The `Conn_02x15_Odd_Even` symbol stays, with odd pins on the DevKit's left row and even pins on its right row, counted from the antenna end. The existing signal assignment already matched the DevKit pinout (D23 = MOSI, D22 = SCL, D21 = SDA, D18 = SCK, D5 = CS, 3V3), but the ground pins did not:

- J3 pin 29 was tied to GND. On the DevKit, that pin is **VIN**, the USB 5 V rail, so plugging the DevKit in would have shorted USB 5 V to ground. It is now unconnected.
- J3 pin 3 (GPIO36/VP on the DevKit) was tied to GND. It is now unconnected.
- J3 pin 27 is the DevKit's left-row GND, and it now connects to GND.

The DevKit sits on 8.5 mm sockets, its USB end at the board's back edge. The footprint's courtyard covers only the sockets, so low SMD parts such as C4 can sit under the DevKit.

### 7. Housekeeping

- **Fixed in v1.1:** the mounting holes are annotated `H1`–`H4`, marked board-only and excluded from the BOM, so the schematic-parity check passes.
- **Fixed in v1.2:** every part has an `MPN` field, and the SMD parts JLCPCB places have an `LCSC` field. `export.sh` writes a JLCPCB BOM and CPL alongside the full BOM.

### 8. Buck inductor footprint (major, found in the v1.1 pre-order check)

L1 used `L_Axial_L11.0mm_D4.5mm` (Fastron MECC size). A 100 µH axial choke that small is rated for a few hundred mA, while this converter carries 1–3 A, so it would saturate and the LM2596 would run into its current limit.

**Fixed in v1.2:** a 13.5 × 12.6 mm molded power inductor, TAI-TECH TMPA1265SP-101MN-D (100 µH, I<sub>sat</sub> 4 A, 140 mΩ DCR, LCSC C357118), on the project footprint `mppt:L_TaiTech_TMPA1265_13.5x12.5mm`. It sits on the left edge next to D2, with the 1.5 mm switch-node and `VOUT` traces re-routed to it. Ripple at a 17 V input, 13.4 V output and 150 kHz is about (17 − 13.4) · (13.4 / 17) / (150 kHz · 100 µH) ≈ 0.19 A peak-to-peak, so the peak current stays well under I<sub>sat</sub> at the full 3 A.

### 9. Part ratings (minor)

- **F1** was just "Fuse". It is now a 2 A hold / 4 A trip, 33 V 1812 PTC (LUTE 1812L200/33GR, LCSC C18198343). The 33 V rating sets the panel V<sub>oc</sub> limit above.
- **C1** sees the panel voltage, so it is now rated 50 V, on an 8 × 11.5 mm footprint. **C2** is rated 35 V. Both are low-ESR.

### 10. On-board 5 V supply

**Added in v1.3.** In v1.2 the ESP32, the digipot and both INA226s were powered only from the DevKit's USB. With no laptop plugged in, the digipot was unpowered and the LM2596 setpoint was undefined.

U5 is a TI LMR50410XDBVR (4–36 V in, 1 A, 700 kHz, PFM at light load, LCSC C2841056), wired to the datasheet's 5 V reference design:

- **Input:** `VOUT`, the battery side of the converter, tapped from the 1.5 mm `VOUT` trace by a via and run on B.Cu to C7 (4.7 µF 50 V X7R). The battery keeps it running when the panel is dark. EN is tied to VIN.
- **Output:** L2 is a 15 µH 6 × 6 mm shielded inductor (Sunlord SWPA6045S150MT, I<sub>sat</sub> 2.7 A). C8 is 22 µF 25 V X5R and C9 a 100 nF bootstrap capacitor. R4/R5 = 100 kΩ / 24 kΩ against the 1.0 V reference gives 1.0 · (1 + 100/24) ≈ 5.17 V.
- **Load:** `+5V` runs on B.Cu along the bottom and right edges to J3 pin 29, the DevKit's VIN. The DevKit's own AMS1117 makes 3.3 V, which comes back on J3 pin 30 to U2–U4, as before.
- **USB at the same time:** the DOIT DevKit and most clones have a Schottky diode between USB 5 V and VIN, so the two supplies can't fight. Check yours before plugging in a laptop with the battery connected: with the DevKit unplugged from the board and powered from USB, VIN should read about 4.7 V, not 5.0 V.
- **Measurement:** U5 draws from `VOUT` before R3, so the output-side INA226 reads the battery's net current (charge current minus the logic draw).

### Suggested additions

- ~~An on-board supply, so the board runs without USB power.~~ Done in v1.3: 5 V buck to the DevKit's VIN.
- TVS diode across the panel input.
- Wire the INA226 `ALERT` pins to ESP32 GPIOs for hardware over-current trip.
- Test points on `PANEL_IN`, the switch node, `VOUT`, `FB`, and GND.
- ~~A screw terminal or XT30 connector for solar and battery.~~ Done in v1.2: 5.08 mm screw terminals.
