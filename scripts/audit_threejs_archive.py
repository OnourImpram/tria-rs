#!/usr/bin/env python3
"""Verify a Three.js source ZIP and report package/revision/domain inventory."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import zipfile
from pathlib import PurePosixPath


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", help="Path to the downloaded Three.js GitHub ZIP")
    args = parser.parse_args()
    digest = hashlib.sha256()
    with open(args.archive, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    with zipfile.ZipFile(args.archive) as archive:
        corrupt = archive.testzip()
        if corrupt is not None:
            raise SystemExit(f"ZIP CRC failure: {corrupt}")
        names = archive.namelist()
        package_path = next(name for name in names if name.endswith("/package.json"))
        prefix = package_path.removesuffix("package.json")
        package = json.loads(archive.read(package_path))
        revision_path = prefix + "src/constants.js"
        revision_source = archive.read(revision_path).decode("utf-8")
        revision = None
        for line in revision_source.splitlines():
            if line.startswith("export const REVISION"):
                revision = line.split("=", 1)[1].strip().strip(";'").strip("'")
                break

        counts: collections.Counter[str] = collections.Counter()
        root_modules: list[str] = []
        for name in names:
            if name.startswith(prefix + "src/") and name.endswith(".js"):
                relative = PurePosixPath(name).relative_to(PurePosixPath(prefix + "src"))
                if len(relative.parts) > 1:
                    counts[relative.parts[0]] += 1
                elif relative.parts:
                    root_modules.append(relative.name)

    report = {
        "package_version": package.get("version"),
        "source_revision": revision,
        "archive_entries": len(names),
        "source_js_files": sum(counts.values()) + len(root_modules),
        "domain_js_files": sum(counts.values()),
        "domain_count": len(counts),
        "root_level_modules": sorted(root_modules),
        "domains": dict(sorted(counts.items())),
        "sha256": digest.hexdigest(),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
