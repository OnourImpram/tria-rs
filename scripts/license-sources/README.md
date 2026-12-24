# Supplemental notices

These five published crate archives declare their licenses but omit the text.
The manifest pins each crate to the locked crates.io archive SHA-256 and to the
source revision recorded inside that archive's `.cargo_vcs_info.json`. For four
crates the cached files are byte-for-byte copies of license files in the root of
that upstream revision. Each text lists its immutable source URL and digest in
`sources.json`; review both before updating after a version change.

**hexf-parse 0.2.1**: Neither its published archive nor its upstream revision
contains a standalone license file. The crate's own `parse/Cargo.toml` declares
`CC0-1.0`. We reproduce the standard CC0 legal code from `LICENSES/CC0-1.0.txt`
in the locked `ktx-rs 4.4.4` source archive (SHA-256
`6f12067b6259a26ec0d194386f140c16caebcd1647e25ca2886a34e34207fd2b`).
This is not presented as a file supplied or authored by hexf-parse. No missing
licenses or authorship statements are reconstructed.

`scripts/notices.py --web` and `--web --check` are offline once the Cargo tree
is fetched; they verify these bytes before using a supplement.
