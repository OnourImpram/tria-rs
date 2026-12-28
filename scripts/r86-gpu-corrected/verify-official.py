#!/usr/bin/env python3
"""Read-only official R188 source provenance; no engine execution or fetch."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile

EXPECTED = {
    "package/src/textures/DepthTexture.js": (2872, "58a583a0a463d3e6733cb5dc674073e512e17b71670bcc7e2d77e36169d9c5fb"),
    "package/src/core/RenderTarget.js": (16282, "6de9faa8f2d8bb2e84d324c98435df09b7251723948570aeb99a9753ca53eed2"),
    "package/src/renderers/webgl/WebGLTextures.js": (73354, "756a7467bfeed63216c44775d3b94e738ee87196eee7d349cb5e68739046c73c"),
}
path = Path(sys.argv[1])
data = path.read_bytes()
assert path.name == "three-0.188.0.tgz"
assert len(data) == 4490394
assert hashlib.sha256(data).hexdigest() == "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
records = {}
with tarfile.open(path, "r:gz") as tar:
    seen = set()
    for row in tar.getmembers():
        parts = PurePosixPath(row.name).parts
        assert parts and parts[0] == "package" and ".." not in parts and not row.name.startswith("/")
        assert row.name not in seen and (row.isfile() or row.isdir()), row.name
        seen.add(row.name)
    package = json.load(tar.extractfile("package/package.json"))
    assert package["name"] == "three" and package["version"] == "0.188.0"
    for name, (size, sha) in EXPECTED.items():
        raw = tar.extractfile(name).read()
        actual = hashlib.sha256(raw).hexdigest()
        assert len(raw) == size and actual == sha, name
        records[name] = {"bytes": size, "sha256": actual}
out = {
    "schema": 1,
    "producer_job": "r188-shared-source", "shared_artifact": "r86-official-three-188-corrected",
    "relative_file": "three-0.188.0.tgz", "bytes": len(data),
    "sha256": hashlib.sha256(data).hexdigest(), "npm_version": package["version"],
    "source_members": records,
    "scope": "Official DepthTexture / RenderTarget / WebGLTextures source capability only; no Three.js GPU runtime or benchmark claim.",
}
Path(sys.argv[2]).write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print("R86_OFFICIAL_SOURCE_PASS exact_r188=true depth_source_modules=3 no_provider_fetch=true")
