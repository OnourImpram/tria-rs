# ADR 0007 — Shared frame and independent distribution

Accepted 2026-12-15. This supersedes the initial limitations described in ADRs 0002–0005.

The mutable stage compiles to an owned frame shared by the CPU rasterizer and wgpu backend. The graph plans hazards and scratch lifetimes. The renderer manages screen and shadow attachments. The original NDC triangle method remains available for diagnostics. Normal frame rendering clips in homogeneous coordinates and interpolates attributes with perspective correction.

Use a separate lockfile for device dependencies and another for the Studio application. Pin wgpu 24.0.5 and wasm-bindgen 0.2.105 to the combination used by the native and browser checks. Version changes require shader, loss, surface transfer and readback tests. The packaged HTML contains the actual compiled WebAssembly module.

Retain all three lockfiles. The offline bundle additionally stores registry sources and their checksums. External tools such as rustup, wasm-bindgen CLI, Python, Playwright, browser binaries and OS support libraries are installed separately. A smaller source-only distribution can be built by omitting the vendor option to the packaging script.
