#!/usr/bin/env python3
"""R90 test-only DDS old genuine native/official evidence runner and hard replay."""
import argparse,hashlib,json,os,re,runpy,stat,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE="scripts/r90-dds-rgb-old"
M=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def need(v,msg):
    if not v:raise ValueError(msg)
def load(b):
    def unique(rows):
        o={}
        for k,v in rows:need(k not in o,"duplicate JSON field "+k);o[k]=v
        return o
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def direct(r,c,n):return git(r,"show",c+":"+n)
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def files(p):
    out={}
    for x in sorted(p.rglob("*")):
        need(not x.is_symlink(),"unsafe symlink")
        if x.is_file():out[x.relative_to(p).as_posix()]=x.read_bytes()
        else:need(x.is_dir(),"unsafe evidence type")
    need(len(out)==len({n.casefold()for n in out}),"no casefold duplicate")
    return out
def mm(rows):return {n:M(b)for n,b in rows.items()}
def source(r):
    p=load((r/HERE/"source-pins.json").read_bytes());base=p["acceptedMain"];can=p["canonical"]
    need(p["status"]=="bound"and all(re.fullmatch("[0-9a-f]{40}",x)for x in (base["commit"],base["tree"],can["commit"],can["tree"]))and re.fullmatch("[0-9a-f]{64}",base["independentReceipt"]["sha256"])and int(base["qualityRun"])>0,"must bind exact accepted main and immutable canonical")
    h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",h).decode().strip()==can["commit"]and git(r,"show","-s","--format=%P",can["commit"]).decode().strip()==base["commit"],"exact helper/canonical/main sole lineage")
    for c in (base,can):need(git(r,"rev-parse",c["commit"]+"^{tree}").decode().strip()==c["tree"],"exact direct tree")
    for n,v in p["retainedInputs"].items():need(M(direct(r,base["commit"],n))==v and direct(r,base["commit"],n)==direct(r,can["commit"],n)==direct(r,h,n)==(r/n).read_bytes(),"exact retained base/canonical/current "+n)
    for n,v in p["ownInputs"].items():need(M(direct(r,can["commit"],n))==v and direct(r,can["commit"],n)==direct(r,h,n)==(r/n).read_bytes(),"exact frozen new test-only "+n)
    need(len(p["ownInputs"])==3 and not status(r),"three immutable owner tests and clean source")
    return dict(head=h,tree=t,acceptedMain=base,canonical=can,retainedInputs=p["retainedInputs"],ownInputs=p["ownInputs"],testOnlyPatch=p["testOnlyPatch"])
def receipt(r,n,w):
    b=(r/HERE/n).read_bytes();need(M(b)==w,"exact independently admitted previous actual receipt "+n);return load(b)
R88_PIN=dict(bytes=105379,sha256="558cddccc959d17772f072e692442a7293e2e579ee94969745fef15d8ed657a0")
R89_PIN=dict(bytes=599660,sha256="38bbc89ab46d1dcaac917402f93328c69562d8dc083e1bd0a0e76064612f366f")
def prior(r,d88,d89):
    a=receipt(r,"prior-r88-independent.json",R88_PIN);b=receipt(r,"prior-r89-pcd-native-independent.json",R89_PIN)
    need(a["status"]=="PASS"and a["run"]==52377253073 and a["nativeJob"]==162008342033 and a["nativeArtifact"]==18084002801 and a["nativeOriginal"]==dict(bytes=352967,sha256="125d5a6a2a3f48030ff3a77b0de5a3672636624a8c4290a4a4c6d1d3f61c389a") and a["all181CurrentAndOldCRC"]and a["all180CurrentAndOldManifest"]and a["allPriorActualRawRetained"]and a["bothProfilesExact"]and a["all26NamedEachProfilePass"]and not a["officialCodecOrPixelParityClaim"],"actual admitted R88 native original, prior BC1 reference source-only")
    need(b["allExact"] and b["run"]==52410332349 and b["job"]==162120517410 and b["artifact"]==18096818897 and b["original"]==dict(bytes=73104,sha256="a5967c507b102c01c38402906fadd088f1096284804d59a38bf7f6e42803c8c0")and b["providerConclusion"]=="success" and b["tests"]==22 and b["crc"]==55 and b["manifest"]==54 and b["priorV1ProviderFailureRetained"],"previous admitted R89 PCD native actual22, not fresh Web recovery")
    aa,bb=files(d88),files(d89)
    need(len(aa)==181 and mm(aa)==a["nativeMembers"]and load(aa["manifest.json"])==mm({n:v for n,v in aa.items()if n!="manifest.json"}),"all181 prior R88 actual members/180 manifest")
    need(len(bb)==55 and mm(bb)==b["memberMap"]and load(bb["manifest.json"])["files"]==mm({n:v for n,v in bb.items()if n!="manifest.json"}),"all55 prior R89 actual scope members/54 manifest")
    need(load(aa["summary.json"])["status"]=="corrected"and load(bb["summary.json"])==dict(classification="no_gap_observed",failedGuards=[],lane="native"),"previous actual successful scoped terminals")
    return aa,bb,dict(r88=dict(run=a["run"],job=a["nativeJob"],artifact=a["nativeArtifact"],original=a["nativeOriginal"],independent=R88_PIN,all181ActualMembersExact=True,all180ManifestExact=True,oldSourceOnlyOfficialRetained=True),r89=dict(run=b["run"],job=b["job"],artifact=b["artifact"],original=b["original"],independent=R89_PIN,all55ActualMembersExact=True,all54ManifestExact=True,actualNativeTests=22,previousOldWholeFailureRetained=True))
