#!/usr/bin/env python3
"""Audit any AutoCAD DXF file for semantic layer separation, native CAD primitives,
editable TEXT/MTEXT entities, DXF version, and $INSUNITS scale headers.

Usage:
    python scripts/inspect_dxf.py samples/outputs/01_apartment_floor_plan.dxf
    python scripts/inspect_dxf.py samples/outputs/*.dxf --json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import ezdxf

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


def audit_dxf(path: Path) -> dict[str, Any]:
    doc = ezdxf.readfile(str(path))
    msp = doc.modelspace()

    layers: Counter[str] = Counter()
    entities: Counter[str] = Counter()
    texts: list[str] = []

    for e in msp:
        et = e.dxftype()
        layer = getattr(e.dxf, "layer", "0") or "0"
        layers[layer] += 1
        entities[et] += 1
        if et == "MTEXT":
            try:
                t = e.plain_text().strip()
            except Exception:
                t = str(getattr(e.dxf, "text", "")).strip()
            if t:
                texts.append(t.replace("\n", " "))
        elif et == "TEXT":
            t = str(getattr(e.dxf, "text", "")).strip()
            if t:
                texts.append(t)

    insunits = int(doc.header.get("$INSUNITS", 0))
    return {
        "file": str(path),
        "dxf_version": doc.dxfversion,
        "insunits": INSUNITS_MAP.get(insunits, f"Code {insunits}"),
        "total_entities": sum(entities.values()),
        "layer_count": len(layers),
        "layers": dict(layers.most_common()),
        "entity_types": dict(entities.most_common()),
        "editable_text_count": entities.get("MTEXT", 0) + entities.get("TEXT", 0),
        "sample_texts": texts[:12],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit AutoCAD DXF layers and primitives.")
    parser.add_argument("files", nargs="+", type=Path, help="Path(s) to .dxf file(s)")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of text summary")
    args = parser.parse_args()

    results = [audit_dxf(p) for p in args.files]
    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2, ensure_ascii=False))
        return

    for r in results:
        print(f"=== {r['file']} ===")
        print(f"DXF Version : {r['dxf_version']} | Units ($INSUNITS): {r['insunits']}")
        print(f"Entities    : {r['total_entities']} across {r['layer_count']} layer(s)")
        print(f"Layers      : {r['layers']}")
        print(f"Primitives  : {r['entity_types']}")
        print(f"Editable Txt: {r['editable_text_count']} {r['sample_texts'][:6]}")
        print()


if __name__ == "__main__":
    main()
