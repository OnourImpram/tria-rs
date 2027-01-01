#!/usr/bin/env bash
# Execute native current profiles once, join retained exact official OLD reference.
set -euo pipefail
test "$#" = 2
W=$(realpath "$1"); E=$(realpath -m "$2"); H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
B=827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test ! -e "$E"; mkdir -p "$E"; cd "$W"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^{tree})" = bc50496cf288cab9a0dd14276feb97ce15672985
test -z "$(git status --porcelain)"
printf '%s\n' \
 'badf8442533f544bafb4558958a9ed2713faddd53e57498c23e88bb48505420e  crates/tria-math/src/euler.rs' \
 '0035d25a4adb3c7d315e2f3e5ab0005af6d3cfc0703b8dc4376d802e9247a401  crates/tria-math/tests/r106_euler_near_gimbal.rs' \
 '0e030de4d1ce2c52dd862c745a8f7a2321e6e8f192278bff193298d713306c4b  scripts/r106-euler-proof/reference.mjs' \
 '43925d7f479ede5251e89502f12e3881b8df4c3d23ad4fdd22195767c22c5ef0  scripts/r106-euler-proof/verify.py' > "$E/source-SHA256SUMS"
sha256sum --strict -c "$E/source-SHA256SUMS"
printf '%s\n' \
 "796abe99bdd64e6f61b778a23045d6399d82b4649c9fc8bde9415eff99653a71  $H/prior-reference.json" \
 "64ba9de532a03f0219c1262f2e953c31641c816a3375d4ba9465b4dff0ec3b1d  $H/prior-strict-old.json" \
 "7eaf3914ace45f973da3ee84dc808753af7aee226e97be8de53ff3dc1ec4c6ea  $H/verify-native-status.py" | sha256sum --strict -c -
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
for profile in debug release; do
 args=(cargo test --locked -p tria-math --test r106_euler_near_gimbal)
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(-- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$E/$profile.command"; printf '\n' >> "$E/$profile.command"
 rc=0; "${args[@]}" > "$E/$profile.stdout" 2> "$E/$profile.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$profile.exit"
 python3 -B "$H/verify-native-status.py" new "$E/$profile.stdout" "$E/$profile.stderr" "$E/$profile.exit" > "$E/$profile.status.json"
done
# These are exact retained prior outputs, not a new Three execution.
cp "$H/prior-reference.json" "$E/prior-reference.json"
cp "$H/prior-strict-old.json" "$E/prior-strict-old.json"
python3 -B scripts/r106-euler-proof/verify.py new "$E/debug.stdout" "$E/release.stdout" "$E/prior-reference.json" > "$E/strict-new.json"
python3 -B "$H/verify-new-join.py" "$E/prior-strict-old.json" "$E/strict-new.json" > "$E/strict-new-join.json"
cat "$E/strict-new-join.json"; test -z "$(git status --porcelain)"
