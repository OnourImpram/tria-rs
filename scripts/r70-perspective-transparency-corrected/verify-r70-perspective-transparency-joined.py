#!/usr/bin/env python3
"""Join immutable historical raw map and actual retained/desired/R40 results."""
import argparse, hashlib, json, pathlib
P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise AssertionError(m)
def canon(v):return sha(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
p=argparse.ArgumentParser();p.add_argument("--root",type=P,required=True);p.add_argument("--old-map",type=P,required=True);p.add_argument("--out",type=P,required=True);a=p.parse_args()
root=a.root;ob=a.old_map.read_bytes();old=json.loads(ob)
need(old["classification"]=="guarded_old_missing_explicit_perspective_transparency_depth","exact admitted prior class")
need(old["source"]["commit"]=="83f50fac3d87320e7d33f4b38a6668b9a54afab0" and old["source"]["tree"]=="e040e9f7cfc4d60a2d04212b218f2bb2054ac347","exact historical source")
need(old["provider"]=={"artifact":17917163571,"bytes":539500,"sha256":"10509af1b31254e14541bebae7719a0535bbd74afc46752cfb2d33d92bc4ee56","run":51962656136,"job":160659219669},"exact sole old original")
need(old["actual_receipts"]=={"debug":"35c55fc665e3d02ae5f65dee1e2116ff16ec9d897cddc4d1c6ebfd27768569f3","release":"98812740db2056e85cc3388ab8d7a43b6de8091dd1bcb28f53edfe8aa86961c8"},"exact independently admitted prior receipts")
need(len(old["raw"])==882 and old["raw_canonical_sha256"]==canon(old["raw"])=="a9f5106c2b23885ac7f28a462657d41320ca3631ab8edeb37d0520ba660a825a","exact historic both-profile full raw bank")
results={};maps={}
for profile in ("debug","release"):
    D=root/profile
    report={}
    for phase,classification,changes,retained in (("retained","actual_retained_default_perspective_transparency_exact",0,882),("corrected","actual_explicit_perspective_transparency_depth_corrected_exact",94,788)):
        E=D/phase
        for stem in ("cpu","gpu","guard"):need((E/(stem+".exit")).read_bytes()==b"0\n","actual normal exits "+profile+"/"+phase+"/"+stem)
        bb=(E/"receipt.json").read_bytes();rec=json.loads(bb)
        need(rec["classification"]==classification and rec["phase"]==phase,"exact phase classification")
        need(rec["old_new"]=={"old_receipt_sha256":sha(ob),"changed":changes,"retained":retained},"exact immutable old raw parity")
        need((rec["complete_raw"],rec["complete_raw_bytes"])==(882,14450688),"full actual raw inventory")
        actual={f.name:{"bytes":len(f.read_bytes()),"sha256":sha(f.read_bytes())} for f in (E/"raw").iterdir()}
        need(actual==rec["raw"] and canon(actual)==rec["raw_canonical_sha256"],"all actual raw independently rehashed")
        need(rec["cpu"]["rows"]==36 and rec["gpu"]["rows"]==90,"exact runtime rows")
        need((rec["cpu"]["unresolved"],rec["gpu"]["unresolved"])==((14,33) if phase=="retained" else (0,0)),"exact intended legacy/corrected gaps")
        maps[(profile,phase)]=actual
        report[phase]={"receipt_sha256":sha(bb),"raw_canonical_sha256":canon(actual),"old_new":rec["old_new"],"raw":len(actual)}
    for mode,w,c in (("cpu",6,16),("gpu",12,42)):
        for stem in (f"r40-{mode}",f"r40-{mode}-guard"):need((D/(stem+".exit")).read_bytes()==b"0\n","actual R40 exit")
        bb=(D/f"r40-{mode}.json").read_bytes();r=json.loads(bb)
        need((r["status"],r["cargo_exit"],r["witnesses"],r["controls"],r["differing"])==("confirmed_no_gap",0,w,c,0),"exact retained R40 actual controls")
        report["r40-"+mode]={"receipt_sha256":sha(bb),"witnesses":w,"controls":c,"old_default_unchanged":True}
    results[profile]=report
need(maps[("debug","retained")]==maps[("release","retained")]==old["raw"],"both actual retained profiles exact original")
need(maps[("debug","corrected")]==maps[("release","corrected")],"whole corrected debug/release exact")
report={"classification":"actual_R70_native_perspective_transparency_opt_in_and_default_retained","source_old_map_sha256":sha(ob),"profiles":results,"complete_current_raw":3528,"complete_current_raw_bytes":57802752,"corrected_intended_changed_per_profile":94,"corrected_retained_per_profile":788,"retained_default_all_exact_per_profile":882,"cross_profile_complete_exact":True,"scope":"Bounded explicit native CPU/GPU view-depth draw-center ordering, ordinary R40 and perspective radial retained. No OIT, Web, cross-device or performance claim."}
a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n");print(report["classification"])
