#!/usr/bin/env python3
"""R97 adjacent R96 selective actual scope only. No runtime performed here."""
import argparse, hashlib, json, pathlib, re
PLAN={"bytes":36019,"sha256":"41fe0ffdd7066566f266317090f40663d9ebd29e251133829876aef9452167c2"}
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def pairs(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in()).throw(ValueError("nonfinite JSON")))
def scope(raw):
    need(rec(raw)==PLAN,"exact approved scope bytes")
    p=strict(raw)
    need(p["schema"]=="tria-r97-gpu-r96-selective-retained-static-scope-v1"and p["actualRuntime"]is False and p["oldFixtureChanged"]is False and len(p["source"])==2,"static scope only")
    need(len(p["raw"])==p["rawCount"]==73 and sum(x["bytes"]for x in p["raw"].values())==p["rawBytes"]==1196032,"complete scoped raw")
    need(len(p["oldCommon52"])==52 and len(p["desiredOnly21"])==21 and set(p["oldCommon52"]).isdisjoint(p["desiredOnly21"])and(p["oldCommon52"]|p["desiredOnly21"])==p["raw"],"literal old common and genuine previous current-only")
    need(len(p["orderedMarkers"])==33 and sum(x.startswith("R96_DENIAL ")for x in p["orderedMarkers"])==p["actualTypedRequired"]==7 and all("not-called"not in l for l in p["orderedMarkers"]),"exact projected marker and typed inventory")
    need(p["priorOriginalFailure"]["priorCrossRunRadialFailurePreserved"] and p["knownRadialDiffRowsExcluded"]==14 and p["priorOriginalFailure"]["priorNativeAllComplete"]==467 and p["priorSupplement"]["receipt"]["sha256"]=="5823b292ae9c3c65308a1ce62ca677e20b808b18572310e508babc4034b96e0a"and p["controls"]["noFullHistoricalRuntime"]and p["controls"]["noGenericTolerance"],"immutable original failure and scoped archive-only reconciliation")
    return p
def named(raw,test):
    s=raw.decode()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[test] and s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1 and "test result: FAILED"not in s,"one actual exact named successful test "+test)
    return s.splitlines()
def marker_check(lines,p):
    need([l for l in lines if l.startswith("R96_")]==p["orderedMarkers"],"literal entire adjacent marker chronology")
def source_triplet(original,temporary,restored,plan):
    suf=plan["suffix"].encode()
    need(rec(original)==plan["original"] and rec(suf)==plan["append"]and rec(temporary)==plan["temporary"]and rec(restored)==plan["original"],"exact before/temporary/after source pins")
    need(temporary==original+suf and restored==original and temporary[:-len(suf)]==restored,"literal append and inverse")
def check_compile(raw,target):
    finished=[];targets=[];errors=[]
    for l in raw.decode().splitlines():
        if not l.startswith("{"):continue
        q=strict(l)
        if q.get("reason")=="build-finished":finished.append(q["success"])
        if q.get("reason")=="compiler-artifact"and q["target"]["name"]==target:targets.append(q)
        if q.get("reason")=="compiler-message"and q["message"]["level"]=="error":errors.append(q)
    need(finished==[True]and not errors and len(targets)==1 and targets[0]["target"]["kind"]==["test"]and targets[0]["target"]["src_path"].endswith("/tests/"+target+".rs")and targets[0]["executable"]is None,"genuine successful compile-only adjacent API/check")
