import io
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import ezdxf
import gradio as gr
import matplotlib
import numpy as np
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"
METADATA_PATH = SAMPLES_DIR / "metadata.jsonl"

INSUNITS_MAP = {
    0: "Unitless (0)",
    1: "Inches (1)",
    2: "Feet (2)",
    3: "Miles (3)",
    4: "Millimeters (4)",
    5: "Centimeters (5)",
    6: "Meters (6)",
    7: "Kilometers (7)",
}

LAYER_COLORS = {
    "WALLS": "#0F172A",
    "DOORS_WINDOWS": "#2563EB",
    "FURNITURE": "#059669",
    "DIMENSIONS": "#D97706",
    "TEXT": "#DC2626",
    "DEFAULT": "#1E293B",
    "0": "#334155",
}

FALLBACK_PALETTE = [
    "#7C3AED",
    "#0891B2",
    "#DB2777",
    "#4F46E5",
    "#16A34A",
    "#EA580C",
    "#0284C7",
]


def load_bundled_samples() -> dict[str, dict[str, Any]]:
    samples: dict[str, dict[str, Any]] = {}
    if not METADATA_PATH.exists():
        return samples
    for line in METADATA_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        dxf_path = SAMPLES_DIR / item["dxf_file"]
        img_path = SAMPLES_DIR / item["input_image"]
        if dxf_path.exists():
            label = f"{item['id']} — {item['title']}"
            samples[label] = {
                "dxf_path": str(dxf_path),
                "img_path": str(img_path) if img_path.exists() else None,
                "meta": item,
            }
    return samples


def color_for_layer(layer_name: str, idx: int) -> str:
    upper = layer_name.upper()
    if upper in LAYER_COLORS:
        return LAYER_COLORS[upper]
    return FALLBACK_PALETTE[idx % len(FALLBACK_PALETTE)]


def parse_dxf_file(dxf_path: str) -> tuple[ezdxf.document.Drawing, dict[str, Any]]:
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    layer_counts: Counter[str] = Counter()
    entity_counts: Counter[str] = Counter()
    layer_entity_breakdown: dict[str, Counter[str]] = {}
    text_samples: list[str] = []

    for entity in msp:
        etype = entity.dxftype()
        layer = getattr(entity.dxf, "layer", "0") or "0"
        layer_counts[layer] += 1
        entity_counts[etype] += 1
        layer_entity_breakdown.setdefault(layer, Counter())[etype] += 1

        if etype == "MTEXT":
            try:
                raw = entity.plain_text().strip()
            except Exception:
                raw = str(getattr(entity.dxf, "text", "")).strip()
            if raw:
                text_samples.append(raw.replace("\n", " "))
        elif etype == "TEXT":
            raw = str(getattr(entity.dxf, "text", "")).strip()
            if raw:
                text_samples.append(raw)

    insunits_code = int(doc.header.get("$INSUNITS", 0))
    info = {
        "dxf_version": doc.dxfversion,
        "insunits_code": insunits_code,
        "insunits_label": INSUNITS_MAP.get(insunits_code, f"Code {insunits_code}"),
        "total_entities": sum(entity_counts.values()),
        "layer_count": len(layer_counts),
        "layers": dict(layer_counts.most_common()),
        "entity_types": dict(entity_counts.most_common()),
        "editable_text_count": entity_counts.get("MTEXT", 0) + entity_counts.get("TEXT", 0),
        "layer_breakdown": {k: dict(v) for k, v in layer_entity_breakdown.items()},
        "text_samples": text_samples[:20],
    }
    return doc, info


