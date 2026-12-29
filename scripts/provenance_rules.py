"""Manifest SHA-256 constants, curated numeric/range allowlist, dataset recomputation invariants, and public hygiene rules."""
from __future__ import annotations

import csv
from decimal import Decimal, ROUND_HALF_UP
import json
import re
import statistics
from pathlib import Path

EXPECTED_RAW_DIGESTS: tuple[tuple[str, str], ...] = (
    ("logs/llama-qwen36.log", "314c6c7fedd6569cefa3e434dd46c9e76464f800415f5b6746659ce2c6052502"),
    ("logs/llama-qwen36-moe.log", "d2b1b1a698ac4aa0ba0fe719870176ddb6f2c6c2100f9595cdd1df93e7ceca45"),
    ("logs/llama-qwen36-moe-ctx.log", "ce70cc585d125a43cfcd20d143a317bb8a8f3ef810b381f2664e8bde461f2e8b"),
    ("logs/llama-qwen36-moe-ncmoe29.log", "272af1bc2308e2bf19995ed7920ee69d582c8c4909e5da429501e0392c7f3845"),
    ("logs/llama-qwen36-moe-20260924.log", "52ce1a21b9cb2ad539b5ff64bb6cf2d2b055a3cc6276335cc810d56fb463a16f"),
    ("flashnext-recovery/HANDOFF.md", "9a9faa32b402a1f2c474a8e6305e2a409f5d072c3b9257ba2f975a06eee69acf"),
    ("flashnext-recovery/optimization/validation.json", "5f7bcec1778211a96c15b9cf81f68cbcce8c084a3d735b125dd76163bef97c96"),
    ("flashnext-recovery/embedding-validation.json", "2a3b858e6406d8d71b99b4d31943451142ce5eb05ce2616a8a8fa650e227ae1a"),
    ("flashnext-recovery/arena-validation.json", "0cc94fb599ca226ba71185284d8b7b197e55bd91a881790d838934d21aebcb12"),
    ("flashnext-recovery/optimization/baseline-io-summary.json", "d50ad445549705350923f8010089cdcd2b80f0278628b838a66e0196ea203659"),
    ("logs/flashnext-exl3-recovery43.log", "bcd65b8cd819bc9da0be0ef822de439266fe971ceb3d4af3684b2fcdf893d72c"),
    ("logs/flashnext-exl3-recovery-monitor.log", "72d0c4d2cd150b269c6d97190bf592e1adeb8c0cf663a48b7ed111a3e3dbb01b"),
    ("logs/flashnext-exl3-recovery42-trim.log", "ea1fbb016a7473479c99f8bb4690b6a8f0d665cb0879f025873751719f77a57b"),
    ("logs/flashnext-exl3-recovery41.log", "9c33910f80b115f3142acfeedd4ce075cee6f962d873c2a48842efdd894ab2b5"),
    ("logs/flashnext-exl3-recovery42-jemalloc.log", "073e46d89ac25c38c8bfaf970b8e0e579488cecb7cdcb98da1d6ae199ddc1bbc"),
    ("logs/flashnext-exl3-recovery40-expandable.log", "7b03ef51ffcc968e8ae11a74b704a2a7f41dc20eb1c9cc9ed9b704a4a3ef5a4f"),
    ("logs/flashnext-exl3-recovery42-mmap.log", "649fa0634a0a5193513958b871e7ce07f3fa55242f1bfd5439136d2a89bf8871"),
    ("logs/flashnext-exl3-recovery43-mmap.log", "2000b1408171b80773425a48828257bb9ba8c794295a184c708d3c0137bfa5e6"),
    ("logs/flashnext-exl3-recovery45-filearena.log", "907e9ff98123e702d3b21d08690592350f7ee010b10a4fdd7acaf4e91515c1bc"),
    ("logs/flashnext-exl3-recovery46-filearena.log", "8b403d0bf3529be2b007598a7af947c64f517065e1f807b31f9d4baa441a7c18"),
    ("logs/flashnext-exl3-recovery46-paced.log", "06da19d42ba81312c489fb23970b2f6941913bcd2aa07ca9d4f23e8ba2c60edc"),
    ("logs/flashnext-lazy-20260922-server.log", "6901522ae3d3d3ac727ac290a8c8f7dda1899a94d21e39452dde39c76165f26d"),
    ("logs/flashnext-lazy-75-20260922-server.log", "b2f0ccf4892f8c2e31ceb1691376bf337f6344b5613ef80340e1729dcc1716dc"),
    ("logs/flashnext-lazy-metadata-75-20260922-server.log", "543e4120ca2e1c48901b64bd1399fd423d895315c0eca336a08e2fbd5edaa365"),
    ("logs/flashnext-lazy-context32-20260922-server.log", "c27a73fad2a6500ce99243958376a0a16c8ee9107b89a166635388e5ca94a84f"),
    ("logs/flashnext-full-bench-32k-20261004-b-server.log", "de749e9033c43b1821387d6f39c282947886414693f7a80bc21070c5d578c1d5"),
    ("smart-nvme-20261103.txt", "3d1e6e905947ecafe1d333262e963b1e07e836431af4de8cb48a7753c030e068"),
    ("strata-040-bench/abc_results.json", "7eb2559a1079eab29e9fca429a9df21e1b3ff7b15e00c5a8c73fb4cfc1a71a94"),
    ("strata-040-bench/engine-arm_a_0148_baseline.log", "05b963f332cac629977a386b96edaf6afd77cd7818ef089e4f8f193b893fa90e"),
    ("strata-040-bench/engine-arm_b_040_lossless.log", "60b1804968976f64eb54c8b1b1990c1d89360467521a24cfbac4cab7b36121fa"),
    ("strata-040-bench/engine-arm_c_040_nitrous.log", "0f7b2a129e2887e3fcaba6a091c8473dceb99e0a259d9167bfcd208cf8708270"),
    ("strata-q8g-040/engine-128k.log", "5b08702388461aed2fbb597f3378b0606a446ea7058270dc52119c222ea499e6"),
    ("strata-q8g-040/runtime-telemetry-128k.jsonl", "471e45ab503a91950a910872b470559d5fa4345f2e3bb1817340084a37bd8ac8"),
    ("strata-q8g-0230/engine-128k.log", "1decd2063ee77cb23fa995643e848851e93d9422b2e46ffc84462c942f5f79fe"),
    ("strata-q8g-0230/runtime-telemetry-128k.jsonl", "e0e5214917b700849970e05d7fe881f4e47fb95ad4a103e9cc9da64a52100cbf"),
    ("strata-0230/runtime/start-model-0230", "d1b5d70bc94d4e4400895dd41e3b006c2eac1056d186a736cf52c059506bfd08"),
    ("maya-glm53/runA_v1183_baseline.eng.log", "cd2b1aa201ac3e891d1b1c78d1c248190ee237905f9c67a385bf30a3e4139627"),
    ("maya-glm53/run1_dual_lossless.eng.log", "853ecbcde86f82b02bf85a56254fc3276a026929ab3297b7a453828e5df1fa0b"),
    ("maya-glm53/armA_baseprof_zerodisk_mtp.eng.log", "1e4a3a4ddc965cc6911ba0110c95ba1edeff2b87936416dda3468e811edae9d2"),
    ("maya-glm53/armB1_sweprof_zerodisk_mtp.eng.log", "82d03dc94a1ab93361ea6b6f1583fc2fcc0f55550ef0b5bf5e713a09c4ec1e29"),
    ("maya-glm53/armB2_sweprof_zerodisk_dflash2.eng.log", "3056d137416d8006d38fc648444e87cea5f16c686a30ead68ed22cd2080c4079"),
    ("maya-glm53/armB3_sweprof_diskskip4_winner.eng.log", "a5fa0a6ce2015256ae4ea8446267c203d5a179293ac38328a51bae4c9187eb40"),
    ("maya-glm53/engine-128k.log", "03afd7fd4eb4955a8689357d050e213c4535503f880208d6afcb422867fb0297"),
    (
        "maya-glm53/token-savings.json",
        "618f81dc1828f033a4d0737040340094b40f5979fbed735e5fb740f68190ced7",
    ),
    ("maya-glm53/photon_fast_results.json", "cc0cf81eb36a330ced2691bb7c09cfc45788e080c4ed82d83cb429e069db12e5"),
    ("photon/README.md", "9b2d07593c0c36db69d79aa1b51af9794a8b86a96fb5d1b5ae46b0a7ddb35f58"),
    ("photon/benchmarks/RESULTS.md", "e7eb9632c417a4704945c9cfcaa398ad417af6064cdc6b4740b71af1028556c7"),
    ("photon/configs/env.example.sh", "4a5f7928d8eadc8a67986537e94e39116c37d9401a2869b67de577890d29a32f"),
)
EXPECTED_RAW_SHA256: dict[str, str] = dict(EXPECTED_RAW_DIGESTS)

