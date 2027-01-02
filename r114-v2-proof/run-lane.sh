#!/usr/bin/env bash
set -euo pipefail
test "$#" = 4
P=$(realpath "$1"); kind=$2; group=$3; O=$(realpath -m "$4")
test ! -e "$O"; mkdir "$O"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
case "$kind:$group" in
 cpu:native|assets:native) ;;
 *) exit 2;;
esac
profiles=(debug release)
result=0
for profile in "${profiles[@]}"; do
 p="$O/$profile"; mkdir "$p"
 args=(cargo test --locked --offline)
 [[ "$profile" != release ]] || args+=(--release)
 case "$kind" in
 cpu) args+=(-p tria-render --all-features --lib r114_raw_point_picker_tests::);;
 assets) args+=(-p tria --all-features --test r114_mtl_mapd);;
 esac
 args+=(-- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 guard=0
 case "$kind" in
 cpu) python3 -B "$P/cpu/verify.py" --phase old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 assets) python3 -B scripts/verify-r114-mtl-mapd.py --root "$PWD" --mode old --route native --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 esac
 printf '%s\n' "$guard" > "$p/guard.exit"
 if [[ "$rc" != 101 || "$guard" != 0 || -s "$p/guard.stderr" ]]; then result=1; fi
done
if [[ "$result" = 0 ]]; then
 rc=0; python3 -B - "$O" "$kind" > "$O/profile-pair.stdout" 2> "$O/profile-pair.stderr" <<'PYPAIR' || rc=$?
import json,pathlib,sys
p=pathlib.Path(sys.argv[1]);kind=sys.argv[2]
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
assert a==b
print('R114 V2',kind,'exact debug/release retained observer parity')
PYPAIR
 printf '%s\n' "$rc" > "$O/profile-pair.exit"
 [[ "$rc" = 0 ]] || result=1
fi
test -z "$(git status --porcelain)"
exit "$result"