def render_dxf(
    doc: ezdxf.document.Drawing,
    active_layers: list[str],
    overlay_image_path: str | None = None,
    overlay_alpha: float = 0.35,
    show_text: bool = True,
) -> Image.Image:
    msp = doc.modelspace()
    active_set = set(active_layers)
    all_layers = sorted({getattr(e.dxf, "layer", "0") or "0" for e in msp})
    color_map = {name: color_for_layer(name, i) for i, name in enumerate(all_layers)}

    xs: list[float] = []
    ys: list[float] = []

    def track_point(x: float, y: float) -> None:
        if math.isfinite(x) and math.isfinite(y):
            xs.append(x)
            ys.append(y)

    # First pass for bounds across ALL entities so toggling layers keeps stable viewport
    for entity in msp:
        etype = entity.dxftype()
        if etype == "LINE":
            track_point(entity.dxf.start.x, entity.dxf.start.y)
            track_point(entity.dxf.end.x, entity.dxf.end.y)
        elif etype == "LWPOLYLINE":
            for pt in entity.get_points("xy"):
                track_point(pt[0], pt[1])
        elif etype == "POLYLINE":
            for v in entity.vertices:
                track_point(v.dxf.location.x, v.dxf.location.y)
        elif etype in ("CIRCLE", "ARC"):
            cx, cy = entity.dxf.center.x, entity.dxf.center.y
            r = float(entity.dxf.radius)
            track_point(cx - r, cy - r)
            track_point(cx + r, cy + r)
        elif etype in ("TEXT", "MTEXT") and hasattr(entity.dxf, "insert"):
            track_point(entity.dxf.insert.x, entity.dxf.insert.y)

    if not xs or not ys:
        xs, ys = [0.0, 100.0], [0.0, 100.0]

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 1e-3)
    span_y = max(max_y - min_y, 1e-3)
    pad_x = span_x * 0.04
    pad_y = span_y * 0.04

    aspect = span_x / span_y
    fig_w = 10.0
    fig_h = float(np.clip(fig_w / max(aspect, 0.35), 4.5, 9.5))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    if overlay_image_path:
        try:
            bg = Image.open(overlay_image_path).convert("RGBA")
            ax.imshow(
                bg,
                extent=[min_x, max_x, min_y, max_y],
                alpha=float(overlay_alpha),
                aspect="auto",
                zorder=0,
            )
        except Exception:
            pass

    for entity in msp:
        layer = getattr(entity.dxf, "layer", "0") or "0"
        if layer not in active_set:
            continue
        etype = entity.dxftype()
        color = color_map.get(layer, "#0F172A")
        lw = 1.45 if layer.upper() == "WALLS" else 0.95

        if etype == "LINE":
            ax.plot(
                [entity.dxf.start.x, entity.dxf.end.x],
                [entity.dxf.start.y, entity.dxf.end.y],
                color=color,
                linewidth=lw,
                zorder=2,
            )
        elif etype == "LWPOLYLINE":
            pts = list(entity.get_points("xy"))
            if pts:
                if entity.closed and len(pts) > 1:
                    pts.append(pts[0])
                px, py = zip(*pts)
                ax.plot(px, py, color=color, linewidth=lw, zorder=2)
        elif etype == "POLYLINE":
            pts = [(v.dxf.location.x, v.dxf.location.y) for v in entity.vertices]
            if pts:
                if entity.is_closed and len(pts) > 1:
                    pts.append(pts[0])
                px, py = zip(*pts)
                ax.plot(px, py, color=color, linewidth=lw, zorder=2)
        elif etype == "CIRCLE":
            c = Circle(
                (entity.dxf.center.x, entity.dxf.center.y),
                radius=float(entity.dxf.radius),
                fill=False,
                edgecolor=color,
                linewidth=lw,
                zorder=2,
            )
            ax.add_patch(c)
        elif etype == "ARC":
            a = Arc(
                (entity.dxf.center.x, entity.dxf.center.y),
                width=float(entity.dxf.radius) * 2.0,
                height=float(entity.dxf.radius) * 2.0,
                angle=0.0,
                theta1=float(entity.dxf.start_angle),
                theta2=float(entity.dxf.end_angle),
                edgecolor=color,
                linewidth=lw,
                zorder=2,
            )
            ax.add_patch(a)
        elif etype == "SPLINE":
            try:
                pts = [(p.x, p.y) for p in entity.flattening(span_x * 0.005)]
                if pts:
                    px, py = zip(*pts)
                    ax.plot(px, py, color=color, linewidth=lw, zorder=2)
            except Exception:
                pass
        elif show_text and etype in ("TEXT", "MTEXT") and hasattr(entity.dxf, "insert"):
            try:
                txt = entity.plain_text().strip() if etype == "MTEXT" else str(entity.dxf.text).strip()
            except Exception:
                txt = ""
            if txt:
                ax.text(
                    entity.dxf.insert.x,
                    entity.dxf.insert.y,
                    txt[:40],
                    color=color,
                    fontsize=7,
                    fontweight="medium",
                    zorder=4,
                    bbox={"facecolor": "#FFFFFF", "alpha": 0.65, "edgecolor": "none", "pad": 0.6},
                )

    ax.set_xlim(min_x - pad_x, max_x + pad_x)
    ax.set_ylim(min_y - pad_y, max_y + pad_y)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    # Compact color legend for active layers
    legend_handles = [
        plt.Line2D([0], [0], color=color_map[l], lw=2.2, label=l)
        for l in all_layers
        if l in active_set
    ]
    if legend_handles:
        ax.legend(
            handles=legend_handles[:10],
            loc="upper right",
            frameon=True,
            facecolor="#FFFFFF",
            framealpha=0.9,
            fontsize=8,
        )

    plt.tight_layout(pad=0.2)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).copy()


