#!/usr/bin/env python3
"""Fail-closed R80 old/corrected direct texture-region evidence guard."""
import argparse,hashlib,json,re,struct
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
MARK="# R80_TEXTURE_REGION "
SENTINEL="R80_TEXTURE_REGION_REQUIRED"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
TITLES=tuple((entry,title,case,positive) for entry in ("CPU","GPU-capable CPU") for title,case,positive in (
 ("existing whole-image update and shared texture controls","control",True),
 ("exact rectangular edit and owned shared bindings","rectangle",False),
 ("exact edge, restore, no-op and read-once byte views","edge",False),
 ("malformed region inputs, atomic raw denials and disposed owner","denials",False)))
NATIVE_NAMES=("r80_texture_region_native_existing_whole_update","r80_texture_region_native_rectangular_owner","r80_texture_region_native_noop_edge_restore","r80_texture_region_native_denials")
CONTROL="R80_TEXTURE_REGION_NATIVE legacy_full=true old76=true new76=true samples12=true hidden_metadata=true independent_clone=true uniform_alpha_recomputed=true live_slots=true no_render=true"
DESIRED=(
 "R80_TEXTURE_REGION_NATIVE rectangle=true exact48=true exact76_wire=true immutable_old=true live_slots3=true clone_isolated=true mixed_alpha=true samples12=true no_render=true",
 "R80_TEXTURE_REGION_NATIVE edge=true uniform_alpha_restore=true cap_before_noop=true noop_texture_material_arcs=true full_noop=true no_id_consumed=true",
 "R80_TEXTURE_REGION_NATIVE denials=18 unsupported4=true stale2=true overflow=true cap=true payload=true atomic_texture_material_arcs=true state_exact=true no_id_consumed=true")
FRAME=("43a786d1b03d896998b577c7f7151457cc57db225e306ea9f5c359bacb9a685f",
 "cb10a7d21273bb36ada6158ac7e857a1f707a6a8d86098ddf2761b8552792b2a",
 "987abe72ea2780ff7d4008875fb610ffd78ecbb006978208b19b1d8dd7eed767")
GOLD={
 "old":dict(bytes=48,sha256="35c8905732946255e749a38f8d4267014f9f8c29932920b2132755a574595f13"),
 "patch":dict(bytes=16,sha256="9064679cc8cfae2e33362934fb8dd47439a9f0d94145b3dc8115fa19f7c9d8c0"),
 "new":dict(bytes=48,sha256="021faab40c2b85f043dff9ca40bf21396cf6184ed98a146c3ad9225fe2cf4c89"),
 "restore":dict(bytes=16,sha256="a404c5fa856cc2a4945125b40fd24f781d14cb5ea8596ddc270e38ca0879cf78"),
 "edge":dict(bytes=48,sha256="1841e343c9482d911264d3ae9a5ad37081db7cd636dad7e385103c15eda5bcaa"),
 "oldPacket":dict(bytes=76,sha256="79f72408bd6780da4e56aa2418a3d6629677b1abbfbf378889365e694529827b"),
 "newPacket":dict(bytes=76,sha256="d8a633678262287f33c396ecdb190b2c297a27ac1f608316528cddb9269596d1")}
NATIVE_GOLD={"old":dict(bytes=76,sha256="6cc9140b99c044315c138bf841c0a4fce3978c3754dd20270b416b19af525e39"),
 "new":dict(bytes=76,sha256="74fc5e812cfde7c822decd8390f73a52a412e238cc30f742b89681377abc09b7")}
TS_EXPECTED=[(5,31),(6,33)]
def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate JSON "+k);d[k]=v
    return d
def gold_check():
    old=bytes.fromhex("101112ff 202122ff 303132ff 404142ff 505152ff 606162ff 707172ff 808182ff 909192ff a0a1a2ff b0b1b2ff c0c1c2ff")
    patch=bytes.fromhex("01020380 040506ff 07080900 0a0b0cff")
    result=old[:20]+patch[:8]+old[28:36]+patch[8:]+old[44:]
    edge=old[:12]+bytes.fromhex("ff0000ff")+old[16:]
    restore=old[20:28]+old[36:44]
    h=struct.pack("<7I",4,3,0,1,2,1,0)
    need({k:M(b) for k,b in dict(old=old,patch=patch,new=result,restore=restore,edge=edge,oldPacket=h+old,newPacket=h+result).items()}==GOLD,"independent literal wire oracle")
    nh=struct.pack("<7I",4,3,1,1,2,0,1)
    need(dict(old=M(nh+old),new=M(nh+result))==NATIVE_GOLD,"independent native hidden sampling packet")
