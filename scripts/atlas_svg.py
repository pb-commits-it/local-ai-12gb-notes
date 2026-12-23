"""Shared drbee.me Atlas SVG primitives, theme tokens, and embedded OFL fonts."""
from __future__ import annotations

import base64
import html
from pathlib import Path

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "paper": "#EDEBE6",
        "paper_hi": "#F4F2EE",
        "paper_lo": "#E3E1DB",
        "label": "#F3F1EC",
        "ink": "#1B1B22",
        "ink2": "#3D3D47",
        "ink3": "#5E5E68",
        "rule": "rgba(27,27,34,0.26)",
        "rule2": "rgba(27,27,34,0.12)",
        "grid": "rgba(27,27,34,0.045)",
        "cy": "#1F3FA8",
        "cy_stroke": "#1F3FA8",
        "cy_fill": "rgba(31,63,168,0.16)",
        "cy_soft": "rgba(31,63,168,0.09)",
        "muted_fill": "rgba(27,27,34,0.09)",
        "muted_stroke": "rgba(27,27,34,0.32)",
        "verm": "#D8432A",
        "verm_fill": "rgba(216,67,42,0.15)",
    },
    "dark": {
        "paper": "#0A1834",
        "paper_hi": "#10224A",
        "paper_lo": "#07122A",
        "label": "#0E1F44",
        "ink": "#E9E6DD",
        "ink2": "#C4C7D1",
        "ink3": "#99A2B7",
        "rule": "rgba(233,230,221,0.28)",
        "rule2": "rgba(233,230,221,0.13)",
        "grid": "rgba(233,230,221,0.05)",
        "cy": "#1F3FA8",
        "cy_stroke": "#6E9BFF",
        "cy_fill": "rgba(110,155,255,0.28)",
        "cy_soft": "rgba(110,155,255,0.14)",
        "muted_fill": "rgba(233,230,221,0.10)",
        "muted_stroke": "rgba(233,230,221,0.36)",
        "verm": "#EE5C40",
        "verm_fill": "rgba(238,92,64,0.22)",
    },
}


def esc(val: object) -> str:
    return html.escape(str(val), quote=True)


def load_font_css(repo_root: Path) -> str:
    fonts_dir = repo_root / "assets" / "fonts"
    specs = [
        ("Instrument Serif", 400, "normal", "instrument-serif-latin-400-normal.woff2"),
        ("Instrument Serif", 400, "italic", "instrument-serif-latin-400-italic.woff2"),
        ("Inter Tight", 400, "normal", "inter-tight-latin-400-normal.woff2"),
        ("Inter Tight", 500, "normal", "inter-tight-latin-500-normal.woff2"),
        ("Inter Tight", 600, "normal", "inter-tight-latin-600-normal.woff2"),
        ("IBM Plex Mono", 400, "normal", "ibm-plex-mono-latin-400-normal.woff2"),
        ("IBM Plex Mono", 500, "normal", "ibm-plex-mono-latin-500-normal.woff2"),
    ]
    out: list[str] = []
    for fam, wt, style, fname in specs:
        b64 = base64.b64encode((fonts_dir / fname).read_bytes()).decode("ascii")
        out.append(
            f'@font-face{{font-family:"{fam}";font-weight:{wt};font-style:{style};'
            f'src:url("data:font/woff2;base64,{b64}") format("woff2");}}'
        )
    return "\n".join(out)


def style_block(t: dict[str, str], fonts_css: str) -> str:
    return (
        f"<style>\n{fonts_css}\n"
        f'.serif{{font-family:"Instrument Serif",Georgia,serif;fill:{t["ink"]}}}\n'
        f'.sans{{font-family:"Inter Tight",-apple-system,sans-serif;fill:{t["ink"]}}}\n'
        f'.mono{{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums;fill:{t["ink"]}}}\n'
        f".num{{font-variant-numeric:tabular-nums}}\n</style>"
    )


def h_zero_axis(
    t: dict[str, str],
    axis_id: str,
    x0: float,
    x1: float,
    y_top: float,
    y_bot: float,
    vmax: float,
    ticks: list[int | float],
    unit_label: str,
) -> str:
    parts = [f'<g data-axis-id="{esc(axis_id)}" data-axis-min="0" data-axis-max="{vmax}">']
    for tv in ticks:
        xp = x0 + (float(tv) / vmax) * (x1 - x0)
        stroke = t["ink"] if tv == 0 else t["rule2"]
        parts.append(f'<line x1="{xp:.1f}" y1="{y_top:.1f}" x2="{xp:.1f}" y2="{y_bot:.1f}" stroke="{stroke}" stroke-width="1"/>')
        lbl = f"{tv:,}" if isinstance(tv, int) else f"{tv:g}"
        parts.append(
            f'<text class="mono num" x="{xp:.1f}" y="{y_bot + 15:.1f}" font-size="9.5" text-anchor="middle" fill="{t["ink3"]}">{esc(lbl)}</text>'
        )
    parts.append(f'<line x1="{x0:.1f}" y1="{y_bot:.1f}" x2="{x1:.1f}" y2="{y_bot:.1f}" stroke="{t["ink"]}" stroke-width="1"/>')
    parts.append(
        f'<text class="sans" x="{(x0 + x1) / 2:.1f}" y="{y_bot + 31:.1f}" font-size="10.5" text-anchor="middle" fill="{t["ink2"]}">{esc(unit_label)}</text>'
    )
    parts.append("</g>")
    return "\n".join(parts)


