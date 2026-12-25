#!/usr/bin/env python3
"""Replay the stored R39 native OBJ v2 receipt; no build, network, or modification."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import zipfile

archive = pathlib.Path(sys.argv[1])
repo = pathlib.Path(sys.argv[2])
helper_file = pathlib.Path(sys.argv[3])
source = "6da82cb4b7cbe37b0f95c8675deaa59a9547136a"
tree = "6b65afd1acd86bbd6754f8f2c233e10686e96edd"
source_parent = "f505b7ee95f26e082081f240523f6bf0576edef2"
helper = "0ce05d08ad512f787b5fac94df902501d4f68327"
helper_tree = "b7c7d4974dfff02f3be763b29268fd5e0b3d1099"
base = "69b8a755554b7fd90c144fede2c0e7d691866d0d"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git(*args):
    return subprocess.check_output(["git", "-C", str(repo), *args])

outer = archive.read_bytes()
assert len(outer) == 19124
assert sha(outer) == "450928bcb20764cb5b471c40346423896c07f997e971815f8cc17cf93fdd7906"
with zipfile.ZipFile(archive) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 20
    assert z.testzip() is None
    members = {name: z.read(name) for name in names}
contents = {}
for line in members["SHA256SUMS"].decode().splitlines():
    digest, name = line.split("  ./", 1)
    assert name not in contents and sha(members[name]) == digest
    contents[name] = digest
assert len(contents) == 19 and set(contents) == set(names) - {"SHA256SUMS"}
assert members["source.txt"].decode().splitlines() == [helper, helper_tree, source, tree, source_parent]
assert members["helper-paths.txt"].decode().splitlines() == [
    ".github/workflows/ci.yml", ".github/workflows/r39-corrected-native-v2.yml"
]
assert git("rev-parse", source + "^{tree}").decode().strip() == tree
assert ("parent " + source_parent + "\n") in git("cat-file", "-p", source).decode()
helper_bytes = helper_file.read_bytes()
assert len(helper_bytes) == 120537
assert sha(helper_bytes) == "28fc8f9d7478a16c08878d5c5078752e6469d19947823ddce9b7e6460a1fbd9c"
pin_blocks = re.findall(r"(?ms)^\s*cat <<'PIN_ROWS' > \"\$e/source-pins.tsv\"\s*\n(.*?)^\s*PIN_ROWS\s*$", helper_bytes.decode())
assert len(pin_blocks) == 3
for block in pin_blocks:
    assert "".join(r.strip() + "\n" for r in block.splitlines() if r.strip()).encode() == members["source-pins.tsv"]
pins = {}
for line in members["source-pins.tsv"].decode().splitlines():
    mode, oid, digest, size, path = line.split("\t")
    assert path not in pins
    data = git("show", source + ":" + path)
    assert str(len(data)) == size and sha(data) == digest
    assert git("ls-tree", source, "--", path).decode().strip() == f"{mode} blob {oid}\t{path}"
    assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == oid
    pins[path] = {"mode": mode, "blob": oid, "sha256": digest, "bytes": len(data)}
assert len(pins) == 98
assert sorted(pins) == members["source-paths.txt"].decode().splitlines()
assert sorted(pins) == sorted(git("diff", "--name-only", base, source).decode().splitlines())
fixture = "crates/tria/tests/r39_obj_smoothing_material_seam.rs"
supplement = "crates/tria/tests/r39_obj_smoothing_unequal_area.rs"
assert pins[fixture]["sha256"] == "859ee6aaaa211160edc85e0d197a885c28ddf57c7f999a78299eca4a3b8987ed"
assert pins[supplement]["sha256"] == "17ce3b1033f9271ce65e76ad4af88406519bfc9c7a74803bb70cdabc46afda4b"
assert sha(members["assets-guard.py"]) == "063ba24557d53f0ab1abd55f16c23c2b87b500ffaec584aeaaa26027c83603bc"
guard_blocks = re.findall(r"(?ms)^\s*cat > \"\$e/assets-guard.py\" <<'([^']+)'\s*\n(.*?)^\s*\1\s*$", helper_bytes.decode())
assert len(guard_blocks) == 1
# The literal guard is indented for YAML. Restore only its common indentation.
from textwrap import dedent
assert (dedent(guard_blocks[0][1]).rstrip("\n") + "\n").encode() == members["assets-guard.py"]
g = {"__name__": "audit_only"}
exec(compile(members["assets-guard.py"], "assets-guard.py", "exec"), g)
pure = g["self_test"]()
assert pure["passed"] == 12
all_exits = {key.removesuffix(".exit"): int(value) for key, value in members.items() if key.endswith(".exit")}
assert all_exits == {n: 0 for n in ("assets", "supplemental-area", "facade-obj", "facade-glb", "strict-assets", "fmt-assets")}
receipt = g["classify_native"](members["assets.log"].decode(), all_exits["assets"])
assert receipt["status"] == "observed_no_gap" and receipt["exit"] == 0 and len(receipt["rows"]) == 10
assert (json.dumps(receipt, indent=2) + "\n").encode() == members["assets-classification.json"]
test_rows = {}
for key, count, target in [
    ("supplemental-area", 1, "r39_obj_smoothing_unequal_area"),
    ("facade-obj", 9, "r37_obj_vertex_color_fidelity"),
    ("facade-glb", 9, "glb_round_trip"),
]:
    raw = members[key + ".log"].decode()
    rows = re.findall(r"(?m)^test (\w+) \.\.\. ok\s*$", raw)
    assert len(rows) == len(set(rows)) == count
    assert len(re.findall(r"(?m)^\s*Running tests/" + target + r"\.rs \([^\n]+\)\s*$", raw)) == 1
    assert re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", raw) == [(str(count), "0", "0", "0", "0")]
    assert "panicked at " not in raw and "could not compile" not in raw
    test_rows[key] = rows
assert test_rows["supplemental-area"] == ["r39_obj_unequal_area_nonadjacent_smoothing_groups"]
assert members["fmt-assets.log"] == b""
assert re.search(r"(?m)^\s*Finished `dev` profile", members["strict-assets.log"].decode())
assert "error:" not in members["strict-assets.log"].decode()
assert "rustc 1.101.0 (4fe83d837 2026-12-22)" in members["toolchain.txt"].decode()
print(json.dumps({
    "scope": "Independent offline replay of existing hosted native test/strict receipts only; no new native runtime, browser/GPU, or feature-wide release claim.",
    "run": 51702579837, "job": 159827281800, "artifact": 17815429231,
    "archive": {"bytes": len(outer), "sha256": sha(outer), "members": len(names), "verified_member_digests": len(contents), "crc": "all pass"},
    "source": source, "source_tree": tree, "source_parent": source_parent, "helper": helper, "helper_tree": helper_tree, "helper_sha256": sha(helper_bytes),
    "source_pins_actual_exact": len(pins), "normalized_fixture": pins[fixture], "normalized_supplemental": pins[supplement],
    "guard_sha256": sha(members["assets-guard.py"]), "guard_synthetic": pure,
    "exact_hosted_receipt_replay_sha256": sha(members["assets-classification.json"]), "classification": receipt,
    "exits": all_exits, "retained_named_passes": test_rows, "fmt_stdout_bytes": len(members["fmt-assets.log"]), "strict_clippy_log_sha256": sha(members["strict-assets.log"]),
    "toolchain": members["toolchain.txt"].decode(), "member_sha256": contents
}, indent=2))
