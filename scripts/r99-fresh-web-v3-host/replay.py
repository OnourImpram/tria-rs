#!/usr/bin/env python3
"""Pure original V2 witness replay; no fabricated subprocess result or new runtime."""
import ast,importlib.util
from proof import *
OVERLAY=dict(bytes=257860,sha256="20603eb8d34289d898ef5fc00b548285bb8d95088658a6764bb339b078324bbf")
TYPES=dict(bytes=4070,sha256="cf982e159497cf928e1aba894db833f82c273ef53c6244291c0d4595c11cb7cf")
FIXTURE=dict(bytes=2448,sha256="8bc8dee6fbe591ef333e3bb3e0ddf1a6f42b720f5742cee53cf2319ad90ceb34")
PRE=dict(bytes=14781,sha256="b20978c242d6492a9f6e5dccf035d9e1b5d016a05f53dcbe8b2b276d3c026514")
def overlay():
    ob=read(OLD/"npm-overlay/consumer.overlay.py");need(M(ob)==OVERLAY,"exact original executed overlay")
    original=direct(EFF,"scripts/npm_consumer.py");fn=direct(V2,"scripts/r99-sdk-web-v2/supplemental-witness.py.txt")
    anchor=b"def static_branch_glb_spec_projection(stdout, titles):\n"
    ha=b'        package_report["hierarchySnapshotWitness"]["types"]=packed_types["r99-hierarchy-snapshot.types.ts"]\n'
    hook=b'        package_report["hierarchyTranslationConsistencyWitness"]=check_packed_hierarchy_translation_consistency(stage,consumer)\n'
    need(M(original)==dict(bytes=254450,sha256="f1f18528bdee70d1162402ca5a0d5be84d7f20ef7285a26b1b5e0c735cfae97d")and read(R/"scripts/npm_consumer.py")==original and M(fn)==dict(bytes=3282,sha256="1403d1096b76fe49a99a1d3e2cd53b2d32d4dea1c136348ff06ae0eaa00b13c9")and original.count(anchor)==original.count(ha)==1,"original product literal and two proof-only inserts")
    need(ob==original.replace(anchor,fn+anchor,1).replace(ha,ha+hook,1)and ob.replace(ha+hook,ha,1).replace(fn+anchor,anchor,1)==original,"exact original full overlay inverse")
    return ob
