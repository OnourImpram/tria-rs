# R109 Studio authored metallic test-only gate

Exact baseline d2ce05970fe1e72fd85031e0190c756adf1bfb98. No product API/UI changes. Fixture generator emits deterministic static GLB with one unique and two shared material bindings, and animated variant. Native test uses direct existing SetMaterial as independent oracle.

Run from clean source checkout with pinned Rust/wasm and Playwright tooling:

    ROOT="$PWD"
    OUT="$(mktemp -d)"
    python3 scripts/r109-studio-authored-metallic/fixture.py "$OUT/fixture"
    cmp "$OUT/fixture/static.glb" scripts/r109-studio-authored-metallic/static.glb
    cmp "$OUT/fixture/animated.glb" scripts/r109-studio-authored-metallic/animated.glb
    TRIA_R109_METALLIC_NATIVE_OUT="$OUT/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r109_authored_metallic_tests::r109_native_metallic_existing_history_reference -- --exact --nocapture --test-threads=1
    PAGES=/absolute/path/to/pages
    HTML_SHA="$(sha256sum "$PAGES/studio/index.html" | cut -d ' ' -f 1)"
    set +e
    node scripts/r109-studio-authored-metallic/browser.cjs "$ROOT" "$PAGES" "$OUT/old" "$HTML_SHA" old >"$OUT/old.stdout" 2>"$OUT/old.stderr"
    RC=$?
    set -e
    test "$RC" = 1
    python3 scripts/r109-studio-authored-metallic/verify.py --raw "$OUT/old" --pages "$PAGES" --fixture-dir "$ROOT/scripts/r109-studio-authored-metallic" --native "$OUT/native" --expect old --runner-exit "$RC"

OLD exit 1 only expected missing-feature red after actual trusted temporary metallic preview, unchanged committed export/history, reset, shared/animated refusal controls. Exit 2 is observer/environment failure, not semantic red. Desired uses fresh exact candidate Pages, desired mode, runner exit 0 and guard --expect desired --runner-exit 0. Preserve actual provider source/build binding and exact host origins separately in CI, not derived from a caller-provided HTML hash; archive native raw + browser raw + exact runner exits/stderr + SHA256SUMS. Desired additionally tests explicit trusted apply, committed material-only delta, Undo/Redo, actual GLB download, exact-f64 stale and rounding denial/redo preservation. Desktop CPU only, no physical claims. Native reference rendered at 128×96 independently; no numerical pixel join between its viewport and browser desktop because dimensions differ.

Local limitation: executor has no cargo/rustfmt and Playwright installed package has no provisioned browser binary. System Chromium wrapper failed to start due missing /usr/lib/chromium/chromium. No native or semantic OLD-red run occurred. Syntax, deterministic fixture reproduction and patch checks are independently executable here. Actual CI including Rust formatting is required.
