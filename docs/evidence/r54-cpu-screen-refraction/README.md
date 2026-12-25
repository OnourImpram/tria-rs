# R54 actual native CPU smooth-glass receipt

This public-safe extraction retains all 35 actual baseline markers and
both complete 41-marker corrected debug/release inventories. The original
test-only baseline failed its three terminal desired-image assertions
(11 scene/color, two reflection, two energy comparisons), after all
independent scene-color, depth, worker and fallback controls executed.
Both final corrected native processes produced all 41 markers
byte-identically; strict full renderer suites passed 258/0/7 each,
all-target/all-feature Clippy and formatting passed, and the native
no-default-feature facade check passed.

- `markers.json`: original actual extracted marker lines, exit and terminal
  outcome records; no original private executor paths or full raw logs.
- `source-map.json`: exact measured renderer source file digests, accepted
  base and test-only source anchor, private original file digests.
- `baseline-test-only.patch.gz.b64`: byte-preserving compressed exact
  original complete test-only fixture for a fresh legacy red run.
- `verify.py`: independent strict standard-library marker and source replay.
- `SHA256SUMS`: public extracted file digests.

From this exact R54 source, run
`python3 docs/evidence/r54-cpu-screen-refraction/verify.py`.
For a new actual native test use the commands in
[CPU_SCREEN_REFRACTION.md](../../CPU_SCREEN_REFRACTION.md).

To reproduce the original expected-red baseline, decode the fixture from
this receipt directory:

```sh
python3 -c 'import base64,gzip,hashlib,pathlib; p=gzip.decompress(base64.b64decode(pathlib.Path("baseline-test-only.patch.gz.b64").read_bytes())); assert hashlib.sha256(p).hexdigest()=="bd8bcd67f4ace3d809278cce4fb36f50a89a853a5fffc80202e42fcd99ece455"; pathlib.Path("baseline-test-only.patch").write_bytes(p)'
```

Apply the decoded patch in a separate exact accepted R53
`83070d474520b4217a9b7fae91789e6e888e57a5` checkout. Run the focused
test on that source; it is expected to fail the desired scene/reflection/
energy assertions after all original controls, not to fail compilation.
The ordinary legacy route is actually rendered in those tests.
Additional corrected-only Fresnel and reuse controls compare the same
real old route and independent numeric source witnesses.

No rendered-image archives, cross-engine byte parity, physical-volume
or GPU/Web capability, or performance measurements are implied by this
receipt.
