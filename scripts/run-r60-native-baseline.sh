#!/usr/bin/env bash
set -euo pipefail
E=${1:?exact evidence dir}
mkdir -p "$E"
E=$(realpath "$E")
export R60_EVIDENCE="$E"
source scripts/r60-capture.sh
mkdir -p "$E/ray-raw"
result=0
capture ray-legacy env TRIA_R60_RAW_RAY_EVIDENCE="$E/ray-raw" cargo test --locked -p tria-render --test r60_raw_world_radius_legacy -- --nocapture --test-threads=1
if python3 scripts/verify-r60-raw-world-radius-legacy.py "$E/ray-legacy.log" "$E/ray-legacy.exit" "$E/ray-raw" "$E/ray-legacy-receipt.json"; then :; else result=1; fi
capture ray-missing cargo test --locked -p tria-render --test r60_raw_world_radius_desired --no-run --message-format=json --color never
if python3 scripts/verify-r60-raw-world-radius-desired-compile.py "$E/ray-missing.log" "$E/ray-missing.exit" crates/tria-render/tests/r60_raw_world_radius_desired.rs "$E/ray-missing-receipt.json"; then :; else result=1; fi
# Geometry legacy and missing targets separately, genuine pinned reference comparator.
REF="$RUNNER_TEMP/three-r188"
mkdir -p "$REF"
curl --fail --silent --show-error --location 'https://registry.npmjs.org/three/-/three-0.188.0.tgz' -o "$REF/three.tgz"
test "$(wc -c < "$REF/three.tgz")" -eq 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$REF/three.tgz" | sha256sum -c -
tar -xzf "$REF/three.tgz" -C "$REF" package/build/three.module.js package/build/three.core.js package/package.json
if bash scripts/run-r60-base-normals-baseline.sh "$E/normals" scripts/verify-r60-base-normals-baseline.py scripts/verify-r60-base-normals-r188.mjs "$REF/three.tgz" "$REF/package/build/three.module.js"; then :; else result=1; fi
exit "$result"
