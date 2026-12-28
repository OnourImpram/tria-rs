#!/usr/bin/env bash
# Source provenance, exact official archive, and native runtimes; all separately gated.
set -euo pipefail
[[ $# == 4 ]] || exit 2
raw="$1"; tar="$2"; package="$3"; helper="$4"
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(git rev-parse --show-toplevel)"
mkdir "$raw"
python3 -B "$here/verify-source.py" "$repo" "$helper" >"$raw/source.json"
{
  rustc -Vv
  cargo -V
  rustfmt -V
  cargo clippy -V
  python3 -V
  node -v
} >"$raw/versions.log"
grep -Fqx 'release: 1.101.0' "$raw/versions.log"
grep -Fqx 'v24.22.3' "$raw/versions.log"
python3 -B "$here/read-official.py" "$tar" "$package" >"$raw/official-source.json"
python3 -B "$here/oracle.py" | cmp "$here/expected.json" -
bash "$here/run-proof.sh" old "$raw" "$package/package" "$repo"
