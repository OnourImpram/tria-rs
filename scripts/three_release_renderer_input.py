#!/usr/bin/env python3
"""Provenance-only input for an explicit official Three.js r188 renderer lane.

No downloads, archive execution, renderer or timing. The separate historical
188dev ZIP pin is not used or changed. Positive synthetic fixtures exercise
private parsing controls, never certify an official archive.
"""
import argparse
import base64
from dataclasses import dataclass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tarfile
from types import MappingProxyType

# Actual archived identity in docs/evidence/three-glb-bridge/report.json;
# npm SRI/SHA-1 also pinned in scripts/three-glb-bridge/three-pin.mjs.
OFFICIAL = MappingProxyType({
    "name": "three", "version": "0.188.0", "revision": "188",
    "bytes": 4490394,
    "sha256": "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9",
    "integrity": "sha512-GaivmqgAanchd5Jcw3qV2BY6HwWjkJsYDIuG7MHFNAiVFqrJJjgUtZR+wfCNNIfoWb7pFGcI5nywzfeyvCamYg==",
    "shasum": "879daea3c8c4236dc03ad440dc9cb06702d70b43",
    "tag": "r188", "tagObject": "8fdbde6ae66652f1fe0f5017cb3bf19cf41b1c33",
    "commit": "ef8cc6431ec0caea30aa9326dcf5d55d83f77391",
    "tree": "82d33590963df3224ce385ce28723865158a741f",
})
ENTRY = "three.webgpu.js"
BUILD = re.compile(r"package/build/([A-Za-z0-9][A-Za-z0-9_.-]*\.js)\Z")
ROUTE = re.compile(r"/reference-release/([A-Za-z0-9][A-Za-z0-9_.-]*\.js)\Z")
MAX_MODULE_BYTES = 32 * 1024 * 1024
MAX_BUILD_BYTES = 128 * 1024 * 1024
MAX_ENTRIES = 20000
MAX_MODULES = 256


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_archive_bytes(data):
    """Only these exact independently observed and registry-pinned bytes."""
    if len(data) != OFFICIAL["bytes"]:
        raise ValueError("Unexpected official archive byte count")
    if _sha(data) != OFFICIAL["sha256"]:
        raise ValueError("Unexpected official archive SHA-256")
    sri = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")
    if sri != OFFICIAL["integrity"]:
        raise ValueError("Unexpected official archive npm SRI")
    if hashlib.sha1(data).hexdigest() != OFFICIAL["shasum"]:
        raise ValueError("Unexpected official archive npm SHA-1")


@dataclass(frozen=True)
class BuildSnapshot:
    """Immutable selected module bytes. No path is extracted to disk."""
    modules: MappingProxyType

    def inventory(self):
        return {name: {"bytes": len(data), "sha256": _sha(data)}
                for name, data in sorted(self.modules.items())}


def _read_build_snapshot(data):
    """Private parser: callers must verify the actual pin before using bytes."""
    modules, seen, package_json = {}, set(), None
    total = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for ordinal, member in enumerate(archive, 1):
            if ordinal > MAX_ENTRIES:
                raise ValueError("Official archive entry budget exceeded")
            package = member.name == "package/package.json"
            found = BUILD.fullmatch(member.name)
            if not package and not found:
                continue  # never extract other paths, links or package files
            name = "package.json" if package else found.group(1)
            if name.casefold() in seen:
                raise ValueError("Official archive duplicate selected path")
            seen.add(name.casefold())
            if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE):
                raise ValueError("Expected regular module or package manifest")
            limit = 256 * 1024 if package else MAX_MODULE_BYTES
            if member.size <= 0 or member.size > limit:
                raise ValueError("Official module or package manifest size budget exceeded")
            if not package:
                total += member.size
                if total > MAX_BUILD_BYTES or len(modules) >= MAX_MODULES:
                    raise ValueError("Official renderer module inventory budget exceeded")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("Missing regular member bytes")
            with stream:
                body = stream.read(member.size + 1)
            if len(body) != member.size:
                raise ValueError("Official member byte count mismatch")
            if package:
                package_json = json.loads(body)
            else:
                modules[name] = body
    if not isinstance(package_json, dict) or package_json.get("name") != OFFICIAL["name"] or package_json.get("version") != OFFICIAL["version"]:
        raise ValueError("Unexpected official package identity")
    exports = package_json.get("exports")
    webgpu = exports.get("./webgpu") if isinstance(exports, dict) else None
    if isinstance(webgpu, dict):
        webgpu = webgpu.get("import")
    if webgpu != "./build/" + ENTRY:
        raise ValueError("Unexpected official WebGPU export")
    if not {ENTRY, "three.core.js"} <= modules.keys():
        raise ValueError("Official archive missing required build modules")
    return BuildSnapshot(MappingProxyType(modules))


def load_verified_build(path):
    # Same open descriptor and immutable bytes for pin and tar parsing.
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Unexpected official archive file type")
    with path.open("rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != OFFICIAL["bytes"]:
            raise ValueError("Unexpected official archive byte count or file type")
        data = file.read(OFFICIAL["bytes"] + 1)
    verify_archive_bytes(data)
    return _read_build_snapshot(data)


def verify_served_modules(snapshot, requests, actual_revision):
    """Check actual loopback response-body hashes plus browser module revision.

    The future runner must use the verified snapshot for serving and log each
    actual response's path/hash. This pure check alone does not prove execution
    or renderer/device success; the browser visual/device gate remains required.
    """
    if actual_revision != OFFICIAL["revision"]:
        raise ValueError("Unexpected official runtime revision")
    checked = {}
    for row in requests:
        path = row.get("path") if isinstance(row, dict) else None
        found = ROUTE.fullmatch(path) if isinstance(path, str) else None
        if not found or found.group(1) not in snapshot.modules:
            raise ValueError("Unexpected unverified renderer route")
        name = found.group(1)
        expected = _sha(snapshot.modules[name])
        if row.get("sha256") != expected:
            raise ValueError("Official served module byte digest mismatch")
        checked[name] = expected
    if ENTRY not in checked:
        raise ValueError("Official renderer entrypoint was not served")
    return dict(sorted(checked.items()))


def inspect_archive(path):
    base = {"lane": "official-release-r188", "expectedArchive": dict(OFFICIAL),
            "comparisonStatus": "NOT RUN", "runtimeRevision": None,
            "scope": "Input provenance only; no renderer execution or measurement"}
    if path is None:
        return {**base, "status": "NOT RUN", "reason": "No local exact official archive supplied"}
    try:
        snapshot = load_verified_build(path)
    except FileNotFoundError:
        return {**base, "status": "NOT RUN", "reason": "Local exact official archive unavailable"}
    return {**base, "status": "verified-input", "entrypoint": ENTRY,
            "buildModules": snapshot.inventory()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Already available exact three@0.188.0 npm archive")
    args = parser.parse_args()
    try:
        report = inspect_archive(args.archive)
    except (ValueError, OSError, tarfile.TarError) as error:
        # No source bytes or stack/path details in this failure receipt.
        print(json.dumps({"lane": "official-release-r188", "status": "FAIL",
                          "comparisonStatus": "NOT RUN",
                          "reason": str(error) if isinstance(error, ValueError) else "Cannot read verified archive"}))
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
