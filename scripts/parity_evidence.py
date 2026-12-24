#!/usr/bin/env python3
"""Run the ignored parity test on Vulkan Tier 0 and retain per-scene CPU/GPU metrics."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TEST = "cpu_and_gpu_draw_the_same_picture"
PROBE_SCENES = {"clay", "agx", "aces"}


def parity_evidence(output, code):
    """No test selected, wrong tier, missing case and adapter failure never count as passing."""
    result = {"status": "failed", "exit": code, "scenes": {}}
    if "AdapterUnavailable" in output:
        result["status"] = "adapter_unavailable"
        return result
    adapter = re.search(r"Vulkan · (?:1×|[1-9]\d*× MSAA) on ([^\r\n]+)", output)
    if adapter:
        result["adapter"] = adapter[1].strip()
        result["backend"] = "Vulkan"
        result["tier"] = 0
    for match in re.finditer(r"^(.+?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*%\s*$", output, re.M):
        name = match[1].strip()
        if name in result["scenes"]:
            result["reason"] = "duplicate scene: " + name
            return result
        mean, limit, far = map(float, match.groups()[1:])
        result["scenes"][name] = {"mean": mean, "limit": limit, "percent_over_16": far}
    completed = re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;", output)
    if not code and adapter and completed and "NOT RUN:" not in output and PROBE_SCENES <= result["scenes"].keys():
        if all(row["mean"] <= row["limit"] for row in result["scenes"].values()):
            result["status"] = "passed"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/parity-vulkan")
    opts = parser.parse_args()
    opts.out.mkdir(parents=True, exist_ok=True)
    cmd = ["cargo", "test", "--manifest-path", "crates/tria-wgpu/Cargo.toml", "--all-features",
           "--locked", "--test", "parity", TEST, "--", "--ignored", "--exact", "--nocapture"]
    proc = subprocess.run(cmd, cwd=ROOT, env={**os.environ, "WGPU_BACKEND": "vulkan"},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    (opts.out / "test.log").write_text(proc.stdout, encoding="utf8")
    result = {"command": cmd, **parity_evidence(proc.stdout, proc.returncode)}
    (opts.out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(proc.stdout, end="")
    print(f"Vulkan Tier 0 parity: {result['status']} ({len(result['scenes'])} scenes)")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
