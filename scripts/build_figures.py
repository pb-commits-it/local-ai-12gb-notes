#!/usr/bin/env python3
"""Deterministic generator for all 12 drbee.me Atlas SVG plates (LA-01..LA-04)."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.atlas_svg import load_font_css
from scripts.plate_fig1_fig2 import build_fig1, build_fig2
from scripts.plate_fig3 import build_fig3
from scripts.plate_fig4 import build_fig4


def load_data(repo_root: Path) -> dict:
    data_dir = repo_root / "data"
    with open(data_dir / "nvme_thermal_5day_bins.csv", "r", encoding="utf-8") as cf:
        bins = list(csv.DictReader(cf))
    return {
        "qwen36": json.loads((data_dir / "qwen36_dense_vs_moe.json").read_text(encoding="utf-8")),
        "swap": json.loads((data_dir / "exllama_vs_strata_swap.json").read_text(encoding="utf-8")),
        "abc": json.loads((data_dir / "abc_results_sanitized.json").read_text(encoding="utf-8")),
        "real_use": json.loads((data_dir / "strata_photon_real_use.json").read_text(encoding="utf-8")),
        "thermal": json.loads((data_dir / "nvme_thermal_summary.json").read_text(encoding="utf-8")),
        "bins": bins,
    }


def generate_all(repo_root: Path, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    fonts_css = load_font_css(repo_root)
    data = load_data(repo_root)
    specs = [
        ("fig1-bandwidth-vs-active-moe", build_fig1),
        ("fig2-kv-prefix-and-long-context", build_fig2),
        ("fig3-nitrous-and-drafter-tradeoffs", build_fig3),
        ("fig4-nvme-thermal-trace", build_fig4),
    ]
    written: list[Path] = []
    for stem, builder in specs:
        for suffix, theme, phone in [("", "light", False), ("-dark", "dark", False), ("-phone", "light", True)]:
            p = out_dir / f"{stem}{suffix}.svg"
            p.write_text(builder(data, theme, fonts_css, phone=phone), encoding="utf-8")
            written.append(p)
    return written


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate all 12 deterministic Atlas SVG plates.")
    ap.add_argument("--out-dir", type=Path, default=REPO_ROOT / "figures", help="Output directory for SVG files")
    args = ap.parse_args()
    written = generate_all(REPO_ROOT, args.out_dir)
    print(f"Generated {len(written)} deterministic SVG plates in {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
