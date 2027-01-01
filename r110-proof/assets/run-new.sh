#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
lane="$(realpath "$1")"
out="$(realpath -m "$2")"
test ! -e "$out"
cd "$lane"
test "$(sha256sum scripts/verify-r110-ply-header.py | cut -d' ' -f1)" = 4c17fa8480348ef61ef4812ddd368fad18ca498e7309a1a5222c6cbb24ee9d2a
mkdir -p "$out"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$out/source.txt"
rc=0
for profile in debug release; do
    d="$out/$profile"; mkdir -p "$d"
    mode=()
    if [[ "$profile" = release ]]; then mode=(--release); fi
    cmd=(cargo test --locked -p tria-geometry --all-features "${mode[@]}" --test r110_ply_header_terminator -- --nocapture --test-threads=1)
    printf '%q ' "${cmd[@]}" > "$d/native.command"; printf '\n' >> "$d/native.command"
    status=0
    CARGO_TERM_COLOR=never "${cmd[@]}" > "$d/native.stdout" 2> "$d/native.stderr" || status=$?
    printf '%s\n' "$status" > "$d/native.exit"
    verified=0
    python3 -B scripts/verify-r110-ply-header.py native new "$d/native.stdout" "$d/native.stderr" "$status" > "$d/receipt.json" 2> "$d/guard.stderr" || verified=$?
    printf '%s\n' "$verified" > "$d/guard.exit"
    cat "$d/native.stdout"; cat "$d/native.stderr" >&2; cat "$d/receipt.json"; cat "$d/guard.stderr" >&2
    if [[ "$status" != 0 || "$verified" != 0 || -s "$d/guard.stderr" ]]; then rc=1; fi
done
if [[ "$rc" = 0 ]]; then
python3 -B - "$out" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/'debug/receipt.json').read_text());b=json.loads((p/'release/receipt.json').read_text())
assert a['rows']==b['rows']==112 and a['oldDivergences']==b['oldDivergences']==0
assert a['expect']==b['expect']=='new'
assert a['literalRowsSha256']==b['literalRowsSha256']
print('R110 PLY complete literal native rows agree debug/release')
PY
fi
exit "$rc"
