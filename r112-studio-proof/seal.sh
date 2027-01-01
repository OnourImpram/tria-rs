#!/usr/bin/env bash
set -euo pipefail
test "$#" = 1
O=$(realpath -m "$1")
mkdir -p "$O"
(cd "$O"; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS
 test -s SHA256SUMS && sha256sum --strict -c SHA256SUMS)
