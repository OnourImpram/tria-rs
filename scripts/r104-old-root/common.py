"""Shared strictly local OLD-lane staging/evidence helpers for R104 hosted proofs."""
from pathlib import Path
import hashlib
import json
import os
import subprocess

B = "af32491d0322505f51a4ea17528c97a077cb59b8"
B_TREE = "c2e4fdb7c212944e47befcc3dabb931e480b8f4a"
DATE = "1798740000 +0000"
AUTHOR = "R104 Frozen Proof"
EMAIL = "proof@tria.rs"


def need(ok, label):
    if not ok:
        raise RuntimeError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def git(root, *args, env=None):
    result = subprocess.check_output(["git", "-C", str(root), *args], env=env)
    return result.decode("utf-8").rstrip("\n")


def capture(out, name, command, cwd, expected=None, env=None):
    """Keep the actual invocation, stdout, stderr and exit without repairing results."""
    command = list(map(str, command))
    dump(out / f"{name}.command.json", {"argv": command, "cwd": str(cwd)})
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, check=False)
    (out / f"{name}.stdout").write_bytes(result.stdout)
    (out / f"{name}.stderr").write_bytes(result.stderr)
    (out / f"{name}.exit").write_text(str(result.returncode) + "\n")
    if expected is not None:
        need(result.returncode in expected, f"{name}: unexpected exit {result.returncode}")
    return result


def verify_lane(host, lane, out, patches, changed, expected_tree):
    """Verify the actual already-prepared direct-B commit, never create another lane."""
    host=host.resolve()
    lane=lane.resolve()
    need(host.is_dir() and lane.is_dir(), "prepared host and lane required")
    need(git(host, "show", "-s", "--format=%P", "HEAD") == B, "proof host must have sole B parent")
    need(git(host, "rev-parse", B + "^{tree}") == B_TREE, "accepted base tree mismatch")
    host_sha=git(host,"rev-parse","HEAD")
    if os.environ.get("GITHUB_SHA"):
        need(host_sha==os.environ["GITHUB_SHA"],"actual provider host checkout mismatch")
    need(not git(host,"status","--porcelain","--untracked-files=no"),"host tracked tree not clean")
    identities={}
    for path,expected in patches:
        need(sha_file(path)==expected,f"exact frozen helper patch {path.name}")
        identities[path.name]=expected
    actual,tree,parent=git(lane,"show","-s","--format=%H%n%T%n%P","HEAD").splitlines()
    need(tree==expected_tree and parent==B,"actual prepared lane is not exact expected direct B tree")
    paths=git(lane,"diff-tree","--no-commit-id","-r","--name-only",B,actual).splitlines()
    need(sorted(paths)==sorted(changed),"unexpected frozen lane changed paths")
    for name,oid in changed.items():
        need(git(lane,"rev-parse",actual+":"+name)==oid,f"exact frozen committed blob: {name}")
    need(not git(lane,"status","--porcelain","--untracked-files=no"),"lane tracked tree not clean")
    origin={"host":host_sha,"hostTree":git(host,"rev-parse","HEAD^{tree}"),"base":B,
            "baseTree":B_TREE,"lane":actual,"laneTree":tree,"patches":identities,
            "changedBlobs":dict(sorted(changed.items())),"sourcePinsExact":True}
    dump(out/"source-origin.json",origin)
    (out/"lane-commit.txt").write_text(git(lane,"cat-file","-p",actual)+"\n")
    return origin


def manifest(out):
    """Complete exact inventory of the actual evidence directory, excluding itself."""
    files = {}
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.json":
            need(not path.is_symlink(), f"unsafe evidence symlink {path}")
            files[path.relative_to(out).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha_file(path)}
    dump(out / "SHA256SUMS.json", files)
