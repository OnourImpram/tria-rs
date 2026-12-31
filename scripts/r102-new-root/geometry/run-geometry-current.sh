#!/usr/bin/env bash
# R102 corrected native geometry ONLY. The original OLD/reference archive is
# retained by the root and joined offline later; no external reference rerun.
set -euo pipefail
W="$(realpath "$1")"
E="$(realpath -m "$2")"
test ! -e "$E"
case "$E/" in "$W/"*) echo "evidence must be outside candidate" >&2; exit 2;; esac
mkdir -p "$E"
cd "$W"
test -z "$(git status --porcelain --untracked-files=no)"
cat <<'PINS' | sha256sum --strict -c -
f97e8013f2019aaa4b047466a8a1a6fbcd69346c5304f51cebc50ba8cebfb5c8  crates/tria-geometry/src/advanced.rs
7ccad8f8f64886732b39efbde23c31e760a072ec99342e6f458c580ec270c505  crates/tria-geometry/tests/r102_lathe_profile_normals.rs
e2f818e2485af4a7dce87d4d958aec9b46f3bb08d1d71aca4b5b9ade0e165114  scripts/r102-lathe-profile-reference.mjs
02fe20ac275c51e3c2d2134bc40ea128387cccb2962b999a45f1491217611c90  scripts/verify-r102-lathe-profile-normals.py
PINS
git rev-parse HEAD HEAD^{tree} > "$E/current-source-origin.txt"
{ rustc -Vv; cargo -V; } > "$E/toolchain.txt"
status=0
for profile in debug release; do
    flags=()
    if [[ "$profile" == release ]]; then flags+=(--release); fi
    code=0
    cargo test --locked -p tria-geometry --test r102_lathe_profile_normals "${flags[@]}" -- --test-threads=1 --nocapture > "$E/$profile.stdout" 2> "$E/$profile.stderr" || code=$?
    printf '%s\n' "$code" > "$E/$profile.exit"
    guard=0
    python3 -B scripts/verify-r102-lathe-profile-normals.py --mode corrected --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" --output "$E/$profile-receipt.json" > "$E/$profile-guard.stdout" 2> "$E/$profile-guard.stderr" || guard=$?
    printf '%s\n' "$guard" > "$E/$profile-guard.exit"
    if [[ "$code" != 0 || "$guard" != 0 ]]; then
        status=1
    fi
done
# Current-only guard receipts truthfully leave priorActualComparison and
# officialReference null; the separate root-side join requires original bytes.
exit "$status"
