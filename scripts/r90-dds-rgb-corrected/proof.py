#!/usr/bin/env python3
"""R90 corrected DDS native actual and prior old/official exact replay."""
import argparse,hashlib,json,os,re,runpy,stat,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE="scripts/r90-dds-rgb-corrected"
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
    p=load((r/HERE/"source-pins.json").read_bytes());base,can,pre,nor=(p[n]for n in ("acceptedMain","canonical","preformat","normalized"))
    need(p["status"]=="bound"and all(re.fullmatch("[0-9a-f]{40}",v[k])for v in (base,can,pre,nor)for k in ("commit","tree")),"exact normalized source binding required")
    fmt=p["formatterActual"];need(int(fmt["run"])>0 and int(fmt["artifact"])>0 and re.fullmatch("[0-9a-f]{64}",fmt["sha256"]),"exact actual formatter admission")
    h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    for commit,parent in ((h,nor["commit"]),(nor["commit"],pre["commit"]),(pre["commit"],can["commit"]),(can["commit"],base["commit"])):
        need(git(r,"show","-s","--format=%P",commit).decode().strip()==parent,"exact corrected sole-parent lineage")
    for v in (base,can,pre,nor):need(git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"exact direct immutable source tree")
    for n,v in p["oldRetainedInputs"].items():need(M(direct(r,base["commit"],n))==v and direct(r,base["commit"],n)==direct(r,can["commit"],n),"exact retained original source "+n)
    # The sole DDS Rust fixture change was the independently admitted actual formatter output.
    # Preserve original/preformat bytes and exact after-blob; no arbitrary whitespace normalization.
    root=r/"scripts/r90-corrected-root";rr=(root/"formatter-rows.json").read_bytes(); fr=(root/"formatter-receipt.json").read_bytes()
    need(M(rr)==fmt["rows"] and M(fr)==fmt["receipt"],"exact independently admitted root formatter rows and receipt")
    row=p["ownFormatterRow"];fixture="crates/tria/tests/r90_dds_rgb.rs"
    need(row["path"]==fixture and row["changed"] is True and [x for x in load(rr)if x["path"]==fixture]==[row] and {k:v for k,v in row.items()if k not in ("before_blob","after_blob")}in load(fr)["rows"],"exact sole DDS fixture formatter row")
    for n,v in p["ownInputs"].items():
        b=direct(r,can["commit"],n);a=direct(r,nor["commit"],n)
        need(M(b)==v and b==direct(r,pre["commit"],n) and a==direct(r,h,n)==(r/n).read_bytes(),"exact frozen owner test/guard "+n)
        if n==fixture:
            need(M(b)==dict(bytes=row["before_bytes"],sha256=row["before"]) and M(a)==dict(bytes=row["after_bytes"],sha256=row["after"]) and a!=b and git(r,"rev-parse",pre["commit"]+":"+n).decode().strip()==row["before_blob"] and git(r,"rev-parse",nor["commit"]+":"+n).decode().strip()==row["after_blob"],"exact actual formatted DDS fixture before and after")
        else:need(a==b,"exact unformatted frozen owner control "+n)
    delta={}
    for l in git(r,"diff","--name-status","--no-renames",can["commit"],nor["commit"]).decode().splitlines():
        a,n=l.split("\t");need(a in ("A","M")and n not in delta,"exact normalized product path delta");delta[n]=a
    need(delta==p["normalizedDelta"] and set(p["normalizedInputs"])==set(p["oldRetainedInputs"])|set(p["ownInputs"])|set(delta),"every old closure, test and all changed/new product files pinned")
    for n,v in p["normalizedInputs"].items():
        b=direct(r,nor["commit"],n);need(M(b)==v and b==direct(r,h,n)==(r/n).read_bytes(),"literal normalized/current source "+n)
    need(len(p["oldRetainedInputs"])==266 and len(p["ownInputs"])==3 and not status(r),"exact original old closure and clean corrected helper checkout")
    return dict(head=h,tree=t,acceptedMain=base,canonical=can,preformat=pre,normalized=nor,formatterActual=fmt,oldRetainedInputs=p["oldRetainedInputs"],ownInputs=p["ownInputs"],ownFormatterRow=p["ownFormatterRow"],normalizedDelta=delta,normalizedInputs=p["normalizedInputs"])
def receipt(r,n,w):
    b=(r/HERE/n).read_bytes();need(M(b)==w,"exact independently admitted previous actual receipt "+n);return load(b)
