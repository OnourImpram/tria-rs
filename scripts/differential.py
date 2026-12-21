#!/usr/bin/env python3
"""Compare public Tria APIs with a pinned, user-supplied Three.js dev archive.

Python 3.10+, Node.js with ESM support and the workspace Rust toolchain are
required. Neither probe downloads dependencies or embeds third-party source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import struct
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_SHA256 = "a0c306829305cd4a2a38dea1e9befb10a5f95314274250894680e3f3005053a7"
ABSOLUTE, RELATIVE = 5e-5, 1e-5
MATRICES = ("local", "world", "inverse", "view", "perspective", "view_projection", "orthographic")
VECTORS = ("point", "normal", "perspective_origin", "perspective_direction",
           "orthographic_origin", "orthographic_direction")
INTERSECTIONS = ("ray_triangle", "ray_box")
ALL = MATRICES + VECTORS + INTERSECTIONS


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def cases(seed: int, count: int) -> str:
    """Generate one identical binary32 input stream for both implementations."""
    rng = random.Random(seed)
    uniform = rng.uniform

    def vector(span: float) -> list[float]:
        return [uniform(-span, span) for _ in range(3)]

    def transform() -> list[float]:
        # Signed, nonuniform scales and arbitrary axis-angle rotations.
        scale = [uniform(0.5, 2.5) * rng.choice((-1, 1)) for _ in range(3)]
        return [*vector(8), *vector(1), uniform(-math.pi, math.pi), *scale]

    rows = []
    for index in range(count):
        row = [*transform(), *transform(), *vector(2)]
        target = vector(2)
        eye = [target[0] + uniform(-10, 10), target[1] + uniform(-6, 6),
               target[2] + uniform(4, 16)]
        row += [*eye, *target, uniform(0.45, 1.85), uniform(0.65, 2.5),
                uniform(0.2, 1.5), uniform(20, 250), uniform(-1, 1), uniform(-1, 1)]
        row += [uniform(-6, -1), uniform(1, 6), uniform(-5, -1), uniform(1, 5)]

        # Randomly permute the depth axis. Include forward and reverse hits,
        # misses, parallel rays and origins inside the test box.
        center = vector(4)
        depth = rng.randrange(3)
        right, up = (depth + 1) % 3, (depth + 2) % 3
        side = rng.choice((-1, 1))
        mode = index % 8
        origin = center.copy()
        origin[depth] += side * (0.25 if mode == 4 else uniform(2, 7))
        origin[right] += uniform(-0.75, 0.75)
        origin[up] += uniform(-0.75, 0.75)
        destination = center.copy()
        destination[right] += 15 if mode == 1 else uniform(-0.25, 0.25)
        destination[up] += uniform(-0.25, 0.25)
        if mode == 7:
            # Inside the box and deliberately outside the triangle.
            destination[right] = center[right] + 0.9
            destination[up] = center[up] + 0.9
        direction = [b - a for a, b in zip(origin, destination)]
        if mode == 2:
            direction = [-v for v in direction]
        if mode == 3:
            direction[depth] = 0.0
        row += [*origin, *direction]
        for x, y in [(-1.5, -1.5), (1.5, -1.5), (0, 1.5)]:
            corner = center.copy()
            corner[right] += x
            corner[up] += y
            if mode == 5:
                # Tilt the triangle away from the coordinate planes.
                corner[depth] += uniform(-1, 1)
            row += corner
        if mode == 6:
            # A clear triangle hit with a disjoint box.
            center[up] += 6
        row += [x - 1.0 for x in center] + [x + 1.0 for x in center]
        rows.append(" ".join(repr(f32(value)) for value in row))
    return "\n".join(rows) + "\n"


def invoke(command: list[str], data: str) -> list[dict]:
    process = subprocess.run(command, input=data, text=True, stdout=subprocess.PIPE,
                             cwd=ROOT, check=True)
    rows = [json.loads(line) for line in process.stdout.splitlines()]
    for row in rows:
        if set(row) != set(ALL):
            raise ValueError("Unexpected probe metric set")
        for name, values in row.items():
            sizes = (16,) if name in MATRICES else (0, 3) if name in INTERSECTIONS else (3,)
            if not isinstance(values, list) or len(values) not in sizes:
                raise ValueError(f"Invalid probe field shape for {name}")
            if not all(math.isfinite(x) for x in values):
                raise ValueError(f"Non-finite result in {name}")
    return rows


def evaluate(reference: list[dict], actual: list[dict], count: int) -> dict:
    if len(actual) != count or len(reference) != count:
        raise ValueError("Incomplete probe output")
    report = {}
    for name in ALL:
        total = hits = failures = 0
        worst_abs = worst_ratio = 0.0
        worst_case = None
        mismatches = []
        for case, (ref, got) in enumerate(zip(reference, actual)):
            a, b = ref[name], got[name]
            hits += bool(a)
            failed = len(a) != len(b)
            for expected, measured in zip(a, b):
                total += 1
                # Rust Debug emits the shortest round-trip decimal. Recover
                # the actual binary32 value before comparing it to binary64.
                error = abs(expected - f32(measured))
                ratio = error / (ABSOLUTE + RELATIVE * abs(expected))
                worst_abs = max(worst_abs, error)
                if ratio > worst_ratio:
                    worst_case, worst_ratio = case, ratio
                failed |= ratio > 1
            if failed:
                failures += 1
                if len(mismatches) < 3:
                    mismatches.append({"case": case, "expected": a, "actual": b})
        report[name] = {
            "cases": count, "failed_cases": failures, "components_compared": total,
            "max_absolute_error": worst_abs, "max_fraction_of_tolerance": worst_ratio,
            "worst_fraction_case": worst_case,
        }
        if name in INTERSECTIONS:
            report[name].update(reference_hits=hits, reference_misses=count-hits)
            if not 0 < hits < count:
                raise ValueError("No hit/miss coverage")
        if mismatches:
            report[name]["failure_examples"] = mismatches
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Three.js development ZIP from the source audit")
    parser.add_argument("--seed", type=lambda v: int(v, 0), default=0x54524941)
    parser.add_argument("--samples", type=int, default=1024)
    parser.add_argument("--report", type=Path, help="Write a JSON receipt to this path")
    args = parser.parse_args()
    if not 5 <= args.samples <= 100000:
        parser.error("--samples must be between 5 and 100000")
    data = cases(args.seed, args.samples)
    # Keep one file handle from verification through extraction. Never extract
    # an arbitrary path or execute modules from an unrecognized archive.
    with args.archive.open("rb") as stream, tempfile.TemporaryDirectory() as temporary:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
        if digest.hexdigest() != ARCHIVE_SHA256:
            parser.error("Archive hash differs from the pinned development snapshot")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            core = archive.read("three.js-dev/build/three.core.js")
            version = json.loads(archive.read("three.js-dev/package.json"))["version"]
        module = Path(temporary) / "three-core.mjs"
        module.write_bytes(core)
        reference = invoke(["node", "scripts/differential-reference.mjs", str(module)], data)
    actual = invoke(["cargo", "run", "--locked", "--offline", "--quiet", "--release",
                     "-p", "tria-camera", "--example", "differential"], data)
    metrics = evaluate(reference, actual, args.samples)
    failed = sum(row["failed_cases"] for row in metrics.values())
    receipt = {
        "scope": "Seeded binary32 inputs, WebGPU coordinates, right-handed Y-up, near-plane rays",
        "archive_sha256": ARCHIVE_SHA256, "three_core_sha256": hashlib.sha256(core).hexdigest(),
        "three_package": version, "three_revision": "188dev",
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip(),
        "python": platform.python_version(), "seed": args.seed, "input_cases": args.samples,
        "input_sha256": hashlib.sha256(data.encode()).hexdigest(),
        "absolute_tolerance": ABSOLUTE, "relative_tolerance": RELATIVE,
        "metric_cases": len(ALL) * args.samples, "failed_metric_cases": failed,
        "components_compared": sum(row["components_compared"] for row in metrics.values()),
        "metrics": metrics,
    }
    text = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text, encoding="utf-8")
    print(text, end="")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
