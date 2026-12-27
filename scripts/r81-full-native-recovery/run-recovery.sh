#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?new recovery evidence directory}")
H=$(realpath "${2:?recovery scripts}")
: "${GITHUB_SHA:?exact recovery helper}"
: "${GITHUB_REPOSITORY:?exact repository}"
: "${RUNNER_TEMP:?host runner temporary directory}"
: "${GH_TOKEN:?read-only Actions artifact token}"
OLD=1325fe5434097309dd5d214e5c2cf7c6b26ca5f8
OLD_TREE=43fd0bdd0d853b42e1cab9af859c4637e5874649
NORMALIZED=1fe374a18ba13f3590b6e0ca8857a9f15de38d47
ORIGINAL_SOURCE="$RUNNER_TEMP/r81-native-failed-actual-source"
test ! -e "$E"; mkdir -p "$E"
archive_evidence() {
  python3 -B - "$E" <<'PY'
import hashlib,json,pathlib,sys
r=pathlib.Path(sys.argv[1]);d={p.relative_to(r).as_posix():{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(r.rglob('*')) if p.is_file() and p.name!='manifest.json'}
(r/'manifest.json').write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
PY
  git worktree remove --force "$ORIGINAL_SOURCE" >/dev/null 2>&1 || true
}
trap archive_evidence EXIT
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$NORMALIZED"
test "$GITHUB_REPOSITORY" = OnourImpram/tria-rs
if ! git cat-file -e "$OLD^{commit}"; then git fetch --no-tags origin "$OLD"; fi
test "$(git rev-parse "$OLD^{tree}")" = "$OLD_TREE"
test "$(git show -s --format=%P "$OLD")" = "$NORMALIZED"
test ! -e "$ORIGINAL_SOURCE"
git worktree add --detach "$ORIGINAL_SOURCE" "$OLD"
# Keep actual immutable bytes, including their provider archive digests. No native runtime launches.
fetch_original() {
  local id=$1 name=$2 sha=$3 bytes=$4
  gh api --method GET "repos/$GITHUB_REPOSITORY/actions/artifacts/$id" >"$E/$name.metadata.json"
  gh api --method GET "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" >"$E/$name.zip"
  test "$(wc -c <"$E/$name.zip" | tr -d '[:space:]')" = "$bytes"
  printf '%s  %s\n' "$sha" "$E/$name.zip" | sha256sum -c -
}
fetch_original 17985562227 r81-failed-native-original 7e6ecbfba1de63037633a79e3cf707be614c43f54f90cc2ab8027193bf016580 100420
fetch_original 17977781069 r80-accepted-native-original 435d140227df19b2c5435d3ff9dbd2a89e99ebb936ff9df9723acd4156864d31 105305
rc=0
python3 -B "$H/recover.py" --repo "$PWD" --old "$ORIGINAL_SOURCE" --helper "$GITHUB_SHA" --current "$E/r81-failed-native-original.zip" --prior "$E/r80-accepted-native-original.zip" --current-metadata "$E/r81-failed-native-original.metadata.json" --prior-metadata "$E/r80-accepted-native-original.metadata.json" --out "$E" >"$E/recovery.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/recovery.exit"
cat "$E/recovery.log"
exit "$rc"
