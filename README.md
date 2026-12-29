# Local-AI 12 GB Inference & Thermal Notes (`local-ai-12gb-notes`)

Sanitized timing datasets, 5-day NVMe thermal telemetry bins, deterministic SVG figure builders, and automated manifest/hygiene verification for **"A 47 GiB model on one 12 GB card: what limits speed, and what overheated"** ([`writeup.md`](writeup.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig4-nvme-thermal-trace-dark.svg">
  <img src="figures/fig4-nvme-thermal-trace.svg" alt="DWG LA-04: 5-day 131,705-sample NVMe thermal trace and closed-loop software pacing on one unheatsinked 2 TB SSD" width="1200" height="780">
</picture>

## Measured hardware and attribution

All measurements were recorded on **one 12 GB RTX 5070, Ryzen 7 9700X, 64 GB DDR5, and one unheatsinked 2 TB NVMe SSD** across two separate optimization lines that are kept distinct throughout:

- **Qwen 3.8 Flash Next on Strata and Strata Photon:** [`rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF`](https://huggingface.co/rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF) (46.84 GiB IQ3_S; 84 GB EXL3 in earlier load trials) benchmarked, tuned, and patched on **Niko Veit's** (GitHub: `Niko1221`, X: [@coldniko](https://x.com/coldniko)) open-source [Strata](https://github.com/Niko1221/Strata) (MIT) engine. This work began as a ~760-line original kernel/runtime patch (ported cleanly as ~1,300 added C++/ASM lines onto upstream v0.2.15 at `c775728` in [`pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon), covering Zen 5 AVX-512 VBMI/VNNI assembly, closed-loop NVMe shard thermal pacing + `POSIX_FADV_DONTNEED`, and `MONITORX`/`MWAITX`), whereas the preserved Nov 23–28 multi-day logs ran that patch inside an experimental 0.23.0 runtime branch that also carried unpublished third-party changes.
- **Photon (GLM-5.3-Flash on Project Maya):** 88.2 GB MoE (11,264 routed experts, 128K context) tuned and patched on **Peasant Smith's** (GitHub: `mw00`, X: [@PeasantSmith](https://x.com/PeasantSmith)) open-source [Project Maya](https://github.com/mw00/project-maya) (v1.1.83, MIT) engine. Companion repository: [`pb-commits-it/photon`](https://github.com/pb-commits-it/photon).

## Headline findings and caveats

| Question | Measured result & caveat | Primary artifact |
|---|---|---|
| How was the unheatsinked 2 TB NVMe SSD (161 SMART errors at 1% wear, 0 min >= 100 °C) protected in software? | `POSIX_FADV_DONTNEED` + `/sys/class/hwmon` pacing held Photon to **68.85–71.85 °C** across five shootout validation runs (23.6–94.3 s paced/run) and **70.85 °C** across 1,536 live requests (222.0 s paced, matching Photon's released 63.8–70.9 °C steady-state operating band, down from 84.9 °C unpaced). Across a 114.9 h (Nov 23–28) span with **77.6 h of active 5-minute bin coverage** (931 bins, 131,705 samples at ~2.1 s active cadence), Strata Photon **stayed under its cap without needing to slow down** (61.9 °C median, 68.9 °C p95, 78.9 °C peak, 0 thermal stops). | `data/nvme_thermal_5day_bins.csv`, `data/nvme_thermal_summary.json` |
| What does KV prefix caching save on 15.8K multi-turn loops? | Turn-2 TTFT dropped from **8.64 s to 0.42 s** (20.5× faster on 0.4.0 lossless; **100%** VRAM block-read hits on the two 0.4.0 arms, 97.0%–99.6% on 0.1.48); uncached 59,945-token (`T5_32k_thinking`, ~60K) prompt read in **22.73 s** (2,637 tok/s). | `data/abc_results_sanitized.json` |
| Why did a 35B MoE outrun a 27B dense model on 12 GB VRAM? | Qwen 3.6 35B-A3B (~3B active/tok) decoded at **48.45 tok/s** median (n = 58; **55.05 tok/s** @ 128K, n = 137) vs **4.62 tok/s** on dense 27B (**n = 1**, 28-token prompt, 128 generated tokens)—**10.5×** as a single-run order-of-magnitude check across 299 total llama.cpp runs. | `data/qwen36_dense_vs_moe.json` |
| How much did moving from ExLlama EXL3 to Strata IQ3_S change speed? | **~3–4× faster across different quantizations and builds** (not a controlled single-variable engine swap): ExLlama v3 lazy EXL3 warm medians of 24.7 and 28.2 tok/s (n = 61 total / 56 warm) vs Strata 0.1.48 **92.55 tok/s** (~3.3×) and Strata 0.4.0 lossless **105.02 tok/s** (94.39–123.90 tok/s across 5 single-run tasks, **~13%** / +13.5% over 0.1.48; no ablation isolates the remainder). | `data/exllama_vs_strata_swap.json`, `data/abc_results_sanitized.json` |
| Did "nitrous" (AW-QTIP-64) or an external 717 MB drafter help? | Nitrous was slower on **5/5 tasks** (83.00–97.56 tok/s, 51.5%–63.3% vs 70.8%–83.4% cache hits) and failed `T5_32k_thinking` (59,945-token math); on Photon, 717 MB DFlash2 evicted 136 GPU experts so built-in NextN won by **+37.9%** (19.64 vs 14.24 tok/s). | `data/abc_results_sanitized.json`, `data/nvme_thermal_summary.json` |
| What did the 0.23.0 testbed logs show over 5 days? | Both series are **uncontrolled** (different prompt mixes and an experimental 0.23.0 branch carrying unpublished third-party changes alongside the ~760-line patch, ported as ~1,300 added C++/ASM lines onto upstream v0.2.15 in `pb-commits-it/strata-photon`): >= 4,096-token prompt reading median was **2,708 vs 2,385 tok/s** (~14% / +13.5%, n = 156 vs 247, not a controlled A/B), while >= 128-token decode median was **lower** (**75.4 vs 85.8 tok/s**, n = 1,864 vs 1,217). | `data/strata_photon_real_use.json` |

## Offline reproduction and verification

Zero external services or GPUs are needed to rebuild all 12 SVG plates (4 light #EDEBE6, 4 dark #0A1834, 4 mobile <600 px) and run the verification suite (`SHA256SUMS` and manifest SHA-256 consistency, curated numeric/range allowlist across prose and SVGs, dataset-invariant recomputation checks, SVG zero-axis and gap-segment checks, git identity, and public hygiene scan):

```bash
python3 scripts/build_figures.py
python3 scripts/verify_provenance.py
python3 -m pytest -q
sha256sum -c SHA256SUMS
jq empty data/*.json
```

## Repository layout

- [`writeup.md`](writeup.md) — full technical writeup (§1–§8) with light/dark `<picture>` figures and SHA-256 ledger.
- [`data/`](data/) — 48-source SHA-256 provenance manifest, sanitized timing JSONs, 10-trial recovery ledger, and 931 5-minute NVMe thermal bins (77.6 h active across 114.9 h, 131,705 samples).
- [`figures/`](figures/) — `DWG LA-01`..`DWG LA-04` light, dark, and phone SVGs plus 2400×1560 2× PNG renders.
- [`scripts/build_figures.py`](scripts/build_figures.py) & [`scripts/verify_provenance.py`](scripts/verify_provenance.py) — deterministic offline SVG builder and manifest SHA-256 consistency, prose/SVG numeric allowlist, SVG zero-axis, and public hygiene verifier.
- [`tests/test_verify_writeup.py`](tests/test_verify_writeup.py) — positive and neutral synthetic negative regression tests.
- [`SHA256SUMS`](SHA256SUMS) — SHA-256 manifest of datasets, scripts, notices, writeup, and figure plates.

## License and third-party notices

Repository prose, sanitized datasets, and scripts are released under the [MIT License](LICENSE) (`Copyright (c) 2026 Paul E. Bergeron`). Bundled and SVG-embedded `.woff2` font files (Instrument Serif, Inter Tight, IBM Plex Mono) in `assets/fonts/` are licensed under the **SIL Open Font License 1.1 (OFL-1.1)**, not the MIT License; see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and `assets/fonts/OFL-*.txt` for full font licenses and upstream engine credits.
