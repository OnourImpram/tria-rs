#!/usr/bin/env python3
"""Read-only exact single genuine Mesa lavapipe ICD discovery, never choose arbitrarily."""
from pathlib import Path
import hashlib
import json
import re
import sys

root = Path("/usr/share/vulkan/icd.d")
candidates = sorted(p for p in root.glob("lvp_icd*.json")
                    if re.fullmatch(r"lvp_icd(?:\.x86_64)?\.json", p.name))
result = {"candidates": [str(p) for p in candidates], "allMatchingNames": sorted(str(p) for p in root.glob("lvp_icd*.json"))}
try:
    assert result["candidates"] == result["allMatchingNames"] and len(candidates) == 1, "exactly one expected lvp manifest"
    p = candidates[0]
    assert p.is_file() and not p.is_symlink(), "regular ICD manifest"
    b = p.read_bytes()
    d = json.loads(b)
    icd = d["ICD"]
    library = icd["library_path"]
    assert Path(library).name == "libvulkan_lvp.so", "genuine lavapipe manifest"
    assert re.fullmatch(r"1\.\d+\.\d+", icd["api_version"]), "ICD API version"
    result.update(path=str(p), bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                  library=library, api=icd["api_version"], format=d["file_format_version"])
    Path(sys.argv[1]).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(p)
except BaseException as exc:
    result.update(failure=type(exc).__name__, detail=str(exc))
    Path(sys.argv[1]).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    raise
