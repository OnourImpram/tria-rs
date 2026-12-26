#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-old-proof.sh E H EXPECTED_HELPER_COMMIT' >&2; exit 64; }
E=$1;H=$2;helper=$3
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H");repo=$(pwd)
capture() {
 local n=$1 rc=0;shift
 "$@" >"$E/$n.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$n.exit"
}
archive() {(cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS);}
trap archive EXIT
capture lineage python3 -B "$H/verify-old-lineage.py" --phase inputs --repo "$repo" --helper "$helper" --helper-dir "$H" --out "$E/lineage.json"
[[ $(cat "$E/lineage.exit") == 0 ]]
capture versions bash -euo pipefail -c 'rustc -Vv; cargo -V; test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"; test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"'
[[ $(cat "$E/versions.exit") == 0 ]]
capture focused bash "$H/run-r74-mesh-sweep.sh" old "$E/focused" "$H"
[[ $(cat "$E/focused.exit") == 0 ]]
