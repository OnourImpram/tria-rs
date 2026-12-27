#!/usr/bin/env bash
set -euo pipefail
[[ $# == 4 ]] || { echo 'usage: run-r76-all-ray.sh old|corrected E H THREE_R188_TGZ' >&2; exit 64; }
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
python3 -B "$H/all-ray-oracle.py" --out "$E/analytic.json"
test "$(sha256sum "$E/analytic.json" | cut -d' ' -f1)" = b0ddf8216e0e0dbd1ae3b59fbcc3dbbf79305ccb3669ff3bf52b297882fe2a0b
test "$(sha256sum "$TAR" | cut -d' ' -f1)" = 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9
work=$(mktemp -d)
# Only actual official modules, metadata and license; no repository product inputs.
tar -xf "$TAR" -C "$work" package/build/three.module.js package/build/three.core.js package/package.json package/LICENSE
test "$(sha256sum "$work/package/build/three.module.js" | cut -d' ' -f1)" = 39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d
capture official node "$H/verify-r188-all-ray.mjs" "$work/package/build/three.module.js" "$E/analytic.json" "$E/official.json"
rm -rf "$work"
for profile in debug release; do
 flags=(); [[ "$profile" == release ]] && flags=(--release)
 capture "$profile-legacy" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r76_all_triangle_ray_legacy -- --nocapture --test-threads=1
 if [[ "$phase" == old ]]; then
  capture "$profile-desired" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r76_all_triangle_ray_desired --no-run
 else
  capture "$profile-desired" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r76_all_triangle_ray_desired -- --nocapture --test-threads=1
 fi
 capture "$profile-retained-r75" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r75_wide_ray_nearest -- --nocapture --test-threads=1
done
capture guard python3 -B "$H/verify-all-ray.py" --phase "$phase" --dir "$E" --out "$E/guard.json"
[[ $(cat "$E/guard.exit") == 0 ]]
