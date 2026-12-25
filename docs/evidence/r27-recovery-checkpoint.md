# R27 source recovery checkpoint (not a release)

The development cloud workspace reset twice on 24 December 2026. This
source checkpoint restores the complete R27 patch from a durable archive,
SHA-256 `410de3f1093232b51ea94f8741f9be9fff26a7a8daefbb812e8db0a5df67b540`,
against R26 commit `05def4d7035620640fe47b5587e93b96335187ab`.
Before the second reset, fresh rebuilt R27 core debug tests reported
856 passed, 0 failed, 11 opt-in ignores; native GPU regular tests 42
passed, 0 failed, 76 opt-in ignores; native WASM 64 passed, 0 failed.
Core, GPU, and WASM strict Clippy completed. Actual independent browser
controls reported 15 passed, 0 failed, including real configured-device,
configuration-observer and WebGL2 screenshots/diagnostics. The underlying
logs were not preserved before the second reset, so these are recorded
observations, not independently replayable release receipts.

The complete integrated release build and browser/package gates had not
been verified. Checked-in generated artifacts and inventory still refer
to R26 until rebuilt; this checkpoint deliberately does not claim release
readiness. The previous verified R26 PR remains intact. The hosted strict
Apple semantic witness introduced by R27 has not yet run successfully.
The same-scene comparison explicitly retains the failed 4096-instance
pixel gate; it is not a parity or performance claim against Three.js.
