#!/usr/bin/env bash
set -euo pipefail
test "$#" = 4
W=$(realpath "$1"); E=$(realpath -m "$2"); T=$(realpath "$3"); O=$(realpath "$4")
H=$(dirname "$(realpath "$0")")
test ! -e "$E"; mkdir -p "$E"; cd "$W"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = 0e579d037f6efdcce8376e1d4838f16261943333
test "$(git rev-parse HEAD^{tree})" = f128def65ca6e055552f1e8d73358bf7f876e5c5
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$(git rev-parse HEAD^)" > "$E/source-origin.txt"
printf '%s\n' '3a133f92ecd58642f40b99112b51e92f5f91923907788b0aaeea7b7e70a53a3e  crates/tria-math/src/vec2.rs' '6ef4d37a115727466f3090fdc7b4eac41c820df2fd332c61db0920b74c3c4d07  crates/tria-math/src/vec4.rs' '68b3bb6748598b0294039dc86903d2848c3887b32d96333aeee83bbb0fb3605b  crates/tria-math/tests/r107_vector_scale.rs' '63c24e738042156a751b1968c6c69406592fa02750635484de10b495505a7c08  scripts/r107-vector-proof/reference.mjs' 'bd04e0e7b768a6837f278ebff0592e8a3278084d62dbf196478b35d5d13369e3  scripts/r107-vector-proof/verify.py' > "$E/frozen-source-SHA256SUMS"
sha256sum --strict -c "$E/frozen-source-SHA256SUMS"
printf '%s  %s\n' a27cacbfb3cfa27bd9c0f6ec30c1d2d68ca051fe32b54681f9fdeafaff2204d7 "$T" 110f2a9aa17e83b6659bf5df1489da950b161dcdc162d077adfad595495dea59 "$O" | sha256sum --strict -c -
cp "$T" "$E/accepted-old-reference.json"; cp "$O" "$E/accepted-old-strict.json"
for profile in debug release; do
 args=(cargo test --locked -p tria-math --test r107_vector_scale)
 if [[ "$profile" = release ]]; then args+=(--release); fi
 args+=(-- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$E/$profile.command"; printf '\n' >> "$E/$profile.command"
 rc=0; "${args[@]}" > "$E/$profile.stdout" 2> "$E/$profile.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$profile.exit"
done
python3 -B scripts/r107-vector-proof/verify.py new "$E/debug.stdout" "$E/debug.stderr" "$E/debug.exit" "$E/release.stdout" "$E/release.stderr" "$E/release.exit" "$E/accepted-old-reference.json" > "$E/strict-new.json"
python3 -B "$H/join.py" "$E/accepted-old-strict.json" "$E/strict-new.json" "$E/accepted-old-reference.json" > "$E/join.json"
cat "$E/join.json"; test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS)
