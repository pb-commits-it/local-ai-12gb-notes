"""Regression suite for manifest SHA-256 consistency, numeric allowlist, SVG axes, and public hygiene."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pytest

from scripts.build_figures import generate_all
from scripts.provenance_rules import find_disallowed_ipv4
from scripts.verify_provenance import CHECKSUMMED_GLOBS, _check_git_identity, verify_repository

REPO_ROOT = Path(__file__).resolve().parent.parent


def _refresh_sha256sums(root: Path) -> None:
    entries: list[str] = []
    seen: set[str] = set()
    for pat in CHECKSUMMED_GLOBS:
        for p in sorted(root.glob(pat)):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                if rel not in seen:
                    seen.add(rel)
                    digest = hashlib.sha256(p.read_bytes()).hexdigest()
                    entries.append(f"{digest}  {rel}")
    (root / "SHA256SUMS").write_text("\n".join(entries) + "\n", encoding="utf-8")


@pytest.fixture()
def repo_copy(tmp_path: Path) -> Path:
    dst = tmp_path / "repo"
    shutil.copytree(
        REPO_ROOT,
        dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc"),
    )
    return dst


def test_entrypoints_exist_and_pass_on_repo(tmp_path: Path) -> None:
    empty_policy = tmp_path / "no-policy"
    issues = verify_repository(REPO_ROOT, policy_dir=None)
    assert issues == []
    assert verify_repository(REPO_ROOT, check_git=False, policy_dir=empty_policy) == ["missing_policy_dir:no-policy"]

    out_svgs = tmp_path / "figures"
    written = generate_all(REPO_ROOT, out_svgs)
    assert len(written) == 12
    for gen_svg in written:
        assert gen_svg.read_bytes() == (REPO_ROOT / "figures" / gen_svg.name).read_bytes()


def test_unbacked_metric_rejected(repo_copy: Path) -> None:
    wp = repo_copy / "writeup.md"
    wp.write_text(
        wp.read_text(encoding="utf-8")
        + "\nSynthetic throughput claim: 812.7 tok/s across 19.4–48.45 tok/s and 4,512-token prompts.\n",
        encoding="utf-8",
    )
    _refresh_sha256sums(repo_copy)
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "unbacked_metric:writeup.md:812.7 tok/s" in issues
    assert "unbacked_metric:writeup.md:19.4 tok/s" in issues
    assert "unbacked_metric:writeup.md:4,512 tokens" in issues


def test_non_doc_ipv4_rejected_and_loopback_allowed(repo_copy: Path) -> None:
    assert find_disallowed_ipv4("Server bound to 127.0.0.1 and RFC5737 198.51.100.7") == []
    assert find_disallowed_ipv4("Synthetic private host 10.42.88.9") == ["10.42.88.9"]

    rm = repo_copy / "README.md"
    rm.write_text(rm.read_text(encoding="utf-8") + "\nEndpoint: 10.42.88.9\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert any(i.startswith("hazard:non_doc_ipv4:README.md:") for i in issues)


def test_local_home_path_rejected(repo_copy: Path) -> None:
    wp = repo_copy / "writeup.md"
    wp.write_text(wp.read_text(encoding="utf-8") + "\nModel path: /Users/example/model.gguf\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert any(i.startswith("hazard:local_home_path:writeup.md:") for i in issues)


def test_sha256sums_and_manifest_consistency_enforced(repo_copy: Path) -> None:
    rm = repo_copy / "README.md"
    rm.write_text(rm.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    issues_tampered = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "sha256_digest_mismatch:README.md" in issues_tampered

    mf_path = repo_copy / "data" / "provenance_manifest.json"
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    mf["raw_files"][0]["sha256"] = "0" * 64
    mf_path.write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    issues_manifest = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "manifest_sha256_mismatch:logs/llama-qwen36.log" in issues_manifest


def test_svg_zero_axis_and_fig4_gap_breaks_enforced(repo_copy: Path) -> None:
    f1 = repo_copy / "figures" / "fig1-bandwidth-vs-active-moe.svg"
    f1.write_text(f1.read_text(encoding="utf-8").replace('data-axis-min="0"', 'data-axis-min="10"', 1), encoding="utf-8")
    f4 = repo_copy / "figures" / "fig4-nvme-thermal-trace.svg"
    f4.write_text(f4.read_text(encoding="utf-8").replace('data-series="max"', 'data-series="merged"', 1), encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert any(i.startswith("svg_axis_not_zero_anchored:figures/fig1-bandwidth-vs-active-moe.svg:") for i in issues)
    assert "svg_fig4_gap_segments_mismatch:figures/fig4-nvme-thermal-trace.svg" in issues


def test_dataset_schema_allowlist_and_redaction_enforced(repo_copy: Path) -> None:
    rec_path = repo_copy / "data" / "recovery_10_trials.json"
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    rec["baseline_io_summary"]["extra_synthetic_counter"] = 1
    rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")

    abc_path = repo_copy / "data" / "abc_results_sanitized.json"
    abc = json.loads(abc_path.read_text(encoding="utf-8"))
    abc["arm_a_0148_baseline"]["tasks"]["T1_short_algo"]["content"] = "Unredacted synthetic sample output"
    abc_path.write_text(json.dumps(abc, indent=2) + "\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)

    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "recovery_schema_allowlist_mismatch" in issues
    assert "abc_unredacted_completion:arm_a_0148_baseline:T1_short_algo" in issues


def test_license_spdx_header_and_ofl_files_required(repo_copy: Path) -> None:
    lic = repo_copy / "LICENSE"
    lic.write_text("Custom Preamble\n\n" + lic.read_text(encoding="utf-8"), encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    assert "license_spdx_mit_header_mismatch" in verify_repository(repo_copy, check_git=False, policy_dir=None)

    (repo_copy / "assets" / "fonts" / "OFL-Inter-Tight.txt").unlink()
    assert "missing_required_file:assets/fonts/OFL-Inter-Tight.txt" in verify_repository(repo_copy, check_git=False, policy_dir=None)


def test_optional_policy_dir_word_boundary_never_prints_pattern(repo_copy: Path, tmp_path: Path) -> None:
    pol = tmp_path / "policy"
    pol.mkdir()
    (pol / "custom-terms.txt").write_text("projectzephyr\n", encoding="utf-8")
    (pol / "prose-only.txt").write_text("# scope: docs\nsyntheticdocstoken\n", encoding="utf-8")

    rm = repo_copy / "README.md"
    rm.write_text(rm.read_text(encoding="utf-8") + "\nInternal codename Project-Zephyr reference.\n", encoding="utf-8")
    bf = repo_copy / "scripts" / "build_figures.py"
    bf.write_text(bf.read_text(encoding="utf-8") + "\n# syntheticdocstoken\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)

    issues = verify_repository(repo_copy, check_git=False, policy_dir=pol)
    assert "policy_hit:custom-terms:README.md" in issues
    assert not any(item.startswith("policy_hit:prose-only:") for item in issues)
    assert all("projectzephyr" not in item.lower() for item in issues)

    rm.write_text(rm.read_text(encoding="utf-8") + "\nMention syntheticdocstoken in prose.\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    issues_docs = verify_repository(repo_copy, check_git=False, policy_dir=pol)
    assert "policy_hit:prose-only:README.md" in issues_docs
    assert all("syntheticdocstoken" not in item.lower() for item in issues_docs)


def test_sterile_git_clone_without_allowed_signers_passes(tmp_path: Path) -> None:
    empty_home = tmp_path / "empty-home"
    empty_home.mkdir()
    git_repo = tmp_path / "git-check"
    git_repo.mkdir()
    env = {
        **os.environ,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "HOME": str(empty_home),
    }
    subprocess.run(["git", "-C", str(git_repo), "init", "-b", "main"], env=env, check=True, capture_output=True)
    subprocess.run(["git", "-C", str(git_repo), "config", "user.name", "pb-commits-it"], env=env, check=True)
    subprocess.run(
        ["git", "-C", str(git_repo), "config", "user.email", "288492227+pb-commits-it@users.noreply.github.com"],
        env=env,
        check=True,
    )
    (git_repo / "README.md").write_text("init\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(git_repo), "add", "README.md"], env=env, check=True)
    commit_env = {**env, "GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com"}
    subprocess.run(["git", "-C", str(git_repo), "commit", "-m", "Initial commit"], env=commit_env, check=True, capture_output=True)

    # Without allowedSignersFile configured, default check passes while --check-signatures fails closed.
    old_global = os.environ.get("GIT_CONFIG_GLOBAL")
    os.environ["GIT_CONFIG_GLOBAL"] = "/dev/null"
    try:
        assert _check_git_identity(git_repo, check_signatures=False) == []
        sig_issues = _check_git_identity(git_repo, check_signatures=True)
        assert len(sig_issues) == 1 and sig_issues[0].startswith("git_signature_not_good:")
    finally:
        if old_global is None:
            os.environ.pop("GIT_CONFIG_GLOBAL", None)
        else:
            os.environ["GIT_CONFIG_GLOBAL"] = old_global


def test_no_github_workflows_and_verifier_rejects_github_dir(repo_copy: Path) -> None:
    assert not (REPO_ROOT / ".github").exists()
    wf_dir = repo_copy / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "ci.yml").write_text("name: Synthetic\n", encoding="utf-8")
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "disallowed_github_dir:.github" in issues


def test_commit_body_coauthor_trailer_rejected(tmp_path: Path) -> None:
    empty_home = tmp_path / "empty-home"
    empty_home.mkdir()
    git_repo = tmp_path / "git-trailer-check"
    git_repo.mkdir()
    env = {
        **os.environ,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "HOME": str(empty_home),
    }
    subprocess.run(["git", "-C", str(git_repo), "init", "-b", "main"], env=env, check=True, capture_output=True)
    subprocess.run(["git", "-C", str(git_repo), "config", "user.name", "pb-commits-it"], env=env, check=True)
    subprocess.run(
        ["git", "-C", str(git_repo), "config", "user.email", "288492227+pb-commits-it@users.noreply.github.com"],
        env=env,
        check=True,
    )
    (git_repo / "README.md").write_text("init\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(git_repo), "add", "README.md"], env=env, check=True)
    msg = "Synthetic commit\n\nCo-authored-by: Synthetic Helper <helper@example.invalid>\n"
    subprocess.run(["git", "-C", str(git_repo), "commit", "-m", msg], env=env, check=True, capture_output=True)

    old_global = os.environ.get("GIT_CONFIG_GLOBAL")
    os.environ["GIT_CONFIG_GLOBAL"] = "/dev/null"
    try:
        issues = _check_git_identity(git_repo, check_signatures=False)
        assert any(item.startswith("git_disallowed_trailer:") for item in issues)
    finally:
        if old_global is None:
            os.environ.pop("GIT_CONFIG_GLOBAL", None)
        else:
            os.environ["GIT_CONFIG_GLOBAL"] = old_global


def test_no_legacy_codename_or_personal_domain_in_live_tree() -> None:
    legacy_codename = "".join(("at", "las"))
    legacy_domain = "".join(("dr", "bee", ".me"))
    assert (REPO_ROOT / "scripts" / "svg_plates.py").is_file()
    assert not (REPO_ROOT / "scripts" / f"{legacy_codename}_svg.py").exists()

    skip_dirs = {".git", "__pycache__", ".pytest_cache"}
    git_proc = (
        subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files"], capture_output=True, text=True)
        if (REPO_ROOT / ".git").exists() and shutil.which("git")
        else None
    )
    if git_proc is not None and git_proc.returncode == 0:
        tracked = git_proc.stdout.splitlines()
    else:
        tracked = sorted(
            p.relative_to(REPO_ROOT).as_posix()
            for p in REPO_ROOT.rglob("*")
            if p.is_file() and not (skip_dirs & set(p.relative_to(REPO_ROOT).parts))
        )
    assert tracked
    hits: list[str] = []
    for rel in tracked:
        p = REPO_ROOT / rel
        if not p.is_file() or p.suffix.lower() in {".png", ".woff2"}:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore").lower()
        if legacy_codename in txt:
            hits.append(f"codename:{rel}")
        if legacy_domain in txt:
            hits.append(f"domain:{rel}")
    assert hits == []


def test_policy_dir_strictly_opt_in_and_ignores_ambient_home(repo_copy: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    verifier_src = (REPO_ROOT / "scripts" / "verify_provenance.py").read_text(encoding="utf-8")
    assert "Path.home(" not in verifier_src

    fake_home = tmp_path / "trap-home"
    legacy_dir = fake_home / ".config" / "".join(("field-", "deployment"))
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "".join(("deny", "list.txt"))).write_text("localai\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(fake_home))

    assert verify_repository(REPO_ROOT, check_git=False, policy_dir=None) == []

    env_clean = {**os.environ, "HOME": str(fake_home)}
    env_clean.pop("PROVENANCE_POLICY_DIR", None)
    clean_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "verify_provenance.py"), "--repo", str(REPO_ROOT)],
        env=env_clean,
        capture_output=True,
        text=True,
    )
    assert clean_proc.returncode == 0, clean_proc.stderr

    pol = tmp_path / "opt-in-policy"
    pol.mkdir()
    (pol / "custom-terms.txt").write_text("projectzephyr\n", encoding="utf-8")
    rm = repo_copy / "README.md"
    rm.write_text(rm.read_text(encoding="utf-8") + "\nOpt-in Project-Zephyr token.\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)

    env_opt_in = {**env_clean, "PROVENANCE_POLICY_DIR": str(pol)}
    hit_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "verify_provenance.py"), "--repo", str(repo_copy)],
        env=env_opt_in,
        capture_output=True,
        text=True,
    )
    assert hit_proc.returncode != 0
    assert "policy_hit:custom-terms:README.md" in hit_proc.stderr
    assert "projectzephyr" not in hit_proc.stderr.lower()


def test_local_workspace_path_rejected(repo_copy: Path) -> None:
    work_prefix = "/" + "wo" + "rk/"
    assert work_prefix not in (REPO_ROOT / "writeup.md").read_text(encoding="utf-8")

    wp = repo_copy / "writeup.md"
    wp.write_text(wp.read_text(encoding="utf-8") + f"\nPrivate mount: {work_prefix}synthetic-proj\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert any(i.startswith("hazard:local_workspace_path:writeup.md:") for i in issues)


def test_photon_drafter_summary_recomputes_from_shipped_data(repo_copy: Path) -> None:
    thermal = json.loads((REPO_ROOT / "data" / "nvme_thermal_summary.json").read_text(encoding="utf-8"))
    ph = thermal["photon_crosscheck"]
    for arm_key, expected in (("armB1_nextn_mtp", Decimal("19.64")), ("armB2_dflash2", Decimal("14.24"))):
        tasks = [Decimal(str(v)) for v in ph[arm_key]["task_tok_s"]]
        recomputed = (sum(tasks) / Decimal(len(tasks))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert recomputed == expected
        assert Decimal(str(ph[arm_key]["mean_e2e_tok_s"])) == recomputed
    gain_pct = round((ph["armB1_nextn_mtp"]["mean_e2e_tok_s"] / ph["armB2_dflash2"]["mean_e2e_tok_s"] - 1.0) * 100.0, 1)
    assert gain_pct == 37.9

    th_path = repo_copy / "data" / "nvme_thermal_summary.json"
    tampered = json.loads(th_path.read_text(encoding="utf-8"))
    tampered["photon_crosscheck"]["armB1_nextn_mtp"]["mean_e2e_tok_s"] = 21.79
    tampered["photon_crosscheck"]["armB2_dflash2"]["task_tok_s"][0] = 10.0
    th_path.write_text(json.dumps(tampered, indent=2) + "\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)

    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "photon_drafter_mean_mismatch:armB1_nextn_mtp" in issues
    assert "photon_drafter_mean_mismatch:armB2_dflash2" in issues


def test_ofl_reserved_font_name_notice_and_woff2_checksums(repo_copy: Path) -> None:
    notices = (REPO_ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "Reserved Font Name" in notices and '"Plex"' in notices
    plex_ofl = (REPO_ROOT / "assets" / "fonts" / "OFL-IBM-Plex-Mono.txt").read_text(encoding="utf-8")
    assert "Reserved Font Name" in plex_ofl and '"Plex"' in plex_ofl

    assert "assets/fonts/*.woff2" in CHECKSUMMED_GLOBS
    woff2_files = sorted((REPO_ROOT / "assets" / "fonts").glob("*.woff2"))
    assert len(woff2_files) == 7
    sums_txt = (REPO_ROOT / "SHA256SUMS").read_text(encoding="utf-8")
    for wf in woff2_files:
        assert f"  assets/fonts/{wf.name}" in sums_txt

    for svg_path in sorted((REPO_ROOT / "figures").glob("*.svg")):
        raw = svg_path.read_text(encoding="utf-8")
        urls = set(re.findall(r"https?://[^\s\"'<>)]+", raw))
        assert urls == {"http://www.w3.org/2000/svg"}, f"unexpected URLs in {svg_path.name}: {urls}"

    notices_copy = repo_copy / "THIRD_PARTY_NOTICES.md"
    notices_copy.write_text(notices_copy.read_text(encoding="utf-8").replace("Reserved Font Name", "Notice"), encoding="utf-8")
    _refresh_sha256sums(repo_copy)
    assert "missing_ofl_rfn_notice:Plex" in verify_repository(repo_copy, check_git=False, policy_dir=None)

    first_woff2 = sorted((repo_copy / "assets" / "fonts").glob("*.woff2"))[0]
    first_woff2.write_bytes(first_woff2.read_bytes() + b"\x00")
    issues_mod = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert f"sha256_digest_mismatch:assets/fonts/{first_woff2.name}" in issues_mod

    second_woff2 = sorted((repo_copy / "assets" / "fonts").glob("*.woff2"))[1]
    second_woff2.unlink()
    issues_del = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert f"sha256sums_missing_target:assets/fonts/{second_woff2.name}" in issues_del


def test_manifest_public_sections_and_clean_logical_ids() -> None:
    mf = json.loads((REPO_ROOT / "data" / "provenance_manifest.json").read_text(encoding="utf-8"))
    assert "excluded_stories" not in mf
    assert "included_stories" not in mf
    raw_files = mf["raw_files"]
    assert len(raw_files) == 48

    legacy_prefix = "-".join(("glm53", "maya", "photon")) + "/"
    lids = {r["logical_id"] for r in raw_files}
    assert {"photon/README.md", "photon/benchmarks/RESULTS.md", "photon/configs/env.example.sh"} <= lids
    for row in raw_files:
        assert "stories" not in row
        assert not row["logical_id"].startswith(legacy_prefix)
        sections = row.get("sections")
        assert isinstance(sections, list) and len(sections) >= 1
        assert all(isinstance(s, str) and s.startswith("§") for s in sections)

    writeup_txt = (REPO_ROOT / "writeup.md").read_text(encoding="utf-8")
    assert "| Sections |" in writeup_txt
    assert "| Stories |" not in writeup_txt


def test_allowlist_wording_and_dynamic_headline_invariants(repo_copy: Path) -> None:
    old_wording = "dataset-" + "backed"
    assert old_wording not in (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert old_wording not in (REPO_ROOT / "scripts" / "provenance_rules.py").read_text(encoding="utf-8")

    abc_path = repo_copy / "data" / "abc_results_sanitized.json"
    abc = json.loads(abc_path.read_text(encoding="utf-8"))
    abc["arm_b_040_lossless"]["tasks"]["T4_8k_turn2_cached"]["decode_tok_s"] = 99.99
    abc["arm_b_040_lossless"]["tasks"]["T4_8k_turn2_cached"]["ttft_ms"] = 800.0
    abc_path.write_text(json.dumps(abc, indent=2) + "\n", encoding="utf-8")

    qwen_path = repo_copy / "data" / "qwen36_dense_vs_moe.json"
    qwen = json.loads(qwen_path.read_text(encoding="utf-8"))
    qwen["logs"][0]["requests"][0]["decode_tok_s"] = 9.24
    qwen_path.write_text(json.dumps(qwen, indent=2) + "\n", encoding="utf-8")

    bins_path = repo_copy / "data" / "nvme_thermal_5day_bins.csv"
    with open(bins_path, "r", encoding="utf-8") as cf:
        rows = list(csv.DictReader(cf))
        fieldnames = list(rows[0].keys())
    rows[0]["max_c"] = "82.50"
    with open(bins_path, "w", encoding="utf-8", newline="") as cf:
        writer = csv.DictWriter(cf, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    _refresh_sha256sums(repo_copy)
    issues = verify_repository(repo_copy, check_git=False, policy_dir=None)
    assert "abc_lossless_median_mismatch" in issues
    assert "abc_ttft_ratio_mismatch" in issues
    assert "qwen36_headline_ratio_mismatch" in issues
    assert "thermal_bins_peak_mismatch" in issues
