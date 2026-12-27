#!/usr/bin/env python3
"""Replay the exact admitted R81 V2 old actual archive members, not a new old run."""
import argparse,hashlib,json,re
from pathlib import Path
import verify
H=lambda b:hashlib.sha256(b).hexdigest()
def rec(b):return {"bytes":len(b),"sha256":H(b)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--old",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    root=a.old
    expected={"helper-pins.log","official-tar-pin.log","source-before.json","source-after.json","toolchain.log","oracle.actual.json","parser-pure.log","official-modules.log","official.log","official.actual.json","official.exit","guard.log","guard.exit","joined.json","wrapper.exit","SHA256SUMS"}|{f"{p}/{n}.{x}" for p in ("debug","release") for n in ("prior","desired",*verify.RETAINED) for x in ("cmd","log","exit")}
    paths={x.relative_to(root).as_posix():x for x in root.rglob("*") if x.is_file()}
    assert set(paths)==expected and len(paths)==88 and all(not p.is_symlink() for p in paths.values())
    manifest=paths["SHA256SUMS"].read_bytes();assert H(manifest)=="90dfe0b93abdf1eafa4ea0b47e8a72f0d7f95528347ee0c069be69a146b22ab1"
    seen=set()
    for l in manifest.decode().splitlines():
        h,n=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",l).groups();assert n in paths and n not in seen and H(paths[n].read_bytes())==h;seen.add(n)
    assert seen==expected-{"SHA256SUMS"} and len(seen)==87
    for n in ("official.exit","guard.exit","wrapper.exit"):assert paths[n].read_bytes()==b"0\n"
    src=paths["source-before.json"].read_bytes();assert src==paths["source-after.json"].read_bytes() and H(src)=="41a9be389b536837ef7b40e944fa01cc1e132eb4238c15c274f8e32cb6b037b9"
    source=json.loads(src);assert source["head"]==["591544dec5ef0c00e8217c8f23aa8aef2d254480","bcac9cb614e3e101e07f66f4b85f2afd801afd9b","3c6b96eb204e0041b2ae92e89238d4cfae2fe370"]
    oracle=paths["oracle.actual.json"].read_bytes();assert H(oracle)=="141993b78c7edb60f5d16840316acbef97265920e3458a681cd3e2388dc1ba94" and verify.o.oracle()==json.loads(oracle)
    old=verify.joined(root,json.loads(oracle),"old")
    joined=(json.dumps(old,sort_keys=True,indent=2)+"\n").encode();assert joined==paths["joined.json"].read_bytes() and H(joined)=="870619a771c3aa0c5dc39a5457fd0cbe18ebab5bb971b1ec364fd8781dd65e85"
    assert old["official"]["actual"]["sha256"]=="fd1e0df3b3534b806328f021dd9861c947b90049357f7b8ff978b86dca716b3d"
    result={"classification":"immutable_actual_admitted_R81_V2_old_replay","run":52129039508,"job":161191392189,"artifact":17984305280,"archive":{"bytes":48621,"sha256":"f4de48d05362d0a4955338aacc76ac9be91a78f78b67b5df8cf9ae30fc2670dc"},"independent_actual_receipt_sha256":"f08d05e610e9fccc1c2e71c4ec5365d54a33c2db1ddf0d7e00a662a61b1f0fff","historical_V1_failure_receipt_sha256":"b992760b26ed6d64492f40252e5267c53cff96d6968e61a9cc6a6712af558e06","manifest":rec(manifest),"verified_members":88,"joined":rec(joined),"source":source,"old_raw_replay":old}
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
