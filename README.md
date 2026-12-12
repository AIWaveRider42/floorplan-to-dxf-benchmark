# Floor Plan, Sketch & Blueprint to Layered CAD (DXF / DWG) Benchmark

[![Hugging Face Dataset](https://img.shields.io/badge/🤗%20Dataset-floorplan--sketch--to--dxf--samples-blue)](https://huggingface.co/datasets/hfrun/floorplan-sketch-to-dxf-samples)
[![Hugging Face Space](https://img.shields.io/badge/🤗%20Live%20Inspector-dxf--layer--inspector-green)](https://huggingface.co/spaces/hfrun/dxf-layer-inspector)
[![License: Code Apache-2.0](https://img.shields.io/badge/Code-Apache%202.0-lightgrey)](LICENSE)
[![License: Data CC-BY-4.0](https://img.shields.io/badge/Data-CC--BY--4.0-orange)](LICENSE)

An open **image-to-CAD evaluation benchmark** and **DXF layer inspection toolkit** pairing 2D architectural floor plans, hand-drawn sketch photos, inverted scanned blueprints, and CNC mechanical profiles with production-ready **AutoCAD AC1021 (R2007) `.dxf` and `.dwg`** files.

- **Interactive Browser Viewer**: Toggle CAD layers, inspect native primitives, and overlay source drawings in the live Hugging Face Space → **[DXF Layer Inspector](https://huggingface.co/spaces/hfrun/dxf-layer-inspector)**
- **Hugging Face Mirror**: [`hfrun/floorplan-sketch-to-dxf-samples`](https://huggingface.co/datasets/hfrun/floorplan-sketch-to-dxf-samples)
- **Convert Your Own Drawings**: All layered `.dxf` / `.dwg` outputs in this benchmark were generated online using **[PixCAD](https://pixcad.app)** (free online image & PDF to layered CAD converter with overlay inspection and 2-point scale calibration, no sign up required).

---

## Why Semantically Layered CAD Matters

Standard raster-to-vector tracers (Potrace, Inkscape bitmap tracing, or generic online JPG-to-DXF converters) trace dark pixel boundaries into thousands of jagged, disconnected, single-layer polylines. That breaks downstream drafting and fabrication workflows:

| Engineering Requirement | Generic Bitmap Tracing | Layered Semantic CAD (This Benchmark) |
| --- | --- | --- |
| **Layer Architecture** | Single flat layer (`0` / `DEFAULT`) | Semantic layers (`WALLS`, `DOORS_WINDOWS`, `FURNITURE`, `DIMENSIONS`, `TEXT`) |
| **CAD Primitives** | Fragmented micro-segments | Native `LINE`, `ARC`, `CIRCLE`, and closed `LWPOLYLINE` entities |
| **Text & Dimensions** | Traced into non-editable outlines | Native editable AutoCAD `MTEXT` / `TEXT` entities |
| **Skewed Sketch Photos** | Traces shadows, desk edges, and graph grids | Orthographic rectification with clean background and grid removal |
| **Scale & Units** | Arbitrary pixel units | 2-point real-world scale calibration with `$INSUNITS` DXF headers |
| **CNC / Laser Profiles** | Open or double-traced strokes | Clean closed `LWPOLYLINE` contours + true `CIRCLE` holes |

---

## Benchmark Samples & Measured DXF Metrics

Every file under `samples/outputs/` is verified against the **AutoCAD AC1021 (R2007)** specification and parsed directly with `ezdxf`:

| Sample ID | Drawing Type | Format | Total Entities | Semantic Layers | Native Primitives |
| --- | --- | --- | ---: | --- | --- |
| `01_apartment_floor_plan` | 2-Bedroom Residential Architectural Floor Plan | `AC1021` (`.dxf` & `.dwg`) | **571** | `WALLS` (54), `DOORS_WINDOWS` (110), `FURNITURE` (326), `DIMENSIONS` (75), `TEXT` (6) | `LINE`: 555, `CIRCLE`: 7, `MTEXT`: 6, `ARC`: 3 |
| `02_hand_drawn_sketch_photo` | Angled Smartphone Photo of Hand-Drawn Grid-Paper Sketch | `AC1021` (`.dxf` & `.dwg`) | **280** | `WALLS` (28), `DOORS_WINDOWS` (64), `FURNITURE` (161), `DIMENSIONS` (21), `TEXT` (6) | `LINE`: 271, `MTEXT`: 6, `CIRCLE`: 2, `ARC`: 1 |
| `03_scanned_blueprint_elevation` | Inverted Scanned Blueprint House Elevation | `AC1021` (`.dxf` & `.dwg`) | **181** | `DEFAULT` (181) | `LINE`: 179, `ARC`: 2 |
| `04_office_layout_floorplan` | Small Commercial Office Floor Plan (Imperial) | `AC1021` (`.dxf` & `.dwg`) | **586** | `WALLS` (54), `DOORS_WINDOWS` (75), `FURNITURE` (410), `DIMENSIONS` (35), `TEXT` (12) | `LINE`: 557, `ARC`: 16, `MTEXT`: 12, `CIRCLE`: 1 |
| `05_cnc_mounting_bracket` | 2D Mechanical CNC Mounting Bracket Contour | `AC1021` (`.dxf` & `.dwg`) | **16** | `CONTOUR` (6), `DEFAULT` (10) | `CIRCLE`: 10, `LWPOLYLINE`: 6 |

### Visual Comparison: Source Drawing vs. Parsed DXF Output

| Sample | Input Drawing | Parsed DXF Vector Output (Color-Coded by Layer) |
| --- | :---: | :---: |
| **01. Residential Floor Plan** | ![Residential Floor Plan Input](samples/inputs/01_apartment_floor_plan.png) | ![Residential Floor Plan DXF](samples/previews/01_apartment_floor_plan_cad.png) |
| **02. Hand-Drawn Sketch Photo** | ![Hand-Drawn Sketch Input](samples/inputs/02_hand_drawn_sketch_photo.png) | ![Hand-Drawn Sketch DXF](samples/previews/02_hand_drawn_sketch_photo_cad.png) |
| **03. Scanned Blueprint Elevation** | ![Blueprint Elevation Input](samples/inputs/03_scanned_blueprint_elevation.png) | ![Blueprint Elevation DXF](samples/previews/03_scanned_blueprint_elevation_cad.png) |
| **04. Commercial Office Plan** | ![Office Floor Plan Input](samples/inputs/04_office_layout_floorplan.png) | ![Office Floor Plan DXF](samples/previews/04_office_layout_floorplan_cad.png) |
| **05. CNC Mounting Bracket** | ![CNC Bracket Input](samples/inputs/05_cnc_mounting_bracket.png) | ![CNC Bracket DXF](samples/previews/05_cnc_mounting_bracket_cad.png) |

---

## Repository Structure

```text
├── samples/
│   ├── inputs/          # 5 original test drawings (PNG)
│   ├── outputs/         # Converted AutoCAD AC1021 layered .dxf and .dwg files
│   ├── previews/        # Color-coded layer renders generated directly from outputs/*.dxf
│   └── metadata.jsonl   # Structured audit metadata for all samples
├── scripts/
│   └── inspect_dxf.py   # CLI tool to audit any DXF file's layers, primitives, and MTEXT
├── app/
│   ├── app.py           # Gradio web app (source for hfrun/dxf-layer-inspector Space)
│   └── requirements.txt
└── LICENSE
```

---

## Quick Start

### 1. Audit DXF Files from the Command Line

```bash
pip install ezdxf
python scripts/inspect_dxf.py samples/outputs/*.dxf
# Or machine-readable JSON:
python scripts/inspect_dxf.py samples/outputs/01_apartment_floor_plan.dxf --json
```

### 2. Run the Interactive Layer Inspector Locally

```bash
pip install gradio==5.29.0 -r app/requirements.txt
python app/app.py
```

---

## Tested CAD / CAM Software Compatibility

The AC1021 `.dxf` and `.dwg` files in `samples/outputs/` open cleanly in:
- **AutoCAD** & **AutoCAD LT**
- **BricsCAD** & **DraftSight**
- **LibreCAD** & **QCAD**
- **Rhino 3D** & **Autodesk Fusion**
- **LightBurn** & standard CNC / laser CAM tools

---

## Attribution & License

- **Code** (`scripts/`, `app/`): **Apache-2.0**
- **Dataset & Samples** (`samples/`): **CC-BY-4.0**
- **Conversion Engine**: Layered `.dxf` and `.dwg` benchmark outputs were produced using [PixCAD](https://pixcad.app). This repository shares open evaluation pairs and inspection tooling only.
