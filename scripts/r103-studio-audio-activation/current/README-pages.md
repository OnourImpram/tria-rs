# R103 permanent Pages audio-activation gate

This gate observes the already-built actual Pages Studio in desktop (1440×900)
and mobile (390×844) Chromium using the original Playwright 1.62.1 test and
independent Python verifier. The five original frozen R103 OLD proof files are
literal unchanged copies; their hashes and the source-only controlled-stub
test are checked against the actual current Git tree. The OLD baseline remains
a separately identified accepted R102 artifact, not a current result.

The ordinary build job invokes:

```sh
bash scripts/r103-studio-audio-activation/current/run-current.sh \
  "$GITHUB_WORKSPACE" "$GITHUB_WORKSPACE/pages" \
  "$RUNNER_TEMP/studio-pages.build.json" \
  "$RUNNER_TEMP/pages-browser-evidence/studio-audio-activation"
```

The preparation step accepts only the true provider build job, actual
`GITHUB_SHA`, clean tracked source, sole current Pages output and fresh-build
Studio binding. It validates all literal compiler inputs, embedded WASM,
the complete Pages static inventory and output bytes. There is no extra
compiler invocation, package installation, browser launch outside the frozen
runner, artifact fetch, or generated product mutation.

The genuine browser uses trusted activation and the browser's native
AudioWorklet context. The eight exact observations must yield six corrected
fault cases, two unchanged healthy controls and no false-On OLD cases.
Observation includes actual finite nonzero Rust/WASM f32 PCM sent to the
real MessagePort, not physical sound, a GPU result or device performance.
The number of PCM snapshots depends on host scheduling; the independent
verifier checks every observed sample wire, exact raw hash and exact
inventory. A fixed number of real sends is not fabricated.

An additional 24 deterministic controlled-stub source checks cover pending
resume/suspend, prepublication/cleanup/runtime faults and stale ownership.
The source receipt is joined to the literal current input. These pure tests
are additional, never a substitute for the actual trusted browser proof.

All original JSON, exit/stderr, eight trace files and observed PCM bytes are
retained in the existing Pages evidence artifact. Success requires the
unchanged independent frozen verifier with `--expect desired`, exact
raw/metadata inventories and one strict `SHA256SUMS` manifest. The hard marker
reports actual raw/PCM/archive counts. A failure preserves available partial
evidence and blocks ordinary Pages publication; no alternate pass path.
