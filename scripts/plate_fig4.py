"""Builder for Figure 4 (DWG LA-04) in light, dark, and phone."""
from __future__ import annotations

from scripts.svg_plates import THEMES, desktop_plate, esc, h_zero_axis, phone_plate


def _contiguous_segments(bins: list[dict[str, str]], max_gap_h: float = 0.20) -> list[list[dict[str, str]]]:
    """Split 5-minute thermal bins whenever adjacent timestamps jump by > max_gap_h (~12 min)."""
    segments: list[list[dict[str, str]]] = []
    for row in bins:
        if not segments or (float(row["t_offset_h"]) - float(segments[-1][-1]["t_offset_h"])) > max_gap_h:
            segments.append([row])
        else:
            segments[-1].append(row)
    return segments


def build_fig4(data: dict, theme: str, fonts_css: str, phone: bool = False) -> str:
    t = THEMES["light" if phone else theme]
    bins = data["bins"]
    segments = _contiguous_segments(bins)
    th0230 = data["thermal"]["strata_photon_5day_0230"]
    shoot = data["thermal"]["photon_glm_pacing"]["shootout_runs"]

    def _trace(x0: float, x1: float, y_top: float, y_bot: float) -> str:
        tmax = 115.0
        cmax = 105.0
        sx = lambda h: x0 + (h / tmax) * (x1 - x0)
        sy = lambda c: y_bot - (c / cmax) * (y_bot - y_top)
        out = ['<g data-axis-id="fig4-temp-y" data-axis-min="0" data-axis-max="105">']
        for deg in [0, 25, 50, 75, 100]:
            yp = sy(deg)
            out.append(f'<line x1="{x0:.1f}" y1="{yp:.1f}" x2="{x1:.1f}" y2="{yp:.1f}" stroke="{t["ink"] if deg == 0 else t["rule2"]}" stroke-width="1"/>')
            out.append(f'<text class="mono num" x="{x0 - 8:.1f}" y="{yp + 3:.1f}" font-size="9.0" text-anchor="end" fill="{t["ink3"]}">{deg}</text>')
        for hr in [0, 24, 48, 72, 96, 115]:
            xp = sx(hr)
            out.append(f'<text class="mono num" x="{xp:.1f}" y="{y_bot + 15:.1f}" font-size="9.0" text-anchor="middle" fill="{t["ink3"]}">{hr}h</text>')
        for seg in segments:
            upper = [f"{sx(float(r['t_offset_h'])):.1f},{sy(float(r['p95_c'])):.1f}" for r in seg]
            lower = [f"{sx(float(r['t_offset_h'])):.1f},{sy(float(r['min_c'])):.1f}" for r in reversed(seg)]
            mx = " ".join(f"{sx(float(r['t_offset_h'])):.1f},{sy(float(r['max_c'])):.1f}" for r in seg)
            med = " ".join(f"{sx(float(r['t_offset_h'])):.1f},{sy(float(r['p50_c'])):.1f}" for r in seg)
            out.append(f'<polygon data-series="band" points="{" ".join(upper + lower)}" fill="{t["cy_fill"]}" stroke="none"/>')
            out.append(f'<polyline data-series="max" points="{mx}" fill="none" stroke="{t["verm"]}" stroke-width="1.15" opacity="0.9"/>')
            out.append(f'<polyline data-series="p50" points="{med}" fill="none" stroke="{t["cy_stroke"]}" stroke-width="1.5"/>')
        peak_row = max(bins, key=lambda r: float(r["max_c"]))
        px, py = sx(float(peak_row["t_offset_h"])), sy(float(peak_row["max_c"]))
        out.append(f'<circle data-peak-c="{float(peak_row["max_c"]):.2f}" cx="{px:.1f}" cy="{py:.1f}" r="2.6" fill="{t["verm"]}" stroke="{t["paper"]}" stroke-width="0.8"/>')
        y80, y84 = sy(80.0), sy(84.0)
        out.append(f'<line x1="{x0:.1f}" y1="{y80:.1f}" x2="{x1:.1f}" y2="{y80:.1f}" stroke="{t["cy_stroke"]}" stroke-width="1" stroke-dasharray="5 4"/>')
        out.append(f'<line x1="{x0:.1f}" y1="{y84:.1f}" x2="{x1:.1f}" y2="{y84:.1f}" stroke="{t["verm"]}" stroke-width="1.2" stroke-dasharray="3 3"/>')
        out.append(f'<text class="mono num" x="{x1 - 4:.1f}" y="{y84 - 5:.1f}" font-size="8.8" text-anchor="end" fill="{t["verm"]}">84 °C stop / 80 °C pace (0 hits)</text>')
        out.append("</g>")
        return "\n".join(out)

    if phone:
        body = "\n".join([
            f'<text class="mono" x="36" y="138" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL A · 5-DAY NVME TRACE (931 BINS · 77.6 H ACTIVE)</text>',
            f'<line x1="72" y1="155" x2="88" y2="155" stroke="{t["verm"]}" stroke-width="1.6"/>',
            f'<circle cx="80" cy="155" r="2.2" fill="{t["verm"]}"/>',
            f'<text class="mono num" x="93" y="158.5" font-size="8.6" fill="{t["ink2"]}">max (78.9 °C)</text>',
            f'<line x1="196" y1="155" x2="212" y2="155" stroke="{t["cy_stroke"]}" stroke-width="1.8"/>',
            f'<text class="mono num" x="217" y="158.5" font-size="8.6" fill="{t["ink2"]}">p50 (61.9 °C)</text>',
            f'<rect x="318" y="150" width="12" height="9" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="0.7"/>',
            f'<text class="mono num" x="335" y="158.5" font-size="8.6" fill="{t["ink2"]}">min–p95 (5 gaps)</text>',
            _trace(72, 514, 174, 404),
            f'<text class="mono num" x="72" y="438" font-size="9.2" fill="{t["ink2"]}">Med 61.9 °C · p95 68.9 °C · Peak 78.9 °C (0.04% &gt;= 75 °C)</text>',
            f'<line x1="36" y1="458" x2="524" y2="458" stroke="{t["rule"]}" stroke-width="1"/>',
            f'<text class="mono" x="36" y="482" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL B · CLOSED-LOOP PACING (PHOTON VS STRATA)</text>',
            h_zero_axis(t, "fig4p-b", 192, 438, 498, 736, 90.0, [0, 30, 60, 90], "Peak NVMe temperature (°C, zero-anchored)"),
            f'<rect x="192" y="520" width="{(75.85 / 90.0) * 246:.1f}" height="24" fill="{t["verm_fill"]}" stroke="{t["verm"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="182" y="536" font-size="10.8" font-weight="600" text-anchor="end" fill="{t["ink"]}">Sep 22 Swap Spill</text>',
            f'<text class="mono num" x="405" y="536" font-size="9.4" fill="{t["verm"]}">75.85 °C</text>',
            f'<rect x="192" y="576" width="{(71.85 / 90.0) * 246:.1f}" height="24" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="182" y="592" font-size="10.8" font-weight="600" text-anchor="end" fill="{t["ink"]}">Photon Shootout</text>',
            f'<text class="mono num" x="394" y="592" font-size="9.4" fill="{t["ink"]}">71.85 °C (paced)</text>',
            f'<rect x="192" y="632" width="{(70.85 / 90.0) * 246:.1f}" height="24" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="182" y="648" font-size="10.8" font-weight="600" text-anchor="end" fill="{t["ink"]}">Photon 1,536 Live</text>',
            f'<text class="mono num" x="391" y="648" font-size="9.4" fill="{t["ink"]}">70.85 °C (222 s)</text>',
            f'<rect x="192" y="688" width="{(78.85 / 90.0) * 246:.1f}" height="24" fill="{t["muted_fill"]}" stroke="{t["muted_stroke"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="182" y="704" font-size="10.8" font-weight="600" text-anchor="end" fill="{t["ink"]}">Strata Photon 5d</text>',
            f'<text class="mono num" x="413" y="704" font-size="9.4" fill="{t["ink"]}">78.9 °C (&lt;80 °C)</text>',
        ])
        return phone_plate(
            t, fonts_css, "la04-phone", "DWG LA-04",
            "DWG LA-04 (mobile): 5-Day Unheatsinked NVMe Thermal Trace and Software Pacing",
            "Panel A plots all 931 five-minute NVMe temperature bins (131,705 samples, 77.6 h active across 114.9 h, broken across 5 telemetry gaps; 61.9 C median, 78.9 C peak, 0 crossings of 80 C). Panel B compares Photon active pacing against Strata Photon.",
            "DWG LA-04 · UNHEATSINKED NVME THERMALS",
            "131,705 Samples Under Cap Without Heatsink",
            "SMART: 161 media errors at 1% wear, 0 min >= 100 °C warning threshold",
            body,
            "Photon: held under cap with pacing · Strata Photon: stayed under cap without slowing down",
        )

    p_rows = [
        ("Sep 22 Pre-Fix Spill", "5.90 GiB host swap · 22.2 min", 75.85, "75.85 °C", "verm"),
        ("Photon Dual Lossless", "cap 69.5 °C · paced 29.2 s", shoot[0]["peak_c"], "68.85 °C", "cy"),
        ("Photon NextN Shootout", "cap 72.0 °C · paced 94.3 s", shoot[2]["peak_c"], "71.85 °C", "cy"),
        ("Photon DFlash2 Run", "cap 72.0 °C · paced 83.5 s", shoot[3]["peak_c"], "71.85 °C", "cy"),
        ("Photon 1,536 Live Reqs", "cap 71.5 °C · paced 222.0 s", 70.85, "70.85 °C", "cy"),
        ("Strata Photon 5-Day", "med 61.9 / p95 68.9 · 0 s paced", th0230["max_c"], "78.9 °C peak", "muted"),
    ]
    b_svg = []
    for i, (lbl, sub, val, vtxt, st) in enumerate(p_rows):
        yc = 214 + i * 60
        w = (val / 90.0) * 260.0
        fl = t["verm_fill"] if st == "verm" else (t["cy_fill"] if st == "cy" else t["muted_fill"])
        sk = t["verm"] if st == "verm" else (t["cy_stroke"] if st == "cy" else t["muted_stroke"])
        b_svg.extend([
            f'<text class="sans num" x="782" y="{yc - 3}" font-size="11.2" font-weight="600" text-anchor="end" fill="{t["ink"]}">{esc(lbl)}</text>',
            f'<text class="mono num" x="782" y="{yc + 11}" font-size="8.8" text-anchor="end" fill="{t["ink3"]}">{esc(sub)}</text>',
            f'<rect x="792" y="{yc - 13}" width="{w:.1f}" height="22" fill="{fl}" stroke="{sk}" stroke-width="1.2"/>',
            f'<text class="mono num" x="{792 + w + 7:.1f}" y="{yc + 2}" font-size="10.0" font-weight="500" fill="{t["ink"]}">{esc(vtxt)}</text>',
        ])

    body = "\n".join([
        f'<line x1="592" y1="144" x2="592" y2="636" stroke="{t["rule"]}" stroke-width="1" stroke-dasharray="4 4"/>',
        f'<text class="mono" x="42" y="158" font-size="10.2" font-weight="500" letter-spacing="0.06em" fill="{t["ink"]}">PANEL A · 5-DAY UNHEATSINKED NVME TRACE (N = 131,705 · NOV 23–28)</text>',
        f'<line x1="80" y1="176" x2="98" y2="176" stroke="{t["verm"]}" stroke-width="1.6"/>',
        f'<circle cx="89" cy="176" r="2.3" fill="{t["verm"]}"/>',
        f'<text class="mono num" x="104" y="179.5" font-size="8.9" fill="{t["ink2"]}">max (78.9 °C peak)</text>',
        f'<line x1="240" y1="176" x2="258" y2="176" stroke="{t["cy_stroke"]}" stroke-width="1.8"/>',
        f'<text class="mono num" x="264" y="179.5" font-size="8.9" fill="{t["ink2"]}">p50 median (61.9 °C)</text>',
        f'<rect x="416" y="171" width="14" height="10" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="0.7"/>',
        f'<text class="mono num" x="436" y="179.5" font-size="8.9" fill="{t["ink2"]}">min–p95 (5 gaps open)</text>',
        _trace(80, 568, 196, 558),
        f'<text class="sans" x="324" y="592" font-size="10.5" text-anchor="middle" fill="{t["ink2"]}">114.9 h span · 77.6 h active across 931 bins (°C y-axis starts at 0)</text>',
        f'<rect data-box-id="fig4-panel-a-footer" x="42" y="608" width="530" height="32" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>',
        f'<text data-in-box="fig4-panel-a-footer" class="mono num" x="54" y="628" font-size="9.2" fill="{t["ink2"]}">Med 61.9 °C · p95 68.9 °C · Peak 78.9 °C · 54 samples (0.04%) &gt;= 75 °C · 0 thermal stops</text>',
        f'<text class="mono" x="612" y="158" font-size="10.2" font-weight="500" letter-spacing="0.06em" fill="{t["ink"]}">PANEL B · CLOSED-LOOP PACING IN PHOTON VS STRATA PHOTON</text>',
        h_zero_axis(t, "fig4-panel-b", 792, 1052, 178, 558, 90.0, [0, 20, 40, 60, 80, 90], "Peak NVMe temperature (°C, zero-anchored)"),
        *b_svg,
        f'<rect x="612" y="608" width="546" height="32" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>',
        f'<text class="mono num" x="624" y="628" font-size="9.4" fill="{t["ink2"]}">SMART (Nov 3): 161 media errors at 1% wear, Warning Comp. Temp Time = 0 (&gt;=100 °C)</text>',
    ])
    return desktop_plate(
        t, fonts_css, f"la04-{theme}", "DWG LA-04",
        "DWG LA-04: 5-Day Unheatsinked 2 TB NVMe Thermal Trace (131,705 Samples) and Software Pacing",
        "Panel A plots all 931 five-minute bins (77.6 h active across 114.9 h, broken across 5 telemetry gaps): min-p95 band, p50 median (61.9 C), and max envelope (78.9 C peak) on Strata Photon with 0 crossings of 80 C soft-pace or 84 C stop. Panel B compares Sep 22 swap spill (75.85 C) and Photon active pacing (held <=71.85 C) with Strata Photon.",
        "DWG LA-04 · UNHEATSINKED 2 TB NVME THERMALS & SOFTWARE PACING",
        "POSIX_FADV_DONTNEED + /SYS/CLASS/HWMON GUARD",
        "Photon Held <= 71.85 °C With Pacing; Strata Photon Stayed Under Cap",
        "Strata Photon stayed under its 80 °C pacing point across 131,705 samples (77.6 h active in 114.9 h) without needing to slow down (4 low-RAM stops, 5 SIGTERM, 0 thermal).",
        body,
        "Sources: strata-q8g-0230/runtime-telemetry-128k.jsonl (931 bins, ~2.1 s active cadence, sha256 e0e52149...) · baseline-io-summary.json (host-wide, sha256 d50ad445...)",
        "SMART & Photon logs: smart-nvme-20261103.txt (sha256 3d1e6e90...) · maya-glm53/*.eng.log & engine-128k.log (222.0 s total paced across 1,536 requests).",
        "5-Day NVMe Thermal Trace & Closed-Loop Pacing",
        "runtime-telemetry-128k.jsonl · maya/*.eng.log",
    )
