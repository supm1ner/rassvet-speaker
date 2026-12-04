# Electronics & Hardware Architecture — Rassvet Smart Speaker

## 1. System Architecture

The **Rassvet Smart Speaker** is a compact desktop smart hub (`108 × 172 × 82 mm`) combining a front-facing square touchscreen, four tactile rotary controls, a rear-firing acoustic chamber, and an integrated **Qi2 15W magnetic wireless charging dock** in its open lower U-cradle.

```mermaid
flowchart LR
    USBC["USB-C PD 3.0 (30W-45W)"] --> PD["TPS65987D PD Controller"]
    PD -->|"15V Rail"| QI2["Qi2 15W TX (P9242-R) + NTC (Base PCB-4)"]
    PD -->|"15V -> 12V Buck"| AMP["TI TAS5825M Class-D DSP Amp"]
    PD -->|"15V -> PMIC RK809-5"| SOC["Rockchip RK3566 (2GB LPDDR4X / 16GB eMMC)"]

    SOC -->|"MIPI-DSI + I2C"| DISP["4.0in 720x720 IPS + GT911 Touch"]
    SOC -->|"I2S Audio"| AMP
    AMP -->|"10W RMS BTL"| SPK["45mm Neodymium Driver + Passive Radiator"]
    SOC -->|"I2S"| MIC["2x MEMS Mic Array (SPH0645LM4H)"]
    SOC -->|"GPIO / I2C"| ENC["2x Side + 2x Rear Rotary Encoders"]
    SOC -->|"SDIO / UART"| WIFI["Wi-Fi 5 + BT 5.0 + Thread/Matter (ESP32-C6)"]
```

---

## 2. PCB Partitioning

Because the lower half of the industrial design is an open U-cradle (`8 mm` side legs, `9 mm` base deck), the electronics are partitioned across **four interconnected PCBs**:

| Board ID | Name | Dimensions | Layers / Finish | Key Components | Interconnect |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PCB-1** | Main Compute & Audio | `80 × 56 mm` | 6-layer FR4, ENIG | RK3566, LPDDR4X, eMMC, RK809-5 PMIC, TAS5825M, Wi-Fi/BT | Board-to-board & FPC |
| **PCB-2** | Rear I/O & Controls | `76 × 48 mm` | 4-layer FR4, ENIG | USB-C receptacle, TPS65987D PD, 2× rear encoders, ESD | 24-pin 0.5 mm FPC to PCB-1 |
| **PCB-3L / 3R** | Side Encoder Boards | `22 × 22 mm` | 2-layer FR4, HASL | Left/Right EC11/magnetic rotary encoders + push switch | 6-pin JST-SH / FPC to PCB-1 |
| **PCB-4** | Base MagSafe/Qi2 TX Dock | `Ø 50 mm` | 4-layer FR4, 2 oz Cu | P9242-R Qi2 controller, resonant caps, NTC, MPP magnetic coil | Shielded 10-pin FPC routed through `3.4 × 4.4 mm` channel in right orange leg |

> [!TIP]
> Routing the MagSafe/Qi2 power + I²C telemetry FPC through the internal `3.4 × 4.4 mm` channel inside the `8 × 82 mm` right-hand orange leg avoids visible external wires and keeps the charging dock flush inside the lower bay.

---

## 3. Bill of Materials (Core Electronics)

| Subsystem | Part / Spec | Qty | Role / Rationale | Est. Unit Cost @ 10k |
| :--- | :--- | :---: | :--- | :---: |
| **SoC** | Rockchip RK3566 (Quad A55, 1.8 GHz) | 1 | Smooth 60 fps UI, Linux audio stack, local wake-word | \$8.50 |
| **Memory** | 2 GB LPDDR4X + 16 GB eMMC 5.1 | 1 | Fast boot, OTA A/B partitions | \$6.80 |
| **PMIC** | RK809-5 | 1 | Integrated bucks/LDOs + audio codec interface | \$2.10 |
| **Wireless** | AP6256 (Wi-Fi 5 + BT 5.0) + ESP32-C6 | 1+1 | Dual-band Wi-Fi + Thread/Matter border router | \$4.20 |
| **Display** | 4.0" 720×720 IPS TFT + GT911 Touch | 1 | Square aspect ratio matching front bezel (`88 × 78 mm` active) | \$14.50 |
| **Audio Amp** | TI TAS5825M (I²S Class-D + DSP) | 1 | Integrated 15-band EQ, DRC, speaker thermal protection | \$1.95 |
| **Driver** | Custom 45 mm 4 Ω 10 W Neodymium | 1 | Compact high-excursion full-range transducer | \$3.40 |
| **Passive Rad.** | 52 × 32 mm Racetrack Passive Radiator | 1 | Tuned to `~95 Hz` for bass extension without port noise | \$1.20 |
| **Mics** | Knowles SPH0645LM4H (I²S MEMS) | 2 | Far-field voice pickup with hardware mute switch | \$1.30 |
| **USB-C PD** | TI TPS65987D + USB-C 24-pin | 1 | Negotiates `15V / 2A` (30W) or `20V / 2.25A` (45W) | \$2.35 |
| **Qi2 TX** | Renesas P9242-R + WPC MPP Coil + Ferrite | 1 | 15W magnetic wireless charging for earbuds/phones | \$4.10 |
| **Encoders** | Bourns PEC11R / Magnetic Hall (2× side, 2× rear) | 4 | Detented rotary + push actuation | \$3.20 |
| **Passives/PCB** | 4 PCBs, FPCs, connectors, TVS/ESD | Set | Full interconnect & protection | \$6.50 |
| **Total BOM (Electronics)** | | | | **~\$60.10** |

*(Note: For a cost-optimized non-Linux version focused purely on smart-home timer/speaker/BLE audio, replacing RK3566 + LPDDR4X + eMMC with an **ESP32-P4 + ESP32-C6** reduces electronics BOM by ~\$11–13.)*

---

## 4. Power Budget & Thermal Design

- **Input**: `15 V / 2.0 A` (`30 W` nominal, `45 W` peak USB-C PD).
- **Power Breakdown**:
  - Qi2 Wireless Dock: up to `18.5 W` input (`15 W` delivered to device, ~81% efficiency).
  - Display Backlight (at 500 nits) + SoC: `3.5 W` typical, `6.5 W` peak.
  - Audio Amplifier (TAS5825M @ 10 W RMS music): `2.5 W` average, `11 W` transient peaks.
  - **Total Peak**: `~36 W` (handled comfortably by `45 W` USB-C PD adapter).
- **Thermal Path**:
  - SoC and PMIC couple via `1.5 mm` silicone thermal pad (`6 W/m·K`) to an internal stamped aluminum spreader (`60 × 50 × 1.5 mm`) positioned behind the upper grille slots.
  - The Qi2 coil in the bottom deck uses a `0.5 mm` nanocrystalline ferrite shield to prevent eddy-current heating in the aluminum base foot ring, plus an NTC thermistor (`10 kΩ`) directly under the white charging pad to throttle power above `42 °C`.

---

## 5. Acoustic Chamber Design

- **Net Internal Volume**: `~0.38 L` sealed acoustic cavity inside the upper speckled-grey shell (isolated from the front display and main PCB by an internal ABS baffle wall with EPDM foam gaskets).
- **Rear Grille**: 11 vertical slots (`2.6 × 19 mm` each, `~540 mm²` total area, >55% open ratio) backed by acoustically transparent hydrophobic woven mesh.
- **Tuning**: Sealed + passive radiator alignment targets `-3 dB` at `~92 Hz`, eliminating port turbulence at high volume.
