#!/usr/bin/env python3
"""Mandatory corrected native observer, actual artifact and complete current/prior joins."""
import argparse,hashlib,json
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise RuntimeError(m)
p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("observer");p.add_argument("upload");p.add_argument("artifact")
a=p.parse_args();need(a.observer==a.upload=="success" and a.artifact.isdecimal() and int(a.artifact)>0,"mandatory successful corrected observer and actual artifact upload")
d=a.directory;files={v.relative_to(d).as_posix():v for v in d.rglob("*") if v.is_file()}
need(all(not v.is_symlink() for v in files.values()),"regular owner evidence")
need("manifest.json" in files and "summary.json" in files and "prior-replay.json" in files,"mandatory actual corrected and prior proof receipts")
manifest=json.loads(files.pop("manifest.json").read_bytes());need(set(manifest)==set(files) and len(files)==161,"exact complete corrected manifest inventory")
for k,v in files.items():
    b=v.read_bytes();need(manifest[k]=={"bytes":len(b),"sha256":H(b)},"actual owner member "+k)
s=json.loads(files["summary.json"].read_bytes());prior=json.loads(files["prior-replay.json"].read_bytes())
need(s["status"]=="no_gap_observed" and all(s[k] is True for k in ("priorOriginalActualExact","official13FullPixelsExact","priorLegacyDomainAndEncodedCapExact","priorHealthyFullFrameDepthGlbExact","targetFullFrameDepthGlbMatchesHealthy","retainedAllR72R79RawRowsExact","profileExactRawAndRows","optionalCorpusNotRun")),"exact complete corrected native proof")
need(prior["status"]=="PASS" and prior["nativeMembers"]==161 and prior["officialMembers"]==8 and prior["nativeArtifact"]=="18049059416" and prior["officialArtifact"]=="18050106489" and prior["run"]=="52294348168" and prior["allPriorRawMembersLiteralExact"] is True and prior["allOriginalNativeReceiptsIndependentlyReplayed"] is True and prior["officialPositiveRowsIndependentlyReplayed"]==13,"exact actual original old proof replay")
need(set(s["profiles"])=={"debug","release"},"exact both native profiles")
for v in s["profiles"].values():
    need(v=={"ownPass":5,"ownFail":0,"validMissing":0,"contentMissing":0,"facadeMissing":False,"retainedR72Pass":6,"retainedR72Rows":47,"retainedR79Pass":4,"retainedR79Rows":40,"retainedR79Raw":47,"retainedNamedExtensions":["hdr_decoder_handles_flat_and_rle_and_rejects_malformed","ktx2_decoder_rejects_bad_magic_and_truncated_container","tga_decoder_handles_uncompressed_rle_and_reports_short_payload"]},"exact corrected all native counts")
print("R86 selected TGA mandatory corrected native actual original joined",a.artifact,len(files),"manifested members")
