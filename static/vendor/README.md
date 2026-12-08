# Vendored front-end dependencies

Copied here so that a built site is self-contained: it loads nothing from other servers and keeps working
offline, from an archive copy, or after a CDN changes. Versions are pinned; update them by hand.

| File | Package and version | Source | Licence |
|---|---|---|---|
| rdfstore_min.min.js | rdfstore 0.9.17 | https://cdn.jsdelivr.net/npm/rdfstore@0.9.17/dist/rdfstore_min.min.js | MIT |
| fonts/*.woff2, fonts/ibm-plex.css | @fontsource/ibm-plex-sans 5.3.0, @fontsource/ibm-plex-mono 5.3.0 (Latin and Latin Extended) | https://cdn.jsdelivr.net/npm/@fontsource/ibm-plex-sans@5.3.0/, https://cdn.jsdelivr.net/npm/@fontsource/ibm-plex-mono@5.3.0/ | SIL OFL 1.1 |
| (inline SVG icons in templates/entity.html) | ionicons 7.1.0 | https://cdn.jsdelivr.net/npm/ionicons@7.1.0/dist/svg/ | MIT |

Licence texts: `licenses/`. Checksums: `sha256sum -c SHA256SUMS`.
