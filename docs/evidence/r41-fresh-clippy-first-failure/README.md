# R41 initial fresh build strict lint failure

Actual GitHub Actions run 51725370161, job 159901629493, helper b20c973489082bbd03870c3369b871c4aeb7ee98, detached source 2dc9797f6ab28bcfef9e469e6612320314151ccf. Steps 1–5 passed; full current-stable core Clippy step 6 exited 101, before any new WASM or npm build. Original failure artifact 17824054288, 26,503 bytes, SHA-256 57b8c2e5154edfbb67c2893a8281c39ca525e124e95a8b49d9e57a8acc11dc90. Ten original text members preserved as received.

The compiler rejected inconsistent digit grouping at the signed-24 boundary fixture and excessive f32 literal precision at the independent SPZ fixture. No source or runtime success is asserted from this failed fresh run. Subsequent lint correction is separately recorded.
