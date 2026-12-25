import io,hashlib,json,re,stat,sys,tarfile,zipfile,subprocess
from pathlib import Path,PurePosixPath
D=Path("tria-evidence")
pins=json.loads(sys.argv[1]);providers=json.loads(sys.argv[2])
sha=lambda x:hashlib.sha256(x).hexdigest()
def safe(n):
 p=PurePosixPath(n);return n==p.as_posix() and not p.is_absolute() and ".." not in p.parts and "\\" not in n
def checked(p,a,expectedCounts):
 data=p.read_bytes();assert len(data)==a["bytes"] and sha(data)==a["sha"]
 z=zipfile.ZipFile(io.BytesIO(data));names=z.namelist()
 assert len(names)==expectedCounts[0]==len(set(names))==len({n.casefold()for n in names}) and z.testzip() is None
 assert all(safe(n)and not z.getinfo(n).is_dir()and stat.S_IFMT(z.getinfo(n).external_attr>>16) in(0,stat.S_IFREG)for n in names)
 rows=[(n.removeprefix("./"),h)for h,n in(l.split("  ",1)for l in z.read("SHA256SUMS").decode().splitlines())];m=dict(rows)
 assert len(rows)==len(m)==expectedCounts[1] and set(m)==set(names)-{"SHA256SUMS"} and all(sha(z.read(n))==h for n,h in m.items())
 return z,m
source="0452a76e5a617618cebd054131260fe559488fc9";tree="2dce55f41dd7decbf8aa7cd63d679f1ef79fc663";base="adba2a2cb25644afb3b2635ae07ba8c3d5adbd02"
nativeHelper=["42d2e66644ecf2752fd2ed2f619642e5534628ba","698b77db13df77abd13af5e9547eb2e3e7784d1a"]
webHelper=["02c14e02a2a83387bc603fda462336be6822149b","b9e11e4c836c3945cae22338bba99643d3d31277"]
def identity(z,helper,workflow):
 assert z.read("source.txt").decode().splitlines()==helper+[source,tree,base]
 assert sorted(z.read("helper-paths.txt").decode().splitlines())==sorted([".github/workflows/ci.yml",workflow])
 assert sorted(z.read("source-paths.txt").decode().splitlines())==sorted(x["path"]for x in pins)
 assert sorted(z.read("source-fixtures.sha256").decode().splitlines())==sorted(x["sha256"]+"  "+x["path"]for x in pins)
 assert sorted(z.read("source-fixtures.git-tree.txt").decode().splitlines())==sorted(x["mode"]+" blob "+x["sha"]+"\t"+x["path"]for x in pins)
def guard(z,path,digest):
 raw=z.read(path);assert sha(raw)==digest;ns={"__name__":"audit"};exec(compile(raw,path,"exec"),ns);return ns
results={};physics=[]
for a in providers:
 n=a["name"];p=D/(n+"-baseline.zip")
 counts={"tria-r37-assets":(12,11),"tria-r37-render-cpu":(15,14),"tria-r37-render-gpu":(17,16),"tria-r37-physics-debug":(13,12),"tria-r37-physics-release":(13,12),"tria-r37-joint-web-baselines":(123,122)}[n]
 z,m=checked(p,a,counts)
 q={"artifact":a["id"],"bytes":a["bytes"],"sha256":a["sha"],"manifestSha256":sha(z.read("SHA256SUMS")),"members":counts[0],"manifestRows":counts[1]}
 if n=="tria-r37-joint-web-baselines":
  identity(z,webHelper,".github/workflows/r37-joint-web-baselines.yml")
  q["classification"]=json.loads(z.read("joint-classification.json"))
  assert q["classification"]["sunShadow"]=={"classification":"confirmed_guarded_red","targetPass":False,"originalExit":1,"entries":2,"positiveTests":2,"targetTests":8}
  assert q["classification"]["animation"]=={"classification":"confirmed_guarded_red","targetPass":False,"originalExit":1,"ownedAdmissionCases":6,"structuralCustomControl":True}
  assert q["classification"]["canvasConsumerSmoke"]=={"classification":"confirmed_consumer_smoke_gap","compiler":"6.0.2","cases":20,"publicResolutionRows":40,"originalInstalledPackageUnchanged":True}
  results[n]=q;continue
 identity(z,nativeHelper,".github/workflows/r37-guarded-native-baselines.yml")
 if "physics" in n:
  ns=guard(z,"physics-guard.py","0632f445f513ecb87918fc50551bc5b6101cfa626ea4128aec21f88a71b50a17");rc=int(z.read("physics.exit"));actual=ns["classify_r37_physics"](z.read("physics.log").decode(),rc);receipt="physics-classification.json"
  assert rc==101 and actual["verdict"]=="confirmed_guarded_red" and len(actual["rows"])==88 and actual["controls"]==56 and len(actual["faults"])==actual["candidates"]==32
  physics.append(actual)
  q.update({"classification":actual["verdict"],"exit":rc,"rows":88,"controls":56,"faults":32})
 elif "assets" in n:
  ns=guard(z,"assets-guard.py","1db79681a7d5a5719459e99c165fd8a1e20ee55ef5d99e908abb89df2610f32a");rc=int(z.read("assets.exit"));actual=ns["classify"](z.read("assets.log").decode(),rc);receipt="assets-classification.json"
  assert rc==101 and actual["status"]=="confirmed_guarded_red"
  q.update({"classification":actual["status"],"exit":rc,"positive":3,"desiredRed":5})
 else:
  mode=n.rsplit("-",1)[1];ns=guard(z,"renderer-guard.py","8dc5736ed74f056580e2b15b84e7220f47738ef31eaeca85b0fe8b6478da72f6");rc=int(z.read(mode+".exit"));actual=ns["classify"](z.read(mode+".log").decode(),rc,mode=="gpu");receipt=mode+"-classification.json"
  assert rc==101 and actual["status"]=="confirmed_guarded_red"
  expected=(15,43,3,0)if mode=="cpu"else(45,129,9,3)
  assert (actual["differing"],actual["controls"],actual["references"],len(actual["adapters"]))==expected
  q.update({"classification":actual["status"],"exit":rc,"witness":actual["differing"],"controls":actual["controls"],"references":actual["references"],"adapters":len(actual["adapters"])})
 assert (json.dumps(actual,indent=2)+"\n").encode()==z.read(receipt)
 q["classificationSha256"]=sha(z.read(receipt));q["independentReplayExact"]=True;results[n]=q
