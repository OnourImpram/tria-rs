# R41 exact corrected native skin normal evidence

These two untouched original diagnostic ZIPs are from the renderer lanes of the sole corrected native run [51725360620](https://github.com/OnourImpram/tria-rs/actions/runs/51725360620), exact helper `4f3f124821c8998c816ed80ce088a196384a6ec3` / tree `f125cd803a38923fa284ae892f335b9209899803`. The helper detached from its workflow-only child to corrected source `2dc9797f6ab28bcfef9e469e6612320314151ccf` / tree `b0c36a6fa728b1f1b294dea8580751c0fc8de442`, direct parent `71dbd9751874f5eb94763a9fd4f7e972f99d9e23`. All 109 exact source pins verified both before and after actual runtime. The helper contains the reviewed renderer execution fragment archived unchanged as `renderer-validation.sh`. Its SHA-256 is `0cdd3e17eba53dca9f6cb1319b8fa606c006a7c510654d53e90b42859766cde6`; exact helper workflow SHA-256 is `5f0eed6a6ca4350031eabbc2901b4b54a1af80f94028210261494224203817f9`.

| Actual renderer lane | Job | Artifact | ZIP bytes / SHA-256 | Actual captured exits |
|---|---:|---:|---|---|
| CPU | 159901596312 | 17825166458 | 29660 / `338a8841082ebe6e5d5dba79cd403e8602232271e0112a7191799e9a66ef6544` | 13/13 zero |
| Software Vulkan | 159901596633 | 17825366767 | 35096 / `1177934bba23276540c9518e9dd5ff624b2cae346ad9433ffa9bb9c2fe7f18e7` | 15/15 zero |

Both named renderer jobs succeeded. To avoid conflating independent workstreams, this evidence makes no claim that the entire multi-job workflow passed: the distinct SPZ asset lane reported a test-only Clippy failure, addressed separately.

The independently audited original baseline archives appear once in the sibling `r41-skin-normal-native-baseline` directory. Against that exact actual baseline, every corrected witness now matches the independently baked desired image (256 differing pixels before, zero after) and differs from the independently baked legacy image on all 256 pixels. The actual CPU Normal probe changed from [251,128,158,255] to [158,128,251,255], GPU from [251,127,158,255] to [158,127,251,255], PBR gray 91 to 166 on each backend. Both one-joint and two-joint same nonuniform blend pass. All 18 original CPU and 54 original GPU positive control semantic rows remain exact. Three actual software Vulkan modes: llvmpipe CPU adapter, Mesa 25.2.8, LLVM 20.1.2, Rgba16Float, Full 1×, Full 4×, Tier1 1×.

Full CPU library 101 passing tests (99 prior test names plus the two new bounded helper tests), GPU library 46 passing / 16 ignored (all previous 62 names), retained skin/morph/pick/culling/pose comparisons, R38 bound/degenerate tangent controls (9 CPU/27 GPU), R40 orthographic transparency (6+16 CPU/12+42 GPU), dual UV (18 constant/6 clipped controls across 3 actual modes), seven shader tests, six WGSL validations, 19 ES 3.00 lowered entry points, unchanged 9 locations/25 components and strict Clippy/fmt are present in the original captured logs. The original owner classifiers require their unchanged same-backend full image oracles. R38 and R40 prior semantic marker comparisons also remained exactly equal; this is not a claim of image-byte parity across all workloads or runs, physical GPU behavior, arbitrary skin transforms or performance.

## Independent audit

Both source and artifact lineage, outer provider bytes/digests, ZIP CRC/regular path inventory (37 members/36 internal manifest hashes CPU; 44/43 GPU), and all captured exits independently verified. The exact original R41 and R40 owner classifiers and complete corrected regression guard were re-executed offline against the untouched original logs. Each original JSON receipt, plus the complete regression guard's stdout, reproduced byte for byte; no additional native renderer was executed. The independent CPU and GPU JSON receipts are preserved beside this README. The source confirmed shadow, geometry, tangent, blending and layout scopes through existing named controls, not new broad claims.

The reproducible audit script uses the exact corrected source Git objects (and original helper YAML) and both archived originals. Obtain the helper file from its exact commit, not from a moving branch. From a repository containing the immutable source/helper Git objects:

```sh
git show 4f3f124821c8998c816ed80ce088a196384a6ec3:.github/workflows/r41-corrected-native.yml > /tmp/r41-corrected-exact.yml
for lane in cpu gpu; do
    python3 -B docs/evidence/r41-skin-normal-native-corrected/audit.py \
      . docs/evidence/r41-skin-normal-native-corrected "$lane" \
      /tmp/r41-corrected-exact.yml docs/evidence/r41-skin-normal-native-corrected/renderer-validation.sh
done
```

This is offline artifact verification, not a renderer replay; do not move existing release refs to reconstruct evidence. The original source-tested bytes are bound even if later unrelated test-only changes or generated package outputs are present.
