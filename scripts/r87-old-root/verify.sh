#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
python3 - <<'PY'
import hashlib, json, os, pathlib, re, stat, subprocess
P = pathlib.Path
CANONICAL = "29de6b10a490806515af308d08c1f45a199c6707"
CANONICAL_TREE = "b8ec40f58e573b6f1b6355322b6727271290923e"
BASE = "92d12cbbfe4c77533b3a1467ae7dcac908418f69"
BASE_TREE = "713be7e1139f384a3cbd9c2cfbd5a901301d721b"
MAP = "scripts/r87-old-root/helper-map.json"
GUARD = "scripts/r87-old-root/verify.sh"
WORKFLOW = ".github/workflows/ci.yml"
def git(*args):
    return subprocess.check_output(["git", *args])
def sha(b):
    return hashlib.sha256(b).hexdigest()
def require(condition, message):
    if not condition:
        raise SystemExit(message)
head = git("rev-parse", "HEAD").decode().strip()
parents = git("rev-list", "--parents", "-n", "1", "HEAD").decode().split()
require(parents == [head, CANONICAL], "proof commit must have sole exact canonical parent")
require(git("rev-parse", CANONICAL + "^{tree}").decode().strip() == CANONICAL_TREE, "canonical tree mismatch")
require(git("rev-list", "--parents", "-n", "1", CANONICAL).decode().split() == [CANONICAL, BASE], "canonical base mismatch")
require(git("rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE, "admitted main tree mismatch")
if os.environ.get("GITHUB_ACTIONS") == "true":
    require(os.environ.get("GITHUB_SHA") == head, "host checkout identity mismatch")
require(git("status", "--porcelain", "--untracked-files=no") == b"", "tracked source checkout is dirty")
raw_map = P(MAP).read_bytes()
expected_map = os.environ.get("TRIA_R87_OLD_HELPER_MAP_SHA", "")
require(re.fullmatch(r"[0-9a-f]{64}", expected_map) is not None, "missing exact root helper map SHA")
require(sha(raw_map) == expected_map, "root helper map digest mismatch")
manifest = json.loads(raw_map)
require(set(manifest) == {"canonical", "canonical_tree", "base", "base_tree", "files"}, "invalid helper map structure")
require((manifest["canonical"], manifest["canonical_tree"], manifest["base"], manifest["base_tree"]) == (CANONICAL, CANONICAL_TREE, BASE, BASE_TREE), "helper map provenance mismatch")
files = manifest["files"]
require(isinstance(files, list) and len(files) > 0, "empty helper map")
seen = set()
for entry in files:
    require(isinstance(entry, dict) and set(entry) == {"path", "bytes", "sha256"}, "invalid helper map entry")
    path = entry["path"]
    p = P(path)
    require(isinstance(path, str) and p.as_posix() == path and not p.is_absolute() and ".." not in p.parts and path != MAP and path != WORKFLOW and path != GUARD, "invalid helper path")
    require(path.startswith("scripts/"), "helper outside scripts")
    require(path not in seen, "duplicate helper path")
    seen.add(path)
    require(stat.S_ISREG(p.lstat().st_mode), "helper is not regular")
    raw = p.read_bytes()
    require(len(raw) == entry["bytes"] and sha(raw) == entry["sha256"], "helper content mismatch: " + path)
    require(git("show", "HEAD:" + path) == raw, "helper worktree/git blob mismatch: " + path)
actual = git("diff", "--name-status", "-z", CANONICAL, "HEAD").decode().split("\0")
require(actual[-1] == "", "malformed git diff")
actual = actual[:-1]
require(len(actual) % 2 == 0 and all(actual[i] == ("M" if actual[i+1] == WORKFLOW else "A") for i in range(0, len(actual), 2)), "proof may add helpers and replace only isolated CI workflow")
require(set(actual[1::2]) == seen | {MAP, GUARD, WORKFLOW}, "proof helper roster mismatch")
for path in (MAP, GUARD, WORKFLOW):
    p = P(path)
    require(stat.S_ISREG(p.lstat().st_mode) and git("show", "HEAD:" + path) == p.read_bytes(), "root file mismatch: " + path)
print("R87_ROOT_OLD_GUARD PASS", head, git("rev-parse", "HEAD^{tree}").decode().strip(), CANONICAL, CANONICAL_TREE, BASE, expected_map, len(seen))
PY
