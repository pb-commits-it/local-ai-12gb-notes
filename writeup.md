# A 47 GiB model on one 12 GB card: what limits speed, and what overheated

Running a 46.84 GiB or 88.2 GB mixture-of-experts (MoE) model on **one 12 GB RTX 5070, Ryzen 7 9700X, 64 GB DDR5, and one unheatsinked 2 TB NVMe SSD** is less about fitting weights into VRAM than about managing four hardware ceilings at once: 12 GB GDDR7 capacity, PCIe 4.0 x16 transfer rate (26.7–28.9 GB/s), dual-channel DDR5 CPU bandwidth (54.8 GB/s released Photon host-DDR5 figure across 8 physical Zen 5 cores), and sustained heat on a bare NVMe controller. Across five days and 131,705 telemetry samples, evicting cold shard pages from the Linux page cache and polling NVMe temperature in software kept that unheatsinked SSD at a 61.9 °C median and 78.9 °C peak with zero thermal stops, while conversation prefix caching cut 15.8K follow-up latency from 8.64 s to 0.42 s (20.5×).

This note keeps two separate projects apart throughout. The primary line benchmarks, tunes, and patches **Niko Veit's** (GitHub: `Niko1221`, X: [@coldniko](https://x.com/coldniko)) open-source [Strata](https://github.com/Niko1221/Strata) (MIT) engine on [`rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF`](https://huggingface.co/rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF) (46.84 GiB IQ3_S, plus 84 GB EXL3 in earlier load trials), starting from a ~760-line original kernel/runtime patch (ported cleanly as ~1,300 added C++/ASM lines onto upstream v0.2.15 in [`pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon)), with five-day serving logs recorded on an experimental 0.23.0 testbed branch. The companion cross-check references **Photon** ([`pb-commits-it/photon`](https://github.com/pb-commits-it/photon)), built on **Peasant Smith's** (GitHub: `mw00`, X: [@PeasantSmith](https://x.com/PeasantSmith)) open-source [Project Maya](https://github.com/mw00/project-maya) (v1.1.83, MIT) engine for 88.2 GB GLM-5.3-Flash (11,264 routed experts, 128K context). I did not write either base engine; every section below separates upstream engine behavior from what I measured, misconfigured, and patched on top.

---

## 1. What overheated, and how software kept an unheatsinked SSD under its cap

On November 3, `smartctl` on the machine's **one unheatsinked 2 TB NVMe SSD** (115 TB read, 21.9 TB written, 61 unsafe shutdowns) reported **161** media and data integrity errors at **1%** percentage used. Right below that count, the drive logged `Warning Comp. Temperature Time: 0` (against its 100 °C warning threshold) and `Critical Comp. Temperature Time: 0` (110 °C critical threshold), so heat cannot be named as the proven cause of those 161 errors. Even so, driving a bare SSD to 75.85 °C during a September 22 swap spill—and up to a released **84.9 °C** unpaced shard-load excursion on Photon before thermal pacing was added—was an operational risk that needed a software fix without adding a heatsink (Figure 1, DWG LA-04; the 75.0–78.9 °C readings discussed below are post-guard Strata Photon samples below its 80.0 °C soft-pace threshold).

The fix paired two mechanisms: evicting cold GGUF or shard pages from the Linux page cache right after arena ingest via `posix_fadvise(..., POSIX_FADV_DONTNEED)` so shard reads cannot push anonymous pages into swap, and polling `/sys/class/hwmon` composite NVMe temperature inside a closed-loop hysteresis pacer. Without `POSIX_FADV_DONTNEED`, buffered reads of a 46.84 GiB or 88.2 GB checkpoint fill 64 GB DDR5 with clean file-cache pages beside the resident expert arena, forcing Linux to reclaim anonymous pages onto NVMe swap as soon as KV buffers allocate memory. Dropping those file-cache pages chunk by chunk keeps host `MemAvailable` above the runtime's 2,048 MiB low-memory safety floor, while AMD `MONITORX`/`MWAITX` parks the 7 worker threads on physical cores 1–7 (24,000 cycles, host thread on core 0) between decode steps.

On **Photon (GLM-5.3-Flash on Project Maya)**, where 88.2 GB shard loading hits flash hardest, the companion [`pb-commits-it/photon`](https://github.com/pb-commits-it/photon) repository reports the steady-state paced operating range as **63.8–70.9 °C** (down from 84.9 °C unpaced). Across five multi-model shootout validation runs (`data/nvme_thermal_summary.json`, caps set at 69.5–72.0 °C and 72.5 °C max), per-run guard peaks stayed at **68.85–71.85 °C** (68.85 °C with 29.2 s paced on dual-lossless, and 71.85 °C with 23.6 s, 94.3 s, 83.5 s, and 78.9 s paced across the four shootout arms). Across 1,536 live 128K requests on November 27–28 against a 71.5 °C cap, four guard intervals paced for 222.0 s total (72,375 ms, 51,450 ms, 1,050 ms, and 97,075 ms, or 221,950 ms) and held the drive to a **70.85 °C** peak, matching the top of that 63.8–70.9 °C live operating band.

On **Strata Photon (Qwen 3.8 Flash Next on Strata)**, configured with a 72.0 °C arena-load cap (12 ms chunk sleep), 80.0 °C runtime soft-pace threshold, and 84.0 °C hard stop, the five-day trace (November 23–28, spanning **114.9 h** / 114.89 h with **77.6 h of active 5-minute bin coverage** across **931 bins** and **131,705 samples** at **~2.1 s** active sampling cadence) recorded a **61.9 °C** (61.85 °C) median, **68.9 °C** (68.85 °C) 95th percentile, and **78.9 °C** (78.85 °C) peak. Prior Strata 0.4.0 logged 57,889 samples at 61.9 °C median, 69.9 °C p95, and 77.9 °C peak (0.2% >= 75.0 °C). Across all 131,705 Strata Photon samples, only 54 samples (0.04%) reached 75.0 °C or above, 0 samples reached 80.0 °C or 84.0 °C, and 0 thermal stops fired (4 stops exited cleanly when `MemAvailable` dipped below 2,048 MiB, plus 5 deliberate `SIGTERM` restarts). Strata Photon **stayed under its cap without needing to slow down**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig4-nvme-thermal-trace-dark.svg">
  <img src="figures/fig4-nvme-thermal-trace.svg" alt="Figure 1 (DWG LA-04): 5-day 131,705-sample NVMe thermal trace across 931 bins (77.6 h active in 114.9 h) on Strata Photon and active closed-loop pacing on Photon" width="1200" height="780">
</picture>

---

## 2. Four ceilings on one desktop box

When a 46.84 GiB or 88.2 GB MoE checkpoint runs on one 12 GB card, every token step schedules work across four memory tiers whose effective rates span nearly two orders of magnitude:

| Memory tier | Hardware budget | Measured rate / ceiling | Operational consequence |
|---|---|---|---|
| **Tier 1 — GPU VRAM** | 12 GB GDDR7 (RTX 5070, `sm_120`) | Resident trunk, 32,768 QSA KV cells, hot MoE cache (2,285 slots, 4.39 GiB on Strata 0.4.0 lossless) | Spending 717 MB on an external drafter or oversized KV buffer evicts hot routed experts back to system RAM. |
| **Tier 2 — PCIe bus** | PCIe 4.0 x16 host-to-device | 26.7 GB/s (492 MB Maya prefill loan) to 28.9 GB/s (Strata pinned probe) | Streaming cold routed experts over PCIe caps decode speed unless GPU cache hit rates stay high (70.8%–83.4%). |
| **Tier 3 — Host RAM** | 64 GB DDR5 (Ryzen 7 9700X, 8 cores) | 54.8 GB/s (released Photon 8-thread Zen 5 AVX-512 host-DDR5 figure; not re-logged in this repo) | Holds the 46.84 GiB expert arena plus 1.55 GiB pinned KV pages; dipping below 2,048 MiB free triggers a low-memory stop or swap spill. |
| **Tier 4 — NVMe SSD** | One unheatsinked 2 TB NVMe SSD | Photon (GLM-5.3-Flash) DiskSkip4 NVMe expert spill: 2.45 tok/s end-to-end (71.85 °C peak with 78.9 s paced) | Once active expert reads or page reclaim hit flash, throughput drops into single-digit tokens per second. |

Staying inside GDDR7 and DDR5 makes CPU SIMD dequantization and GPU expert-cache hit rate the main bottlenecks. Spilling active reads or anonymous swap pages onto flash makes the SSD the rate limiter and requires closed-loop thermal supervision.

---

## 3. Active parameters vs total size: about 10× on a single dense run

Four llama.cpp (`llama-server`, 8 threads) logs totaling 299 completed requests on Qwen 3.6 illustrate why large sparse MoE models remain usable on a 12 GB GPU when dense models of similar total size stall (`data/qwen36_dense_vs_moe.json`).

On this card, Qwen 3.6 35B-A3B (UD-Q5_K_M, activating roughly 3B of its 35B parameters per token) decoded at a median **48.45 tok/s** (range 45.09–49.30 tok/s) across **58 requests**. Dense Qwen 3.6 27B (Q5_K_M, activating all 27B parameters on every token) decoded at **4.62 tok/s** (18.36 tok/s prompt evaluation) in the single request recorded (**n = 1**, a 28-token prompt with 128 tokens generated). That ratio is **10.5×** (10.49×), but because the dense figure is a single run (n = 1) and the base-slot context window is not recorded in the preserved JSON, read it as an order-of-magnitude check rather than a multi-run benchmark.

Expanding Qwen 3.6 35B-A3B to the full 131,072-token context slot (n = 103) produced a **53.02 tok/s** decode median (p10–p90: 48.06–55.48 tok/s) and **599.67 tok/s** median prompt reading across prompts of at least 1,000 tokens (529.26–669.17 tok/s, n = 17). Tuning the expert split (`ncmoe = 29`, n = 137) nudged the 131,072-context decode median to **55.05 tok/s** (p10–p90: 48.45–58.72 tok/s) and >= 1,000-token prompt reading to **641.09 tok/s** (571.89–780.15 tok/s, n = 32).

---

## 4. Moving across builds and engines: about 3–4× faster, not a single-variable swap

Earlier on September 22, ten consecutive eager full-arena load configurations of an 84 GB EXL3 build of Qwen 3.8 Flash Next failed before serving a session (summarized in §7). Later that evening—and again on October 4—switching ExLlama v3 / TabbyAPI to lazy on-demand loading got EXL3 serving across 61 completed runs (56 warm runs) in four server logs (`data/exllama_vs_strata_swap.json`; an initial lazy log took 648.8 s to load and aborted on request 1). First-request cold page-in ran at 8.9–21.1 tok/s, while warm decode settled at **27.9** and **28.2 tok/s** medians on September 22 (range 25.1–28.5 tok/s) and **24.7 tok/s** on October 4 (range 21.1–25.9 tok/s across four warm 2,048-token and 8,192-token runs; the preserved server logs do not record whether those lazy sessions loaded the 84 GB EXL3 directory or a smaller EXL3 build).

Moving to **Niko Veit's** (@coldniko) open-source [Strata](https://github.com/Niko1221/Strata) (MIT) engine on the 46.84 GiB IQ3_S GGUF checkpoint [`rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF`](https://huggingface.co/rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF) raised five-task decode median to **92.55 tok/s** (77.47–98.14 tok/s, 4/4 graded tasks passed) on Strata 0.1.48—about **3.3×** over the 28.2 tok/s September 22 warm median (Figure 2, DWG LA-01). Strata 0.4.0 lossless added **~13%** (+13.5%, **105.02** vs 92.55 tok/s; range 94.39–123.90 tok/s across the five single-run tasks: 123.90, 109.55, 94.39, 105.02, and 101.36 tok/s, 4/4 graded checks passed). Overall, Strata 0.4.0 lossless ran **~3–4× faster across different quantizations and builds** (3.72× vs 28.20 tok/s and 4.25× vs 24.70 tok/s, comparing ExLlama EXL3 repeated 2,048-token runs against Strata's 46.84 GiB IQ3_S five-task suite—not a controlled single-variable engine swap).

Within Strata itself, `data/abc_results_sanitized.json` (`arm_b_040_lossless` vs `arm_a_0148_baseline`) shows what changed between 0.1.48 and 0.4.0 lossless: planar in-place repacking of 91 native Q8_0 dense matrices (793.6 MiB, +0.0 MiB extra VRAM), expanding the GPU expert cache from 1,872 slots (3.60 GiB) to 2,285 pure IQ4_XS slots (4.39 GiB), and overlapping PCIe `fetch_blobs` transfers with resident VRAM expert groups (`STRATA_FETCH_FORK=1`). Those changes raised decode expert-cache hit rates from 37.7%–70.1% on 0.1.48 to 70.8%–83.4% on 0.4.0 lossless (9.7%–20.0% read over PCIe) while keeping 676–784 MiB of VRAM free across 1–6-token MTP windows (11,170 MiB steady / 11,590 MiB peak VRAM, 0.0 MiB `VmSwap`). That 0.4.0 layout added ~13% over 0.1.48 in this five-task suite; no single-variable ablation isolates the remainder of the gap from ExLlama.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig1-bandwidth-vs-active-moe-dark.svg">
  <img src="figures/fig1-bandwidth-vs-active-moe.svg" alt="Figure 2 (DWG LA-01): Memory hierarchy, Qwen 3.6 Dense 27B (n=1) vs MoE 35B-A3B, and Qwen 3.8 Flash Next across ExLlama EXL3 and Strata IQ3_S builds" width="1200" height="780">
</picture>

---

## 5. Prefix caching (8.64 s to 0.42 s, 20.5×) and reading a 60K prompt

Single-turn decode speed hides the main wait in multi-turn coding loops, where each tool call re-sends the prior conversation plus a short delta. Tasks `T3_8k_turn1` (15,567 prompt tokens, cold) and `T4_8k_turn2_cached` (15,770–15,813 prompt tokens, reusing the conversation prefix) measured exact KV prefix reuse on a single shared prompt across all three Strata arms (Figure 3, DWG LA-02):

- **Strata 0.1.48 baseline:** 8,149.38 ms (8.15 s) on Turn 1 to **435.09 ms (0.44 s)** on Turn 2 (**18.7× faster**).
- **Strata 0.4.0 lossless:** 8,640.55 ms (8.64 s) on Turn 1 to **420.97 ms (0.42 s)** on Turn 2 (**20.5× faster**, 37,494.24 tok/s effective prompt rate).
- **Strata 0.4.0 nitrous:** 8,206.70 ms (8.21 s) on Turn 1 to **458.46 ms (0.46 s)** on Turn 2 (**17.9× faster**).

Strata kept 32,768 of 131,072 cells per QSA attention layer in GDDR7 and placed the remaining int8 K/V state in 1.55 GiB of pinned DDR5 RAM. Both **0.4.0 arms** (0.4.0 lossless and 0.4.0 nitrous) recorded a **100%** VRAM block-read hit rate (0.0 MiB read back from RAM) across those 15.8K turns, whereas the 0.1.48 baseline arm logged **97.0%–99.6%** (97.03%–99.61%).

When a long prompt is uncached, prefill time scales linearly with prompt length. On `T5_32k_thinking`—the benchmark task ID whose prompt actually spans **59,945 tokens (~60K)**—Strata 0.4.0 lossless read the prompt at **2,637.10 tok/s** for a **22.73 s** (22,731.39 ms) time to first token and passed the math check; 0.1.48 baseline read at **2,186.87 tok/s** (**27.41 s**, pass); and 0.4.0 nitrous dropped to **1,843.85 tok/s** (**32.51 s**) and failed the math check.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig2-kv-prefix-and-long-context-dark.svg">
  <img src="figures/fig2-kv-prefix-and-long-context.svg" alt="Figure 3 (DWG LA-02): KV prefix caching cutting 15.8K turn-2 wait from 8.64 s to 0.42 s (20.5x) and 59,945-token prompt reading alongside uncontrolled testbed prefill logs" width="1200" height="780">
</picture>

---

## 6. When "faster" modes lose, and what the 0.23.0 testbed logs show

Three experiments tested changes that looked faster on paper and showed why 12 GB VRAM trade-offs need end-to-end checks on both speed and accuracy (Figure 4, DWG LA-03).

### 6.1 Strata's "nitrous" (AW-QTIP-64) mode was slower on 5/5 tasks and failed 60K math
In `data/abc_results_sanitized.json`, `arm_c_040_nitrous` packed 592 Tier-1A IQ4_XS slots (1.14 GiB) plus 2,248 Tier-1B AW-QTIP-64 compressed slots (3.06 GiB) to fit 2,840 expert slots in VRAM (+555 more than 0.4.0 lossless's 2,285 pure IQ4_XS slots). Despite holding more slots, nitrous ran **slower on all five tasks**: 97.56 vs 123.90 tok/s (T1), 92.97 vs 109.55 (T2), 83.00 vs 94.39 (T3), 91.13 vs 105.02 (T4), and 85.55 vs 101.36 tok/s (T5)—a range of **83.00–97.56 tok/s** (median **91.13 tok/s**) against lossless's 94.39–123.90 tok/s (median 105.02 tok/s). Effective GPU expert-cache hit rates fell from **70.8%–83.4%** (9.7%–20.0% PCIe fetches) in lossless to **51.5%–63.3%** (21.6%–26.8% PCIe fetches) under nitrous while paying AW-QTIP-64 decompression cost, and nitrous failed `T5_32k_thinking` (59,945 prompt tokens, `math32k_pass = false`).

### 6.2 Photon (GLM-5.3-Flash on Project Maya): a 717 MB external drafter evicted 136 GPU experts
On the separate **Photon** project ([`pb-commits-it/photon`](https://github.com/pb-commits-it/photon), 88.2 GB GLM-5.3-Flash on **Peasant Smith's** @PeasantSmith [Project Maya](https://github.com/mw00/project-maya) v1.1.83), 8-thread Zen 5 AVX-512 assembly (54.8 GB/s released Photon host-DDR5 figure), zero-disk RAM tiering (`pswpout_delta = 0`), and a 492 MB prefill VRAM loan (26.7 GB/s over PCIe 4.0 x16) raised pure decode from 3.31–3.95 tok/s stock to **24.24–25.76 tok/s** (median 25.00 tok/s). In the drafter shootout, the model's built-in **NextN** MTP head kept **682 hot experts** (4.52 GB) in VRAM and averaged **19.64 tok/s** end-to-end across the four tasks (22.71, 22.43, 22.58, and 10.82 tok/s). Loading the external **DFlash2** drafter spent **717 MB** of VRAM, evicted **136 hot GPU experts** (down to 546 experts / 3.62 GB), pushed host-RAM expert fetches from 56.6–63.0/tok to 70.5–111.2/tok, and dropped mean end-to-end speed to **14.24 tok/s** (18.43, 19.17, 10.46, and 8.90 tok/s)—so NextN was **~38%** (+37.9%) faster than DFlash2.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig3-nitrous-and-drafter-tradeoffs-dark.svg">
  <img src="figures/fig3-nitrous-and-drafter-tradeoffs.svg" alt="Figure 4 (DWG LA-03): Nitrous AW-QTIP-64 slower on 5 of 5 tasks and failing T5 60K math on Strata, and NextN beating DFlash2 by +37.9% on Photon" width="1200" height="780">
</picture>

### 6.3 Strata Photon (`pb-commits-it/strata-photon` vs 0.23.0 testbed logs): uncontrolled prefill and decode
For Qwen 3.8 Flash Next on Strata, I wrote a ~760-line original kernel/runtime patch (ported cleanly as ~1,300 added C++/ASM lines onto upstream [`Niko1221/Strata`](https://github.com/Niko1221/Strata) v0.2.15 at `c775728` in [`pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon)) adding 2-plane D8/E8 AVX-512 VBMI codebook lookups, a Zen 5 `zen5_iq_gu_2r_nb_nt1_4_asm` fused gate+up microkernel verified at 0.000 ULP on startup, `MONITORX`/`MWAITX` worker parking, and `/sys/class/hwmon` + `POSIX_FADV_DONTNEED` shard pacing. The preserved November 23–28 serving logs (2,051 requests) ran that ~760-line patch inside an experimental 0.23.0 runtime branch that also carried unpublished third-party changes, compared against the prior November 22–23 Strata 0.4.0 deployment (1,325 requests, `data/strata_photon_real_use.json`):

- **Long-prompt reading (`read >= 4,096` tokens, uncontrolled):** median rose from **2,385 tok/s** (2,384.7, n = 247, max 2,709.7) on 0.4.0 to **2,708 tok/s** (2,707.6 lower median / 2,709.35 midpoint, n = 156, max 3,186.3) on the 0.23.0 build—about **14% higher** (+13.5% to +13.6%). Like decode below, **this is not a controlled A/B comparison**: prompt lengths and workloads differed between the two periods (n = 156 vs 247), and the 0.23.0 branch differed from 0.4.0 by unpublished third-party changes as well as the ~760-line patch.
- **MTP draft acceptance (uncontrolled):** **68.3%** (68.25%, 922,245 / 1,351,223) vs **66.3%** (66.28%, 595,106 / 897,919).
- **Real-use decode (`gen >= 128` tokens, uncontrolled):** median was **75.4 tok/s** (p10–p90: 68.0–86.6 tok/s, n = 1,864), **lower** than 0.4.0's **85.8 tok/s** (p10–p90: 77.5–100.1 tok/s, n = 1,217) in the same period, so the 0.23.0 build did not make everything faster and does not support any decode speedup claim.

---

## 7. Sidebar: ten failed eager 84 GB loads and bit-exact memory checks

Before switching ExLlama v3 to lazy loading (§4) or moving to the 46.84 GiB IQ3_S GGUF build, ten eager full-arena load configurations of the 84 GB EXL3 checkpoint failed in sequence on September 22 (`data/recovery_10_trials.json`). Trials 1–5 (41–44 CPU layers across 256–2,048-token chunks with stock `glibc`, `malloc_trim`, and `jemalloc`) hit the host RAM guard at projected chunk 48 or module 43/53; Trials 6, 7, and 9 (expandable CUDA segments, memory-mapped token embedding, and file-backed overflow chunks) cleared host RAM and exhausted 12 GB VRAM at modules 46/53, 48/53, and 50/53; Trial 8 hit the host RAM guard at module 45/53 (52,224 MiB projected); and Trial 10 stopped for SSD temperature at module 46/53, while a paced follow-up (68 °C runtime / 65 °C startup cap) halted before inference at module 32/53 after 403.28 s at 68.85 °C.

Two checks from that failed campaign carried forward into the working stack. First, in `embedding-validation.json` and `arena-validation.json`, the memory-mapped 248,320 × 2,560 `bfloat16` embedding and 4-chunk (3 file-backed) overflow arena matched stock bytes across all **6,311,936** compared bytes, though whole-model output quality on that aborted 84 GB build remained `UNVALIDATED`. Second, across a 1,331.86 s (22.20 min) baseline window (`baseline-io-summary.json`), **host-wide** kernel counters logged 5.90 GiB swapped out (2.83 GiB swapped in, 5.64 GiB peak swap), 15.52 GiB read from disk, 7.17 GiB written to disk, and a 75.85 °C SSD peak—showing why page-cache and swap pressure on a bare NVMe drive had to be eliminated rather than tuned around.

---

## 8. Reproducing the figures and SHA-256 verification ledger

Every sanitized timing series, 5-minute thermal bin (`data/nvme_thermal_5day_bins.csv`), deterministic SVG builder, and consistency/hygiene check is included in this MIT repository:

```bash
python3 scripts/build_figures.py
python3 scripts/verify_provenance.py
python3 -m pytest -q
sha256sum -c SHA256SUMS
jq empty data/*.json
```

Companion code repositories:
- **Strata Photon (Qwen 3.8 Flash Next — a ~760-line original kernel/runtime patch, ported cleanly as ~1,300 added C++/ASM lines onto upstream v0.2.15 of Niko Veit's @coldniko Strata):** [`github.com/pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon)
- **Photon (GLM-5.3-Flash patches on Peasant Smith's @PeasantSmith Project Maya):** [`github.com/pb-commits-it/photon`](https://github.com/pb-commits-it/photon)

| Primary raw source artifact | Bytes | Lines | Full SHA-256 digest | Sections |
|---|---:|---:|---|---|
| `logs/llama-qwen36.log` | 2,229 | 22 | `314c6c7fedd6569cefa3e434dd46c9e76464f800415f5b6746659ce2c6052502` | §3 |
| `logs/llama-qwen36-moe.log` | 53,153 | 456 | `d2b1b1a698ac4aa0ba0fe719870176ddb6f2c6c2100f9595cdd1df93e7ceca45` | §3 |
| `logs/llama-qwen36-moe-ctx.log` | 116,922 | 1,011 | `ce70cc585d125a43cfcd20d143a317bb8a8f3ef810b381f2664e8bde461f2e8b` | §3 |
| `logs/llama-qwen36-moe-ncmoe29.log` | 199,976 | 1,751 | `272af1bc2308e2bf19995ed7920ee69d582c8c4909e5da429501e0392c7f3845` | §3 |
| `flashnext-recovery/HANDOFF.md` | 6,599 | 121 | `9a9faa32b402a1f2c474a8e6305e2a409f5d072c3b9257ba2f975a06eee69acf` | §7 |
| `flashnext-recovery/embedding-validation.json` | 232 | 10 | `2a3b858e6406d8d71b99b4d31943451142ce5eb05ce2616a8a8fa650e227ae1a` | §7 |
| `flashnext-recovery/arena-validation.json` | 165 | 8 | `0cc94fb599ca226ba71185284d8b7b197e55bd91a881790d838934d21aebcb12` | §7 |
| `flashnext-recovery/optimization/baseline-io-summary.json` | 414 | 11 | `d50ad445549705350923f8010089cdcd2b80f0278628b838a66e0196ea203659` | §7 |
| `smart-nvme-20261103.txt` | 2,915 | 70 | `3d1e6e905947ecafe1d333262e963b1e07e836431af4de8cb48a7753c030e068` | §1 |
| `strata-040-bench/abc_results.json` | 27,475 | 325 | `7eb2559a1079eab29e9fca429a9df21e1b3ff7b15e00c5a8c73fb4cfc1a71a94` | §4, §5, §6.1 |
| `strata-q8g-040/engine-128k.log` | 1,324,665 | 9,745 | `5b08702388461aed2fbb597f3378b0606a446ea7058270dc52119c222ea499e6` | §6.3 |
| `strata-q8g-0230/engine-128k.log` | 2,304,450 | 17,185 | `1decd2063ee77cb23fa995643e848851e93d9422b2e46ffc84462c942f5f79fe` | §6.3 |
| `strata-q8g-0230/runtime-telemetry-128k.jsonl` | 153,405,628 | 131,705 | `e0e5214917b700849970e05d7fe881f4e47fb95ad4a103e9cc9da64a52100cbf` | §1, §6.3 |
| `maya-glm53/photon_fast_results.json` | 15,406 | 279 | `cc0cf81eb36a330ced2691bb7c09cfc45788e080c4ed82d83cb429e069db12e5` | §6.2 |
| `maya-glm53/engine-128k.log` | 4,700,197 | 41,883 | `03afd7fd4eb4955a8689357d050e213c4535503f880208d6afcb422867fb0297` | §1, §6.2 |
