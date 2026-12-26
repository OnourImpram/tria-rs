#!/usr/bin/env bash
# Prospective old-only native R69 runner, no desired execution on old source.
# Re-pin to accepted R68 and root-approved frozen helper before actual.
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: RUN FRESH_E H' >&2;exit 2; }
E=$(realpath -m "$1");H=$(realpath "$2");test ! -e "$E";mkdir -p "$E"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
(cd "$H";sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
git rev-parse HEAD HEAD^{tree} > "$E/checkout.txt"
{ rustc -Vv; cargo -V; uname -a; } > "$E/toolchain-host.txt"
F=crates/tria-render/tests/r69_opacity_mask_desired.rs
for profile in debug release;do
    D="$E/$profile";mkdir -p "$D/raw"
    flags=();[[ "$profile" == release ]] && flags=(--release)
    rc=0;TRIA_R69_OPACITY_MASK_RAW_DIR="$D/raw" cargo test --locked "${flags[@]}" -p tria-render --test r69_opacity_mask_legacy -- --nocapture --test-threads=1 > "$D/legacy.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$D/legacy.exit"
    rc=0;cargo check --locked "${flags[@]}" -p tria-render --test r69_opacity_mask_desired --message-format=json > "$D/desired.jsonl" 2>"$D/desired.stderr" || rc=$?
    printf '%s\n' "$rc" > "$D/desired.exit"
    rc=0;python3 -B "$H/verify-r69-opacity-mask-old.py" --dir "$D" --fixture "$F" --out "$D/receipt.json" > "$D/guard.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$D/guard.exit"
done
python3 -B "$H/verify-r69-opacity-mask-old-joined.py" --root "$E" --helpers "$H" --fixture "$F"
