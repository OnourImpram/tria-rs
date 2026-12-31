#!/usr/bin/env bash
# Host-owned isolated OLD proof. Optional existing authenticated official tar.
set -euo pipefail
[[ $# = 2 || $# = 3 ]] || { echo 'usage: run-old.sh LANE EVIDENCE [EXACT_R188_TAR]' >&2; exit 2; }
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
OT=f4541f2c62202e21dbc6f7d7c8ef7706cbda7b57
PATCH="$D/r103-torus-knot-frozen.patch"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$OT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
[[ "$(sha256sum "$PATCH" | cut -d' ' -f1)" == 5b4b5280204b6d14cd4a0b0dc46d0c8458c8f2bfe51c8f65e48bc072980c4444 ]]
cat > "$E/source-files.sha256" <<'PIN'
11fe53603470667c17b2189fad9de70bde5117c4dccb8560e057c2429f319476  crates/tria-geometry/tests/r103_torus_knot_frame.rs
bedd44bd23e92580f0d18b090463afd9739090a20c3c4437b4602175ede13312  scripts/r103-torus-knot-reference.mjs
3c28f8e8c6b633a77a21f22c9bc1bff7305dd65b5cc055451451350b8ce6c874  scripts/verify-r103-torus-knot.py
f97e8013f2019aaa4b047466a8a1a6fbcd69346c5304f51cebc50ba8cebfb5c8  crates/tria-geometry/src/advanced.rs
PIN
sha256sum --strict -c "$E/source-files.sha256" > "$E/source-files.log"
git apply --reverse --check --whitespace=error "$PATCH"
{ git rev-parse HEAD HEAD^{tree} HEAD^ HEAD^^{tree}; git diff --name-status HEAD^ HEAD; } > "$E/source-origin.txt"
git cat-file commit HEAD > "$E/lane-commit.txt"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; node --version > "$E/node.txt"
export CARGO_TERM_COLOR=never RUST_BACKTRACE=0
if [[ $# = 3 ]]; then
    archive="$(realpath -- "$3")"
    source='supplied_exact_archive'
else
    archive="$(mktemp "${RUNNER_TEMP:-/tmp}/r103-three-0.188.0.XXXXXX.tgz")"
    source='public_registry_pinned_archive'
    curl --fail --silent --show-error --location --max-time 120 -o "$archive" 'https://registry.npmjs.org/three/-/three-0.188.0.tgz'
fi
[[ -f "$archive" && ! -L "$archive" ]]
[[ "$(wc -c < "$archive")" = 4490394 ]]
[[ "$(sha256sum "$archive" | cut -d' ' -f1)" = 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 ]]
printf '%s\n4490394\n6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9\n' "$source" > "$E/reference-origin.txt"
ref=0
node scripts/r103-torus-knot-reference.mjs "$archive" > "$E/reference.stdout" 2> "$E/reference.stderr" || ref=$?
printf '%s\n' "$ref" > "$E/reference.exit"
if [[ "$source" = public_registry_pinned_archive ]]; then rm -f -- "$archive"; fi
ok=0
[[ "$ref" = 0 && ! -s "$E/reference.stderr" ]] || ok=1
for mode in debug release; do
  cmd=(cargo test --locked --manifest-path crates/tria-geometry/Cargo.toml)
  [[ "$mode" = release ]] && cmd+=(--release)
  cmd+=(--test r103_torus_knot_frame -- --nocapture --test-threads=1)
  printf '%s\n' "${cmd[*]}" > "$E/$mode.command.txt"
  rc=0
  "${cmd[@]}" > "$E/$mode.stdout" 2> "$E/$mode.stderr" || rc=$?
  printf '%s\n' "$rc" > "$E/$mode.exit"
  guard=0
  python3 -B scripts/verify-r103-torus-knot.py --mode old --stdout "$E/$mode.stdout" --stderr "$E/$mode.stderr" --exit "$E/$mode.exit" --reference "$E/reference.stdout" --output "$E/$mode-receipt.json" > "$E/$mode-guard.stdout" 2> "$E/$mode-guard.stderr" || guard=$?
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
p=Path(sys.argv[1]); a=json.loads((p/'debug-receipt.json').read_bytes());b=json.loads((p/'release-receipt.json').read_bytes());assert a['native']==b['native'] and a['statuses']==b['statuses'] and a['reference']==b['reference']
for mode in ('debug','release'):
 lines=(p/(mode+'.stdout')).read_text().splitlines()
 records=[line[line.index('R103_KNOT_'):] for line in lines if any(k in line for k in ('R103_KNOT_MESH ','R103_KNOT_ROW ','R103_KNOT_INDEX ','R103_KNOT_OBS ','R103_KNOT_INVALID '))]
 (p/(mode+'-raw-records.txt')).write_text('\n'.join(records)+'\n')
assert (p/'debug-raw-records.txt').read_bytes()==(p/'release-raw-records.txt').read_bytes()
print('R103_KNOT_OLD_JOIN exact debug/release raw records')
PY
fi
test -z "$(git status --porcelain --untracked-files=no)"
test "$ok" = 0
printf '%s\n' 'R103_KNOT_OLD_HARD_PASS native=2 profiles=debug,release each=3 expected red+3 healthy; official=5 cases; raw exact' > "$E/complete.txt"
