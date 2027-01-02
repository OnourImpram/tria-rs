#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; O=$(realpath -m "$3")
case "$kind" in
 geometry|assets) ;;
 *) exit 2 ;;
esac
test ! -e "$O"; mkdir -p "$O"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
for profile in debug release; do
 p="$O/$profile"; mkdir "$p"
 if [[ "$kind" = geometry ]]; then
  args=(cargo test --locked --offline -p tria-geometry)
  test "$(git rev-parse HEAD^{tree})" = f3e71e10c85fabbb818129d33da12884cb75c522
  name=r112_terrain_boundary_normals
 else
  args=(cargo test --locked --offline -p tria-geometry)
  test "$(git rev-parse HEAD^{tree})" = fe4efc86e3f102ddc0279ab78aa76608226b3b28
  name=r112_stl_facet_boundaries
 fi
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(--test "$name" -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 verify=0
 if [[ "$kind" = geometry ]]; then
  python3 -B "$P/geometry/verify.py" --phase new --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || verify=$?
 else
  python3 -B scripts/verify-r112-stl-facet-boundaries.py --root "$PWD" --route native --mode new --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || verify=$?
 fi
 printf '%s\n' "$verify" > "$p/guard.exit"
done
for profile in debug release; do
 test "$(cat "$O/$profile/exit")" = 0
 test "$(cat "$O/$profile/guard.exit")" = 0
 test ! -s "$O/$profile/guard.stderr"
 python3 -B "$P/verify-native-pair.py" "$kind" "$O/$profile" > "$O/$profile/pair.json"
done
python3 -B - "$O" "$kind" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1])
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
if sys.argv[2]=='geometry': assert a['rows']==b['rows']
else: assert a==b
print('R112',sys.argv[2],'debug/release exact retained observer parity')
PY
test -z "$(git status --porcelain)"