_NUM_PAT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_UNIT_PAT = r"(?:tok/s|GB/s|GiB|MiB|GB|MB|TB|ms|min|s|h|°C|%|×|tokens?|/tok|bins|samples)"

METRIC_RE = re.compile(
    rf"(?<![A-Za-z0-9_./-])({_NUM_PAT})(?:\s+|-)({_UNIT_PAT})(?![A-Za-z0-9_])"
    rf"|(?<![A-Za-z0-9_./-])({_NUM_PAT})(°C|%|×|/tok|h)(?![A-Za-z0-9_])"
)
RANGE_METRIC_RE = re.compile(
    rf"(?<![A-Za-z0-9_./-])({_NUM_PAT})\s*(?:%|°C|×)?\s*[–-]\s*({_NUM_PAT})(?:\s+|-)({_UNIT_PAT})(?![A-Za-z0-9_])"
    rf"|(?<![A-Za-z0-9_./-])({_NUM_PAT})\s*(?:%|°C|×)?\s*[–-]\s*({_NUM_PAT})(°C|%|×|/tok|h)(?![A-Za-z0-9_])"
)

VERIFIED_METRIC_LEDGER: dict[str, set[str]] = {
    "%": {
        "0.04", "0.2", "1", "9.7", "13", "13.5", "13.6", "14", "20.0", "21.6", "26.8",
        "37.7", "37.9", "38", "51.5", "63.3", "66.28", "66.3", "68.25", "68.3", "70.1",
        "70.8", "83.4", "97.0", "97.03", "99.6", "99.61", "100",
    },
    "/tok": {"56.6", "63.0", "70.5", "111.2"},
    "GB": {"3.62", "4.52", "12", "64", "84", "88.2"},
    "GB/s": {"26.7", "28.9", "54.8"},
    "GiB": {"1.14", "1.55", "2.83", "3.06", "3.60", "4.39", "5.64", "5.90", "7.17", "15.52", "46.84", "47"},
    "MB": {"492", "717"},
    "MiB": {"0.0", "676", "784", "793.6", "2,048", "11,170", "11,590", "52,224"},
    "TB": {"2", "21.9", "115"},
    "bins": {"931"},
    "h": {"0", "24", "48", "72", "77.6", "96", "114.89", "114.9", "115"},
    "min": {"0", "22.2", "22.20"},
    "ms": {
        "12", "420.97", "435.09", "458.46", "1,050", "8,149.38", "8,206.70",
        "8,640.55", "22,731.39", "51,450", "72,375", "97,075", "221,950",
    },
    "s": {
        "0", "0.42", "0.44", "0.46", "2.1", "8.15", "8.21", "8.64", "22.73", "23.6",
        "27.41", "29.2", "32.51", "78.9", "83.5", "94.3", "222", "222.0", "403.28", "648.8", "1,331.86",
    },
    "samples": {"0", "54", "57,889", "131,705"},
    "tok/s": {
        "2.45", "3.31", "3.95", "4.62", "8.9", "8.90", "10.82", "14.24", "16.35", "18.36",
        "19.64", "21.1", "24.24", "24.7", "24.70", "25.00", "25.1", "25.76", "25.9", "28.2",
        "28.20", "28.5", "45.09", "48.06", "48.45", "49.30", "53.02", "55.05", "55.48", "58.72",
        "68.0", "75.4", "77.47", "77.5", "83.00", "85.8", "86.6", "91.13", "92.55", "94.39", "97.56",
        "98.14", "100.1", "101.36", "105.02", "109.55", "123.90", "529.26", "571.89", "599.67",
        "641.09", "669.17", "780.15", "1,843.85", "1,844", "2,186.87", "2,187", "2,385", "2,637",
        "2,637.10", "2,708", "3,186", "37,494", "37,494.24",
    },
    "tokens": {"1", "6", "28", "128", "256", "1,000", "2,048", "4,096", "8,192", "15,567", "15,770", "15,813", "59,945", "131,072"},
    "°C": {
        "61.85", "61.9", "63.8", "65", "68", "68.85", "68.9", "69.5", "69.9", "70.85", "70.9",
        "71.5", "71.85", "72.0", "72.5", "75", "75.0", "75.85", "77.9", "78.85", "78.9", "80",
        "80.0", "84", "84.0", "84.9", "100", "110",
    },
    "×": {"2", "3", "3.3", "3.7", "3.72", "4", "4.25", "10", "10.49", "10.5", "17.9", "18.7", "20.5", "248,320"},
}

