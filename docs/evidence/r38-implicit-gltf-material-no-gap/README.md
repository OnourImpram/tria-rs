# R38 implicit glTF material: observed no gap

The proposed defect is disproven. This lane retains a useful regression test and its actual evidence, not a product correction.

Published glTF 2.0 requires the default material when a primitive omits its material index; the default metallic and roughness factors are both 1. [Specification](https://github.com/KhronosGroup/glTF/blob/8e798b02d254cea97659a333cfcb20875b62bdd4/specification/2.0/Specification.adoc#default-material), [PBR schema](https://github.com/KhronosGroup/glTF/blob/8e798b02d254cea97659a333cfcb20875b62bdd4/specification/2.0/schema/material.pbrMetallicRoughness.schema.json). Source inspection originally missed the existing R5 implicit-material resolution in `crates/tria-assets/src/gltf/mod.rs` (blob `4a63d567338f581b44d1cc7bcf7425ade156b866`): after geometry decoding and validation of authored references, it appends one glTF default material and assigns it to primitives lacking a material reference. This also preserves authored material indices. The native renderer's distinct default is not used for an omitted glTF material. A genuinely unspecified generic/OBJ material keeps its native fallback (metallic 0, roughness 0.55).

## Original native diagnostic (wrong positive oracle)

- Source `58eaa7fb9463174b0f5016a80c0ca83383078588`, tree `53d497e44c8118fd09dfbd5014df9d9d7f082819`, original fixture blob `04c04d3496c33f463c4d29a724af684160cb2867`.
- [Run 51689153188](https://github.com/OnourImpram/tria-rs/actions/runs/51689153188), job 159783043097, artifact 17810032112. Native exit 101, seven passed and one failed. The strict classifier correctly returned `inconclusive`. All five originally hypothesized failure tests actually passed: JSON, GLB, filter-aware parsed import, covered CPU PBR frame equivalence, and exported GLB factor equivalence.
- The one positive control incorrectly asserted `source.materials.is_empty()` at fixture line 192, despite the existing implicit-material insertion. It was an oracle error, not a library regression. Preserve [the exact original native archive](native-v1-inconclusive.zip), 8,214 bytes, SHA-256 `4f3e93190b2d5b4eacee1a23dbe3fe354f86a73c978059972d57230b833571f7`.

## Corrected test-only oracle (actual native no gap)

- Source-only test correction `6a46762b8fe26465a9b886227fb7d743009e9da3`, tree `521c34568d51e20d3bb277a0dc2218ed8ac0b6f4`. Only the mistaken positive control changed. It now checks the one appended glTF default material, assignment Some(0), correct factors in low-level JSON/GLB and filter-aware parsed data, and preservation by generic parsed glTF adoption. The truly unspecified OBJ asset still has no authored material and keeps the native fallback in both direct and generic import. The other seven test bodies, actual fixtures, raw Web test and strict classifier are unchanged.
- Exact revised fixture blob `08bc26a2302adbbb838ec67ee463f80484f46314`, 11,766 bytes, SHA-256 `26f09cd67360857ad9b346f2868833deb8d48ab17f37f02ca48ac60c59d8da6e`.
- [Run 51689755019](https://github.com/OnourImpram/tria-rs/actions/runs/51689755019), job 159785014905, artifact 17811190195, helper `9d0bfe214e0588001e9fb0bb22ab632900fc05d2`. Actual exit 0, **all eight tests passed**, no failed, ignored or filtered tests. The unchanged strict classifier returned `observed_no_gap`. [Exact revised native archive](native-v2-observed-no-gap.zip), 8,141 bytes, SHA-256 `d8d634f3cd23a8a61c2bd047678dcc902109b19582ce06f2f78c0fff70ce06ce`. No production code changed.

## Installed raw asset CPU-only no gap

The first joint Web [run 51689154057](https://github.com/OnourImpram/tria-rs/actions/runs/51689154057), job 159783046540, actually ran against the exact prior R37 package. Its asset lane passed **4/4** with exit 0 and guard exit 0, classification `observed_no_gap`. Both JSON and GLB reported omitted-material factors `[1,1]`, equal to explicit empty material. Base CPU asset ABI absence, literal sidecar/manifest, geometry and pick controls passed. No GPU device was initialized by that lane. The joint wrapper's independent browser guard failed; do not misstate the whole joint workflow as green.

The [canonical joint ZIP](../r38-joint-web-baselines/original.zip) is retained only once by the common Web evidence lane. Its SHA-256 is `d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe`, 80,841 bytes; the [exact hosted material receipt](../r38-joint-web-baselines/hosted-default-material-receipt.json) and [unchanged guard](../r38-joint-web-baselines/asset-material-guard.py) are retained there. Original and installed-adapted test sources remain in the ZIP; the six exact import/URL substitutions are checked by the audit below.

## Independent offline audit

The [replay source](verify-material-no-gap.py) and [actual independent receipt](independent-audit.json) independently verify all original archive/member hashes and CRC, source pins, original strict classifier source and byte-identical receipt replays. The offline audit also compared the exact prior R37 original fresh archive and npm tar (65 installed members, both bound module hashes) against the joint evidence. That prior 4,916,364-byte archive is not duplicated here.

From repository root, use Python 3.12 or later (no Rust, Node, WASM, browser or network):

```sh
python3 docs/evidence/r38-implicit-gltf-material-no-gap/verify-material-no-gap.py \
  docs/evidence/r38-implicit-gltf-material-no-gap/native-v1-inconclusive.zip \
  docs/evidence/r38-implicit-gltf-material-no-gap/native-v2-observed-no-gap.zip \
  docs/evidence/r38-joint-web-baselines/original.zip
```

To repeat the additional original-package byte comparison from the preserved actual audit, pass `--prior-fresh /path/to/r37-fresh-web.zip` for the exact prior fresh archive (SHA-256 `61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5`). Without that optional original, the replay still verifies the joint archive and exact report/member receipts; its prior-fresh independent comparison field is null.

These tests increase regression coverage of existing behavior only. No general glTF/PBR conformance, full hardware rendering, GPU performance, or product correction is claimed.
