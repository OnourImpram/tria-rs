#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
W=$(realpath "$1"); E=$(realpath -m "$2"); T=$(realpath "$3"); H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
test ! -e "$E"; mkdir -p "$E"; cd "$W"
test "$(git rev-parse HEAD^)" = 827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test "$(git rev-parse HEAD^{tree})" = 2189746317875d0298972e00e3d61fc8ff05c017
test -z "$(git status --porcelain)"
for profile in debug release; do
 args=(cargo test --locked -p tria-math --test r106_euler_near_gimbal)
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(-- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$E/$profile.command"; printf '\n' >> "$E/$profile.command"
 rc=0; "${args[@]}" > "$E/$profile.stdout" 2> "$E/$profile.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$profile.exit"
 python3 -B "$H/verify-native-status.py" old "$E/$profile.stdout" "$E/$profile.stderr" "$E/$profile.exit" > "$E/$profile.status.json"
done
node scripts/r106-euler-proof/reference.mjs "$T" "$E/debug.stdout" > "$E/reference.json" 2> "$E/reference.stderr"
test ! -s "$E/reference.stderr"
python3 -B scripts/r106-euler-proof/verify.py old "$E/debug.stdout" "$E/release.stdout" "$E/reference.json" > "$E/strict-old.json"
cat "$E/strict-old.json"; test -z "$(git status --porcelain)"