GLOBAL_HYGIENE_REGEXES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key_header", re.compile(r"BEGIN (?:OPENSSH|RSA|EC|DSA|PGP|PRIVATE) .*KEY")),
    ("ssh_public_key_blob", re.compile(r"\bssh-(?:ed25519|rsa)\s+AAAA[0-9A-Za-z+/=]{20,}")),
    ("local_home_path", re.compile(r"(?:/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+)")),
    ("local_workspace_path", re.compile(r"(?<![A-Za-z0-9:._-])/(?:work|opt|srv)/[A-Za-z0-9._-]+")),
    ("coauthor_trailer", re.compile(r"(?im)^\s*co-authored-by\s*:")),
)

PROSE_STYLE_HYGIENE_REGEXES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("hundred_point_zero_pct", re.compile(r"\b100\.00%")),
    ("internal_handoff_line_ref", re.compile(r"HANDOFF\.md:\d")),
    ("raw_log_line_ref", re.compile(r"\bL\d{3,5}\b")),
    ("internal_jargon", re.compile(r"(?i)\b(?:frontier-class|explicit layout budget|cyanotype night)\b")),
)

IPV4_RE = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
LLAMA_TS_RE = re.compile(r"^\d{1,2}\.\d{2}\.\d{3}\.\d{3}$")


