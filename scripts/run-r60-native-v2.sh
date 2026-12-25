#!/usr/bin/env bash
set -euo pipefail
E=${1:?exact evidence dir}
mkdir -p "$E"; E=$(realpath "$E")
REF="$RUNNER_TEMP/three-r188"; mkdir -p "$REF"
curl --fail --silent --show-error --location 'https://registry.npmjs.org/three/-/three-0.188.0.tgz' -o "$REF/three.tgz"
test "$(wc -c < "$REF/three.tgz")" -eq 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$REF/three.tgz" | sha256sum -c -
tar -xzf "$REF/three.tgz" -C "$REF" package/build/three.module.js package/build/three.core.js package/package.json
bash scripts/run-r60-base-normals-baseline.sh "$E/normals" scripts/verify-r60-base-normals-baseline.py scripts/verify-r60-base-normals-r188.mjs "$REF/three.tgz" "$REF/package/build/three.module.js"
