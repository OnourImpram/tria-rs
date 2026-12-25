# R35: exact nearest glTF sampling compatibility

This is the original scoped native correction evidence (not a final release
receipt). The guarded baseline used one project-authored 2×2 opaque red/blue
PNG (74 bytes) and three positions, normals and equal UVs in a 96-byte
little-endian geometry stream. Two unlit primitives refer to the same image
with explicit `NEAREST/NEAREST` and ordinary linear sampler policies. The
published glTF core requires wrapping and recommends respecting authored
filters; this is a previously documented compatibility limitation, not a
claim of a mandatory spec violation or an existing memory-budget bypass.
The [pinned sampler specification](https://github.com/KhronosGroup/glTF/blob/8e798b02d254cea97659a333cfcb20875b62bdd4/specification/2.0/schema/sampler.schema.json)
defines the filter values.

## Actual baseline and native correction

The common guarded baseline original is retained once at
[tria-r35-assets-baseline-v2.zip](../r35-guarded-native-baselines/tria-r35-assets-baseline-v2.zip).
Run 51663507003, job 159698246221, artifact 17800316295: five named positives
passed, five exact desired compatibility assertions failed, native exit 101.
Both authored JSON and the already supported native GLB exporter produced a
linear sample `[0.7, 0.0, 0.3, 1.0]` on reimport rather than the requested
nearest red texel. Both views became one logical resource; the 31-byte
stage budget admitted that single view. This was consistent with the old
linear-only import contract, not a budget violation under that contract.

The correction adds a filter-aware parsed glTF wrapper without changing the
existing public wrapping-only `Asset` and `Texture` fields. A single parse
retains an explicit nearest pair on the facade and asset-enabled raw model
paths; other unsupported pairs and the legacy wrapping-only loader keep
their warning/default behavior. The sampling cache includes the filter, so
two logical 16-byte RGBA views can share one immutable 16-byte base image,
and both are charged against the stage budget. No renderer algorithm,
general mip-filter support, raw JavaScript ABI shape or external decoder
was changed.

Exact native correction source `a85e05b9549d2806e31894223774359daf9e819d` (tree `74313648f4faa57e09bd581df7e14e85a830f964`);
helper `64e8f93ea24ec65195900ce24d57ac27d76acd5d`.
[Run 51664991305](https://github.com/OnourImpram/tria-rs/actions/runs/51664991305),
job 159703148554, actual Rust 1.101.0 x86_64 Linux. The original archive is
[original-run.zip](original-run.zip), artifact 17800073095, 50,988 bytes,
SHA-256 `dfd3c8f308c163181aeab075a61e1d416740b294a4dd1c0bc0930db3ca382e90`.

| Native gate | Actual result |
| --- | --- |
| Ten original tests, minimal assets and default facade | 10/10 each |
| No-assets compilation of named fixture | 0 tests, exit 0 |
| Full facade, minimal/default | 188/197 passed, one existing ignored test per profile |
| Full asset crate, default/no-default/all features | 91/85/100 passed |
| Native host asset-enabled raw model adoption and GLB reimport | 1/1, 66 filtered out |
| Seven strict Clippy profiles | All exit 0 |
| Source tree check | Clean |
| Both formatter gates | Exit 1 |

The ten regressions establish independent nearest and linear views with
shared texels, exact 32-byte/31-byte logical budget boundary, equal-view
16-byte/15-byte control, nearest red versus linear peer, both native GLB
sampler pairs on export and reimport, and unchanged legacy/mixed/mip/omitted
filter behavior. The native host test also checks the raw model-adoption
route and GLB reimport.

The scoped wrapper conclusion is **failure due only to formatting**.
The archive has 67 distinct entries and 66 verified member hashes, correct
source/fixture identity and a byte-identical independent classification replay.
The two formatter logs include seven owner hunks (import, material import
list, and five regression-test reflows); the host workspace additionally
checks separate physics/renderer fixtures owned by their respective lanes.
Exact owner-only formatter normalization is `d9e8ff08794697d39546b6022d251a655d1abce4` (tree
`6a80767977502b5a6b9f000a6191c30d1541b611`), with no semantic token changes. It was not separately
rerun. Final integrated native strict formatting/lints/tests must verify the
normalized source again.

The additional SDK source fixture has only been syntax-checked and
analytically checked for interior pick points and linear-to-sRGB comparison.
Actual fresh asset-capable Web module CPU pixel tests and installed package
execution remain pending until the integrated binding rebuild. The base
CPU-only package entry is expected to remain without a model importer.
No GPU device, physical hardware, browser parity, performance, arbitrary
sampler coverage, npm publication or final distribution result is claimed.
