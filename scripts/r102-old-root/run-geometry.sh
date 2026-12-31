#!/usr/bin/env bash
set -euo pipefail
W="$1"; E="$2"; TAR="$3"
test ! -e "$E"; mkdir -p "$E"
cd "$W"
test "$(wc -c < "$TAR")" -eq 4490394
echo "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  $TAR" | sha256sum --strict -c -
ref=0; node scripts/r102-lathe-profile-reference.mjs "$TAR" > "$E/reference.stdout" 2> "$E/reference.stderr" || ref=$?
printf '%s\n' "$ref" > "$E/reference.exit"
test "$ref" = 0 && test ! -s "$E/reference.stderr"
for profile in debug release; do
 flags=(); if [[ "$profile" = release ]]; then flags+=(--release); fi
 code=0
 cargo test --locked -p tria-geometry --test r102_lathe_profile_normals "${flags[@]}" -- --test-threads=1 --nocapture > "$E/$profile.stdout" 2> "$E/$profile.stderr" || code=$?
 printf '%s\n' "$code" > "$E/$profile.exit"
 python3 -B scripts/verify-r102-lathe-profile-normals.py --mode old --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" --reference-log "$E/reference.stdout" --output "$E/$profile-receipt.json"
done
