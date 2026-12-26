#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r73-impulse-corrected.sh E H EXPECTED_HELPER_COMMIT' >&2; exit 64; }
E=$1;H=$2;helper=$3
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H");repo=$(pwd)
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
archive() {
 (cd "$E"; find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
}
trap archive EXIT
args=(--repo "$repo" --helper "$helper" --helper-dir "$H" --evidence "$E")
capture lineage python3 -B "$H/verify-r73-impulse-corrected.py" --phase inputs "${args[@]}" --out "$E/lineage.json"
[[ $(cat "$E/lineage.exit") == 0 ]]
capture versions bash -euo pipefail -c 'rustc --version; cargo --version; cargo fmt --version; cargo clippy --version'
capture fmt cargo fmt --manifest-path crates/tria-physics/Cargo.toml -- --check
capture clippy cargo clippy --locked -p tria-physics --all-features --all-targets -- -D warnings
capture primary bash "$H/run-r73-impulse.sh" corrected "$E/primary" "$H"
capture supplement bash "$H/run-r73-impulse-linear.sh" corrected "$E/supplement" "$H"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags+=(--release)
 capture full-"$profile" cargo test --locked "${flags[@]}" -p tria-physics --all-features --no-fail-fast
done
capture joined python3 -B "$H/verify-r73-impulse-corrected.py" --phase joined "${args[@]}" --out "$E/joined.json"
[[ $(cat "$E/joined.exit") == 0 ]]
