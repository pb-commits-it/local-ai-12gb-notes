# A 47 GiB Model on One 12 GB Card: What Limits Speed, and What Overheated

Running a frontier-class open-weights model on a desktop GPU is usually framed as one binary question: do the weights fit in VRAM? Once a checkpoint exceeds `12 GB` by `4×` to `7×`, that framing breaks down. On **one 12 GB RTX 5070, Ryzen 7 9700X, 64 GB DDR5, and one unheatsinked 2 TB NVMe SSD**, running [`rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF`](https://huggingface.co/rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF) (`46.84 GiB` in `IQ3_S`; `84 GB` in earlier `EXL3` trials) alongside a separate `88.2 GB` `GLM-5.3-Flash` (`11,264` routed experts, `128K` context) cross-check exposed four distinct physical ceilings: `12 GB` GDDR7 capacity, PCIe 4.0 x16 host-to-device bandwidth (`26.7–28.9 GB/s`), dual-channel DDR5 CPU bandwidth (`54.8 GB/s` released Photon host-DDR5 figure across `8` physical Zen 5 cores), and sustained thermal load on an unheatsinked NVMe drive.

This writeup keeps two separate efforts explicitly apart throughout. The primary line benchmarks, tunes, and patches **Niko Veit's** (`GitHub: Niko1221`, X: [`@coldniko`](https://x.com/coldniko)) open-source [Strata](https://github.com/Niko1221/Strata) (`MIT`) engine on `Qwen 3.8 Flash Next`, with a `~760`-line original kernel/runtime patch (ported cleanly as `~1,300` added C++/ASM lines onto upstream `v0.2.15` in [`pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon)) and five-day serving logs recorded on an experimental `0.23.0` build. The companion cross-check references **Photon** ([`pb-commits-it/photon`](https://github.com/pb-commits-it/photon)), built on **Peasant Smith's** (`GitHub: mw00`, X: [`@PeasantSmith`](https://x.com/PeasantSmith)) open-source [Project Maya](https://github.com/mw00/project-maya) (`v1.1.83`, `MIT`) engine for `GLM-5.3-Flash`. I did not write either base engine; every result below separates what the upstream engines already achieved from what I measured, misconfigured, broke, and patched on top.

---

## 1. Four Ceilings on One Consumer Box

When a `46.84 GiB` or `88.2 GB` Mixture-of-Experts (MoE) checkpoint executes on one `12 GB` card, every token decode step is a scheduling problem across four memory tiers whose bandwidths span nearly two orders of magnitude:

| Memory Tier | Hardware Budget | Bandwidth / Ceiling | Operational Consequence |
|---|---|---|---|
| **Tier 1 — GPU VRAM** | `12 GB` GDDR7 (`RTX 5070`, `sm_120`) | Resident trunk, `32,768` QSA KV cells, hot MoE cache (`2,285` slots, `4.39 GiB` on `0.4.0` lossless) | Spending `717 MB` on an external drafter or oversized KV buffer evicts hot routed experts back to system RAM. |
| **Tier 2 — PCIe Bus** | PCIe 4.0 x16 host-to-device | `26.7 GB/s` (`492 MB` Maya prefill loan) to `28.9 GB/s` (Strata pinned probe) | Streaming cold routed experts over PCIe caps throughput unless GPU cache hit rates stay high (`70.8%–83.4%`). |
| **Tier 3 — Host RAM** | `64 GB` DDR5 (`Ryzen 7 9700X`, `8` cores) | `54.8 GB/s` (released Photon `8`-thread Zen 5 AVX-512 host-DDR5 figure; not re-logged in this repo) | Holds the `46.84 GiB` expert arena plus `1.55 GiB` pinned KV pages; leaving `< 2,048 MiB` free triggers low-memory stop or swap spill. |
| **Tier 4 — NVMe SSD** | One unheatsinked `2 TB NVMe SSD` | `DiskSkip4` NVMe expert spill: `2.45 tok/s` E2E (`18.24–33.78` disk reads/token) | Once inference or page reclaim hits flash, token generation collapses to single digits and the bare controller heats rapidly. |

Crossing a tier boundary changes both speed and failure mode. Staying inside GDDR7 + DDR5 turns CPU SIMD dequantization and GPU expert-cache hit rate into the primary bottlenecks; spilling even a fraction of active reads to flash turns the SSD into both the rate limiter and the hottest component in the case.

---

## 2. Active Parameters Beat Total Parameters (`10.5×`)

Before touching custom kernels or hybrid GPU expert caches, `299` completed requests across four `llama.cpp` (`llama-server`, `n_threads = 8`) logs on `Qwen 3.6` isolated the fundamental arithmetic reason large MoE checkpoints are viable on a `12 GB` GPU at all.

At a matched `8,192`-token context window, dense `Qwen 3.6 27B` (`Q5_K_M`, `n = 1`) generated **`4.62 tok/s`** (`18.36 tok/s` prompt evaluation). Because a dense `27B` transformer activates `100%` of its `27B` parameters for every generated token, overflowing `12 GB` VRAM forces tens of gigabytes of weight reads across DDR5 and PCIe on every step. At the `54.8 GB/s` host DDR5 bandwidth figure reported for Photon, streaming offloaded dense weights across DDR5 and PCIe on every token imposes a hard physical ceiling in the mid-single-digit tokens per second regardless of kernel tuning.

Switching to `Qwen 3.6 35B-A3B` (`UD-Q5_K_M`) raised total parameter count from `27B` to `35B` while cutting active parameters per token to roughly `3B`. Across `58` requests at the same `8,192` context slot, decode speed jumped to **`45.09–49.30 tok/s`** with a median of **`48.45 tok/s`** (**`10.49×`**, or **`10.5×`**, faster than the smaller dense model). Expanding the slot to the full `131,072`-token context (`n = 103`) yielded a **`53.02 tok/s`** decode median (`p10–p90: 48.06–55.48 tok/s`, min `27.82`, max `56.80`) and **`599.67 tok/s`** median prompt reading across prompts `>= 1,000` tokens (`529.26–669.17 tok/s`, `n = 17`). Tuning the expert split (`ncmoe = 29`, `n = 137`) pushed the `131,072`-context decode median to **`55.05 tok/s`** (`p10–p90: 48.45–58.72 tok/s`, min `44.90`, max `59.62`) and `>= 1,000`-token prompt reading to **`641.09 tok/s`** (`571.89–780.15 tok/s`, `n = 32`).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig1-bandwidth-vs-active-moe-dark.svg">
  <img src="figures/fig1-bandwidth-vs-active-moe.svg" alt="Figure 1: Memory hierarchy, Qwen 3.6 Dense 27B vs MoE 35B-A3B (10.5x), and Qwen 3.8 Flash Next engine progression (~4x)" width="1200" height="780">
</picture>

---

## 3. Ten Ways an `84 GB` Load Failed, and Checking Memory Hacks Bit for Bit

Scaling up from `35B-A3B` to an `84 GB` `EXL3` build of `Qwen 3.8 Flash Next` inside `64 GB` DDR5 + `12 GB` VRAM immediately hit the wall. On September 22, **ten consecutive ExLlama v3 load configurations failed** before serving a single healthy benchmark session (`HANDOFF.md:64–73`):

1. **Trial 1 (`44 CPU layers / chunk 2048`):** tripped the host RAM guard at projected arena chunk `48`.
2. **Trial 2 (`43 CPU / chunk 512`, stock allocator):** aborted at module `43/53` (`CPU MoE worker failed`) on the same host RAM boundary.
3. **Trial 3 (`42 CPU / chunk 512`, `glibc` `malloc_trim`):** still failed at module `43/53`; heap fragmentation was not the sole culprit.
4. **Trial 4 (`41 CPU / chunk 256`, stock):** smaller `256`-token chunks still hit the host boundary at `43/53`.
5. **Trial 5 (`42 CPU / chunk 256`, `jemalloc`):** replacing `glibc` malloc with `jemalloc` failed at `43/53`.
6. **Trial 6 (`40 CPU / chunk 256`, `jemalloc` + expandable CUDA segments):** cleared host RAM, then threw `RuntimeError: Insufficient VRAM` on the `12 GB` card at module `46/53`.
7. **Trial 7 (`42 CPU / chunk 256` + memory-mapped token embedding):** reclaimed host heap, then exhausted `12 GB` VRAM at module `48/53`.
8. **Trial 8 (`43 CPU / chunk 256` + memory-mapped embedding):** shifting one more module back to CPU tripped the host RAM guard at module `45/53` (`52,224 MiB` projected).
9. **Trial 9 (`45 CPU / chunk 256` + file-backed overflow arena):** overflowed cold arena tail chunks to disk, cleared host RAM, and failed `12 GB` VRAM at module `50/53`.
10. **Trial 10 (`46 CPU / chunk 256` + file-backed tail):** fit both memory guards, then **stopped for SSD temperature** at module `46/53` (chunk `52`); a paced follow-up trial with a `68 °C` runtime limit (`65 °C` startup limit) halted before inference at module `32/53` after **`403.28 s`** with the SSD at **`68.85 °C`**.

Two engineering lessons survived those ten failures. First, low-level memory hacks have to prove bit-exactness before any speed measurement matters. In `embedding-validation.json`, the memory-mapped `248,320 × 2,560` `bfloat16` embedding patch matched stock PyTorch loading bit for bit (`full_tensor_bitwise_equal = true`, `forward_4096_tokens_equal = true`). In `arena-validation.json`, the `4`-chunk (`3` file-backed) overflow arena matched stock bytes across all **`6,311,936`** compared bytes (`byte_equivalence = true`, `host_reserve_preserved = true`, `temporary_files_unlinked = true`), though whole-model output quality on that `84 GB` build remained `UNVALIDATED` because thermal stops prevented full runs.

Second, "fits in virtual memory" is operationally useless when Linux swap and page-cache churn hammer flash. Over a **`1,331.86 s`** (`22.20 min`) baseline window (`baseline-io-summary.json`), host-wide counters recorded **`5.90 GiB`** swapped out (`2.83 GiB` swapped in, `5.64 GiB` peak swap used), **`15.52 GiB`** read from disk, **`7.17 GiB`** written to disk, and an NVMe peak of **`75.85 °C`**. Because those kernel `/proc/vmstat` and block counters are **host-wide**, not every byte belonged to the model process alone—but spilling model pages onto an unheatsinked SSD clearly turned memory pressure into a thermal hazard.

---

## 4. Same Model, `~4×` Faster by Changing the Engine

Moving [`rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF`](https://huggingface.co/rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF) to a `46.84 GiB` `IQ3_S` footprint eliminated host swap pressure—`46.84 GiB` fits cleanly inside `64 GB` DDR5 alongside a `2,048 MiB` low-memory safety floor—and isolated the inference engine itself.

On ExLlama v3 / TabbyAPI (`EXL3`, `n = 61` completed requests across four September 22 and October 4 server logs; an initial September 22 run took `648.8 s` to load and aborted on request 1), first-request cold page-in ran at `8.9–21.1 tok/s`, and warmed generation settled at **`25.1–28.5 tok/s`** on September 22 (warm medians `27.9` and **`28.2 tok/s`**) and **`21.1–25.9 tok/s`** on October 4 (`32K` benchmark warm median **`24.7 tok/s`**).

Switching the same `12 GB` RTX 5070 to **Niko Veit's** (`@coldniko`) open-source [Strata](https://github.com/Niko1221/Strata) (`MIT`) engine transformed throughput (`Figure 1B`). Strata `0.1.48` baseline (`arm_a_0148_baseline`) delivered **`77.47–98.14 tok/s`** across a five-task verification suite (median **`92.55 tok/s`**, `4/4` graded tasks passed). Strata `0.4.0` lossless (`arm_b_040_lossless`, holding `2,285` pure `IQ4_XS` expert slots in `4.39 GiB` of VRAM alongside native `sm_120` Blackwell dense projections and MTP speculative drafting) reached **`94.39–123.90 tok/s`** with a median of **`105.02 tok/s`**—**`3.72×`** the September 22 warm median (`28.20 tok/s`) and **`4.25×`** the October 4 warm median (`24.70 tok/s`)—while passing **`4/4`** graded tasks (`123.90 tok/s` on `T1` Tarjan SCC, `109.55 tok/s` on `T2` SEC schema JSON, `94.39 tok/s` on `T3` `8K` bugfix, `105.02 tok/s` on `T4` cached follow-up, and `101.36 tok/s` on `T5` `32K` math reasoning).

The `~4×` gap came from treating `12 GB` VRAM allocation as an explicit layout budget rather than a generic layer split. In `Strata 0.4.0` lossless (`data/abc_results_sanitized.json`, `arm_b_040_lossless`), the engine planar-repacked `91` native `Q8_0` dense matrices in place (`793.6 MiB`, `+0.0 MiB` extra VRAM), pinned `32,768` of `131,072` QSA attention cells per layer in GDDR7 with the remaining K/V state in `1.55 GiB` of pinned DDR5 RAM, expanded the GPU expert cache from `1,872` slots (`3.60 GiB` on `0.1.48`) to `2,285` pure `IQ4_XS` slots (`4.39 GiB` on `0.4.0` lossless), and overlapped PCIe `fetch_blobs` transfers with resident VRAM expert groups (`STRATA_FETCH_FORK=1`). That layout raised decode expert-cache hit rates from `37.7%–70.1%` on `0.1.48` to `70.8%–83.4%` on `0.4.0` lossless (`9.7%–20.0%` read over PCIe) while keeping `676–784 MiB` of VRAM free across `1`–`6`-token MTP verification windows (`11,170 MiB` steady / `11,590 MiB` peak VRAM, `0.0 MiB` `VmSwap`).

---

## 5. Prefix Caching (`8.64 s -> 0.42 s`) and What `60K` Context Costs

Single-turn decode tok/s hides the dominant latency in real coding-agent loops, where every tool call re-sends the entire conversation history plus only a few hundred new tokens. Tasks `T3` (`15,567` prompt tokens, cold) and `T4` (`15,770–15,813` prompt tokens, follow-up turn reusing the conversation prefix) measured exact KV prefix reuse across all three Strata arms (`Figure 2A`):

- **`0.1.48` baseline:** `8,149.38 ms` (`8.15 s`) on Turn 1 -> **`435.09 ms` (`0.44 s`)** on Turn 2 (**`18.7×` faster**).
- **`0.4.0` lossless:** `8,640.55 ms` (`8.64 s`) on Turn 1 -> **`420.97 ms` (`0.42 s`)** on Turn 2 (**`20.5×` faster**, `37,494.24 tok/s` effective prompt rate).
- **`0.4.0` `"nitrous"`:** `8,206.70 ms` (`8.21 s`) on Turn 1 -> **`458.46 ms` (`0.46 s`)** on Turn 2 (**`17.9×` faster**).

Strata kept `32,768` of `131,072` cells per QSA attention layer resident in GDDR7 and placed the remaining `int8` K/V state in `1.55 GiB` of pinned DDR5 RAM, recording a **`100.00%`** VRAM block-read hit rate (`0.0 MiB` spilled back from RAM) across those `15.8K` turns.

When context is genuinely uncached, PCIe and GPU prefill compute set a linear wait time (`Figure 2B`). On `T5_32k_thinking` (`59,945` prompt tokens), `0.4.0` lossless read the prompt at **`2,637.10 tok/s`** for a **`22.73 s`** (`22,731.39 ms`) time to first token and passed the math check; `0.1.48` baseline read at **`2,186.87 tok/s`** (**`27.41 s`**, `PASS`); `"nitrous"` dropped to **`1,843.85 tok/s`** (**`32.51 s`**) and failed the math check.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig2-kv-prefix-and-long-context-dark.svg">
  <img src="figures/fig2-kv-prefix-and-long-context.svg" alt="Figure 2: KV prefix caching cutting 15.8K turn-2 wait from 8.64 s to 0.42 s (20.5x) and 59,945-token prompt reading" width="1200" height="780">
</picture>

---

## 6. When "Faster" Modes Lose — `"Nitrous"` `AW-QTIP-64`, Evicted GPU Experts, and Zen 5 AVX-512 Assembly

Three separate experiments tested optimizations that sounded like guaranteed wins on paper and proved why every mode on a `12 GB` card must be verified against both speed and accuracy (`Figure 3`).

### 6.1 Strata's `"Nitrous"` (`AW-QTIP-64`) Mode Was Slower on `5/5` Tasks and Failed `32K` Math
In `abc_results.json`, `arm_c_040_nitrous` packed `592` Tier-1A `IQ4_XS` slots (`1.14 GiB`) plus `2,248` Tier-1B `AW-QTIP-64` compressed slots (`3.06 GiB`) to fit `2,840` total expert slots in VRAM (`+555` more slots than `0.4.0` lossless's `2,285` pure `IQ4_XS` slots). Despite holding more slots, `"nitrous"` ran **slower on every single task**: `97.56` vs `123.90 tok/s` (`T1`), `92.97` vs `109.55` (`T2`), `83.00` vs `94.39` (`T3`), `91.13` vs `105.02` (`T4`), and `85.55` vs `101.36 tok/s` (`T5`)—a range of **`83.00–97.56 tok/s`** (median **`91.13 tok/s`**) against lossless's `94.39–123.90 tok/s` (`105.02` median). Engine cache logs explained why: effective GPU expert-cache hit rates fell from **`70.8%–83.4%`** (`9.7%–20.0%` PCIe fetches) in lossless to **`51.5%–63.3%`** (`21.6%–26.8%` PCIe fetches) under `"nitrous"` while paying `AW-QTIP-64` decompression overhead. Worse, `"nitrous"` failed `T5_32k_thinking` (**`math32k_pass = false`**), whereas both baseline and lossless passed `4/4` graded checks.

### 6.2 Photon (`GLM-5.3-Flash` / Maya): Adding a `717 MB` External Drafter Made Inference Slower
On the separate **Photon** project ([`pb-commits-it/photon`](https://github.com/pb-commits-it/photon), `GLM-5.3-Flash` `88.2 GB` MoE on **Peasant Smith's** `@PeasantSmith` [Project Maya](https://github.com/mw00/project-maya) `v1.1.83`), `8`-thread Zen 5 AVX-512 assembly (`54.8 GB/s` released Photon host-DDR5 figure), zero-disk RAM tiering (`pswpout_delta = 0`), and a `492 MB` prefill VRAM loan (`26.7 GB/s` over PCIe 4.0 x16) lifted pure decode from `3.31–3.95 tok/s` stock to **`24.24–25.76 tok/s`** (median `25.00 tok/s`). Testing speculative drafters in `photon_fast_results.json` exposed the zero-sum `12 GB` VRAM trade: the model's built-in **`NextN`** MTP head kept **`682` hot experts** (`4.52 GB`) on the GPU and averaged **`21.79 tok/s`** (`21.8 tok/s`) end-to-end (`22.71`, `22.43`, `22.58`, and `10.82 tok/s` across the four shootout prompts), whereas loading the external **`DFlash2`** drafter consumed **`717 MB`** of VRAM, **evicted `136` hot GPU experts** (down to `546` experts / `3.62 GB`), drove host-RAM expert fetches up from `56.6–63.0/tok` to `70.5–111.2/tok`, and dropped mean end-to-end speed to **`15.14 tok/s`** (`15.1 tok/s`; `18.43`, `19.17`, `10.46`, `8.90 tok/s`). **`NextN` was `44%` (`+43.9%`) faster than `DFlash2`**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig3-nitrous-and-drafter-tradeoffs-dark.svg">
  <img src="figures/fig3-nitrous-and-drafter-tradeoffs.svg" alt="Figure 3: Nitrous AW-QTIP-64 slower on 5 of 5 tasks and failing T5 32K math on Strata, and NextN beating DFlash2 by +43.9% on Photon" width="1200" height="780">
</picture>

### 6.3 Strata Photon (`pb-commits-it/strata-photon` & `0.23.0` Build): `+14%` Long-Prompt Reading, Lower Uncontrolled Decode Median
For `Qwen 3.8 Flash Next` on Strata, I wrote a `~760`-line original kernel/runtime patch (ported cleanly as `~1,300` added C++/ASM lines onto upstream [`Niko1221/Strata`](https://github.com/Niko1221/Strata) `v0.2.15` at `c775728` in [`pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon)) covering `2`-plane D8/E8 AVX-512 VBMI codebook lookups, a dedicated Zen 5 `zen5_iq_gu_2r_nb_nt1_4_asm` fused gate+up assembly microkernel verified at **`0.000 ULP`** on startup, `AMD MONITORX/MWAITX` (`24,000`-cycle) worker parking, and closed-loop `/sys/class/hwmon` NVMe shard thermal pacing + `POSIX_FADV_DONTNEED`. In contrast, the preserved November 23–28 multi-day serving logs (`2,051` requests) ran that `~760`-line patch inside an experimental `0.23.0` runtime branch that also carried unpublished third-party changes, so the throughput figures below reflect that combined `0.23.0` build rather than the standalone patch in isolation. Comparing those five days against the prior `0.4.0` deployment (`1,325` requests, Nov 22–23) shows why real-use logs require disciplined reporting:

- **Long-prompt reading (`read >= 4,096` tokens):** median rose from **`2,385 tok/s`** (`2,384.7`, `n = 247`, peak `2,709.7`) on `0.4.0` to **`2,708 tok/s`** (`2,707.6` lower median / `2,709.35` midpoint, `n = 156`, peak `3,186.3`) on that `0.23.0` Strata Photon build—**`~14%` faster** (`+13.5%` to `+13.6%`).
- **MTP draft acceptance:** **`68.3%`** (`68.25%`, `922,245 / 1,351,223`) vs **`66.3%`** (`66.28%`, `595,106 / 897,919`).
- **Uncontrolled real-use decode (`gen >= 128` tokens):** the `0.23.0` build's median was **`75.4 tok/s`** (`p10–p90: 68.0–86.6 tok/s`, `n = 1,864`), **lower** than `0.4.0`'s **`85.8 tok/s`** (`p10–p90: 77.5–100.1 tok/s`, `n = 1,217`). Because the two multi-day periods served different context lengths and workloads, it is not a controlled A/B test, and it certainly does not support claiming a decode speedup.

---

## 7. What Overheated — `161` Media Errors at `1%` Wear, `POSIX_FADV_DONTNEED`, and `131,705` Thermal Samples

On November 3, `smartctl` on the machine's **one unheatsinked 2 TB NVMe SSD** (`115 TB` data units read, `21.9 TB` written, `61` unsafe shutdowns) reported **`161` Media and Data Integrity Errors at `1%` Percentage Used**. Two SMART lines right below that count constrain what an honest post-mortem can claim: `Warning Comp. Temperature Time: 0` (against the controller's `100 °C` warning threshold) and `Critical Comp. Temperature Time: 0` (`110 °C` critical threshold). Because the controller never logged time at or above `100 °C`, heat **cannot** be claimed as the proven cause of those `161` media errors. Still, pushing an unheatsinked drive to `75.85 °C` during the September 22 swap spill—and up to a released **`84.9 °C`** unpaced shard-load excursion on Photon before thermal pacing was added—was an obvious operational risk that needed to stop, and I addressed it in software without adding a heatsink (`Figure 4`; the `75.0–78.9 °C` readings discussed below are post-guard Strata Photon samples below its `80.0 °C` soft-pace threshold).

The software fix combined two mechanisms: evicting cold GGUF/shard pages from the Linux page cache immediately after arena ingest via `posix_fadvise(..., POSIX_FADV_DONTNEED)` so shard reads cannot push anonymous pages into swap, and polling `/sys/class/hwmon` composite NVMe temperature inside a closed-loop hysteresis pacer. Without `POSIX_FADV_DONTNEED`, reading a `46.84 GiB` or `88.2 GB` checkpoint through buffered file I/O fills `64 GB` DDR5 with clean file-backed pages alongside the pinned host expert arena; as soon as KV buffers or desktop processes allocate memory, the kernel reclaims anonymous pages onto NVMe swap while simultaneously reading cold shards, compounding both write amplification and controller heat. Dropping those file-cache pages chunk by chunk during load keeps host `MemAvailable` safely above the runtime's **`2,048 MiB`** low-memory safety floor, while `AMD MONITORX/MWAITX` parks the `7` worker threads on physical cores `1–7` (`24,000` cycles, host thread on core `0`) between decode phases.

On **Photon (`GLM / Maya`)**, where `88.2 GB` shard loading stresses flash heavily, configuring pacing at `72.0 °C` (`72.5 °C` max; `69.5 °C` on the initial dual-lossless run) **held every optimized run under its cap with pacing**: across five shootout runs, peaks stayed at **`68.85–71.85 °C`** (`68.85 °C` with `29.2 s` paced on `run1_dual_lossless`; `71.85 °C` with `23.6 s`, `94.3 s`, `83.5 s`, and `78.9 s` paced across `armA`, `armB1`, `armB2`, and `armB3`). Across **`1,536` live `128K` requests** on November 27–28, four guard intervals paced for `72,375 ms`, `51,450 ms`, `1,050 ms`, and `97,075 ms`—**`222.0 s` (`221,950 ms`) total paced**—holding the drive to a **`70.85 °C`** peak against a `71.5 °C` cap.

On **Strata Photon (`Qwen / Strata`)**, configured with a `72.0 °C` arena-load cap (`12 ms` chunk sleep), `80.0 °C` runtime soft-pace threshold, and `84.0 °C` hard stop, the five-day trace (`Nov 23–28`, spanning **`114.9 h`** / `114.89 h` with **`77.6 h` of active `5`-minute bin coverage** across **`931` bins** and **`131,705` samples** at **`~2.1 s`** active sampling cadence; prior `0.4.0` logged `57,889` samples at `61.9 °C` median, `69.9 °C` p95, `77.9 °C` peak, `0.2%` `>= 75.0 °C`) recorded a **`61.9 °C`** (`61.85 °C`) median, **`68.9 °C`** (`68.85 °C`) 95th percentile, and **`78.9 °C`** (`78.85 °C`) peak (`L4606`). Only **`54` samples (`0.04%`)** reached `>= 75.0 °C`, **`0` samples** reached `80.0 °C` or `84.0 °C`, and **`0` thermal stops** occurred (`4` stops fired cleanly on `MemAvailable < 2,048 MiB`, plus `5` deliberate `SIGTERM` restarts). Strata Photon **stayed under its cap without needing to slow down**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig4-nvme-thermal-trace-dark.svg">
  <img src="figures/fig4-nvme-thermal-trace.svg" alt="Figure 4: 5-day 131,705-sample NVMe thermal trace across 931 bins (77.6 h active in 114.9 h) on Strata Photon and active closed-loop pacing on Photon" width="1200" height="780">
</picture>

---

## 8. Reproducing the Figures & SHA-256 Verification Ledger

Every sanitized timing series, `5`-minute thermal bin (`data/nvme_thermal_5day_bins.csv`), deterministic figure builder, and automated consistency/hygiene check is included in this MIT repository:

```bash
python3 scripts/build_figures.py
python3 scripts/verify_provenance.py
python3 -m pytest -q
```

Companion code repositories:
- **Strata Photon (`Qwen 3.8 Flash Next` — a `~760`-line original kernel/runtime patch, ported cleanly as `~1,300` added C++/ASM lines onto upstream `v0.2.15` of Niko Veit's `@coldniko` Strata):** [`github.com/pb-commits-it/strata-photon`](https://github.com/pb-commits-it/strata-photon)
- **Photon (`GLM-5.3-Flash` patches on Peasant Smith's `@PeasantSmith` Project Maya):** [`github.com/pb-commits-it/photon`](https://github.com/pb-commits-it/photon)

| Primary Raw Source Artifact | Bytes | Lines | Full SHA-256 Digest | Stories |
|---|---:|---:|---|---|
| `logs/llama-qwen36.log` | `2,229` | `22` | `314c6c7fedd6569cefa3e434dd46c9e76464f800415f5b6746659ce2c6052502` | `11` |
| `logs/llama-qwen36-moe.log` | `53,153` | `456` | `d2b1b1a698ac4aa0ba0fe719870176ddb6f2c6c2100f9595cdd1df93e7ceca45` | `11` |
| `logs/llama-qwen36-moe-ctx.log` | `116,922` | `1,011` | `ce70cc585d125a43cfcd20d143a317bb8a8f3ef810b381f2664e8bde461f2e8b` | `11` |
| `logs/llama-qwen36-moe-ncmoe29.log` | `199,976` | `1,751` | `272af1bc2308e2bf19995ed7920ee69d582c8c4909e5da429501e0392c7f3845` | `11` |
| `flashnext-recovery/HANDOFF.md` | `6,599` | `121` | `9a9faa32b402a1f2c474a8e6305e2a409f5d072c3b9257ba2f975a06eee69acf` | `7` |
| `flashnext-recovery/embedding-validation.json` | `232` | `10` | `2a3b858e6406d8d71b99b4d31943451142ce5eb05ce2616a8a8fa650e227ae1a` | `8` |
| `flashnext-recovery/arena-validation.json` | `165` | `8` | `0cc94fb599ca226ba71185284d8b7b197e55bd91a881790d838934d21aebcb12` | `8` |
| `flashnext-recovery/optimization/baseline-io-summary.json` | `414` | `11` | `d50ad445549705350923f8010089cdcd2b80f0278628b838a66e0196ea203659` | `9` |
| `smart-nvme-20261103.txt` | `2,915` | `70` | `3d1e6e905947ecafe1d333262e963b1e07e836431af4de8cb48a7753c030e068` | `10` |
| `strata-040-bench/abc_results.json` | `27,475` | `325` | `7eb2559a1079eab29e9fca429a9df21e1b3ff7b15e00c5a8c73fb4cfc1a71a94` | `1, 2, 3, 4` |
| `strata-q8g-040/engine-128k.log` | `1,324,665` | `9,745` | `5b08702388461aed2fbb597f3378b0606a446ea7058270dc52119c222ea499e6` | `16` |
| `strata-q8g-0230/engine-128k.log` | `2,304,450` | `17,185` | `1decd2063ee77cb23fa995643e848851e93d9422b2e46ffc84462c942f5f79fe` | `16` |
| `strata-q8g-0230/runtime-telemetry-128k.jsonl` | `153,405,628` | `131,705` | `e0e5214917b700849970e05d7fe881f4e47fb95ad4a103e9cc9da64a52100cbf` | `10, 16` |
| `maya-glm53/photon_fast_results.json` | `15,406` | `279` | `cc0cf81eb36a330ced2691bb7c09cfc45788e080c4ed82d83cb429e069db12e5` | `5, 6` |
| `maya-glm53/engine-128k.log` | `4,700,197` | `41,883` | `03afd7fd4eb4955a8689357d050e213c4535503f880208d6afcb422867fb0297` | `6, 10` |
