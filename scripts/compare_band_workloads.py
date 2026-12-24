"""Run actual before/after release test binaries in alternating ABBA/BAAB order.

The Rust harness owns the timed region. This runner selects the identical
workload/worker count, verifies result digests, and summarizes raw samples.
No machine-dependent timing assertions.
"""

import argparse
import hashlib
import json
import os
import re
import statistics
import subprocess
from pathlib import Path


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="baseline release test executable")
    parser.add_argument("optimized", type=Path, help="optimized release test executable")
    parser.add_argument(
        "--workloads", nargs="+", default=["dense", "clipped", "sparse", "light_quad"],
        choices=["dense", "clipped", "sparse", "light_quad"],
    )
    parser.add_argument("--workers", nargs="+", type=int, default=[1, 2, 4, 8], choices=[1, 2, 4, 8])
    parser.add_argument(
        "--blocks", type=int, default=1,
        help="ABBA/BAAB alternating blocks (10 timed samples/version/block)",
    )
    parser.add_argument("--affinity", help="optional Linux taskset CPU list, e.g. 0-7")
    parser.add_argument("--baseline-ref", default="67ed0383b32814d292a14ab56deac7a0f94eae00")
    args = parser.parse_args()
    if args.blocks <= 0:
        parser.error("--blocks must be positive")
    for binary in [args.baseline, args.optimized]:
        if not binary.is_file() or not os.access(binary, os.X_OK):
            parser.error(f"not an executable file: {binary}")
    return args


def measured_run(binary, prefix, case, workers):
    env = dict(os.environ, TRIA_R7_WORKLOAD=case, TRIA_R7_WORKERS=str(workers))
    p = subprocess.run(
        prefix + [str(binary), "--ignored", "--nocapture", "--test-threads=1"],
        env=env, capture_output=True, text=True,
    )
    if p.returncode:
        raise RuntimeError(f"{binary.name} failed:\n{p.stdout}\n{p.stderr}")
    hit = re.search(r"coverage=(\d+) rgba=([a-f0-9]+) depth=([a-f0-9]+)", p.stdout)
    raw = re.search(r"raw=(\[[^\]]+\])", p.stdout)
    if not hit or not raw:
        raise RuntimeError(f"incomplete work measurement:\n{p.stdout}")
    data = json.loads(raw.group(1))
    if len(data) != 5:
        raise RuntimeError(f"expected five timed samples: {data}")
    return hit.groups(), data


def main():
    args = options()
    binaries = {"old": args.baseline.resolve(), "new": args.optimized.resolve()}
    for kind, binary in binaries.items():
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        print(f"{kind}: {binary.name} sha256={digest}", flush=True)
    prefix = ["taskset", "-c", args.affinity] if args.affinity else []
    print(
        f"baseline={args.baseline_ref}; identical release harness; ABBA/BAAB; "
        f"5 timed samples/run, {args.blocks * 2} runs per version; affinity={args.affinity}",
        flush=True,
    )
    order = [
        kind
        for block in range(args.blocks)
        for kind in (["old", "new", "new", "old"] if block % 2 == 0 else ["new", "old", "old", "new"])
    ]
    result = []
    for case in args.workloads:
        oracle = None
        for workers in args.workers:
            samples = {"old": [], "new": []}
            for kind in order:
                digest, raw = measured_run(binaries[kind], prefix, case, workers)
                oracle = digest if oracle is None else oracle
                if digest != oracle:
                    raise RuntimeError(f"digest mismatch: {case}, {workers}, {kind}: {oracle} != {digest}")
                samples[kind].extend(raw)
                print(f"{case} workers={workers} {kind} hash={digest} raw={raw}", flush=True)
            old, new = (statistics.median(samples[k]) for k in ["old", "new"])
            record = dict(
                workload=case, workers=workers,
                baseline_ms=old, optimized_ms=new, speedup=old/new,
                baseline_range=[min(samples["old"]), max(samples["old"])],
                optimized_range=[min(samples["new"]), max(samples["new"])],
                digest=oracle,
            )
            print("PAIRED " + json.dumps(record), flush=True)
            result.append(record)
    print("SUMMARY " + json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
