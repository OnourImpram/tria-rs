#!/usr/bin/env bash
# Actual old/green source-only Studio control; never builds or starts a browser.
set -euo pipefail
[[ $# = 5 ]] || { echo "usage: $0 MODE SOURCE COMMIT TREE EVIDENCE" >&2; exit 2; }
M="$1"; R="$(realpath "$2")"; C="$3"; T="$4"; E="$(realpath -m "$5")"
[[ "$M" == old || "$M" == green ]]; [[ ! -e "$E" ]]; mkdir -p "$E"
S="$(cd "$(dirname "$0")" && pwd -P)"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
test "$(git -C "$R" rev-parse HEAD)" = "$C"
test "$(git -C "$R" rev-parse 'HEAD^{tree}')" = "$T"
test -z "$(git -C "$R" status --porcelain --untracked-files=no)"
node --version > "$E/node.txt"
printf '%s\n' "$(git -C "$R" rev-list --parents -n 1 HEAD)" > "$E/source.txt"
for f in context-events.test.cjs context-events-supplemental.test.cjs; do node --check "$S/$f"; done
run(){
 local key="$1" fixture="$2" guard="$3" rc=0
 TRIA_R104_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap "$S/$fixture" > "$E/$key.tap" 2> "$E/$key.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$key.exit"
 python3 -B "$S/$guard" --mode "$M" --source-root "$R" --expected-commit "$C" --expected-tree "$T" --tap "$E/$key.tap" --stderr "$E/$key.stderr" --exit "$E/$key.exit" > "$E/$key.receipt.json"
}
run original context-events.test.cjs verify.py
run supplemental context-events-supplemental.test.cjs verify-supplemental.py
python3 -B - "$M" "$E" <<'PY'
import json,sys
from pathlib import Path
m,e=sys.argv[1],Path(sys.argv[2]);a,b=(json.loads((e/(key+'.receipt.json')).read_text()) for key in ('original','supplemental'))
assert a['source']==b['source'] and (a['healthy'],b['healthy'])==(3,1)
assert (a['requiredRed']+b['requiredRed'],a['requiredPassed']+b['requiredPassed'])==((6,0)if m=='old'else(0,6))
PY
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 10
trap - EXIT
echo "R104_STUDIO_CONTEXT_PURE_HARD_PASS mode=$M healthy=4 required=6 observations=10 manifest=10 archive=11 source_extracted=1 browser=0"