OLD_PIN=dict(bytes=370430,sha256="d27c31eb8a1ffb45a3c9aa750c33ced8483193d1dc6be6240c38971170ea95b4")
PARTIAL_PIN=dict(bytes=177617,sha256="7220fcd245a985b7c3dab5c7d579b65717f9255bbedb2afdc628bd1248d6b773")
OFFICIAL_PIN=dict(bytes=40462,sha256="fac3964a2569d743bf5088f4c5d7bd3de826c91d6fb21085c33991de6cd29581")
def prior(r,old_dir,official_dir,tar):
    a=receipt(r,"old-native-independent.json",OLD_PIN);f=receipt(r,"old-native-v1-failed-independent.json",PARTIAL_PIN);o=receipt(r,"old-official-independent.json",OFFICIAL_PIN)
    need(a["status"]=="PASS" and a["providerConclusion"]=="success" and a["run"]==52431656889 and a["job"]==162192400596 and a["artifact"]==18107702104 and a["original"]==dict(bytes=601937,sha256="31f92c8e1acb6e88f11007dabef9488c73ba9dc997a7e292640dbc98c64a97f3") and a["source"]["head"]=="59d4b8abe97ef3268bc4433abe631d7f8d26f7e9" and a["memberCount"]==217 and a["allActualCRC"],"independently admitted complete old native recovery")
    need(f["providerConclusion"]=="failure" and f["run"]==52430028003 and f["job"]==162186885072 and f["artifact"]==18105374281 and f["original"]==dict(bytes=74290,sha256="3b726fcebf54ab53466fb28fac58d94c0e2fa7778e9027d06bcad6f933b2a58b") and f["crc"]==74 and f["manifest"]==73 and f["actualBeforeFailure"]["ownR90NotExecuted"] and a["originalFailedV1Retained"]["receipt"]==PARTIAL_PIN and a["originalFailedV1Retained"]["allExact"],"original inconclusive native V1 never promoted")
    need(o["status"]=="PASS" and o["providerConclusion"]=="success" and o["run"]==52430028003 and o["job"]==162186885049 and o["artifact"]==18106273007 and o["original"]==dict(bytes=18572,sha256="2e95815a3c8247c3ac6d52c717b457e024b66360d74204179eb7c70656595c2f") and o["memberCount"]==14 and o["allActualCRC"] and a["previousOfficialPositiveRetained"]["receipt"]==OFFICIAL_PIN,"previous exact positive-only official actual")
    aa,oo=files(old_dir),files(official_dir)
    need(len(aa)==217 and mm(aa)==a["members"]and load(aa["manifest.json"])==dict(lane="native",files=mm({n:v for n,v in aa.items()if n!="manifest.json"})) and load(aa["source-pin.json"])==a["source"] and not aa["final-status.txt"],"all217 old actual native CRC-admitted members and source")
    need(load(aa["summary.json"])==a["result"]["summary"] and load(aa["summary.json"])["actualOldPerProfile"]==dict(passed=32,failed=3,ownPassed=1,ownIntentionalFailed=3,retainedR88Named=26,retainedR89PcdCore=5,ownOldMissing=32),"exact actual old 1/3 plus31 each")
    need(len(oo)==14 and mm(oo)==o["members"] and load(oo["manifest.json"])==dict(lane="official",files=mm({n:v for n,v in oo.items()if n!="manifest.json"})) and load(oo["source-pin.json"])==o["source"]and not oo["final-status.txt"],"all14 genuine previous official members/source")
    gg=guard(r,"scripts/verify-r90-dds-rgb.py");raw=tar.read_bytes()
    z=gg["official_source"](raw);need(load(oo["official-source.json"])==z and o["result"]["source"]==z,"one unchanged shared official tar source")
    x,e,c=observed(oo,"oracle");need(gg["official"](x.decode(),e.decode(),c,raw)==load(oo["oracle.receipt.json"]) and load(oo["summary.json"])==dict(classification="official_positive_reference",lane="official",failedGuards=[],actualPositive=2,noRendererOrDenialParity=True),"complete previous genuine official actual raw positive replay, no execution")
    return aa,dict(oldNative=dict(run=a["run"],job=a["job"],artifact=a["artifact"],original=a["original"],receipt=OLD_PIN,all217ActualExact=True,all216ManifestExact=True),failedV1=dict(run=f["run"],job=f["job"],artifact=f["artifact"],original=f["original"],receipt=PARTIAL_PIN,providerConclusion="failure",all74PreviouslyIndependentExact=True,ownOldNotRun=True),official=dict(run=o["run"],job=o["job"],artifact=o["artifact"],original=o["original"],receipt=OFFICIAL_PIN,all14ActualExact=True,all13ManifestExact=True,sharedTar=M(raw),noNewNodeExecution=True,positiveOnly=True),previousR88AndR89ActualRetained=a["result"]["priorActualOrigins"])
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
def raw_probe(r,profile,suite,current,old,rawdir):
    out,err,rc=current;n=profile+"/"+suite;previous=observed(old,n);pout,perr,prc=previous;archived=load(old[n+".receipt.json"])
    if suite=="r90":
        g=guard(r,"scripts/verify-r90-dds-rgb.py")
        oldv=g["native"](pout.decode(),perr.decode(),prc,"old",r);need(oldv==archived and oldv["oldMissing"]==32 and oldv["namedResult"]["passed"]==1 and oldv["namedResult"]["failed"]==3,"complete old genuine own raw replay")
        v=g["native"](out.decode(),err.decode(),rc,"corrected",r)
        need(v["namedResult"]["passed"]==4 and v["namedResult"]["failed"]==0 and v["oldMissing"]==0 and v["legacy"]==17 and v["legacyDenials"]==5 and v["selectedValid"]==2 and v["typedDenials"]==39 and v["facade"]==4,"actual corrected own four pass, complete typed/raw rows")
        a,b=oldv["rows"],v["rows"]
        for k in ("legacy","legacyDenials"):need(a[k]==b[k],"all exact previously valid and typed old rows "+k)
        for k,row in a["valid"].items():need(all(row[i]==b["valid"][k][i]for i in ("case","width","height","wire")),"same authored valid wire")
        need(sum(row["old"]=="true"for row in a["denials"].values())==28,"exact old changed denial set")
        for k,row in a["denials"].items():
            need(all(row[i]==b["denials"][k][i]for i in ("case","wire","bytes_cap","dimension_cap","pixels_cap")),"same exact malformed packet/caps")
            if row["old"]=="false":need(row==b["denials"][k],"eleven nonchanged typed denials literal")
            else:need(b["denials"][k]["old"]=="false" and row["error"]!=b["denials"][k]["error"],"exact old-to-new diagnostic change")
        for k,row in a["facade"].items():
            if k.startswith("healthy-"):need(row==b["facade"][k],"complete previous healthy native CPU/frame/depth/GLB exact")
            else:need(all(row[i]==b["facade"][k][i]for i in ("case","source","mtl","wire","resource_exact")),"same authored selected native facade wire/resources")
        need(oldv["healthyFacade"]==v["healthyFacade"],"old healthy complete frame/depth/GLB identity")
        return dict(currentFrozenGuard=v,oldFrozenGuardExact=True,oldHealthyRawExact=True,allOldWiresExact=True,allRetainedTypedExact=True,desiredNowGreen=4,oldMissing=32,currentMissing=0)
    if suite in RET:
        _,_,count,tag=RET[suite];names=green(out,err,rc,count,tag);before_names=green(pout,perr,prc,count,tag)
        rows=markers(out,tag);before=markers(pout,tag)
        need(names==before_names==archived["names"] and rows==before==archived["markers"]and archived["allPriorRawMarkersExact"],"all previous actual retained names and raw marker bytes "+suite)
        result=dict(passed=count,names=names,allOldRecoveryRawMarkersExact=True,markers=rows,raw=M(out),stderr=M(err))
        if suite in ("r86","r87","r88"):
            n={"r86":"verify-r86-tga-gray-alpha.py","r87":"verify-r87-bmp24.py","r88":"verify-r88-dds-bc1.py"}[suite];g=guard(r,"scripts/"+n)
            args=[out.decode(),err.decode(),rc,"corrected"]+([r]if suite=="r88"else [])
            oldargs=[pout.decode(),perr.decode(),prc,"corrected"]+([r]if suite=="r88"else [])
            a=g["native"](*args);b=g["native"](*oldargs)
            need(b==archived["currentFrozenGuard"] and a["rows"]==b["rows"],"complete old recovery frozen retained marker rows "+suite)
            result.update(oldRecoveryFrozenGuardExact=True,currentFrozenGuard=a)
        if suite=="r79":
            now=mm(files(rawdir));prefix=profile+"/r79-raw/";before={n.removeprefix(prefix):M(b)for n,b in old.items()if n.startswith(prefix)}
            need(len(now)==47 and now==before==archived["all47RawFilesExact"],"all47 previous old literal named DDS raw files")
            result["all47RawFilesExact"]=now
        return result
    if suite in EXT:
        names=green(out,err,rc,1);pn=green(pout,perr,prc,1)
        need(names==pn==archived["names"]==[suite],"exact previous extension test named")
        return dict(passed=1,names=names,oldRecoveryExact=True,raw=M(out),stderr=M(err))
    if suite in ("pcd-healthy","pcd-desired"):
        k=suite.removeprefix("pcd-");g=guard(r,"scripts/verify-r89-pcd-export.py")
        prev=g["native"](pout.decode(),perr.decode(),prc,"core-"+k,"corrected")
        v=g["native"](out.decode(),err.decode(),rc,"core-"+k,"corrected")
        need(prev==archived["currentFrozenGuard"] and v["rows"]==prev["rows"]and v["names"]==prev["names"]and v["passed"]==(2 if k=="healthy"else 3),"complete old recovery R89 native PCD raw rows")
        return dict(passed=v["passed"],names=v["names"],oldRecoveryR89Exact=True,currentFrozenGuard=v)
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
def native_result(r,o,w,old,record=False):
    result={};expected=set()
    for profile in ("debug","release"):
        folder=o/profile;rec={}
        if record:folder.mkdir()
        for suite in SUITES:
            a=argv(profile,suite,w);rawdir=folder/"r79-raw"if suite=="r79"else None
            if record:actual=capture(r,folder,suite,a,rawdir)
            else:actual=observed(files(folder),suite)
            v=raw_probe(r,profile,suite,actual,old,rawdir);q=folder/(suite+".receipt.json")
            if record:dump(q,v)
            else:need(load(q.read_bytes())==v,"exact actual old/current raw receipt "+suite)
            need(load((folder/(suite+".command.json")).read_bytes())=={**command_fields(a,r,rawdir),"exit":actual[2]},"exact actual command argv "+suite)
            rec[suite]=M(q.read_bytes());expected.update(profile+"/"+suite+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
            if rawdir is not None:expected.update(profile+"/r79-raw/"+n for n in files(rawdir))
        result[profile]=rec
    a,b=(load((o/p/"r90.receipt.json").read_bytes())["currentFrozenGuard"]for p in ("debug","release"))
    need(a["rows"]==b["rows"]and a["healthyFacade"]==b["healthyFacade"],"complete corrected own raw both profiles")
    return dict(profiles=result,actualCorrectedPerProfile=dict(passed=35,failed=0,ownPassed=4,retainedR88Named=26,retainedR89PcdCore=5,oldMissing=32,currentMissing=0),allOldRecoveryRawExact=True,allPriorR88R89ActualRetained=True,allR79Raw94Exact=True,allNewCorrectedRowsBothProfilesExact=True,originalV1FailureRetained=True,previousOfficialPositiveReplayOnly=True),expected
def manifest(o,lane):dump(o/"manifest.json",dict(lane=lane,files=mm({n:b for n,b in files(o).items()if n!="manifest.json"})))
def check_manifest(rows,lane):need(load(rows["manifest.json"])==dict(lane=lane,files=mm({n:b for n,b in rows.items()if n!="manifest.json"})),"complete literal raw manifest")
def run_native(r,o,w,old_dir,official_dir,tar):
    rc=1
    try:
        dump(o/"source-pin.json",source(r));old,pr=prior(r,old_dir,official_dir,tar);dump(o/"prior-binding.json",pr);tools(r,o)
        result,_=native_result(r,o,w,old,True)
        need(not status(r),"exact clean source after genuine corrected profiles")
        dump(o/"summary.json",dict(classification="corrected_guarded_green",lane="native",failedGuards=[],**result));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(status(r));manifest(o,"native")
    print((o/"summary.json").read_text(),end="");return rc
def verify_native(r,o,w,old_dir,official_dir,tar):
    rows=files(o);check_manifest(rows,"native");need(load(rows["source-pin.json"])==source(r)and not rows["final-status.txt"],"actual corrected source exact/clean")
    old,pr=prior(r,old_dir,official_dir,tar);need(load(rows["prior-binding.json"])==pr,"exact genuine historical native and official origins")
    expected=tool_replay(r,rows);result,ks=native_result(r,o,w,old,False);expected.update(ks);expected.update(("source-pin.json","prior-binding.json","summary.json","manifest.json","final-status.txt"))
    need(set(rows)==expected and len(rows)==217 and load(rows["summary.json"])==dict(classification="corrected_guarded_green",lane="native",failedGuards=[],**result),"all217 actual corrected members and hard raw replay")
    print("R90 DDS RGB mandatory corrected native actual PASS; 217 members; both 4/0 and retained31; official prior raw replay only")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("run-native","verify-native","source"))
    for n in ("repo","out","work","old-native","old-official","tar"):p.add_argument("--"+n,type=Path,required=n=="repo")
    a=p.parse_args();r=a.repo.resolve()
    if a.mode=="source":print(json.dumps(source(r),sort_keys=True));sys.exit(0)
    o,w=a.out.resolve(),a.work.resolve();need(not o.is_relative_to(r)and not w.is_relative_to(r),"isolated evidence and work")
    if a.mode=="run-native":
        need(not o.exists()and not w.exists(),"fresh isolated evidence and work");o.mkdir(parents=True);w.mkdir(parents=True)
        sys.exit(run_native(r,o,w,a.old_native.resolve(),a.old_official.resolve(),a.tar.resolve()))
    verify_native(r,o,w,a.old_native.resolve(),a.old_official.resolve(),a.tar.resolve())
