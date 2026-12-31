# V2 exact producer/guard matcher correction

Original split H2 6ec362ee6070c55455397507e451c1f9f6cf80c2/tree4714752defaa221d1f2a27a70350339787893449 actual run52920284265/producer163838460851 failed at embedded original WASM matcher; both lane jobs skipped and zero artifacts. Actual prior deployment manifest, exact HTML/binding and 336-input closure assertions ran before that failure. Both new producer and original R102 Python verifier erroneously required a second closing parenthesis after atob while actual accepted template has a comma followed by the mapping callback. This version keeps both previously frozen failed source files untouched and restores only the exact proven accepted R100/R101 one-close matcher. verify-source.py is byte-equivalent to frozen verify.py except that exact one pattern. Producer uses the same matcher and same bound/gzip/magic/hash checks. Run focused test-regex.py once as a pure check before producer acquisition; it validates literal actual template shape, synthetic valid original gzip/WASM, and fail-closed missing/invalid payload/digest. Versioned split/browser/verify/producer/join schemas and explicit pins advance to V2; lane scenarios, browser helpers, raw verification and old baseline remain byte-identical. Original failed H2 and first two runner shutdowns cannot count as old proof. New H3 direct child of B, keep H2 history intact.

# R102 OLD Studio: versioned partitioned evidence, not a third identical retry

Both unchanged original hosted attempts were infrastructure failures (run52918543525 jobs163832861311 and163833810402). Actual original runner logs report shutdown + exit143, no inventory, upload, or strict receipt. Never count them as old red or pass. No product, scenario assertion, fixture, frozen old browser, original verifier, baseline, or previous failure records change. Admit only both full actual old lanes, reusing original strict raw checks and source provenance.

## New exact test-only host

