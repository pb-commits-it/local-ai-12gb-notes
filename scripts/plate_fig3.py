"""Builder for Figure 3 (DWG LA-03) in light, dark, and phone."""
from __future__ import annotations

from scripts.svg_plates import THEMES, desktop_plate, esc, h_zero_axis, phone_plate


def _paired_task_row(
    t: dict[str, str], x0: float, x1: float, vmax: float, yc: float,
    label: str, sub: str, v_loss: float, v_nit: float, fail_nit: bool = False
) -> str:
    w_l = (v_loss / vmax) * (x1 - x0)
    w_n = (v_nit / vmax) * (x1 - x0)
    n_fill = t["verm_fill"] if fail_nit else t["muted_fill"]
    n_stroke = t["verm"] if fail_nit else t["muted_stroke"]
    n_tag = f"{v_nit:.2f} FAIL" if fail_nit else f"{v_nit:.2f}"
    l_tag = f"{v_loss:.2f} PASS" if fail_nit else f"{v_loss:.2f}"
    return "\n".join([
        f'<text class="sans num" x="{x0 - 10:.1f}" y="{yc - 3:.1f}" font-size="11.2" font-weight="600" text-anchor="end" fill="{t["ink"]}">{esc(label)}</text>',
        f'<text class="mono num" x="{x0 - 10:.1f}" y="{yc + 11:.1f}" font-size="8.8" text-anchor="end" fill="{t["ink3"]}">{esc(sub)}</text>',
        f'<rect x="{x0:.1f}" y="{yc - 17:.1f}" width="{w_l:.1f}" height="15" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="1.2"/>',
        f'<text class="mono num" x="{x0 + w_l + 6:.1f}" y="{yc - 6:.1f}" font-size="9.4" font-weight="500" fill="{t["ink"]}">{esc(l_tag)}</text>',
        f'<rect x="{x0:.1f}" y="{yc + 1:.1f}" width="{w_n:.1f}" height="15" fill="{n_fill}" stroke="{n_stroke}" stroke-width="1.2"/>',
        f'<text class="mono num" x="{x0 + w_n + 6:.1f}" y="{yc + 12:.1f}" font-size="9.4" font-weight="500" fill="{t["verm"] if fail_nit else t["ink2"]}">{esc(n_tag)}</text>',
    ])