def build_summary_markdown(info: dict[str, Any], filename: str) -> str:
    layer_rows = "\n".join(
        f"| `{layer}` | {count} | "
        + ", ".join(f"{et}: {cnt}" for et, cnt in info["layer_breakdown"][layer].items())
        + " |"
        for layer, count in info["layers"].items()
    )
    entity_summary = ", ".join(f"`{k}`: **{v}**" for k, v in info["entity_types"].items())
    text_preview = (
        ", ".join(f"`{t}`" for t in info["text_samples"][:10])
        if info["text_samples"]
        else "_No native TEXT/MTEXT entities found_"
    )
    return f"""### DXF Audit Report — `{filename}`

- **DXF Version**: `{info['dxf_version']}` &nbsp;|&nbsp; **Drawing Units (`$INSUNITS`)**: `{info['insunits_label']}`
- **Total Entities**: **{info['total_entities']}** across **{info['layer_count']}** active layer(s)
- **Editable Native Text (`MTEXT` / `TEXT`)**: **{info['editable_text_count']}**
- **Entity Breakdown**: {entity_summary}
- **Sample Text Entities**: {text_preview}

| Layer | Entities | Primitive Breakdown |
| --- | ---: | --- |
{layer_rows}
"""


BUNDLED_SAMPLES = load_bundled_samples()


def inspect_dxf_upload(
    dxf_file: str | None,
    overlay_img: str | None,
    selected_layers: list[str] | None,
    overlay_alpha: float,
    show_text: bool,
    reset_layers: bool = False,
):
    if not dxf_file:
        return (
            None,
            gr.update(choices=[], value=[]),
            "Upload a `.dxf` file or choose a built-in benchmark sample to inspect.",
            "{}",
        )
    doc, info = parse_dxf_file(dxf_file)
    all_layers = list(info["layers"].keys())
    active = all_layers if (reset_layers or not selected_layers) else [l for l in selected_layers if l in all_layers]
    if not active:
        active = all_layers

    rendered = render_dxf(
        doc=doc,
        active_layers=active,
        overlay_image_path=overlay_img,
        overlay_alpha=overlay_alpha,
        show_text=show_text,
    )
    summary_md = build_summary_markdown(info, Path(dxf_file).name)
    json_str = json.dumps(info, indent=2, ensure_ascii=False)
    return (
        rendered,
        gr.update(choices=all_layers, value=active),
        summary_md,
        json_str,
    )