def find_disallowed_ipv4(line: str) -> list[str]:
    bad: list[str] = []
    for m in IPV4_RE.finditer(line):
        ip = m.group(0)
        if LLAMA_TS_RE.match(ip):
            continue
        parts = ip.split(".")
        if any(len(p) > 1 and p.startswith("0") for p in parts):
            continue
        octets = [int(p) for p in parts]
        if any(n < 0 or n > 255 for n in octets):
            continue
        a, b, c, _d = octets
        if a in (0, 127) or (a, b) == (169, 254) or (a, b, c) in {(192, 0, 2), (198, 51, 100), (203, 0, 113)}:
            continue
        bad.append(ip)
    return bad


def _has_string_values(obj: object) -> bool:
    if isinstance(obj, str):
        return True
    if isinstance(obj, dict):
        return any(_has_string_values(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_has_string_values(v) for v in obj)
    return False


def verify_dataset_invariants(repo_root: Path) -> list[str]:
    issues: list[str] = []
    data_dir = repo_root / "data"
    manifest = json.loads((data_dir / "provenance_manifest.json").read_text(encoding="utf-8"))
    raw_map = {r["logical_id"]: r["sha256"] for r in manifest.get("raw_files", [])}
    if len(raw_map) != 48:
        issues.append(f"manifest_raw_count_mismatch:{len(raw_map)}")
    for lid, expected_sha in EXPECTED_RAW_SHA256.items():
        if raw_map.get(lid) != expected_sha:
            issues.append(f"manifest_sha256_mismatch:{lid}")

    qwen = json.loads((data_dir / "qwen36_dense_vs_moe.json").read_text(encoding="utf-8"))
    if qwen.get("total_requests") != 299 or sum(len(lg["requests"]) for lg in qwen.get("logs", [])) != 299:
        issues.append("qwen36_request_count_mismatch")
    qwen_by_name = {lg["filename"]: lg for lg in qwen.get("logs", [])}
    dense_reqs = [float(r["decode_tok_s"]) for r in qwen_by_name.get("llama-qwen36.log", {}).get("requests", [])]
    moe_reqs = [float(r["decode_tok_s"]) for r in qwen_by_name.get("llama-qwen36-moe.log", {}).get("requests", [])]
    if not dense_reqs or not moe_reqs:
        issues.append("qwen36_headline_ratio_mismatch")
    else:
        dense_med = round(statistics.median(dense_reqs), 2)
        moe_med = round(statistics.median(moe_reqs), 2)
        qwen_ratio = round(moe_med / dense_med, 1) if dense_med > 0 else 0.0
        if (
            dense_med != 4.62
            or moe_med != 48.45
            or qwen_ratio != 10.5
            or f"{qwen_ratio:.1f}" not in VERIFIED_METRIC_LEDGER["×"]
        ):
            issues.append("qwen36_headline_ratio_mismatch")

    swap = json.loads((data_dir / "exllama_vs_strata_swap.json").read_text(encoding="utf-8"))
    if sum(len(lg["runs"]) for lg in swap.get("exllama_logs", [])) != 61:
        issues.append("exllama_run_count_mismatch")

    abc = json.loads((data_dir / "abc_results_sanitized.json").read_text(encoding="utf-8"))
    if abc.get("_sanitization", {}).get("source_sha256") != EXPECTED_RAW_SHA256["strata-040-bench/abc_results.json"]:
        issues.append("abc_source_sha256_mismatch")
    for arm_key in ("arm_a_0148_baseline", "arm_b_040_lossless", "arm_c_040_nitrous"):
        for tname, tval in abc.get(arm_key, {}).get("tasks", {}).items():
            if not str(tval.get("content", "")).startswith("<omitted completion text:"):
                issues.append(f"abc_unredacted_completion:{arm_key}:{tname}")
    if abc["arm_c_040_nitrous"]["tasks"]["T5_32k_thinking"]["math32k_pass"] is not False:
        issues.append("abc_nitrous_math32k_expected_false")
    b_tasks = abc.get("arm_b_040_lossless", {}).get("tasks", {})
    if len(b_tasks) != 5:
        issues.append("abc_lossless_median_mismatch")
    else:
        b_med = round(statistics.median(float(v["decode_tok_s"]) for v in b_tasks.values()), 2)
        if b_med != 105.02 or f"{b_med:.2f}" not in VERIFIED_METRIC_LEDGER["tok/s"]:
            issues.append("abc_lossless_median_mismatch")
        t3_ms = float(b_tasks["T3_8k_turn1"]["ttft_ms"])
        t4_ms = float(b_tasks["T4_8k_turn2_cached"]["ttft_ms"])
        ttft_ratio = round(t3_ms / t4_ms, 1) if t4_ms > 0 else 0.0
        if ttft_ratio != 20.5 or f"{ttft_ratio:.1f}" not in VERIFIED_METRIC_LEDGER["×"]:
            issues.append("abc_ttft_ratio_mismatch")

    rec = json.loads((data_dir / "recovery_10_trials.json").read_text(encoding="utf-8"))
    expected_bio_keys = {
        "interval_seconds", "system_swapout_gib", "system_swapin_gib", "system_disk_read_gib",
        "system_disk_write_gib", "ssd_peak_c", "peak_swap_used_gib", "counter_scope",
    }
    if len(rec.get("trials", [])) != 10 or set(rec.get("baseline_io_summary", {})) != expected_bio_keys:
        issues.append("recovery_schema_allowlist_mismatch")
    if set(rec.get("paced_trial_validation", {})) != {
        "full_model_trial", "runtime_ssd_limit_c", "startup_ssd_limit_c", "whole_model_quality"
    }:
        issues.append("paced_trial_validation_allowlist_mismatch")

    real_use = json.loads((data_dir / "strata_photon_real_use.json").read_text(encoding="utf-8"))
    if _has_string_values(real_use) or real_use["strata_photon_0230"]["total_requests"] != 2051:
        issues.append("real_use_sanitization_or_count_mismatch")

    thermal = json.loads((data_dir / "nvme_thermal_summary.json").read_text(encoding="utf-8"))
    expected_smart_keys = {
        "drive_description", "percentage_used_pct", "data_units_read_tb", "data_units_written_tb",
        "unsafe_shutdowns", "media_and_data_integrity_errors", "warning_temp_threshold_c",
        "critical_temp_threshold_c", "warning_temp_time_min", "critical_temp_time_min",
    }
    if set(thermal.get("smart_20261103_scrubbed", {})) != expected_smart_keys:
        issues.append("smart_scrubbed_allowlist_mismatch")
    ph = thermal.get("photon_crosscheck", {})
    arm_means: dict[str, Decimal] = {}
    for arm_key in ("armB1_nextn_mtp", "armB2_dflash2"):
        arm_obj = ph.get(arm_key, {})
        task_vals = arm_obj.get("task_tok_s", [])
        if not task_vals:
            issues.append(f"photon_drafter_mean_mismatch:{arm_key}")
            continue
        dec_vals = [Decimal(str(x)) for x in task_vals]
        recomp = (sum(dec_vals) / Decimal(len(dec_vals))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        recorded = Decimal(str(arm_obj.get("mean_e2e_tok_s", -1)))
        if recomp != recorded or f"{recomp:.2f}" not in VERIFIED_METRIC_LEDGER["tok/s"]:
            issues.append(f"photon_drafter_mean_mismatch:{arm_key}")
        arm_means[arm_key] = recomp
    if len(arm_means) == 2 and arm_means["armB2_dflash2"] > 0:
        gain_pct = round((float(arm_means["armB1_nextn_mtp"]) / float(arm_means["armB2_dflash2"]) - 1.0) * 100.0, 1)
        if gain_pct != 37.9 or f"{gain_pct:.1f}" not in VERIFIED_METRIC_LEDGER["%"]:
            issues.append("photon_drafter_gain_mismatch")

    with open(data_dir / "nvme_thermal_5day_bins.csv", "r", encoding="utf-8") as cf:
        bins = list(csv.DictReader(cf))
    gaps = sum(
        1 for prev, curr in zip(bins, bins[1:])
        if (float(curr["t_offset_h"]) - float(prev["t_offset_h"])) > 0.20
    )
    if len(bins) != 931 or sum(int(r["n_samples"]) for r in bins) != 131705 or gaps != 5:
        issues.append("thermal_bins_coverage_or_gaps_mismatch")
    if float(bins[33]["max_c"]) != 78.85:
        issues.append("thermal_bins_peak_bin33_mismatch")
    bins_peak = max(float(r["max_c"]) for r in bins)
    if bins_peak != 78.85 or bins_peak != float(thermal.get("strata_photon_5day_0230", {}).get("max_c", -1)):
        issues.append("thermal_bins_peak_mismatch")
    active_h = round(len(bins) * 5 / 60, 1)
    if active_h != 77.6 or f"{active_h:.1f}" not in VERIFIED_METRIC_LEDGER["h"]:
        issues.append("thermal_bins_active_hours_mismatch")
    bins_p50_sorted = sorted(float(r["p50_c"]) for r in bins)
    if round(statistics.median(bins_p50_sorted), 2) != 61.85:
        issues.append("thermal_bins_median_mismatch")
    if bins_p50_sorted[int(0.95 * len(bins_p50_sorted))] != 68.85:
        issues.append("thermal_bins_p95_mismatch")
    return issues
