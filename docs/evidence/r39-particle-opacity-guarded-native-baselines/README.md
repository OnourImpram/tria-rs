# R39 particle-opacity guarded native baseline

These are original actual test-only receipts, not corrected renderer evidence.
The CPU control independently passes; the old native GPU behavior has a
guard-valid real defect. The hosted wrapper itself succeeds because it
requires a complete guarded-red or complete no-gap result rather than a
generic cargo failure.

- Exact tested common source `3bfd1795e5d2c843474b5c2f6d169a2cefe3a0e5`, tree `7c1d520f60fd7ade6941143da52e050afc9df4a6`,
  direct R38 final parent `69b8a755554b7fd90c144fede2c0e7d691866d0d`, test-only ten-path source
  with production unchanged.
- Workflow helper `c8bbf6932429ab70e357ea65708450fe66e427bb` tree `fb27ab2de5a18386ba5774e58424277348e121c7`, sole
  hosted [run 51700361048](https://github.com/OnourImpram/tria-rs/actions/runs/51700361048).
- CPU [job 159820019041](https://github.com/OnourImpram/tria-rs/actions/runs/51700361048/job/159820019041):
  original artifact 17815080822, 14385 bytes, SHA-256 `1b9d579373c4b8d098390acfab80dcc9c55e8f646b66978572cdd21041714572`.
- GPU [job 159820019011](https://github.com/OnourImpram/tria-rs/actions/runs/51700361048/job/159820019011):
  original artifact 17815011262, 16484 bytes, SHA-256 `03e9fabe9b039cd373845a5477f7757c4419cebc040c15bc3e6bee17719cb4c6`.

## Actual findings

CPU cargo exit 0, five valid opacity witnesses pass same-backend references,
and all 34 controls pass. Textured images match all pixels of the same
backend's analytic premultiplied references (256 covered pixels). Procedural
center references match exactly; actual and reference skirts intentionally
differ in some cases. CPU full depth array and worker-request 1 versus 4
color/depth controls pass. Alpha and sprite-factor center red 6, additive
center red 188.

GPU original cargo exit 101, exactly 15 blank-loss witnesses after all 102
compatibility controls and three unique actual software Vulkan adapter modes
pass, as predicted by the source. Every textured low-opacity image is blank
where the positive independent reference covers 256 pixels; every procedural
witness is blank where the corresponding same-backend center is positive.
In Full 1×, Full 4× MSAA and Tier1 1× the alpha/sprite-factor reference red
is 6 and additive reference red is 187 (not forced to CPU's 188). The named
terminal assertion alone fails, left 15/right 0, only after every guard.
The original classifier yields `confirmed_guarded_red`, not a compile,
adapter, coverage fixture or unrelated assertion failure.

Actual software adapter: llvmpipe CPU Vulkan, Rgba16Float HDR, Mesa pinned
by the archived lavapipe ICD. The guarded exact lower, zero, exact floor
(amplified), ordinary above-floor, radial, opaque occlusion and behind
controls pass. This is evidence for the specific valid finite particle
composed-alpha mismatch, not GPU physical hardware, browser, complete
procedural skirt parity, or general CPU/GPU image equivalence.

## Independent replay and original preservation

The two original ZIP byte lengths and provider SHA-256 hashes were checked
once, and their CRC, all regular portable unique member names and every
inner manifest hash independently verified (CPU 15 files / 14 hashes;
GPU 17 / 16). Both bind exact helper/source/tree/parent, ten SHA/Git blob
and mode pins, original guard bytes, actual exits, and complete row/adaptor
inventory. CPU 40 and GPU 121 structured raw markers exactly match the
independently fetched hosted logs. The unchanged strict classifier
reproduced each original JSON receipt byte-for-byte.

- CPU classification receipt SHA-256 `976594885eb8bfa54886cfabd87a22ee0efdf7d141dfc542dfbbfb6628a9aa94`.
- GPU classification receipt SHA-256 `4b6b42bfe4d2fbb7fa9db9d40c0d3168edd9eb1c85ca7730498bac95c5c0d00e`.
- Exact original owner guard SHA-256 `ad26e864d3f3882bae802919a9d945f8d782ecdf03d45f120ae54c8c9dff16bb`.

`independent-manifest.json` records both actual verdicts, artifact
identities, raw and receipt digests, toolchain, and exact marker records.
`independent-raw-audit.py` and `independent-audit-spec.json` reproduce the
independent archive replay without any renderer execution:

```sh
python3 independent-raw-audit.py tria-r39-render-cpu-baseline.zip 14385 1b9d579373c4b8d098390acfab80dcc9c55e8f646b66978572cdd21041714572 cpu < independent-audit-spec.json
python3 independent-raw-audit.py tria-r39-render-gpu-baseline.zip 16484 03e9fabe9b039cd373845a5477f7757c4419cebc040c15bc3e6bee17719cb4c6 gpu < independent-audit-spec.json
```

A later product correction must separately pass both actual named tests;
not yet asserted here. No production or reference change is represented
by this evidence-only object.
