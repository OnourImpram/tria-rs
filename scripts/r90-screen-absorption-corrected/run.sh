#!/usr/bin/env bash
set -euo pipefail
P=scripts/r90-screen-absorption-corrected
E="$PWD/dist/r90-screen-absorption-corrected-proof"
[[ ! -e "$E" ]]
mkdir -p "$E"
export CARGO_TARGET_DIR="$RUNNER_TEMP/r90-screen-absorption-corrected-target"
export CARGO_INCREMENTAL=0 CARGO_TERM_COLOR=never RUSTUP_TOOLCHAIN=1.101.0
export PYTHONDONTWRITEBYTECODE=1
official="$1"
run_capture() {
  local phase="$1"; shift
  local rc=0
  printf '%s\t' "$phase" >> "$E/commands.txt"
  printf '%s ' "$@" >> "$E/commands.txt"
  printf '\n' >> "$E/commands.txt"
  "$@" >"$E/$phase.stdout" 2>"$E/$phase.stderr" || rc=$?
  echo "$rc" >"$E/$phase.exit"
}
collect() {
  cd "$GITHUB_WORKSPACE"
  sha256sum --strict -c "$P/helper-pins.sha256" >"$E/helper-check.txt"
  cp "$P/helper-pins.sha256" "$P/source.sha256" "$P/official-source.json" "$P/prior-old.json" "$P/formatter-origin.json" "$E/"
  python3 "$P/verify-source.py" >"$E/source-check-before.json"
  python3 "$P/verify-official.py" "$official" >"$E/official-source-replay.txt"
  python3 "$P/oracle.py" --self-test >"$E/pure-oracle.json"
  python3 -c 'import json,os; print(json.dumps({k:os.environ[k] for k in ("GITHUB_JOB","GITHUB_RUN_ATTEMPT","GITHUB_RUN_ID","GITHUB_SHA","RUNNER_ARCH","RUNNER_OS")},sort_keys=True))' >"$E/host.json"
  rustc +1.101.0 -Vv >"$E/rustc.txt"
  cargo +1.101.0 -V >"$E/cargo.txt"
  : >"$E/commands.txt"
  run_capture fetch cargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml
  [[ "$(cat "$E/fetch.exit")" == 0 ]]
  for profile in debug release; do
    mkdir -p "$E/$profile" "$E/primary/$profile" "$E/desired/$profile"
    mode=()
    [[ "$profile" == release ]] && mode+=(--release)
    run_capture "$profile/api" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r90_screen_absorption_api --no-run
    TRIA_R90_SCREEN_ABSORPTION_RAW="$E/primary/$profile" run_capture "$profile/legacy" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r90_screen_absorption_legacy -- r90_legacy_screen_refraction_and_baked_absorption_controls --exact --nocapture --test-threads=1
    TRIA_R90_SCREEN_ABSORPTION_RAW="$E/desired/$profile" run_capture "$profile/desired" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r90_screen_absorption_desired -- r90_desired_screen_refraction_absorption_and_atomic_admission --exact --nocapture --test-threads=1
    run_capture "$profile/r54" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r54_screen_refraction -- --nocapture --test-threads=1
  done
  git status --porcelain --untracked-files=all > "$E/status-after.txt"
  [[ ! -s "$E/status-after.txt" ]]
  python3 "$P/verify-source.py" >"$E/source-check-after.json"
  cmp "$E/source-check-before.json" "$E/source-check-after.json"
}
# Preserve failed observations, without erasing any actual status. The nested
# shell has errexit active; no if/|| conditional suppresses its error handling.
export P E official
export -f run_capture collect
set +e
bash -euo pipefail -c collect
rc=$?
echo "$rc" >"$E/runner.exit"
python3 "$P/verify.py" "$E" >"$E/verified.json" 2>"$E/verify.stderr"
verify_rc=$?
echo "$verify_rc" >"$E/verify.exit"
set -e
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum >SHA256SUMS)
cat "$E/verified.json"
[[ "$rc" == 0 && "$verify_rc" == 0 ]]