def cases(mode):
    gold_check();rows=[]
    for entry,_,case,positive in TITLES:
        c=dict(entry=entry,case=case,gold=GOLD)
        if positive:v=dict(oldRaw=True,wholeEdit=True,controlBefore=FRAME[0],controlAfter=FRAME[1],controlEdge=FRAME[2],cloneUnchanged=True,metadataExact=True,heldOwned=True,fullReference=True,noRender=True)
        elif mode=="red":v=dict(case=case+"-absent",types=["undefined"]*2,unchanged=True,errorClass="TypeError")
        elif case=="rectangle":v=dict(before=FRAME[0],after=FRAME[1],allOwned=True,rawExact=True,cloneUnchanged=True,metadataExact=True,fullReference=True,noRender=True,unchangedOutside=True)
        elif case=="edge":v=dict(before=FRAME[0],edge=FRAME[2],metadataReads=0,sourceReads=3,offsetView=True,foreignClamped=True,restoreExact=True,capBeforeNoop=True,fullNoop=True,fullReference=True)
        elif case=="denials":v=dict(invalidJs=56,invalidJsRawCalls=0,coercions=0,nativeDenials=8,stale=True,disposedReentrant=True,unchangedFrame=True,noIdConsumed=True)
        else:raise ValueError("unknown case")
        c.update(v);rows.append(c)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();ls=text.splitlines();count=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and ls[0]=="TAP version 13" and ls.count("1..8")==1,"exact TAP8 actual exit")
    for k,n in (("tests",8),("suites",0),("pass",count),("fail",8-count),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or good else "not ok",str(i+1),entry+": R80 "+title) for i,(entry,title,_,good) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"all ordered named test results")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S);need(len(blocks)==8-count,"exact sentinel failures")
    for block in blocks:
        lines=block.splitlines()
        need(lines.count("  failureType: 'testCodeFailure'")==lines.count("  code: 'ERR_ASSERTION'")==lines.count("  name: 'AssertionError'")==1,"expected assertion class only")
        errors=[x for x in lines if x.startswith("  error:")]
        if errors==["  error: |-"]:
            # Node 24.24 local reporter includes a literal strict-equality diff.
            # Retain only this exact actual spelling, not a broad multiline match.
            i=lines.index("  error: |-");need([x.rstrip() for x in lines[i+1:i+7]]==["    "+SENTINEL,"    + actual - expected","","    + 'undefined'","    - 'function'",""],"only exact missing API assertion diff")
        else:need(errors==["  error: '"+SENTINEL+"'"],"only exact missing API assertion")
        need(lines.count("  expected: 'function'")==lines.count("  actual: 'undefined'")==lines.count("  operator: 'strictEqual'")==1,"exact expected absent method")
    rows=[json.loads(x[len(MARK):],object_pairs_hook=uniq) for x in ls if x.startswith(MARK)]
    need(rows==cases(mode),"all8 literal raw markers")
    controls=[rows[0],rows[4]]
    if mode=="green":
        need(isinstance(prior,dict) and prior["classification"]==STATUS["red"] and prior["tests"]==8 and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls and prior["witnesses"]==cases("red"),"must retain actual admitted old control markers")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=count,guardedRed=8-count,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    if mode=="green":need(rc==0 and raw==b"","strict successful actual");d=[]
    else:
        need(rc==2,"ordinary pinned TSC diagnostics")
        p=re.compile(r"(?:.*[/\\])?r80-texture-region\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'updateRegion' does not exist on type 'Textures'\.")
        m=[p.fullmatch(l) for l in raw.decode().splitlines()];need(len(m)==2 and all(m),"only exact missing public method diagnostics")
        need([(int(x.group(1)),int(x.group(2))) for x in m]==TS_EXPECTED,"exact spans on both entry paths")
        d=[dict(line=x,column=y,method="updateRegion",code="TS2339") for x,y in TS_EXPECTED]
    return dict(classification=STATUS[mode],rc=rc,diagnostics=d,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"ordinary missing raw method compile")
    rows=[json.loads(x,object_pairs_hook=uniq) for x in raw.decode().splitlines()];need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual cargo failure")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in errors if m.get("code") is not None];extra=[m for m in errors if m.get("code") is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599" and (not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error"),"sole intended E0599")
    m=coded[0];spans=[s for s in m["spans"] if s["is_primary"]]
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/textures/r80_texture_region_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==7 and "no method named `update_texture_region`" in m["message"] and "TriaEngine" in m["message"],"exact frozen missing method span")
    need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary compiler terminal error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=spans[0]["file_name"],line=7,method="update_texture_region",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host must pass");text=raw.decode();names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(names))],"actual native outcome")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test "+n)
    marks=sorted(re.findall(r"^R80_TEXTURE_REGION_NATIVE[^\n]+$",text,re.M));need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact healthy/corrected native markers")
    return dict(classification="old_healthy_control" if mode=="red" else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    gold_check();need(rc==0 and len(raw.decode().splitlines())==1,"actual official reference exit")
    v=json.loads(raw,object_pairs_hook=uniq);want=dict(scope="Pinned r188 DataTexture caller data and per-row RGBA ranges only; no GPU upload observation",revision="188",width=4,height=3,old=GOLD["old"],patch=GOLD["patch"],updated=GOLD["new"],ranges=[dict(start=20,count=8),dict(start=36,count=8)],cleared=True,sameTexture=True,callerDataLive=True,versionIncrement=True)
    need(v==want,"exact official literal source reference")
    return dict(classification="official_data_region_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),witness=v)
def self_test():
    def tap(mode):
        rs=cases(mode);out=["TAP version 13"]
        for i,(entry,title,_,good) in enumerate(TITLES):
            ok=mode=="green" or good;out.extend([MARK+json.dumps(rs[i],separators=(",",":")),("ok" if ok else "not ok")+f" {i+1} - {entry}: R80 {title}"])
            if not ok:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  expected: 'function'","  actual: 'undefined'","  operator: 'strictEqual'","  ..."])
        count=2 if mode=="red" else 8;out.extend(["1..8","# tests 8","# suites 0",f"# pass {count}",f"# fail {8-count}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red");node(new,0,"green",prior)
    ts="".join(f"r80-texture-region.types.ts({l},{c}): error TS2339: Property 'updateRegion' does not exist on type 'Textures'.\n" for l,c in TS_EXPECTED).encode();types(ts,2,"red");types(b"",0,"green")
    msg={"reason":"compiler-message","message":{"code":{"code":"E0599"},"level":"error","message":"no method named `update_texture_region` found for reference TriaEngine","spans":[{"file_name":"src/textures/r80_texture_region_tests.rs","is_primary":True,"line_start":7,"line_end":7}]}}
    cr=("".join(json.dumps(x)+"\n" for x in [msg,{"reason":"build-finished","success":False}])).encode();ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n";native_compile(cr,ce,101)
    def host(mode):
        names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test textures::fixture::{n} ... ok" for n in names]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    negative=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),lambda:node(old.replace(b"wholeEdit",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 2",b"# pass 1"),1,"red"),lambda:node(old.replace(b"  actual: 'undefined'",b"  actual: 'string'"),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":1}),lambda:node(new.replace(b'"invalidJs":56',b'"invalidJs":57'),0,"green",prior),lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),lambda:native_compile(cr.replace(b'"line_start": 7',b'"line_start": 8'),ce,101),lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),lambda:native_host(h1.replace(b"mixed_alpha=true",b"mixed_alpha=false"),b"",0,"green")]
    for x in negative:
        try:x()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("invalid synthetic guard accepted")
    print(f"SYNTHETIC ONLY: 7 positive / {len(negative)} negative parser controls")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host","official"));p.add_argument("--mode",choices=tuple(STATUS));p.add_argument("--log",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",dest="exit_path",type=Path);p.add_argument("--receipt",type=Path);p.add_argument("--prior",type=Path);a=p.parse_args()
    if a.self_test:self_test();return
    need(all((a.kind,a.mode,a.log,a.stderr,a.exit_path,a.receipt)),"actual raw and new receipt required")
    raw=a.log.read_bytes();err=a.stderr.read_bytes();ex=a.exit_path.read_bytes();need(re.fullmatch(rb"(?:0|1|2|101)\n",ex) is not None,"exact exit file");rc=int(ex);prior=json.loads(a.prior.read_bytes(),object_pairs_hook=uniq) if a.prior else None
    if a.kind=="native-compile":need(a.mode=="red","old only");v=native_compile(raw,err,rc)
    elif a.kind=="native-host":v=native_host(raw,err,rc,a.mode)
    else:
        need(not err,"unexpected separate stderr")
        v=node(raw,rc,a.mode,prior) if a.kind=="node" else types(raw,rc,a.mode) if a.kind=="types" else official(raw,rc)
    v.update(exitSha256=H(ex),stderrBytes=len(err),stderrSha256=H(err));need(not a.receipt.exists(),"new receipt only");a.receipt.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n");print(v["classification"])
if __name__=="__main__":main()
