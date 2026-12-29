"""Builders for DWG LA-01 and DWG LA-02 in light, dark, and phone."""
from __future__ import annotations

from scripts.svg_plates import THEMES, desktop_plate, esc, h_zero_axis, phone_plate


def _hbar_row(
    t: dict[str, str], x0: float, x1: float, vmax: float, yc: float, label: str, sub: str,
    val: float, lo: float | None, hi: float | None, val_txt: str, style: str = "cy"
) -> str:
    fill = t["cy_fill"] if style == "cy" else (t["verm_fill"] if style == "verm" else t["muted_fill"])
    stroke = t["cy_stroke"] if style == "cy" else (t["verm"] if style == "verm" else t["muted_stroke"])
    w = (val / vmax) * (x1 - x0)
    parts = [
        f'<text class="sans num" x="{x0 - 10:.1f}" y="{yc - 3:.1f}" font-size="11.5" font-weight="600" text-anchor="end" fill="{t["ink"]}">{esc(label)}</text>',
        f'<text class="mono num" x="{x0 - 10:.1f}" y="{yc + 12:.1f}" font-size="9.0" text-anchor="end" fill="{t["ink3"]}">{esc(sub)}</text>',
        f'<rect x="{x0:.1f}" y="{yc - 13:.1f}" width="{max(w, 2.0):.1f}" height="22" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>',
    ]
    if lo is not None and hi is not None and hi > lo:
        xl = x0 + (lo / vmax) * (x1 - x0)
        xh = x0 + (hi / vmax) * (x1 - x0)
        parts.append(f'<line x1="{xl:.1f}" y1="{yc - 2:.1f}" x2="{xh:.1f}" y2="{yc - 2:.1f}" stroke="{stroke}" stroke-width="2"/>')
        parts.append(f'<line x1="{xl:.1f}" y1="{yc - 7:.1f}" x2="{xl:.1f}" y2="{yc + 3:.1f}" stroke="{stroke}" stroke-width="1.4"/>')
        parts.append(f'<line x1="{xh:.1f}" y1="{yc - 7:.1f}" x2="{xh:.1f}" y2="{yc + 3:.1f}" stroke="{stroke}" stroke-width="1.4"/>')
    xt = x0 + max(w, (hi / vmax) * (x1 - x0) if hi else 0.0) + 7.0
    parts.append(f'<text class="mono num" x="{xt:.1f}" y="{yc + 2:.1f}" font-size="10.2" font-weight="500" fill="{t["ink"]}">{esc(val_txt)}</text>')
    return "\n".join(parts)


