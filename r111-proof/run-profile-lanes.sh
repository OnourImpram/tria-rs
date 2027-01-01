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
  args=(cargo test --locked -p tria-geometry)
  test "$(git rev-parse HEAD^{tree})" = a35cec4886cb7e52186490da3a194ff2fc8ac23d
  name=r111_ring_radial
 else
  args=(cargo test --locked -p tria --all-features)
  test "$(git rev-parse HEAD^{tree})" = 901f8965c27f140597886409eaa9678f160d367e
  name=r111_tga32_alpha
 fi
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(--test "$name" -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 verify=0
 if [[ "$kind" = geometry ]]; then
  python3 -B "$P/geometry/verify.py" --phase old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || verify=$?
 else
  python3 -B scripts/verify-r111-tga32-alpha.py --repo "$PWD" --route native --expect old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" --receipt "$p/receipt.json" > "$p/guard.stdout" 2> "$p/guard.stderr" || verify=$?
 fi
 printf '%s\n' "$verify" > "$p/guard.exit"
done
for profile in debug release; do
 test "$(cat "$O/$profile/guard.exit")" = 0
done
python3 -B - "$O" "$kind" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1])
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
if sys.argv[2]=='geometry': assert a['rows']==b['rows']
else:
 # Native marker digest binds exact parsed literal wire, decoder result and
 # actual owned GLB rows. The original complete streams remain preserved.
 for k in a.keys() & b.keys():
  if k not in ('stdoutBytes','stdoutSha256','stderrBytes','stderrSha256'):
   assert a[k]==b[k],k
print('R111',sys.argv[2],'debug/release exact retained observer parity')
PY
test -z "$(git status --porcelain)"