def tap_blocks(q,sdk,npm):
    lines=npm.splitlines();t=q["transport"];a=t["firstLineOneBased"]-1;b=t["secondLineOneBased"]-1
    need(b==a+1 and M(lines[a])==t["firstRaw"]and M(lines[b])==t["secondRaw"]and lines[b].startswith(b"# "),"exact single actual transport split")
    merged=lines[a]+lines[b][2:];sl=sdk.splitlines()[t["sourceLineOneBased"]-1]
    need(M(merged)==t["projectedTap"]and M(sl)==t["sourceMarker"]and merged==b"# "+sl and merged[:len(lines[a])]+b"\n# "+merged[len(lines[a]):]==lines[a]+b"\n"+lines[b],"exact single split inverse to source")
    blocks=re.findall(rb"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm)
    need(len(blocks)==len(q["installed"]["counts"])==81 and sum(q["installed"]["counts"])==615,"actual all81 blocks")
    needle=lines[a]+b"\n"+lines[b]+b"\n";join=merged+b"\n"
    need(npm.count(needle)==blocks[-1].count(needle)==1 and join not in npm,"unique exact last block split")
    spec=importlib.util.spec_from_file_location("r99_branch_exact_transport",R/"scripts/r99-static-branch-glb-web-v3/transport.py")
    tr=importlib.util.module_from_spec(spec);spec.loader.exec_module(tr)
    branch,trreceipt=tr.project(blocks[-1],sdk)
    need(branch==blocks[-1].replace(needle,join,1)and branch.replace(join,needle,1)==blocks[-1],"independent exact asset projection")
    fixed=[*blocks[:-1],branch];tap=[]
    for raw,n in zip(fixed,q["installed"]["counts"],strict=True):
        s=raw.decode().splitlines();named=[x for x in s if re.fullmatch(r"ok \d+ - .+",x)]
        need(len(named)==n and [int(x.split()[1])for x in named]==list(range(1,n+1))and not any(x.startswith("not ok ")for x in s),"actual named packed positives")
        need(s.count("TAP version 13")==s.count("1.."+str(n))==1,"actual TAP plans")
        for k,v in (("tests",n),("pass",n),("suites",0),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
            need([x for x in s if x.startswith("# "+k+" ")]==["# "+k+" "+str(v)],"actual "+k)
        tap.append(dict(tests=n,namedSha256=H("\n".join(named).encode())))
    projected=npm.replace(needle,join,1);need(projected.replace(join,needle,1)==npm,"full log inverse")
    return blocks,fixed,tap,projected,trreceipt
def exact_source(n):
    b=read(R/n);need(b==direct(EFF,n)==direct(V2,n),"literal current archived fixture "+n);return b
def replay(q,ids,d,inv):
    ob=overlay();mod=ast.parse(ob);lines=ob.splitlines(keepends=True)
    def fn(n):return next(x for x in mod.body if isinstance(x,ast.FunctionDef)and x.name==n)
    def literal(n):return b"".join(lines[n.lineno-1:n.end_lineno])
    need(M(literal(fn("check_packed_types")))==TYPES and M(literal(fn("check_packed_node_fixture")))==FIXTURE and M(b"".join(lines[3598:3752]))==PRE,"exact original fixture transforms and assignment block")
    sdk=read(OLD/"sdk.log");npm=read(OLD/"npm-consumer.log")
    blocks,fixed,tap,projected,trreceipt=tap_blocks(q,sdk,npm)
    sl=sdk.decode().splitlines();ml=npm.decode().splitlines()
    for k,v in (("tests",983),("pass",983),("suites",0),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        need([x for x in sl if x.startswith("ℹ "+k+" ")]==["ℹ "+k+" "+str(v)],"actual original source "+k)
    names=[m[1]for x in sl if(m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",x))];need(len(names)==983,"actual source names")
    need([x for x in ml if x.startswith("Packed strict declarations passed:")]==["Packed strict declarations passed: Bundler","Packed strict declarations passed: NodeNext"],"both original actual installed strict modes")
    fixtures=ast.literal_eval(next(x.value for x in fn("check_packed_types").body if isinstance(x,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="fixtures"for t in x.targets)))
    need(len(fixtures)==len(set(fixtures))==70,"all actual installed strict fixtures")
    type_bytes={};types={}
    for n in fixtures:
        b=exact_source("packages/tria-web/test/"+n)
        if n=="r98-scene-selection.types.ts":
            before=b'"../src/gpu.ts"';after=b'"@tria-rs/web/gpu"'
            need(b.count(before)==1 and b.count(after)==0 and H(b)=="660f990586b585b38f29afd40bac16f8915e6472195b74e597f5a9b0ae1c4ca7","exact original type substitution")
            x=b.replace(before,after,1);need(x.replace(after,before,1)==b and H(x)=="4edb85964d12d12ac2ccbc0c81a44a904d1321e08baaceca8aebad15a4bb191f","exact installed type inverse");b=x
        type_bytes[n]=b;types[n]=dict(fixtureSha256=H(b),resolutions=["Bundler","NodeNext"])
    class MemConsumer:
        def __init__(self,n=""):self.name=n
        def __truediv__(self,n):need(not self.name and n in type_bytes,"pure type-byte view");return MemConsumer(n)
        def read_bytes(self):return type_bytes[self.name]
    class NoRuntime:
        def __getattr__(self,n):raise ValueError("No execution in original archived witness projection: "+n)
    stage=R/"packages/tria-web";consumer=MemConsumer();idx=0;adapted={}
    def fixture(st,cn,name,count,extra_replacements=(),*,compact_wasm_urls=False,asset_only=False):
        nonlocal idx
        need(st==stage and cn is consumer and idx<len(fixed)and count==q["installed"]["counts"][idx]and name not in adapted,"actual original fixture order/count")
        original=exact_source("packages/tria-web/test/"+name);sep=b","if compact_wasm_urls else b", "
        repl=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
              (b'new URL("../wasm/tria_wasm_bg.wasm"'+sep+b'import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
              (b'new URL("../wasm/tria_wasm_gpu_bg.wasm"'+sep+b'import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'))+extra_replacements
        if asset_only:repl=(repl[1],repl[3],*extra_replacements)
        installed=original
        for b,a in repl:need(installed.count(b)==1 and installed.count(a)==0,"exact original fixture import replacement");installed=installed.replace(b,a)
        restored=installed
        for b,a in reversed(repl):need(restored.count(a)==1,"exact original fixture inverse count");restored=restored.replace(a,b)
        need(restored==original,"literal original fixture inverse")
        rows=fixed[idx].decode().splitlines();idx+=1
        obs=dict(sourceFixtureSha256=H(original),installedFixtureSha256=H(installed),literalReplacements=len(repl),inverseExact=True,tests=count)
        adapted[name]=dict(**obs,tapIndex=idx,namedSha256=tap[idx-1]["namedSha256"],archivedRaw=M(blocks[idx-1]),projectedRaw=M(fixed[idx-1]))
        return obs,rows
    ns={"__name__":"r99_pure_archived_v2_witnesses","__file__":str(R/"scripts/npm_consumer.py")}
    exec(compile(ob,"<original actual V2 proof-only overlay>","exec"),ns)
    ns["check_packed_node_fixture"]=fixture;ns["subprocess"]=NoRuntime()
    assigns=[]
    for n in ast.walk(fn("main")):
        if not isinstance(n,ast.Assign)or len(n.targets)!=1:continue
        t=n.targets[0];v=n.value
        if isinstance(t,ast.Subscript)and isinstance(t.value,ast.Name)and t.value.id=="package_report"and isinstance(v,ast.Call)and isinstance(v.func,ast.Name)and v.func.id.startswith("check_packed_"):
            assigns.append((n.lineno,"witness",ast.literal_eval(t.slice),v.func.id))
        elif isinstance(t,ast.Subscript)and isinstance(t.value,ast.Subscript)and isinstance(t.value.value,ast.Name)and t.value.value.id=="package_report"and ast.literal_eval(t.slice)=="types":
            need(isinstance(v,ast.Subscript)and isinstance(v.value,ast.Name)and v.value.id=="packed_types","original type assignment")
            assigns.append((n.lineno,"types",ast.literal_eval(t.value.slice),ast.literal_eval(v.slice)))
    w={}
    for _,kind,key,name in sorted(assigns):
        if kind=="witness":need(key not in w,"distinct witness");w[key]=ns[name](stage,consumer)
        else:w[key]["types"]=types[name]
    need(idx==len(adapted)==len(w)==81 and len({k:v for k,v in w.items()if "types"in v})==70,"all81 original actual witnesses and70 strict replay")
    prior=rd(R/"scripts/r99-fresh-host/prior-r98-main-scope.json");p0=rd(R/"scripts/r99-sdk-hierarchy-corrected/old-prior-r98-main-pins.json")
    new={"hierarchySnapshotWitness","hierarchyTranslationConsistencyWitness","staticBranchGlbWitness"}
    need({k:H(C(v))for k,v in w.items()if k not in new}=={k:v for k,v in p0["witnesses"].items()if k not in ("firstCpuWitness","ribbonWitness")}and {k:v["types"]for k,v in w.items()if k not in new and "types"in v}==p0["strictTypes"],"all78 prior actual pre-tail witness digests and68 strict typed")
    need(tap[:78]==prior["installedTap"],"all78 prior actual ordered installed names")
    sys.path.insert(0,str(R/"scripts/r99-fresh-host"));from prior_parser import rows as old_rows
    retained={}
    for tag,pin in prior["markerGroups"].items():
        if tag=="R97_VOX_WEB":
            _,a,_=ns["project_vox_marker_transport"](sdk.decode(),"spec");_,b,_=ns["project_vox_marker_transport"](projected.decode(),"tap")
            need(a==b and M("\n".join(a).encode())==dict(bytes=pin["bytes"],sha256=pin["sha256"])and len(a)==pin["physicalCount"]==52 and w["voxImportWitness"]["markerRowsSha256"]==pin["markerRowsSha256"]and len(w["voxImportWitness"]["markers"])==pin["count"]==8,"prior VOX physical and logical exact")
        else:
            a,b=old_rows(sl,tag,False),old_rows(projected.decode().splitlines(),tag,True)
            need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"prior raw exact "+tag)
        retained[tag]=pin
    need(len(retained)==67,"all67 original prior raw groups")
    receipt=dict(allExact=True,originalV2WholeFailureRetained=True,originalStandardReportAbsent=True,sourceNamedSha256=H(C(names)),installedTap=tap,retainedRawGroups=retained,strictTypes=types,witnesses=w,packageArchive=q["canonicalArchive"],packageFiles={n:M(b)for n,b in d.items()},originalSource=M(sdk),originalNpm=M(npm),priorV2Artifact=q["artifact"],transportProjection=dict(rootPin=q["transport"],assetReceipt=trreceipt,rawBlock=M(blocks[-1]),projectedBlock=M(fixed[-1]),originalLog=M(npm),projectedLog=M(projected),inverseExact=True),fixtureAdapters=adapted,originalOverlay=OVERLAY,originalFixtureSource=FIXTURE,originalTypeSource=TYPES,originalPreTailAssignments=PRE,originalActualSourceTests=983,originalActualInstalledTests=615,originalActualInstalledBlocks=81,originalActualStrictBothModes=True,replayedArchivedWitnesses=81,noNewRuntime=True)
    dump(E/"archived-witnesses.json",receipt);print("R99_WEB_V3_ARCHIVED_WITNESSES_PASS 81 70 67 983 615")
