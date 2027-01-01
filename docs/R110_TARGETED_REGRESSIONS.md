# R110 targeted regression evidence

The native OLD and NEW jobs below isolate each correction against the same
accepted R109 main, not a mixed release build. The ordinary release must
still pass its own current source, package, native, browser and deployment
gates. These results do not claim a physical GPU, elapsed-time improvement,
allocator high-water-mark reduction, or overall superiority to another
renderer.

- **CPU static raw points.** Ordinary unstyled indexed point draws with no
  authored skin, joint/weight or morph streams now use the same borrowed
  rest-vertex projection path as ordinary static triangles. Styled points,
  line topology, auxiliary constructors, pickers, active and dormant pose
  inputs retain their existing paths. In the frozen dense fixture, six
  observations (debug/release, 1/4/16 workers) each changed from one
  temporary 32,774-tuple buffer to zero, alongside the same 32,774 prepared
  corners. The logical eliminated request is 1,310,960 tuple bytes per
  witnessed draw; 36 complete RGBA/depth files were byte-identical OLD/NEW.
  Dormant and active morph point controls retained one temporary tuple.
- **AABB summary.** Center and half-extents retain the ordinary finite
  arithmetic, widening before halving in the vulnerable endpoint-half
  region. Surface area widens before extent subtraction and face products
  where underflow, overflow or nonfinite intermediates would corrupt a
  representable result. All eight named tests passed in each NEW profile,
  including five formerly failing represented endpoints/areas and three
  unchanged healthy controls. Positive infinity remains appropriate for
  genuine area overflow; this is not a universal correctly rounded geometry
  guarantee.
- **PLY header.** The native parser recognizes a genuine standalone
  `end_header` line and counts its terminator toward the bounded header
  limit, rather than treating a literal token in metadata as termination.
  LF/CRLF, ASCII and both binary encodings are covered. All four native
  tests passed in each NEW profile; 112 witness rows had zero OLD divergence,
  including 56 unchanged healthy rows. Fresh WASM and canonical installed
  SDK tests are separate release gates.
- **Custom-WGSL raw topology.** Native visible raw point/line custom draws
  return typed invalid-frame denial before retaining a custom pipeline;
  ordinary points and lines are unchanged, and masked draws and valid
  triangles remain supported within the existing contract. The actual
  isolated NEW software Vulkan witness covers both Full and forced
  downlevel tiers, with all four typed denials, unchanged positive triangle
  and ordinary raster controls and exact recovery. No physical GPU claim.
- **Orbit options.** Ordinary JavaScript callers must supply an admitted
  `pan` value and booleans for `zoom` and `rotate` before DOM or native
  ownership changes. Event flags use one admitted snapshot rather than
  caller-mutated options. The frozen source and installed consumer tests
  are exercised with the current canonical package.
- **Studio tab ownership.** The tablist leaves Alt/Ctrl/Meta/AltGraph
  modified navigation to the browser/OS. Plain arrow/Home/End navigation,
  click/focus and accessible active-state behavior retain existing
  semantics. A controlled test and genuine browser observations are
  separately required against the current Pages binding.

The targeted native gate was executed as [OLD run 53173867272](https://github.com/OnourImpram/tria-rs/actions/runs/53173867272)
and [NEW run 53176151333](https://github.com/OnourImpram/tria-rs/actions/runs/53176151333).
The native release gate joins the exact named CPU, AABB and PLY success
inventory from the existing broad core debug and release commands; it
does not execute those tests a second time. The ignored custom-WGSL
topology fixture instead has one dedicated strict software-Vulkan capture,
excluded from that strict caller's broad adapter test invocation.

The first two OLD helper attempts failed before executing native fixtures
(workflow context and deterministic shell assignment, respectively). They
are historical setup failures, not evidence of a product red. Only the
third OLD run and the fresh NEW run above are used for the isolated native
comparison.
