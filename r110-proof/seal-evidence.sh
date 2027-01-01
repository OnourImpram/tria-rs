#!/usr/bin/env bash
set -euo pipefail
out="$GITHUB_WORKSPACE/r110-new-evidence"
mkdir -p "$out"
cd "$out"
find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS
test -s SHA256SUMS
sha256sum --strict -c SHA256SUMS
