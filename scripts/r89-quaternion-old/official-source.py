#!/usr/bin/env python3
"""Pure official archive and extracted module identity check before actual Node observation."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
WANT = json.loads((HERE / "prior-retained.json").read_bytes())["official"]

def info(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def main():
    archive, extracted = map(Path, sys.argv[1:])
    tar = info(archive.read_bytes())
    assert tar == WANT["tar"]
    modules = {}
    with tarfile.open(archive, "r:gz") as src:
        for name, expected in WANT["modules"].items():
            members = [m for m in src.getmembers() if m.name == name]
            assert len(members) == 1 and members[0].isfile()
            data = src.extractfile(members[0]).read()
            path = extracted / name
            assert path.is_file() and not path.is_symlink() and data == path.read_bytes()
            assert info(data) == expected
            modules[name] = info(data)
    pkg = json.loads((extracted / "package/package.json").read_bytes())
    assert pkg["name"] == "three" and pkg["version"] == WANT["version"] == "0.188.0"
    print(json.dumps(dict(tar=tar, modules=modules, version=pkg["version"]), sort_keys=True))

if __name__ == "__main__":
    main()