def guard(r,n):return runpy.run_path(str(r/n),run_name="frozen_r90_pure_"+Path(n).stem)
EXT=("hdr_decoder_handles_flat_and_rle_and_rejects_malformed","ktx2_decoder_rejects_bad_magic_and_truncated_container","tga_decoder_handles_uncompressed_rle_and_reports_short_payload")
RET={"r72":("tria-assets","r72_indexed_tga",6,"R72_TGA_"),"r79":("tria","r79_dds_bc3",4,"R79_DDS_"),"r86":("tria","r86_tga_gray_alpha",5,"R86_TGA_"),"r87":("tria","r87_bmp24",4,"R87_BMP"),"r88":("tria","r88_dds_bc1",4,"R88_BC1_")}
SUITES=(*RET,*EXT,"pcd-healthy","pcd-desired","r90")
def argv(profile,suite,w):
    release=["--release"]if profile=="release"else []
    base=["cargo","test","--locked","--target-dir",str(w/"target")]
    end=["--","--test-threads=1","--show-output"]
    uncaptured=["--","--test-threads=1","--nocapture"]
    if suite in RET:
        crate,test,_,_=RET[suite];return base+["-p",crate]+(["--all-features"]if crate=="tria-assets"else ["--features","assets"])+release+["--test",test]+uncaptured
    if suite in EXT:return base+["-p","tria-assets","--all-features"]+release+["--test","v1_extensions",suite]+end+["--exact"]
    if suite in ("pcd-healthy","pcd-desired"):return base+["-p","tria-geometry"]+release+["--test","r89_pcd_export_controls"if suite=="pcd-healthy"else"r89_pcd_export"]+end
    need(suite=="r90","known suite")
    return base+["-p","tria","--features","assets"]+release+["--test","r90_dds_rgb"]+uncaptured
def command_fields(a,r,rawdir=None):
    return dict(argv=list(map(str,a)),cwd=str(r),r79Raw=None if rawdir is None else str(rawdir))
