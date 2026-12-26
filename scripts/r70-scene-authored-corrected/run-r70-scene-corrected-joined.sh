#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r70-scene-corrected-joined.sh E H EXPECTED_HELPER_COMMIT' >&2; exit 64; }
E=$1; H=$2; expected_helper=$3
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H");repo=$(pwd)
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
 return 0
}
capture lineage python3 -B "$H/verify-r70-scene-corrected-joined.py" --phase inputs --repo "$repo" --helper "$expected_helper" --helper-dir "$H" --evidence "$E" --out "$E/lineage.json"
[[ $(cat "$E/lineage.exit") == 0 ]]
capture versions bash -euo pipefail -c 'rustc --version; cargo --version; cargo fmt --version; cargo clippy --version'
capture fmt cargo fmt --manifest-path crates/tria-scene/Cargo.toml -- --check
capture clippy cargo clippy --locked -p tria-scene --all-features --all-targets -- -D warnings
capture focused bash "$H/run-r70-scene-authored.sh" corrected "$E/focused" "$H"
capture full-debug cargo test --locked -p tria-scene --all-features --no-fail-fast
capture full-release cargo test --locked --release -p tria-scene --all-features --no-fail-fast
capture joined python3 -B "$H/verify-r70-scene-corrected-joined.py" --phase joined --repo "$repo" --helper "$expected_helper" --helper-dir "$H" --evidence "$E" --out "$E/joined.json"
(cd "$E";find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
[[ $(cat "$E/joined.exit") == 0 ]]
