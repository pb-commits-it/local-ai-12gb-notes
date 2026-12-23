"""Regression suite for manifest SHA-256 consistency, numeric allowlist, SVG axes, and public hygiene."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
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
    (pol / "denylist.txt").write_text("projectzephyr\n", encoding="utf-8")

    rm = repo_copy / "README.md"
    rm.write_text(rm.read_text(encoding="utf-8") + "\nInternal codename Project-Zephyr reference.\n", encoding="utf-8")
    _refresh_sha256sums(repo_copy)

    issues = verify_repository(repo_copy, check_git=False, policy_dir=pol)
    assert "policy_hit:denylist:README.md" in issues
    assert all("projectzephyr" not in item.lower() for item in issues)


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
