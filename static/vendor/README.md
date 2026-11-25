# Vendored front-end dependencies

Copied here so that a built site is self-contained: it loads nothing from other servers and keeps working
offline, from an archive copy, or after a CDN changes. Versions are pinned; update them by hand.

| File | Package and version | Source | Licence |
|---|---|---|---|
| bulma.min.css | bulma 1.0.4 | https://cdn.jsdelivr.net/npm/bulma@1.0.4/css/bulma.min.css | MIT |
| chart.umd.min.js | chart.js 4.6.2 | https://cdn.jsdelivr.net/npm/chart.js@4.6.2/dist/chart.umd.min.js | MIT |
| chartjs-plugin-datalabels.min.js | chartjs-plugin-datalabels 2.0.0 | https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.0.0/dist/chartjs-plugin-datalabels.min.js | MIT |
| vis-network.min.js | vis-network 10.1.5 (standalone UMD) | https://cdn.jsdelivr.net/npm/vis-network@10.1.5/standalone/umd/vis-network.min.js | MIT (dual Apache-2.0/MIT) |
| rdfstore_min.min.js | rdfstore 0.9.17 | https://cdn.jsdelivr.net/npm/rdfstore@0.9.17/dist/rdfstore_min.min.js | MIT |
| fonts/*.woff2, fonts/atkinson-hyperlegible.css | @fontsource/atkinson-hyperlegible 5.1.1 | https://cdn.jsdelivr.net/npm/@fontsource/atkinson-hyperlegible@5.1.1/ | SIL OFL 1.1 |
| (inline SVG icons in templates/entity.html) | ionicons 7.1.0 | https://cdn.jsdelivr.net/npm/ionicons@7.1.0/dist/svg/ | MIT |

Licence texts: `licenses/`. Checksums: `sha256sum -c SHA256SUMS`.
