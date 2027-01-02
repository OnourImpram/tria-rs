#!/usr/bin/env python3
"""Supplemental exact retained healthy pair, never substitutes for frozen NEW guard."""
import hashlib,json,pathlib,sys
p,tap,d=map(pathlib.Path,sys.argv[1:]);pin=json.loads(p.read_bytes());assert pin["oldOriginalZipSha256"]=="6cb6d0273321f94118ffa39e9e9783dee71d46b41a96370926956c8e2f1f9d34"
h=lambda b:hashlib.sha256(b).hexdigest()
rows=[json.loads(x.split("R112_PNG_REQUEST ",1)[1]) for x in tap.read_text().splitlines() if x.startswith("# R112_PNG_REQUEST ")]
assert len(rows)==8 and rows[3:]==pin["healthySourceRows"] and len(pin["healthySourceRows"])==5
r=json.loads((d/"receipt.json").read_bytes());assert r["phase"]=="new" and r["stale"] is None and r["replacement"]["state"]["encodes"]==0 and r["final"]["state"]["encodes"]==1
for n,v in pin["raw"].items():
 b=(d/n).read_bytes();assert v=={"bytes":len(b),"sha256":h(b)},n
assert set(pin["raw"])=={"initial.rgba","replacement.rgba","healthy-frame.rgba","healthy.png"}
print(json.dumps({"schema":"tria-r112-png-paired-healthy-v1","oldOriginalZipSha256":pin["oldOriginalZipSha256"],"healthySourceRows":5,"exactRawFiles":pin["raw"],"newReceiptSha256":h((d/"receipt.json").read_bytes()),"scope":"exact retained actual OLD healthy rows and pixels; independent frozen browser guard still required"},sort_keys=True,indent=2))
