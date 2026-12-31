#!/usr/bin/env python3
"""Actual corrected native SDK targeted proof, no Web compile or OLD replay."""
import argparse
import runpy
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from common import capture,dump,git,manifest,need,sha_file,verify_lane

TREE="cb54301047a1b3b10c74b970b2a6b41a29137de1"
CHANGED={
    "crates/tria-geometry/src/mesh.rs":"2c4a6488610789cbb24ee707012c0ce6bacd73f7",
    "crates/tria-wasm/src/geometry.rs":"147858682ec1ad8ad95f3c3ffcfcce25ed725452",
    "crates/tria-wasm/src/geometry/r104_uv_range_controls.rs":"fed5fc92b66a02f5565ac1fb175db585c0f53886",
    "crates/tria-wasm/src/geometry/r104_uv_range_update_tests.rs":"061026225fcd4b0d8fb55e37ed54d8e15bb9ddaa",
    "packages/tria-web/src/engine.ts":"353eb1f13131d34e33e21489becfcdad982837ad",
}
PATCHES=[
    ("sdk-native.patch","1c375c6cad0fada25040e8debfcbbce409e2ee99b2b44ea01816d9f97679ea6a"),
    ("sdk-product.patch","97b50d0820b28a909dbb91865556615469a711ec8e88767c71dee9ddfaef2095"),
    ("sdk-new-tests.patch","d6cac239511ce75ce83b1166443499b807b4edc1478650dd51b658e58ce27521"),
]
GUARD_SHA="820be2a2eba8dcaf4d936db0f5e503304dead6aa3b2a805a26038b22af68ab69"
OLD_FIXTURE_SHA="fd1b9c12a93b50ba9a56e132a1e27f8363a76c54bd04371adae3315b46c621fc"
NEW_FIXTURE_SHA="e093f7ee5f0e42209c46a41e7051f165762358054f1fe890a029c8497f053a56"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("host","lane","out"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args();host,lane,out=(getattr(a,k).resolve() for k in ("host","lane","out"))
    origin=verify_lane(host,lane,out,[(HERE/n,h) for n,h in PATCHES],CHANGED,TREE)
    guard_file=HERE/"verify-r104-uv-range-native-current.py"
    need(sha_file(guard_file)==GUARD_SHA,"exact current native guard")
    need(sha_file(lane/"crates/tria-wasm/src/geometry/r104_uv_range_controls.rs")==OLD_FIXTURE_SHA,"exact frozen native OLD fixture")
    need(sha_file(lane/"crates/tria-wasm/src/geometry/r104_uv_range_update_tests.rs")==NEW_FIXTURE_SHA,"exact supplemental current native fixture")
    guard=runpy.run_path(str(guard_file),run_name="r104_current_native_guard")
    version=capture(out,"rust-version",["rustc","+1.101.0","-Vv"],lane,{0})
    cargo=capture(out,"cargo-version",["cargo","+1.101.0","-V"],lane,{0})
    need(version.stdout.startswith(b"rustc 1.101.0 ") and cargo.stdout.startswith(b"cargo 1.101.0 "), "exact native toolchain")
    receipts={}
    for profile in ("debug","release"):
        cmd=["cargo","+1.101.0","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","-p","tria-wasm","--lib"]
        if profile=="release":cmd.append("--release")
        cmd.extend(["geometry::r104_uv_range_","--","--nocapture","--test-threads=1"])
        r=capture(out,profile,cmd,lane,{0})
        q=guard["validate"](r.stdout.decode(),r.stderr.decode(),r.returncode)
        need(q["tests"]==q["passes"]==4 and q["legacyTests"]==1 and q["newTests"]==3,"actual exact native profile")
        dump(out/f"{profile}.receipt.json",q);receipts[profile]=q
    need(not git(lane,"status","--porcelain","--untracked-files=no"),"exact native lane unchanged")
    dump(out/"receipt.json",{"schema":"r104-current-sdk-native-v1","origin":origin,"profiles":receipts,
                             "actualTestsPerProfile":4,"noWebBuild":True,"noOldReplay":True})
    manifest(out)

if __name__=="__main__":main()
