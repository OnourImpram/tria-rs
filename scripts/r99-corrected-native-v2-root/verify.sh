#!/usr/bin/env bash
# Bind the isolated R99 native asset observer supplement to the immutable V1 corrected source.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
P=cc209b00adf96bc1c4e0b9d8a8f8db138bfc0e2d
PT=dacc864d9077902f1788f778b2bea8fd0eff9219
N=916587ac3300eec4c49d3545fce81a18abf43c7e
NT=60ae356d5767b4daca8448a2b410e373cda1d6ad
M=scripts/r99-corrected-native-v2-root/helper-pins.sha256
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$PT"
test "$(git show -s --format=%P "$P")" = "$N"
test "$(git rev-parse "$N^{tree}")" = "$NT"
test -z "$(git status --porcelain --untracked-files=all)"
echo "${TRIA_R99_CORRECTED_NATIVE_V2_HELPER_MAP_SHA:?}  $M" | sha256sum --strict -c -
sha256sum --strict -c "$M"
python3 - "$P" "$M" <<'PY'
import pathlib, re, subprocess, sys
parent, manifest = sys.argv[1:]
def git(*args):
    return subprocess.check_output(["git", *args])
rows = pathlib.Path(manifest).read_text().splitlines()
pins = {}
for row in rows:
    m = re.fullmatch(r"([0-9a-f]{64})  (scripts/(?:r99-static-branch-glb-corrected-native-v2|r99-corrected-native-v2-root)/[A-Za-z0-9_.-]+)", row)
    if not m or m[2] == manifest or m[2] in pins:
        raise SystemExit("bad V2 helper manifest row")
    pins[m[2]] = m[1]
if "scripts/r99-corrected-native-v2-root/verify.sh" not in pins or not any("/r99-static-branch-glb-corrected-native-v2/" in p for p in pins):
    raise SystemExit("V2 manifest omits mandatory helper")
changes = {}
for row in git("diff", "--name-status", "--no-renames", parent, "HEAD").decode().splitlines():
    status, path = row.split("\t")
    if path in changes:
        raise SystemExit("duplicate V2 change")
    changes[path] = status
expected = {p: "A" for p in [*pins, manifest]}
expected[".github/workflows/ci.yml"] = "M"
if changes != expected:
    raise SystemExit(f"unexpected V2 changes: {sorted(changes.items())}")
for p in [*pins, manifest]:
    if pathlib.Path(p).is_symlink() or git("show", "HEAD:" + p) != pathlib.Path(p).read_bytes():
        raise SystemExit("untracked or altered V2 helper")
print(f"R99_CORRECTED_NATIVE_V2_ROOT_EXACT parent={parent} helpers={len(pins)} product_changes=0")
PY
