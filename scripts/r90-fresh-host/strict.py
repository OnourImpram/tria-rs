#!/usr/bin/env python3
"""R90 fresh Web exact canonical package/current SDK and literal previous controls; pure join, not producer."""
import hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve();OUT=ROOT/"dist/r90-combined-fresh-web";WASM=ROOT/"packages/tria-web/wasm";HERE=ROOT/"scripts/r90-fresh-host"
BASE="3701e887bccf1c54a2c3b54ec864ef1f61241652";BT="9ee55b6c62f4e7297ba75f91ece551bf264d0e8d"
CANON="5337bb2ba821b8ea66cd0ee1fd8272f80459ac28";CT="73d5fac380054c2809fd7327fca0712e61f3ec82"
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode();H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rd(p):return load(p.read_bytes())
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def direct(rev,n):return git("show",rev+":"+n)
def sha_file(p):return H(p.read_bytes())
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def prior(pins):
    qraw=(HERE/"prior-r89-scoped-pins.json").read_bytes();mraw=(HERE/"prior-r89-main-sdk-independent.json").read_bytes();sraw=(HERE/"prior-r89-supplement.json").read_bytes()
    need(M(qraw)==dict(bytes=66383,sha256="147d720290da02825633aeb25a59f6809e63a1c6c56f04b1db652c6f1adf0407")and M(mraw)==dict(bytes=44010,sha256="73730b787e47b943765f26eae3e8117f56b4957889b155f57d5c91f7ed3e78f0") and M(sraw)==pins["priorSupplement"],"exact admitted prior R89 actual compact and complete prior supplement")
    q=load(qraw);m=load(mraw);s=load(sraw)
    need(q["original"]==dict(bytes=6519448,sha256="75377421fb7df42d9ae2dcfbd9c90a734fe3816b188cb6c033dfd88a978c2a0c")and s["sourceOriginal"]==q["original"]and len(q["members"])==117 and s["actualIndependent"]==q["priorFreshIndependentReceipt"]==dict(bytes=1011307,sha256="553c9c27f158c233f1ec9c1e6cd5343cf6c60aa25fa23d8f71d642fe5df24017"),"actual prior V3 producer exact original and full independent identity")
    need(m["allExact"]and m["source"]==BASE and m["tree"]==BT and [m[k]for k in ("run","job","sdkTests","installedTests","installedTapBlocks","strictTypeFixtures","actualCanonicalPackageMembers")]==[52421923610,162159746083,829,461,61,53,70] and m["canonicalArchive"]==q["archive"]and m["canonicalReport"]==q["report"]and m["canonicalEmission"]==q["emission"]and m["actualFreshIndependentReceipt"]==q["priorFreshIndependentReceipt"]and m["actualFreshProvider"]["priorR89V1SharedFailureRetained"]and m["actualFreshProvider"]["priorR89V2SharedFailureRetained"]and m["actualFreshProvider"]["priorR89StudioV2ActualReused"],"exact distinct accepted prior main and genuine V3/recovered failed history")
    need(m["markerGroups"]==q["rawMarkerGroups"]and len(q["rawMarkerGroups"])==49 and len(q["witnesses"])==63 and len(q["strictTypes"])==53 and m["lessons"]==q["lessons"] and len(q["lessons"])==9 and s["priorStrict"]==q["strict"]and s["sourceNamesSha256"]==q["sourceTestNamesSha256"],"all exact prior raw/witness/type/lessons pins")
    old=load(direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json"));need(old==s["priorBinding"] and old["mode"]=="fresh_build"and len(old["inputs"]["files"])==364 and len(old["outputs"])==11,"exact prior complete accepted direct binding")
    need(all(H(direct(BASE,n))==h for n,h in {**old["inputs"]["files"],**old["outputs"]}.items()) and direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n"for n,h in sorted({**old["inputs"]["files"],**old["outputs"]}.items())).encode(),"all prior direct Web source/output/stamp")
    need(len(q["packageFiles"])==70 and len(q["generated"])==10 and all(M(direct(BASE,"packages/tria-web/"+n))==v for n,v in q["packageFiles"].items()if not n.startswith("dist/")),"all prior70 member map /40 direct package")
    need([dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in s["lessonObjects"]]==q["lessons"]and all(len(s["rawAbi"][k])==m["rawAbi"][k]["count"]and H(C(s["rawAbi"][k]))==m["rawAbi"][k]["sha256"]for k in s["rawAbi"]),"literal all nine old canonical lesson objects and exact previous raw ABI")
    return q,m,s,old
def source(pre=False):
    pins=rd(HERE/"source-pins.json");q,m,s,old=prior(pins);chain=pins["chain"]
    need(len(chain)==5 and chain[1]==["76c710779c18ab2c6422e6368e3d9e380597da2f","01f1acd021a6e6d751300c27456b980d553e7eff"] and chain[-2]==[CANON,CT]and chain[-1]==[BASE,BT],"exact documentation-only V2/normalized V1/preformat/canonical/accepted main chain")
    normalized=chain[0][0];need(git("show","-s","--format=%P","HEAD").decode().strip()==normalized,"exact helper sole normalized source parent")
    for i,(c,t)in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(git("show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact source ancestry")
    if pre:
        need(not git("status","--porcelain","--untracked-files=all"),"exact clean normalized source before one actual compile")
        for n,v in q["generated"].items():need(M((ROOT/n).read_bytes())==v==M(direct(BASE,n))==M(direct("HEAD",n)),"all ten inherited generated bytes untouched before current build")
    else:
        changed=git("diff","--name-only","HEAD").decode().splitlines();need(set(changed)<=set(q["generated"])and not git("ls-files","--others","--exclude-standard"),"only expected generated tracked mutations")
    need(set(git("diff","--name-only","--no-renames",BASE,normalized).decode().splitlines())==set(pins["sourcePins"]),"complete current normalized source delta")
    for n,v in pins["sourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(normalized,n)==direct("HEAD",n),"exact normalized source delta "+n)
    for n,v in pins["retainedSourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(BASE,n)==direct(normalized,n)==direct("HEAD",n),"exact retained prior source "+n)
    before=direct(BASE,"scripts/npm_consumer.py");after=(ROOT/"scripts/npm_consumer.py").read_bytes()
    marker=b"def check_packed_texture_metadata(";hook=b'        package_report["textureMetadataWitness"]=check_packed_texture_metadata(stage,consumer)\n        package_report["textureMetadataWitness"]["types"]=packed_types["r90-texture-metadata.types.ts"]\n';item=b',"r90-texture-metadata.types.ts"'
    need(after.count(marker)==after.count(hook)==after.count(item)==1,"exact one additive npm witness/tuple/hook")
    i=after.index(marker);e=re.search(rb"(?m)^def ",after[i+1:]);need(e is not None,"exact new canonical function boundary")
    need(after[i-1:i]==b"\n","exact additive separator before new witness");inv=(after[:i-1]+after[i+1+e.start():]).replace(hook,b"",1).replace(item,b"",1);need(inv==before,"all prior npm functions/hooks literally retained")
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    names={n for n,_ in project(rebuilding_web=True)};snap=input_snapshot(ROOT,names,"web");studio=input_snapshot(ROOT,names,"studio")
    need(snap==pins["web"]["snapshot"] and studio==pins["studio"],"exact complete current Web and Studio compiler input closures")
    need(all(H(direct(normalized,n))==h==H(direct("HEAD",n))for n,h in {**snap["files"],**studio["files"]}.items()),"every direct normalized compiler input")
    oldins=old["inputs"]["files"];now=snap["files"];delta=dict(added=sorted(set(now)-set(oldins)),removed=sorted(set(oldins)-set(now)),changed=sorted(n for n in set(now)&set(oldins)if now[n]!=oldins[n]));need(delta==pins["web"]["delta"],"literal compiler input delta")
    return q,m,s,old,pins,snap

def prior_v1(pins):
    rb=(HERE/"prior-r90-fresh-v1-independent.json").read_bytes();nb=(HERE/"prior-r90-native-independent.json").read_bytes()
    need(M(rb)==dict(bytes=215416,sha256="1fe200540a17ab22cdaa3daee0270882cec9cf3ec87e344644f0c4280b357c35")and M(nb)==dict(bytes=63036,sha256="091d64f4b15dd4e06b8db83418534176aa5023eb491e7f65dc14bc4283fdf8df")and pins["priorR90V1Independent"]==M(rb)and pins["priorR90NativeIndependent"]==M(nb),"exact independently admitted original partial and separate native")
    r=load(rb);native=load(nb);v=r["result"]
    need(r["allExact"]and r["crc"]==62 and len(r["members"])==62 and r["actual"]==dict(run=52436246849,job=162207927040,artifact=18108979582,helper="8cb423456eae79362e814c782fbbfd5aeda883d3",helperTree="7af8ff428871af5f905c388bb1c5259cc269c326",archive=dict(bytes=6460641,sha256="9a06c892e8244a98dd70b4a25bdb44036b17eb6f5bc66cf45ffb3f2c8bfc015d"),log=dict(bytes=2661171,sha256="91be8142dfcd424d1df8561f0a7ad3b3944014e55a2937e68554eb2b3fa717cd"),conclusion="failure"),"exact terminal V1 failure and authenticated original")
    need(v["allExact"]and v["sdkTests"]==837 and v["sdkPass"]==836 and v["sdkFail"]==1 and v["soleFailure"]==dict(test="every TypeScript block of the README compiles",file="packages/tria-web/test/readme.test.mjs",line=89,block=35,code="TS2304",span=[1,46],name="inspectableTexture") and v["installedTests"]==469 and v["installedTapBlocks"]==62 and v["strictTypeFixtures"]==54 and all(v[k]for k in ("all70","all30","all64Witnesses","all50RawMarkerGroups","allNineLessons","gpuStrictExecutedSuccessfully","studioStrictExecutedSuccessfully","webFreshCompileExecutedSuccessfully","canonicalPackExecutedSuccessfully","sourceSdkExecutedUnsuccessfully","oldV1FailureRetained"))and not any(v[k]for k in ("currentOwnerFocusedSourceStrictExecuted","currentOwnerHardJoinExecutedSuccessfully","currentGlobalStrictExecutedSuccessfully")),"all genuine V1 producer scopes, sole doc error and missing owner joins preserved")
    need(native["allExact"]and native["crc"]==34 and native["actual"]["run"]==52436246849 and native["actual"]["job"]==162207927380 and native["actual"]["artifact"]==18109901265 and native["actual"]["conclusion"]=="success"and native["result"]["actualTests"]==16,"separate current native actual success, never rerun")
    return r,v,native
E_PREFIX="dist/r90-combined-fresh-web/"
def load_prior_members(folder,r):
    f={}
    for p in sorted(folder.rglob("*")):
        need(not p.is_symlink(),"no symlink prior original")
        if p.is_file():
            n=p.relative_to(folder).as_posix();safe(n);need(p.resolve()==p,"regular prior member");f[n]=p.read_bytes()
        else:need(p.is_dir(),"only regular prior members")
    need(len(f)==62 and {n:M(b)for n,b in f.items()}==r["members"],"all62 exact uploaded prior V1 original and prior SDK/pack failure/raw")
    return f
def hydrate_v1(folder):
    q,m,ps,old,pins,snap=source(True);r,v,native=prior_v1(pins);f=load_prior_members(folder.resolve(),r)
    need(v["binding"]["inputs"]==snap and len(v["binding"]["outputs"])==11 and len(v["generated"])==10 and set(v["generated"])==set(q["generated"]),"prior actual generated compiler source identical current doc-only V2")
    raw=f[E_PREFIX+"sdk.log"].decode()
    need(f[E_PREFIX+"sdk.exit"]==b"1\n" and f[E_PREFIX+"sdk-tee.exit"]==b"0\n" and "ℹ tests 837"in raw and "ℹ pass 836"in raw and "ℹ fail 1"in raw and "block35.ts(1,46): error TS2304: Cannot find name 'inspectableTexture'."in raw,"literal original failed V1 source and no invented green")
    need(not OUT.exists(),"new isolated current evidence suite");OUT.mkdir(parents=True)
    copies={}
    for n,b in f.items():
        if not n.startswith(E_PREFIX):continue
        rel=n.removeprefix(E_PREFIX)
        if rel.startswith("sdk.") or rel.startswith("sdk-tee.") or rel.startswith("npm-consumer.") or rel.startswith("npm-consumer-tee.") or rel.startswith("npm/"):continue
        # sdk-emission is exact prior actual emission and is deliberately retained.
        dest=OUT/rel;need(not dest.exists(),"new prior raw copy");dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b);copies[rel]=M(b)
    need("sdk-emission.json"in copies and len(copies)==44,"all exact reusable prior strict/dependency/build/verify/notices/type emission and changed/raw hashes")
    for n,pin in v["generated"].items():
        b=f[n];need(M(b)==pin,"exact independently admitted old generated current V1 bytes");(ROOT/n).write_bytes(b)
    pkg=ROOT/"packages/tria-web";dest=pkg/"dist";need(not dest.exists(),"no new or preexisting local source emission")
    ar=f[E_PREFIX+"npm/tria-rs-web-1.0.0.tgz"];need(M(ar)==v["archive"],"exact V1 actual prior canonical archive")
    with tarfile.open(fileobj=__import__("io").BytesIO(ar),mode="r:gz")as tar:
        members={}
        for m0 in tar:
            safe(m0.name);need(m0.isfile()and m0.name.startswith("package/"),"prior canonical regular TAR")
            n=m0.name.removeprefix("package/");safe(n);need(n.casefold()not in {x.casefold()for x in members},"prior unique package member")
            b=tar.extractfile(m0).read();need(M(b)==v["packageMemberMap"][n],"exact V1 actual canonical member "+n);members[n]=M(b)
            if n.startswith("dist/"):
                p=pkg/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
            elif n.startswith("wasm/"):need(b==(pkg/n).read_bytes(),"actual generated hydrate exact")
            else:
                oldb=direct(pins["chain"][1][0],"packages/tria-web/"+n);need(b==oldb,"actual V1 canonical tracked source")
                if n!="README.md":need(b==(pkg/n).read_bytes(),"all other package tracked source unchanged")
                else:need(M((pkg/n).read_bytes())==dict(bytes=110035,sha256="88351413ec3faabd79f76a77d783d43c70ddc947ccb71b8a5f6674ab46824cc8")and M(b)==dict(bytes=109896,sha256="b2852f66d6bf1c40cbf6ba14ab73bc659f9990a29787faefc6e4c11e08310e43"),"literal approved documentation only")
    need(members==v["packageMemberMap"] and len(members)==70,"all70 prior exact canonical bytes")
    emission=rd(OUT/"sdk-emission.json");need(M((OUT/"sdk-emission.json").read_bytes())==v["emission"]and len(emission["sourceHashes"])==10 and len(emission["outputHashes"])==30 and all(sha_file(pkg/n)==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()),"all actual V1 source/emitted TS unchanged 10/30")
    _,_,_,_,_,snap2=source();need(snap2==snap and rd(WASM/"BUILD_BINDING.json")==v["binding"],"source closure unchanged after exact actual hydrate")
    receipt=dict(schema="tria-r90-fresh-v1-prior-reuse-v2",allExact=True,priorOrigin=r["actual"],priorIndependent=M((HERE/"prior-r90-fresh-v1-independent.json").read_bytes()),priorNativeIndependent=M((HERE/"prior-r90-native-independent.json").read_bytes()),priorWholeProviderFailureRetained=True,priorDocsError=v["soleFailure"],priorOriginal62Exact=True,priorScopedFreshWebCompileSuccess=True,priorGpuStrictSuccess=True,priorStudioStrictSuccess=True,priorStandaloneStrictSuccess=True,priorActualSourceEmissionReused=True,priorPackage70ReusedAsHistoricalSourceOnly=True,priorEmitted30Hydrated=True,priorGenerated10Hydrated=True,priorSdkFailureRetained=True,priorOwnerSkippedRetained=True,newWebCompile=False,newGpuStrict=False,newStudioStrict=False,newStandaloneStrict=False,newNativeRun=False,newSourceEmission=False,copiedRaw=copies,generated=v["generated"],binding=v["binding"],sourceParent=pins["chain"][0],sourceV1=pins["chain"][1])
    (OUT/"prior-v1-reuse.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps(dict(allExact=True,priorOriginal62Exact=True,copiedRaw=len(copies),generated=10,emitted=30,newBuild=False)))
def verify_reuse(pins):
    r,v,native=prior_v1(pins);reuse=rd(OUT/"prior-v1-reuse.json")
    need(reuse["allExact"] and reuse["priorOrigin"]==r["actual"] and reuse["priorIndependent"]==pins["priorR90V1Independent"] and reuse["priorNativeIndependent"]==pins["priorR90NativeIndependent"] and reuse["priorWholeProviderFailureRetained"]and reuse["priorOriginal62Exact"] and reuse["priorSdkFailureRetained"]and reuse["priorOwnerSkippedRetained"] and len(reuse["copiedRaw"])==44 and all(M((OUT/n).read_bytes())==p==r["members"][E_PREFIX+n]for n,p in reuse["copiedRaw"].items()),"exact original reusable raw receipts not a new runtime")
    need(all(reuse[k]for k in ("priorScopedFreshWebCompileSuccess","priorGpuStrictSuccess","priorStudioStrictSuccess","priorStandaloneStrictSuccess","priorActualSourceEmissionReused","priorEmitted30Hydrated","priorGenerated10Hydrated"))and not any(reuse[k]for k in ("newWebCompile","newGpuStrict","newStudioStrict","newStandaloneStrict","newNativeRun","newSourceEmission")),"all prior actual work truthfully reused")
    return r,v,reuse

def parse_sdk(text,count):
    lines=text.splitlines()
    for k,v in (("tests",count),("suites",0),("pass",count),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        prefix="ℹ "+k+" ";need([s for s in lines if s.startswith(prefix)]==[prefix+str(v)],"source exact outcome "+k)
    need(len(re.findall(r"^[ \t]*✔ ",text,re.M))==count,"all exact source SDK pass rows")
    return lines
def parse_tap(text,counts):
    lines=text.splitlines();need(lines.count("TAP version 13")==len(counts),"exact installed TAP blocks")
    for k in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        expect=counts if k in ("tests","pass") else [0]*len(counts);prefix="# "+k+" "
        need([s for s in lines if s.startswith(prefix)]==[prefix+str(n) for n in expect],"exact installed outcome "+k)
    need([s for s in lines if re.fullmatch(r"1\.\.\d+",s)]==["1.."+str(n) for n in counts] and lines.count("Packed strict declarations passed: Bundler")==lines.count("Packed strict declarations passed: NodeNext")==1,"exact installed TAP plans and both declaration modes")
    return lines
def parse_lessons(text,prior_lessons):
    result=[];dec=json.JSONDecoder();scopes=[x["scope"] for x in prior_lessons]
    for m in re.finditer(r'(?m)^\{\n  "scope": ',text):
        x,_=dec.raw_decode(text[m.start():])
        if x.get("scope") in scopes:result.append(x)
    need([x["scope"] for x in result]==scopes,"exact nine actual canonical lessons")
    return result
def current_emission(pins):
    pkg=ROOT/"packages/tria-web";version=subprocess.check_output(["node",str(pkg/"node_modules/typescript/bin/tsc"),"--version"],cwd=ROOT).decode().strip()
    need(version=="Version 6.0.2","one actual pinned compiler")
    src={}
    for p in sorted((pkg/"src").rglob("*.ts")):
        n=p.relative_to(pkg).as_posix();data=p.read_bytes()
        need(not p.is_symlink() and data==direct("HEAD","packages/tria-web/"+n),"actual direct TS source "+n);src[n]=H(data)
    need(len(src)==10,"exact source TS inventory")
    expected={"dist/"+n.removeprefix("src/").removesuffix(".ts")+suffix for n in src for suffix in (".js",".js.map",".d.ts")}
    paths={p.relative_to(pkg).as_posix() for p in (pkg/"dist").rglob("*") if p.is_file()}
    need(paths==expected and len(paths)==30,"actual emitted30 inventory")
    output={}
    for n in sorted(paths):
        p=pkg/n;need(not p.is_symlink() and p.resolve()==p,"safe emission "+n);output[n]=sha_file(p)
    for n in src:
        stem=n.removeprefix("src/").removesuffix(".ts");m=rd(pkg/("dist/"+stem+".js.map"))
        need(m["file"]==Path(stem).name+".js" and m["sources"]==["../"+n] and (m["mappings"]=="" if stem=="types" else bool(m["mappings"])),"exact emitted source maps")
    need(all(sha_file(pkg/n)==h for n,h in pins["sdkPackage"].items()),"exact current product package source pins")
    return dict(scope="Actual pinned TypeScript source emission before isolated canonical npm pack",compiler=version,sourceHashes=src,outputHashes=output)
def pcd_rows(lines,tap):
    # Independently recover only a split healthy PCD marker at the literal
    # reporter boundary. Every raw log is retained and digested separately.
    lead="# "if tap else "";prefix=lead+"R89_PCD_EXPORT_WEB ";limit=65536+len(lead)
    tails=re.compile(r'[0-9a-f]+","glb":"[0-9a-f]+"}')
    rows=[];objects=[];splits=[];i=0
    while i<len(lines):
        line=lines[i]
        if not line.startswith(prefix):
            if line.startswith(lead):need(tails.fullmatch(line[len(lead):]) is None,"orphan PCD continuation")
            i+=1;continue
        x=line[len(prefix):];need(len(x)<=100000,"bounded PCD marker payload")
        if len(line.encode())==limit and '"case":"healthy"' in x:
            need(x.count('"frame":"')==1 and ',"glb":"' not in x,"exact scoped PCD healthy continuation")
            first=x.split('"frame":"',1)[1];need(re.fullmatch(r"[0-9a-f]+",first) and len(first)<61440,"exact partial healthy frame")
            need(i+1<len(lines) and lines[i+1].startswith(lead),"immediate PCD continuation")
            y=lines[i+1][len(lead):];need(len(lines[i+1].encode())<limit and tails.fullmatch(y),"exact continuation hex and GLB closure")
            x+=y;i+=1;splits.append(load(x)["entry"])
        obj=load(x)
        if obj["case"]=="healthy":need(len(obj["frame"])==61440 and re.fullmatch(r"[0-9a-f]+",obj["frame"])and re.fullmatch(r"[0-9a-f]+",obj["glb"]),"full healthy PCD raw RGBA/GLB")
        rows.append(x);objects.append(obj);i+=1
    need(len(rows)==8 and splits in ([],["CPU","GPU-capable CPU"]),"complete eight decoded PCD raw rows and only actual healthy continuations")
    return rows,objects
def binary_exports(b):
    need(b[:8]==b"\0asm\1\0\0\0","actual WASM binary header")
    def leb(i,e):
        v=0
        for sh in range(0,35,7):
            need(i<e,"bounded wasm uleb");x=b[i];i+=1;v|=(x&127)<<sh
            if x<128:need(v<=0xffffffff,"bounded u32");return v,i
        raise ValueError("uleb overflow")
    i=8;rows=[];found=False
    while i<len(b):
        k=b[i];n,j=leb(i+1,len(b));end=j+n;need(end<=len(b),"complete WASM section")
        if k==7:
            need(not found,"one exact WASM export section");found=True;c,j=leb(j,end)
            for _ in range(c):
                n,j=leb(j,end);need(j+n<end,"actual export name");name=b[j:j+n].decode();j+=n;k0=b[j];j+=1;_,j=leb(j,end);need(k0<5,"valid export kind")
                if name.startswith("triaengine_"):rows.append([name,("function","table","memory","global","tag")[k0]])
            need(j==end and len(rows)==len({x[0]for x in rows}),"complete exact unique export entries")
        i=end
    need(found,"actual exports section")
    return sorted(rows)
def raw_exports(prior,stem):
    old=prior["rawAbi"][stem];add=[["triaengine_texture_metadata_snapshot","function"]];pub=binary_exports((WASM/(stem+"_bg.wasm")).read_bytes())
    need(len(old)==(189 if stem.endswith("_gpu")else 163) and pub==sorted(old+add)and len(pub)==len(old)+1,"only exact one additive new raw native interface both entries")
    d=(WASM/(stem+".d.ts")).read_bytes();need(d.count(b"  texture_metadata_snapshot(id: number): Uint32Array;")==1,"literal raw fixed metadata declaration")
    for suff in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suff)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suff)
        need(b"texture_metadata_snapshot"in b and b"texture_metadata_snapshot"not in oldb,"only new raw binding source name "+stem+suff)
        for n in (b"texture_pixel_snapshot",b"texture_size",b"texture_region",b"export_geometry_pcd",b"node_visibility_snapshot",b"recompute_geometry_tangents",b"geometry_closest_surface_point",b"pick_draw_surface_hits"):
            # The historical texture region API has a different raw spelling;
            # require literal retention when the prefix really existed.
            if n in oldb:need(n in b,"retained old binding "+stem+suff+str(n))
        for n in (b"model_action_snapshot",b"model_authored_camera_snapshot"):need((n in b)==(n in oldb)==stem.endswith("_gpu"),"asset-only raw API retained")
    return dict(count=len(pub),sha256=H(C(pub)),added=add)
def post():
    q,m,ps,old,pins,snap=source();v1,prev,reuse=verify_reuse(pins);studio=rd(OUT/"studio-reused-v1.json");binding=rd(WASM/"BUILD_BINDING.json")
    need(studio["priorOrigin"]["run"]==52436246849 and studio["priorOrigin"]["job"]==162207927040 and studio["priorOrigin"]["artifact"]==18109711871 and studio["priorOrigin"]["wholeConclusion"]=="failure" and studio["priorOrigin"]["actualStudioHardJoin"]=="success" and studio["studioInputCount"]==282 and studio["studioInputSha256"]==pins["studio"]["sha256"] and all(studio[k]for k in ("all491PriorMembersExact","all490PriorManifestRowsExact","all461PriorRawExact","all282StudioInputsLiteralV1V2Current","all10PriorStudioStrictFilesExact","sourceOnlyReuseOfActualPriorScope"))and not any(studio[k]for k in ("newStudioBuild","newNativeObservation","newBrowserObservation","newStudioStrictRun")),"exact prior actual Studio proof source-bound reuse, mandatory independent post hard join")
    need(binding==prev["binding"],"current doc-only source exactly reuses actual V1 compiler binding")
    need(binding["mode"]=="fresh_build"and binding["kind"]=="web"and binding["inputs"]==snap and len(binding["outputs"])==11 and set(binding["outputs"])==set(old["outputs"]),"actual one fresh compiler binding both modules")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ")and binding["tools"]["cargo"].startswith("cargo 1.101.0 ")and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105"and binding["options"]["contract"]==old["options"]["contract"],"actual pinned tools and exact established build contract")
    need(all(sha_file(ROOT/n)==v for n,v in binding["outputs"].items()),"all actual generated and license bytes")
    need((WASM/"SOURCES.sha256").read_bytes()=="".join(f"{v}  {n}\n"for n,v in sorted({**snap["files"],**binding["outputs"]}.items())).encode(),"exact complete current Web source/output stamp")
    gen={p.relative_to(ROOT).as_posix():M(p.read_bytes())for p in WASM.iterdir()};need(len(gen)==10 and set(gen)==set(q["generated"]),"exact ten current generated inventory")
    need(gen==prev["generated"],"all ten actual V1 generated outputs reused byte exact");changed=sorted(n for n in gen if gen[n]!=q["generated"][n]);need(set(changed)==set(gen)==set((OUT/"changed.txt").read_text().splitlines())and {n:h for h,n in (x.split("  ",1)for x in (OUT/"wasm.sha256").read_text().splitlines())}=={Path(n).name:v["sha256"]for n,v in gen.items()},"all ten current regenerated bytes actually changed and complete current digest")
    for n in ("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","gpu-clippy","standalone-fmt","standalone-clippy","studio-fmt","studio-clippy","studio-wasm-clippy"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n"and (OUT/(n+".log")).is_file(),"genuine actual strict/build/producer process and tee "+n)
    for n in ("build","verify"):
        ls=(OUT/(n+".log")).read_text().splitlines();need(ls.count("Fresh Web binding matches current sources and both module output inventories.")==1 and ls.count(f"Bound {len(snap['files'])} source files and 11 generated files")==1,"actual fresh build and independent current binding verify "+n)
    need((OUT/"dependency-commands.txt").read_text().splitlines()==["cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml","cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}","cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact locked dependency commands")
    need((OUT/"studio-check-commands.txt").read_text().splitlines()==["cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check","cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings","cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings"],"actual exact Studio strict all targets plus WASM")
    need((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"actual unchanged notices")
    abi={n:raw_exports(ps,n)for n in ("tria_wasm","tria_wasm_gpu")}
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();sl=parse_sdk(src,837);counts=[x["tests"]for x in q["installedTap"]]+[8];need(len(counts)==62 and sum(counts)==469,"exact installed counts");ml=parse_tap(npm,counts)
    names=[m0[1]for line in sl if (m0:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))];new=[n for n in names if re.fullmatch(r"(?:CPU|GPU-capable CPU): R90 .+",n)];need(len(names)==837 and len(new)==8 and H(C([n for n in names if n not in new]))==q["sourceTestNamesSha256"],"all829 prior named source plus eight genuine new named")
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm);need(len(blocks)==62,"all62 actual installed TAP")
    named=[]
    for b,c in zip(blocks,counts,strict=True):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",b);need(len(ns)==c and [int(v.split()[1])for v in ns]==list(range(1,c+1))and not re.search(r"(?m)^not ok ",b),"all actual packed named tests")
        named.append(dict(tests=c,namedSha256=H("\n".join(ns).encode())))
    need(named[:61]==q["installedTap"] and named==prev["installedTap"] and names==prev["sourceTestNames"],"all prior61 plus V1 exact names; sole README now green")
    rp=OUT/"npm/web-package-report.json";ar=OUT/"npm/tria-rs-web-1.0.0.tgz";rep=rd(rp)
    need(rep["archive"]==ar.name and rep["archiveBytes"]==ar.stat().st_size and rep["archiveSha256"]==sha_file(ar)and rep["name"]=="@tria-rs/web"and rep["version"]=="1.0.0"and rep["toolchain"]["typescript"]=="Version 6.0.2"and rep["toolchain"]["node"]=="v24.22.3"and rep["toolchain"]["npm"]=="11.19.1","actual current canonical pack/toolchain")
    rows={x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in rep["files"]};need(len(rows)==len(rep["files"])==70 and set(rows)==set(q["packageFiles"]),"exact retained canonical member names")
    packed={}
    with tarfile.open(ar,"r:gz")as tar:
        for f in tar:
            safe(f.name);need(f.isfile()and f.name.startswith("package/"),"only regular canonical TAR member");n=f.name.removeprefix("package/");safe(n);need(n not in packed and n.casefold()not in {x.casefold()for x in packed},"unique canonical member")
            b=tar.extractfile(f).read();need(len(b)==f.size and M(b)==rows[n] and b==(ROOT/"packages/tria-web"/n).read_bytes(),"exact current canonical packed bytes "+n)
            packed[n]=M(b)
    need(packed==rows and rep["unpackedBytes"]==sum(x["bytes"]for x in packed.values()),"all70 exact canonical packed rows")
    emission=rd(OUT/"sdk-emission.json");need(emission==current_emission(pins) and all(packed[n]["sha256"]==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()),"actual 30 emitted outputs and 10 direct TS inputs exact canonical package")
    delta=sorted(n for n,v in packed.items()if v!=q["packageFiles"][n]);need(set(delta)==set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/types.d.ts"}|{n.removeprefix("packages/tria-web/")for n in changed},"exact canonical package delta only three source/four emission/ten generated")
    need({n for n in packed if packed[n]!=prev["packageMemberMap"][n]}=={"README.md"},"V2 new canonical pack differs from actual V1 ONLY approved README")
    need(M((OUT/"sdk-emission.json").read_bytes())==prev["emission"],"literal actual prior source emission reused")
    w={k:v for k,v in rep.items()if k.endswith("Witness")};need({k:H(C(v))for k,v in w.items()}==prev["witnesses"],"all64 prior V1 actual canonical witnesses exactly retained");need(len(w)==64 and {k:H(C(v))for k,v in w.items()if k!="textureMetadataWitness"}==q["witnesses"],"all63 exact previous witness semantic objects")
    types={k:v["types"]for k,v in w.items()if "types"in v};need(len(types)==54 and {k:v for k,v in types.items()if k!="textureMetadataWitness"}==q["strictTypes"]and types["textureMetadataWitness"]["fixtureSha256"]==sha_file(ROOT/"packages/tria-web/test/r90-texture-metadata.types.ts")and all(v["resolutions"]==["Bundler","NodeNext"]for v in types.values()),"all54 actual strict declaration fixtures in both modes")
    for name,pin in q["rawMarkerGroups"].items():
        if name=="R89_PCD_EXPORT_WEB":a,_=pcd_rows(sl,False);b,_=pcd_rows(ml,True)
        else:a=[x[len(name)+1:]for x in sl if x.startswith(name+" ")];b=[x[len(name)+3:]for x in ml if x.startswith("# "+name+" ")]
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"all49 literal prior logical raw groups "+name)
    tag="R90_TEXTURE_META_WEB";a=[x[len(tag)+1:]for x in sl if x.startswith(tag+" ")];b=[x[len(tag)+3:]for x in ml if x.startswith("# "+tag+" ")];need(a==b and len(a)==8 and [load(x)for x in a]==w["textureMetadataWitness"]["cases"]==prev["currentOwnerActualRows"] and dict(count=len(a),**M("\n".join(a).encode()))==prev["rawMarkerGroups"][tag],"all8 current actual source/installed complete literal raw rows")
    owner=rd(OUT/"texture-metadata/texture-metadata-join.json");need(all(owner[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","priorWholeProviderFailureRetained","bothCpuAndAssetEntries","constantSizeOwnedMetadata","oneRawCallPerQuery","oneFreshProducer"))and not owner["repeatFocusedSourceRuntime"]and owner["currentCanonicalWitness"]==w["textureMetadataWitness"]and owner["source"]["witnesses"]==owner["installed"]["witnesses"]==w["textureMetadataWitness"]["cases"]and owner["strictModes"]==["Bundler","NodeNext"]and set(owner["strictSource"])=={"Bundler","NodeNext"},"mandatory current SDK owner proof, two source and two installed strict modes")
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(owner[k]==M((OUT/n).read_bytes()),"one actual current producer "+k)
    inv=H(C([[n,v["sha256"]]for n,v in sorted(packed.items())]));lessons=parse_lessons(npm,ps["lessonObjects"])
    oldw={n:q["packageFiles"]["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi};curw={n:packed["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi}
    for cur,prev in zip(lessons,ps["lessonObjects"],strict=True):
        need(cur["archiveSha256"]==rep["archiveSha256"] and cur["inventoryBefore"]==cur["inventoryAfter"]==inv and cur["packageMembers"]==70,"actual one current canonical package learning identity")
        norm=json.loads(json.dumps(cur));norm["archiveSha256"]=prev["archiveSha256"];norm["inventoryBefore"]=norm["inventoryAfter"]=prev["inventoryBefore"]
        if "wasmSha256"in prev.get("witness",{}):
            stem=next(n for n,h in oldw.items()if h==prev["witness"]["wasmSha256"]);need(norm["witness"]["wasmSha256"]==curw[stem],"actual current lesson module");norm["witness"]["wasmSha256"]=oldw[stem]
        need(norm==prev,"all prior nine lesson semantics literal apart from current exact package/module identity")
    receipt=dict(scope="R90 actual V1 CPU/GPU Web producer reuse; V2 current full source SDK, canonical npm package and owner strict, exact prior retained controls",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=837,installedTests=469,installedTapBlocks=62,installedTypeFixtures=54,resolutions=["Bundler","NodeNext"],retainedWitnesses=63,retainedRawMarkerGroups=49,all64Witnesses=True,all50RawMarkerGroups=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=delta,archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(rp),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons],allNinePriorLessonSemanticsExact=True,priorR89AcceptedMainIndependentReceipt=M((HERE/"prior-r89-main-sdk-independent.json").read_bytes()),priorR89FreshV3ActualReceipt=q["priorFreshIndependentReceipt"],priorR89FreshV1V2FailuresRetained=True,priorR90OldWholeProviderFailureRetained=True,priorR90SdkOldScopedActualRetained=True,textureMetadataOwner=M((OUT/"texture-metadata/texture-metadata-join.json").read_bytes()),priorR90V1WholeFailureRetained=True,priorR90V1FreshWebActualReused=True,priorR90V1GpuStrictActualReused=True,priorR90V1StudioStrictActualReused=True,priorR90V1StandaloneStrictActualReused=True,priorR90V1SourceEmissionActualReused=True,priorR90V1NativeActualRetained=True,priorR90V1StudioActualReused=True,studioReuseReceipt=M((OUT/"studio-reused-v1.json").read_bytes()),priorR90V1ReuseReceipt=M((OUT/"prior-v1-reuse.json").read_bytes()),priorR90V1IndependentReceipt=pins["priorR90V1Independent"],priorR90NativeIndependentReceipt=pins["priorR90NativeIndependent"],newGpuStrictRunExecuted=False,newStudioStrictRunExecuted=False,newStandaloneStrictRunExecuted=False,newSourceEmissionExecuted=False,newNativeRunExecuted=False,studioOwnerSeparateHardJoinRequired=True,newFreshWebCompile=False,newCanonicalPack=True,newSdkRuntime=True,allExact=True)
    dest=OUT/"strict-receipt.json";need(not dest.exists(),"never replace actual strict receipt");dest.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps(receipt,sort_keys=True))
def main():
    mode=sys.argv[1]if len(sys.argv)>1 else ""
    if mode=="pre":
        *_,snap=source(True);print(json.dumps(dict(allExact=True,inputCount=len(snap["files"]),inputSha256=snap["sha256"])))
    elif mode=="hydrate-v1" and len(sys.argv)==3:hydrate_v1(Path(sys.argv[2]))
    elif mode=="post":post()
    else:raise ValueError("expected pre/hydrate-v1/post")
if __name__=="__main__":main()
