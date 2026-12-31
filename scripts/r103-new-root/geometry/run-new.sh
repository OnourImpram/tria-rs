#!/usr/bin/env bash
# Host-owned isolated NEW proof. Official reference and prior native raw join offline only.
set -euo pipefail
[[ $# = 2 ]] || { echo 'usage: run-new.sh LANE EVIDENCE' >&2; exit 2; }
D="$(cd -- "$(dirname -- "$0")" && pwd)"
W="$(cd -- "$1" && pwd)"
E="$(realpath -m -- "$2")"
[[ ! -e "$E" && "$E" != "$W" && "$E" != "$W/"* ]]
mkdir -p "$E"
manifest() { (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish() { local rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"; }
trap finish EXIT
cd "$W"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BT=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
NT=f466d5f69177baf6d075eaefbe532eea73a92cb1
PATCH="$D/r103-torus-knot-frozen.patch"
PRODUCT="$D/r103-torus-knot-product.patch"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$NT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
[[ "$(sha256sum "$PATCH" | cut -d' ' -f1)" == 5b4b5280204b6d14cd4a0b0dc46d0c8458c8f2bfe51c8f65e48bc072980c4444 ]]
[[ "$(sha256sum "$PRODUCT" | cut -d' ' -f1)" == 935e1b1c6403edc9c72a4f40776ba6067d272b77f0d44258c677f377d869615a ]]
cat > "$E/source-files.sha256" <<'PIN'
11fe53603470667c17b2189fad9de70bde5117c4dccb8560e057c2429f319476  crates/tria-geometry/tests/r103_torus_knot_frame.rs
bedd44bd23e92580f0d18b090463afd9739090a20c3c4437b4602175ede13312  scripts/r103-torus-knot-reference.mjs
3c28f8e8c6b633a77a21f22c9bc1bff7305dd65b5cc055451451350b8ce6c874  scripts/verify-r103-torus-knot.py
c2d224ccef5f02d1c2992ee4d3c85a191fd3e2ed4ef7706076340e1dc2e4e43d  crates/tria-geometry/src/advanced.rs
PIN
sha256sum --strict -c "$E/source-files.sha256" > "$E/source-files.log"
git apply --reverse --check --whitespace=error "$PATCH"
git apply --reverse --check --whitespace=error "$PRODUCT"
{ git rev-parse HEAD HEAD^{tree} HEAD^ HEAD^^{tree}; git diff --name-status HEAD^ HEAD; } > "$E/source-origin.txt"
git cat-file commit HEAD > "$E/lane-commit.txt"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; node --version > "$E/node.txt"
export CARGO_TERM_COLOR=never RUST_BACKTRACE=0
# The official reference and old raw evidence were admitted independently from
# run 52951459175. No external fetch, re-execution or old artifact download here.
printf '%s\n' 'offline_join_required' 'old_run=52951459175' 'old_artifact=18324163292' 'old_archive_sha256=b2883c415daba7fd249b1114016852e4f4c0b00092cda6b0885d5c2b0d37f893' 'reference_sha256=f6e15e433342fdfbfa43c967e25a04c702e39a9174df101dc28f5fcdd1b2c04b' > "$E/reference-origin.txt"
ok=0
for mode in debug release; do
  cmd=(cargo test --locked --manifest-path crates/tria-geometry/Cargo.toml)
  [[ "$mode" = release ]] && cmd+=(--release)
  cmd+=(--test r103_torus_knot_frame -- --nocapture --test-threads=1)
  printf '%s\n' "${cmd[*]}" > "$E/$mode.command.txt"
  rc=0
  "${cmd[@]}" > "$E/$mode.stdout" 2> "$E/$mode.stderr" || rc=$?
  printf '%s\n' "$rc" > "$E/$mode.exit"
  guard=0
  python3 -B scripts/verify-r103-torus-knot.py --mode corrected --stdout "$E/$mode.stdout" --stderr "$E/$mode.stderr" --exit "$E/$mode.exit" --output "$E/$mode-receipt.json" > "$E/$mode-guard.stdout" 2> "$E/$mode-guard.stderr" || guard=$?
  printf '%s\n' "$guard" > "$E/$mode-guard.exit"
  [[ "$guard" = 0 && ! -s "$E/$mode-guard.stderr" ]] || ok=1
  grep -E '^R103_KNOT_OBS |^test result:' "$E/$mode.stdout" || true
  cat "$E/$mode-guard.stdout"
  if [[ "$guard" != 0 ]]; then tail -n 25 "$E/$mode-guard.stderr"; fi
done
# Debug/release must retain the exact actual raw source records, apart from
# unrelated libtest process timings and compiler diagnostics.
if [[ "$ok" = 0 ]]; then
  python3 -B - "$E" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1]); a=json.loads((p/'debug-receipt.json').read_bytes());b=json.loads((p/'release-receipt.json').read_bytes());assert a['native']==b['native'] and a['statuses']==b['statuses'] and a['reference'] is None and b['reference'] is None and a['prior'] is None and b['prior'] is None
for mode in ('debug','release'):
 lines=(p/(mode+'.stdout')).read_text().splitlines()
 records=[line[line.index('R103_KNOT_'):] for line in lines if any(k in line for k in ('R103_KNOT_MESH ','R103_KNOT_ROW ','R103_KNOT_INDEX ','R103_KNOT_OBS ','R103_KNOT_INVALID '))]
 (p/(mode+'-raw-records.txt')).write_text('\n'.join(records)+'\n')
assert (p/'debug-raw-records.txt').read_bytes()==(p/'release-raw-records.txt').read_bytes()
print('R103_KNOT_NEW_JOIN exact debug/release raw records')
PY
fi
test -z "$(git status --porcelain --untracked-files=no)"
test "$ok" = 0
printf '%s\n' 'R103_KNOT_NEW_CURRENT_ONLY_HARD_PASS native=2 profiles=debug,release each=6 green; raw exact; official/prior offline join required' > "$E/complete.txt"
