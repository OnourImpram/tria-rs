#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
W=$(realpath "$1"); E=$(realpath -m "$2"); T=$(realpath "$3")
test ! -e "$E"; mkdir -p "$E"; cd "$W"
test "$(git rev-parse HEAD^)" = 0e579d037f6efdcce8376e1d4838f16261943333
test "$(git rev-parse HEAD^{tree})" = a66da4272d9c2c86022732b935cce4011f7693c8
test -z "$(git status --porcelain)"
for profile in debug release; do
 args=(cargo test --locked -p tria-math --test r107_vector_scale)
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(-- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$E/$profile.command"; printf '\n' >> "$E/$profile.command"
 rc=0; "${args[@]}" > "$E/$profile.stdout" 2> "$E/$profile.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$profile.exit"
done
node scripts/r107-vector-proof/reference.mjs "$T" "$E/debug.stdout" > "$E/reference.json" 2> "$E/reference.stderr"
test ! -s "$E/reference.stderr"
python3 -B scripts/r107-vector-proof/verify.py old "$E/debug.stdout" "$E/debug.stderr" "$E/debug.exit" "$E/release.stdout" "$E/release.stderr" "$E/release.exit" "$E/reference.json" > "$E/strict-old.json"
cat "$E/strict-old.json"; test -z "$(git status --porcelain)"