assert len(physics)==2 and physics[0]==physics[1]
# Independently inspect R36 actual original tar and the installed baseline receipts.
a=next(x for x in providers if x["name"]=="tria-r37-joint-web-baselines")
z,_=checked(D/(a["name"]+"-baseline.zip"),a,(123,122))
orig,om=checked(D/"r36-fresh-web-release-audit.zip",{"bytes":4890750,"sha":"c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d"},(163,162))
report=orig.read("npm/web-package-report.json");tar=orig.read("npm/tria-rs-web-1.0.0.tgz")
assert sha(report)=="c6466ae3b0af720be210f058f6629077dff860078692e3ad62479ccc8a66abc6" and sha(tar)=="075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a"
assert report==z.read("npm-web-package-report.json")
r=json.loads(report);expected={x["path"]:[x["bytes"],x["sha256"]]for x in r["files"]};assert len(expected)==65
with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as t:
 members={m.name.removeprefix("package/"):[m.size,sha(t.extractfile(m).read())] for m in t.getmembers() if m.isfile()}
 assert members==expected and len(members)==65
 decl=t.extractfile("package/dist/engine.d.ts").read()
pre=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
assert pre["members"]==post["members"]==65 and pre["exactAllBytes"] is post["exactAllBytes"] is True and pre["packageMembers"]==expected
assert pre["archiveSha256"]==post["archiveSha256"]==r["archiveSha256"]
assert decl==z.read("canvas-smoke/original-engine.d.ts")
old=b"renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;";new=b"renderToCanvas(canvas: HTMLCanvasElement): void;"
mut=z.read("canvas-smoke/mutant-engine.d.ts")
assert decl.count(old)==1 and decl.count(new)==0 and decl.replace(old,new)==mut and mut.replace(new,old)==decl
assert sha(decl)=="8785eab223850cf98f1daf71a392e19c0c850e98d14c8b1abc2a81a07e50f2c2" and sha(mut)=="2ab29da431d9ab06a6375b71d084c7f9ff3ddd3d955be550d5533e7bb72bce3c"
legacy=subprocess.check_output(["git","show",base+":scripts/npm_consumer_types.ts"],cwd="tria-r37-source-integrated")
assert sha(legacy)=="f19697338d32dcbcbd4d7e56329188616a59eef0e9e70d81af862aa925ebff1f"
enhanced=z.read("canvas-smoke/original-bundler-enhanced.ts")
suffix=b'\n// R37 compile-only canvas admission and structural rejection controls.\nconst html = document.createElement("canvas");\nconst offscreen = new OffscreenCanvas(32, 32);\nengine.renderToCanvas(html);\ngpu.renderToCanvas(html);\nengine.renderToCanvas(offscreen);\ngpu.renderToCanvas(offscreen);\n// @ts-expect-error The CPU entry rejects objects without a real canvas context.\nengine.renderToCanvas({ width: 32, height: 32 });\n// @ts-expect-error The asset-enabled entry rejects the same non-canvas objects.\ngpu.renderToCanvas({ width: 32, height: 32 });\n'
assert enhanced==legacy+suffix and sha(enhanced)=="ab85d598d66a8068875ad1ec3980154b1ddff40eb02c290221d93c7001fc7f55"
targets={"html":'document.createElement("canvas")',"offscreen":"new OffscreenCanvas(1, 1)","invalid":"{ width: 1, height: 1 }"}
sources={"legacy":legacy,"enhanced":enhanced}
for k,target in targets.items():
 raw=("\n".join(['import { TriaEngine as CpuEngine } from "@tria-rs/web";','import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";','const target = '+target+';','new CpuEngine(64, 48).renderToCanvas(target);','new AssetEngine(64, 48).renderToCanvas(target);',''])).encode()
 assert raw==orig.read(f"evidence/installed-r35-offscreen-type-{k}.ts");sources[k]=raw
