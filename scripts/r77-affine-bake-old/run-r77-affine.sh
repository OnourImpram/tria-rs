#!/usr/bin/env bash
set -euo pipefail
[[ $# == 4 ]] || { echo 'usage: run-r77-affine.sh old|corrected E H THREE_R188_TGZ' >&2;exit 64; }
phase=$1;E=$2;H=$3;TAR=$4
[[ $phase == old || $phase == corrected ]]
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H");TAR=$(realpath "$TAR")
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
archive() {(cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS);}
trap archive EXIT
python3 -B "$H/affine-oracle.py" --out "$E/analytic.json"
test "$(sha256sum "$E/analytic.json" | cut -d' ' -f1)" = 20155307cb1aad5afd4f9988f0106ab6f5544e16f4452e44e53f66b97516593e
test "$(sha256sum "$TAR" | cut -d' ' -f1)" = 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9
work=$(mktemp -d)
tar -xf "$TAR" -C "$work" package/build/three.module.js package/build/three.core.js package/package.json package/LICENSE
test "$(sha256sum "$work/package/build/three.module.js" | cut -d' ' -f1)" = 39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d
capture official node "$H/verify-r188-affine.mjs" "$work/package/build/three.module.js" "$E/analytic.json" "$E/official.json"
rm -rf "$work"
labels=(healthy tiny-uniform anisotropic dense)
tests=(r77_healthy_ordinary_and_positive_extreme_bakes r77_tiny_uniform_reflection_preserves_outward_orientation r77_anisotropic_reflection_preserves_outward_orientation r77_dense_reflection_preserves_outward_orientation)
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags=(--release)
 for i in "${!labels[@]}"; do
  capture "$profile-${labels[i]}" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r77_reflected_affine_bake "${tests[i]}" -- --exact --nocapture --test-threads=1
 done
 capture "$profile-r61-legacy" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r61_position_morph_bake_legacy -- --nocapture --test-threads=1
 capture "$profile-r61-desired" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r61_position_morph_bake -- --nocapture --test-threads=1
done
capture guard python3 -B "$H/verify-affine.py" --phase "$phase" --dir "$E" --out "$E/guard.json"
[[ $(cat "$E/guard.exit") == 0 ]] || { cat "$E/guard.log";exit 1; }
