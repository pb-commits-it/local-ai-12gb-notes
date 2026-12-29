#!/usr/bin/env python3
"""Verify SHA256SUMS, manifest SHA-256 consistency, prose and SVG numeric allowlist, SVG axes, git identity, and hygiene rules."""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.provenance_rules import (
    GLOBAL_HYGIENE_REGEXES,
    METRIC_RE,
    PROSE_STYLE_HYGIENE_REGEXES,
    RANGE_METRIC_RE,
    VERIFIED_METRIC_LEDGER,
    find_disallowed_ipv4,
    verify_dataset_invariants,
)

CHECKSUMMED_GLOBS: tuple[str, ...] = (
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "README.md",
    "writeup.md",
    "assets/fonts/OFL-*.txt",
    "assets/fonts/*.woff2",
    "data/*.json",
    "data/*.csv",
    "figures/*.svg",
    "figures/*.png",
    "scripts/*.py",
)

REQUIRED_OFL_FILES: tuple[str, ...] = (
    "assets/fonts/OFL-Instrument-Serif.txt",
    "assets/fonts/OFL-Inter-Tight.txt",
    "assets/fonts/OFL-IBM-Plex-Mono.txt",
)

REQUIRED_STRINGS_WRITEUP: tuple[str, ...] = (
    "one 12 GB RTX 5070, Ryzen 7 9700X, 64 GB DDR5, and one unheatsinked 2 TB NVMe SSD",
    "rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF",
    "Niko Veit",
    "@coldniko",
    "Peasant Smith",
    "@PeasantSmith",
    "stayed under its cap without needing to slow down",
)

