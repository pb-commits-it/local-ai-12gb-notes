# Third-Party Notices & Font Licenses

Repository prose, sanitized datasets (`data/`), verification tests (`tests/`), and figure-generation scripts (`scripts/`) in `local-ai-12gb-notes` are licensed under the [MIT License](LICENSE) (`Copyright (c) 2026 Paul E. Bergeron`).

---

## 1. Upstream Inference Engine Credits (Referenced in Benchmarks & Writeup)

No source code or model weights from upstream inference engines are redistributed in this repository; all benchmark and telemetry series credit their respective open-source engine authors:

- **Strata** (`https://github.com/Niko1221/Strata`)
  - Author: **Niko Veit** (`GitHub: Niko1221`, X: `@coldniko`) and the Strata contributors
  - Upstream License: MIT License (`Copyright (c) 2026 Niko1221 and the Strata contributors`)
  - Companion standalone patch fork: `https://github.com/pb-commits-it/strata-photon` (layered on `Niko1221/Strata` `v0.2.15`, commit `c77572806996349b49995e4f98d41b5294d36a21`)

- **Project Maya** (`https://github.com/mw00/project-maya`)
  - Author: **Peasant Smith** (`GitHub: mw00`, X: `@PeasantSmith`)
  - Upstream License: MIT License (`v1.1.83`)
  - Companion patch repository: `https://github.com/pb-commits-it/photon`

---

## 2. Bundled & SVG-Embedded Font Software (`SIL Open Font License 1.1`)

The `.woff2` font files under `assets/fonts/` (and their base64-encoded `@font-face` embeds inside `figures/*.svg`) are **not** covered by the MIT License. Each font family is redistributed without local modification under the **SIL Open Font License, Version 1.1 (`OFL-1.1`)**:

1. **Instrument Serif** (`assets/fonts/instrument-serif-latin-400-{normal,italic}.woff2`)
   - Copyright 2022 The Instrument Serif Project Authors (`https://github.com/Instrument/instrument-serif`)
   - Distribution provenance: unmodified Latin WOFF2 binaries (`Version 1.000`) from Google Fonts / `@fontsource/instrument-serif`
   - License text: [`assets/fonts/OFL-Instrument-Serif.txt`](assets/fonts/OFL-Instrument-Serif.txt)

2. **Inter Tight** (`assets/fonts/inter-tight-latin-{400,500,600}-normal.woff2`)
   - Copyright 2022 The Inter Project Authors (`https://github.com/rsms/inter-tight`)
   - Distribution provenance: unmodified Latin WOFF2 binaries (`Version 3.004`) from Google Fonts / `@fontsource/inter-tight`
   - License text: [`assets/fonts/OFL-Inter-Tight.txt`](assets/fonts/OFL-Inter-Tight.txt)

3. **IBM Plex Mono** (`assets/fonts/IBMPlexMono-{Regular,Medium}.woff2`)
   - Copyright © 2017 IBM Corp. with Reserved Font Name "Plex" (`https://github.com/IBM/plex`)
   - Distribution provenance: unmodified official upstream WOFF2 release binaries from `@ibm/plex-mono@2.5.0` (`ibm-plex-mono.zip` SHA-256 `6d23f01257663d8cc49a0d64c22ced630b79e0e2a0ac08a0da86e9a38bbc481c`)
   - License text: [`assets/fonts/OFL-IBM-Plex-Mono.txt`](assets/fonts/OFL-IBM-Plex-Mono.txt)

### Bundled WOFF2 SHA-256 Provenance Table

| File | Upstream distribution | Version | Bytes | SHA-256 |
|---|---|---|---:|---|
| `assets/fonts/IBMPlexMono-Medium.woff2` | `IBM/plex` `@ibm/plex-mono@2.5.0` | `2.5.0` | 50,400 | `33faf307fa6031fb4062276d7320a6d632de890cbb347576fd80cfa01077bc25` |
| `assets/fonts/IBMPlexMono-Regular.woff2` | `IBM/plex` `@ibm/plex-mono@2.5.0` | `2.5.0` | 49,248 | `ba204497f16b6d334cee9d1e963a831b73e3a56e1d6300a8489d18df7214b350` |
| `assets/fonts/instrument-serif-latin-400-italic.woff2` | Google Fonts / `@fontsource/instrument-serif` | `Version 1.000` | 22,128 | `5a51946dfffa82972bc98745359c46761515641fda557c25116459a9f83da4a7` |
| `assets/fonts/instrument-serif-latin-400-normal.woff2` | Google Fonts / `@fontsource/instrument-serif` | `Version 1.000` | 21,032 | `5eb09b5ac0e28b67c2f041c8ba6d244604ca0c0980d65912ab2d47fed84ddc31` |
| `assets/fonts/inter-tight-latin-400-normal.woff2` | Google Fonts / `@fontsource/inter-tight` | `Version 3.004` | 22,016 | `6f32da94d4f26e98cb6ccd97034d306aa38945322c816f54a93c7d15dc0905b8` |
| `assets/fonts/inter-tight-latin-500-normal.woff2` | Google Fonts / `@fontsource/inter-tight` | `Version 3.004` | 22,616 | `6c0019f88d5bc179f2c972998ed8c14e779254566da9081c5e29f364a0a0aeb6` |
| `assets/fonts/inter-tight-latin-600-normal.woff2` | Google Fonts / `@fontsource/inter-tight` | `Version 3.004` | 22,660 | `db1a039d03ed646ef6a899f9ff92bf2f6fe382a49f1b0992066e85caf88b5be9` |
