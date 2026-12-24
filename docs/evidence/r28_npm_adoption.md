# R28: offline npm release readiness and first-use CPU image

## Scope

The SDK is an original Rust/WASM engine with ESM public imports. Metadata now
identifies the actual repository and package directory, project homepage,
issue tracker and relevant discovery terms. No untested Node engine range is
declared, no public registry availability is assumed and no npm publication
or access/owner change occurs.

The README gives an installed, fixture-free Node CPU render command using an
available tarball; it does not promise the public package can be fetched from
npm. Both WASM modules are in the tarball, even though the browser loads the
module corresponding to the chosen entry point. The old fixed size estimates
are replaced by `examples/wasm-size.mjs`, which reads the actual two local
WASM files, reports raw byte counts, Node zlib level-9 gzip reference counts
and SHA-256 fingerprints. These numbers are not measured HTTP transfers.
The package consumer also reports the actual tarball compressed/unpacked
bytes, hashes and exact entry inventory in `web-package-report.json`.

The new packed-consumer gate stages only tracked source inputs (not stale
`dist` output or untracked files), runs the existing fresh-binding/prepack
checks, derives every expected JS/declaration/source map from the tracked
TypeScript source set and validates permitted archive members against the
clean staged file bytes. Missing, unexpected, duplicate, unsafe and changed
entries fail closed. The runtime test installs only the actual tarball, then
checks its actual declarations under strict Bundler and NodeNext TypeScript
resolution with `skipLibCheck` disabled, no source aliases and negative
material/model API type controls. Both entry points render on the CPU; the
fixture-free quickstart must produce byte-identical source-stage and installed
PNG and JSON, and the existing ribbon example verifies its three actual poses.

## Actual prior validation (before the second workspace reset)

The original exact R28 source patch SHA-256 was
`cffb04ac334d9cd3afea94e740fea65b7de54865383a6db07834d5c9f1647c97`.
It was staged on R27 source `9b6aebaf` and its exact patch was replayed
against `c38e8ea` (published R26 native inputs with recovered R27 asset SDK).
The fresh existing R26 WASM source binding was strictly verified: 207 bound
source files and 11 outputs. It was not restamped against changed Rust inputs.
No Rust rebuild was performed. Node 24.24.0, npm 11.21.3, pinned TypeScript 6.0.2.

Actual offline clean `npm ci`, prepack, pack and installation in an empty
consumer passed. The tarball SHA-256 was
`e41b528033c4676fe3dd35d9fabe0dc82ff4effb481b76f0b31157613ae6fde2`;
58 exact regular files, 2,341,920 compressed bytes, 7,263,576 unpacked bytes.
Both strict installed type resolutions passed with 0 diagnostics; Node
CPU renders through both public entry points passed. The ribbon example's
three changed pixel counts remained 2450, 2589 and 2796 with the established
poses/picks/hashes. README tests passed 10/10 with compiler enabled; isolated
source TypeScript no-emit, JS syntax and diff checks passed. Synthetic
inventory controls tested correct inventory, unexpected allowlisting or
public source paths, missing/stale dist, unsafe/duplicate/mismatched contents.

The actual initial fixture-free example on that unchanged binding produced:

- CPU backend, 192×144, 1,088 changed pixels, center pixel (96,72) RGBA
  `[101,76,48,255]`, Copper sphere triangle 274.
- Raw RGBA SHA-256 `5e8c5f41260c369e611370f0be5ef9e477a8c15cc42a8a61a5cd89faf7e9aecd`.
- PNG SHA-256 `5c25d6c0b5d7af98acb319767b81b46e31e0303e5ac16dc475709a3760353506`.

Source and installed JSON/PNG were byte-identical; a separately run source
example also matched. The actual image was inspected and the centered sphere
was rather small, motivating the recovered source-only framing adjustment
below. These counts/hashes describe the **initial** camera, not the new one.

Actual module size report, generated from the same installed tarball and
independently matched to direct source measurement using Node zlib
`1.4-02826db`, gzip level 9:

| Module | Raw bytes | Reference gzip bytes | SHA-256 |
|---|---:|---:|---|
| CPU | 1,441,555 | 496,174 | `e7ecde0ce0f7604677b2c502f5339ea8c4d335db981c63fb03c961aa597b3fa2` |
| GPU-capable | 4,654,027 | 1,608,110 | `d983a5fd7c371f6a583aa889557a7f362e131e1bb6e4f01984e46588038adb5b` |

These were measured before the second reset on the fresh R26 binding,
**not the future R27/R28 release artifacts**. The runtime gzip implementation
is explicitly reported; counts can differ from the GNU gzip CLI.

## Recovered source, verification boundary

The second cloud reset erased local uncommitted files. The durable original
source patch was recovered byte-exact with its SHA-256 above. It now applies
to exact published recovery branch source commit
`31d5b223b5a9f423ca0d20935e7bde4665fa9db5`, whose verified Git tree is
`9e15de8eb66bd6b933c585672a0982a1f8246e32`.

The only post-reset behavioral changes to the recovered patch are a closer
fixed CPU camera (eye Z=1.8 rather than Z=4) and recording/validating the
interior changed-pixel bounding rectangle in the fixture-free witness. The
staging root is canonicalized before byte comparison for portable temporary
directory paths. The pure Python inventory tests again passed 4/4 and the
new example scripts passed Node syntax checks. The updated camera and final
packed consumer are **pending actual execution** against a freshly bound
R27/R28 source; the earlier measurements do not prove that new camera output.
No shared build or tool installation was performed after recovery. No browser
GPU, competitor comparison, registry ownership, or public publication claim.