SVG_NS = "{http://www.w3.org/2000/svg}"
_CORP_SUFFIXES = {"inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "plc"}


def _words(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKC", text).lower().replace("ß", "ss").replace("ς", "σ")
    decomposed = unicodedata.normalize("NFKD", folded)
    plain = "".join(c for c in decomposed if not unicodedata.category(c).startswith("M"))
    out: list[str] = []
    for token in re.findall(r"[^\W_]+", plain):
        if token in _CORP_SUFFIXES:
            continue
        for sfx in sorted(_CORP_SUFFIXES, key=len, reverse=True):
            if token.endswith(sfx) and len(token) - len(sfx) >= 5:
                token = token[: -len(sfx)]
                break
        out.append(token)
    return out


def _has_boundary_hit(words: list[str], targets: set[str], max_len: int) -> bool:
    for start in range(len(words)):
        joined = ""
        for end in range(start, len(words)):
            joined += words[end]
            if joined in targets:
                return True
            if len(joined) >= max_len:
                break
    return False


def _scan_optional_policy_dir(root: Path, policy_dir: Path | None) -> list[str]:
    if policy_dir is None:
        return []
    if not policy_dir.is_dir():
        return [f"missing_policy_dir:{policy_dir.name}"]

    loaded: dict[str, tuple[set[str], int, bool]] = {}
    for fpath in sorted(policy_dir.glob("*.txt")):
        if not fpath.is_file():
            continue
        lines = fpath.read_text(encoding="utf-8").splitlines()
        docs_only = False
        for ln in lines:
            stripped = ln.strip()
            if stripped:
                docs_only = re.fullmatch(r"#\s*scope\s*:\s*docs", stripped, re.IGNORECASE) is not None
                break
        targets = {
            "".join(_words(ln))
            for ln in lines
            if ln.strip() and not ln.lstrip().startswith("#")
        }
        targets.discard("")
        loaded[fpath.stem] = (targets, max((len(t) for t in targets), default=0), docs_only)
    if not loaded:
        return []

    issues: list[str] = []
    scan_globs = (
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
        "README.md",
        "writeup.md",
        "pyproject.toml",
        "data/*.json",
        "data/*.csv",
        "figures/*.svg",
        "scripts/*.py",
        "tests/*.py",
    )
    for pat in scan_globs:
        for p in sorted(root.glob(pat)):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            txt = p.read_text(encoding="utf-8")
            if p.suffix == ".svg":
                txt = re.sub(r"data:font/woff2;base64,[A-Za-z0-9+/=]+", "", txt)
            toks = _words(txt)
            for list_name, (targets, max_len, docs_only) in loaded.items():
                if docs_only and p.suffix not in {".md", ".txt"}:
                    continue
                if targets and _has_boundary_hit(toks, targets, max_len):
                    issues.append(f"policy_hit:{list_name}:{rel}")
    return issues


def _check_sha256sums(root: Path) -> list[str]:
    sums_file = root / "SHA256SUMS"
    if not sums_file.is_file():
        return ["missing_file:SHA256SUMS"]
    recorded: dict[str, str] = {}
    issues: list[str] = []
    for lineno, line in enumerate(sums_file.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            issues.append(f"malformed_sha256sums_line:{lineno}")
            continue
        recorded[parts[1]] = parts[0]
        target = root / parts[1]
        if not target.is_file():
            issues.append(f"sha256sums_missing_target:{parts[1]}")
        elif hashlib.sha256(target.read_bytes()).hexdigest() != parts[0]:
            issues.append(f"sha256_digest_mismatch:{parts[1]}")
    for pat in CHECKSUMMED_GLOBS:
        for p in sorted(root.glob(pat)):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                if rel not in recorded:
                    issues.append(f"unlisted_in_sha256sums:{rel}")
    return issues


def _scan_text_hygiene(rel: str, text: str, *, check_prose_style: bool = False) -> list[str]:
    issues: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, rx in GLOBAL_HYGIENE_REGEXES:
            if rx.search(line):
                issues.append(f"hazard:{name}:{rel}:{lineno}")
        if check_prose_style:
            for name, rx in PROSE_STYLE_HYGIENE_REGEXES:
                if rx.search(line):
                    issues.append(f"hazard:{name}:{rel}:{lineno}")
        for _ip in find_disallowed_ipv4(line):
            issues.append(f"hazard:non_doc_ipv4:{rel}:{lineno}")
    return issues


def _norm_unit(unit: str) -> str:
    return "tokens" if unit == "token" else unit


def _check_metric_parity(rel: str, text: str) -> list[str]:
    """Verify both single metrics and both endpoints of numeric ranges against VERIFIED_METRIC_LEDGER."""
    issues: list[str] = []
    for m in METRIC_RE.finditer(text):
        val = m.group(1) or m.group(3)
        unit = _norm_unit(m.group(2) or m.group(4))
        if val not in VERIFIED_METRIC_LEDGER.get(unit, set()):
            issues.append(f"unbacked_metric:{rel}:{val} {unit}")
    for m in RANGE_METRIC_RE.finditer(text):
        v1 = m.group(1) or m.group(4)
        v2 = m.group(2) or m.group(5)
        unit = _norm_unit(m.group(3) or m.group(6))
        allowed = VERIFIED_METRIC_LEDGER.get(unit, set())
        if v1 not in allowed:
            issues.append(f"unbacked_metric:{rel}:{v1} {unit}")
        if v2 not in allowed:
            issues.append(f"unbacked_metric:{rel}:{v2} {unit}")
    return issues


def _check_svgs(root: Path) -> list[str]:
    issues: list[str] = []
    svgs = sorted((root / "figures").glob("*.svg"))
    pngs = sorted((root / "figures").glob("*.png"))
    if len(svgs) != 12:
        issues.append(f"expected_12_svgs_found_{len(svgs)}")
    if len(pngs) != 8:
        issues.append(f"expected_8_pngs_found_{len(pngs)}")
    for svg_path in svgs:
        rel = svg_path.relative_to(root).as_posix()
        raw = svg_path.read_text(encoding="utf-8")
        stripped = re.sub(r"data:font/woff2;base64,[A-Za-z0-9+/=]+", "", raw)
        issues.extend(_scan_text_hygiene(rel, stripped, check_prose_style=True))
        if "uncensored" in stripped.lower() or "rsalone" in stripped.lower():
            issues.append(f"svg_contains_disallowed_model_slug:{rel}")
        root_el = ET.fromstring(raw)
        title_txt = (root_el.findtext(f"{SVG_NS}title") or "").strip()
        desc_txt = (root_el.findtext(f"{SVG_NS}desc") or "").strip()
        if not title_txt:
            issues.append(f"svg_missing_title:{rel}")
        if not desc_txt:
            issues.append(f"svg_missing_desc:{rel}")
        expected_bg = "#0A1834" if svg_path.name.endswith("-dark.svg") else "#EDEBE6"
        first_rect = root_el.find(f"{SVG_NS}rect")
        if first_rect is None or first_rect.attrib.get("fill") != expected_bg:
            issues.append(f"svg_ground_token_mismatch:{rel}")
        all_text = "\n".join([title_txt, desc_txt, *["".join(el.itertext()) for el in root_el.iter(f"{SVG_NS}text")]])
        if "Drawn P.E.B." not in all_text or "DWG LA-0" not in all_text:
            issues.append(f"svg_missing_titleblock:{rel}")
        issues.extend(_check_metric_parity(rel, all_text))
        axes = [el for el in root_el.iter(f"{SVG_NS}g") if "data-axis-id" in el.attrib]
        if not axes:
            issues.append(f"svg_missing_zero_axis_group:{rel}")
        for ax in axes:
            ax_id = ax.attrib.get("data-axis-id", "unknown")
            if ax.attrib.get("data-axis-min") != "0":
                issues.append(f"svg_axis_not_zero_anchored:{rel}:{ax_id}")
            ticks = {"".join(t.itertext()).strip() for t in ax.iter(f"{SVG_NS}text")}
            if "0" not in ticks and "0h" not in ticks:
                issues.append(f"svg_axis_missing_zero_tick:{rel}:{ax_id}")
        if svg_path.name.startswith("fig4-nvme-thermal-trace"):
            max_segs = [el for el in root_el.iter(f"{SVG_NS}polyline") if el.attrib.get("data-series") == "max"]
            p50_segs = [el for el in root_el.iter(f"{SVG_NS}polyline") if el.attrib.get("data-series") == "p50"]
            peaks = [el for el in root_el.iter(f"{SVG_NS}circle") if el.attrib.get("data-peak-c") == "78.85"]
            if len(max_segs) != 6 or len(p50_segs) != 6 or not peaks:
                issues.append(f"svg_fig4_gap_segments_mismatch:{rel}")
    return issues


def _has_allowed_signers_file(root: Path) -> bool:
    cfg = subprocess.run(
        ["git", "-C", str(root), "config", "--get", "gpg.ssh.allowedSignersFile"],
        capture_output=True,
        text=True,
    )
    if cfg.returncode != 0 or not cfg.stdout.strip():
        return False
    p = Path(cfg.stdout.strip()).expanduser()
    if not p.is_absolute():
        p = (root / p).resolve()
    return p.is_file()


def _check_git_identity(root: Path, *, check_signatures: bool = False) -> list[str]:
    allowed_author = "288492227+pb-commits-it@users.noreply.github.com"
    allowed_committers = {allowed_author, "noreply@github.com"}
    enforce_sig = check_signatures or _has_allowed_signers_file(root)
    proc = subprocess.run(
        ["git", "-C", str(root), "log", "--all", "--format=%H|%ae|%ce|%G?"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return ["git_log_failed"]
    issues: list[str] = []
    for line in proc.stdout.splitlines():
        sha, ae, ce, sig = line.split("|")
        if ae != allowed_author or ce not in allowed_committers:
            issues.append(f"git_identity_mismatch:{sha[:12]}:{ae}:{ce}")
        if enforce_sig and sig != "G":
            issues.append(f"git_signature_not_good:{sha[:12]}:{sig}")
    trailer_re = dict(GLOBAL_HYGIENE_REGEXES)["coauthor_trailer"]
    body_proc = subprocess.run(
        ["git", "-C", str(root), "log", "--all", "--format=%H%x00%B%x1e"],
        capture_output=True,
        text=True,
    )
    if body_proc.returncode != 0:
        issues.append("git_log_bodies_failed")
    else:
        for rec in body_proc.stdout.split("\x1e"):
            rec = rec.strip()
            if not rec or "\x00" not in rec:
                continue
            sha, body = rec.split("\x00", 1)
            if trailer_re.search(body):
                issues.append(f"git_disallowed_trailer:{sha[:12]}")
    return issues


def verify_repository(
    repo_root: Path,
    *,
    check_git: bool = True,
    check_signatures: bool = False,
    policy_dir: Path | None = None,
) -> list[str]:
    issues: list[str] = []
    req_files = ("LICENSE", "THIRD_PARTY_NOTICES.md", "README.md", "writeup.md", "scripts/build_figures.py", *REQUIRED_OFL_FILES)
    for req in req_files:
        if not (repo_root / req).is_file():
            issues.append(f"missing_required_file:{req}")
    if issues:
        return issues
    if (repo_root / ".github").exists():
        issues.append("disallowed_github_dir:.github")
    lic_txt = (repo_root / "LICENSE").read_text(encoding="utf-8")
    if not lic_txt.startswith("MIT License\n\nCopyright (c) 2026 Paul E. Bergeron\n"):
        issues.append("license_spdx_mit_header_mismatch")
    notices_txt = (repo_root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    plex_ofl_txt = (repo_root / "assets" / "fonts" / "OFL-IBM-Plex-Mono.txt").read_text(encoding="utf-8")
    if (
        "Reserved Font Name" not in notices_txt
        or '"Plex"' not in notices_txt
        or "Reserved Font Name" not in plex_ofl_txt
        or '"Plex"' not in plex_ofl_txt
    ):
        issues.append("missing_ofl_rfn_notice:Plex")

    issues.extend(_check_sha256sums(repo_root))
    issues.extend(verify_dataset_invariants(repo_root))
    writeup_txt = (repo_root / "writeup.md").read_text(encoding="utf-8")
    for phrase in REQUIRED_STRINGS_WRITEUP:
        if phrase not in writeup_txt:
            issues.append(f"writeup_missing_required_phrase:{phrase[:36]}")
    for md_name in ("writeup.md", "README.md"):
        txt = (repo_root / md_name).read_text(encoding="utf-8")
        issues.extend(_scan_text_hygiene(md_name, txt, check_prose_style=True))
        issues.extend(_check_metric_parity(md_name, txt))
    for pat in ("THIRD_PARTY_NOTICES.md", "pyproject.toml", "data/*.json", "data/*.csv"):
        for p in sorted(repo_root.glob(pat)):
            rel = p.relative_to(repo_root).as_posix()
            issues.extend(_scan_text_hygiene(rel, p.read_text(encoding="utf-8")))
    issues.extend(_check_svgs(repo_root))
    issues.extend(_scan_optional_policy_dir(repo_root, policy_dir))
    if check_git and (repo_root / ".git").exists():
        issues.extend(_check_git_identity(repo_root, check_signatures=check_signatures))
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Verify SHA256SUMS, manifest SHA-256 consistency, prose and SVG numeric allowlist, SVG axes, and hygiene rules."
    )
    ap.add_argument("--repo", type=Path, default=REPO_ROOT, help="Repository root to verify")
    ap.add_argument("--check-signatures", action="store_true", help="Require SSH/GPG Good ('G') commit signatures")
    ap.add_argument(
        "--policy-dir",
        type=Path,
        default=None,
        help="Optional local directory of *.txt term lists (or set PROVENANCE_POLICY_DIR); disabled by default.",
    )
    args = ap.parse_args()
    env_policy = os.environ.get("PROVENANCE_POLICY_DIR", "").strip()
    resolved_policy = args.policy_dir if args.policy_dir is not None else (Path(env_policy) if env_policy else None)
    issues = verify_repository(
        args.repo.resolve(),
        check_signatures=args.check_signatures,
        policy_dir=resolved_policy,
    )
    if issues:
        for item in issues:
            print(f"FAIL: {item}", file=sys.stderr)
        return 1
    print(f"PASS: verified SHA256SUMS, manifest digests, prose/SVG numeric allowlist, 12 SVGs, and hygiene rules in {args.repo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
