#!/usr/bin/env python3
"""Verify strictly paired actual R62 native Froxel old/new raws and archived cross-host failure."""
import argparse,hashlib,json,pathlib
H=lambda b:hashlib.sha256(b).hexdigest()
MAP_SHA="5d061ff6993a6bd68096fb85ce950d00bf45eda6e6a12b7c6c8a9b156b959f95"
DIRECTION=("dir-plus-center","dir-plus-xshift","dir-plus-repeat","dir-minus-center","dir-minus-xshift")
TARGETS={f"mode{m}-{n}.rgba" for m in (0,1) for n in (*DIRECTION,"white-yshift")}
def need(v,msg):
    if not v:raise ValueError(msg)
def read_raw(p):
    files=list(p.iterdir())
    need(len(files)==85 and all(f.is_file() and not f.is_symlink() and f.suffix==".rgba" for f in files),"exact complete 85 actual raw paths")
    raw={f.name:f.read_bytes() for f in files}
    need(all(len(v)==65536 and all(c==255 for c in v[3::4]) for v in raw.values()),"all complete opaque 128x128 actual RGBA")
    return raw
def inventory(raw):return {n:{"bytes":len(v),"sha256":H(v)} for n,v in raw.items()}
def paired(oldr,newr,old,new):
    oldmap,newmap=inventory(old),inventory(new)
    need(len(oldmap)==85 and set(oldmap)==set(newmap) and oldmap==oldr["raw"] and newmap==newr["raw"],"all actual raw SHA receipt inventory")
    for r,phase,code,red in ((oldr,"red",101,6),(newr,"green",0,0)):
        need(r["verified"] and r["classification"]==phase and r["actualExit"]==code and r["redTargets"]==red and r["rawFiles"]==85,"exact independently guarded "+phase+" actual")
        need([r["modes"][str(i)]["rows"] for i in (0,1,2)]==[27,27,31],"exact actual three mode rows")
        for m in (0,1):
            mode=r["modes"][str(m)]
            need(mode["classification"]=="guarded_"+phase and len(mode["targets"])==3 and all(t["old"] is (phase=="red") and t["completeSameWorldExact"] is (phase=="green") for t in mode["targets"]),"all six actual expected primary targets")
        need(r["modes"]["2"]["classification"]=="healthy_downlevel" and r["modes"]["2"]["fallbackDifferingPixels"]>0,"actual forced-downlevel nonvacuous fallback")
    need(oldr["actualAdapters"]==newr["actualAdapters"] and len(oldr["actualAdapters"])==3 and all("device_type: Cpu" in a and "backend: Vulkan" in a and "llvmpipe" in a for a in oldr["actualAdapters"]),"same actual genuine native software adapters")
    changed={n for n in old if old[n]!=new[n]}
    need(changed==TARGETS,"strict same-runner exact 12/73 raw, missing="+str(sorted(TARGETS-changed))+" unexpected="+str(sorted(changed-TARGETS)))
    for m in (0,1):
        k=lambda n:f"mode{m}-{n}.rgba"
        need(all(new[k(n)]==new[k(DIRECTION[0])] for n in DIRECTION),"same-runner complete direction pair/repeat")
        need(new[k("white-yshift")]==new[k("white-center")]==old[k("white-center")],"same-runner complete height pair and old healthy reference")
    return {"sameRunnerPairVerified":True,"sameRunnerChanged":sorted(changed),"sameRunnerChangedRgba":12,"sameRunnerUnchangedRgba":73,"rawCountPerArm":85,"actualAdapters":oldr["actualAdapters"],"oldRaw":oldmap,"newRaw":newmap}
