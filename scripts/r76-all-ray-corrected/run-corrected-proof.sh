#!/usr/bin/env bash
set -euo pipefail
[[ $# == 4 ]] || { echo 'usage: run-corrected-proof.sh E H OLD THREE_R188_TGZ' >&2; exit 64; }
E=$(realpath -m "$1");H=$(realpath "$2");OLD=$(realpath "$3");TAR=$(realpath "$4")
: "${GITHUB_SHA:?exact helper source}"
test ! -e "$E";mkdir -p "$E"
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
archive(){ (cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS); }
trap archive EXIT
args=(--repo "$PWD" --helper "$GITHUB_SHA" --old "$OLD" --evidence "$E")
capture inputs python3 -B "$H/verify-joined.py" --phase inputs "${args[@]}" --out "$E/inputs.json"
[[ $(cat "$E/inputs.exit") == 0 ]] || { cat "$E/inputs.log";exit 1; }
capture versions bash -c 'rustc -Vv && cargo -V && test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" && test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"'
[[ $(cat "$E/versions.exit") == 0 ]]
capture primary bash "$H/primary/run-r76-all-ray.sh" corrected "$E/primary" "$H/primary" "$TAR"
capture boundary bash "$H/boundary/run-max-distance.sh" corrected "$E/boundary" "$H/boundary"
capture midpoint bash "$H/midpoint/run-midpoint.sh" corrected "$E/midpoint" "$H/midpoint"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags=(--release)
 capture "$profile-geometry" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --no-fail-fast
done
capture joined python3 -B "$H/verify-joined.py" --phase joined "${args[@]}" --out "$E/receipt.json"
[[ $(cat "$E/joined.exit") == 0 ]] || { cat "$E/joined.log";exit 1; }
