#!/usr/bin/env python3
"""Require exact accepted R71 KTX2 semantic outputs in R72; no timing equality."""
import argparse
import hashlib
import json
from pathlib import Path
OLD_MARKER="21cdecd90887753c1d3291df1b8bdf555e3e7f626fa82d4c70e86cd9404d0bc9"
PINS={"orientation":"7356c679d6045bc3c59cdbea7312b1a6b0f8908478e238c5676cc893652fe8ff",
      "retained":"c18cd057b406a326e33afc24a597d124c12d1ce3896cbbb301d192c59129f9be"}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
    if not ok:raise ValueError(why)
def main():
    p=argparse.ArgumentParser();p.add_argument("--helper",type=Path,required=True);p.add_argument("--log-dir",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    old={k:(a.helper/f"prior-{k}.json").read_bytes() for k in PINS}
    new={"orientation":(a.log_dir/"receipt.json").read_bytes(),"retained":(a.log_dir/"retained.json").read_bytes()}
    need({k:sha(v) for k,v in old.items()}==PINS,"immutable accepted actual R71 receipts")
    o={k:json.loads(v) for k,v in old.items()};n={k:json.loads(v) for k,v in new.items()}
    for r in (o["orientation"],n["orientation"]):
        need(r["classification"]=="guarded_actual_corrected_orientation_green"
             and (r["actualPass"],r["actualFail"],r["markers"])==(8,0,34),"exact R71 optional orientation scope")
    need(o["orientation"]["oracleSha256"]==n["orientation"]["oracleSha256"],"same R71 independent wire")
    for profile in ("debug","release"):
        x=o["orientation"]["profiles"][profile];y=n["orientation"]["profiles"][profile]
        need(x["rows"]==y["rows"] and x["markerDigest"]==y["markerDigest"]==OLD_MARKER
             and not y["domainAdmitted"] and y["targetUnnormalized"]==0,"all exact R71 actual marker rows retained")
    for r in (o["retained"],n["retained"]):
        need(r["classification"]=="actual_retained_ktx2_bounds_and_default_feature_off"
             and (r["retainedPass"],r["featureOffTests"])==(14,0),"exact R71 feature-on bounds and off controls")
    for label,x in o["retained"]["profiles"].items():
        y=n["retained"]["profiles"][label]
        need(x["test_names"]==y["test_names"] and x["result"]==y["result"] and x["raw"]["exit"]==y["raw"]["exit"],"exact retained R71 names/exit")
    a.out.write_text(json.dumps({"classification":"actual_r71_ktx2_retained_exact_in_r72",
        "orientationPass":8,"boundsPass":14,"featureOffTests":0,"markers":34,"markerDigestEachProfile":OLD_MARKER,
        "oldActualSha256":PINS,"newActualSha256":{k:sha(v) for k,v in new.items()}},sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