def cross(result,history,old,new):
    need(history["schema"]=="tria-r62-actual-cross-host-froxel-pair-map-v1" and history["oldOriginal"]["sha256"]=="ae7c63b2fc5cc2db4e7d881487a3ea84d90acd611a4b920113349e0bd6639797" and history["newOriginal"]["sha256"]=="80d67f494a3b48c65f46c3e213c5a96fc71985ee0f1cde882649b651676ccf51","exact prior original provenance")
    prior_old,prior_new=history["oldRaw"],history["newRaw"]
    need(set(prior_old)==set(prior_new)==set(old)==set(new) and set(history["expectedChanged"])==TARGETS,"exact prior complete85 source raw inventory")
    changed={n for n in prior_old if prior_old[n]!=prior_new[n]}
    U=set(history["unexpectedChanged"])
    need(changed==TARGETS|U and len(U)==11,"exact historical failed parity 12 intended+11 extras")
    need(result["actualAdapters"]==history["actualAdapters"],"same reported actual adapters across original and paired evidence")
    now_old,now_new=result["oldRaw"],result["newRaw"]
    cross_new={n for n in new if now_new[n]!=prior_new[n]}
    cross_old={n for n in old if now_old[n]!=prior_old[n]}
    diagnostics={"newPairedVsOriginalCombinedChanged":sorted(cross_new),"oldPairedVsHistoricalOldChanged":sorted(cross_old),"oldPairedVsHistoricalOldControlChanged":sorted(cross_old-TARGETS),"oldTargetCrossChanges":sorted(cross_old&TARGETS)}
    result.update(diagnostics)
    need(not cross_new,"every paired corrected buffer must exactly reproduce original combined corrected; got "+str(sorted(cross_new)))
    need(cross_old-TARGETS==U,"exact historical unmodified control drift reproduces in paired old source")
    checked=set();pixel_total=0;groups={}
    for group,g in history["unexpectedCoordinateGroups"].items():
        members=g["members"];delta=g["coordinates"]
        need(len(delta)=={"perspective":206,"scaled":488,"fallback":134}[group],"exact historical delta size")
        for n in members:
            need(n in U and n not in checked and old[n]==new[n] and now_old[n]==prior_new[n],"paired unchanged control equals original corrected; strict prior control "+n)
            reconstructed=bytearray(old[n]);seen=set()
            for x,y,c,d,prior,after in delta:
                need(0<=x<128 and 0<=y<128 and c==0 and abs(d)==1 and 0<=prior<=255 and 0<=after<=255 and after-prior==d,"exact historical one-code red delta")
                i=(y*128+x)*4+c
                need(i not in seen and reconstructed[i]==after,"exact paired old coordinate/channel/value reproduces original current")
                seen.add(i);reconstructed[i]=prior
            # Reversing precisely the historical changed coordinates reproduces
            # the immutable old full raw digest. No extra changes can be hidden.
            need({"bytes":len(reconstructed),"sha256":H(reconstructed)}==prior_old[n],"exact complete reconstructed historical old bytes "+n)
            checked.add(n);pixel_total+=len(delta)
        groups[group]={"members":members,"coordinatesPerBuffer":len(delta),"deltaCoordinateSha256":H(json.dumps(delta,separators=(',',':')).encode())}
    need(checked==U and pixel_total==3178,"all exact historical extra control buffers and coordinate/value changes")
    result.update({"crossOriginalExact":True,"newPairedVsOriginalCombinedExactRgba":85,"oldHistoricalControlDriftReproducedRgba":11,"oldCrossControlCoordinateChangesIncludingRepeats":3178,"coordinateGroups":groups})
def main():
    p=argparse.ArgumentParser()
    for n in ("old","new","map","out"):p.add_argument("--"+n,type=pathlib.Path,required=True)
    a=p.parse_args();r={"verified":False,"sameRunnerPairVerified":False,"crossOriginalExact":False}
    try:
        ref=a.map.read_bytes();need(H(ref)==MAP_SHA,"exact prior original cross-host map")
        for d,expected in ((a.old,"101"),(a.new,"0")):
            need((d/"pure.exit").read_text().strip()=="0" and (d/"actual.exit").read_text().strip()==expected and (d/"guard.exit").read_text().strip()=="0","actual pure/native/primary exit contract")
        ob=(a.old/"verified.json").read_bytes();nb=(a.new/"verified.json").read_bytes()
        old,new=read_raw(a.old/"raw"),read_raw(a.new/"raw")
        r.update(paired(json.loads(ob),json.loads(nb),old,new));r.update({"oldGuardSha256":H(ob),"newGuardSha256":H(nb),"originalCrossMapSha256":H(ref)})
        cross(r,json.loads(ref),old,new)
        r.update({"verified":True,"scope":"Strict same-runner actual native old-red/new-green exact 12 changed/73 unchanged; all 11 historical extra control drifts reproduced on unchanged old source, all85 paired corrected match original current. No tolerance waiver, no driver cause, browser or timing claim."})
    except Exception as e:r["error"]=str(e)
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k not in ("oldRaw","newRaw","actualAdapters")},sort_keys=True))
    raise SystemExit(0 if r["verified"] else 1)
if __name__=="__main__":main()
