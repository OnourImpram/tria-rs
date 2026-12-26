#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r71-world-surface-corrected.sh E H EXPECTED_HELPER_COMMIT' >&2; exit 64; }
E=$1;H=$2;helper=$3
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H");repo=$(pwd)
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
args=(--repo "$repo" --helper "$helper" --helper-dir "$H" --evidence "$E")
capture lineage python3 -B "$H/verify-r71-world-surface-corrected.py" --phase inputs "${args[@]}" --out "$E/lineage.json"
[[ $(cat "$E/lineage.exit") == 0 ]]
capture versions bash -euo pipefail -c 'rustc --version; cargo --version; cargo fmt --version; cargo clippy --version'
capture fmt cargo fmt --manifest-path crates/tria-geometry/Cargo.toml -- --check
capture clippy cargo clippy --locked -p tria-geometry --all-features --all-targets -- -D warnings
capture focused bash "$H/run-r71-world-surface.sh" corrected "$E/focused" "$H"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags+=(--release)
 capture full-"$profile" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --no-fail-fast
 capture r63-"$profile" cargo test --locked "${flags[@]}" -p tria-geometry --test r63_closest_surface --test r63_closest_surface_legacy --test r63_closest_surface_rational -- --nocapture --test-threads=1
done
capture joined python3 -B "$H/verify-r71-world-surface-corrected.py" --phase joined "${args[@]}" --out "$E/joined.json"
(cd "$E"; find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
[[ $(cat "$E/joined.exit") == 0 ]]