def capture(r,o,n,a,rawdir=None):
    e={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"}
    e.pop("TRIA_R79_DDS_RAW",None)
    if rawdir is not None:
        rawdir.mkdir();e["TRIA_R79_DDS_RAW"]=str(rawdir)
    a=list(map(str,a));x=subprocess.run(a,cwd=r,env=e,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    (o/(n+".stdout")).write_bytes(x.stdout);(o/(n+".stderr")).write_bytes(x.stderr);(o/(n+".exit")).write_text(str(x.returncode)+"\n")
    dump(o/(n+".command.json"),{**command_fields(a,r,rawdir),"exit":x.returncode})
    return x.stdout,x.stderr,x.returncode
def observed(rows,n):
    return rows[n+".stdout"],rows[n+".stderr"],int(rows[n+".exit"])
def green(out,err,rc,count,prior_tag=None):
    s=out.decode();need(rc==0 and not re.search(r"(?m)^error(?:\[[^\]]+\])?:",err.decode()),"actual retained test exit zero without errors")
    if prior_tag is None:
        names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ok$",s)
    else:
        # R88 prior actual used --nocapture: a test prefix starts its
        # literal marker block and a separate, exact "ok" closes it.
        # Current retained marker suites use the same explicit tag route;
        # non-marker captured suites retain the strict same-line route.
        names=[];pending=None;started=False;finished=False
        marker=re.compile(re.escape(prior_tag)+r"[A-Za-z0-9_]* [^\r\n]+")
        for line in s.splitlines():
            if pending is not None:
                if line=="ok":
                    names.append(pending);pending=None
                else:need(marker.fullmatch(line) is not None,"exact prior marker continuation")
                continue
            if not line:continue
            if re.fullmatch(r"running \d+ tests?",line):
                need(not started and not finished and line==f"running {count} "+("test" if count==1 else "tests"),"exact prior running summary")
                started=True;continue
            if re.fullmatch(r"test result: ok\. \d+ passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in \d+\.\d+s",line):
                need(started and not finished and len(names)==count,"exact prior terminal after complete test blocks");finished=True;continue
            m=re.fullmatch(r"test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. (.+)",line)
            need(started and not finished and m is not None and m[1] not in names,"unique actual prior named test prefix")
            if m[2]=="ok":names.append(m[1])
            else:
                need(marker.fullmatch(m[2]) is not None,"exact prior marker start");pending=m[1]
        need(started and finished and pending is None,"all complete prior nocapture blocks")
        need(not re.search(r"(?m)^thread .* panicked at ",s+"\n"+err.decode()),"no prior panic")
    need(len(names)==len(set(names))==count and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",s)==[str(count)],"exact actual retained named profile")
    return sorted(names)
def markers(out,prefix):
    result=[]
    for line in out.decode().splitlines():
        if prefix in line:
            i=line.index(prefix);pre=line[:i]
            need(not pre or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ",pre),"exact retained marker origin")
            result.append(line[i:])
    return sorted(result)
def raw_probe(r,profile,suite,current,previous88,previous89,rawdir):
    out,err,rc=current
    if suite=="r90":
        g=guard(r,"scripts/verify-r90-dds-rgb.py");v=g["native"](out.decode(),err.decode(),rc,"old",r)
        need(v["namedResult"]["passed"]==1 and v["namedResult"]["failed"]==3 and v["oldMissing"]==32 and v["legacy"]==17 and v["legacyDenials"]==5 and v["typedDenials"]==39,"genuine exact old one healthy/three intended reds")
        return v
    if suite in RET:
        _,_,count,tag=RET[suite];prior=previous88[profile+"/"+suite+".stdout"]
        old_names=green(prior,previous88[profile+"/"+suite+".stderr"],int(previous88[profile+"/"+suite+".exit"]),count,tag);names=green(out,err,rc,count,tag)
        rows=markers(out,tag);before=markers(prior,tag)
        need(names==old_names and rows==before and len(rows)>0,"all retained actual raw marker bytes exact "+suite)
        result=dict(passed=count,names=names,allPriorRawMarkersExact=True,markers=rows,raw=M(out),stderr=M(err))
        if suite in ("r86","r87","r88"):
            n={"r86":"verify-r86-tga-gray-alpha.py","r87":"verify-r87-bmp24.py","r88":"verify-r88-dds-bc1.py"}[suite];g=guard(r,"scripts/"+n)
            args=[out.decode(),err.decode(),rc,"corrected"]+([r]if suite=="r88"else [])
            prevargs=[prior.decode(),previous88[profile+"/"+suite+".stderr"].decode(),int(previous88[profile+"/"+suite+".exit"]),"corrected"]+([r]if suite=="r88"else [])
            a=g["native"](*args);b=g["native"](*prevargs)
            need(b==load(previous88[profile+"/"+suite+"-receipt.json"]) and a["rows"]==b["rows"],"exact retained prior pure semantic and complete current rows")
            result.update(priorFrozenGuardExact=True,currentFrozenGuard=a)
        if suite=="r79":
            now=mm(files(rawdir));prefix=profile+"/r79-raw/"
            prior={n.removeprefix(prefix):M(b)for n,b in previous88.items()if n.startswith(prefix)}
            need(len(now)==47 and now==prior,"all47 previous actual literal named DDS raw files")
            result["all47RawFilesExact"]=now
        return result
    if suite in EXT:
        names=green(out,err,rc,1);pn=green(previous88[profile+"/"+suite+".stdout"],previous88[profile+"/"+suite+".stderr"],int(previous88[profile+"/"+suite+".exit"]),1)
        need(names==pn==[suite],"exact prior extension test named")
        return dict(passed=1,names=names,previousActualExact=True,raw=M(out),stderr=M(err))
    if suite in ("pcd-healthy","pcd-desired"):
        k=suite.removeprefix("pcd-");n="core-"+profile+"-"+k;g=guard(r,"scripts/verify-r89-pcd-export.py")
        prev=g["native"](previous89[n+".stdout"].decode(),previous89[n+".stderr"].decode(),int(previous89[n+".exit"]),"core-"+k,"corrected")
        v=g["native"](out.decode(),err.decode(),rc,"core-"+k,"corrected")
        need(prev==load(previous89[n+".receipt.json"])and v["rows"]==prev["rows"]and v["names"]==prev["names"]and v["passed"]==(2 if k=="healthy"else 3),"actual R89 PCD native prior full literal raw rows")
        return dict(passed=v["passed"],names=v["names"],priorActualR89Exact=True,currentFrozenGuard=v)
    raise ValueError("unknown suite")
def tools(r,o,official=False):
    a=[("node",["node","--version"],b"v24.22.3\n")]if official else [("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")]
    for n,cmd,want in a:
        b,e,c=capture(r,o,n,cmd);need(c==0 and not e and (b==want if official else b.startswith(want)),"exact actual hosted tool "+n)
def tool_replay(r,rows,official=False):
    a=[("node",["node","--version"],b"v24.22.3\n")]if official else [("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")]
    keys=set()
    for n,cmd,want in a:
        b,e,c=observed(rows,n);keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json"));need(c==0 and not e and (b==want if official else b.startswith(want))and load(rows[n+".command.json"])=={**command_fields(cmd,r),"exit":0},"exact actual tool and command")
    return keys
def native_result(r,o,w,aa,bb,record=False):
    result={};expected=set()
    for profile in ("debug","release"):
        folder=o/profile;rec={}
        if record:folder.mkdir()
        for suite in SUITES:
            a=argv(profile,suite,w);rawdir=folder/"r79-raw"if suite=="r79"else None
            if record:actual=capture(r,folder,suite,a,rawdir)
            else:actual=observed(files(folder),suite)
            v=raw_probe(r,profile,suite,actual,aa,bb,rawdir);q=folder/(suite+".receipt.json")
            if record:dump(q,v)
            else:need(load(q.read_bytes())==v,"exact actual prior/current raw receipt "+suite)
            need(load((folder/(suite+".command.json")).read_bytes())=={**command_fields(a,r,rawdir),"exit":actual[2]},"exact actual command argv "+suite)
            rec[suite]=M(q.read_bytes());expected.update(profile+"/"+suite+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
            if rawdir is not None:expected.update(profile+"/r79-raw/"+n for n in files(rawdir))
        result[profile]=rec
    a,b=(load((o/p/"r90.receipt.json").read_bytes())for p in ("debug","release"))
    need(a["rows"]==b["rows"]and a["healthyFacade"]==b["healthyFacade"],"complete own raw both profiles, including literal old healthy facade")
    return dict(profiles=result,actualOldPerProfile=dict(passed=32,failed=3,ownPassed=1,ownIntentionalFailed=3,retainedR88Named=26,retainedR89PcdCore=5,ownOldMissing=32),allPriorR88RawExact=True,allPriorR89PcdRawExact=True,allR79Raw94Exact=True,allNewOldRowsBothProfilesExact=True),expected
def manifest(o,lane):dump(o/"manifest.json",dict(lane=lane,files=mm({n:b for n,b in files(o).items()if n!="manifest.json"})))
def check_manifest(rows,lane):need(load(rows["manifest.json"])==dict(lane=lane,files=mm({n:b for n,b in rows.items()if n!="manifest.json"})),"complete literal raw manifest")
def run_native(r,o,w,d88,d89):
    rc=1
    try:
        dump(o/"source-pin.json",source(r));aa,bb,pr=prior(r,d88,d89);dump(o/"prior-binding.json",pr);tools(r,o)
        result,_=native_result(r,o,w,aa,bb,True)
        need(not status(r),"exact clean source after genuine actual profiles")
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="native",failedGuards=[],**result));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(status(r));manifest(o,"native")
    print((o/"summary.json").read_text(),end="");return rc
def verify_native(r,o,w,d88,d89):
    rows=files(o);check_manifest(rows,"native");need(load(rows["source-pin.json"])==source(r)and not rows["final-status.txt"],"actual source exact/clean")
    aa,bb,pr=prior(r,d88,d89);need(load(rows["prior-binding.json"])==pr,"exact historical actual archive origins")
    expected=tool_replay(r,rows);result,ks=native_result(r,o,w,aa,bb,False);expected.update(ks);expected.update(("source-pin.json","prior-binding.json","summary.json","manifest.json","final-status.txt"))
    need(set(rows)==expected and len(rows)==217 and load(rows["summary.json"])==dict(classification="confirmed_guarded_red",lane="native",failedGuards=[],**result),"all217 actual member inventory and hard exact old native replay")
    print("R90 DDS RGB mandatory native old actual PASS; 217 members; both 1/3 and retained31")
def extract_official(g,tar,p):
    raw=tar.read_bytes();v=g["official_source"](raw)
    with tarfile.open(tar,mode="r:gz")as z:
        for n in v["members"]:
            x=PurePosixPath(n);need(not x.is_absolute()and ".."not in x.parts and x.parts[0]=="package","safe source member")
            member=z.getmember(n);need(member.isfile(),"regular official member");b=z.extractfile(member).read();need(M(b)==v["members"][n],"literal source")
            target=p/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
    return v
def run_official(r,o,w,tar):
    rc=1
    try:
        dump(o/"source-pin.json",source(r));tools(r,o,True);g=guard(r,"scripts/verify-r90-dds-rgb.py");v=extract_official(g,tar,w);dump(o/"official-source.json",v)
        a=["node",str(r/"scripts/r90-dds-rgb-official.mjs"),str(w/"package")]
        b,e,c=capture(r,o,"oracle",a);result=g["official"](b.decode(),e.decode(),c,tar.read_bytes());dump(o/"oracle.receipt.json",result)
        need(not status(r),"clean official source");dump(o/"summary.json",dict(classification="official_positive_reference",lane="official",failedGuards=[],actualPositive=2,noRendererOrDenialParity=True));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="official",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(status(r));manifest(o,"official")
    print((o/"summary.json").read_text(),end="");return rc
def verify_official(r,o,w,tar):
    rows=files(o);check_manifest(rows,"official");need(load(rows["source-pin.json"])==source(r)and not rows["final-status.txt"],"actual official source exact/clean")
    expected=tool_replay(r,rows,True);expected.update(("source-pin.json","official-source.json","summary.json","manifest.json","final-status.txt"));expected.update("oracle"+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    g=guard(r,"scripts/verify-r90-dds-rgb.py");v=g["official_source"](tar.read_bytes())
    need(load(rows["official-source.json"])==v,"one actual shared exact official archive")
    for n,pin in v["members"].items():need(M((w/n).read_bytes())==pin,"selected exact extracted official source "+n)
    b,e,c=observed(rows,"oracle");a=["node",str(r/"scripts/r90-dds-rgb-official.mjs"),str(w/"package")]
    need(load(rows["oracle.command.json"])=={**command_fields(a,r),"exit":0}and g["official"](b.decode(),e.decode(),c,tar.read_bytes())==load(rows["oracle.receipt.json"]),"actual genuine official decoded two positives replay")
    need(set(rows)==expected and len(rows)==14 and load(rows["summary.json"])==dict(classification="official_positive_reference",lane="official",failedGuards=[],actualPositive=2,noRendererOrDenialParity=True),"all14 raw actual official mandatory proof")
    print("R90 DDS RGB mandatory official two positive decoded byte references PASS; 14 members")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("run-native","verify-native","run-official","verify-official","source"))
    for n in ("repo","out","work","prior-r88","prior-r89","tar"):p.add_argument("--"+n,type=Path,required=n=="repo")
    a=p.parse_args();r=a.repo.resolve()
    if a.mode=="source":print(json.dumps(source(r),sort_keys=True));sys.exit(0)
    o,w=a.out.resolve(),a.work.resolve();need(not o.is_relative_to(r)and not w.is_relative_to(r),"isolated evidence and temp path")
    if a.mode.startswith("run-"):
        need(not o.exists()and not w.exists(),"fresh isolated evidence and work");o.mkdir(parents=True);w.mkdir(parents=True)
    if a.mode=="run-native":sys.exit(run_native(r,o,w,a.prior_r88.resolve(),a.prior_r89.resolve()))
    if a.mode=="verify-native":verify_native(r,o,w,a.prior_r88.resolve(),a.prior_r89.resolve())
    if a.mode=="run-official":sys.exit(run_official(r,o,w,a.tar.resolve()))
    if a.mode=="verify-official":verify_official(r,o,w,a.tar.resolve())
