#!/usr/bin/env python3
"""Pure archive-only R96 GPU scope reconciliation; no old or current execution."""
import argparse,base64,collections,copy,gzip,hashlib,io,json,os,re,stat,subprocess,sys,zipfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
R=lambda b:{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
E=lambda d:(json.dumps(d,sort_keys=True,indent=2)+"\n").encode()
def need(x,m):
    if not x:raise AssertionError(m)
def strict(b):
    def obj(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p):
    need(p.is_file()and not p.is_symlink(),"regular evidence "+str(p));return p.read_bytes()
def pin(b,n,h,m):need(R(b)=={"bytes":n,"sha256":h},m);return b
OWNER=Path(__file__).resolve().parent
C="bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79";CT="a2e96d9635c45e06477097aca02c879badaf15ec";M="d7da43f150bd43a88bb3b0325ce34152840814c6"
N="b05e8f90a4636aa6d782eca81d97be64c9bf6cf1";NT="34b96b47441748cd727ce4971a61f3b81d351295";P="9b67b4566b882fa39c8d4ab965faa7c73aa503d6"
OLD_HELPER="82d880b1b12de4fae1a02308aae3f831bd9cb5e1";OLD_TREE="002167ea33f3d5378f9d3400e17a95fe50757bc2"
CUR_HELPER="67e0e4b6fa0b278fb00df33acc692b84e36b669f";CUR_TREE="2c345ea2a3f81cf00e3609936fe30a008aed2d7a"
DIAG_HELPER="6cec4018d88558ec5d2c9982a323aae216dc42c1";DIAG_TREE="d27ff1b5be84aa69e5a8b04b76a5e3b254ff432a"
CO="scripts/r96-gpu-view-depth-fog-corrected/";DO="scripts/r96-gpu-radial-same-host-diagnostic/"
ORACLE="scripts/r96-gpu-view-depth-fog/verify.py";R95="scripts/r95-gpu-anisotropy-maps/verify.py"
INPUTS={
"old":{"run":52620047010,"job":162831958204,"artifact":18186144354,"conclusion":"success","name":"r96-gpu-view-depth-fog-old-proof","zip":{"bytes":727024,"sha256":"80b448e4aa555e4d5cc287ce79c7001eb32a54f9c3657ddb1240c445f3512924"},"log":{"bytes":1477347,"sha256":"b6e9f08c6b73cb8244416c12499ea22ea7a51e78090489e602f395a96f88f965"},"members":990,"manifest":{"bytes":108388,"sha256":"57561e5423100a97314acb5e0fe66c3dc240edf428c57ede2894ed312f106186"}},
"current":{"run":52626547572,"job":162854268407,"artifact":18188822692,"conclusion":"failure","name":"r96-gpu-view-depth-fog-corrected-proof","zip":{"bytes":813107,"sha256":"47166730587fde25d9695c6cafc3b1f1e2a0ff67100f7df86437d1a8320170cd"},"log":{"bytes":1143083,"sha256":"acf7223b7d309d2cdcf3f3c79ec289439572f5ddac3c0f8f98a7524565db6787"},"members":1105,"manifest":{"bytes":120441,"sha256":"ea6bee7d497e23f2258a3a4aec2d96df1018402c456270a0c48ecaf0ccec22b3"}},
"diagnostic":{"run":52629514271,"job":162864004526,"artifact":18188974394,"conclusion":"success","name":"r96-gpu-radial-same-host-diagnostic","zip":{"bytes":86059,"sha256":"a099da5187f154a2c6ef02f71385c4c589e50e426f5db0ba372bac78c3c2c8e4"},"log":{"bytes":219242,"sha256":"3718515e0abe0005c4faba268621e28b43ba26954660c049018b37858ae76944"},"members":132,"manifest":{"bytes":12744,"sha256":"4dc8eb401414c564d0466fb80c8f08700cdbe37c7a654d82825f7275206ad7ae"}},
"official":{"run":52626547572,"artifact":18187354375,"conclusion":"success","name":"r96-official-three-188-corrected","zip":{"bytes":4489862,"sha256":"200ad76618c5b1f290b362c10e588a992bb04d575610af7ae3b424f586c7d19c"},"log":{"bytes":97592,"sha256":"bb9a4e9ac2236e74a41fe33151fc2f602471aa625fbdbfaf176408800e4183e3"},"members":1}}
def gid(kind,b):return hashlib.sha1(kind.encode()+b" "+str(len(b)).encode()+b"\0"+b).hexdigest()
class Archive:
    def __init__(self,p,origin,manifest=True):
        self.p=p.resolve();self.z=None;self.originalOuterRechecked=False
        if p.is_file():
            b=read(p);need(R(b)==origin["zip"],"exact original archive ZIP")
            self.z=zipfile.ZipFile(io.BytesIO(b));self.names=self.z.namelist();self.originalOuterRechecked=True
            need(self.z.testzip()is None and all(not i.is_dir()and stat.S_IFMT(i.external_attr>>16)in(0,stat.S_IFREG)for i in self.z.infolist()),"all original ZIP CRC and regular members")
        else:
            need(p.is_dir()and not p.is_symlink(),"provider-extracted original directory")
            entries=list(self.p.rglob("*"));need(all(not q.is_symlink()and(q.is_file()or q.is_dir())and self.p in q.resolve().parents for q in entries),"regular extracted evidence only")
            self.names=[q.relative_to(self.p).as_posix()for q in entries if q.is_file()]
        need(len(self.names)==len(set(self.names))==origin["members"]and all(not n.startswith("/")and "\\"not in n and all(q not in ("",".","..")for q in n.split("/"))for n in self.names),"complete actual archive inventory")
        self.pins={n:R(self.read(n))for n in sorted(self.names)}
        if manifest:
            b=self.read("SHA256SUMS");need(R(b)==origin["manifest"],"exact original manifest bytes")
            rows={}
            for l in b.decode().splitlines():
                h,n=l.split("  ",1);need(n.startswith("./"),"exact manifest prefix");n=n[2:];need(n not in rows and re.fullmatch("[0-9a-f]{64}",h),"unique exact digest row");rows[n]=h
            need(set(rows)==set(self.names)-{"SHA256SUMS"}and all(self.pins[n]["sha256"]==h for n,h in rows.items()),"all exact original manifest members")
    def read(self,n):
        need(n in self.names,"exact available archive member "+n)
        return self.z.read(n)if self.z else read(self.p/n)
class V:
    def __init__(self,a,n=""):self.a=a;self.name=n.strip("/")
    def __truediv__(self,n):return V(self.a,(self.name+"/"if self.name else "")+str(n))
    def __eq__(self,b):return isinstance(b,V)and self.a is b.a and self.name==b.name
    def read_bytes(self):return self.a.read(self.name)
    def read_text(self):return self.read_bytes().decode()
    def resolve(self):return self
    def is_file(self):return self.name in self.a.names
    def is_dir(self):return any(x.startswith(self.name+"/")for x in self.a.names)
    def is_symlink(self):return False
    def rglob(self,p):
        need(p=="*","exact virtual rglob");pre=self.name+"/"if self.name else "";return [V(self.a,n)for n in sorted(self.a.names)if n.startswith(pre)]
    def relative_to(self,p):
        need(self.a is p.a,"same virtual archive");pre=p.name+"/"if p.name else "";need(self.name.startswith(pre),"relative virtual archive");return V(self.a,self.name[len(pre):])
    def as_posix(self):return self.name
class Garchive:
    def __init__(self,files):self.files=files;self.names=list(files)
    def read(self,n):return self.files[n]
def packed(p,enc,gz,raw):
    b=read(p);need(R(b)==enc,"exact independently sealed compact transport "+p.name)
    g=base64.b64decode(b,validate=True);need(R(g)==gz,"exact independent gzip "+p.name);d=gzip.decompress(g);need(R(d)==raw,"exact independent receipt "+p.name);return strict(d)
def statuses(a,count,fail):
    s={n:a.read(n).decode()for n in a.names if n.endswith(".exit")}
    need(len(s)==count and {n.removesuffix(".exit")for n in s if not n.endswith("-tee.exit")}=={n.removesuffix("-tee.exit")for n in s if n.endswith("-tee.exit")}and {n:v for n,v in s.items()if v!="0\n"}==fail,"all exact real process/tee statuses")
    return s
def main():
    a=argparse.ArgumentParser()
    for x in ("old","current","diagnostic","official","repo"):a.add_argument("--"+x,type=Path,required=True)
    a.add_argument("--helper");a=a.parse_args();repo=a.repo.resolve()
    def git(*args,input=None):return subprocess.check_output(["git","-C",str(repo),*args],input=input,env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
    def identity(c,t,p):
        b=git("cat-file","commit",c);hd=b.split(b"\n\n",1)[0].splitlines();need(gid("commit",b)==c and hd[0]==b"tree "+t.encode()and [x[7:].decode()for x in hd if x.startswith(b"parent ")]==[p],"exact direct Git identity "+c)
    identity(C,CT,M);identity(N,NT,P);identity(OLD_HELPER,OLD_TREE,C);identity(CUR_HELPER,CUR_TREE,N);identity(DIAG_HELPER,DIAG_TREE,N)
    head=git("rev-parse","HEAD").decode().strip()
    if a.helper:
        need(head==a.helper and git("rev-parse","HEAD^").decode().strip()==N and not git("status","--porcelain","--untracked-files=all"),"exact clean archive supplement helper solely normalized source")
    else:need(head==N and not git("status","--porcelain","--untracked-files=all"),"local read-only pure replay must use exact normalized direct source")
    old,cur,diag,official=[Archive(getattr(a,k),INPUTS[k],k!="official")for k in ("old","current","diagnostic","official")]
    need(official.names==["three-0.188.0.tgz"],"sole actual exact official source")
    tar=pin(official.read("three-0.188.0.tgz"),4490394,"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9","literal official r188 tar")
    failure=packed(OWNER/"current-failure-independent.gzip64",{"bytes":23264,"sha256":"fdb007d57b611fa0b357639804db91aafaf48e604124ce10bf2549e6a6d7fc79"},{"bytes":17447,"sha256":"c2911fcaf438ac9c97fc9e62f55c72dd6e71196c884b8485bc1e47dbbce47ce3"},{"bytes":220352,"sha256":"46e9ade0a03a74cb701fb18ef3db2dddf3e95b1622b31e908182f61b5c0c6ae9"})
    di=packed(OWNER/"diagnostic-independent.gzip64",{"bytes":9392,"sha256":"8ee5fa581fcd4dca956f7a6bf6f3a32c8569988e76780d5e9b0c3e1196d9a039"},{"bytes":7044,"sha256":"5ec7213a750ea73767f663a11034239ebe62643e8a2c8be034e9269eca7ccd23"},{"bytes":45025,"sha256":"708939c8807c993530e2ab2f9e5c3a22364e3d6e40cc779fce3c20323e9ae7a5"})
    need((failure["run"],failure["job"],failure["artifact"],failure["original"],failure["log"],failure["originalManifest"])==(INPUTS["current"]["run"],INPUTS["current"]["job"],INPUTS["current"]["artifact"],INPUTS["current"]["zip"],INPUTS["current"]["log"],INPUTS["current"]["manifest"])and failure["allCurrentMemberPins"]==cur.pins and failure["originalFrozenGuardFailurePureReproduced"]and failure["causalityNotEstablished"],"full independent original corrected failure and every raw member")
    dp=di["provider"];need((dp["run"],dp["job"],dp["artifact"],dp["zip"],dp["log"],dp["conclusion"],dp["helper"],dp["tree"])==(INPUTS["diagnostic"]["run"],INPUTS["diagnostic"]["job"],INPUTS["diagnostic"]["artifact"],INPUTS["diagnostic"]["zip"],INPUTS["diagnostic"]["log"],"SUCCESS",DIAG_HELPER,DIAG_TREE)and di["archiveMembers"]==diag.pins and di["frozenPureReplayLiteral"]and di["all56RawLiteralOriginalOld"]and di["originalCorrectedFailurePreserved"],"full independently admitted diagnostic actual and original failure")
    os_=statuses(old,50,{"compile.exit":"101\n"});cs=statuses(cur,56,{"primary-guard.exit":"1\n","runner.exit":"1\n"});ds=statuses(diag,46,{})
    need(cs==failure["allStatuses"]and ds==di["allStatuses"]and not cur.read("hard-join.txt")and cur.read("primary-guard.log")==cur.read("primary-receipt.json")and R(cur.read("primary-guard.log"))==failure["actualFailure"],"original V1 actual whole failure exact")
    need(cur.read("source-before.json")==cur.read("source-before.log")==cur.read("source-after.log")and strict(cur.read("source-before.log"))==failure["source"],"exact original corrected source guard")
    # Load exact original helper scripts from direct Git; do not edit or execute any old/current native code.
    def code(c,n,h=None):
        b=git("show",c+":"+n);need(gid("blob",b)==git("rev-parse",c+":"+n).decode().strip(),"exact Git blob "+n)
        if h:need(R(b)==h,"exact reviewed original script "+n)
        d={"__name__":"archive_only_original_guard","__file__":str(repo/n)};exec(compile(b,str(repo/n),"exec"),d);return d
    f=code(N,ORACLE,{"bytes":27266,"sha256":"0d9261ebed1f56eabb3f8d423d6a521a471ea93f94c52af644232ae5ddf0dba4"})
    need(git("show",C+":"+ORACLE)==git("show",N+":"+ORACLE)==read(repo/ORACLE),"literal frozen independent oracle all sources")
    ret=code(CUR_HELPER,CO+"verify-retained.py",{"bytes":17192,"sha256":"32057b4d965a738f836313bb3de20edea2962f160caaa9e941bc5a52201b516e"})
    jc=code(CUR_HELPER,CO+"verify-old-and-current.py",{"bytes":17796,"sha256":"6c2aefa48398f574139a89f8c89fa400ec128e2f8441b3c60a33ba70f1f1f77a"})
    dg=code(DIAG_HELPER,DO+"verify.py",{"bytes":12976,"sha256":"65a42d4d189ef1e29c98ebbe88bbb24de6af4d4d8c96dd574f801937fc749985"})
    for n in ("archived.gzip64","diagnostic-suffix.rs","owner.sha256","run.sh","select-icd.py","verify.py"):
        b=git("show",DIAG_HELPER+":"+DO+n);need(R(b)==di["helperFiles"][DO+n],"exact diagnostic helper "+n)
    need(R(git("show",DIAG_HELPER+":.github/workflows/ci.yml"))==di["helperFiles"][".github/workflows/ci.yml"],"exact actual diagnostic CI")
    for l in cur.read("owner.sha256").decode().splitlines():
        h,n=l.split("  ",1);b=git("show",CUR_HELPER+":"+n);need(R(b)["sha256"]==h,"literal original current helper "+n)
        bn=Path(n).name
        if bn in cur.names:need(cur.read(bn)==b,"exact actual owner member "+bn)
    need(cur.read("owner.sha256")==git("show",CUR_HELPER+":"+CO+"owner.sha256"),"exact current owner manifest")
    dg["OWNER"]=V(Garchive({n:git("show",DIAG_HELPER+":"+DO+n)for n in ("archived.gzip64","diagnostic-suffix.rs")}))
    # Whole historical Git source closures, exact direct blobs, and actual source receipts.
    def mapgit(commit):
        table={}
        for e in git("ls-tree","-r","-z",commit).split(b"\0"):
            if not e:continue
            spec,n=e.split(b"\t");n=n.decode()
            if not(n.startswith("crates/")or n in dg["TOP"]):continue
            mode,t,blob=spec.decode().split();need(t=="blob"and mode in("100644","100755")and n not in table,"unique regular Git source "+n);table[n]=(mode,blob)
        names=sorted(table);data=git("cat-file","--batch",input="".join(table[n][1]+"\n"for n in names).encode());i=0;rows={}
        for n in names:
            mode,blob=table[n];end=data.index(b"\n",i);h,t,count=data[i:end].decode().split();need(h==blob and t=="blob"and count.isdecimal(),"exact source blob header")
            start=end+1;end=start+int(count);b=data[start:end];need(data[end:end+1]==b"\n"and gid("blob",b)==blob,"complete original Git source "+n)
            rows[n]={"mode":mode,"blob":blob,**R(b)};i=end+1
        need(i==len(data),"all source batch bytes consumed");return rows
    source={}
    for role,commit in (("old",C),("current",N)):
        p=dg["SRC"][role];rows=mapgit(commit);need(len(rows)==p["count"]and sum(v["bytes"]for v in rows.values())==p["bytes"]and R(E(rows))==p["map"],"exact historical complete source map "+role)
        need(diag.read(role+"-source-before.log")==diag.read(role+"-source-after.log")and strict(diag.read(role+"-source-before.log"))==di["sourceReceipts"][role],"exact actual diagnostic source before/after")
        support=git("show",commit+":"+dg["SUPPORT"]);suffix=git("show",DIAG_HELPER+":"+DO+"diagnostic-suffix.rs");need(R(support)==p["support"]and diag.read(role+"-generated.rs")==support+suffix and R(support+suffix)==p["temp"],"exact original diagnostic source append with literal inverse")
        source[role]=p["map"]
        if role=="old":need(R(old.read("source-pins.json"))==p["map"],"literal actual old source map")
        else:need(R(cur.read("source-pins.json"))==p["map"],"literal actual normalized source map")
    for n,p in failure["ordinarySourceLiteral"].items():
        b=git("show",C+":"+n);need(b==git("show",N+":"+n)and R(b)==p,"original ordinary shader/pipeline source literal "+n)
    # Original actual old receipt and old helper independent history remain admitted/preexisting.
    class Tar:
        def read_bytes(self):return tar
    def args(phase,z,raw="raw",cp="compile",rp="runtime",prior=None):
        return SimpleNamespace(phase=phase,raw=V(z,raw),compile_log=V(z,cp+".log"),compile_exit=V(z,cp+".exit"),runtime_log=V(z,rp+".log"),runtime_exit=V(z,rp+".exit"),official_tar=Tar(),prior=V(z,prior)if prior else None)
    p=f["verify"](args("old",old));need(E(p)==old.read("primary-receipt.json")==cur.read("r96-old-primary.json"),"exact original old full pure replay")
    prior=jc["history"](V(cur),ret)
    need(prior[2]==p and prior[1]["archiveAllMembers"]==old.pins and prior[0]["archive"]==INPUTS["old"]["zip"]and prior[0]["log"]==INPUTS["old"]["log"]and all(cur.read(k+".json")==b for k,b in prior[6].items()),"complete original genuine old run and V1 skip/V2/V3 failures explicit")
    # Critical: the original frozen guard must still FAIL. This is not a patched
    # need(), a manufactured old receipt, or a threshold change. Inspect the
    # rejected verify frame only after the actual immutable guard re-rejects.
    try:f["verify"](args("corrected",cur,prior="r96-old-primary.json"))
    except AssertionError as e:
        need(str(e)=="literal complete genuine old raw subset and97 new","precise original frozen cross-run rejection")
        tb=e.__traceback__;loc=None
        while tb:
            if tb.tb_frame.f_code is f["verify"].__code__:need(tb.tb_lineno==290,"exact frozen reject line");loc=dict(tb.tb_frame.f_locals)
            tb=tb.tb_next
        need(loc is not None,"actual frozen rejection frame")
    else:raise AssertionError("original failed frozen guard must not be relabeled success")
    raw=loc["allraw"];summ=loc["summary"];marks=loc["marks"];limits=loc["limits"];comp=loc["comp"];off=loc["off"]
    need(raw=={n.removeprefix("raw/"):v for n,v in cur.pins.items()if n.startswith("raw/")}and len(raw)==467 and sum(v["bytes"]for v in raw.values())==74762520 and len(marks)==171 and limits==p["deviceLimits"]and off==p["official"]and comp["exit"]==0 and not comp["errors"],"all original actual current pre-join checks succeeded before exact historical rejection")
    need(len(p["raw"])==370 and set(p["raw"])<=set(raw)and len(set(raw)-set(p["raw"]))==97 and p["oldNoCallPairs"]==113 and not p["actualTypedDenials"],"distinct original old no-call and 97 actual new")
    project=[]
    for l in p["orderedMarkers"]:
        x=l.replace("actual_mapped=false","actual_mapped=true").replace("actual_empty=false","actual_empty=true").replace("reversed_exact=false","reversed_exact=true")
        if " observed=not-called "in x:x=x.replace(" observed=not-called "," observed="+re.search(r" expected=(\S+) ",x)[1]+" ")
        project.append(x)
    need(project==marks and sum(" observed="in l for l in marks)==113 and not any("not-called" in l for l in marks)and b"R96_REFERENCE_MISMATCH"not in cur.read("runtime.log")and b"panicked at"not in cur.read("runtime.log"),"exact current real typed 113, marker projection and no analytic failure")
    for mode,denials in (("full1",[("msaa-target",)]+f["DENIALS"]),("full4",[("msaa-target",)]+f["DENIALS"]),("tier1",[("tier1",)])):
        for row in denials:
            n=row[0];before=cur.read(f"raw/{mode}/{n}-deny-before.rgba");after=cur.read(f"raw/{mode}/{n}-deny-after.rgba");sz=f["deny_bytes"](n)
            need(before==after==(f["MAGENTA"]if n=="msaa-target"else f["SENTINEL"])*(sz//4),"all whole typed atomic sentinels "+mode+"/"+n)
    # Specific exact forward AND inverse raw reconstruction: only the observed
    # coordinate/code table from the independently sealed original failure.
    delta=failure["delta"];changed={n for n in p["raw"]if p["raw"][n]!=raw[n]}
    fixed={(27,18,174,175),(36,18,174,175),(15,20,172,173),(15,26,174,173),(5,28,169,170),(3,30,168,169),(3,33,168,169),(5,35,169,170),(15,37,174,173),(15,43,172,173),(27,45,174,175),(36,45,174,175)}
    paths={m+"/"+n+"-"+r+".rgba"for m in ("full1","full4")for n in ("radial-replaced","zero-replace","unbound-radial")for r in ("ordinary","ordinary-repeat")}|{m+"/unbound-radial-baked.rgba"for m in ("full1","full4")}
    need(changed==paths==set(delta)and len(changed)==14 and len(p["raw"])-len(changed)==356,"only exact observed 14 radial images, not general tolerance")
    total=0;recovered={}
    for n in sorted(p["raw"]):
        x=old.read("raw/"+n);y=cur.read("raw/"+n)
        if n not in changed:need(x==y,"literal old/current all other bytes "+n);continue
        d=delta[n];need(R(x)==d["old"]==p["raw"][n]and R(y)==d["current"]==raw[n],"exact observed old/current raw identity "+n)
        want={q for q in fixed if not n.endswith("unbound-radial-baked.rgba")or q[1]>=32}
        given={(q["x"],q["y"],q["old"],q["current"])for q in d["pixels"]};need(given==want and len(d["pixels"])==len(want)and d["rgbBytes"]==3*len(want),"exact fixed observed coordinate/code table "+n)
        forward=bytearray(x);inverse=bytearray(y)
        for px,py,aa,bb in sorted(want):
            offx=4*(py*64+px);need(x[offx:offx+4]==bytes([aa,aa,aa,255])and y[offx:offx+4]==bytes([bb,bb,bb,255]),"exact original RGBA values")
            forward[offx:offx+3]=bytes([bb]*3);inverse[offx:offx+3]=bytes([aa]*3)
        need(bytes(forward)==y and bytes(inverse)==x,"complete pair-specific forward AND inverse exact "+n)
        total+=3*len(want);recovered[n]={"old":R(x),"current":R(y),"rgbBytes":3*len(want),"pixels":len(want)}
    need(total==468 and sum(v["pixels"]for v in recovered.values())==156,"exact observed 14-image differences only")
    # The only failed historical summary data were the eight exact image pins.
    s=copy.deepcopy(p["summary"]);summary_changed=[]
    for m in ("full1","full4"):
        for n in ("radial-replaced","zero-replace","unbound-radial"):
            for role in (("ordinary","baked")if n=="unbound-radial"else("ordinary",)):
                k=f"{m}/{n}-{role}.rgba";need(s[m][n][role]==p["raw"][k] and summ[m][n][role]==raw[k],"specific historical summary digest")
                s[m][n][role]=raw[k];summary_changed.append([m,n,role])
    need(s==summ and summary_changed==failure["summaryChanged"],"all ordinary geometry/center/gap and remaining full summary data literal")
    # Exact archived diagnostic independently replayed, two actual native
    # sources already ran under one same host. No new native invocation.
    cout=io.StringIO();cwd=Path.cwd()
    try:
        os.chdir(repo)
        with redirect_stdout(cout):dg["compare"](V(diag))
    finally:os.chdir(cwd)
    need(cout.getvalue().encode()==diag.read("diagnostic-receipt.json")==diag.read("diagnostic-guard.log")and R(diag.read("diagnostic-receipt.json"))==di["diagnosticFormal"],"exact original actual diagnostic pure replay")
    dr=strict(diag.read("diagnostic-receipt.json"));need(dr==di["actualDiagnostic"]and dr["sameHostExact"] and dr["sameHostMatchesEntireArchivedOld"] and not dr["sameHostMatchesEntireArchivedCurrentFailure"]and not dr["knownStableChanged"]and not dr["sameHostChanged"]and not dr["causalClaim"]and not dr["fullCorrectedPassClaim"],"actual same-host literal equality only")
    names=set(dr["oldRaw"]);need(len(names)==28 and set(dr["currentRaw"])==names and set(dr["knownArchived14"])==changed and dr["oldRaw"]==dr["currentRaw"],"exact same-host selected full raw scope covers every prior changed image")
    for n in names:
        x=diag.read("old/raw/"+n);y=diag.read("current/raw/"+n);need(x==y==old.read("raw/"+n) and R(x)==dr["oldRaw"][n],"complete actual paired raw and original old literal "+n)
        need((x!=cur.read("raw/"+n))==(n in changed),"literal historical 14 difference remains"+n)
    need(diag.read("host-before.log")==diag.read("host-after.log")and R(diag.read("host-before.log"))==dr["hostWitness"] and b"7.0.0-1018-aws" in diag.read("host-before.log")and b"7.0.0-1018-aws" in old.read("host.log")and b"7.0.0-1020-azure" in cur.read("host.log"),"observed distinct hosted kernels, not causal attribution")
    # Actual adjacent R95 complete proof from original current same host
    # unchanged; four named private tests as before. No rerun of those tests.
    f95=code(N,R95);r95=f95["verify"](args("corrected",cur,"retained-r95","r95-compile","r95-runtime","r95-old-primary.json"))
    need(E(r95)==cur.read("r95-current-receipt.json")==cur.read("r95-guard.log")and r95["raw"]==prior[5]["raw"]and len(r95["raw"])==519 and r95["actualTypedDenials"]==115 and len(r95["orderedMarkers"])==183,"actual retained R95 complete prior exact")
    need(all(cur.read("retained-r95/"+n)==old.read("retained-r95/"+n)for n in r95["raw"]),"complete same-host R95 actual cross-proof raw literal519")
    private=[]
    for s,n in ret["PRIVATE"]+jc["CURRENT_PRIVATE"]:ret["named"](V(cur,s+".log"),n);private.append(n)
    need(set(private)==set(failure["currentPrivate"])and len(private)==4,"four actual named original private selectors")
    rg=ret["main"].__globals__;saved=rg["Path"];argv=sys.argv;buf=io.StringIO()
    try:
        rg["Path"]=lambda x:V(cur)if x in ("owner","proof")else Path(x);sys.argv=["verify-retained.py","--owner","owner","--proof","proof"]
        with redirect_stdout(buf):ret["main"]()
    finally:rg["Path"]=saved;sys.argv=argv
    need(buf.getvalue().encode()==cur.read("retained-guard.log"),"literal actual retained guard before original V1 failure")
    rr=strict(cur.read("retained-guard.log"));need(rr["r95"]["allRaw"]==r95["raw"] and rr["r95"]["currentRawDigestJoin"]==519 and rr["r95"]["markerCount"]==183 and rr["r95"]["actualTyped"]==115 and rr["r95"]["oldLiteral"]==404 and rr["actualSoftwareVulkanOnly"],"actual adjacent R95 and older historical proofs")
    need(not git("status","--porcelain","--untracked-files=all"),"no source mutation during pure supplement")
    result={"schema":"tria-r96-gpu-radial-archive-supplement-v1","normalizedObservedSource":N,"normalizedObservedTree":NT,"oldCanonical":C,"originalCorrectedHelper":CUR_HELPER,"actualDiagnosticHelper":DIAG_HELPER,"originalProviders":INPUTS,"originalOuterBytesPhysicallyRechecked":{k:z.originalOuterRechecked for k,z in zip(INPUTS,(old,cur,diag,official))},"originalAllMemberPins":{k:z.pins for k,z in zip(INPUTS,(old,cur,diag,official))},"sourceMaps":source,"currentOriginalFailurePreserved":True,"currentOriginalFrozenGuardStillFails":True,"failedGuardExact":R(cur.read("primary-guard.log")),"originalCorrectedOverallConclusion":"failure","diagnosticOriginalConclusion":"success","oldV4OriginalConclusion":"success","originalActualCurrentRaw":raw,"currentActualRawBytes":74762520,"actualDesiredCompileExit":0,"actualDesiredRuntimeExit":0,"actualCurrentTypedDenials":113,"oldNoCallPairsNotTyped":113,"current171Markers":marks,"oldCommon":370,"oldLiteralCrossRun":356,"prior14ExactChanged":recovered,"crossRunSpecificRgbBytes":468,"crossRunSpecificPixelOccurrences":156,"exactObservedForwardInverse":True,"summaryExactProjection8":summary_changed,"actualNew97":{n:raw[n]for n in sorted(set(raw)-set(p["raw"]))},"actualCurrentSummary":summ,"actualSameHostRawPairs":dr["currentRaw"],"actualSameHost28CompleteOldCurrentAndArchivedOldLiteral":True,"allCurrentOriginalMappedBakedExact":True,"retainedR95Actual519":r95["raw"],"retainedR95ActualTyped115":True,"retainedR95Actual183Markers":True,"actualCurrentPrivate4":private,"earlierHistoricalRetainedOnly":rr["historical"],"sameHostWitness":dr["hostWitness"],"causalClaim":False,"toleranceUsed":False,"nativeRuntimePerformedBySupplement":False,"softwareVulkanOnly":True,"laterEffectiveReleaseCarryForwardNotClaimed":True,"classification":"Scoped archive-only evidence reconciliation for exact observed native R96 GPU normalized source; original corrected provider failure immutable, no complete historical image byte-equality or universal causal/performance inference."}
    print(E(result).decode(),end="")
if __name__=="__main__":main()
