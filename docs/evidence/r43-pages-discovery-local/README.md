# R43 Pages discovery: local preview proof and screenshot provenance

This is an exact, scoped local browser proof of the R43 site discovery changes, before the full R43 source integration and independently rebuilt hosted Pages candidate. It contains report and screenshot provenance only, not duplicate screenshots or the reused Studio HTML.

## Source and preview

The tested base is merged main `3793ab7149d50dbcf3ca07986e700577ff80d0aa` (tree `1cc68b55fdf1850c744e3a3cfe5edd992e240ad9`). The four-path original patch adds progressive scene search/topic filters, per-scene exercises and source documentation links, a grouped resource index, and strict browser tests. The separate three-hunk accessibility patch changes only the landing stylesheet: reduced-motion transitions/animations disabled, and two new control boundary declarations strengthened. The associated source blob/SHA maps are in `screenshot-provenance.json`. No engine behavior, asset picture, Studio template, package artifact or new runtime dependency changed in this local site work.

The local HTTP preview at a repository subpath reused the exact already published current-main Studio HTML, 3,194,670 bytes, SHA-256 `84eab0e81832f0c308705894b9a8185283964675e6352fa79457065a319da71d` (successful main Pages run [51750932099](https://github.com/OnourImpram/tria-rs/actions/runs/51750932099)). The exact current-main template, node editor and notices substitutions matched the complete deployed HTML, and the embedded WASM gzip was independently validated (SHA-256 `82ba5db5c7046a3c2f18dbc0586dc0aa33553446bb5e46412d1928b40098358a`). The two local previews differ only in `landing.css`; exact static source/output hashes appear in the two preview provenance files. This is not a newly compiled R43 Studio binding.

## Actual controls

Both local runs on Chromium 158.0.8127.0 passed desktop 1440 and mobile 390 widths, all ten original gallery images and exact deep links, topic filtering, case-insensitive combined and alias search, empty/reset, shareable URL reload, per-scene exercise and resource link controls. Both retained the existing quickstart tabs, real CPU/WASM iframe and pixel proof, physics deep link, legacy root CPU forwarding and strict HUD isolation. With JavaScript disabled, all ten cards and twenty direct image/live links remained available. Both reports have zero page errors, external requests and HTTP failures.

A separate actual keyboard and URL review verified accessible search and topic names, Tab/Space/Enter, native guide disclosure and the next guide link, reset focus, no layout for hidden cards, no-JS disclosure, retained unrelated query/hash state, untrusted markup remaining plain input, no injected DOM, fallback for unknown topics, and a 120-character URL query bound. It identified the original new control border contrast of approximately 2.54:1 against paper and a reduced-motion transition interaction. After the narrow correction the unselected input and topic borders measured 4.96:1 at both widths, transitions were 0 seconds, animation was none, and the immediate reset selected visual state was correct. The complete original and corrected accessibility receipts remain separate. These are specific checks, not a full accessibility conformance audit.

All twelve screenshots from each browser run were independently enumerated against their raw browser receipt, checked for exact size/SHA-256, and decoded/verified as PNG: 24 actual captures total. In this compact provenance-only directory their exact dimensions, lengths and digests are listed, not their PNG bytes. The user-facing filter captures are the desktop and mobile `*-gallery-filter.png` entries. No image was generated or altered for these proofs.

## Reproduction boundary

The browser test source is `scripts/test_pages_browser.cjs` in the site patch. The local setup used unchanged previously published Studio bytes to exercise the site interactions in a real browser, without claiming a fresh source-to-WASM compile. An eventual integrated candidate must run the normal fresh `scripts/build_pages.py`, existing 8 MiB Studio gate and complete hosted Pages browser/quality controls independently.
