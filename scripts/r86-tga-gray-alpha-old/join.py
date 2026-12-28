#!/usr/bin/env python3
"""Hard join: actual observer status and exact complete owner evidence inventory."""
import argparse,hashlib,json
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise RuntimeError(m)
p=argparse.ArgumentParser();p.add_argument("mode",choices=("native","official"));p.add_argument("directory",type=Path);p.add_argument("observer");p.add_argument("upload");p.add_argument("artifact")
a=p.parse_args();need(a.observer==a.upload=="success" and a.artifact.isdecimal() and int(a.artifact)>0,"mandatory successful observer and actual artifact upload")
d=a.directory;files={v.relative_to(d).as_posix():v for v in d.rglob("*") if v.is_file()}
need(all(not v.is_symlink() for v in files.values()),"regular owner evidence")
need("manifest.json" in files and "summary.json" in files,"mandatory complete proof receipt")
manifest=json.loads(files.pop("manifest.json").read_bytes());need(set(manifest)==set(files),"exact complete manifest inventory")
for k,v in files.items():
    b=v.read_bytes();need(manifest[k]=={"bytes":len(b),"sha256":H(b)},"actual owner member "+k)
s=json.loads(files["summary.json"].read_bytes())
if a.mode=="native":
    need(s["status"]=="confirmed_guarded_red" and s["actualNativeMissingOnly"] is True and s["profileExactRawAndRows"] is True and s["optionalCorpusNotRun"] is True,"exact observed old failure category")
    need(set(s["profiles"])=={"debug","release"},"exact both native profiles")
    for v in s["profiles"].values():
        need(v=={"ownPass":2,"ownFail":3,"validMissing":13,"contentMissing":17,"facadeMissing":True,"retainedR72Pass":6,"retainedR72Rows":47,"retainedR79Pass":4,"retainedR79Rows":40,"retainedR79Raw":47,"retainedNamedExtensions":["hdr_decoder_handles_flat_and_rle_and_rejects_malformed","ktx2_decoder_rejects_bad_magic_and_truncated_container","tga_decoder_handles_uncompressed_rle_and_reports_short_payload"]},"complete exact native actual old+healthy counts")
else:
    need(s["status"]=="official_positive_reference" and s["actualCases"]==13 and s["result"]["status"]=="PASS" and s["result"]["count"]==13 and s["tar"]=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"actual 13 complete official positive reference rows")
print("R86 selected TGA mandatory",a.mode,"actual original joined",a.artifact,len(files),"manifested members")
