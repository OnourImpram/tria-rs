#!/usr/bin/env python3
"""Choose exactly one actual installed Mesa lavapipe ICD, preserve refusal evidence."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

out = Path(sys.argv[1])
candidates = sorted(Path("/usr/share/vulkan/icd.d").glob("lvp_icd*.json"))
record = {"schema": 1, "candidates": [], "selected": None, "error": None}
try:
    for p in candidates:
        d = {"path": str(p), "exists": p.is_file(), "symlink": p.is_symlink()}
        if p.is_file():
            raw = p.read_bytes()
            d.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        record["candidates"].append(d)
    assert len(candidates) == 1, "exactly one lavapipe descriptor required"
    p = candidates[0]
    assert p.is_file() and not p.is_symlink()
    assert re.fullmatch(r"lvp_icd(?:\.x86_64)?\.json", p.name), p.name
    desc = json.loads(p.read_bytes())
    icd = desc["ICD"]
    lib = icd["library_path"]
    version = icd["api_version"]
    assert Path(lib).name == "libvulkan_lvp.so" and re.fullmatch(r"\d+\.\d+\.\d+", version)
    own = subprocess.run(["dpkg-query", "-S", str(p)], text=True, capture_output=True)
    record["package_owner_query"] = {
        "exit": own.returncode, "stdout": own.stdout, "stderr": own.stderr,
    }
    assert own.returncode == 0
    assert own.stdout.strip() in (f"mesa-vulkan-drivers:amd64: {p}", f"mesa-vulkan-drivers: {p}")
    record["selected"] = str(p)
    record["descriptor"] = desc
    out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(p)
except Exception as exc:
    record["error"] = f"{type(exc).__name__}: {exc}"
    out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    raise
