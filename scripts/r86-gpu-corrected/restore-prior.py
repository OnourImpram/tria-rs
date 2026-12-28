#!/usr/bin/env python3
"""Verify exact immutable old actual raw evidence sealed before product."""
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    assert len(sys.argv) == 3
    owner, out = map(Path, sys.argv[1:])
    prior = json.loads((owner / "prior-map.json").read_text())
    assert prior["old_proof"]["artifact"] == 18049113038
    assert prior["old_proof"]["archive_sha256"] == "7d9fa6e6a1562b50724c9ec35620811c87db568a3d73f8a36a7278cfeeae828a"
    assert prior["old_proof"]["receipt_sha256"] == "78cda0c5a69161042ec6585d4b786f0c1c9fda6d728708d3ad1b8e11b8e1edd0"
    raw = base64.b64decode((owner / "prior-raw.tgz.b64").read_bytes(), validate=True)
    assert len(raw) == 6034
    assert sha(raw) == "390004d4130996296734b91a3cc27cc3815bd64b840004e91f336ddda1d95dad"
    want = prior["old_raw"]["members"]
    assert len(want) == 106 and sum(x["bytes"] for x in want.values()) == 1403832
    assert sum(p.startswith("raw/") for p in want) == 87
    assert sum(p.startswith("retained-r74/") for p in want) == 19
    out.mkdir(exist_ok=False)
    got = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            assert member.isfile() and not path.is_absolute() and ".." not in path.parts
            name = str(path)
            assert name in want and name not in got
            data = archive.extractfile(member).read()
            got[name] = {"bytes": len(data), "sha256": sha(data)}
            assert got[name] == want[name], name
            dst = out / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            assert not dst.exists()
            dst.write_bytes(data)
    assert got == want
    print("R86_PRIOR_RAW_PASS immutable_actual_artifact=18049113038 primary=87 retained_r74=19 total=106 bytes=1403832")

if __name__ == "__main__":
    main()
