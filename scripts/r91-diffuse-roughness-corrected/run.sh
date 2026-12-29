#!/usr/bin/env bash
set -euo pipefail
P=scripts/r91-diffuse-roughness-corrected
E="$PWD/dist/r91-diffuse-roughness-corrected-proof"
[[ ! -e "$E" ]]
mkdir -p "$E"
export CARGO_TARGET_DIR="$RUNNER_TEMP/r91-diffuse-roughness-corrected-target"
export CARGO_INCREMENTAL=0 CARGO_TERM_COLOR=never RUSTUP_TOOLCHAIN=1.101.0 PYTHONDONTWRITEBYTECODE=1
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
  cp "$P/helper-pins.sha256" "$P/base-source.sha256" "$P/source.sha256" "$P/preformat-source.sha256" "$P/normalized-source.sha256" "$P/formatter-origin.json" "$P/official-source.json" "$P/prior-r90.json" "$P/prior-r91-old.json" "$E/"
  python3 -B "$P/verify-source.py" >"$E/source-check-before.json"
  python3 -B "$P/verify-official.py" "$official" >"$E/official-source-replay.txt"
  python3 -B "$P/oracle.py" --self-test >"$E/pure-oracle.json"
  python3 -B "$P/verify.py" --self-test >"$E/parser-pure.log"
  python3 -c 'import json,os; print(json.dumps({k:os.environ[k] for k in ("GITHUB_JOB","GITHUB_RUN_ATTEMPT","GITHUB_RUN_ID","GITHUB_SHA","RUNNER_ARCH","RUNNER_OS")},sort_keys=True))' >"$E/host.json"
  rustc +1.101.0 -Vv >"$E/rustc.txt"
  cargo +1.101.0 -V >"$E/cargo.txt"
  : >"$E/commands.txt"
  run_capture fetch cargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml
  [[ "$(cat "$E/fetch.exit")" == 0 ]]
  for profile in debug release; do
    mkdir -p "$E/$profile" "$E/primary/$profile" "$E/desired/$profile" "$E/retained-r90/primary/$profile" "$E/retained-r90/desired/$profile"
    mode=()
    [[ "$profile" == release ]] && mode+=(--release)
    run_capture "$profile/api" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r91_diffuse_roughness_api --no-run --message-format=json
    TRIA_R91_DIFFUSE_ROUGHNESS_RAW="$E/primary/$profile" run_capture "$profile/legacy" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r91_diffuse_roughness_legacy -- r91_legacy_diffuse_and_independent_baked_controls --exact --show-output --test-threads=1
    TRIA_R91_DIFFUSE_ROUGHNESS_RAW="$E/desired/$profile" run_capture "$profile/desired" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r91_diffuse_roughness_desired -- r91_desired_diffuse_roughness_and_atomic_admission --exact --show-output --test-threads=1
    TRIA_R90_SCREEN_ABSORPTION_RAW="$E/retained-r90/primary/$profile" run_capture "$profile/r90-legacy" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r90_screen_absorption_legacy -- r90_legacy_screen_refraction_and_baked_absorption_controls --exact --show-output --test-threads=1
    TRIA_R90_SCREEN_ABSORPTION_RAW="$E/retained-r90/desired/$profile" run_capture "$profile/r90-desired" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r90_screen_absorption_desired -- r90_desired_screen_refraction_absorption_and_atomic_admission --exact --show-output --test-threads=1
  done
  git status --porcelain --untracked-files=all > "$E/status-after.txt"
  [[ ! -s "$E/status-after.txt" ]]
  python3 -B "$P/verify-source.py" >"$E/source-check-after.json"
  cmp "$E/source-check-before.json" "$E/source-check-after.json"
}
# Preserve every actual failure channel. Do not disable collect's errexit via
# invocation inside an if/|| list; retain real compile and runtime failures.
export P E official
export -f run_capture collect
set +e
bash -euo pipefail -c collect
rc=$?
echo "$rc" >"$E/runner.exit"
python3 -B "$P/verify.py" "$E" >"$E/verified.json" 2>"$E/verify.stderr"
verify_rc=$?
echo "$verify_rc" >"$E/verify.exit"
set -e
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum >SHA256SUMS)
cat "$E/verified.json"
[[ "$rc" == 0 && "$verify_rc" == 0 ]]