Use a new direct-child H2 of accepted b81ccdda7a5fadb7279e458c78d9221f6ff46bf8 tree657013538b8b25164c4825a58be728d27a81737f (not child of failed H). Keep all original four frozen files identical. Add these seven files under scripts/r102-studio-legacy-import-transaction/split-v2/. All lines of the original browser preceding async function main(){ are byte-identical. Only its main changes: require explicit desktop/mobile partition, bind shared producer and split source pins, run the complete unchanged lane and no-JS loop for selected view, explicit versioned report schema + partition. Original browser SHA ee9476b69f441323be46ae7c8a3a42ea1d101d9d601594d295a5b195bf14b065 and verifier SHA8a05f17f4b637655d5263cb73220ba97b1cbb6afd506fa1d964dd05283332553 remain frozen. Split verifier directly imports original provenance() and actual_lane() (all 35 rows, exact read/Redo/ABA/captured gesture, HDR and recovery checks).

## 1. One shared exact producer, studio-input

Checkout H2, setup Python3.12, materialize clean detached B using existing prepare.sh studio. Download the original accepted R101 Pages artifact names github-pages and tria-pages-browser-evidence ONCE from run52910887995 using actions/download-artifact@v4 with actions:read; exact previous original artifact IDs18308910549 and18309225077. No fresh old build. Provider action extracts the outer ZIP: do not assert locally rehashed outer ZIP. Independently verify all 37 previously accepted deployment paths (4,401,984B, exact manifest SHA dc3f17a5c4b6088304a0f65b74c8cf0f49db0f95fbe284b60b858193d42e9a30), canonical tar member paths/types, literal HTML/binding, embedded WASM, 336-input full exact closure & old source. Produce only exact served HTML and binding + manifest/receipt with real producer identity:

    T=$PWD
    B="$RUNNER_TEMP/lane"
    S="$T/scripts/r102-studio-legacy-import-transaction/split-v2"
    python -B "$S/prepare-input.py" --test-source "$T" --build-source "$B" --tar "$RUNNER_TEMP/source-pages/artifact.tar" --binding "$RUNNER_TEMP/source-browser/studio-pages.build.json" --output "$RUNNER_TEMP/studio-input"

Upload resulting RUNNER_TEMP/studio-input once with actual artifact ID and preserve log. Four files: pages/studio/index.html, studio-pages.build.json, deploy-manifest.json, input-receipt.json. No redundant old original artifact retrieval by each lane. Producer terminal success required.

## 2. Two distinct jobs studio-desktop and studio-mobile

Both depend on successful studio-input, same actual run/attempt/H2/B. Each downloads only shared tiny producer bundle from same workflow. Existing prepared clean B and exact H2. Install pinned Node24.24.0, Playwright1.62.1 via npm --ignore-scripts --no-save --no-package-lock. To reduce runner time use supported pinned CLI option npx playwright install --with-deps --only-shell chromium (confirmed local CLI supports it). Exact headless launch logic unchanged; it uses pinned headless shell, not system browser. Set R102_STUDIO_VIEW=desktop|mobile matching actual job id suffix. Same actual arguments, expected-host JSON and old origin as frozen original run-studio.sh; modify selector only:

    T=$PWD
    B="$RUNNER_TEMP/lane"
    I="$RUNNER_TEMP/studio-input"
    P="$I/pages"
    BIND="$I/studio-pages.build.json"
    O="$T/scripts/r102-studio-legacy-import-transaction/old-baseline.json"
    S="$T/scripts/r102-studio-legacy-import-transaction/split-v2"
    OUT="$RUNNER_TEMP/evidence"
    # unchanged expected-host.json generation from original run-studio.sh
    code=0
    node "$S/browser.cjs" "$T" "$B" "$P" "$BIND" "$O" "$OUT/raw" > "$OUT/actual.json" 2> "$OUT/actual.stderr" || code=$?
    printf '%s\n' "$code" > "$OUT/actual.exit"
    test "$code" = 1
    test ! -s "$OUT/actual.stderr"
    python -B "$S/verify.py" --view "$R102_STUDIO_VIEW" --raw "$OUT/actual.json" --runner-exit "$OUT/actual.exit" --runner-stderr "$OUT/actual.stderr" --test-source "$T" --build-source "$B" --pages "$P" --binding "$BIND" --origin "$O" --expected-origin-sha "$(sha256sum "$O"|cut -d' ' -f1)" --expected-host "$OUT/expected-host.json" --evidence "$OUT/raw" > "$OUT/receipt.json"

Unchanged outer host-source-origin and ROOT-SHA256SUMS stage records H2/tree/B/tree and empty lane diff; always preserve original raw/exit/stdout/stderr even if failed. Use separate artifact names e.g. r102-old-studio-desktop and r102-old-studio-mobile; require proof, inventory, upload success and actual provider ID. No artificial success from continue-on-error. Exactly one lane with 35 rows, 196 literal raw, 17 actual choosers, 4 distinct intended old reds/7 healthy and 1 no-JS. Actual browser exit1/empty stderr, complete original source and producer pins. Setup error, timer, arbitrary assertion are not old red. Test-only, not release acceptance.

## 3. Strict evidence-only join (no browser/compiler)

After successful producer and both lanes, root checks actual provider run/attempt H2 and exact artifact names/IDs/ZIP SHA, original logs, no duplicate download. Use cheap hosted join or independently materialized originals. Join script replays split verifiers against unchanged original raw and shared producer exact input, validates ROOT-SHA256SUMS, strict inventory & actual checkout origin, byte-exact receipt replay, same exact source/run/attempt/producer, disjoint 196 member lanes and actual distinct job IDs. Totals392 raw/8 intended old reds/14 healthy/2 no-JS. Clean full Git H2 (parent B available), clean B, exact shared input bundle:

    python -B "$S/join.py" --test-source "$T" --build-source "$B" --pages "$P" --binding "$BIND" --origin "$O" --desktop "$DESKTOP_EVIDENCE" --mobile "$MOBILE_EVIDENCE" > join.actual.json

Preserve both prior failure originals and all actual intermediate receipts. Join cannot turn one missing lane, mixed run/attempt, shutdown or partial evidence into old proof. Actual provider logs/IDs checked independently too; local replay is evidence-only, not new browser runtime.

## Peer review before dispatch

Review exact diff versioned browser vs frozen original (only main orchestration/partition provenance); original actual_lane and provenance calls; per-lane arithmetic/inventory; producer canonical tar/manifest/input/binding/WASM; strict cross-partition source/runner join. Validate job IDs and paths, both original provider downloads only in producer, hard-failure gating/upload always. Neither prior runner shutdown can be attributed to fixture logic; split materially reduces IO and time, no guarantee of avoiding provider shutdown.
