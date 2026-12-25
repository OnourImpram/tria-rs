# R40 actual Rust formatter verification

Exact prior integrated source a9084e2a67371c96db82b94ed9f1f677ff85f446,
tree 7ffd547a9ad447f1d387f87c2232d72c5c2e025c. Actual hosted formatter helper
5de5187d646cb62b13246436aeddc428d143bb7b, tree
842e3631b6c7d431bce61c7f8b319b3c01e591e0, run 51713993479,
job 159864554532, artifact 17819553729. Provider original ZIP 300,126
bytes SHA256 305b2f1b9796125b0bbfd30dc01aecf1a1daef4bca33713343263b30c21803b7,
51 ZIP paths/50 manifest entries; every raw entry independently checked.
The exact source-only normalized child is
42b72ee86f9f196d18907980d4de66056026e03c, tree
f959b0595333e811af9968dfc07052afda35e2da, direct parent a9084e2.
All fourteen archived formatted files equal that commit's exact Git mode,
blob, SHA256 and bytes. No generated or unrelated source path altered.

Actual hosted rustfmt 1.12.0-stable with Rust 1.101.0, Cargo 1.101.0:
all five original checks (core, showcase-game, studio, tria-wasm, tria-wgpu)
returned 1, all five actual formatting invocations and subsequent checks
returned 0. The fifteen exact original exit files are preserved here;
all ten successful formatter/check logs are empty (the independent receipt
preserves their exact SHA and lengths). Original before-check logs are
represented by all manifest digests and independently verified hashes
in the receipt; the exact resulting patch is preserved instead of copying
the repeated before-check diffs.

The original hosted patch is 53,411 bytes SHA256
60d0a9e929df9808069111714e138a0a30e19b3110b8cc5818c4039462da617b
and byte-identical to Git diff between the immutable parent and formatted
commit. format.patch.gz is losslessly compressed with mtime zero, not
rewritten: decompress it to recover the exact original bytes (including
unified patch whitespace). rustup-update.log.gz likewise preserves exact
original 562 bytes including terminal newlines. The full original provider
archive and all 14 formatted output copies are deliberately not duplicated
in this evidence-only directory. hosted-SHA256SUMS is the exact original
archive manifest, not a manifest of this smaller evidence directory;
FILES.sha256 covers the stored files.

Independent lexical inspection with the already installed Pygments RustLexer
2.21.0 preserved literal and comment token contents. Apart from whitespace,
the exact patch changes only 7 removed and 12 inserted optional terminal
commas; two single tail-expression match arms are wrapped in braces (one
parallel depth key, one raw string), with no semicolons or expression
changes; one tuple .0.iter() accessor is line-wrapped, changing only lexer
grouping from 0. into 0 and . and preserving the same characters.
Every comma location was checked as terminal in an argument/array/group
with cardinality preserved. No other token change. This is evidence of the
exact format-only patch, not a compiler, native, browser, or product gate.

independent-audit.py was actually run against the immutable provider
original ZIP and local Git objects of both exact commits. Its result is
independent-audit-actual.json. Re-run without modifying a checkout:

    python3 -B independent-audit.py /path/to/original-rustfmt.zip /path/to/repository-containing-both-commits audit.json