def on_sample_select(sample_label: str, overlay_alpha: float, show_text: bool):
    if not sample_label or sample_label not in BUNDLED_SAMPLES:
        return None, None, None, gr.update(choices=[], value=[]), "Select a sample or upload a DXF file.", "{}"
    sample = BUNDLED_SAMPLES[sample_label]
    dxf_path = sample["dxf_path"]
    img_path = sample["img_path"]
    rendered, layer_upd, summary_md, json_str = inspect_dxf_upload(
        dxf_file=dxf_path,
        overlay_img=img_path,
        selected_layers=None,
        overlay_alpha=overlay_alpha,
        show_text=show_text,
        reset_layers=True,
    )
    return dxf_path, img_path, rendered, layer_upd, summary_md, json_str


with gr.Blocks(title="DXF Layer Inspector & Blueprint Overlay Viewer", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """# 📐 DXF Layer Inspector & Blueprint Overlay Viewer

Inspect **AutoCAD DXF** layer separation, native CAD primitives (`LINE`, `ARC`, `CIRCLE`, `LWPOLYLINE`, editable `MTEXT`), and `$INSUNITS` scale headers right in your browser—with optional source blueprint overlay.

> **Need to convert a floor plan image, hand-drawn sketch photo, scanned PDF blueprint, or CNC pattern into a layered AC1021 DXF/DWG first?**
> Try **[PixCAD](https://pixcad.app)** (free online converter, no sign up required), then upload the exported `.dxf` here to audit its layers and primitives.
"""
    )

    with gr.Row():
        with gr.Column(scale=1):
            sample_choices = list(BUNDLED_SAMPLES.keys())
            sample_dropdown = gr.Dropdown(
                choices=sample_choices,
                value=sample_choices[0] if sample_choices else None,
                label="Built-in Benchmark Samples (from hfrun/floorplan-sketch-to-dxf-samples)",
                visible=bool(sample_choices),
            )
            dxf_input = gr.File(
                label="Upload DXF File (.dxf)",
                file_types=[".dxf"],
                type="filepath",
            )
            img_input = gr.Image(
                label="Optional Source Image / Blueprint (for Overlay)",
                type="filepath",
            )
            layer_checkbox = gr.CheckboxGroup(
                choices=[],
                value=[],
                label="Active CAD Layers (Toggle Visibility)",
            )
            overlay_slider = gr.Slider(
                minimum=0.0,
                maximum=0.85,
                value=0.25,
                step=0.05,
                label="Source Image Overlay Opacity",
            )
            text_toggle = gr.Checkbox(value=True, label="Render Native TEXT / MTEXT Labels")

        with gr.Column(scale=2):
            preview_img = gr.Image(label="Vector CAD Layer Preview", type="pil")
            summary_out = gr.Markdown("Upload a `.dxf` file or pick a benchmark sample to begin.")
            with gr.Accordion("Raw Audit JSON", open=False):
                json_out = gr.Code(language="json", label="DXF Structure JSON")

    sample_dropdown.change(
        fn=on_sample_select,
        inputs=[sample_dropdown, overlay_slider, text_toggle],
        outputs=[dxf_input, img_input, preview_img, layer_checkbox, summary_out, json_out],
    )

    dxf_input.change(
        fn=lambda d, i, a, t: inspect_dxf_upload(d, i, None, a, t, reset_layers=True),
        inputs=[dxf_input, img_input, overlay_slider, text_toggle],
        outputs=[preview_img, layer_checkbox, summary_out, json_out],
    )

    for trigger in (img_input, layer_checkbox, overlay_slider, text_toggle):
        trigger.change(
            fn=lambda d, i, l, a, t: inspect_dxf_upload(d, i, l, a, t, reset_layers=False),
            inputs=[dxf_input, img_input, layer_checkbox, overlay_slider, text_toggle],
            outputs=[preview_img, layer_checkbox, summary_out, json_out],
        )

    if sample_choices:
        demo.load(
            fn=on_sample_select,
            inputs=[sample_dropdown, overlay_slider, text_toggle],
            outputs=[dxf_input, img_input, preview_img, layer_checkbox, summary_out, json_out],
        )


if __name__ == "__main__":
    demo.launch()
