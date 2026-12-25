# R41 hosted formatter-only normalization

The accepted previous round is `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`. The R41 preformat product input was `8d1af5a79f22e92f10ebe6fecfdce8916e2e9a0a` (tree `847ab72cd12eedfc8caaffd7bc1030c7a1de2fb4`). The exact temporary helper was `1b78d326f9d9942d8f1662a51c7b9cd49049ec11` (tree `1b0946d07eb6b0f8e596c3f3a4f5faae023a5639`), containing only a temporary workflow and one CI branch ignore. The actual hosted run [51724440863](https://github.com/OnourImpram/tria-rs/actions/runs/51724440863), job 159898605891, completed successfully. Provider artifact 17824537766 was retrieved once, 142699 bytes, SHA-256 `b4581c668c44aa85bdc477a8c5c5d9c32d1c53f8028f849bcbd8d8791ca4c7a1`.

The hosted runner actually checked all five formatting scopes (core, tria-wgpu, tria-wasm, Studio, showcase-game) before and after formatting. Each returned 1 before formatting, 0 for formatting, and 0 after formatting. Successful format and after-check logs were empty. Rustfmt 1.12.0-stable, Rust 1.101.0, Cargo 1.101.0 and the exact toolchain receipts remain in the raw inventory. Nine Rust files changed, exclusively a subset of R41's added or modified Rust files. The exact normalized commit is `71dbd9751874f5eb94763a9fd4f7e972f99d9e23` (tree `46d3a39802d03fad0dd2ee5be69378ab542ece80`).

No product runtime, compiler, Clippy or later source change is claimed by this evidence. Review of every emitted hunk and complete old/new byte streams established layout-only formatting, optional trailing commas, and one equivalent single-expression closure body without braces. The patch reverses and reapplies exactly. The nine preformat sources were also fetched independently from the immutable Git commit; every complete byte stream, Git SHA, length and SHA-256 matched the inverse. A subsequent comment-only source change is separate from this event.

## Lossless member retention

The original archive had 46 unique regular members and 45 manifest rows, all CRC and SHA-256 checks passed. To avoid storing a duplicate binary ZIP or nine duplicate Rust source files, `raw-text-members.json` retains the 37 exact UTF-8 members once, including original logs, exits, toolchain, manifest, map and patch. The nine actual `formatted/` member bytes are exactly the named Git files at the normalized commit. The format map includes their original and new Git blobs, SHA-256 values, sizes and modes. Thus all original member bytes are independently recoverable, but the JSON is not represented as a provider ZIP or a re-created ZIP byte stream.

`independent-source-audit.json` records the first independent original/reverse and immutable connector readback. `audit.py` independently replays the retained source/member contract from Git objects and raw text; `audit-actual.json` captures its actual execution with the original hosted ZIP also available and compared in full. No original archive is checked into this evidence folder.

From a checkout containing both exact commits, the offline canonical member replay is:

```sh
python3 -B docs/evidence/r41-actual-rustfmt/audit.py . \
  docs/evidence/r41-actual-rustfmt/raw-text-members.json
```

If the original provider ZIP remains available, add `--original <exact-original.zip>` to authenticate the byte-identical archive and compare every member directly. No network, product build, or mutation of the checkout is required.
