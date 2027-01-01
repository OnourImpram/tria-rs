#!/usr/bin/env bash
# Exact direct-M test-only lane and new evidence directory. No product mutation.
set -euo pipefail
test "$#" -eq 2
lane="$(realpath "$1")"
out="$(realpath -m "$2")"
here="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$out"
cd "$lane"
test "$(git rev-parse HEAD^{tree})" = fc09f6efa80c93dc0e82d910f3d37427e002f2b1
test "$(git rev-parse HEAD^)" = 268f35794147bcc4b288dacc5303aee5c48ebc65
test "$(git rev-parse HEAD^^{tree})" = 8410b4e77de159791f5b6b0c06bde1a6b67aae04
test "$(sha256sum crates/tria-geometry/tests/r110_aabb_summary.rs | cut -d' ' -f1)" = de266823bccc5f7c576260905452b53278ee9e9dc5ea9676cf6e6d9030e2a2a1
test "$(sha256sum crates/tria-geometry/src/aabb.rs | cut -d' ' -f1)" = 9d2f4a615f0237c1b33664c342ad305f71606f53711fbcbc409a2e6561cc93f2
test "$(sha256sum "$here/verify-aabb.py" | cut -d' ' -f1)" = 3e523f7ff2d45704e761165d20f4fe10638b546d44f2cf8d12ef8a3d6b4dbd2e
test -z "$(git status --porcelain)"
mkdir -p "$out"
manifest(){ (cd "$out" || exit 1; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?; trap - EXIT; printf '%s\n' "$rc" > "$out/gate.exit"; if ! manifest; then rc=1; printf '%s\n' "$rc" > "$out/gate.exit"; manifest || true; fi; exit "$rc"; }
trap finish EXIT
git rev-parse HEAD HEAD^{tree} HEAD^ > "$out/source-origin.txt"
git status --porcelain > "$out/source-status.txt"
test ! -s "$out/source-status.txt"
for profile in debug release; do
    d="$out/$profile"
    mkdir -p "$d"
    mode=()
    if [[ "$profile" == release ]]; then mode=(--release); fi
    cmd=(cargo test --locked -p tria-geometry "${mode[@]}" --test r110_aabb_summary -- --nocapture --test-threads=1)
    printf '%q ' "${cmd[@]}" > "$d/native.command"; printf '\n' >> "$d/native.command"
    rc=0
    CARGO_TERM_COLOR=never "${cmd[@]}" > "$d/native.stdout" 2> "$d/native.stderr" || rc=$?
    printf '%s\n' "$rc" > "$d/native.exit"
    verified=0
    python3 -B "$here/verify-aabb.py" --phase old --stdout "$d/native.stdout" --stderr "$d/native.stderr" --exit "$d/native.exit" > "$d/receipt.json" 2> "$d/guard.stderr" || verified=$?
    printf '%s\n' "$verified" > "$d/guard.exit"
    cat "$d/native.stdout"; cat "$d/native.stderr" >&2; cat "$d/receipt.json"; cat "$d/guard.stderr" >&2
    test "$rc" = 101
    test "$verified" = 0
    test ! -s "$d/guard.stderr"
done
python3 -B - "$out" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/'debug/receipt.json').read_bytes());b=json.loads((p/'release/receipt.json').read_bytes())
assert a['raw']==b['raw']
print('R110 AABB all eight literal rows agree debug/release')
PY
