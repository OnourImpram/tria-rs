#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r73-impulse-old-bound.sh E H EXPECTED_HELPER' >&2; exit 64; }
E=$1;H=$2;helper=$3
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H");repo=$(pwd)
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
capture lineage python3 -B "$H/bind-r73-impulse-old.py" --phase verify --repo "$repo" --helper "$helper" --helper-dir "$H" --out "$E/lineage.json"
capture versions bash -euo pipefail -c 'rustc --version; cargo --version; test "$(rustc --version)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"; test "$(cargo --version)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"'
if [[ $(cat "$E/lineage.exit") == 0 && $(cat "$E/versions.exit") == 0 ]]; then
 capture focused bash "$H/run-r73-impulse.sh" old "$E/focused" "$H"
fi
(cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
[[ $(cat "$E/lineage.exit") == 0 && $(cat "$E/versions.exit") == 0 && $(cat "$E/focused.exit") == 0 ]]
