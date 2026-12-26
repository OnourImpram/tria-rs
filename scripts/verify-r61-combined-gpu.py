#!/usr/bin/env python3
"""Join retained R58-R60 and actual corrected R61 GPU proof without rendering."""
import argparse,hashlib,json
from pathlib import Path
REGULAR={"passed":90,"ignored":140,"testBinaries":59}
OLD={"r55":72,"r56":61,"r57":87,"r58-hdr":240,"r58-ssr":108,"hiz":32}
EXITS58="fetch gpu-fmt gpu-clippy regular-gpu r55 r56 r57 r58-hdr r58-hdr-guard r58-hdr-fallback r58-ssr r58-ssr-guard private-r55 private-r56 private-r57 private-r58 hiz hiz-guard temporal wave-b3 joined".split()
EXITS59="r59-custom r59-custom-guard r23-identity r28-stage four-state preset-cache".split()
EXITS60="r60-custom r60-custom-guard r60-old-new-parity joined".split()
EXITS61="skin-cpu skin-cpu-guard skin-gpu skin-gpu-guard skin-parity r41-skin r41-skin-guard r42-tangent r42-tangent-guard hdr hdr-guard hdr-parity".split()
def need(v,why):
    if not v:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def obj(p):return json.loads(p.read_bytes())
def exit_set(root,names,optional=False):
    actual={p.name for p in root.glob("*.exit")};expected={n+".exit" for n in names}
    if optional and "joined.exit" in actual:expected.add("joined.exit")
    need(actual==expected,"exact actual exit inventory "+root.name)
    for name in actual:need((root/name).read_text().strip()=="0","actual successful exit "+name)
def raw(root,inventory,count,exts,hash_only=False):
    fs=list(root.iterdir())
    need(len(fs)==len(inventory)==count and {f.name for f in fs}==set(inventory),"exact raw inventory "+root.name)
    for f in fs:
        need(f.is_file() and not f.is_symlink() and f.suffix in exts,"exact regular raw file "+f.name)
        b=f.read_bytes();expected=sha(b) if hash_only else {"bytes":len(b),"sha256":sha(b)}
        need(inventory[f.name]==expected,"exact actual raw bytes "+f.name)
    return sha(json.dumps(inventory,sort_keys=True,separators=(",",":")).encode())
