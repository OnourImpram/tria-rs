# R111 Studio scene replacement owns no former ordinary pointer

Exact accepted R110 source: main `6d7f1c722cfc0820a4e9d3ae88d59a197d1b08ec`,
tree `f2a2d82a23136298f314217fc44ac2c57216ee90`, template SHA-256
`8fd3e213bb5dd48ab51506f6296b9219ba15ed5ec3ffff44fa5ec24d337d445d`.
The test-only fixture changes no product file or compiler input.

The current replacement header says a replacement Exhibit never inherits a
pointer gesture, but only retires a gizmo owner. Ordinary pressed mouse/touch
IDs remain captured and in the shared pointer map. The next held move can
orbit/pinch a different scene, and the next no-move release can select a node
in a different scene. The independent camera/gizmo lock requirements from
R106/R107 and stale async authored-edit admission from R102 remain distinct.

## Controlled source test (actual local OLD already retained)

Run once against the literal tracked template. The fixture evaluates actual
source spans for scene reset/replacement, pointer handlers, keyboard routing,
legacy import classification and request admission; native renderer methods
are explicit spies and no browser/OS claim is made. The desired test has two
required assertions: stale movement cannot change new scene camera (preset,
successful same-instance legacy load, two held pointer IDs); stale release
cannot pick new scene (preset and successful legacy replacement). Its eight
healthy tests retain ordinary pick, orbit, two-pointer pinch, fresh pick after
replacement, existing gizmo-owner retirement, busy/constructor rejection,
in-place Radiance-magic HDR with misleading extension, failed local load.

```sh
TRIA_R111_STUDIO_SOURCE="$PWD/apps/studio/index.html" node --test --test-reporter=tap scripts/r111-studio-scene-pointer-ownership.test.cjs > source.tap 2> source.stderr
# Record numeric exit separately (OLD=1, NEW=0).
python3 -B scripts/r111-studio-scene-pointer-ownership/verify-source.py old apps/studio/index.html source.tap source.stderr source.exit
```

Exact local OLD Node 24.24.0 actual source scope: exit 1, stderr empty, two
named required red / eight healthy controls, 14 literal marker rows. Both
preset and legacy release call the fresh current native pick spy; ordinary
stale movement changes the fresh camera, with two-pointer stale zoom
1 to 3.0046260628866572. Actual browser OLD remains prospective until run.

## Genuine browser witness (actual OLD and NEW separate runs)

Use the exact standalone Studio HTML and its existing fresh-build binding
for the isolated candidate. Root owns any provider/build lifecycle. Use
existing pinned Playwright 1.62.1 / Chromium 151.0.7922.34; the runner uses one
fresh context per case, local HTTP, reduced motion/paused CPU/WASM, and genuine
mouse and keyboard commands. No synthetic PointerEvent or KeyboardEvent.
The HTML's actual source slices must equal the tracked template. Run:

```sh
node scripts/r111-studio-scene-pointer-ownership/browser.cjs "$PWD" "$HTML" "$RAW" old
python3 -B scripts/r111-studio-scene-pointer-ownership/verify-browser.py "$PWD" "$HTML" "$BINDING" "$RAW" old
```

The first case holds a no-selection ordinary mouse pointer on scene 0,
presses the real viewport key 2 while held, waits for actual scene 1 render,
then moves and releases. The second starts scene 1 and holds the centre
pointer, then presses real key 1 while held, waits for actual gallery render,
and releases at the known same-session gallery pick point. OLD must show
exact retained capture, a stale camera movement equal to fresh same-delta
orbit, and a stale selection equal to a fresh same-coordinate ordinary click.
NEW must show previous IDs/capture retired, no camera/selection/history or
full visible CPU framebuffer change, while both current ordinary gestures
still succeed. Neither a miss, untrusted key, absent capture, fallback nor
setup failure counts as OLD proof. Each case repeats a healthy genuinely
fresh gesture and retains its current native identity.

The independent verifier binds exact current source closure and original
Studio compiler binding, all 10 RGBA frame files and two full trace files, the
13-file inventory including receipt, genuine event flags, selection/tree,
camera and history. Actual prior-source/build/renderer failures remain distinct.
No performance, physical GPU, OS behavior, screen-reader or broad interaction
claim. New product change, if later admitted, should retire all pointer IDs
and gizmo owner on successful scene replacement before releasing capture,
keep failed replacements and in-place HDR intact, and leave the previously
pinned R106/R107/R110 handler slices unmodified.
