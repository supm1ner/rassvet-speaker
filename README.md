# Rassvet Smart Speaker (`rassvet-speaker`)

Industrial design, parametric Blender 3D CAD, electronics architecture, and DFM manufacturing plan for a compact desktop smart speaker & hub (`108 × 172 × 82 mm`) with an integrated **Qi2 15W** wireless charging bay.

## Preview Renders

| Front | Side | Back | Isometric |
| :---: | :---: | :---: | :---: |
| ![Front](renders/view_front.png) | ![Side](renders/view_side.png) | ![Back](renders/view_back.png) | ![Isometric](renders/view_iso.png) |

## Repository Structure

```text
rassvet-speaker/
├── assets/
│   ├── generate_screen_ui.py   # Procedural 1024x1024 UI texture generator
│   └── screen_ui.png           # Rendered front display UI texture
├── cad/
│   ├── build_speaker.py        # Parametric Blender 5.3 CAD & Cycles render script
│   ├── rassvet_speaker.blend   # Native Blender scene
│   ├── rassvet_speaker.glb     # glTF binary export for web/3D viewers
│   ├── rassvet_speaker.stl     # Full assembled STL (in mm)
│   └── 3d_print/               # 11 separate print-ready STL parts (in mm, Z=0 bed-oriented)
├── docs/
│   ├── 3d_printing.md          # Slicer settings, part list, print orientation & assembly guide
│   ├── electronics.md          # SoC, Audio/DSP, Qi2/MagSafe PD power tree, PCB partitioning, BOM
│   └── manufacturing.md        # Injection molding DFM, assembly sequence, tooling & COGS
├── renders/
│   ├── view_front.png
│   ├── view_side.png
│   ├── view_back.png
│   └── view_iso.png
└── README.md
```

## Regenerating the 3D Model & Renders

Requires **Blender 5.x** (e.g. `org.blender.Blender` via Flatpak):

```bash
python3 assets/generate_screen_ui.py
flatpak run org.blender.Blender --background --python cad/build_speaker.py
```

## Engineering & 3D Printing Documentation

- **[3D Printing Guide (`cad/3d_print/`)](docs/3d_printing.md)** — 11 separate STL parts in millimeters (hollowed shell, cradle with cable channel, MagSafe ring/pad, slim bezel, slotted backplate, collars, D-shaft knobs) ready for Bambu Studio / PrusaSlicer / OrcaSlicer.
- **[Electronics & Hardware Architecture](docs/electronics.md)** — Rockchip RK3566 compute, TI TAS5825M Class-D DSP + 45 mm driver & passive radiator, 4.0" 720×720 IPS touch display, 4-board PCB partitioning, USB-C PD + MagSafe/Qi2 15W power budget, and BOM.
- **[Manufacturing & DFM Plan](docs/manufacturing.md)** — Mineral-speckled ABS/PC & tangerine U-cradle tooling, 6-station assembly sequence, EOL acoustic/Qi2 QC tests, NRE tooling budget, and unit COGS at 1k/10k/50k volume.
