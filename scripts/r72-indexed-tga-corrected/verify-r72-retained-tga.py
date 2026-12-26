#!/usr/bin/env python3
"""Verify actual focused retained prior uncompressed/RLE TGA test both profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import re

NAME="tga_decoder_handles_uncompressed_rle_and_reports_short_payload"
def need(ok,msg):
    if not ok:raise ValueError(msg)
def verify(raw):
    need(raw["exit"]==b"0\n","exact prior success exit")
    std=raw["stdout"].decode()
    err=raw["stderr"].decode()
    need(re.findall(r"(?m)^running (\d+) tests?$",std)==["1"],"one exact focused test")
    need(re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. (ok|FAILED|ignored)$",std)==[(NAME,"ok")],"exact retained test name/result")
    need(re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",std)==[("ok","1","0","0","0","10")],"exact default-feature v1 inventory")
    need(not re.search(r"(?m)^error(?:\[[A-Z0-9]+\])?:",err) and "panicked at" not in std+err,"no other error/panic")
    return {"test":NAME,"pass":1,"raw":{k:{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for k,b in raw.items()}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--log-dir",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    rows={}
    for profile in ("debug","release"):
        rows[profile]=verify({k:(a.log_dir/f"retained-{profile}.{k}").read_bytes() for k in ("stdout","stderr","exit")})
    a.out.write_text(json.dumps({"classification":"actual_retained_v1_tga","actualPass":2,"profiles":rows},sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
