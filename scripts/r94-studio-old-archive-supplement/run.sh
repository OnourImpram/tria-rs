#!/usr/bin/env bash
set -Eeuo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
test "$#" = 7
R="$1"; O="$2"; B="$3"; E="$4"; D="$5"; P="$6"; Q="$7"
cd "$R"; H=scripts/r94-studio-old-archive-supplement
mkdir -p "$Q"
trap 'rc=$?; printf "%s\n" "$rc" >"$Q/runner.exit"; exit "$rc"' EXIT
args=(--root "$R" --old-source "$O" --base "$B" --original "$E" --prior-download "$D" --pages "$P" --proof "$Q")
python3 -B "$H/verify.py" pre "${args[@]}" >"$Q/pre.json"
set +e
python3 -B scripts/r94-studio-selected-branch-glb/verify-selected-branch.py --expect old --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$O" --build-source "$B" --pages "$P" --binding "$O/scripts/r94-studio-selected-branch-glb-old/prior-studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json"|cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json"|cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json"|cut -d ' ' -f 1)" --evidence "$E/raw" >"$Q/replay.json" 2>"$Q/replay.stderr"
rc=$?;set -e;printf '%s\n' "$rc" >"$Q/replay.exit"
cat "$Q/replay.stderr"; test "$rc" = 0; test ! -s "$Q/replay.stderr"
cmp "$Q/replay.json" "$H/expected-pure-replay.json"
python3 -B "$H/verify.py" hard "${args[@]}" >"$Q/supplemental.json"
cat "$Q/supplemental.json"
