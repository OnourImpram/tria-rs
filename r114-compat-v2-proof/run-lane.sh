#!/usr/bin/env bash
set -euo pipefail
test "$#" = 4
P=$(realpath "$1"); kind=$2; group=$3; O=$(realpath -m "$4")
test "$kind:$group" = assets:native
test ! -e "$O"; mkdir "$O"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
result=0
for profile in debug release; do
 p="$O/$profile"; mkdir "$p"
 args=(cargo test --locked --offline)
 [[ "$profile" != release ]] || args+=(--release)
 args+=(-p tria --all-features --test r114_mtl_mapd_compat -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 [[ "$rc" = 0 ]] || result=1
done
if [[ "$result" = 0 ]]; then
 rc=0
 python3 -B "$P/assets/verify-supplement-v2.py" --root "$PWD" --v1-pair-guard "$P/assets/verify-native-new-pair-v1.py" --v1-frozen-receipt "$P/assets/v1-frozen-independent-pair.json" --debug "$O/debug" --release "$O/release" > "$O/supplement-receipt.json" 2> "$O/guard.stderr" || rc=$?
 printf '%s\n' "$rc" > "$O/guard.exit"
 if [[ "$rc" != 0 || -s "$O/guard.stderr" ]]; then result=1; fi
else
 printf 'not-run\n' > "$O/guard.exit"
fi
test -z "$(git status --porcelain)"
exit "$result"
