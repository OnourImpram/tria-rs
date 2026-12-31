# R102 actual legacy local replacement transaction
Frozen **test-only** actual desktop 1440x900 and mobile 390x844 Chromium CPU/WASM observation. No product change in this draft. Four intended stale replacement witnesses per lane:
1. Valid .gltf and named .bin pair, real second companion read held, trusted Redo.
2. Valid renamed single GLB real first read held, trusted Redo.
3. Valid pair second read held, trusted Redo then Undo. Full native authored state/raw/history returns to anchor (ABA).
4. Valid single read held, real captured mouse/touch gizmo starts, visibly moves then Escape/touchCancel restores full raw/history before release. The actual accepted gesture, not final drag state alone, is the invalidating interaction.

All use the exact admitted R75 legacy fixture files from R96 (test-source bytes are joined with the clean build source); only the input file name is changed for the single inbound. Actual File.arrayBuffer wrapper holds one named read, then invokes original native File.arrayBuffer on the actual chosen file; raw returned base64 and length/SHA are recorded. No native API replacement, DOM programmatic button click, fake scene, or mocked pixel result. Actual chooser, trusted keyboard/touch, native diagnostics, raw CPU RGBA, document, packet, tree, whole/branch GLB and capture lifecycle are observed. Valid old fresh load must match independent healthy positive pair/single raw frame+document+packet+GLB, with fresh IDs, erased selection/history and original X -.625; mere timeout/parser failure/unrelated assertion cannot pass. Desired stale recovery retains native state, full pre-release raw and history, focus and serial exactly. Existing recovery Retry/Dismiss remains usable; exact persistent message and one live announcement: `Could not load asset: The scene changed while reading these files. Choose the local asset again.` Explicit Retry after discard restores successful pair. Healthy initial single/pair, wrong companion and cancel retain existing behavior; conditional healthy old Open versus desired Retry after pair-redo. No user export downloads are synthesized.

**Scope:** only *scene-replacing* legacy import requests invalidate on later authored edits/captured gesture. Native `Studio::load` treats `.hdr`, `.exr`, Radiance/RGBE or OpenEXR magic as existing in-place lighting adoption, which is not a scene replacement. Preserve healthy HDR extension and a real delayed Radiance-magic read with misleading GLB extension through Redo: current authored IDs, selection/history/GLB/branch preserved, native local IBL custom 4×2 and exact environment omission. Literal 77B RGBE fixture reproduces the admitted R86 red HDR source. R75 material is unlit: capture actual RGBA but do not assert changed pixel colors merely because lighting adopts. Ordinary legacy same-instance/mode/ownership checks still needed; do not claim renderer alpha, general camera/selection policy, or change dedicated R99 route. Sticky authored mutation/accepted capture invalidation is required for both ABA witnesses; check ownership before native synchronous load, split inline second companion await, preserve prior UI availability.

## Old hosted run
Use accepted B81ccdda7a5fadb7279e458c78d9221f6ff46bf8/tree657013538b8b25164c4825a58be728d27a81737f, previously observed actual main Pages run52910887995, original `github-pages` artifact18308910549 2,920,075B SHAaa7b71700c4d1c12db688287d08add110e6ec3d8a709baf24926f4543c7b411f (sole `artifact.tar`, `./studio/index.html`) and browser artifact18309225077 181,245,750B SHA0328a4209167aa155e9b352a51557625ce603b3bd4f51e1f1b96ffb6d76bd4fa (root `studio-pages.build.json`). Exact HTML and WASM/binding pins in `old-baseline.json`. Prefer existing exact original rematerialized file refs; do not rerun prior builds or live HTTPS. No old rebuild required. Root owns provider acquisition and remote.
Clean test host H direct child of B, only test/runner changes; clean B source. Actual host GITHUB_SHA, GITHUB_RUN_ID, GITHUB_RUN_ATTEMPT, GITHUB_JOB env. Pin exact expected host JSON: `{"host":{"commit":H,"tree":HT},"build":{"commit":B,"tree":BT},"runner":{"runId":ACTUAL,"attempt":1,"job":"studio"}}` (job actual). Old origin file must be exact frozen `old-baseline.json`. Install pinned Playwright 1.62.1 as existing Pages; local loopback route only, prohibit external HTTP. Browser runner exits 1 only after 4 valid late replacement witnesses in each lane, 0 only when all fixed, 2 on setup/assertion failure. Always preserve stdout/stderr/exit/raw. Then exact independent verifier:
```sh
B=/path/to/exact/accepted-main
T=/path/to/clean/test-host
P=/path/to/actual/old/pages
BIND=/path/to/original/studio-pages.build.json
O="$T/scripts/r102-studio-legacy-import-transaction/old-baseline.json"
HFILE=/path/to/expected-host.json
OUT=/path/to/new/evidence
mkdir "$OUT"
set +e
node "$T/scripts/r102-studio-legacy-import-transaction/browser.cjs" "$T" "$B" "$P" "$BIND" "$O" "$OUT/raw" > "$OUT/actual.json" 2> "$OUT/actual.stderr"
ec=$?
set -e
printf '%s\n' "$ec" > "$OUT/actual.exit"
test "$ec" = 1
test ! -s "$OUT/actual.stderr"
python -B "$T/scripts/r102-studio-legacy-import-transaction/verify.py" --expect old --raw "$OUT/actual.json" --runner-exit "$OUT/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$BIND" --origin "$O" --expected-origin-sha "$(sha256sum "$O"|cut -d' ' -f1)" --expected-host "$HFILE" --evidence "$OUT/raw" > "$OUT/receipt.json"
```
Expected old complete 35 rows per lane, 392 literal raw files, 17 actual choosers each, 8 specific old reds total, 14 healthy named controls total, 2 no-JS; actual count only upon verified run. Desired 404 raw files, 8 fixed, no duplicate build. Current origin future recipe uses schema tria-r102-studio-legacy-import-current-origin-v1, mode fresh_for_observation, exact same source and actual same Pages compileOrigin run/attempt/job plus exact built shape, root-controlled. No current runner/product/CI changes here.

The old helper is an expected-red observation, not a green test. R101 historical source binding and all prior guards remain untouched. A setup failure, missing actual source provenance, missing or extra raw files, partial result, or exit2 fails closed.
