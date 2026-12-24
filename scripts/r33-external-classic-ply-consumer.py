#!/usr/bin/env python3
"""Test-only local npm consumer for the independent external Classic PLY witness.

Uses one exact prior Tria tarball; fetches only locked official npm archives,
validates every archive before installation, disables package lifecycle scripts
and leaves browser, GPU and model assets out of this mandatory proof.
"""
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import urllib.request
import zipfile

# Exact closure from the official SuperSplat 3.10.2 package-lock.json,
# Git source ad944eb8aca6eb0eff8c8e9f0e1848b269761b13, lock blob
# a5afe4de9290355e9d89655ecd74d10908bcd6bd. No registry resolution.
OFFICIAL = json.loads(r'''{
  "node_modules/@playcanvas/splat-transform": {
    "version": "3.13.1",
    "resolved": "https://registry.npmjs.org/@playcanvas/splat-transform/-/splat-transform-3.13.1.tgz",
    "integrity": "sha512-jnFLBzm8qA4EHPc7H/uQl1FSIGZQJc6xpcFzrhq6y7BnImQzvwKeuMTy1vWaxAnhbnqck8MwYqH2dn2CKVyQ/g==",
    "dev": true,
    "license": "MIT",
    "dependencies": {
      "@adobe/spz": "0.3.2",
      "webgpu": "0.6.2"
    },
    "bin": {
      "splat-transform": "bin/cli.mjs"
    },
    "engines": {
      "node": ">=22.0.0"
    },
    "peerDependencies": {
      "playcanvas": "^2.0.0"
    }
  },
  "node_modules/playcanvas": {
    "version": "2.24.3",
    "resolved": "https://registry.npmjs.org/playcanvas/-/playcanvas-2.24.3.tgz",
    "integrity": "sha512-ai+kWEg3ERFk4ktSmPe/bN+fBb0PObWp1rZI1dixaDbv1NxP6SkwHKVHn9YoKNBNxCJqYs1DCpAicO+HAQ904A==",
    "dev": true,
    "license": "MIT",
    "dependencies": {
      "@types/webxr": "^0.5.24",
      "@webgpu/types": "^0.1.70"
    },
    "engines": {
      "node": ">=18.3.0"
    }
  },
  "node_modules/@adobe/spz": {
    "version": "0.3.2",
    "resolved": "https://registry.npmjs.org/@adobe/spz/-/spz-0.3.2.tgz",
    "integrity": "sha512-TL6m1qiGiV4hPVG/eEVsdVVsejL+DkERMq2fT5vHgKEGThp651TE8hIxGb8wkN8BMhlQN8q//z5Ky2nZ/OmCeA==",
    "dev": true,
    "license": "ISC"
  },
  "node_modules/webgpu": {
    "version": "0.6.2",
    "resolved": "https://registry.npmjs.org/webgpu/-/webgpu-0.6.2.tgz",
    "integrity": "sha512-3L4GfmqJLvYUIEWJngEQY+2HQiUlAFkg8+P8NDDj3Xx5hHHIFO/r8JW+ynfqBj7kHN4mbnwO74uB+lrRtLhp4Q==",
    "dev": true,
    "hasInstallScript": true,
    "license": "MIT",
    "dependencies": {
      "@webgpu/types": "^0.1.72",
      "debug": "^4.4.0"
    }
  },
  "node_modules/@types/webxr": {
    "version": "0.5.24",
    "resolved": "https://registry.npmjs.org/@types/webxr/-/webxr-0.5.24.tgz",
    "integrity": "sha512-h8fgEd/DpoS9CBrjEQXR+dIDraopAEfu4wYVNY2tEPwk60stPWhvZMf4Foo5FakuQ7HFZoa8WceaWFervK2Ovg==",
    "dev": true,
    "license": "MIT"
  },
  "node_modules/@webgpu/types": {
    "version": "0.1.74",
    "resolved": "https://registry.npmjs.org/@webgpu/types/-/types-0.1.74.tgz",
    "integrity": "sha512-lgiI4hbuLcI9unnm2cL/tvCaQU45dp0xcLWJh5uB/9MBGvIA4F8XIk7nSiBeg+K4xWGYwgZKn80LmERI5CxoTA==",
    "dev": true,
    "license": "BSD-3-Clause"
  },
  "node_modules/debug": {
    "version": "4.4.3",
    "resolved": "https://registry.npmjs.org/debug/-/debug-4.4.3.tgz",
    "integrity": "sha512-RGwwWnwQvkVfavKVt22FGLw+xYSdzARwm0ru6DhTVA3umU5hZc28V3kO4stgYryrTlLpuvgI9GiijltAjNbcqA==",
    "dev": true,
    "license": "MIT",
    "dependencies": {
      "ms": "^2.1.3"
    },
    "engines": {
      "node": ">=6.0"
    },
    "peerDependenciesMeta": {
      "supports-color": {
        "optional": true
      }
    }
  },
  "node_modules/ms": {
    "version": "2.1.3",
    "resolved": "https://registry.npmjs.org/ms/-/ms-2.1.3.tgz",
    "integrity": "sha512-6FlzubTLZG3J2a/NVCAleEhjzq5oxgHyaCU9yYXvcLsvoVaHJq/s5xXI6/XXP6tz7R9xAOtHnSO/tXtF3WRTlA==",
    "dev": true,
    "license": "MIT"
  }
}''')

