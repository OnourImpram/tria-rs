#!/usr/bin/env bash
set -euo pipefail
W="$1"; E="$2"; test ! -e "$E"; mkdir -p "$E"; cd "$W"
for profile in debug release; do
 flags=(); if [[ "$profile" = release ]]; then flags+=(--release); fi
 code=0
 cargo test --locked -p tria --all-features --test r102_pcd_rgba "${flags[@]}" -- --test-threads=1 --nocapture > "$E/$profile.stdout" 2> "$E/$profile.stderr" || code=$?
 printf '%s\n' "$code" > "$E/$profile.exit"
 python3 -B scripts/verify-r102-pcd-rgba.py old native --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --status "$E/$profile.exit" > "$E/$profile-receipt.json"
done
