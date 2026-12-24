# R33 opt-in standalone texture URL transport

R32 documented that standalone texture URL loads kept the previous
transport behavior. This is an additive feature, not a defect in the
previous two-argument contract. Existing two-argument loads remain
unchanged. A separate optional transport argument supplies a caller signal
and source byte cap, using the model transport's existing bounded read and
cancellation machinery. Image decoding itself cannot be aborted; a bitmap
that finishes after cancellation is closed exactly once and not uploaded.
The source cap is for fetched bytes before image decoding, not decoded
dimensions or peak process memory.

The exact test-first fixture uses live CPU and asset-enabled WASM engines,
finite in-memory Response streams, synthetic bitmap objects and a safe live
raw texture upload spy. Legacy image bytes/pixels/cleanup/HTTP controls
passed before the feature existed. Baseline run 51644291908 / job
159634314210, artifact 17791991729, reported 2 named legacy positives and
12 precise expected opt-in failures (exit 1), classified as a guarded feature
baseline. Its original combined baseline ZIP is kept once in the integrated
R33 baseline evidence, referenced by the receipt rather than duplicated.

The correction at `2c7f64246e877214934b736752bc1e48cbd1c545`
preserves the legacy path, separates transport options from material
options, and tracks bitmap acquisition independently of the abort race.
This closes already-acquired or late successful bitmap results exactly once,
including when abort wins between promise fulfillment and consumer
continuation. Cancellation before the synchronous upload rejects rather
than allocating a texture; legitimate earlier commits are not described as
cancelled. Existing native/WASM ABI and generated modules are unchanged.

The first corrected actual hosted run 51645225873 / job 159637397260
passed the TypeScript declaration build, both strict compile-only public
option consumers (Bundler and NodeNext) and **all 153 actual scoped runtime
tests**, including all 14 new cases. The overall helper failed because its
two unchanged retained-suite inventory expectations were off by one:
image scratch 4 versus actual 5 and pixel dimensions 6 versus actual 7.
The final source/runtime-after check was skipped. The original first-run
artifact is preserved, not relabeled as a successful workflow.

The second helper corrected only those inventory counts, total, and the
temporary branch suffix; the product source and every test/gate otherwise
remained identical. Actual run 51645472129 / job 159638217018 passed the
entire scoped workflow: strict TypeScript 6.0.2, both compile-only public
option consumers and declaration documentation checks, 14/14 new cases
plus 139 unchanged model/GLB, texture, owner and documentation controls,
**153/153** with zero failures, skipped, cancelled or todo. Node was
24.22.3, and the exact prior R32 dual WASM/source binding (208 source
files, 11 generated outputs) matched before and after.

Both original corrected-run ZIPs are included here once. The independent
byte audit verified all 48 manifest digests in the 49-member first ZIP
and all 51 in the 52-member second ZIP, along with each original TAP exit
and test summary. Their provider hashes and complete per-suite receipt are
in `receipt.json`. This is actual scoped runtime and TypeScript evidence,
not a real browser/decoder/GPU test, a leak measurement, or final
integrated R33 release or installed-package verification.
