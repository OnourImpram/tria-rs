# R28 scoped hosted evidence, before formatting-only integration

These are original build/test log contents and the npm package report from
the exact GitHub Actions artifacts, whose complete ZIP SHA-256 digests
were independently checked. Stored log copies strip trailing whitespace
and extra terminal blank lines only; original and stored hashes/lengths
are listed in log-receipt.json. The verified original artifacts remain
the source of unnormalized bytes.

- Native corrected source candidate `cfaa5224e7356f05ef912680dec358a8746ab22f`,
  run 51591043690. Physics job 159456193363 artifact 17768469783
  SHA-256 `2387361f902a5eb55b9881c4e138b478b4fbd8815dbdb9735619ca5423078af2`.
  Both debug and release scoped suites report 288 passed, five ignored,
  zero failed per profile, including the new three public regressions,
  existing support, stack and candidate oracle controls. Clippy passed.
  The overall job failed only formatting; exact logged rustfmt changes
  are applied to the integrated candidate, whose full gates remain pending.
- Render/shader job 159456192988 artifact 17770122406 SHA-256
  `96b66c354fa67db267cf0150a2d1f608ea881b7f5da9ba0079b90a0c569d4ce8`.
  Five actual CPU and fifteen actual software Vulkan image cases passed.
  Twenty-four actual full/downlevel lexical pixel comparisons were exact,
  intentional positive control differed 1,088 pixels, wrong entry was
  rejected. Existing shader cache, renderer tests and strict Clippy
  passed. The overall job failed only formatting. Ordinary GPU suite
  had opt-in ignored tests; not a claim of full actual GPU suite here.
- SDK/package candidate `dc0feee5c2f5cef32e841ca36e93084f44029798`,
  run 51590026363/job 159452852319 artifact 17770480274 SHA-256
  `500ffbcf875a8dfa77b5afa4e5f60165fbdc739b82fdb1c825337cd71baa586b`.
  This job passed 242 SDK tests, strict installed Bundler/NodeNext types,
  61 actual package files, fixture-free CPU first-use and ribbon.
  Tarball SHA-256
  `e0c81e5d6d6c58b56dd5800a493d8a446df847d25107e102d194af0b2d084f45`,
  2,358,272 compressed bytes; 7,311,939 unpacked bytes. The tarball
  itself is not duplicated here. Its per-file report is reproduced.
  That SDK run used R27 fresh WASM, before the native R28 changes.

The integrated R28 source includes the exact pure formatting changes and
combines these independently scoped fixes. These receipts are not a
substitute for freshly compiled R28 and integrated cross-platform gates.
Nothing here claims physical-device, universal rendering, Three.js API,
or throughput parity; the GPU proof is actual software Vulkan.
