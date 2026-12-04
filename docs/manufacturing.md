# Manufacturing & DFM Plan — Rassvet Smart Speaker

## 1. Mechanical Architecture & Materials

The enclosure is designed for **high-volume injection molding** combined with minimal CNC/stamped aluminum accents, eliminating complex 5-axis machining on the main body.

| Part | Material & Process | Finish / Texture | Wall Thickness | Key Tooling Notes |
| :--- | :--- | :--- | :---: | :--- |
| **Shell_Top** (Upper Housing) | **ABS/PC + 15% Mineral/Speckle Masterbatch** (Injection Molded) | Matte fine EDM texture (**VDI 27**) + debossed 4-petal top logo (`0.6 mm` relief) | `2.4 mm` | 1-cavity or 2-cavity mold with **2 side-actions (sliders)** for left/right encoder bores (`Ø24 mm`). Draft angle `≥ 1.5°`. |
| **Shell_Bottom** (Lower U-Cradle) | **Textured Tangerine ABS/PC** (RAL 2004 / Pantone 1655C, Injection Molded) | Matte soft-touch or **VDI 30** fine bead-blast | `2.5 mm` | Molded as a 2-piece split (main U-body + snap/ultrasonic lower deck cover) so the **Qi2 coil + FPC channel** can be dropped in cleanly. |
| **Display_Bezel** | **PC + 10% Glass Fiber** (Black, Injection Molded) | Satin matte black slim `2.2 mm` bezel (`92 × 87.5 mm` outer) + optical bonding recess | `1.8 mm` | Front glass (`1.1 mm` aluminosilicate) bonded with OCA/liquid silicone adhesive. |
| **Backplate_Panel** | **ABS/PC** (Charcoal Black, Injection Molded) | Matte **VDI 24** (`92 × 87.5 mm`), 11 vertical grille slots molded straight-pull | `2.2 mm` | Straight-pull mold; acoustic mesh heat-staked onto inner face. |
| **Side_Collars & Base_Foot_Ring** | **6063-T5 Aluminum** (CNC turned or progressive stamped + CNC skim) | Clear anodized satin silver | `1.5 mm` | Base ring has an inset **1.5 mm Shore 60A silicone non-slip ring** hiding the 4× M2.5 Torx assembly screws. |
| **Knobs (2× Side, 2× Rear)** | **ABS core + TPE soft-touch overmold** (or anodized Al cap) | Matte black tactile grip | `2.0 mm` | Press-fit D-shaft (`6 mm`) onto rotary encoders. |

---

## 2. Assembly Sequence (DFM)

The speaker is engineered for **< 4.5 minutes** final assembly time on a 6-station line with zero glue required for structural joints:

1. **Sub-Assembly A (Lower Qi2 Dock)**:
   - Place `PCB-4` (Qi2 TX + NTC) and MPP ferrite/coil into `Shell_Bottom` lower deck.
   - Route the 10-pin shielded FPC up through the right leg channel.
   - Snap/ultrasonically weld the white `Qi_Pad_Surface` + silver `Qi_Pad_Ring` flush into the bay floor.
2. **Sub-Assembly B (Front Display)**:
   - Optically bond 4.0" IPS + touch panel to cover glass inside `Display_Bezel`.
   - Attach `PCB-1` (Main Compute/Audio) to rear bosses of `Display_Bezel` via 4× M2.0 screws; connect MIPI-DSI & Touch FPCs.
3. **Sub-Assembly C (Acoustic & Rear I/O)**:
   - Heat-stake hydrophobic acoustic mesh behind the 11 grille slots on `Backplate_Panel`.
   - Mount `45 mm` speaker driver + `52 × 32 mm` passive radiator onto internal acoustic baffle with EPDM gasket.
   - Mount `PCB-2` (USB-C PD + 2× rear encoders) onto `Backplate_Panel` and press-fit rear knobs.
4. **Final Integration**:
   - Insert `PCB-3L / 3R` side encoder boards into `Shell_Top` internal bosses; connect to `PCB-1`.
   - Slide Sub-Assembly B into `Shell_Top` front opening (snap-fit + perimeter silicone seal).
   - Mate `Shell_Top` to `Shell_Bottom` using **4× M2.5 stainless Torx screws** driven upward from the bottom through the base deck, plus 2 alignment pins.
   - Route and lock Qi2 FPC into `PCB-1`, connect speaker harness, and close `Backplate_Panel` (4× hidden M2.0 screws behind rubber/silicone rear knob caps or internal latches).
   - Apply `Base_Foot_Ring` + die-cut silicone foot pad (with laser-etched regulatory markings & serial QR).

---

## 3. Tolerances & Quality Control

- **Split-line gap (`Shell_Top` ↔ `Shell_Bottom`)**: `0.15 mm ± 0.08 mm` (stepped tongue-and-groove lip hides minor mold shrinkage differences between speckled grey and tangerine ABS/PC).
- **Display Bezel protrusion**: `3.5 mm ± 0.15 mm` uniform perimeter reveal.
- **Acoustic Seal Test**: 100% end-of-line (EOL) pressure-decay leak test on the upper `0.38 L` acoustic chamber (`< 5 Pa/s` drop) + swept-sine THD check (`< 1.5%` @ 1 kHz, 1 W).
- **Qi2 Dock EOL Test**: Automated golden-receiver load test verifying `15 W` handshake, foreign object detection (FOD), and thermal throttle at `42 °C`.

---

## 4. Tooling & Unit Economics (Estimates)

### NRE & Tooling Capex (One-Time)
- Injection Molds (5× multi-cavity/slider steel P20/H13 tools): **~\$48,000**
- Stamping/CNC fixtures (aluminum rings, heatsinks, acoustic jigs): **~\$8,500**
- Certifications (CE, FCC Part 15B/C, Qi2 WPC BPP/MPP, UL/IEC 62368-1): **~\$28,000**
- **Total NRE**: **~\$84,500**

### COGS Breakdown by Volume

| Cost Item | 1,000 units (Pilot) | 10,000 units | 50,000 units |
| :--- | :---: | :---: | :---: |
| **Electronics BOM** (`docs/electronics.md`) | \$74.00 | \$60.10 | \$51.50 |
| **Enclosure, Metal, Acoustics & Packaging** | \$19.50 | \$13.20 | \$10.40 |
| **SMT + Final Assembly & EOL Test** | \$11.00 | \$6.80 | \$5.20 |
| **Total Ex-Works COGS** | **\$104.50** | **\$80.10** | **\$67.10** |

At `10k+` volume, a target retail price of **\$179–\$199** yields a healthy `55–60%` gross margin.
