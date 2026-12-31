#!/usr/bin/env python3
"""R104 OLD SDK native positive-only separate proof; no absent symbol compiled."""
import argparse
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from common import capture,dump,git,manifest,need,sha_file,verify_lane

TREE="111be54cc255cc0227c6a75710523e52da6ac5d7"
PATCH="1c375c6cad0fada25040e8debfcbbce409e2ee99b2b44ea01816d9f97679ea6a"
GUARD="8b6197325e7b72670cb29586d0f34378296fe5f35330ce5cfac45650a3c24778"
TITLE="geometry::r104_uv_range_controls::r104_uv_range_native_existing_whole_edit_and_hidden_uv0_control"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("host","lane","out"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args();host,lane,out=(getattr(a,n).resolve()for n in ("host","lane","out"))
    changed={"crates/tria-wasm/src/geometry.rs":"3a216af7952eba63014fc828f6cc6dcd06ab6b6d",
             "crates/tria-wasm/src/geometry/r104_uv_range_controls.rs":"fed5fc92b66a02f5565ac1fb175db585c0f53886"}
    origin=verify_lane(host,lane,out,[(HERE/"sdk-native.patch",PATCH)],changed,TREE)
    guard_path=HERE/"verify-r104-uv-range-update.py"
    need(sha_file(guard_path)==GUARD,"exact frozen SDK guard")
    guard=runpy.run_path(str(guard_path),run_name="r104_native_guard")
    need(sha_file(lane/"crates/tria-wasm/src/geometry/r104_uv_range_controls.rs")==guard["NATIVE_CONTROL_SHA"],"exact native old fixture")
    version=capture(out,"rust-version",["rustc","+1.101.0","-Vv"],lane,{0})
    cargo=capture(out,"cargo-version",["cargo","+1.101.0","-V"],lane,{0})
    need(version.stdout.startswith(b"rustc 1.101.0 ")and cargo.stdout.startswith(b"cargo 1.101.0 "), "exact target toolchain")
    receipts={}
    for profile in ("debug","release"):
        cmd=["cargo","+1.101.0","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","-p","tria-wasm","--lib"]
        if profile=="release":cmd.append("--release")
        cmd.extend([TITLE,"--","--exact","--nocapture","--test-threads=1"])
        r=capture(out,profile,cmd,lane,{0})
        q=guard["validate_native"](r.stdout.decode(),r.stderr.decode(),r.returncode)
        need(q["nativeLegacyTests"]==1 and q["noAbsentSymbol"] is True,"actual legacy native pass")
        dump(out/f"{profile}.receipt.json",q);receipts[profile]=q
    need(not git(lane,"status","--porcelain","--untracked-files=no"),"tracked native lane unchanged")
    dump(out/"receipt.json",{"schema":"r104-old-sdk-native-legacy-v1","origin":origin,
          "title":TITLE,"profiles":receipts,"legacyNativeTestsPerProfile":1,"noAbsentSymbol":True})
    manifest(out)


if __name__=="__main__":main()