def build_fig3(data: dict, theme: str, fonts_css: str, phone: bool = False) -> str:
    t = THEMES["light" if phone else theme]
    b_tasks = data["abc"]["arm_b_040_lossless"]["tasks"]
    c_tasks = data["abc"]["arm_c_040_nitrous"]["tasks"]
    ph = data["thermal"]["photon_crosscheck"]
    b1_mean = float(ph["armB1_nextn_mtp"]["mean_e2e_tok_s"])
    b2_mean = float(ph["armB2_dflash2"]["mean_e2e_tok_s"])
    b0_e2e = float(ph["armA_baseprof_zerodisk_mtp_e2e_tok_s"])
    b3_e2e = float(ph["armB3_diskskip4_e2e_tok_s"])
    b1_gain_pct = (b1_mean / b2_mean - 1.0) * 100.0
    task_defs = [
        ("T1 Short Algo", "Tarjan SCC", "T1_short_algo", False),
        ("T2 SEC JSON", "Structured schema", "T2_sec_json", False),
        ("T3 8K Turn 1", "15,567 tok bugfix", "T3_8k_turn1", False),
        ("T4 8K Cached", "15,784 tok turn 2", "T4_8k_turn2_cached", False),
        ("T5 32K Math", "59,945 tok thinking", "T5_32k_thinking", True),
    ]

    if phone:
        rows = [
            _paired_task_row(t, 168, 430, 135.0, 182 + i * 52, lbl, sub, b_tasks[k]["decode_tok_s"], c_tasks[k]["decode_tok_s"], fl)
            for i, (lbl, sub, k, fl) in enumerate(task_defs)
        ]
        w_b1_p = (b1_mean / 26.0) * 246.0
        w_b2_p = (b2_mean / 26.0) * 246.0
        w_b3_p = (b3_e2e / 26.0) * 246.0
        body = "\n".join([
            f'<text class="mono" x="36" y="138" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL A · LOSSLESS VS NITROUS (5/5 TASKS)</text>',
            h_zero_axis(t, "fig3p-a", 168, 430, 152, 430, 135.0, [0, 45, 90, 135], "Decode tok/s (top: lossless · bottom: nitrous)"),
            *rows,
            f'<line x1="36" y1="474" x2="524" y2="474" stroke="{t["rule"]}" stroke-width="1"/>',
            f'<text class="mono" x="36" y="498" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL B · PHOTON GLM-5.3-FLASH DRAFTERS (12 GB)</text>',
            h_zero_axis(t, "fig3p-b", 198, 444, 514, 738, 26.0, [0, 6, 13, 19, 26], "End-to-end tok/s (axis starts at 0)"),
            f'<rect x="198" y="534" width="{w_b1_p:.1f}" height="28" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="188" y="548" font-size="11.2" font-weight="600" text-anchor="end" fill="{t["ink"]}">NextN Built-In MTP</text>',
            f'<text class="mono num" x="188" y="562" font-size="8.8" text-anchor="end" fill="{t["ink3"]}">682 GPU experts</text>',
            f'<text class="mono num" x="{198 + w_b1_p + 7:.1f}" y="553" font-size="10" font-weight="500" fill="{t["ink"]}">{b1_mean:.2f} (+{b1_gain_pct:.1f}%)</text>',
            f'<rect x="198" y="604" width="{w_b2_p:.1f}" height="28" fill="{t["verm_fill"]}" stroke="{t["verm"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="188" y="618" font-size="11.2" font-weight="600" text-anchor="end" fill="{t["ink"]}">External DFlash2</text>',
            f'<text class="mono num" x="188" y="632" font-size="8.8" text-anchor="end" fill="{t["ink3"]}">546 experts (-136)</text>',
            f'<text class="mono num" x="{198 + w_b2_p + 7:.1f}" y="623" font-size="10" font-weight="500" fill="{t["verm"]}">{b2_mean:.2f} tok/s</text>',
            f'<rect x="198" y="674" width="{w_b3_p:.1f}" height="28" fill="{t["muted_fill"]}" stroke="{t["muted_stroke"]}" stroke-width="1.2"/>',
            f'<text class="sans num" x="188" y="688" font-size="11.2" font-weight="600" text-anchor="end" fill="{t["ink"]}">DiskSkip4 Spill</text>',
            f'<text class="mono num" x="188" y="702" font-size="8.8" text-anchor="end" fill="{t["ink3"]}">NVMe expert reads</text>',
            f'<text class="mono num" x="{198 + w_b3_p + 7:.1f}" y="693" font-size="10" font-weight="500" fill="{t["ink2"]}">{b3_e2e:.2f} tok/s</text>',
        ])
        return phone_plate(
            t, fonts_css, "la03-phone", "DWG LA-03",
            "DWG LA-03 (mobile): Nitrous AW-QTIP-64 Regression and 12 GB Drafter Eviction",
            f"Panel A shows Nitrous slower on all 5 tasks and failing T5 60K math. Panel B shows 717 MB DFlash2 evicting 136 GPU experts on Photon so NextN won by +{b1_gain_pct:.1f}%.",
            "DWG LA-03 · WHEN FASTER MODES LOSE",
            "Nitrous Slower on 5/5 Tasks & Failed 32K Math",
            "Strata cache hit drop (70.8–83.4% -> 51.5–63.3%) & Maya 12 GB budget",
            body,
            "Credits: Strata by Niko Veit (@coldniko) · Project Maya by Peasant Smith (@PeasantSmith)",
        )

    rows_d = [
        _paired_task_row(t, 198, 480, 135.0, 218 + i * 72, lbl, sub, b_tasks[k]["decode_tok_s"], c_tasks[k]["decode_tok_s"], fl)
        for i, (lbl, sub, k, fl) in enumerate(task_defs)
    ]
    w_b1 = (b1_mean / 26.0) * 260.0
    w_b0 = (b0_e2e / 26.0) * 260.0
    w_b2 = (b2_mean / 26.0) * 260.0
    w_b3 = (b3_e2e / 26.0) * 260.0
    body = "\n".join([
        f'<line x1="584" y1="144" x2="584" y2="636" stroke="{t["rule"]}" stroke-width="1" stroke-dasharray="4 4"/>',
        f'<text class="mono" x="42" y="158" font-size="10.2" font-weight="500" letter-spacing="0.06em" fill="{t["ink"]}">PANEL A · STRATA 0.4.0 LOSSLESS VS "NITROUS" AW-QTIP-64</text>',
        h_zero_axis(t, "fig3-panel-a", 198, 480, 178, 566, 135.0, [0, 35, 70, 105, 135], "Decode throughput (tok/s, top bar: lossless · bottom: nitrous)"),
        *rows_d,
        f'<rect x="42" y="608" width="522" height="32" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>',
        f'<text class="mono num" x="54" y="628" font-size="9.5" fill="{t["ink2"]}">GPU expert-cache hits: lossless 70.8%–83.4% (2,285 IQ4_XS) vs nitrous 51.5%–63.3%</text>',
        f'<text class="mono" x="604" y="158" font-size="10.2" font-weight="500" letter-spacing="0.06em" fill="{t["ink"]}">PANEL B · 12 GB VRAM ZERO-SUM ON PHOTON (GLM-5.3-FLASH / MAYA)</text>',
        h_zero_axis(t, "fig3-panel-b", 784, 1044, 178, 566, 26.0, [0, 6.5, 13, 19.5, 26], "Mean end-to-end throughput (tok/s, zero-anchored)"),
        f'<text class="sans num" x="774" y="232" font-size="11.5" font-weight="600" text-anchor="end" fill="{t["ink"]}">Built-In NextN MTP</text>',
        f'<text class="mono num" x="774" y="247" font-size="9.0" text-anchor="end" fill="{t["ink3"]}">682 GPU experts · 4.52 GB</text>',
        f'<rect x="784" y="218" width="{w_b1:.1f}" height="28" fill="{t["cy_fill"]}" stroke="{t["cy_stroke"]}" stroke-width="1.2"/>',
        f'<text class="mono num" x="{784 + w_b1 + 7:.1f}" y="236" font-size="10.2" font-weight="500" fill="{t["ink"]}">{b1_mean:.2f} (+{b1_gain_pct:.1f}%)</text>',
        f'<text class="sans num" x="774" y="326" font-size="11.5" font-weight="600" text-anchor="end" fill="{t["ink"]}">Base Profile + NextN</text>',
        f'<text class="mono num" x="774" y="341" font-size="9.0" text-anchor="end" fill="{t["ink3"]}">zero-disk RAM tiering</text>',
        f'<rect x="784" y="312" width="{w_b0:.1f}" height="28" fill="{t["muted_fill"]}" stroke="{t["muted_stroke"]}" stroke-width="1.2"/>',
        f'<text class="mono num" x="{784 + w_b0 + 7:.1f}" y="330" font-size="10.2" font-weight="500" fill="{t["ink2"]}">{b0_e2e:.2f} tok/s</text>',
        f'<text class="sans num" x="774" y="420" font-size="11.5" font-weight="600" text-anchor="end" fill="{t["ink"]}">External DFlash2</text>',
        f'<text class="mono num" x="774" y="435" font-size="9.0" text-anchor="end" fill="{t["verm"]}">717 MB evicted 136 experts</text>',
        f'<rect x="784" y="406" width="{w_b2:.1f}" height="28" fill="{t["verm_fill"]}" stroke="{t["verm"]}" stroke-width="1.2"/>',
        f'<text class="mono num" x="{784 + w_b2 + 7:.1f}" y="424" font-size="10.2" font-weight="500" fill="{t["verm"]}">{b2_mean:.2f} (546 GPU exp)</text>',
        f'<text class="sans num" x="774" y="514" font-size="11.5" font-weight="600" text-anchor="end" fill="{t["ink"]}">DiskSkip4 NVMe Spill</text>',
        f'<text class="mono num" x="774" y="529" font-size="9.0" text-anchor="end" fill="{t["ink3"]}">NVMe expert reads · paced 78.9 s</text>',
        f'<rect x="784" y="500" width="{w_b3:.1f}" height="28" fill="{t["muted_fill"]}" stroke="{t["muted_stroke"]}" stroke-width="1.2"/>',
        f'<text class="mono num" x="{784 + w_b3 + 7:.1f}" y="518" font-size="10.2" font-weight="500" fill="{t["ink2"]}">{b3_e2e:.2f} tok/s E2E</text>',
        f'<rect x="604" y="608" width="552" height="32" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>',
        f'<text class="mono num" x="616" y="628" font-size="9.5" fill="{t["ink2"]}">RAM fetches rose 56.6–63.0/tok -> 70.5–111.2/tok under DFlash2 (Maya by @PeasantSmith)</text>',
    ])
    return desktop_plate(
        t, fonts_css, f"la03-{theme}", "DWG LA-03",
        "DWG LA-03: Nitrous AW-QTIP-64 Cache/Accuracy Regression and 12 GB Speculative Drafter Tradeoff",
        f"Panel A shows Strata 0.4.0 Nitrous slower than lossless across all 5 tasks (83.00-97.56 vs 94.39-123.90 tok/s) and failing T5 60K math (T5_32k_thinking). Panel B shows Photon GLM-5.3-Flash where 717 MB DFlash2 evicted 136 GPU experts so built-in NextN won by +{b1_gain_pct:.1f}%.",
        "DWG LA-03 · WHEN FASTER MODES LOSE ON A 12 GB CARD",
        "CACHE HIT RATE & ZERO-SUM VRAM BUDGET",
        "\"Nitrous\" Slower on 5/5 Tasks; 717 MB Drafter Cost 136 GPU Experts",
        "Two separate projects kept distinct: Qwen 3.8 Flash Next on Strata (Panel A) vs GLM-5.3-Flash on Project Maya (Panel B).",
        body,
        "Sources: abc_results.json (sha256 7eb2559a..., math32k_pass = false) · photon_fast_results.json (sha256 cc0cf81e...)",
        "Photon engine logs: armB1_sweprof_zerodisk_mtp.eng.log (24.24–25.76 tok/s pure decode) & armB2_sweprof_zerodisk_dflash2.eng.log.",
        "Quantization Cache Drop & Drafter Eviction",
        "abc_results.json · photon_fast_results.json",
    )