def build_fig1(data: dict, theme: str, fonts_css: str, phone: bool = False) -> str:
    t = THEMES["light" if phone else theme]
    s11 = {f["filename"]: f["summary"]["decode_tok_s"] for f in data["qwen36"]["logs"]}
    abc = data["swap"]["strata_abc_summary"]
    sp0230 = data["real_use"]["strata_photon_0230"]["decode_gen_ge128"]

    if phone:
        body = "\n".join([
            f'<text class="mono" x="36" y="138" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL A · ACTIVE MOE VS DENSE (LLAMA.CPP, N = 299)</text>',
            h_zero_axis(t, "fig1p-a", 198, 456, 152, 392, 65.0, [0, 20, 40, 60], "Decode tok/s (axis starts at 0)"),
            _hbar_row(t, 198, 456, 65.0, 184, "Qwen 3.6 27B Dense", "28t->128t · n = 1", s11["llama-qwen36.log"]["median"], None, None, "4.62", "muted"),
            _hbar_row(t, 198, 456, 65.0, 244, "35B-A3B MoE (base)", "~3B active · n = 58", s11["llama-qwen36-moe.log"]["median"], s11["llama-qwen36-moe.log"]["min"], s11["llama-qwen36-moe.log"]["max"], "48.45 (10.5×)", "cy"),
            _hbar_row(t, 198, 456, 65.0, 304, "35B-A3B MoE (128K)", "moe-ctx · n = 103", s11["llama-qwen36-moe-ctx.log"]["median"], s11["llama-qwen36-moe-ctx.log"]["p10"], s11["llama-qwen36-moe-ctx.log"]["p90"], "53.02", "cy"),
            _hbar_row(t, 198, 456, 65.0, 364, "35B-A3B (ncmoe29)", "128K split · n = 137", s11["llama-qwen36-moe-ncmoe29.log"]["median"], s11["llama-qwen36-moe-ncmoe29.log"]["p10"], s11["llama-qwen36-moe-ncmoe29.log"]["p90"], "55.05", "cy"),
            f'<line x1="36" y1="438" x2="524" y2="438" stroke="{t["rule"]}" stroke-width="1"/>',
            f'<text class="mono" x="36" y="462" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL B · EXLLAMA (EXL3) VS STRATA (IQ3_S)</text>',
            h_zero_axis(t, "fig1p-b", 198, 452, 476, 738, 135.0, [0, 40, 80, 120], "Decode tok/s (axis starts at 0)"),
            _hbar_row(t, 198, 452, 135.0, 504, "ExLlama v3 (Oct 4)", "EXL3 warm · n = 4", 24.7, 21.1, 25.9, "24.7", "muted"),
            _hbar_row(t, 198, 452, 135.0, 556, "ExLlama v3 (Sep 22)", "EXL3 warm · n = 39", 28.2, 25.1, 28.5, "28.2", "muted"),
            _hbar_row(t, 198, 452, 135.0, 608, "Strata 0.1.48", "IQ3_S 5-task · 4/4", abc["arm_a_0148_baseline"]["decode_tok_s"]["median"], 77.47, 98.14, "92.55", "muted"),
            _hbar_row(t, 198, 452, 135.0, 660, "Strata 0.4.0 Lossless", "IQ3_S 5-task · 4/4", abc["arm_b_040_lossless"]["decode_tok_s"]["median"], 94.39, 123.90, "105.02", "cy"),
            _hbar_row(t, 198, 452, 135.0, 712, "0.23.0 Testbed Live", "uncontrolled · n = 1,864", sp0230["median"], sp0230["p10"], sp0230["p90"], "75.4", "muted"),
        ])
        return phone_plate(
            t, fonts_css, "la01-phone", "DWG LA-01",
            "DWG LA-01 (mobile): Active MoE vs Dense (n=1) and Cross-Build Comparison (~3-4x) on One 12 GB Card",
            "Panel A compares Qwen 3.6 Dense 27B (4.62 tok/s, single run n=1) with MoE 35B-A3B (48.45-55.05 tok/s). Panel B compares ExLlama v3 EXL3 (24.7-28.2 tok/s) with Strata 0.4.0 lossless IQ3_S (105.02 tok/s median across 5 tasks, different quantizations) and uncontrolled 0.23.0 testbed logs (75.4 tok/s median).",
            "DWG LA-01 · BANDWIDTH & ENGINE/BUILD COMPARISON",
            "Active MoE (~10×, n = 1) & Engine/Build (~3–4×)",
            "One 12 GB RTX 5070, Ryzen 7 9700X, 64 GB DDR5, unheatsinked 2 TB NVMe SSD",
            body,
            "PCIe 4.0: 26.7–28.9 GB/s · Photon DDR5: 54.8 GB/s (rel.) · Photon DiskSkip4: 2.45 tok/s",
        )

    tiers = [
        ("12 GB GDDR7 VRAM", "Hot experts + 32K QSA cells"),
        ("PCIe 4.0 x16 Bus", "26.7–28.9 GB/s host->GPU"),
        ("64 GB DDR5 RAM", "54.8 GB/s Photon ASM (released)"),
        ("2 TB NVMe SSD", "Photon DiskSkip4: 2.45 tok/s E2E"),
    ]
    tier_boxes = []
    for i, (k, v) in enumerate(tiers):
        bx = 42 + i * 282
        tier_boxes.append(f'<rect x="{bx}" y="140" width="270" height="44" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>')
        tier_boxes.append(f'<text class="mono num" x="{bx + 10}" y="158" font-size="9.5" font-weight="500" fill="{t["cy_stroke"]}">{esc(k)}</text>')
        tier_boxes.append(f'<text class="sans num" x="{bx + 10}" y="175" font-size="11.2" fill="{t["ink2"]}">{esc(v)}</text>')

    body = "\n".join([
        *tier_boxes,
        f'<line x1="592" y1="202" x2="592" y2="636" stroke="{t["rule"]}" stroke-width="1" stroke-dasharray="4 4"/>',
        f'<text class="mono" x="42" y="214" font-size="10.2" font-weight="500" letter-spacing="0.06em" fill="{t["ink"]}">PANEL A · DENSE 27B (N = 1) VS MOE 35B-A3B ON LLAMA.CPP (N = 299)</text>',
        h_zero_axis(t, "fig1-panel-a", 220, 492, 232, 588, 65.0, [0, 15, 30, 45, 60], "Decode speed (tok/s, zero-anchored)"),
        _hbar_row(t, 220, 492, 65.0, 272, "Qwen 3.6 27B Dense", "27B active · 28t->128t · n = 1", 4.62, None, None, "4.62 tok/s", "muted"),
        _hbar_row(t, 220, 492, 65.0, 358, "Qwen 3.6 35B-A3B MoE", "~3B active · base slot · n = 58", 48.45, 45.09, 49.30, "48.45 (10.5×)", "cy"),
        _hbar_row(t, 220, 492, 65.0, 444, "35B-A3B MoE (128K)", "moe-ctx · p10–p90 · n = 103", 53.02, 48.06, 55.48, "53.02 tok/s", "cy"),
        _hbar_row(t, 220, 492, 65.0, 530, "35B-A3B MoE (ncmoe29)", "128K tuned · p10–p90 · n = 137", 55.05, 48.45, 58.72, "55.05 tok/s", "cy"),
        f'<text class="mono" x="612" y="214" font-size="10.0" font-weight="500" letter-spacing="0.05em" fill="{t["ink"]}">PANEL B · QWEN 3.8 FLASH NEXT ACROSS BUILDS &amp; ENGINES (NOT ISOLATED SWAP)</text>',
        h_zero_axis(t, "fig1-panel-b", 796, 1062, 232, 588, 135.0, [0, 30, 60, 90, 120], "Decode speed (tok/s, zero-anchored)"),
        _hbar_row(t, 796, 1062, 135.0, 264, "ExLlama v3 (Oct 4)", "EXL3 · warm med · n = 4 (5 runs)", 24.70, 21.10, 25.90, "24.7 tok/s", "muted"),
        _hbar_row(t, 796, 1062, 135.0, 326, "ExLlama v3 (Sep 22)", "EXL3 · warm med · n = 39 (40 runs)", 28.20, 25.10, 28.50, "28.2 tok/s", "muted"),
        _hbar_row(t, 796, 1062, 135.0, 388, "Strata 0.1.48 Base", "46.84 GiB IQ3_S · 5-task (~3.3×)", 92.55, 77.47, 98.14, "92.55 tok/s", "muted"),
        _hbar_row(t, 796, 1062, 135.0, 450, "Strata 0.4.0 Lossless", "46.84 GiB IQ3_S · +13.5% vs 0.1.48", 105.02, 94.39, 123.90, "105.02 (3.7×)", "cy"),
        _hbar_row(t, 796, 1062, 135.0, 512, "Strata 0.4.0 Live", "uncontrolled log >=128t · n = 1,217", 85.8, 77.5, 100.1, "85.8 med", "muted"),
        _hbar_row(t, 796, 1062, 135.0, 566, "0.23.0 Testbed Live", "uncontrolled log >=128t · n = 1,864", 75.4, 68.0, 86.6, "75.4 med", "muted"),
    ])
    return desktop_plate(
        t, fonts_css, f"la01-{theme}", "DWG LA-01",
        "DWG LA-01: Memory Hierarchy, Active MoE vs Dense (~10.5x, n=1), and Cross-Build Comparison (~3-4x) on One 12 GB Card",
        "Panel A compares Qwen 3.6 Dense 27B (4.62 tok/s, single run n=1) vs MoE 35B-A3B (48.45-55.05 tok/s). Panel B compares ExLlama v3 EXL3 (24.7-28.2 tok/s) with Niko Veit's Strata 0.1.48 (92.55 tok/s) and 0.4.0 lossless (105.02 tok/s median across 5 tasks on 46.84 GiB IQ3_S; quantization and engine both changed) plus uncontrolled multi-day serving logs.",
        "DWG LA-01 · MEMORY BANDWIDTH & ENGINE/BUILD COMPARISON",
        "ONE 12 GB RTX 5070 · RYZEN 7 9700X · 64 GB DDR5",
        "Active MoE Beat Dense (~10×, n = 1); Engine + IQ3_S Build Ran ~3–4× Faster",
        "ExLlama EXL3 vs Strata 46.84 GiB IQ3_S (quantization & file size also changed, not a single-variable swap); Strata by Niko Veit (@coldniko).",
        body,
        "Sources: llama-qwen36*.log (n = 299; dense n = 1) · flashnext-*-server.log (n = 61) · abc_results.json (sha256 7eb2559a...)",
        "Uncontrolled multi-day testbed logs (not A/B): strata-q8g-040 & strata-q8g-0230 (>=4K read 2,708 vs 2,385 tok/s; decode 75.4 vs 85.8 tok/s).",
        "Bandwidth Ceiling, MoE Scaling & Engine Builds",
        "llama-qwen36*.log · abc_results.json",
    )


