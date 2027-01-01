#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; O=$(realpath -m "$3")
case "$kind" in
 assets) ;;
 *) exit 2 ;;
esac
test ! -e "$O"; mkdir -p "$O"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
for profile in debug release; do
 p="$O/$profile"; mkdir "$p"
 args=(cargo test --locked -p tria --all-features)
 test "$(git rev-parse HEAD^{tree})" = 866d1e9d031760a3931d6971df4d1b4148770c54
 name=r111_tga32_alpha
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(--test "$name" -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 verify=0
 python3 -B scripts/verify-r111-tga32-alpha.py --repo "$PWD" --route native --expect new --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" --receipt "$p/receipt.json" > "$p/guard.stdout" 2> "$p/guard.stderr" || verify=$?
 printf '%s\n' "$verify" > "$p/guard.exit"
done
for profile in debug release; do
 test "$(cat "$O/$profile/guard.exit")" = 0
done
python3 -B - "$O" "$P/assets/actual-old-receipt.json" "$P/assets/projected-oracle.json" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1])
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
old=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
oracle=json.loads(pathlib.Path(sys.argv[3]).read_bytes())['native']
assert old['expect']=='old' and old['markers']==48 and old['divergences']==16
assert old['markerSha256']==oracle['oldMarkerSha256']
for current in (a,b):
 assert current['expect']=='new' and current['exit']==0 and current['passed']==5 and current['markers']==48 and current['divergences']==0
 assert current['markerSha256']==oracle['desiredProjectedMarkerSha256']
for k in a.keys() & b.keys():
 if k not in ('stdoutBytes','stdoutSha256','stderrBytes','stderrSha256'):
  assert a[k]==b[k],k
print('R111 native TGA actual NEW 48 rows, exact projected OLD control joins and debug/release parity')
PY
test -z "$(git status --porcelain)"
