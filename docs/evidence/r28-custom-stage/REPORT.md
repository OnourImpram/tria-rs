# R28 actual custom WGSL stage-selector baseline

The hosted actual expected-red test ran against commit
`4cd776de4334cde73f71c17176958eadf1704a2c`, GitHub Actions run
[51589626425](https://github.com/OnourImpram/tria-rs/actions/runs/51589626425),
job 159451503604. The parent independently verified artifact 17769259450,
5297 bytes, SHA-256
`61445b1cb98a0478fc6c502ff3105aac74c5c2ccb0ca2672d5a514d040bdf60d`.
The job log excerpt alongside this report was independently fetched from the
actual hosted job and retains the relevant native result lines and timestamps;
it is not the complete job log or the artifact ZIP. The final native assertion
failed as expected with Cargo exit 101. The shell wrapper stopped before its
post-run success check; this run is **not a passing CI gate**.

Exact Naga grammar: 1/1. Actual adapter on both renderer capability tiers was
Vulkan llvmpipe (LLVM 20.1.2, Mesa 25.2.8), device type CPU. The forced
downlevel renderer tier is not a browser WebGL2 execution. The two positive
controls differ by 1088 actual RGBA pixels in each tier: fragment-only center
red/right black, custom shifted vertex center black/right red.

In **each** tier, all five valid fragment-only comment variants failed with
missing `vs_main`; all five valid spaced/comment-separated vertex-stage
variants incorrectly returned the builtin image (1088 differing pixels); the
two right-boundary exact tokens matched the authored vertex image with zero
differing pixels. The valid non-`vs_main` vertex-stage entry was silently
accepted instead of producing the existing Backend ABI error. The native
regression aggregated failures and reached its final mismatch assertion;
control renders after individual backend rejections had remained exact.

The recovered test-only source was `9a44ea044d96dbe0aa2ab68fd90731fc27ae9d5c` on
R27 `31d5b223b5a9f423ca0d20935e7bde4665fa9db5`. Its production pipeline source
blob `74012d9e6129f8150c040c62dbac2d9540dbb4ed` was unchanged. Test fixture
blob `aff52e0cc5d835cb8ef27ac50fb59d63625abb44` is unchanged in the source fix.
Candidate `b8f4f6aac2f30287ff8eed69f4b8f1c555fe9291` changed generated SDK,
evidence and distribution inventory, not the production pipeline selector.

The isolated proposed source correction
`400e1c4715d9e06b2f886889617487c3343ab910` replaces the raw substring predicate
at compile miss with an allocation-free scan of exact WGSL attribute tokens,
Pattern_White_Space, exact line-comment terminators, and nested block comments.
It chooses the existing custom-versus-builtin vertex pairing, leaving the
backend parser, ABI, exact-source cache identity, and image acceptance
untouched. It does not rewrite WGSL or add a parser dependency. New pure
controls cover exact spacing and boundaries, nonterminating direction marks,
NBSP (not WGSL trivia), longer ASCII/Unicode names and malformed comments.

**Verification boundary:** no local compiler or Rustfmt run after implementing
the correction; no green claim. Re-run the pure unit, exact Naga grammar,
unchanged actual native image test in both tiers, existing R23 shader cache
and R8 all-preset gates, scoped native tests, strict Clippy/Rustfmt on the
integrated pinned candidate. Do not weaken any rendering/screenshot gate or
infer an Apple Studio device-loss correction from this lexical defect.