R32_ARTIFACT_BYTES = 4_763_487
R32_ARTIFACT_SHA256 = "eaea04c309751865dde34d044874bd7bb40c3cfcdb8da7352b347def78ce831c"
R32_TAR_BYTES = 2_405_144
R32_TAR_SHA256 = "263a7b9fa7c055e5d81afb852fb499c2eb1d15d4bdd9f4f9e08e5e63fd196759"
R32_TAR_MEMBER = "npm/tria-rs-web-1.0.0.tgz"
R32_BINDING_SHA256 = "676dace3db593929f51a324fe3cdf7e5b735f0f6e311f279670624cb3dbf0355"
R32_CPU_SHA256 = "d8b6ae8eeafcf0aa5ed84a05b278109d21a1dc80dd92445cec03a3629c94aec3"
R32_ASSET_SHA256 = "7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa"
ARCHIVE_CAP = 128 * 1024 * 1024
TOTAL_CAP = 256 * 1024 * 1024


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def sri(data):
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


def verify_r32_artifact(artifact):
    assert artifact.stat().st_size == R32_ARTIFACT_BYTES
    raw = artifact.read_bytes()
    assert sha256(raw) == R32_ARTIFACT_SHA256
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        names = z.namelist()
        assert len(names) == len(set(names)) == 85
        payload = z.read(R32_TAR_MEMBER)
    assert len(payload) == R32_TAR_BYTES
    assert sha256(payload) == R32_TAR_SHA256
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as t:
        names = t.getnames()
        assert len(names) == len(set(names)) == 65
        assert all(n.startswith("package/") and ".." not in Path(n).parts for n in names)
        assert all(m.isfile() for m in t.getmembers())
        package = json.load(t.extractfile("package/package.json"))
        assert (package["name"], package["version"]) == ("@tria-rs/web", "1.0.0")
        assert not package.get("dependencies")
        expected = {
            "package/wasm/BUILD_BINDING.json": R32_BINDING_SHA256,
            "package/wasm/tria_wasm_bg.wasm": R32_CPU_SHA256,
            "package/wasm/tria_wasm_gpu_bg.wasm": R32_ASSET_SHA256,
        }
        for name, digest in expected.items():
            assert sha256(t.extractfile(name).read()) == digest, name
    return payload


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_official(entry, remaining):
    # No third-party endpoint, credential, implicit redirect, or package
    # execution. Archive data is capped even if Content-Length is absent.
    url = entry["resolved"]
    assert url.startswith("https://registry.npmjs.org/") and url.endswith(".tgz")
    cap = min(ARCHIVE_CAP, remaining)
    assert cap > 0
    request = urllib.request.Request(url, headers={"User-Agent": "tria-rs-interop-witness"})
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=60) as response:
        assert response.geturl() == url and response.status == 200
        declared = response.headers.get("Content-Length")
        if declared is not None:
            assert 0 <= int(declared) <= cap, url
        raw = response.read(cap + 1)
    assert 0 < len(raw) <= cap, url
    assert sri(raw) == entry["integrity"], url
    return raw