def verify(p,root):
    root=root.resolve()
    def take(n):
        x=root/n;need(x.is_file()and not x.is_symlink()and x.resolve()==x,"regular evidence "+str(n));return x.read_bytes()
    names=sorted(p["source"])
    need(take("source-before.status")==take("source-after.status")==b"","exact clean tracked before/after status")
    need(take("source-temporary.paths")=="".join(n+"\n"for n in names).encode(),"exact two temporary changed paths")
    sr={}
    for n,v in p["source"].items():
        o=take("source-original/"+n);t=take("source-temporary/"+n);r=take("source-restored/"+n)
        source_triplet(o,t,r,v);sr[n]={"original":rec(o),"temporary":rec(t),"restored":rec(r),"exactInverse":True}
    host=take("host.primary.json")
    need(host==take("host.retained-before.json")==take("host.retained-after.json"),"exact same primary and retained boot/adapter host witness")
    h=strict(host);need(set(h)==set(p["evidenceLayout"]["hostRequiredKeys"])and all(isinstance(v,str)and v for v in h.values())and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",h["bootId"])and re.fullmatch(r"[0-9a-f]{64}",h["icdSha256"])and h["rustc"]=="rustc 1.101.0 (4fe83d837 2026-12-22)"and h["cargo"].startswith("cargo 1.101.0 "),"complete same-host software and compiler witness")
    sts={}
    for n in p["evidenceLayout"]["actualProcesses"]:
        need(take(n+".exit")==take(n+"-tee.exit")==b"0\n","actual process and tee zero "+n)
        b=take(n+".log");sts[n]={"exit":0,"tee":0,"log":rec(b)}
        if n=="compile":check_compile(b,p["target"])
        elif n=="runtime":marker_check(named(b,p["test"]),p)
        else:named(b,p["privateSelectors"][0 if n=="private-binding"else 1])
    rawdir=root/"raw";need(rawdir.is_dir()and not rawdir.is_symlink(),"actual scoped raw root")
    found={x.relative_to(rawdir).as_posix()for x in rawdir.rglob("*")if x.is_file()}
    need(found==set(p["raw"]),"exact retained raw complete inventory")
    raw={}
    for n,v in p["raw"].items():
        b=take("raw/"+n);need(rec(b)==v,"literal previously independently admitted current raw "+n);raw[n]=rec(b)
    return {"schema":"tria-r97-gpu-r96-retained-selective-actual-v1","scope":PLAN,"sourceTriplets":sr,"rootFullSourceBeforeAfterRequired":True,"host":rec(host),"actual":sts,"raw":raw,"rawCount":73,"rawBytes":1196032,"markers":p["orderedMarkers"],"actualTyped":7,"actualPrivate":p["privateSelectors"],"priorOriginalFailedPreserved":True,"priorArchiveOnlySupplement":p["priorSupplement"],"previousOldCommon52":True,"previousCurrentOnly21":True,"historicalRadial14ExcludedFromThisSelectiveActualOnly":True,"noTolerance":True,"noFullHistoricalRuntime":True,"softwareOnly":True,"scopeBoundary":"Separate complete R97 primary actual and root full source/owner/upload manifest hard joins not replaced by this selective adjacent verifier."}
def self_test(p,direct):
    # Pure source/grammar checks, deliberately not fabricated actual evidence.
    for n,v in p["source"].items():
        b=(direct/n).read_bytes();t=b+v["suffix"].encode();source_triplet(b,t,b,v)
    marker_check(p["orderedMarkers"],p)
    bad=0
    mutations=[p["orderedMarkers"][1:],p["orderedMarkers"]+["R96_EXTRA"],[p["orderedMarkers"][0].replace("samples=1","samples=4")]+p["orderedMarkers"][1:],list(reversed(p["orderedMarkers"])),[l.replace("observed=Backend","observed=not-called")for l in p["orderedMarkers"]]]
    for rows in mutations:
        try:marker_check(rows,p)
        except AssertionError:bad+=1
        else:raise AssertionError("modified actual marker grammar accepted")
    for n,v in p["source"].items():
        b=(direct/n).read_bytes();t=b+v["suffix"].encode()
        for a,c,e in [(b,t+b"x",b),(b,t,b+b"x")]:
            try:source_triplet(a,c,e,v)
            except AssertionError:bad+=1
            else:raise AssertionError("changed temporary/restored source accepted")
    need(bad==9,"nine exact static marker/source tamper controls")
    print("R97_R96_RETAINED_STATIC_PASS raw_scope=73 old_common=52 current_only=21 projected_markers=33 typed_scope=7 private_scope=2 negative=9 actual_runtime=false")
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--scope",type=pathlib.Path,required=True);ap.add_argument("--evidence",type=pathlib.Path);ap.add_argument("--self-test-direct",type=pathlib.Path)
    a=ap.parse_args();p=scope(a.scope.read_bytes())
    need((a.evidence is None)!=(a.self_test_direct is None),"one static or actual pure mode")
    if a.self_test_direct is not None:self_test(p,a.self_test_direct)
    else:print(json.dumps(verify(p,a.evidence),sort_keys=True,indent=2))
if __name__=="__main__":main()
