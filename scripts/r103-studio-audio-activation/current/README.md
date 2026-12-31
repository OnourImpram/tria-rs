# R103 targeted Studio NEW host

Only the already admitted R103 OLD witness is reused: the five frozen OLD
files remain byte-identical. No new test is substituted for the six recorded
old-red browser observations. The exact targeted product source is the
one-file Studio-only corrected product child of accepted R102 main
ac966eebf065259d76d2672d8a2316fd93d3de56, tree
d47a88c50f7d7171351dd5f921e026f7d2747d5b, and index.html SHA256
ac7b127a0f0e13a1d25bb6b79332eaf9d8438fca43eb42350418a654cb49ea1c.

**Source ownership:** the actual provider helper commit T must be a direct
child of the exact targeted product commit B (T HEAD equals the real
GITHUB_SHA). B in turn has sole parent accepted R102 and exactly one changed
tracked file, apps/studio/index.html. This is required by the immutable
browser/guard, not inferred from a build receipt. Never inject a substitute
GITHUB_SHA or label a local synthetic test commit as hosted HEAD. Existing
root prepare may check out B, but cannot independently create an unrelated
local product commit and satisfy the frozen parent check.

Runner dependencies: Rust 1.101.0, wasm32-unknown-unknown target,
wasm-bindgen-cli 0.2.105, Node 24.22.3/npm 11.19.1, Python3, Playwright 1.62.1
official pinned Chromium 151.0.7922.34. Install Playwright
with no npm lifecycle; the frozen actual browser confirms exact version, no
extra launch required.

After real checkout, source pins and dependencies, execute:
```bash
bash scripts/r103-studio-audio-activation/current/run-new.sh \
  "$GITHUB_WORKSPACE" "$RUNNER_TEMP/lane" "$RUNNER_TEMP/r103-studio-new-evidence"
```

The helper checks the exact clean source and frozen test pins before any build.
The only actual Studio build is the existing official `scripts/studio.py`
invoked from B with a fresh output and report; no `--no-build`, no prior HTML
or binding, no unrelated Pages build. It preserves the actual build stdout,
compiler stderr, exit, literal HTML and build binding. The independent current
origin binds exact host, candidate, provider run/job/attempt, complete current
Studio build input closure and embedded WASM, and verifies same-job successful
build plus actual source literal. Then the additional corrected source-only
controls (24 exact checks, no browser/audio claim) execute on B. Finally the
unchanged frozen old browser/guard observes both desktop and mobile on that
fresh build with real trusted activation and literal WebAudio f32 PCM.

Pass requires real browser exit zero and exact pure raw guard exit zero, six
fixed target outcomes and two retained healthy, all raw/manifest bytes, no
unexpected runtime/network errors, actual current build binding and unchanged
source. Raw PCM counts may legitimately vary with real host scheduling, but
all actual captured f32 bytes and counts are validated; no physical audible
output claim. A failure is never converted to a pass; EXIT trap retains
SHA256SUMS for partial evidence. The workflow always uploads the fresh
evidence directory, then joins proof outcome, upload outcome and numeric
artifact ID. Do not repeat the old browser or perform another compile.

This targeted helper is not yet the ordinary integrated Pages gate: that future
gate must reuse the actual same-job Pages-built HTML without an extra Studio
compile, and scope its broader source/commit proof accordingly. No remote
execution or integration is requested by this helper.
