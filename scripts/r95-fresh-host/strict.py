#!/usr/bin/env python3
"""R95 fresh Web exact canonical package/current SDK and literal previous controls; pure join, not producer."""
import hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve();OUT=ROOT/"dist/r95-combined-fresh-web";WASM=ROOT/"packages/tria-web/wasm";HERE=ROOT/"scripts/r95-fresh-host"
BASE="0731e1a952ef822f22d5fb06f9b22034133d00d1";BT="fba0c244d55cec7f75e333a726ad1a1f27dfd27b"
V1="e0ac98b310f71cc1a9965a564c9c57d208a52043";V1T="fbc1d1b15370dd1ee43030f994654a14009f5b40"
V2="7d15aded588f780d98c9562ab13826fd7a444203";V2T="c26c92f4cf0bc4837676e65caf8d18ca364766fb"
CANON="d1d0e15deef285e73ecb1634e075e166db0b77f2";CT="b51b12e7bb92079ed8352d8c01a7ec896a3c7f57"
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
def parents(b):return [x[7:].decode()for x in b.split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def sha_file(p):return H(p.read_bytes())
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def prior(pins,read_archive=True):
    qraw=(HERE/"prior-r94-scoped-pins.json").read_bytes();mraw=(HERE/"prior-r94-main-sdk-independent.json").read_bytes()
    need(M(qraw)==dict(bytes=130265,sha256="2aac63c423bee68988e9321e6c30f6c45c5601e14ad35c7db05922995b072353")and M(mraw)==dict(bytes=36353,sha256="4cea28f35efe38e51f9b6c43dcfad9f33e0ff918da3ca91f0a93ae067f929797"),"exact prior R94 current independent and accepted main receipts")
    q=load(qraw);m=load(mraw);old=load(direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json"))
    need(m["allExact"]and m["source"]==BASE and m["tree"]==BT and m["mode"]=="main"and [m[k]for k in ("run","job","sdkTests","installedTests","installedTapBlocks","strictTypeFixtures","actualCanonicalPackageMembers")]==[52562774195,162634077490,899,531,70,60,70]and m["canonicalArchive"]==q["archive"] and m["canonicalReport"]==q["report"] and m["canonicalEmission"]==q["emission"]and m["actualFreshIndependentReceipt"]==q["independentReceipt"]and m["actualFreshProvider"]==q["origin"] and all(m[k]for k in ("priorR92OrdinaryV1SixNativeClippyFailuresRetained","priorR94OldV1FailureRetained","priorR94OldV2ActualSuccess","priorR94FreshV1OriginalWholeFailureRetained","priorR94FreshV2ActualSuccess","priorGpuStrictActualReused")),"exact accepted main actual retained provenance")
    need(m["markerGroups"]==q["rawMarkerGroups"]and len(q["rawMarkerGroups"])==58 and len(q["witnesses"])==72 and len(q["strictTypes"])==60 and m["lessons"]==q["lessons"]and len(q["lessons"])==9 and q["sourceTestNamesSha256"]==m["sourceNamedSha256"]and q["installedTap"]==m["installedTap"]and q["rawAbi"]==m["rawAbi"],"all prior actual raw/witness/types/lessons")
    need(old==q["binding"]and old["mode"]=="fresh_build"and len(old["inputs"]["files"])==390 and len(old["outputs"])==11 and all(H(direct(BASE,n))==h for n,h in {**old["inputs"]["files"],**old["outputs"]}.items()),"exact accepted prior full source/output binding")
    need(direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n"for n,h in sorted({**old["inputs"]["files"],**old["outputs"]}.items())).encode(),"exact prior source stamp")
    need(len(q["packageFiles"])==70 and len(q["generated"])==10 and all(M(direct(BASE,"packages/tria-web/"+n))==v for n,v in q["packageFiles"].items()if not n.startswith("dist/")),"all prior direct tracked canonical package source/generated")
    abi={n:binary_exports(direct(BASE,"packages/tria-web/wasm/"+n+"_bg.wasm"))for n in ("tria_wasm","tria_wasm_gpu")}
    need(all(len(v)==q["rawAbi"][k]["count"]and H(C(v))==q["rawAbi"][k]["sha256"]for k,v in abi.items()),"exact actual previous raw exports")
    s=dict(rawAbi=abi)
    if read_archive:
        from prior_archive import members,verify_scope
        p=Path(os.environ["RUNNER_TEMP"])/"r95-prior-web-original";f=members(p)
        v=verify_scope(ROOT,BASE,BASE,f,q)
        need(v["pkg"]==q["packageFiles"]and v["inv"]==q["strictReceipt"]["installedInventorySha256"] and m["canonicalPackageMapSha256"]==H(C(v["pkg"])),"all109 original expanded archive members,70 package and accepted main canonical inventory")
        lessons=parse_lessons(f["dist/r94-combined-fresh-web/npm-consumer.log"].decode(),q["lessons"])
        need([dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons]==q["lessons"],"all9 actual prior lesson objects")
        s["lessonObjects"]=lessons
    return q,m,s,old
def source(pre=False,read_archive=True):
    pins=rd(HERE/"source-pins.json");q,m,s,old=prior(pins,read_archive);chain=pins["chain"]
    need(len(chain)==6 and chain[-4:]==[[CANON,CT],[V2,V2T],[V1,V1T],[BASE,BT]],"exact normalized/preformat/V3/V2/V1/accepted main chain")
    normalized=chain[0][0];need(parents(git("cat-file","commit","HEAD"))==[normalized],"exact helper sole normalized source parent")
    for i,(c,t)in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(parents(git("cat-file","commit",c))==[chain[i+1][0]],"exact source ancestry")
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
    hooks=(b'        package_report["vertexAttributeRangeWitness"]=check_packed_vertex_attribute_range(stage,consumer)\n',b'        package_report["vertexAttributeRangeWitness"]["types"]=packed_types["r95-vertex-attribute-range.types.ts"]\n',b'        package_report["xyzImportWitness"]=check_packed_xyz_import(stage,consumer)\n',b'        package_report["xyzImportWitness"]["types"]=packed_types["r95-xyz-import.types.ts"]\n')
    items=(b',"r95-vertex-attribute-range.types.ts"',b',"r95-xyz-import.types.ts"')
    a,b=(after.index(v)for v in (b"def check_packed_vertex_attribute_range(",b"def main():"))
    need(H(after[a:b])=="8c3fab2447bc422d65dc5a213cc297c399bcff45949f5908f1dae848aaacf12b"and all(after.count(v)==1 for v in (*hooks,*items)),"exact additive SDK/XYZ npm owners and type hooks")
    inv=after[:a]+after[b:]
    for v in (*hooks,*items):inv=inv.replace(v,b"",1)
    need(inv==before,"literal inverse all prior npm consumer")
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    names={n for n,_ in project(rebuilding_web=True)};snap=input_snapshot(ROOT,names,"web");studio=input_snapshot(ROOT,names,"studio")
    need(snap==pins["web"]["snapshot"] and studio==pins["studio"],"exact complete current Web and Studio compiler input closures")
    need(all(H(direct(normalized,n))==h==H(direct("HEAD",n))for n,h in {**snap["files"],**studio["files"]}.items()),"every direct normalized compiler input")
    oldins=old["inputs"]["files"];now=snap["files"];delta=dict(added=sorted(set(now)-set(oldins)),removed=sorted(set(oldins)-set(now)),changed=sorted(n for n in set(now)&set(oldins)if now[n]!=oldins[n]));need(delta==pins["web"]["delta"],"literal compiler input delta")
    return q,m,s,old,pins,snap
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
    old=prior["rawAbi"][stem];add=[["triaengine_geometry_attribute_range","function"],["triaengine_import_xyz","function"]];pub=binary_exports((WASM/(stem+"_bg.wasm")).read_bytes())
    need(len(old)==(196 if stem.endswith("_gpu")else 170)and pub==sorted(old+add)and len(pub)==len(old)+2,"exact two additive public raw WASM exports both entries")
    d=(WASM/(stem+".d.ts")).read_bytes();need(d.count(b"  geometry_attribute_range(id: number, attribute: number, first_vertex: number, vertex_count: number, max_bytes: number): Float32Array;")==1 and d.count(b"  import_xyz(bytes: Uint8Array): number;")==1,"exact two additive raw declarations")
    for suff in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suff)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suff)
        need(all(n in b and n not in oldb for n in (b"geometry_attribute_range",b"import_xyz")),"two new raw binding names "+stem+suff)
        for n in (b"texture_material_uses",b"export_geometry_ply_edges",b"update_geometry_colors_range",b"replace_node_part_binding",b"export_geometry_stl_magics",b"node_part_bindings_snapshot",b"texture_metadata_snapshot",b"node_geometries",b"node_materials",b"node_draw_layer_masks",b"texture_pixel_snapshot",b"texture_size",b"texture_region",b"export_geometry_pcd",b"node_visibility_snapshot",b"recompute_geometry_tangents",b"geometry_closest_surface_point",b"pick_draw_surface_hits"):
            if n in oldb:need(n in b,"retained old raw binding "+stem+suff+str(n))
        for n in (b"model_action_snapshot",b"model_authored_camera_snapshot"):need((n in b)==(n in oldb)==stem.endswith("_gpu"),"asset-only raw API retained")
    return dict(count=len(pub),sha256=H(C(pub)),added=add)
def post():
    q,m,ps,old,pins,snap=source();binding=rd(WASM/"BUILD_BINDING.json")
    need(binding["mode"]=="fresh_build"and binding["kind"]=="web"and binding["inputs"]==snap and len(binding["outputs"])==11 and set(binding["outputs"])==set(old["outputs"]),"actual one fresh compiler binding both modules")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ")and binding["tools"]["cargo"].startswith("cargo 1.101.0 ")and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105"and binding["options"]["contract"]==old["options"]["contract"],"actual pinned tools and exact established build contract")
    need(all(sha_file(ROOT/n)==v for n,v in binding["outputs"].items()),"all actual generated and license bytes")
    need((WASM/"SOURCES.sha256").read_bytes()=="".join(f"{v}  {n}\n"for n,v in sorted({**snap["files"],**binding["outputs"]}.items())).encode(),"exact complete current Web source/output stamp")
    gen={p.relative_to(ROOT).as_posix():M(p.read_bytes())for p in WASM.iterdir()};need(len(gen)==10 and set(gen)==set(q["generated"]),"exact ten current generated inventory")
    changed=sorted(n for n in gen if gen[n]!=q["generated"][n]);need(set(changed)==set(gen)==set((OUT/"changed.txt").read_text().splitlines())and {n:h for h,n in (x.split("  ",1)for x in (OUT/"wasm.sha256").read_text().splitlines())}=={Path(n).name:v["sha256"]for n,v in gen.items()},"all ten current regenerated bytes actually changed and complete current digest")
    for n in ("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","gpu-clippy","standalone-fmt","standalone-clippy"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n"and (OUT/(n+".log")).is_file(),"genuine actual strict/build/producer process and tee "+n)
    for n in ("build","verify"):
        ls=(OUT/(n+".log")).read_text().splitlines();need(ls.count("Fresh Web binding matches current sources and both module output inventories.")==1 and ls.count(f"Bound {len(snap['files'])} source files and 11 generated files")==1,"actual fresh build and independent current binding verify "+n)
    need((OUT/"dependency-commands.txt").read_text().splitlines()==["cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml","cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}","cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact locked dependency commands")
    need((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"actual unchanged notices")
    abi={n:raw_exports(ps,n)for n in ("tria_wasm","tria_wasm_gpu")}
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();sl=parse_sdk(src,915);counts=[x["tests"]for x in q["installedTap"]]+[8,8];need(len(counts)==72 and sum(counts)==547,"exact installed counts");ml=parse_tap(npm,counts)
    names=[m0[1]for line in sl if (m0:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))];new=[n for n in names if re.fullmatch(r"(?:CPU|GPU-capable CPU): R95 .+",n)];need(len(names)==915 and len(new)==16 and H(C([n for n in names if n not in new]))==q["sourceTestNamesSha256"],"all899 prior named source plus sixteen genuine new named")
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm);need(len(blocks)==72,"all72 actual installed TAP")
    named=[]
    for b,c in zip(blocks,counts,strict=True):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",b);need(len(ns)==c and [int(v.split()[1])for v in ns]==list(range(1,c+1))and not re.search(r"(?m)^not ok ",b),"all actual packed named tests")
        named.append(dict(tests=c,namedSha256=H("\n".join(ns).encode())))
    need(named[:70]==q["installedTap"],"all prior70 exact actually named packed outcomes")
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
    delta=sorted(n for n,v in packed.items()if v!=q["packageFiles"][n]);need(set(delta)==set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/types.d.ts","dist/views.d.ts","dist/views.js","dist/views.js.map"}|{n.removeprefix("packages/tria-web/")for n in changed},"exact canonical package delta only exact owner source, seven changed emitted and ten generated")
    w={k:v for k,v in rep.items()if k.endswith("Witness")};neww={"vertexAttributeRangeWitness","xyzImportWitness"}
    need(len(w)==74 and {k:H(C(v))for k,v in w.items()if k not in neww}==q["witnesses"],"all72 prior witness objects literal")
    types={k:v["types"]for k,v in w.items()if "types"in v};need(len(types)==62 and {k:v for k,v in types.items()if k not in neww}==q["strictTypes"] and all(v["resolutions"]==["Bundler","NodeNext"]for v in types.values()),"all62 strict fixtures in both modes")
    for k,n in (("vertexAttributeRangeWitness","r95-vertex-attribute-range.types.ts"),("xyzImportWitness","r95-xyz-import.types.ts")):
        need(types[k]["fixtureSha256"]==sha_file(ROOT/"packages/tria-web/test"/n),"exact frozen strict type fixture "+n)
    from prior_archive import rows as logical_rows
    for name,pin in q["rawMarkerGroups"].items():
        a,b=logical_rows(sl,name,False),logical_rows(ml,name,True)
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"all58 previously actual logical marker groups literal, including R89 split and R94 scoped transport "+name)
    for tag,key in (("R95_VERTEX_RANGE_WEB","vertexAttributeRangeWitness"),("R95_XYZ_WEB","xyzImportWitness")):
        a,b=logical_rows(sl,tag,False),logical_rows(ml,tag,True);cur=w[key]
        need(a==b and len(a)==8 and [load(x)for x in a]==cur["markers"] and H(C(cur["markers"]))==cur["markerRowsSha256"] and H("\n".join(a).encode())==cur["rawMarkerSha256"],"all8 actual current raw markers each owner "+tag)
    owner=rd(OUT/"vertex-attribute-range/vertex-attribute-range-join.json");tw=w["vertexAttributeRangeWitness"]
    need(all(owner[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","oldSharedSetupExact","oldV1FailureRetained","oldV2ProviderSuccess","bothCpuAndAssetEntries","selectedStoredAttributeOnly","ownedFloat32Bits","oneRawCallPerQuery","oneFreshProducer"))and owner["explicitPayloadCap"]==67108864 and not owner["repeatFocusedSourceRuntime"]and owner["currentCanonicalWitness"]==tw and owner["source"]["witnesses"]==owner["installed"]["witnesses"]==tw["markers"]and owner["strictModes"]==["Bundler","NodeNext"]and set(owner["strictSource"])=={"Bundler","NodeNext"},"mandatory actual SDK range owner")
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(owner[k]==M((OUT/n).read_bytes()),"one actual current SDK producer "+k)
    xyz=rd(OUT/"xyz-import/xyz-import-join.json");xw=w["xyzImportWitness"]
    need(xyz["allExact"] and [xyz[k]for k in ("sourceTests","installedTests","packageMembers")]==[8,8,70] and all(xyz[k]for k in ("oldActualWholeSharedNodeFailureRetained","oldXyzScopedActualSuccess","allEightRawSourceInstalledExact","oldHealthyExact","noNewOwnerBuild","noNewOwnerPack","noNewOwnerCompilerInstall","allFourStrictPassed")) and xyz["markers"]==xw["markers"] and xyz["markerRowsSha256"]==xw["markerRowsSha256"] and xyz["sourceRawMarkerSha256"]==xyz["installedRawMarkerSha256"]==xw["rawMarkerSha256"] and set(xyz["sourceStrictModes"])=={"Bundler","NodeNext"}and xyz["installedStrictModes"]==["Bundler","NodeNext"]and xyz["installedStrict"]==xw["types"],"mandatory actual XYZ owner source, installed, strict and previous literal")
    need(xyz["canonicalArchive"]==M(ar.read_bytes())and xyz["canonicalReport"]==M(rp.read_bytes()),"same one current canonical XYZ producer")
    for k,n in (("sourceSdkLog","sdk.log"),("sourceSdkExit","sdk.exit"),("installedNpmLog","npm-consumer.log"),("installedNpmExit","npm-consumer.exit"),("sdkEmission","sdk-emission.json")):need(xyz[k]==M((OUT/n).read_bytes()),"same one actual XYZ producer "+k)
    xyzblocks=[b for b in blocks if "# R95_XYZ_WEB " in b];need(len(xyzblocks)==1 and xyz["installedTap"]==M(xyzblocks[0].encode()),"literal canonical XYZ owner TAP block")
    need(xyz["sourceFixture"]==M((ROOT/"packages/tria-web/test/r95-xyz-import.test.mjs").read_bytes())and xyz["typeFixture"]==M((ROOT/"packages/tria-web/test/r95-xyz-import.types.ts").read_bytes()),"exact frozen XYZ runtime/type fixtures")
    inv=H(C([[n,v["sha256"]]for n,v in sorted(packed.items())]));lessons=parse_lessons(npm,ps["lessonObjects"])
    oldw={n:q["packageFiles"]["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi};curw={n:packed["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi}
    for cur,prev in zip(lessons,ps["lessonObjects"],strict=True):
        need(cur["archiveSha256"]==rep["archiveSha256"] and cur["inventoryBefore"]==cur["inventoryAfter"]==inv and cur["packageMembers"]==70,"actual one current canonical package learning identity")
        norm=json.loads(json.dumps(cur));norm["archiveSha256"]=prev["archiveSha256"];norm["inventoryBefore"]=norm["inventoryAfter"]=prev["inventoryBefore"]
        if "wasmSha256"in prev.get("witness",{}):
            stem=next(n for n,h in oldw.items()if h==prev["witness"]["wasmSha256"]);need(norm["witness"]["wasmSha256"]==curw[stem],"actual current lesson module");norm["witness"]["wasmSha256"]=oldw[stem]
        need(norm==prev,"all prior nine lesson semantics literal apart from current exact package/module identity")
    receipt=dict(scope="R95 actual single fresh CPU/GPU Web build, full source and installed SDK, both owners and literal prior controls",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=915,installedTests=547,installedTapBlocks=72,installedTypeFixtures=62,resolutions=["Bundler","NodeNext"],retainedWitnesses=72,retainedRawMarkerGroups=58,all74Witnesses=True,all60RawMarkerGroups=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=delta,archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(rp),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons],allNinePriorLessonSemanticsExact=True,priorR94AcceptedMainIndependentReceipt=M((HERE/"prior-r94-main-sdk-independent.json").read_bytes()),priorR94FreshActualReceipt=q["independentReceipt"],priorR94FreshV2ActualSuccess=True,priorR94Original109ArchiveMembersExact=True,priorR91V2PureSupplementRetained=True,priorR92FreshProducerSuccess=True,priorR92OldV1FailureRetained=True,priorR92OldV2CarryforwardRetained=True,priorR92OrdinaryV1FailureRetained=True,priorR93OldActualWholeSuccess=True,priorR94OldV1FailureRetained=True,priorR94OldV2ActualSuccess=True,priorR94FreshV1OriginalWholeFailureRetained=True,priorR94PriorGpuStrictActualReused=True,priorR95OldV1FailureRetained=True,priorR95OldV2ActualSuccess=True,priorR95OldV3ActualSuccess=True,vertexAttributeRangeOwner=M((OUT/"vertex-attribute-range/vertex-attribute-range-join.json").read_bytes()),xyzImportOwner=M((OUT/"xyz-import/xyz-import-join.json").read_bytes()),newGpuStrictRunExecuted=True,newStandaloneStrictRunExecuted=True,newStudioStrictRunExecuted=False,studioOwnerSeparateJobHardJoinRequired=True,newFreshWebCompile=True,newCanonicalPack=True,newSdkRuntime=True,allExact=True)
    dest=OUT/"strict-receipt.json";need(not dest.exists(),"never replace actual strict receipt");dest.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps(receipt,sort_keys=True))
def main():
    mode=sys.argv[1]if len(sys.argv)>1 else ""
    if mode=="pre":
        *_,snap=source(True);print(json.dumps(dict(allExact=True,inputCount=len(snap["files"]),inputSha256=snap["sha256"])))
    elif mode=="source-only":
        *_,snap=source(True,False);print(json.dumps(dict(sourceOnly=True,priorArchiveReread=False,inputCount=len(snap["files"]),inputSha256=snap["sha256"])))
    elif mode=="emission":
        p=OUT/"sdk-emission.json";need(not p.exists(),"never replace actual emission");p.write_text(json.dumps(current_emission(rd(HERE/"source-pins.json")),indent=2)+"\n")
    elif mode=="post":post()
    else:raise ValueError("expected pre/source-only/emission/post")
if __name__=="__main__":main()
