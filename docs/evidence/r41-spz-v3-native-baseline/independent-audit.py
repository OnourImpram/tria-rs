#!/usr/bin/env python3
"""Replay the exact independent R41 pre-feature native boundary receipt."""
import hashlib
import json
import pathlib
import re
import sys
import zipfile

import yaml

if len(sys.argv) != 4:
    raise SystemExit("usage: independent-audit.py ORIGINAL_ZIP EXACT_HELPER_YAML EXACT_BASELINE_GUARD")
archive, helper_path, guard_path = map(pathlib.Path, sys.argv[1:])
sha = lambda b: hashlib.sha256(b).hexdigest()
assert len(archive.read_bytes()) == 5858
assert sha(archive.read_bytes()) == "b27940ec4ae392a2afcaeba913f5501a6e9bdf0cea9d9469379f122c6f7af30e"
helper = helper_path.read_bytes()
assert sha(helper) == "cc2e1bb9649c775e49e2ccac77674e0097643104f19519406ebd67b592755dd2"
workflow = yaml.safe_load(helper)
step = next(
    s["run"] for s in workflow["jobs"]["assets"]["steps"]
    if s.get("name", "").startswith("Verify exact helper lineage")
)
pins = (re.search(r"cat <<'R41_TEST_PINS'[^\n]+\n(.*?)\nR41_TEST_PINS", step, re.S)[1] + "\n").encode()
guard = guard_path.read_bytes()
assert sha(guard) == "6f9ce72fb52b45fb4c4a5380afb219adcf36078fa737e3635616647900fd07a3"
ns = {"__name__": "r41_strict_original_guard"}
exec(compile(guard, "<exact original guard>", "exec"), ns)
ns["self_test"]()
with zipfile.ZipFile(archive) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 13 and z.testzip() is None
    digest_rows = {
        row.split(b"  ./", 1)[1].decode(): row.split(b"  ./", 1)[0].decode()
        for row in z.read("SHA256SUMS").splitlines()
    }
    assert len(digest_rows) == 12 and set(digest_rows) == set(names) - {"SHA256SUMS"}
    assert all(sha(z.read(n)) == digest_rows[n] for n in digest_rows)
    assert z.read("source-pins.tsv") == pins and len(pins.splitlines()) == 21
    expected_source = [
        "f58f5894d19d720f54938e128b2b2d7e3b7af3a2",
        "f1d93bc3a566c6063580a18f02273596a6cbb10a",
        "cc4b0416584433fa969c2c157b7c2186e0380450",
        "6fc0072e637a23d0b6cca0f9b419d14191c4d7ba",
        "f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9",
    ]
    assert z.read("source.txt").decode().splitlines() == expected_source
    assert z.read("launch-head.txt") == b"f58f5894d19d720f54938e128b2b2d7e3b7af3a2\n51723208835\n1\n"
    assert z.read("assets.exit") == b"0\n"
    assert z.read("api-absence.exit") == b"1\n" and z.read("api-absence.log") == b""
    assert z.read("guard-self-test.log") == b"R41_SPZ_BASELINE_PURE_GUARD synthetic_controls=11\n"
    actual = ns["classify"](z.read("assets.log").decode(), 0)
    assert actual["status"] == "confirmed_existing_ply_boundary"
    assert actual["markers"] == 11 and actual["tests"] == 4
    receipt = (json.dumps(actual, indent=2) + "\n").encode()
    assert receipt == z.read("classification.json")
    result = {
        "run": 51723208835, "job": 159894582509, "artifact": 17824017763,
        "outerBytes": 5858, "outerSha256": sha(archive.read_bytes()),
        "members": 13, "manifestVerified": 12, "CRC": True, "sourcePins": 21,
        "remoteHelperExactSha256": sha(helper), "source": expected_source,
        "toolchain": z.read("toolchain.txt").decode(), "classification": actual,
        "classificationSha256": sha(receipt),
        "rawLogSha256": sha(z.read("assets.log")),
        "staticAPIAbsence": {"exit": 1, "outputBytes": 0},
        "guardSynthetic": 11, "receiptByteIdentical": True,
        "membersSHA256": {n: sha(z.read(n)) for n in names},
    }
    print(json.dumps(result, indent=2))
