#!/usr/bin/env bash
set -euo pipefail
[[ $# == 5 ]] || { echo 'usage: run-old-proof.sh E H HELPER TEST TEST_TREE' >&2; exit 64; }
E=$1; H=$2; helper=$3; test=$4; tree=$5
[[ ! -e "$E" ]]; mkdir -p "$E"; E=$(realpath "$E"); H=$(realpath "$H")
capture() {
  local name=$1 rc=0; shift
  "$@" >"$E/$name.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" >"$E/$name.exit"
}
archive() { (cd "$E"; find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS); }
trap archive EXIT
capture lineage python3 -B "$H/verify-old-source.py" --repo "$PWD" --helper-dir "$H" --helper "$helper" --test "$test" --test-tree "$tree" --out "$E/lineage.json"
[[ $(cat "$E/lineage.exit") == 0 ]]
capture versions bash -euo pipefail -c 'rustc -Vv; cargo -V; test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"; test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"'
[[ $(cat "$E/versions.exit") == 0 ]]
capture focused bash "$H/run-r75-wide-ray.sh" old "$E/focused" "$H"
[[ $(cat "$E/focused.exit") == 0 ]]
