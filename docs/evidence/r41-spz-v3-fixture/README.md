# R41 independently authored standalone SPZ v3 fixture (test first)

Base: exact R40 final `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`,
tree `aebc9276aad0ab4cf0e75bda904a1238936015f0`. This proposed
interoperability feature is **additive missing capability**, not a
regression. This changes only tests, an oracle, and this note. No native
test has yet executed, no new API exists, no product or Web behavior has
changed.

## Primary format source and limits

The source used to derive the independent fixture is the MIT-licensed
[Niantic SPZ repository, exact commit 467602e5](https://github.com/nianticlabs/spz/tree/467602e5fb483717f1b83a7cc3b63a11d1f1b6ab).
[License](https://github.com/nianticlabs/spz/blob/467602e5fb483717f1b83a7cc3b63a11d1f1b6ab/LICENSE)
blob `0a161ebec334e83539b823c56ae15a90942326ab`.
Official [legacy v3 header, grouping and decoding source](https://github.com/nianticlabs/spz/blob/467602e5fb483717f1b83a7cc3b63a11d1f1b6ab/src/cc/load-spz.cc)
blob `14530ae6762aa06dfff907b6310ef96c35531bf4`;
[quaternion and SH quantization](https://github.com/nianticlabs/spz/blob/467602e5fb483717f1b83a7cc3b63a11d1f1b6ab/src/cc/splat-utils.h)
blob `443d5c398c8d2b732af012b0b02794672fb6cba8`.
No third-party code is linked, executed or copied for this fixture.

Standalone **v3** is a gzip member containing a 16-byte little-endian
header and grouped streams: signed 24-bit positions XYZ, byte opacity,
byte DC RGB, byte scale XYZ, little-endian 32-bit smallest-three XYZW
rotation, and higher-order byte SH in basis-major RGB. It differs from
v4's ZSTD streams and from compressed KHR Gaussian glTF drafts.
For degree d, the declared packed length is
`16 + count * (20 + 3 * ((d+1)^2-1))`.
The proposed initial profile admits only version3, positive count,
degrees0–3, 12 fractional bits, flag bit0 (antialiased metadata), and
reserved byte zero. Other flags, extension payloads, versions, fractions
fail closed. No automatic axis conversion or filename assumption.

Opacity bytes are linear `b/255`; SH DC coefficients
`(b/255 - .5)/.15` are converted into existing Tria base linear RGB
`.5 + C0*DC`. Preserve signed base until higher-order SH evaluation,
as in strict PLY; degree0 follows existing nonnegative color
behavior. Higher SH `(b-128)/128` and scale `exp(b/16 - 10)`.
Quantized orientations reconstruct the largest nonnegative component and
retain signed others, converting from wire XYZW to Tria scalar-first
quaternions. Impossible squared sum rejects, no NaN or invented data.
No claim of Apple-generated assets or photometric fidelity. No Apple
model/checkpoint/sample, Apple code or generated asset was obtained,
accepted, executed or redistributed.

Proposed native-only data API returns a cloud with format version and
antialias metadata. The flag is not an implementation of a producer's
anti-alias/mip-splat mode. Existing Tria EWA and SH projection can be
compared as data controls; no GPU renderer, alpha compensation,
radiometric parity, Web ABI, KHR importer, v1/v2/v4 decoding, node
placement, automatic SPZ detection or Apple inference is part of this
test-first scope.

## Independently generated fixture

Two project-authored splats; uncompressed degree3 wire 146 bytes SHA256
`f171b47ba635da54173b358cf819ef18305fb9d6080048e470305e94473d854d`.
Fixed-Huffman gzip of the same payload 94 bytes SHA256
`d67f13d4748657e13d259ef1204bb032c4beadc5b94175f74632eaf4ebc14b41`.
CRC32 `23cb0b6a`. The gzip constant was generated with Python stdlib,
not the Niantic writer. Actual independent Python stdlib inspection of
the exact test literals, locally before native tests: array sizes,
gzip decompression byte equality, header, signed positions, CRC and
nonzero SH indices all checked. Strict Python classifier's 11 synthetic
positive/negative controls also passed. These are pure checks only, not
actual Rust decode.

First position (-1,.5,.25), second (.75,-.25,.5); partial opacity128/255
and exact opaque, independent transparent endpoint variant. First
rotation identity, second negative Z 90 degrees; scale vectors
exp(-2,-1,0) and exp(-3,-1.5,-.5). Distinct DC and signed SH coefficients
for each point, including a negative second DC rescued by a positive
first-order lobe, HDR above1 retained, basis11 cubic (not basis9),
even basis5, and basis-major vs PLY channel-major ordering. Numeric
Classic PLY reference is independently authored, not decoded/exported
from SPZ. Degree0–3 packed lengths56/74/104/146; derived stored gzip
lengths79/97/127/169. All files are tiny, no giant allocations.

## Active baseline and deferred contract

```sh
cargo test --locked -p tria-splats --test r41_spz_v3_baseline -- --nocapture --test-threads=1
python3 scripts/verify-r41-spz-v3-baseline.py --self-test
python3 scripts/verify-r41-spz-v3-baseline.py <actual-log> <actual-cargo-exit> <receipt.json>
```

Expected: four named native tests all pass, exact 11 markers and
`confirmed_existing_ply_boundary` classification. Valid strict Classic
PLY numeric controls cover all four degrees, exact alpha endpoints and
too-small caller limit; strict and legacy PLY explicitly reject the
valid gzip container as an unterminated PLY header. That rejection is
intentional scope, not a bug. Static source capability absence must be
separate from actual baseline tests; do not compile an absent future
API and label that as a failed runtime.

`crates/tria-splats/tests/support/r41_spz_v3_decode_contract.rs` is not
an automatic Cargo target. It records seven future test-first groups
for an additive `SplatCloud::parse_spz_v3(bytes, max_splats)` response
with `cloud()`, `version()` and `antialiased()` accessors; the proposed
error strings are part of this draft native contract. Authorize and add
a test target only after choosing the actual product API. It requires:

- All four degrees, AA false/true separate metadata with unchanged
  data, equivalent fixed-Huffman and stored gzip decoding.
- Exact numeric/SH/rotation and same existing EWA projection as the
  independent PLY oracle with both camera sides; not a renderer image
  or cross-provider comparison.
- Zero and one opacity; signed24 endpoints; all four omitted
  quaternion axes, impossible sum rejection.
- Caller max at most two million; separate compressed input and
  decoded resident storage caps of 256 MiB, checked packed length
  before large reservation, declared counts and budget errors from
  tiny header-only gzip payloads (before trying to read their absent
  body). No peak RSS cap is claimed.
- Exact single-member gzip length, real CRC/ISIZE verification and
  rejection of truncated, overlong, invalid or concatenated members,
  trailing bytes, and count/body mismatch. The malformed corpus
  contains 18 tiny cases with unchanged valid control afterward.

Production implementation should use a bounded streaming decompressor,
validate header and all declared budgets before whole declared storage
reservation, avoid a duplicate cloud allocation, and never return a
partial cloud. Until that API is implemented and actually verified,
nothing in the deferred contract is claimed compiled or passed.
