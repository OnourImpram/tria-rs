# R36: legal mesh extras and morph names

This records the original scoped native correction run, not a final
distribution receipt.

The [pinned glTF 2.0 extras schema](https://github.com/KhronosGroup/glTF/blob/8e798b02d254cea97659a333cfcb20875b62bdd4/specification/2.0/schema/extras.schema.json)
permits arbitrary JSON types and recommends objects for portability. The
conventional object `mesh.extras.targetNames` string array is useful for
morph naming but is not a mandatory type for all mesh metadata. The
fixture is independently authored: 108 bytes of little-endian positions,
normals and one position morph, one literal external resource name
`mesh.bin`, and a default weight of 0.25.

## Actual guarded baseline

The common original archive is retained once at
[tria-r36-assets-baseline.zip](../r36-guarded-native-baselines/tria-r36-assets-baseline.zip).
Run 51672376685, job 159727659802, artifact 17803333365, original native
exit 101. Five named positive controls passed and six precise assertions
failed.

Null, string, boolean, integer and heterogeneous-array mesh extras caused
identical native `Decode` errors on dependency inspection, wrapping-only
legacy load and the filter-aware typed loader, with zero resolver calls.
A positional-looking array `[["unrelated metadata"]]` was instead admitted
by derived struct deserialization and incorrectly supplied that unrelated
string as the morph name. The actual assertion showed
`Some("unrelated metadata")` versus `None`. Object-based Unicode naming,
unrelated object metadata, absent extras, metadata/source limits, short
sidecars, invalid geometry and prior malformed object naming policy
all passed their positive controls.

## Narrow correction and actual results

Exact correction source `1bb3ba83f14a7e3af44287ff35bb273065c369c3` tree
`ee5a5a039ecca226b08781f4492b57715f44bd58`, helper
`c287ae3f13dccb44888cab8f14692dc033b6b45c`.

A private field deserializer dispatches JSON maps to the original derived
`MeshExtras` parser. Non-map scalar/null values yield the default metadata;
sequences are drained using `IgnoredAny`, without retaining arbitrary
metadata or reparsing the document. This preserves the exact object naming
interpretation and its existing typed errors, without altering the public
asset structures or the shared manifest's source, token, depth, numeric
parser or resource budgets. It is not arbitrary extras authoring or
persistence.

The original eleven test cases remain semantically unchanged. One
supplemental test covers false, signed integer, ordinary float, empty
string and array, and nested unrelated array metadata. Successful cases
check the exact dependency name, one resolver call in each full loader,
geometry and weights, Unicode name preservation or unnamed targets,
108-byte declared-resource admission and 107-byte rejection before resolving.

[Run 51673137666](https://github.com/OnourImpram/tria-rs/actions/runs/51673137666),
job 159730186671, artifact 17803133291: [original-run.zip](original-run.zip),
30,090 bytes, SHA-256 `bf8bdf601f4ffc7e7e779133115b206f6f28b0dfb4b471e32a17e4895ee5bdc5`. Actual Rust 1.101.0 x86_64 Linux.

| Native gate | Actual result |
| --- | --- |
| Twelve named extras regressions, default/no-default/all asset profiles | 12/12 each |
| Full asset crate, default/no-default/all features | 103/97/112 passed, none ignored |
| Previous R35 facade exact nearest regressions, minimal/default | 10/10 each |
| Three strict asset Clippy profiles | All exit 0 |
| Source clean check | Exit 0 |
| Asset formatter | Exit 1 |

The scoped wrapper conclusion is **failure due only to formatting**.
Independent audit verified 50 unique archive members and 49 member digests,
the exact correction source and three path pins, the byte-identical
original-eleven source prefix and a byte-identical classifier replay.

The actual formatter emitted five test-only reflows at lines 14, 41, 58,
171 and 190. Exact formatter-only normalization is
`5da5170b745856a3129bc177dc113586fc9611b4` tree `80c023c0365211f1cccfbc943cbcfd44f761785a`. The normalized
source has identical non-whitespace tokens; the production visitor and docs
are unchanged. There was no separate runtime repeat after those reflows.
Final integrated strict formatting, native tests and fresh binding
verification remain required. The scoped run did not build WASM or a
package, exercise a browser/GPU or publish a release.
