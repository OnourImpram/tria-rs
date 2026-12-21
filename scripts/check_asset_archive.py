#!/usr/bin/env python3
"""Exercise a local reference archive without committing any third-party model bytes.

The paths written under TemporaryDirectory are generated entirely by this script.
The model's URI only selects a regular ZIP member inside the same top-level archive tree.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import subprocess
import posixpath
import tempfile
from urllib.parse import unquote
from zipfile import ZipFile

MAX_FILE = 64 << 20
MAX_SIDECARS = 128 << 20


def read_member(archive, name, limit):
    info = archive.getinfo(name)
    if info.file_size > limit:
        raise ValueError(f"size budget exceeded: {name}")
    return archive.read(info)


def references(data, kind):
    if kind == ".gltf":
        document = json.loads(data)
        for key in ("buffers", "images"):
            for item in document.get(key, []):
                uri = item.get("uri")
                if uri and not uri.startswith("data:"):
                    yield uri
    elif kind in (".obj", ".mtl"):
        for line in data.decode("utf-8-sig").splitlines():
            tokens = line.split("#", 1)[0].split()
            if tokens[:1] == ["mtllib"] and kind == ".obj":
                yield from tokens[1:]
            if tokens[:1] == ["map_Kd"] and kind == ".mtl" and len(tokens) > 1:
                yield " ".join(tokens[1:])


def invoke(archive, name, binary, exercise):
    source = PurePosixPath(name)
    kind = source.suffix.lower()
    data = read_member(archive, name, MAX_FILE)
    with tempfile.TemporaryDirectory(prefix="tria-asset-") as directory:
        model = Path(directory) / ("model" + kind)
        model.write_bytes(data)
        command = [str(binary), str(model)]
        if exercise:
            command.append("--exercise")
        pending = list(references(data, kind))
        remaining = MAX_SIDECARS
        seen = set()
        while pending:
            uri = pending.pop()
            if uri in seen:
                continue
            seen.add(uri)
            if len(seen) > 512 or len(uri) > 1024 or "=" in uri or "\0" in uri:
                raise ValueError("sidecar name or count exceeds inspection limits")
            rel = PurePosixPath(unquote(uri))
            # A sibling model can share sidecars. Normalize only inside the
            # virtual ZIP tree. The host paths are always generated above.
            item = PurePosixPath(posixpath.normpath(str(source.parent / rel)))
            if (rel.is_absolute() or ".." in item.parts or
                    item.parts[:1] != source.parts[:1]):
                continue
            try:
                extra = read_member(archive, str(item), remaining)
            except KeyError:
                continue  # let the importer report required missing resources
            remaining -= len(extra)
            target = Path(directory) / str(len(seen))
            target.write_bytes(extra)
            command.append(f"{uri}={target}")
            if rel.suffix.lower() == ".mtl":
                pending.extend(references(extra, ".mtl"))
        result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    if result.returncode:
        return {"status": {2:"unsupported", 3:"invalid"}.get(result.returncode, "failed"),
                "reason": result.stderr.strip(), "returncode": result.returncode}
    return {"status": "ok", **json.loads(result.stdout)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--binary", type=Path, default=Path("target/debug/examples/inspect_asset"))
    parser.add_argument("--exercise", action="store_true", help="decode images and sample motion")
    parser.add_argument("--report", type=Path, help="optional JSON result file")
    parser.add_argument("--baseline", type=Path, help="compare all outcomes and counts to a prior report")
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text()) if args.baseline else None
    binary = args.binary.resolve(strict=True)
    digest = sha256()
    with args.archive.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    records = {}
    with ZipFile(args.archive) as archive:
        models = sorted(n for n in archive.namelist() if n.lower().endswith((".obj", ".gltf", ".glb")))
        if not models or len(models) > 1024 or len(models) != len(set(models)):
            raise ValueError("expected between 1 and 1024 unique model paths")
        for name in models:
            try:
                entry = invoke(archive, name, binary, args.exercise)
            except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as err:
                entry = {"status": "failed", "reason": str(err)}
            records[name] = entry
            print(f"{entry['status']:11} {name} {entry.get('reason', '')}", flush=True)
    counts = Counter(x["status"] for x in records.values())
    print(f"ZIP SHA-256 {digest.hexdigest()} | {len(records)} files | {dict(counts)}")
    report = {"sha256": digest.hexdigest(), "exercise": args.exercise,
              "counts": counts, "assets": records}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2)+"\n")
    if baseline is not None:
        if baseline != report:
            print("Results differ from baseline")
            for path in sorted(set(records) | set(baseline["assets"])):
                if records.get(path) != baseline["assets"].get(path):
                    print("changed", path)
            return 1
        print("Matched every recorded result, including documented rejections.")
    return int(counts["failed"] != 0 or (baseline is None and counts["invalid"] != 0))


if __name__ == "__main__":
    raise SystemExit(main())
