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

The `.woff2` font files under `assets/fonts/` (and their base64-encoded `@font-face` embeds inside `figures/*.svg`) are **not** covered by the MIT License. Each font family is distributed under the **SIL Open Font License, Version 1.1 (`OFL-1.1`)**:

1. **Instrument Serif** (`assets/fonts/instrument-serif-latin-400-{normal,italic}.woff2`)
   - Copyright 2022 The Instrument Serif Project Authors (`https://github.com/Instrument/instrument-serif`)
   - License text: [`assets/fonts/OFL-Instrument-Serif.txt`](assets/fonts/OFL-Instrument-Serif.txt)

2. **Inter Tight** (`assets/fonts/inter-tight-latin-{400,500,600}-normal.woff2`)
   - Copyright 2022 The Inter Project Authors (`https://github.com/rsms/inter-tight`)
   - License text: [`assets/fonts/OFL-Inter-Tight.txt`](assets/fonts/OFL-Inter-Tight.txt)

3. **IBM Plex Mono** (`assets/fonts/ibm-plex-mono-latin-{400,500}-normal.woff2`)
   - Copyright 2017 IBM Corp. All rights reserved.
   - License text: [`assets/fonts/OFL-IBM-Plex-Mono.txt`](assets/fonts/OFL-IBM-Plex-Mono.txt)