def main():
    artifact = Path(sys.argv[1])
    consumer = Path(sys.argv[2]).resolve()
    evidence = Path(sys.argv[3]).resolve()
    consumer.mkdir(parents=True, exist_ok=False)
    evidence.mkdir(parents=True, exist_ok=True)
    tarballs = consumer / "tarballs"
    tarballs.mkdir()
    tria = verify_r32_artifact(artifact)
    tria_tar = "tarballs/tria-rs-web-1.0.0.tgz"
    (consumer / tria_tar).write_bytes(tria)

    dependencies = {
        "@playcanvas/splat-transform": "3.13.1",
        "playcanvas": "2.24.3",
        "@tria-rs/web": "file:" + tria_tar,
    }
    root = {"name": "tria-r33-external-witness", "version": "0.0.0", "private": True,
            "type": "module", "dependencies": dependencies}
    package_lock = {
        "name": root["name"], "version": root["version"],
        "lockfileVersion": 3, "requires": True,
        "packages": {"": {"name": root["name"], "version": root["version"],
                          "dependencies": dependencies}},
    }
    package_lock["packages"]["node_modules/@tria-rs/web"] = {
        "version": "1.0.0", "resolved": "file:" + tria_tar,
        "integrity": sri(tria), "license": "MIT OR Apache-2.0",
    }
    receipt = {
        "scope": "Read exact pre-verified R32 npm artifact; download exact official lock closure only",
        "r32": {"source": "192e8e306df2a4d963b7bf609ad126c648b54b9c", "run": 51637544491,
                "artifact": 17789087431, "archiveBytes": R32_ARTIFACT_BYTES,
                "archiveSha256": R32_ARTIFACT_SHA256, "archiveCRC": True,
                "tarMember": R32_TAR_MEMBER, "tarMembers": 65, "tarBytes": len(tria),
                "tarSha256": sha256(tria), "tarIntegrity": sri(tria),
                "bindingSha256": R32_BINDING_SHA256, "cpuSha256": R32_CPU_SHA256,
                "assetSha256": R32_ASSET_SHA256},
        "officialLock": {"source": "ad944eb8aca6eb0eff8c8e9f0e1848b269761b13",
                         "blob": "a5afe4de9290355e9d89655ecd74d10908bcd6bd"},
        "archives": [],
    }
    remaining = TOTAL_CAP
    for path, original in OFFICIAL.items():
        name = path.removeprefix("node_modules/")
        archive = fetch_official(original, remaining)
        remaining -= len(archive)
        filename = name.replace("@", "").replace("/", "-") + "-" + original["version"] + ".tgz"
        rel = "tarballs/" + filename
        (consumer / rel).write_bytes(archive)
        entry = dict(original)
        # These are production dependencies of this isolated consumer, not
        # SuperSplat's devDependencies. Retain exact transitives and integrity.
        for key in ("dev", "devOptional", "optional"):
            entry.pop(key, None)
        entry["resolved"] = "file:" + rel
        package_lock["packages"][path] = entry
        row = {"name": name, "version": entry["version"], "url": original["resolved"],
               "bytes": len(archive), "sha256": sha256(archive), "integrity": sri(archive),
               "license": entry.get("license"), "hasInstallScript": entry.get("hasInstallScript", False)}
        receipt["archives"].append(row)
        print("VERIFIED_ARCHIVE", json.dumps(row, sort_keys=True), flush=True)
    receipt["totalExternalArchiveBytes"] = TOTAL_CAP - remaining
    assert len(receipt["archives"]) == 8
    write_json(consumer / "package.json", root)
    write_json(consumer / "package-lock.json", package_lock)
    write_json(evidence / "external-dependency-receipt.json", receipt)
    write_json(evidence / "consumer-package.json", root)
    write_json(evidence / "consumer-package-lock.json", package_lock)
    print("R33_LOCKED_ARCHIVES_OK", len(receipt["archives"]), flush=True)


if __name__ == "__main__":
    main()
