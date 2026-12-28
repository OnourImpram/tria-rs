#!/usr/bin/env bash
set -euo pipefail
[[ $# == 5 ]] || exit 2
out="$1"; old="$2"; tar="$3"; package="$4"; helper="$5"
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(git rev-parse --show-toplevel)"
mkdir "$out"
out="$(cd "$out" && pwd)"
finish() {
  local rc=$?
  trap - EXIT
  if ! python3 -B -c 'import hashlib,json,pathlib,sys;p=pathlib.Path(sys.argv[1]);d={str(x.relative_to(p)):{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for x in p.rglob("*") if x.is_file() and x!=p/"manifest.json" for b in [x.read_bytes()]};(p/"manifest.json").write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")' "$out"; then rc=1; fi
  exit "$rc"
}
trap finish EXIT
cp -r "$old" "$out/old"
mkdir "$out/corrected"
python3 -B "$here/verify-join.py" --old-only "$out/old" >"$out/old-replay.json"
python3 -B "$here/verify-source.py" "$repo" "$helper" >"$out/corrected/source.json"
{
  rustc -Vv
  cargo -V
  rustfmt -V
  cargo clippy -V
  python3 -V
  node -v
} >"$out/corrected/versions.log"
grep -Fqx 'release: 1.101.0' "$out/corrected/versions.log"
grep -Fqx 'v24.22.3' "$out/corrected/versions.log"
python3 -B "$here/read-official.py" "$tar" "$package" >"$out/corrected/official-source.json"
python3 -B "$here/oracle.py" | cmp "$here/expected.json" -
bash "$here/run-proof.sh" corrected "$out/corrected" "$package/package" "$repo"
python3 -B "$here/verify-join.py" "$out/old" "$out/corrected" | tee "$out/joined.json"
