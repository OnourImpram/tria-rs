#!/usr/bin/env python3
"""Exact same-host witness for the primary and selective adjacent native lanes."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
def cmd(*a):return subprocess.check_output(a).decode().strip()
def main():
    icd=json.loads(Path(sys.argv[1]).read_bytes())
    path=Path(icd["path"])
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    assert sha==icd["sha256"] and os.environ["VK_ICD_FILENAMES"]==os.environ["VK_DRIVER_FILES"]==str(path) and os.environ["WGPU_BACKEND"]=="vulkan"
    models=sorted(set(l.split(":",1)[1].strip()for l in Path("/proc/cpuinfo").read_text().splitlines()if l.startswith("model name")and ":"in l))
    assert models
    print(json.dumps({"bootId":Path("/proc/sys/kernel/random/boot_id").read_text().strip(),"kernel":cmd("uname","-a"),"cpuModel":" | ".join(models),"rustc":cmd("rustc","--version"),"cargo":cmd("cargo","--version"),"icdSha256":sha},sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
