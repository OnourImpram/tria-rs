#!/usr/bin/env bash
set -euo pipefail
H=$(git rev-parse --show-toplevel); P=$H/r114-web-proof; S=$H/r114-shared-proof
O=$(realpath "${1:?output directory}")
B=216041ab156f258a369b1abb935aad893f6b170b
BT=74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1
L=$(mktemp -d)
trap 'rc=$?; printf "%s\n" "$rc" > "$O/host.exit"; (cd "$O"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS); exit "$rc"' EXIT
test "${GITHUB_EVENT_NAME:?}" = push
test "${GITHUB_REF:?}" = refs/heads/hezarfen/r114-new-proof
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$O/helper-check.stdout"
(cd "$S"; sha256sum --strict -c SHA256SUMS) > "$O/shared-check.stdout"
printf "%s  %s\n" "324b60636abb0efda68b100ba6266b7772804c4c7be3e14f0207d27adbc976dc" "$S/aggregate-pins.json" | sha256sum --strict -c -
cp "$S/aggregate-pins.json" "$O/aggregate-pins.json"
python3 -B - "$S" "$B" "$BT" <<'PY'
import hashlib,json,sys
from pathlib import Path
s,b,bt=sys.argv[1:]; p=Path(s)
d=json.loads((p/"aggregate-pins.json").read_bytes())
assert d["base"]==b and d["baseTree"]==bt
assert d["aggregatePatchSha256"]=="db0ee5897ec1e79c0d736306a831543c46840bfad6c8e87c6522beb58884faf0"
assert hashlib.sha256((p/"aggregate.patch").read_bytes()).hexdigest()==d["aggregatePatchSha256"]
assert d["aggregateTree"]=="857e3cd45db0778dac20be1571ffc60d6bca1e75"
assert d["webCompiler"]=={"count":479,"sha256":"e36380f38f5b85696a59230b33c65df93f44748ff07c5530589cc90d4ff14b44"}
assert d["studioCompiler"]=={"count":366,"sha256":"caccd0227444da31de94fc781de48812232c687e59a92eb7f43eb4ad657f0c53"}
PY
git worktree add --detach "$L" "$B"
git -C "$L" apply --index "$S/aggregate.patch"
T=$(git -C "$L" write-tree)
test "$T" = "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["aggregateTree"])' "$S/aggregate-pins.json")"
C=$(printf 'R114 all-six frozen NEW aggregate lane\n' | GIT_AUTHOR_NAME='R114 proof lane' GIT_AUTHOR_EMAIL='r114-proof@example.invalid' GIT_COMMITTER_NAME='R114 proof lane' GIT_COMMITTER_EMAIL='r114-proof@example.invalid' GIT_AUTHOR_DATE=2027-01-02T00:00:00Z GIT_COMMITTER_DATE=2027-01-02T00:00:00Z git -C "$L" commit-tree "$T" -p "$B")
test "$C" = 5d3768f4a876f4ad0b68d9d1815da260bc7522cc
git -C "$L" reset --hard "$C"
test -z "$(git -C "$L" status --porcelain --untracked-files=all)"
python3 -B - "$L" "$S/aggregate-pins.json" "$O/source-origin.json" "$GITHUB_SHA" <<'PY'
import json,sys,subprocess
from pathlib import Path
root,pins,out,host=sys.argv[1:];root=Path(root)
sys.path.insert(0,str(root/"scripts"))
from package import project
from artifact_inputs import input_snapshot
s=dict(project(root)); a=input_snapshot(root,set(s),"web");p=json.load(open(pins))
assert len(a["files"])==p["webCompiler"]["count"] and a["sha256"]==p["webCompiler"]["sha256"]
git=lambda *x: subprocess.check_output(["git","-C",str(root),*x]).decode().strip()
assert git("rev-parse","HEAD^{tree}")==p["aggregateTree"] and git("rev-parse","HEAD^")==p["base"]
Path(out).write_text(json.dumps({"providerHost":host,"laneCommit":git("rev-parse","HEAD"),"laneTree":p["aggregateTree"],"base":p["base"],"webInputs":a},indent=2,sort_keys=True)+"\n")
PY
capture() {
  local tag=$1; shift
  printf '%q ' "$@" > "$O/$tag.command"; printf '\n' >> "$O/$tag.command"
  set +e
  "$@" > "$O/$tag.stdout" 2> "$O/$tag.stderr"
  local rc=$?
  set -e
  printf '%s\n' "$rc" > "$O/$tag.exit"
  cat "$O/$tag.stdout"; cat "$O/$tag.stderr" >&2
  test "$rc" = 0
}
cd "$L"
capture rust-version rustc --version
capture target rustup target add wasm32-unknown-unknown
capture bindgen-install timeout 600 cargo install wasm-bindgen-cli --version 0.2.105 --locked
capture bindgen-version wasm-bindgen --version
grep -Fx 'wasm-bindgen 0.2.105' "$O/bindgen-version.stdout"
capture fresh-web-build timeout 1200 python3 -B scripts/web_sources.py --build
capture targeted-consumer timeout 900 python3 -B "$P/consume.py" "$L" "$P" "$O" "$S/aggregate-pins.json"
grep -Fx 'R114_WEB_NEW_HARD_PASS sdk_source=6 sdk_installed=6 asset_source=4 asset_installed=4 canonical=70 dual_build=1 consumer=1 physical=0' "$O/targeted-consumer.stdout"
