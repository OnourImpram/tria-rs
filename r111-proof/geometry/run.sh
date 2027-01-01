#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
L=$(realpath "$1"); O=$(realpath -m "$2"); H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
test ! -e "$O"; mkdir -p "$O"
cd "$L"
test "$(git show -s --format=%P HEAD)" = 6d7f1c722cfc0820a4e9d3ae88d59a197d1b08ec
test "$(git rev-parse HEAD^{tree})" = c272020845cfcf269f40342417ebe528b68d5309
test -z "$(git status --porcelain)"
printf '%s  %s\n' 4986ff489c42d268cf8070278261f3bad78c2aac2f0afc38be348ad9cca1eca8 crates/tria-geometry/src/shapes.rs 2c85ded72ceffbb9d7f642b00cef2e159158c8cfd3a8a94d30b5bd4409bb0e4b crates/tria-geometry/tests/r111_ring_radial.rs f8046178ee1ab4f09f07ad65e9424596b97949552170e96e690d3792da878297 "$H/verify-ring.py" | sha256sum --strict -c
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
for profile in debug release; do
 p="$O/$profile"; mkdir "$p"
 args=(cargo test --locked -p tria-geometry)
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(--test r111_ring_radial -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 guard=0; python3 -B "$H/verify-ring.py" --phase new --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?
 printf '%s\n' "$guard" > "$p/guard.exit"
done
for profile in debug release; do test "$(cat "$O/$profile/guard.exit")" = 0; done
python3 -B - "$O" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1])
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
assert a['rows']==b['rows']
print('R111 ring NEW exact debug/release raw marker parity')
PY
python3 -B - "$O" "$H/actual-old-receipt.json" <<'PY'
import pathlib,json,sys
p=pathlib.Path(sys.argv[1]);old=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
assert old['phase']=='old' and old['status']==101
for profile in ('debug','release'):
 new=json.loads((p/profile/'receipt.json').read_bytes())
 assert new['phase']=='new' and new['status']==0
 for name, row in old['rows'].items():
  if name in ('large_annulus_four_rows','large_disc_two_rows'):
   assert row[1:] == ['ERR NonFiniteVertex','FAILED'] and new['rows'][name][2]=='ok'
  else: assert new['rows'][name]==row
print('R111 ring actual OLD→NEW: four literal healthy rows, two extreme typed failures corrected')
PY
test -z "$(git status --porcelain)"