def main():
    a=argparse.ArgumentParser();a.add_argument("--root",required=True,type=Path);a.add_argument("--out",required=True,type=Path);a=a.parse_args()
    try:
        r60=a.root/"r60-retained";old=r60/"r59-retained/r58-retained";r59=r60/"r59-retained/r59-custom";custom=r60/"r60-custom";d=a.root/"r61-current"
        exit_set(old,EXITS58);exit_set(r59,EXITS59);exit_set(custom,EXITS60);exit_set(d,EXITS61,True)
        need((r60/"terminal.txt").read_bytes()==b"R60_COMBINED_GPU_ALL_PASS\n" and (d/"terminal.txt").read_bytes()==b"R61_GPU_FAILURES 0\n","retained and current terminal")
        prior=obj(r60/"combined-verified.json")
        need(prior["verified"] and prior["regularGpu"]==REGULAR and prior["retainedOldRawFiles"]==OLD and prior["r59RetainedRaw"]==356 and prior["r60Raw"]["rgba"]==264 and prior["r60Raw"]["diagnostics"]==80 and prior["allActualRawFiles"]==1300 and prior["selectedActualExitsBeforeJoin"]==30,"all prior actual scopes and counts")
        report={};digests={}
        for scope,c,rgb,depth in (("cpu",22,72,72),("gpu",66,216,0)):
            rec=d/f"skin-{scope}-verified.json";r=obj(rec)
            need(r["verified"] is True and r["scope"]==scope and r["expected"]=="green" and r["exit"]==0 and len(r["rows"])==c and r["rgba"]==rgb and r["depth"]==depth,"current exact skin actual green "+scope)
            targets=[x for x in r["rows"] if x["contrast"]>0]
            need(len(targets)==6*(1 if scope=="cpu" else 3) and all((x["coverage"],x["desiredDiffering"],x["legacyDiffering"],x["contrast"])==(256,0,256,256) for x in targets),"current exact reflected normal witness rows "+scope)
            need(all(x["desiredDiffering"]==0 for x in r["rows"]),"all exact positive and corrected rows "+scope)
            inventory=r["raw"];need(sum(n.endswith(".rgba") for n in inventory)==rgb and sum(n.endswith(".f32le") for n in inventory)==depth,"current actual skin RGBA/depth counts")
            digests["skin-"+scope]=raw(d/f"skin-{scope}-raw",inventory,rgb+depth,{".rgba",".f32le"})
            report[scope]={"rows":c,"targets":len(targets),"controls":c-len(targets),"rgba":rgb,"depth":depth,"receiptSha256":sha(rec.read_bytes())}
        skin=obj(d/"skin-parity.json")
        need(skin["verified"] is True and skin["changedTargetLiveRepeatRgba"]==48 and skin["unchangedRaw"]==312,"all complete actual skin product/control parity")
        for scope,h,c,n in (("cpu","578bec552a6329890317b166aaf872a3397cd6becbef1acdab5f0ae0c0e265ab",12,144),("gpu","057e3f6e3fcf8aeec50e06f1b84ccbf331cf97f7f14a225406e3ece8553ee359",36,216)):
            r=skin[scope];need(r["verified"] and r["oldReceiptSha256"]==h and r["newReceiptSha256"]==report[scope]["receiptSha256"] and (r["changedTargetLiveRepeatRgba"],r["unchangedRaw"],r["totalRaw"])==(c,n-c,n),"exact per-mode old/new skin parity "+scope)
        # Older independent normal and tangent actual gates stay intact.
        r41=obj(d/"r41-skin-verified.json");r42=obj(d/"r42-tangent-verified.json")
        need(r41["status"]==r42["status"]=="confirmed_no_gap" and r41["cargo_exit"]==r42["cargo_exit"]==0 and r41["mode"]==r42["mode"]=="GPU","retained exact old actual shader controls")
        need((r41["witnesses"],r41["controls"],r41["differing"])==(12,54,0) and (r42["witnesses"],r42["controls"],r42["compat"],r42["differing"])==(48,114,6,0),"retained R41 and R42 complete actual marker inventory")
        hrec=d/"hdr-verified.json";hdr=obj(hrec)
        need(hdr["schema"]=="tria-r61-native-offaxis-hdr-subviews-independent-v1" and hdr["backend"]=="gpu" and hdr["phase"]=="corrected" and hdr["exit"]==0 and hdr["classification"]=="confirmed_offaxis_profile_applied" and hdr["raw_count"]==194 and set(hdr["modes"])=={"full1","full4"},"actual new off-axis HDR admission")
        need(all(x=={"desired":20,"controls":16,"gaps":0,"rgba_files":97,"depth_files":0} for x in hdr["modes"].values()),"all actual HDR full crop controls")
        digests["hdr"]=raw(d/"hdr-raw",hdr["raw_sha256"],194,{".rgba"},True)
        hp=obj(d/"hdr-parity.json")
        need(hp["schema"]=="tria-r61-hdr-retained-corrected-exact-v1" and hp["verified"] is True and hp["backend"]=="gpu" and hp["raw_count"]==194 and hp["changed_rgba_count"]==0 and hp["unchanged_rgba_count"]==194 and hp["sameReportedAdapter"] is True and not hp["changed"] and hp["accepted_paired_archive_sha256"]=="a405d9bf15813d229c73a0a961db7b69bc4ac0b1b749473f9fb0369b560bad0f" and hp["accepted_corrected_map_sha256"]=="3ca84e428224a5fb0a6cae81dc50bd641b28ea7297aede8a4a07b54c2643e826" and hp["current_guard_sha256"]==sha(hrec.read_bytes()),"strict actual retained accepted paired corrected HDR raw digest inventory")
        r={"verified":True,"regularGpu":REGULAR,"retainedRawFiles":1300,"currentSkinRaw":360,"currentHdrRaw":194,"allActualRawFiles":1854,"selectedActualExitsBeforeJoin":43,
           "skin":report,"skinOldNewParity":skin,"hdrRetainedParity":hp,"currentRawInventorySha256":digests,
           "retainedR41":{"witnesses":12,"controls":54},"retainedR42":{"witnesses":48,"controls":114,"compat":6},
           "receiptSha256":{"r60":sha((r60/"combined-verified.json").read_bytes()),"r41":sha((d/"r41-skin-verified.json").read_bytes()),"r42":sha((d/"r42-tangent-verified.json").read_bytes()),"hdr":sha(hrec.read_bytes())},
           "scope":"Current actual native software Vulkan retained and corrected scoped pixels/diagnostics, no physical GPU/browser/timing or arbitrary scene guarantee"}
    except Exception as e:r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r["verified"] else 1)
if __name__=="__main__":main()
