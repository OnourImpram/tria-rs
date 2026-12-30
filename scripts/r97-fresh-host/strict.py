#!/usr/bin/env python3
"""R97 fresh Web exact canonical package/current SDK and literal previous controls; pure join, not producer."""
import hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve();OUT=ROOT/"dist/r97-combined-fresh-web";WASM=ROOT/"packages/tria-web/wasm";HERE=ROOT/"scripts/r97-fresh-host"
BASE="a6b6d623b1d6700176c7f730949b08021e738544";BT="914acafaaec49b6c2f5b623f2e097f2ee1517e95"
CANON="88ace41b801359808e66e1edaa4e25cb85cf5848";CT="8f6e742a0816cb60a2cbcce993dddfeabd2cd237"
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
    from prior_archive import prior_pins,members,verify_scope
    o,s,l=prior_pins(HERE)
    vr=(HERE/"prior-r96-producer-map.json").read_bytes();mr=(HERE/"prior-r96-main-sdk-independent.json").read_bytes()
    need(M(vr)==dict(bytes=134260,sha256="44c66cca56c1cdf6d9b420352bae8528540daf409214a3897db1a52f7475ffac")and M(mr)==dict(bytes=66318,sha256="f149e6199a542520f4521178b8a04ee1ceec07afe8e65a4a8c7a8a07f206cd89"),"exact independent original scoped producer and accepted main actual")
    v,m=load(vr),load(mr);old=load(direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json"))
    need(v["members"]==o["members"]and len(v["members"])==109 and v["original"]==o["original"]==s["originalArchive"] and v["artifact"]==o["origin"]["artifact"] and v["strictReceipt"]==o["strictReceipt"]==s["originalStrictReceipt"] and v["canonicalPackage"]==s["package"] and v["canonicalReport"]==s["canonicalReport"] and v["canonicalEmission"]==s["sdkEmission"] and v["actualResourceUsesJoin"]==s["originalSdkOwner"] and v["actualVtkJoin"]==s["originalVtkOwner"],"exact prior original producer maps, failure and distinct admitted SDK supplement")
    need(m["allExact"]and m["source"]==BASE and m["tree"]==BT and m["mode"]=="main"and [m[k]for k in ("run","job","sdkTests","installedTests","installedTapBlocks","strictTypeFixtures","actualCanonicalPackageMembers")]==[52642260119,162906719945,931,563,74,64,70]and m["canonicalArchive"]==v["canonicalPackage"]and m["canonicalReport"]==v["canonicalReport"]and m["canonicalEmission"]==v["canonicalEmission"]and m["actualFreshIndependentReceipt"]==M(vr)and m["actualFreshProvider"]==o["origin"] and m["actualFreshOrigin"]==M((HERE/"prior-r96-sdk-supplement-origin.json").read_bytes()) and m["actualFreshSdkSupplementIndependent"]==M((HERE/"prior-r96-sdk-supplement-independent.json").read_bytes()) and all(m[k]for k in ("priorR96CorrectedWebV1AndV2OriginalFailuresRetained","priorR96CorrectedWebV3OriginalWholeFailureRetained","priorR96CorrectedWebV3PureSdkSupplementAdmitted","priorR96CorrectedWebV3ScopedActualProducerSuccess","priorR96GpuStrictActualReused","all30Exact","all70Exact","all76WitnessesExact")),"accepted main prior complete actual provenance, not whole V3 success")
    need(m["markerGroups"]==v["markerGroups"]and len(v["markerGroups"])==62 and len(v["witnesses"])==76 and len(v["strictTypes"])==64 and m["lessons"]==v["lessons"]and len(v["lessons"])==9 and v["installedTap"]==m["installedTap"]and v["rawPublicExports"]==m["rawAbiSummary"] and all(s["rawAbi"][k]==dict(count=x["count"],sha256=x["sha256"],added=[["triaengine_resource_node_uses","function"],["triaengine_import_vtk","function"]]) and x["added"]==[["triaengine_import_vtk","function"],["triaengine_resource_node_uses","function"]] for k,x in m["rawAbiSummary"].items()) and m["generated"]==v["source"]["generated"]==s["currentGenerated"],"all prior actual raw/witness/types/lessons/generated")
    need(M(direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json"))==v["source"]["binding"] and old["mode"]=="fresh_build" and len(old["inputs"]["files"])==406 and len(old["outputs"])==11 and all(H(direct(BASE,n))==h for n,h in {**old["inputs"]["files"],**old["outputs"]}.items()),"all exact accepted prior compiler input/output binding")
    need(direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n"for n,h in sorted({**old["inputs"]["files"],**old["outputs"]}.items())).encode(),"exact prior source stamp")
    pkg=v["packageMembers"];need(pkg==s["packageMembers"] and len(pkg)==70 and len(m["generated"])==10 and all(M(direct(BASE,"packages/tria-web/"+n))==x for n,x in pkg.items()if not n.startswith("dist/")),"all prior tracked canonical package source/generated")
    abi={n:binary_exports(direct(BASE,"packages/tria-web/wasm/"+n+"_bg.wasm"))for n in ("tria_wasm","tria_wasm_gpu")}
    need(abi==m["rawAbi"] and all(len(x)==m["rawAbiSummary"][k]["count"]and H(C(x))==m["rawAbiSummary"][k]["sha256"]for k,x in abi.items()),"exact actual prior raw binary exports")
    q=dict(packageFiles=pkg,generated=m["generated"],sourceTestNamesSha256=m["sourceNamedSha256"],installedTap=v["installedTap"],rawMarkerGroups=v["markerGroups"],witnesses=v["witnesses"],strictTypes=v["strictTypes"],lessons=v["lessons"],independentReceipt=M(vr))
    ps=dict(rawAbi=abi)
    if read_archive:
        p=Path(os.environ["RUNNER_TEMP"])/"r97-prior-web-original";f=members(p);a=verify_scope(ROOT,BASE,CANON,f,o,s,l)
        need(a["pkg"]==pkg and a["inv"]==v["strictReceiptValue"]["installedInventorySha256"] and m["canonicalPackageMapSha256"]==H(C(pkg)) and a["abi"]==abi and a["names"]==q["sourceTestNamesSha256"] and a["taps"]==q["installedTap"] and a["groups"]==q["rawMarkerGroups"] and a["lessons"]==q["lessons"],"all109 original actual prior Web raw,70 package, accepted main canonical full join")
        lessons=parse_lessons(f["dist/r96-combined-fresh-web/npm-consumer.log"].decode(),q["lessons"])
        need([dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons]==q["lessons"],"exact actual prior nine lesson objects")
        ps["lessonObjects"]=lessons
    return q,m,ps,old
def source(pre=False,read_archive=True):
    pins=rd(HERE/"source-pins.json");q,m,s,old=prior(pins,read_archive);chain=pins["chain"]
    need(len(chain)==4 and chain[-2:]==[[CANON,CT],[BASE,BT]],"exact normalized/preformat/canonical/accepted main ancestry")
    normalized=chain[0][0];need(parents(git("cat-file","commit","HEAD"))==[normalized],"helper sole normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(parents(git("cat-file","commit",c))==[chain[i+1][0]],"exact source ancestry")
    if pre:
        need(not git("status","--porcelain","--untracked-files=all"),"exact clean normalized source before one actual compile")
        for n,v in q["generated"].items():need(M((ROOT/n).read_bytes())==v==M(direct(BASE,n))==M(direct("HEAD",n)),"all ten inherited generated bytes untouched")
    else:
        changed=git("diff","--name-only","HEAD").decode().splitlines();need(set(changed)<=set(q["generated"])and not git("ls-files","--others","--exclude-standard"),"only expected generated tracked mutations")
    need(set(git("diff","--name-only","--no-renames",BASE,normalized).decode().splitlines())==set(pins["sourcePins"]),"complete current normalized source delta")
    for n,v in pins["sourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(normalized,n)==direct("HEAD",n),"exact normalized source delta "+n)
    for n,v in pins["retainedSourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(BASE,n)==direct(normalized,n)==direct("HEAD",n),"exact retained source "+n)
    for n,v in pins["rootEvidence"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct("HEAD",n),"exact current root admission/formatter evidence "+n)
    before=direct(BASE,"scripts/npm_consumer.py");after=(ROOT/"scripts/npm_consumer.py").read_bytes()
    hooks=(b'        package_report["partBatchWitness"]=check_packed_part_batch(stage,consumer)\n',b'        package_report["partBatchWitness"]["types"]=packed_types["r97-part-batch.types.ts"]\n',b'        package_report["voxImportWitness"]=check_packed_vox_import(stage,consumer)\n',b'        package_report["voxImportWitness"]["types"]=packed_types["r97-vox-import.types.ts"]\n')
    items=(b',"r97-part-batch.types.ts"',b',"r97-vox-import.types.ts"')
    need(all(after.count(v)==1 and v not in before for v in (*hooks,*items))and [after.index(v)for v in hooks]==sorted(after.index(v)for v in hooks)and after.index(items[0])<after.index(items[1]),"literal new SDK/VOX hooks and ordered type fixtures")
    inv=after
    for v in (*hooks,*items):inv=inv.replace(v,b"",1)
    k=before.index(b"def main():");prefix,suffix=before[:k],before[k:]
    need(inv.startswith(prefix)and inv.endswith(suffix),"literal old npm consumer prefix and suffix")
    inserted=inv[len(prefix):len(inv)-len(suffix)];need(M(inserted)==pins["npmInsertion"]and prefix+suffix==before,"exact additive npm owner insertion inverse")
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    names={n for n,_ in project(rebuilding_web=True)};snap=input_snapshot(ROOT,names,"web");studio=input_snapshot(ROOT,names,"studio")
    need(snap==pins["web"]["snapshot"]and studio==pins["studio"],"exact current complete Web and separate Studio source compiler closures")
    need(all(H(direct(normalized,n))==h==H(direct("HEAD",n))for n,h in {**snap["files"],**studio["files"]}.items()),"every exact normalized compiler input")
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
    old=prior["rawAbi"][stem];add=[["triaengine_replace_node_part_bindings","function"],["triaengine_import_vox","function"]];pub=binary_exports((WASM/(stem+"_bg.wasm")).read_bytes())
    need(len(old)==(200 if stem.endswith("_gpu")else 174)and pub==sorted(old+add)and len(pub)==len(old)+2,"exact two additive public raw WASM exports both entries")
    d=(WASM/(stem+".d.ts")).read_bytes();need(d.count(b"  replace_node_part_bindings(id: number, replacements: Uint32Array, max_parts: number): void;")==1 and d.count(b"  import_vox(bytes: Uint8Array): number;")==1,"exact two additive raw declarations")
    for suff in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suff)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suff)
        need(all(n in b and n not in oldb for n in (b"replace_node_part_bindings",b"import_vox")),"two new raw binding names "+stem+suff)
        for n in (b"resource_node_uses",b"import_vtk",b"geometry_attribute_range",b"import_xyz",b"texture_material_uses",b"export_geometry_ply_edges",b"update_geometry_colors_range",b"replace_node_part_binding",b"export_geometry_stl_magics",b"node_part_bindings_snapshot",b"texture_metadata_snapshot",b"node_geometries",b"node_materials",b"node_draw_layer_masks",b"texture_pixel_snapshot",b"texture_size",b"texture_region",b"export_geometry_pcd",b"node_visibility_snapshot",b"recompute_geometry_tangents",b"geometry_closest_surface_point",b"pick_draw_surface_hits"):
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
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();sl=parse_sdk(src,947);counts=[x["tests"]for x in q["installedTap"]]+[8,8];need(len(counts)==76 and sum(counts)==579,"exact installed counts");ml=parse_tap(npm,counts)
    names=[m0[1]for line in sl if (m0:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))];new=[n for n in names if re.fullmatch(r"(?:CPU|GPU-capable CPU): R97 .+",n)];need(len(names)==947 and len(new)==16 and H(C([n for n in names if n not in new]))==q["sourceTestNamesSha256"],"all931 prior named source plus sixteen genuine new named")
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm);need(len(blocks)==76,"all76 actual installed TAP")
    named=[]
    for b,c in zip(blocks,counts,strict=True):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",b);need(len(ns)==c and [int(v.split()[1])for v in ns]==list(range(1,c+1))and not re.search(r"(?m)^not ok ",b),"all actual packed named tests")
        named.append(dict(tests=c,namedSha256=H("\n".join(ns).encode())))
    need(named[:74]==q["installedTap"],"all prior74 exact actually named packed outcomes")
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
    delta=sorted(n for n,v in packed.items()if v!=q["packageFiles"][n]);need(set(delta)==set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map"}|{n.removeprefix("packages/tria-web/")for n in changed},"exact canonical package delta only exact owner source, three changed emitted and ten generated")
    w={k:v for k,v in rep.items()if k.endswith("Witness")};neww={"partBatchWitness","voxImportWitness"}
    need(len(w)==78 and {k:H(C(v))for k,v in w.items()if k not in neww}==q["witnesses"],"all76 prior witness objects literal")
    types={k:v["types"]for k,v in w.items()if "types"in v};need(len(types)==66 and {k:v for k,v in types.items()if k not in neww}==q["strictTypes"] and all(v["resolutions"]==["Bundler","NodeNext"]for v in types.values()),"all66 strict fixtures in both modes")
    for k,n in (("partBatchWitness","r97-part-batch.types.ts"),("voxImportWitness","r97-vox-import.types.ts")):
        need(types[k]["fixtureSha256"]==sha_file(ROOT/"packages/tria-web/test"/n),"exact frozen strict type fixture "+n)
    from prior_archive import rows as logical_rows
    for name,pin in q["rawMarkerGroups"].items():
        a,b=logical_rows(sl,name,False),logical_rows(ml,name,True)
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"all62 previously actual logical marker groups literal, including R89 split and R94 scoped transport "+name)
    tag="R97_PART_BATCH_WEB";a,b=logical_rows(sl,tag,False),logical_rows(ml,tag,True);tw=w["partBatchWitness"]
    need(a==b and len(a)==8 and [load(x)for x in a]==tw["markers"] and H(C(tw["markers"]))==tw["markerRowsSha256"] and H("\n".join(a).encode())==tw["rawMarkerSha256"],"actual eight source/installed multipart markers literal")
    # Independently run only the exact frozen guard over original reporter raw,
    # never digest a sorted receipt as an insertion-order runtime observation.
    gb=(ROOT/"scripts/verify-r97-part-batch.py").read_bytes();need(H(gb)=="41ee131c494360fc8aa74c07bb19eb5b77625b6678287717cbeed074a6ecf5d4","exact frozen SDK guard")
    g={"__name__":"r97_global_sdk_guard"};exec(compile(gb,"verify-r97-part-batch.py","exec"),g)
    owner=rd(OUT/"part-batch/part-batch-join.json")
    controls=[x for x in [load(t)for t in a]if x["case"]=="control"];oldrows=[]
    for x in controls:
        oldrows.append(x)
        for case in ("atomic","denials","transport"):oldrows.append(dict(entry=x["entry"],goldDigest=g["gd"](x["gold"]),case=case+"-absent",types=["undefined","undefined"],unchanged=True,errorClass="TypeError",rawErrorClass="TypeError"))
    need(H(C(controls))=="09b07be808a4f4f7a17bd8b41eed5e0f41e6cf79f81743cf8b0db53132892da1"and H(C(oldrows))=="8febb1119e6f5f359d2042ff3065ba7d5778504f7a9e485dfd618191a3209255","exact admitted actual old SDK controls and intended absence")
    oldp=dict(classification="confirmed_guarded_red",tests=8,positive=2,guardedRed=6,controls=controls,witnesses=oldrows)
    need(g["node_spec"](src.encode(),0,oldp)==owner["source"],"literal frozen SDK current spec replay")
    bb=[x for x in blocks if "# R97_PART_BATCH_WEB "in x];need(len(bb)==1 and g["node"](bb[0].encode(),0,"green",oldp)==owner["installed"],"exact frozen SDK current installed TAP replay")
    need(all(owner[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","oldSharedSetupExact","originalSharedNodeWholeFailureRetained","allFourOldStrictModes","bothCpuAndAssetEntries","singleNodeAtomicSubset","oneRawCallPerBatch","oneFreshProducer"))and owner["wholeNodeAndPacketCap"]==4096 and owner["maxTransportWords"]==16384 and not owner["repeatFocusedSourceRuntime"]and owner["currentCanonicalWitness"]==tw and owner["source"]["witnesses"]==owner["installed"]["witnesses"]==tw["markers"]and owner["strictModes"]==["Bundler","NodeNext"]and set(owner["strictSource"])=={"Bundler","NodeNext"},"mandatory actual SDK owner")
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(owner[k]==M((OUT/n).read_bytes()),"same one actual SDK producer "+k)
    # Reuse the exact source-bound pure VOX reporter transport inverse only.
    import ast
    ns={"hashlib":hashlib,"json":json,"re":re};mod=ast.parse((ROOT/"scripts/npm_consumer.py").read_text());fn=[x for x in mod.body if isinstance(x,ast.FunctionDef)and x.name=="project_vox_marker_transport"]
    need(len(fn)==1,"one exact VOX pure transport projection");exec(compile(ast.Module(body=fn,type_ignores=[]),"vox-transport","exec"),ns)
    vb=[x for x in blocks if "# R97_VOX_WEB "in x or "# R97_VOX_WEB_PART "in x];need(len(vb)==1,"one actual canonical VOX TAP block")
    ss,sphys,sm=ns["project_vox_marker_transport"](src,"spec");tt,tphys,tm=ns["project_vox_marker_transport"](vb[0],"tap")
    vgpath=ROOT/"scripts/verify-r97-vox-import.py";vgraw=vgpath.read_bytes();need(H(vgraw)=="3082013f27fa46db7ea0409532fc85484f7b9381b073cd93e9c3fbd607472ced","exact frozen VOX guard")
    vg={"__name__":"r97_global_vox_guard","__file__":str(vgpath)};exec(compile(vgraw,str(vgpath),"exec"),vg)
    # Full source spec has aggregate scope; the frozen web guard's spec mode
    # independently selects exactly the eight owner results.
    va=vg["web"](ss,"",0,"corrected","spec");vi=vg["web"](tt,"",0,"corrected","tap")
    vox=rd(OUT/"vox-import/vox-import-join.json");vw=w["voxImportWitness"]
    need(sphys==tphys and len(sphys)==52 and sm["rawMarkerSha256"]==tm["rawMarkerSha256"]==vw["rawMarkerSha256"] and va["markers"]==vi["markers"]==vw["markers"] and len(va["markers"])==8 and H(C(vw["markers"]))==vw["markerRowsSha256"],"all52 actual complete physical VOX rows source/installed inverse and eight logical exact")
    need(vox["allExact"]and [vox[k]for k in ("sourceTests","installedTests","packageMembers","physicalMarkerRows")]==[8,8,70,52]and vox["markers"]==vw["markers"]and vox["markerRowsSha256"]==vw["markerRowsSha256"]and vox["sourceRawMarkerSha256"]==vox["installedRawMarkerSha256"]==vw["rawMarkerSha256"]and set(vox["sourceStrictModes"])=={"Bundler","NodeNext"} and vox["installedStrict"]==vw["types"] and all(vox[k] is True for k in ("allFourStrictPassed","originalV1FailureRetained","targetedV2ActualSuccess","noNewOwnerWebBuild","noNewOwnerPack","noNewOwnerCompilerInstall")) and set(vox["sourceStrict"])=={"Bundler","NodeNext"},"mandatory actual VOX owner source, installed, strict")
    need(vox["sourceProjection"]==sm and vox["installedProjection"]==tm,"exact original VOX source/TAP transport inverse metadata")
    for k,n in (("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("sdkEmission","sdk-emission.json"),("sdkLog","sdk.log"),("sdkExit","sdk.exit"),("npmConsumerLog","npm-consumer.log"),("npmConsumerExit","npm-consumer.exit")):need(vox[k]==M((OUT/n).read_bytes()),"same one actual VOX producer "+k)
    need(vox["sourceFixture"]==M((ROOT/"packages/tria-web/test/r97-vox-import.test.mjs").read_bytes()) and vox["typeFixture"]==M((ROOT/"packages/tria-web/test/r97-vox-import.types.ts").read_bytes()),"exact VOX frozen runtime and type fixtures")
    inv=H(C([[n,v["sha256"]]for n,v in sorted(packed.items())]));lessons=parse_lessons(npm,ps["lessonObjects"])
    oldw={n:q["packageFiles"]["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi};curw={n:packed["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi}
    for cur,prev in zip(lessons,ps["lessonObjects"],strict=True):
        need(cur["archiveSha256"]==rep["archiveSha256"] and cur["inventoryBefore"]==cur["inventoryAfter"]==inv and cur["packageMembers"]==70,"actual one current canonical package learning identity")
        norm=json.loads(json.dumps(cur));norm["archiveSha256"]=prev["archiveSha256"];norm["inventoryBefore"]=norm["inventoryAfter"]=prev["inventoryBefore"]
        if "wasmSha256"in prev.get("witness",{}):
            stem=next(n for n,h in oldw.items()if h==prev["witness"]["wasmSha256"]);need(norm["witness"]["wasmSha256"]==curw[stem],"actual current lesson module");norm["witness"]["wasmSha256"]=oldw[stem]
        need(norm==prev,"all prior nine lesson semantics literal apart from current exact package/module identity")
    receipt=dict(scope="R97 actual single fresh CPU/GPU-capable WASM Web build, full source and installed SDK, both owners and literal prior controls",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=947,installedTests=579,installedTapBlocks=76,installedTypeFixtures=66,resolutions=["Bundler","NodeNext"],retainedWitnesses=76,retainedRawMarkerGroups=62,all78Witnesses=True,all64RawMarkerGroups=True,voxPhysicalMarkerRows=52,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=delta,archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(rp),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons],allNinePriorLessonSemanticsExact=True,priorR96AcceptedMainIndependentReceipt=M((HERE/"prior-r96-main-sdk-independent.json").read_bytes()),priorR96FreshActualReceipt=q["independentReceipt"],priorR96Original109ArchiveMembersExact=True,priorR96CorrectedWebV1AndV2OriginalFailuresRetained=True,priorR96CorrectedWebV3OriginalWholeFailureRetained=True,priorR96CorrectedWebV3PureSdkSupplementAdmitted=True,priorR96CorrectedWebV3ScopedActualProducerSuccess=True,priorR97OldSdkNativeNodeAndOfficialScopedActualSuccess=True,priorR97OriginalSharedNodeWholeFailureRetained=True,priorR97OldVoxTargetedContinuationActualSuccess=True,partBatchOwner=M((OUT/"part-batch/part-batch-join.json").read_bytes()),voxImportOwner=M((OUT/"vox-import/vox-import-join.json").read_bytes()),newGpuStrictRunExecuted=True,newStandaloneStrictRunExecuted=True,newStudioStrictRunExecuted=False,studioOwnerSeparateJobHardJoinRequired=True,newFreshWebCompile=True,newCanonicalPack=True,newSdkRuntime=True,allExact=True)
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