def build_fig2(data: dict, theme: str, fonts_css: str, phone: bool = False) -> str:
    t = THEMES["light" if phone else theme]
    abc = data["abc"]
    t3_b = abc["arm_b_040_lossless"]["tasks"]["T3_8k_turn1"]
    t4_b = abc["arm_b_040_lossless"]["tasks"]["T4_8k_turn2_cached"]
    t3_a = abc["arm_a_0148_baseline"]["tasks"]["T3_8k_turn1"]
    t4_a = abc["arm_a_0148_baseline"]["tasks"]["T4_8k_turn2_cached"]
    t3_c = abc["arm_c_040_nitrous"]["tasks"]["T3_8k_turn1"]
    t4_c = abc["arm_c_040_nitrous"]["tasks"]["T4_8k_turn2_cached"]
    r0230 = data["real_use"]["strata_photon_0230"]["prefill_read_ge4096"]
    r040 = data["real_use"]["strata_040_prior"]["prefill_read_ge4096"]

    if phone:
        body = "\n".join([
            f'<text class="mono" x="36" y="138" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL A · 15.8K MULTI-TURN TTFT (8.64 S -> 0.42 S)</text>',
            h_zero_axis(t, "fig2p-a", 198, 456, 152, 392, 10.0, [0, 2, 4, 6, 8, 10], "Time to first token (seconds, lower is faster)"),
            _hbar_row(t, 198, 456, 10.0, 184, "Turn 1 Cold (0.4.0)", "15,567 prompt tok", t3_b["ttft_ms"] / 1000.0, None, None, "8.64 s", "muted"),
            _hbar_row(t, 198, 456, 10.0, 240, "Turn 2 Cached (0.4.0)", "15,784 tok · 20.5×", t4_b["ttft_ms"] / 1000.0, None, None, "0.42 s", "cy"),
            _hbar_row(t, 198, 456, 10.0, 296, "Turn 2 Cached (0.1.48)", "15,770 tok · 18.7×", t4_a["ttft_ms"] / 1000.0, None, None, "0.44 s", "cy"),
            _hbar_row(t, 198, 456, 10.0, 352, "Turn 2 Cached (Nitrous)", "15,813 tok · 17.9×", t4_c["ttft_ms"] / 1000.0, None, None, "0.46 s", "muted"),
            f'<line x1="36" y1="438" x2="524" y2="438" stroke="{t["rule"]}" stroke-width="1"/>',
            f'<text class="mono" x="36" y="462" font-size="10" font-weight="500" fill="{t["ink"]}">PANEL B · 60K PROMPT &amp; UNCONTROLLED &gt;=4K LOGS</text>',
            h_zero_axis(t, "fig2p-b", 198, 444, 476, 738, 3400.0, [0, 1000, 2000, 3000], "Prompt reading speed (tok/s, axis starts at 0)"),
            _hbar_row(t, 198, 444, 3400.0, 504, "T5 60K Lossless", "22.73 s TTFT · PASS", 2637.1, None, None, "2,637", "cy"),
            _hbar_row(t, 198, 444, 3400.0, 556, "T5 60K Baseline", "27.41 s TTFT · PASS", 2186.9, None, None, "2,187", "muted"),
            _hbar_row(t, 198, 444, 3400.0, 608, "T5 60K Nitrous", "32.51 s TTFT · FAIL", 1843.9, None, None, "1,844 FAIL", "verm"),
            _hbar_row(t, 198, 444, 3400.0, 660, "0.4.0 Live (>=4K)", "uncontrolled · n = 247", r040["lower_median"], r040["p10"], r040["p90"], "2,385", "muted"),
            _hbar_row(t, 198, 444, 3400.0, 712, "0.23.0 Testbed (>=4K)", "uncontrolled · n = 156", r0230["lower_median"], r0230["p10"], r0230["p90"], "2,708 (~+14%)", "cy"),
        ])
        return phone_plate(
            t, fonts_css, "la02-phone", "DWG LA-02",
            "DWG LA-02 (mobile): KV Prefix Caching (20.5x) and 60K Long-Context Prefill",
            "Panel A shows 15.8K follow-up TTFT dropping from 8.64 s to 0.42 s (100% VRAM block-read hits on 0.4.0 arms). Panel B shows 59,945-token T5_32k_thinking prompt reading and uncontrolled >=4K testbed logs (~+14%, n=156 vs 247, not a controlled A/B).",
            "DWG LA-02 · PREFIX CACHE & 60K CONTEXT",
            "Prefix Cache (20.5×) & 60K Prompt Cost",
            "32,768 VRAM QSA cells + 1.55 GiB pinned DDR5 · 100% VRAM hits (0.4.0 arms)",
            body,
            "T5 59,945 tokens: 22.73 s lossless (PASS) · uncontrolled >=4K logs: 2,708 vs 2,385 tok/s",
        )

    body = "\n".join([
        f'<line x1="576" y1="144" x2="576" y2="636" stroke="{t["rule"]}" stroke-width="1" stroke-dasharray="4 4"/>',
        f'<text class="mono" x="42" y="158" font-size="10.2" font-weight="500" letter-spacing="0.06em" fill="{t["ink"]}">PANEL A · KV PREFIX CACHING ON 15.6K -> 15.8K FOLLOW-UP TURNS</text>',
        h_zero_axis(t, "fig2-panel-a", 224, 488, 178, 566, 10.0, [0, 2, 4, 6, 8, 10], "Time to first token in seconds (lower is faster, zero-anchored)"),
        _hbar_row(t, 224, 488, 10.0, 214, "0.1.48 Turn 1 (Cold)", "15,567 prompt tok", t3_a["ttft_ms"] / 1000.0, None, None, "8.15 s", "muted"),
        _hbar_row(t, 224, 488, 10.0, 272, "0.1.48 Turn 2 (Cached)", "15,770 tok · 18.7× faster", t4_a["ttft_ms"] / 1000.0, None, None, "0.44 s", "cy"),
        _hbar_row(t, 224, 488, 10.0, 344, "0.4.0 Lossless Turn 1", "15,567 prompt tok", t3_b["ttft_ms"] / 1000.0, None, None, "8.64 s", "muted"),
        _hbar_row(t, 224, 488, 10.0, 402, "0.4.0 Lossless Turn 2", "15,784 tok · 20.5× faster", t4_b["ttft_ms"] / 1000.0, None, None, "0.42 s (37,494 tok/s)", "cy"),
        _hbar_row(t, 224, 488, 10.0, 474, "0.4.0 Nitrous Turn 1", "15,567 prompt tok", t3_c["ttft_ms"] / 1000.0, None, None, "8.21 s", "muted"),
        _hbar_row(t, 224, 488, 10.0, 532, "0.4.0 Nitrous Turn 2", "15,813 tok · 17.9× faster", t4_c["ttft_ms"] / 1000.0, None, None, "0.46 s", "muted"),
        f'<rect data-box-id="fig2-panel-a-footer" x="42" y="608" width="514" height="32" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>',
        f'<text data-in-box="fig2-panel-a-footer" class="mono num" x="54" y="628" font-size="9.1" fill="{t["ink2"]}">KV tiering: 32,768 / 131,072 VRAM QSA cells + 1.55 GiB pinned DDR5 (100% hits, 0.4.0)</text>',
        f'<text class="mono" x="596" y="158" font-size="10.0" font-weight="500" letter-spacing="0.05em" fill="{t["ink"]}">PANEL B · 59,945-TOKEN T5 PROMPT &amp; UNCONTROLLED &gt;= 4,096-TOKEN TESTBED LOGS</text>',
        h_zero_axis(t, "fig2-panel-b", 792, 1054, 178, 566, 3400.0, [0, 850, 1700, 2550, 3400], "Prompt reading throughput (tok/s, higher is faster, zero-anchored)"),
        _hbar_row(t, 792, 1054, 3400.0, 224, "T5 0.4.0 Lossless", "59,945 tok · 22.73 s TTFT", 2637.10, None, None, "2,637 tok/s PASS", "cy"),
        _hbar_row(t, 792, 1054, 3400.0, 298, "T5 0.1.48 Baseline", "59,945 tok · 27.41 s TTFT", 2186.87, None, None, "2,187 tok/s PASS", "muted"),
        _hbar_row(t, 792, 1054, 3400.0, 372, "T5 0.4.0 Nitrous", "59,945 tok · 32.51 s TTFT", 1843.85, None, None, "1,844 tok/s FAIL", "verm"),
        f'<line x1="596" y1="418" x2="1156" y2="418" stroke="{t["rule2"]}" stroke-width="1"/>',
        _hbar_row(t, 792, 1054, 3400.0, 462, "0.4.0 Live >=4K Log", "uncontrolled · n = 247 (p10–p90)", r040["lower_median"], r040["p10"], r040["p90"], "2,385 med", "muted"),
        _hbar_row(t, 792, 1054, 3400.0, 532, "0.23.0 Testbed >=4K", "uncontrolled log · n = 156 · max 3,186", r0230["lower_median"], r0230["p10"], r0230["p90"], "2,708 (~+14%)", "cy"),
        f'<rect x="596" y="608" width="560" height="32" fill="{t["paper_hi"]}" stroke="{t["rule"]}" stroke-width="1"/>',
        f'<text class="mono num" x="608" y="628" font-size="9.6" fill="{t["ink2"]}">Zen 5 2-plane D8/E8 VBMI + zen5_iq_gu_2r_nb_nt1_4_asm (0.000 ULP startup check)</text>',
    ])
    return desktop_plate(
        t, fonts_css, f"la02-{theme}", "DWG LA-02",
        "DWG LA-02: KV Prefix Caching (8.64 s to 0.42 s TTFT) and 60K Long-Context Prefill Cost",
        "Panel A shows multi-turn conversation prefix reuse cutting 15.8K prompt TTFT by 20.5x on Strata 0.4.0 lossless (100% VRAM block-read hits on 0.4.0 arms; 97.0-99.6% on 0.1.48). Panel B compares 59,945-token T5_32k_thinking prompt reading and uncontrolled >=4,096-token testbed logs (~+14% median, n=156 vs 247, not a controlled A/B).",
        "DWG LA-02 · CONVERSATION PREFIX CACHE & LONG-CONTEXT PREFILL",
        "131,072 MAX CONTEXT · INT8 KV STREAMING",
        "Prefix Reuse Cut 15.8K Turn-2 Wait to 0.42 s (20.5×); 60K Read in 22.73 s",
        "Measured on Qwen3.8-Flash-Next IQ3_S (46.84 GiB · checkpoint link in README) across Strata 0.1.48, 0.4.0, and 0.23.0 testbed.",
        body,
        "Sources: abc_results.json T3_8k_turn1, T4_8k_turn2_cached & T5_32k_thinking (sha256 7eb2559a...)",
        "Uncontrolled >=4,096-token testbed logs (not A/B): strata-q8g-0230 (n = 156, 2,708 tok/s) vs strata-q8g-040 (n = 247, 2,385 tok/s).",
        "Prefix Caching & 60K Long-Context Prefill",
        "abc_results.json · engine-128k.log",
    )
