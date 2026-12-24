# R12: bound KTX2 image loading before allocation

## Reproduced defect

The two optional KTX2 decoder entry points previously called
`Texture2::create_from_memory(...LOAD_IMAGE_DATA_BIT)` before checking
the requested dimensions or pixel budget. For ZLIB and Zstandard,
ktx-rs 4.4.4 reserves the space described by the container's level-index
`uncompressedByteLength` fields, then inflates and checks the data.
A tiny corrupt container could thus cause an unnecessarily large allocation
even when its declared 2×2 texture and actual 16 bytes of texel data were
within a four-pixel limit.

The primary [KTX2 specification, section 3.9.7, Level Index](https://registry.khronos.org/KTX/specs/2.0/ktxspec.v2.html#_level_index)
defines the stored and inflated lengths for each mip, including the zero
inflated-length convention for BasisLZ. Its security considerations warn
against trusting size declarations for allocation. Its DFD rules also
require retaining compatibility with older zeroed bytesPlane metadata.

Actual pure-Rust KTX writer controls:

- 2×2 RGBA8: 264 B raw, 262 B ZLIB and 267 B Zstandard containers.
  The latter two declare level byte lengths 14 and 19, respectively,
  with genuine inflated length 16 in both.
- 1,024×1,024 RGBA8: 4,341 B ZLIB container.
- 8×8 real ETC1S BasisLZ (332 B), UASTC raw (272 B) and UASTC/Zstandard
  (226 B).

The Linux probe runs every decode subprocess under a **96 MiB address
space cap**. In the malformed controls, only the base level's 64-bit
inflated-length field is changed; the source and payload remain the
tiny 2×2 images. The cap avoids attempting a host-wide allocation or
causing an out-of-memory kill.

| Probe | R11 baseline outcome / VmHWM | R12 fixed outcome / VmHWM |
| --- | --- | --- |
| Valid 2×2 raw, ZLIB, ZSTD | Exact RGBA; about 2,980–3,080 kB | Exact same RGBA |
| 1,024² ZLIB, dimension limit 2, max 4 pixels | Dimension limit after inflation; 7,136 kB | Same limit before inflation; 3,188 kB |
| 32 MiB forged length, 2 codecs × 2 decoder entry points | DecompressLengthError, 35,744–35,872 kB | Decoded-level-byte Limit, 3,700–3,888 kB |
| 256 MiB forged length, 2 codecs × 2 decoder entry points | ktx OutOfMemory allocation refusal under cap | Decoded-level-byte Limit, 3,760–3,892 kB |
| Valid BasisLZ, UASTC and UASTC/ZSTD | RGBA and BC7 decode success | Identical returned RGBA; BC7 dimensions/level counts match |

VmHWM is each process's Linux peak resident memory. Absolute values include
the executable and libraries; they vary across runs. The roughly 31 MiB
transient overhead for the 32 MiB false declaration is removed in this
specific workload. This is not a claim that every decoder's peak memory
or normal image decode cost decreased.

## Bounded loading

Both entry points now share a preflight before loading any image data:

1. Check source bytes, magic, header width/height, caller pixel and dimension
   limits and a legal level count using checked arithmetic.
2. Check all metadata and level-table spans against the real encoded input;
   check physical level ranges for overflow and overlap.
3. Recognize only the supported single-plane RGBA8 and LDR ETC1S/UASTC
   layouts. Validate DFD block geometry using the same bounded basic format
   parser as ktx-rs, preserving legacy supercompressed zeroed planes.
4. For ordinary RGBA8 and UASTC, derive every mip's inflated byte size
   independently from its dimensions (including sub-4×4 GPU blocks).
   Reject too-large declarations before allocation, other mismatches as
   malformed, and preserve the BasisLZ zero-inflated-length rule.
   Validate the total RGBA and GPU-block mip sizes with checked arithmetic.
5. Load with the original decoder and verify its resulting image layout.

The base-image pixel cap remains a per-image cap; it does not wrongly charge
valid lower mips as additional level-zero pixels. The supported ordinary
zero level-count convention still works. The RGBA decoder returns one
image, and the compressed decoder returns one image's mip chain; containers
with multiple faces, layers or slices now fail explicitly rather than
loading unbudgeted extra image planes and selecting only one. Unknown
formats without verified size math also fail closed.

This is specifically a bound on KTX header/table-driven image allocations
and per-image admission, not a full memory sandbox around dependencies.
The third-party bitstream decoder and Basis transcoder continue to have
their own workspace behavior (e.g. the dependency's Zstandard decoder
has a separate window limit).

## Reproduction and verification

The measurement source is kept outside Cargo targets and creates all input
files locally. From the repository root on Linux:

```sh
cp docs/evidence/r12_ktx_memory_probe.rs crates/tria-assets/examples/r12_ktx_probe.rs
cargo build --locked --offline -p tria-assets --no-default-features --features ktx2 --example r12_ktx_probe
python docs/evidence/r12_ktx_memory_probe.py target/debug/examples/r12_ktx_probe
rm crates/tria-assets/examples/r12_ktx_probe.rs
```

If using a custom CARGO_TARGET_DIR, substitute that path for target. The
Python witness always enforces its subprocess address-space cap, and
uses a temporary directory. The baseline was the R11 source before this
preflight and the same generated input/limits.

Seven dedicated tests generate actual KTX containers through the encoder:
raw/ZLIB/ZSTD NPOT mip tails, explicit dimension/pixel/encoded byte caps,
ordinary zero level count, small safe forged declarations in both decode
entry points, real ETC1S and UASTC/UASTC-ZSTD full mip chains to all three GPU
block targets, legacy DFD fields, and malformed ranges/headers/unsupported
multi-plane containers. The test claims are restricted to 4 KiB to remain
safe even if regressed; the separate subprocess is the memory witness above.

Verification:
- `cargo test --locked --offline -p tria-assets --features ktx2`: 73 tests and doctests passed.
- `cargo test --locked --offline -p tria-assets --no-default-features --features ktx2 --test ktx2_bounds`: 7 passed.
- `cargo clippy --locked --offline -p tria-assets --features ktx2 --all-targets -- -D warnings`: passed.
- `cargo fmt --all -- --check`: passed.

The KTX2-only build retains the pre-existing unused Draco metadata field
warnings. No new dependency, external texture, generated binary, or
GPU renderer change is required.
