# R28 custom WGSL vertex-stage selection: evidence plan only

Original fixture baseline: R26 published commit
05def4d7035620640fe47b5587e93b96335187ab. After the second cloud workspace
loss, restored the pinned test/proposal patches (checkpoint ZIP SHA-256
2a5ac1475132e47ec56e30f45f1af75b9ebba3ae43963ad6b480e5baf2fc57f5)
onto exact R27 source checkpoint
31d5b223b5a9f423ca0d20935e7bde4665fa9db5,
tree 9e15de8eb66bd6b933c585672a0982a1f8246e32.
The production predicate and Naga dev-dependency anchors are unchanged;
no production source modification and no native/grammar run.
The current compile_custom_pipeline selects the custom module / vs_main
using source.wgsl.contains("@vertex"), otherwise builtin vs_custom.
The checked-in fixture is prepared, not yet run. Do not call the
hypothesis a confirmed renderer defect before actual native red evidence.

## Hypothesis and independent controls

A syntactically valid fragment-only source can contain @vertex in a
line or nested block comment. Substring matching might falsely require
missing vs_main and reject the valid fragment. Conversely a valid
attribute separated by WGSL whitespace/comment tokens (e.g. @ vertex,
@/*nested*/vertex, @ followed by a line comment and vertex) can fail
substring matching and silently use builtin vertex rather than the
authored stage. Exact shader-text cache identity (R23) is unchanged.
Correctly retaining cached variants alone does not fix stage selection.

Naga 24.0.0 is already a dev dependency. The independent grammar test
parses and validates EVERY legal source variant and inspects the actual
module entry-point names/stages. If any case is not legal in the installed
Naga grammar, preserve that result, remove/adjust only the invalid
fixture and rerun grammar before actual GPU baseline. Do not reinterpret
malformed WGSL as valid. Actual test compares the complete native
RGBA image against two genuine positive controls. Both full and forced
WebGl2Downlevel use the same actual Vulkan software adapter in this local
test (not a browser WebGL2 driver). The builtin plane covers center; the
user vertex applies a shift/scale so center is black and right red.
Semantic red/black control follows existing R23, but ALL comparisons
against known good images are exact full-buffer equality. A valid
custom vertex named other_vertex (not the required vs_main) must give
typed Backend error, not silently fall back. Subsequent valid frames
must remain exact after backend rejection. Keep old ABI and parser errors.

## Scope and candidate scanner (NOT added to production)

Only replace the compile-miss predicate in pipeline.rs, after actual
baseline. No parser/dependency or public API addition, no custom WGSL
rewrite, render state/cache/sorting/history change, no new stage names,
no speculative invalid-pipeline eviction. Existing exact WGSL + pipeline
state cache remains authoritative. Backend parser still validates actual
WGSL; the helper only selects the custom-vs-builtin vertex module.

Use a single pass over char/Peekable. Maintain an expecting-attribute
flag after a noncomment @. Ignore exact WGSL Pattern_White_Space and
both types of comments while preserving this flag. Line comments
terminate only on Unicode Pattern_White_Space minus U+0020, U+0009,
U+200E, U+200F. Nested block comments require balanced depth. On any
other nontrivia character, only if expecting-attribute and character
is v, compare the exact remaining ASCII "ertex" and require a token
boundary. Valid stage attributes are followed by trivia, another
attribute, or end (invalid placement still rejected by backend).
The exact valid boundaries are EOF, WGSL whitespace, slash starting
comment, or @; an ASCII punctuation marker such as '(' can be treated
as a lexical boundary for malformed attribute arguments, without
waiving backend validation. Do not treat longer identifiers such as
@vertex_extra or Unicode XID continuations as stage attribute. It is
unnecessary to introduce Unicode XID parser dependency: require those
explicit valid separators rather than accepting arbitrary non-ASCII
characters. WGSL has no string literals in this parser. A malformed
unterminated comment yields no inferred stage; module parser rejects
it. Never swallow shader parser errors.

Exact Naga lexer whitespace sets (local registry naga-24.0.0,
src/front/wgsl/parse/lexer.rs, is_blankspace and is_comment_end):
- Trivia: U+0020, U+0009..U+000D, U+0085, U+200E, U+200F, U+2028, U+2029.
- Line comment end: U+000A..U+000D, U+0085, U+2028, U+2029.
- @ is a separate token, words use Unicode XID_Start/Continue.
- Nested comment depth increments on /* and decrements on */.

Do not use char::is_whitespace alone or ASCII-only regex. The first is
not exact WGSL trivia and omits U+200E/F; the second misses legal Unicode
trivia. No unbounded allocation. Use bounded local depth <= source
length, linear scan, short prefix check only at prospective attribute.

Pure tests after implementation: cover plain @vertex, whitespace,
nested comment, line comment, Unicode including nonterminating comment
U+200E/F, exact token boundary, fragment source comments, no stage,
longer identifier and malformed comment. Real Naga-accepted cases and
both actual tier image controls are the independent proof.

## Commands after root grants GPU target slot

From isolated worktree, W=parent workspace path; toolchain and ICD
locations are the restored project's tools. Export:
CARGO_HOME=$W/tria-toolchain/cargo
RUSTUP_HOME=$W/tria-toolchain/rustup
PATH=$CARGO_HOME/bin:$PATH
CARGO_TARGET_DIR=$W/tria-target-gpuint
CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
WGPU_BACKEND=vulkan
VK_ICD_FILENAMES=$W/tria-toolchain/mesa/lavapipe.json
XDG_RUNTIME_DIR=$W/tria-evidence/xdg

1. cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r28_custom_shader_stage naga_grammar_distinguishes_comments_and_spaced_vertex_attributes -- --nocapture
2. cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r28_custom_shader_stage custom_shader_comments_and_spaced_vertex_stage_preserve_exact_images -- --ignored --nocapture --test-threads=1
3. Preserve raw output, actual adapter, exact controls and errors. Expected
   failure hypothesis, not a result: comment-only sources get missing vs_main,
   spaced attributes accidentally match builtin image, wrong-entry spaced
   source silently succeeds. Do not patch until root receives actual red.
4. Only once confirmed, implement narrow predicate and rerun same tests,
   then existing R23 shader cache and R8 all-preset gate, scoped lib/tests
   Clippy. No GPU WASM or browser duplication.

No run or production repair has yet occurred; only test source formatting
and Git diff checks. This note preserves the candidate after the prior
cloud workspace loss.
