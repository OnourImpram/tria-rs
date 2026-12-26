#!/usr/bin/env python3
"""Require exactly the measured old-to-corrected R71 delta, no unrelated marker change."""
import argparse
import hashlib
import json
from pathlib import Path

OLD_ORIENTATION = "79bed1d60b075188cb2f1fa36568edba22c91c0c41ab6c8b452513fa98500301"
OLD_RETAINED = "08ebf8d4a349f2687e1fa81c724e717dae8fe289dd99ccb1f3856a76e7a37d53"
VALID_TEST = "r71_desired_ktx2_explicit_logical_orientation"
DOMAIN_TEST = "r71_desired_ktx2_invalid_explicit_orientation"
ADMITTED = ["invalid_symbol", "duplicate"]
PROFILES = ("debug", "release")

def need(ok, why):
    if not ok:
        raise ValueError(why)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def marker_sha(rows):
    return digest("\n".join(sorted(row for subset in rows.values() for row in subset)).encode())

def fields(row):
    pieces = row.split()
    pairs = [item.split("=", 1) for item in pieces[1:]]
    need(all(len(pair)==2 for pair in pairs) and len(dict(pairs))==len(pairs), "exact marker grammar")
    return pieces[0], dict(pairs)

def replace_expected(rows):
    desired = {}
    unchanged = 0
    changed = 0
    for test, group in rows.items():
        result = []
        for row in group:
            marker, d = fields(row)
            copy = dict(d)
            if test == VALID_TEST:
                need(marker == "R71_KTX_ORIENTATION_TARGET"
                     and d["old"]=="true" and d["selected"]=="false" and d["rgba"]==d["physical"]
                     and d["physical"]!=d["canonical"], "measured old target")
                copy.update(old="false", selected="true", rgba=d["canonical"])
            elif test == DOMAIN_TEST and d["case"] in ADMITTED:
                need(marker=="R71_KTX_ORIENTATION_DOMAIN" and d["old_admitted"]=="true"
                     and d["rejected"]=="false", "measured old invalid admission")
                copy.update(old_admitted="false", rejected="true")
            else:
                if test == DOMAIN_TEST:
                    need(d["old_admitted"]=="false" and d["rejected"]=="true", "old rejection retained")
            candidate = " ".join([marker]+[f"{key}={val}" for key,val in copy.items()])
            unchanged += int(row==candidate)
            changed += int(row!=candidate)
            result.append(candidate)
        desired[test]=result
    need((unchanged,changed)==(12,5), "exact per-profile change/retention counts")
    return desired, unchanged, changed

def verify(old, new, retained_old, retained_new):
    need(old["classification"]=="guarded_actual_old_orientation_gap" and old["actualPass"]==4
         and old["actualFail"]==4 and old["markers"]==34, "exact admitted old aggregate")
    need(new["classification"]=="guarded_actual_corrected_orientation_green" and new["actualPass"]==8
         and new["actualFail"]==0 and new["markers"]==34, "exact actual corrected aggregate")
    need(old["oracleSha256"]==new["oracleSha256"], "identical wire oracle")
    reports={}
    for p in PROFILES:
        a,b=old["profiles"][p],new["profiles"][p]
        need(a["domainAdmitted"]==ADMITTED and a["targetUnnormalized"]==3 and a["pass"]==2 and a["fail"]==2,
             "measured old exact fields")
        need(not b["domainAdmitted"] and b["targetUnnormalized"]==0 and b["pass"]==4 and b["fail"]==0,
             "actual corrected exact fields")
        expected, keep, changed=replace_expected(a["rows"])
        need(b["rows"]==expected and b["markerDigest"]==marker_sha(expected)
             and a["markerDigest"]==marker_sha(a["rows"]), "every row equal to independently projected old")
        reports[p]={"oldMarkerSha256":a["markerDigest"],"correctedMarkerSha256":b["markerDigest"],
                    "unchangedRows":keep,"changedRows":changed,"validOrderRepairs":3,
                    "newMalformedRejections":ADMITTED,"retainedMalformedRejections":3}
    need(old["profiles"]["debug"]["rows"]==old["profiles"]["release"]["rows"]
         and new["profiles"]["debug"]["rows"]==new["profiles"]["release"]["rows"], "profile exact")
    for ret in (retained_old,retained_new):
        need(ret["classification"]=="actual_retained_ktx2_bounds_and_default_feature_off"
             and ret["retainedPass"]==14 and ret["featureOffTests"]==0, "retained actual scope")
    for label,a in retained_old["profiles"].items():
        b=retained_new["profiles"][label]
        need(a["test_names"]==b["test_names"] and a["result"]==b["result"]
             and a["raw"]["exit"]==b["raw"]["exit"], "retained exact tests/exits; no timestamp equality claim")
    return {"classification":"actual_exact_r71_ktx2_transition","profiles":reports,
            "unchangedRows":24,"changedRows":10,"correctedPass":8,"retainedPass":14,"defaultFeatureOff":0,
            "scope":"non-supercompressed non-array 2D RGBA8 decoded level-zero orientation"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--helper",type=Path,required=True)
    p.add_argument("--log-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    ori=(a.helper/"old-orientation-receipt.json").read_bytes()
    ret=(a.helper/"old-retained-receipt.json").read_bytes()
    need(digest(ori)==OLD_ORIENTATION and digest(ret)==OLD_RETAINED,"immutable old actual receipts")
    new=(a.log_dir/"receipt.json").read_bytes()
    new_ret=(a.log_dir/"retained.json").read_bytes()
    result=verify(json.loads(ori),json.loads(new),json.loads(ret),json.loads(new_ret))
    result["actualReceiptSha256"]={"oldOrientation":digest(ori),"oldRetained":digest(ret),
                                   "correctedOrientation":digest(new),"correctedRetained":digest(new_ret)}
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":
    main()
