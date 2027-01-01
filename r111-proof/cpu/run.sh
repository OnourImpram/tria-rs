#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
L=$(realpath "$1"); O=$(realpath -m "$2"); H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
test ! -e "$O"; mkdir -p "$O"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = b124dea22928fd56a5beea385c20cda8e2ff252a
test "$(git show -s --format=%P HEAD)" = 6d7f1c722cfc0820a4e9d3ae88d59a197d1b08ec
test -z "$(git status --porcelain)"
printf '%s  %s\n%s  %s\n' 3edda0a47a0019c50fa87592c6400202149d47f575a22ae243e13821bf8d6c04 crates/tria-render/src/raster.rs c2d954fda3fea14cc6cd40059895a237e5c7829d533bc5cfb7673d071c0598a4 crates/tria-render/src/r111_csm_rest_stream_tests.rs | sha256sum --strict -c
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
for profile in debug release; do
 p="$O/$profile"; mkdir "$p"; mkdir "$p/raw"
 args=(cargo test --locked -p tria-render --lib)
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(raster::r111_csm_rest_stream_tests:: -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command.txt"; printf '\n' >> "$p/command.txt"
 rc=0; TRIA_R111_CSM_REST_RAW="$p/raw" "${args[@]}" > "$p/stdout.log" 2> "$p/stderr.log" || rc=$?
 printf '%s\n' "$rc" > "$p/exit.txt"
 python3 -B "$H/verify.py" --phase new --stdout "$p/stdout.log" --stderr "$p/stderr.log" --exit "$rc" --raw "$p/raw" > "$p/receipt.json"
done
python3 -B - "$O" <<'PY2'
import pathlib,json,sys
p=pathlib.Path(sys.argv[1]);a=json.loads((p/'debug/receipt.json').read_bytes());b=json.loads((p/'release/receipt.json').read_bytes());assert a==b
print('R111 CSM new debug/release exact raw and work parity')
PY2
python3 -B - "$O" "$H/actual-old-receipt.json" <<'PY2'
import pathlib,json,sys
p=pathlib.Path(sys.argv[1]); old=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
for profile in ('debug','release'):
 new=json.loads((p/profile/'receipt.json').read_bytes())
 assert old['rawSHA256']==new['rawSHA256'] and new['rawFiles']==153
print('Exact prior actual OLD raw digest inventory matches all 306 NEW raw files')
PY2
test -z "$(git status --porcelain)"
