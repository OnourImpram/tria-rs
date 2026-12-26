#!/usr/bin/env python3
"""Verify the exact corrected R72 native and official-reference transition."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

OLD_PINS={
 "native":"7d7b674c51e6685e726d929e4f77a174d41cf8561aa2c43f7f47f50a5ba5a069",
 "retained":"dbcc0fe8bafa1f94a03ac81d559185a7f1c1fc340475cd623d5714cb8594d001",
 "reference":"86aca9d89797af106eba7d87a5a549ca53a1691dc8d5d0698e107260ae3bc8a9",
 "reference-source":"b9d7790ee242e5a69d331981e823df4611d7ad43651531ad9ef106c0897319a0",
}
OLD_MARKER="607f424efaa20d456dc2e3a8ff4f1838b9edf89397835af028c07b824d379cdd"
NEW_MARKER="0be3b3c890498293e5aafef0633a34842e1cfb9bd51a175ae274816124ed43e0"

def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def marker_sha(rows):
    return sha("\n".join(sorted(row for group in rows.values() for row in group)).encode())
def load_guard(path):
    spec=importlib.util.spec_from_file_location("r72_tga_guard",path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def compare_transition(old,new,old_ret,new_ret,old_ref,new_ref,old_src,new_src,oracle,guard):
    need(old["classification"]=="guarded_actual_r72_indexed_tga_old" and
         (old["actualPass"],old["actualFail"],old["markers"])==(6,6,94),"exact old admitted aggregate")
    need(new["classification"]=="guarded_actual_r72_indexed_tga_corrected" and
         (new["actualPass"],new["actualFail"],new["markers"])==(12,0,94),"exact corrected actual aggregate")
    need(old["oracleSha256"]==new["oracleSha256"],"same independent wire oracle")
    profiles={}
    for profile in ("debug","release"):
        a,b=old["profiles"][profile],new["profiles"][profile]
        want_old=guard.expectation(oracle,"old");want_new=guard.expectation(oracle,"corrected")
        need(a["rows"]==want_old and b["rows"]==want_new,"exact independently expected old/corrected marker rows")
        need(a["markerDigest"]==marker_sha(want_old)==OLD_MARKER and b["markerDigest"]==marker_sha(want_new)==NEW_MARKER,
             "exact observed and expected marker digests")
        need((a["pass"],a["fail"],a["markers"],a["validIndexedGap"],a["typedBoundsNotYetSelected"],a["mtlDecodeGap"])==(3,3,47,8,12,1)
             and (b["pass"],b["fail"],b["markers"],b["validIndexedGap"],b["typedBoundsNotYetSelected"],b["mtlDecodeGap"])==(6,0,47,0,0,0),
             "exact scoped old/new measured results")
        delta={t:sum(x!=y for x,y in zip(a["rows"][t],b["rows"][t])) for t in guard.TESTS}
        need(delta=={guard.TESTS[0]:0,guard.TESTS[1]:0,guard.TESTS[2]:8,guard.TESTS[3]:12,guard.TESTS[4]:4,guard.TESTS[5]:1},
             "only 25 expected changed rows")
        # All wire markers are identical across both actual runs. Error/value
        # differences are exactly the selected old unsupported→new contract.
        for t in guard.TESTS:
            for x,y in zip(a["rows"][t],b["rows"][t]):
                fx=dict(pair.split("=",1) for pair in x.split()[1:])
                fy=dict(pair.split("=",1) for pair in y.split()[1:])
                need(fx["case"]==fy["case"] and fx["wire"]==fy["wire"],"original wire occurrence unchanged")
        profiles[profile]={"oldMarkerSha256":OLD_MARKER,"correctedMarkerSha256":NEW_MARKER,
                           "unchangedRows":22,"changedRows":25,"perTestChanged":delta}
    need(old["profiles"]["debug"]["rows"]==old["profiles"]["release"]["rows"]
         and new["profiles"]["debug"]["rows"]==new["profiles"]["release"]["rows"],"both profiles exact")
    for report in (old_ret,new_ret):
        need(report["classification"]=="actual_retained_v1_tga" and report["actualPass"]==2,"actual prior focused tests")
    for p in ("debug","release"):
        a,b=old_ret["profiles"][p],new_ret["profiles"][p]
        need(a["test"]==b["test"]=="tga_decoder_handles_uncompressed_rle_and_reports_short_payload"
             and a["pass"]==b["pass"]==1 and a["raw"]["exit"]==b["raw"]["exit"],"exact prior test/exit; no raw timing equality claim")
    for report in (old_src,new_src):
        need(report["classification"]=="exact_official_three_r188_loader_members"
             and report["mode"] in ("extracted-five-members","verified-existing"),"actual official archive extraction")
    need({k:v for k,v in old_src.items() if k!="mode"}=={k:v for k,v in new_src.items() if k!="mode"},"same official tar and five member bytes")
    # The actual reference run is bound to each distinct native receipt, but
    # all loader outputs, complete RGBA bytes and metadata must remain exact.
    need({k:v for k,v in old_ref.items() if k!="nativeReceiptSha256"}==
         {k:v for k,v in new_ref.items() if k!="nativeReceiptSha256"},"every valid official reference row retained")
    need(old_ref["classification"]=="actual_official_three_r188_tga_valid_decode_reference"
         and old_ref["revision"]=="188" and old_ref["validCases"]==19 and old_ref["selectedIndexedCases"]==8,"official exact scoped result")
    return {"classification":"actual_exact_r72_indexed_tga_transition","profiles":profiles,
            "unchangedRows":44,"changedRows":50,"correctedPass":12,"retainedPriorPass":2,
            "validIndexedRepairs":16,"typedContentBoundsSelected":24,"priorRejectedHeaderReasonChanges":8,
            "mtlDecodeRepairs":2,"officialValidReferenceRowsRetained":19,"scope":"8-bit indexed raw/RLE TGA, 24-bit BGR palette, ordinary native decode"}

def main():
    p=argparse.ArgumentParser();p.add_argument("--helper",type=Path,required=True);p.add_argument("--log-dir",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    names=("native","retained","reference","reference-source")
    old={k:(a.helper/f"old-{k}.json").read_bytes() for k in names}
    new={k:(a.log_dir/f"{k}.json").read_bytes() for k in names}
    need({k:sha(v) for k,v in old.items()}==OLD_PINS,"immutable actual original old receipts")
    o={k:json.loads(v) for k,v in old.items()};n={k:json.loads(v) for k,v in new.items()}
    for raw,parsed in ((old,o),(new,n)):
        need(parsed["reference"]["nativeReceiptSha256"]==sha(raw["native"]),"reference binds its exact native receipt")
    oracle=(a.helper/"wire-oracle.json").read_bytes()
    need(o["native"]["oracleSha256"]==n["native"]["oracleSha256"]==sha(oracle),"exact independent wire oracle")
    result=compare_transition(o["native"],n["native"],o["retained"],n["retained"],o["reference"],n["reference"],
                              o["reference-source"],n["reference-source"],json.loads(oracle),load_guard(a.helper/"verify-r72-indexed-tga.py"))
    result["actualReceiptSha256"]={"old":{k:sha(v) for k,v in old.items()},"corrected":{k:sha(v) for k,v in new.items()}}
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