def desktop_plate(
    t: dict[str, str],
    fonts_css: str,
    svg_id: str,
    dwg_code: str,
    title_text: str,
    desc_text: str,
    kicker_left: str,
    kicker_right: str,
    headline: str,
    subtitle: str,
    body_svg: str,
    caption_l1: str,
    caption_l2: str,
    subject_cell: str,
    source_cell: str,
) -> str:
    w, h = 1200, 780
    cells = [
        ("PROJECT", "Local-AI 12 GB Inference Notes"),
        ("SHEET SUBJECT", subject_cell),
        ("RAW PROVENANCE", source_cell),
        ("DRAWING", f"{dwg_code} · REV A · NTS"),
        ("DRAWN BY", "Drawn P.E.B. · 2026"),
    ]
    widths = [248, 300, 266, 168, 161]
    tb: list[str] = []
    cx = 28.5
    for idx, ((k, v), cw) in enumerate(zip(cells, widths)):
        if idx > 0:
            tb.append(f'<line x1="{cx:.1f}" y1="706.5" x2="{cx:.1f}" y2="751.5" stroke="{t["rule"]}" stroke-width="1"/>')
        tb.append(f'<text class="mono" x="{cx + 9:.1f}" y="720" font-size="8.2" font-weight="500" letter-spacing="0.08em" fill="{t["ink3"]}">{esc(k)}</text>')
        tb.append(f'<text class="sans num" x="{cx + 9:.1f}" y="739" font-size="11.2" font-weight="500" fill="{t["ink"]}">{esc(v)}</text>')
        cx += cw

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="{svg_id}-t {svg_id}-d">
<title id="{svg_id}-t">{esc(title_text)}</title>
<desc id="{svg_id}-d">{esc(desc_text)}</desc>
{style_block(t, fonts_css)}
<defs>
  <pattern id="{svg_id}-grid" width="24" height="24" patternUnits="userSpaceOnUse">
    <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{t['grid']}" stroke-width="1"/>
  </pattern>
</defs>
<rect x="0" y="0" width="{w}" height="{h}" fill="{t['paper']}"/>
<rect x="24" y="24" width="1152" height="732" fill="url(#{svg_id}-grid)"/>
<rect x="18.5" y="18.5" width="1163" height="743" fill="none" stroke="{t['ink']}" stroke-width="1"/>
<rect x="23.5" y="23.5" width="1153" height="733" fill="none" stroke="{t['rule2']}" stroke-width="1"/>
<text class="mono" x="42" y="47" font-size="10" font-weight="500" letter-spacing="0.08em" fill="{t['ink3']}">{esc(kicker_left)}</text>
<text class="mono" x="1158" y="47" font-size="10" text-anchor="end" letter-spacing="0.06em" fill="{t['ink3']}">{esc(kicker_right)}</text>
<text class="serif" x="42" y="86" font-size="33" letter-spacing="-0.01em">{esc(headline)}</text>
<text class="sans num" x="42" y="111" font-size="13" fill="{t['ink2']}">{esc(subtitle)}</text>
<line x1="36" y1="126.5" x2="1164" y2="126.5" stroke="{t['rule']}" stroke-width="1"/>
{body_svg}
<line x1="36" y1="652.5" x2="1164" y2="652.5" stroke="{t['rule']}" stroke-width="1"/>
<text class="mono num" x="42" y="671" font-size="9.4" fill="{t['ink2']}">{esc(caption_l1)}</text>
<text class="mono num" x="42" y="689" font-size="9.2" fill="{t['ink3']}">{esc(caption_l2)}</text>
<rect x="28.5" y="706.5" width="1143" height="45" fill="{t['label']}" stroke="{t['ink']}" stroke-width="1"/>
{''.join(tb)}
</svg>
'''


def phone_plate(
    t: dict[str, str],
    fonts_css: str,
    svg_id: str,
    dwg_code: str,
    title_text: str,
    desc_text: str,
    kicker: str,
    headline: str,
    subtitle: str,
    body_svg: str,
    caption: str,
) -> str:
    w, h = 560, 880
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="{svg_id}-t {svg_id}-d">
<title id="{svg_id}-t">{esc(title_text)}</title>
<desc id="{svg_id}-d">{esc(desc_text)}</desc>
{style_block(t, fonts_css)}
<rect x="0" y="0" width="{w}" height="{h}" fill="{t['paper']}"/>
<rect x="18.5" y="18.5" width="523" height="843" fill="none" stroke="{t['ink']}" stroke-width="1"/>
<rect x="22.5" y="22.5" width="515" height="835" fill="none" stroke="{t['rule2']}" stroke-width="1"/>
<text class="mono" x="36" y="46" font-size="9.5" font-weight="500" letter-spacing="0.07em" fill="{t['ink3']}">{esc(kicker)}</text>
<text class="serif" x="36" y="78" font-size="25">{esc(headline)}</text>
<text class="sans num" x="36" y="100" font-size="11.5" fill="{t['ink2']}">{esc(subtitle)}</text>
<line x1="32" y1="114.5" x2="528" y2="114.5" stroke="{t['rule']}" stroke-width="1"/>
{body_svg}
<line x1="32" y1="786.5" x2="528" y2="786.5" stroke="{t['rule']}" stroke-width="1"/>
<text class="mono num" x="36" y="805" font-size="9" fill="{t['ink2']}">{esc(caption)}</text>
<rect x="28.5" y="818.5" width="503" height="34" fill="{t['label']}" stroke="{t['ink']}" stroke-width="1"/>
<text class="mono" x="38" y="839" font-size="9.5" font-weight="500" fill="{t['ink']}">{esc(dwg_code)} · REV A · SCALE NTS · Drawn P.E.B. · 2026</text>
</svg>
'''