q=json.loads(z.read("canvas-smoke/receipt.json"))
assert q["classification"]=="confirmed_consumer_smoke_gap" and q["classificationVerified"] is True and q["compiler"]=="6.0.2" and q["originalPackageUnchanged"] is True
assert q["originalDeclarationSha256"]==sha(decl) and q["intentionalMutantSha256"]==sha(mut) and q["legacySmokeSha256"]==sha(legacy) and q["enhancedSmokeSha256"]==sha(enhanced)
assert z.read("canvas-smoke-exit.txt")==b"0\n" and b"Version 6.0.2" in z.read("test-toolchain.log")
actual_cases=[];roots=set();total_res=0
for view in ("original","mutant"):
 for mode in ("bundler","nodenext"):
  for kind in ("legacy","html","offscreen","invalid","enhanced"):
   label="-".join([view,mode,kind]);prefix="canvas-smoke/"+label
   raw=z.read(prefix+".ts");conf=z.read(prefix+".tsconfig.json");stdout=z.read(prefix+".stdout.log");stderr=z.read(prefix+".stderr.log")
   assert raw==sources[kind]
   c=json.loads(conf);assert c=={"compilerOptions":{"target":"ES2022","module":"ESNext"if mode=="bundler"else"NodeNext","moduleResolution":"Bundler"if mode=="bundler"else"NodeNext","lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"files":["type-smoke.ts"]}
   log=(stdout+stderr).decode();err=[]
   for line in log.splitlines():
    if re.search(r"\berror TS\d+:",line):
     match=re.fullmatch(r"(.+)\((\d+),(\d+)\): error TS(\d+): (.+)",line);assert match,line
     f,l,col,code,msg=match.groups();err.append([Path(f).name,int(l),int(col),int(code),msg])
   expected_errors=[];param="HTMLCanvasElement | OffscreenCanvas" if view=="original"else"HTMLCanvasElement"
   if kind=="invalid":
    expected_errors=[["type-smoke.ts",i,col,2345,"Argument of type '{ width: number; height: number; }' is not assignable to parameter of type '"+param+"'."]for i,col in ((4,38),(5,40))]
   elif view=="mutant"and kind in("offscreen","enhanced"):
    positions=((4,38),(5,40))if kind=="offscreen"else((28,23),(29,20))
    expected_errors=[["type-smoke.ts",i,col,2345,"Argument of type 'OffscreenCanvas' is not assignable to parameter of type 'HTMLCanvasElement'."]for i,col in positions]
   assert err==expected_errors,(label,err)
   matches=re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '([^']+)'",log)
   want={"@tria-rs/web":"dist/index.d.ts","@tria-rs/web/gpu":"dist/gpu.d.ts"};assert len(matches)==2 and {x[0]for x in matches}==set(want)
   resolution=[]
   for spec,path in matches:
    suffix=f"/{view}/node_modules/@tria-rs/web/"+want[spec];assert path.endswith(suffix) and "/tria-r37-type-smoke-" in path
    roots.add(path.removesuffix(suffix));resolution.append([spec,want[spec]])
   total_res+=len(resolution)
   actual_cases.append({"label":label,"exit":2 if expected_errors else 0,"diagnostics":err,"sourceSha256":sha(raw),"configSha256":sha(conf),"stdoutSha256":sha(stdout),"stderrSha256":sha(stderr),"resolutionRows":resolution})
assert len(roots)==1 and len(actual_cases)==20 and total_res==40 and actual_cases==q["cases"]
assert q["checks"]==[{"label":c["label"],"passes":True}for c in actual_cases]
assert json.loads(z.read("canvas-smoke.log"))==q
results[a["name"]]["typeMutationIndependentReplay"]={"classification":q["classification"],"cases":20,"publicResolutionRows":40,"legacyOriginalAndMutantBothModesPass":True,"enhancedOriginalBothModesPass":True,"enhancedMutantBothModesFailExact2TS2345":True,"independentOffscreenMutantBothModesFailExact2TS2345":True,"structuralInvalidBothViewsBothModesExact2TS2345":True,"all65OriginalBeforeAfter":True,"sourceSmokeSha256":sha(legacy),"enhancedSmokeSha256":sha(enhanced),"receiptSha256":sha(z.read("canvas-smoke/receipt.json"))}
print(json.dumps({"source":source,"tree":tree,"allExact":True,"physicsProfilesIdentical":True,"results":results},indent=2))
