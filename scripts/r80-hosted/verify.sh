#!/usr/bin/env bash
set -euo pipefail
repo="$1"
pin="$2"
cd "$repo"
test "$pin" != ""
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA 945b3df848d97765d74be01420bf1ff7710e8a65"
test "$(git rev-parse 'HEAD^^{tree}')" = "97136e91257989af5ece48be139bc3da79e54884"
test "$(git rev-list --parents -n1 HEAD^)" = "945b3df848d97765d74be01420bf1ff7710e8a65 aee7c37ea6ec578dee799097fe0ab5b569d3ded1"
test "$(git rev-parse 'HEAD~2^{tree}')" = "d8b9a8181076afda566c9b29bdca7289424b5d82"
test -z "$(git status --porcelain --untracked-files=all)"
manifest=scripts/r80-hosted/helper-pins.sha256
printf '%s  %s\n' "$pin" "$manifest" | sha256sum -c -
sha256sum -c "$manifest"
python3 - "$manifest" <<'PY'
import hashlib, pathlib, re, subprocess, sys
manifest = pathlib.Path(sys.argv[1])
raw = manifest.read_bytes()
rows = raw.decode("ascii").splitlines()
paths = []
for row in rows:
    digest, sep, name = row.partition("  ")
    assert sep and re.fullmatch(r"[0-9a-f]{64}", digest), row
    p = pathlib.PurePosixPath(name)
    assert p.parts[0] == "scripts" and ".." not in p.parts and str(p) == name
    assert pathlib.Path(name).is_file() and not pathlib.Path(name).is_symlink()
    assert hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest() == digest
    paths.append(name)
assert paths == sorted(set(paths))
anticipated=set(paths)|{str(manifest),".github/workflows/r80-old-evidence.yml"}
diff=subprocess.check_output(["git","diff","--name-status","-z","HEAD^","HEAD"]).decode().strip("\0").split("\0")
assert len(diff)%2==0 and set(diff[::2])=={"A"} and set(diff[1::2])==anticipated, diff
assert len(diff)//2==len(anticipated)
print("exact helper-only additions",len(anticipated),"pinned",len(paths))
PY
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
