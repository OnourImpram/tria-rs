#!/usr/bin/env python3
"""Exact single Mesa lavapipe ICD discovery; no guessed path."""
import hashlib,json,pathlib,sys
from pathlib import Path
roots=[Path("/usr/share/vulkan/icd.d"),Path("/etc/vulkan/icd.d")]
found=sorted({str(p) for r in roots if r.is_dir() for p in r.glob("lvp_icd*.json") if p.is_file()})
out={"candidates":found}
try:
    assert len(found)==1,"exact one genuine lavapipe ICD required"
    p=Path(found[0]);b=p.read_bytes();doc=json.loads(b)
    library=doc["ICD"]["library_path"]
    assert "libvulkan_lvp.so" in Path(library).name and doc["file_format_version"] and doc["ICD"]["api_version"]
    out.update(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),library=library,format=doc["file_format_version"],api=doc["ICD"]["api_version"])
    print(str(p))
finally:
    Path(sys.argv[1]).write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
