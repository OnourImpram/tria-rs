#!/usr/bin/env bash
set -euo pipefail
P=scripts/r97-punctual-lighting-corrected
E="$PWD/dist/r97-punctual-lighting-corrected-proof"
[[ ! -e "$E" ]]
mkdir -p "$E"
export CARGO_TARGET_DIR="$RUNNER_TEMP/r97-punctual-lighting-corrected-target"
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
  cp "$P/helper-pins.sha256" "$P/base-source.sha256" "$P/canonical-source.sha256" "$P/preformat-source.sha256" "$P/normalized-source.sha256" "$P/preformat-changes.json" "$P/formatter-origin.json" "$P/official-source.json" "$P/prior-r96.json" "$P/prior-r97-old.json" "$P/fixture-pins.json" "$P/cross-owner-pins.json" "$P/old-bound-pins.json" "$P/own-product-pins.json" "$E/"
  python3 -B "$P/verify-source.py" >"$E/source-check-before.json"
  python3 -B "$P/verify-official.py" "$official" >"$E/official-source-replay.txt"
  python3 -B "$P/oracle.py" >"$E/pure-oracle.json"
  python3 -B "$P/raw_guard.py" --self-test >"$E/raw-pure.log"
  python3 -B "$P/verify.py" --self-test >"$E/parser-pure.log"
  python3 -c 'import json,os; print(json.dumps({k:os.environ[k] for k in ("GITHUB_JOB","GITHUB_RUN_ATTEMPT","GITHUB_RUN_ID","GITHUB_SHA","RUNNER_ARCH","RUNNER_OS","GITHUB_WORKSPACE","RUNNER_TEMP","CARGO_TARGET_DIR")},sort_keys=True))' >"$E/host.json"
  rustc +1.101.0 -Vv >"$E/rustc.txt"
  cargo +1.101.0 -V >"$E/cargo.txt"
  : >"$E/commands.txt"
  run_capture fetch cargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml
  [[ "$(cat "$E/fetch.exit")" == 0 ]]
  for profile in debug release; do
    mkdir -p "$E/$profile" "$E/primary/$profile" "$E/retained-r96/$profile"
    mode=()
    [[ "$profile" == release ]] && mode+=(--release)
    run_capture "$profile/api" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r97_punctual_lighting_api --no-run --message-format=json
    TRIA_R97_PUNCTUAL_LIGHTING_RAW="$E/primary/$profile" run_capture "$profile/legacy" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r97_punctual_lighting_legacy -- r97_legacy_punctual_lighting_complete_panels --exact --show-output --test-threads=1
    TRIA_R97_PUNCTUAL_LIGHTING_RAW="$E/primary/$profile" run_capture "$profile/desired" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r97_punctual_lighting_desired -- r97_desired_punctual_lighting_complete_panels --exact --show-output --test-threads=1
    TRIA_R97_PUNCTUAL_LIGHTING_RAW="$E/primary/$profile" run_capture "$profile/atomic" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r97_punctual_lighting_desired -- r97_desired_punctual_lighting_atomic_denials --exact --show-output --test-threads=1
    TRIA_R96_FLAT_SHADING_RAW="$E/retained-r96/$profile" run_capture "$profile/r96-legacy" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r96_flat_shading_legacy -- r96_legacy_indexed_flat_shading_reference_panels --exact --show-output --test-threads=1
    TRIA_R96_FLAT_SHADING_RAW="$E/retained-r96/$profile" run_capture "$profile/r96-desired" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r96_flat_shading_desired -- r96_desired_indexed_flat_shading_complete_panels --exact --show-output --test-threads=1
    TRIA_R96_FLAT_SHADING_RAW="$E/retained-r96/$profile" run_capture "$profile/r96-atomic" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml "${mode[@]}" --test r96_flat_shading_desired -- r96_desired_indexed_flat_shading_atomic_denials --exact --show-output --test-threads=1
  done
  git status --porcelain --untracked-files=all > "$E/status-after.txt"
  [[ ! -s "$E/status-after.txt" ]]
  python3 -B "$P/verify-source.py" >"$E/source-check-after.json"
  cmp "$E/source-check-before.json" "$E/source-check-after.json"
}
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
