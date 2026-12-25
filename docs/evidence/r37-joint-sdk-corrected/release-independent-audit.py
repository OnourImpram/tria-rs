import hashlib,io,json,re,stat,sys,tarfile,zipfile
from pathlib import Path,PurePosixPath
D=Path("tria-evidence");p=D/"r37-joint-web-corrected.zip"
pins=json.loads(sys.argv[1]);proof=json.loads(sys.argv[2]);source_bytes=json.loads(sys.argv[3]);adapt=json.loads(sys.argv[4]);pairs=json.loads(sys.argv[5])
sha=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:[len(b),sha(b)]
def safe(n):
 q=PurePosixPath(n);return n==q.as_posix()and not q.is_absolute()and ".."not in q.parts and "\\"not in n
def checkz(path,bsize,bsha,n):
 raw=path.read_bytes();assert len(raw)==bsize and sha(raw)==bsha
 z=zipfile.ZipFile(io.BytesIO(raw));names=z.namelist();assert len(names)==n==len(set(names))==len({k.casefold()for k in names}) and not z.testzip()
 assert all(safe(k)and not z.getinfo(k).is_dir()and stat.S_IFMT(z.getinfo(k).external_attr>>16)in(0,stat.S_IFREG)for k in names)
 rows=[(k.removeprefix("./"),h)for h,k in(l.split("  ",1)for l in z.read("SHA256SUMS").decode().splitlines())];m=dict(rows)
 assert len(rows)==len(m)==n-1 and set(m)==set(names)-{"SHA256SUMS"}and all(sha(z.read(k))==h for k,h in m.items());return z
z=checkz(p,180025,"11cc8def4386b894ef0cf3eace858c88ede62e21b1fb3b26572ccdf9d7ef6b16",53)
fresh=checkz(D/"r36-fresh-web-release-audit.zip",4890750,"c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d",163)
baseline=checkz(D/"tria-r37-joint-web-baselines-baseline.zip",128655,"1c3106f7d8f6d649181acfd609084152dd122578b183e86ad47caf78df22f748",123)
assert z.read("source.txt").decode().splitlines()==["18579cabd2ceaa8c2f70aed940f83c27e4bde3e1","7c150399141d46137b70649b6a4fce2c92b0eb1c","55722ea35e09b5c10ec070fceae349b58b337aa1","da14781747e1e2be46cd0e40638613fdebd8784a","0452a76e5a617618cebd054131260fe559488fc9"]
assert sorted(z.read("source-paths.txt").decode().splitlines())==sorted(x["path"]for x in pins)
assert sorted(z.read("source-fixtures.sha256").decode().splitlines())==sorted(x["sha256"]+"  "+x["path"]for x in pins)
assert sorted(z.read("source-fixtures.git-tree.txt").decode().splitlines())==sorted(x["mode"]+" blob "+x["sha"]+"\t"+x["path"]for x in pins)
assert sorted(z.read("helper-paths.txt").decode().splitlines())==[".github/workflows/ci.yml",".github/workflows/r37-joint-web-corrected.yml"]
assert z.read("npm-web-package-report.json")==fresh.read("npm/web-package-report.json")==baseline.read("npm-web-package-report.json")
report=json.loads(z.read("npm-web-package-report.json"));exp={r["path"]:[r["bytes"],r["sha256"]]for r in report["files"]};assert len(exp)==65
tgz=fresh.read("npm/tria-rs-web-1.0.0.tgz");assert sha(tgz)=="075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a"
with tarfile.open(fileobj=io.BytesIO(tgz),mode="r:gz")as t:
 actual={}
 for m in t.getmembers():
  assert m.isfile()and m.name.startswith("package/")and safe(m.name);name=m.name.removeprefix("package/");assert name not in actual;actual[name]=t.extractfile(m).read()
 assert {k:pin(v)for k,v in actual.items()}==exp
source_engine=source_bytes["engine"].encode();source_controls=source_bytes["controls"].encode()
assert pin(source_engine)==[68356,"84c2e6d88b5804a832a637cbadf4496e03b6750dec358523479f0acd531dd45a"]
assert pin(source_controls)==[11997,"056288abad7c1a680fcc79683518612a51153fc4844373bcb46a3c49c2d5f98d"]
def once(b,x,y):
 assert b.count(x)==1;return b.replace(x,y,1)
l0=proof["csmOld"].encode();l1=proof["csmNew"].encode();aa=proof["animateAnchor"].encode();ai=proof["animateInsert"].encode()
csm_src=z.read("actual-csm-engine.ts");anim_src=z.read("actual-animation-engine.ts")
assert csm_src==once(source_engine,aa+ai,aa) and anim_src==once(source_engine,l1,l0)
assert once(csm_src,l1,l0)==once(anim_src,aa+ai,aa)==actual["src/engine.ts"]
assert pin(csm_src)==[68324,"1ce309b5e3d03881479273a3312b353291bb24f9fcc08952879cedc43f7ac61e"]and pin(anim_src)==[67891,"b8aec372327142684e652317330c6b4f02a460126aeb1f693328270772c9a681"]
combined=z.read("actual-combined-engine.js");old=actual["dist/engine.js"]
# Independently isolate exact whole CSM call/comment region by unique fixed common boundaries.
start=b'        checkOptions("sun shadow", chosen, SUN_SHADOW_KEYS);\n'
end=b'        return this;\n    }\n    /** Short form of {@link setSunShadow}. */'
def span(b):
 assert b.count(start)==b.count(end)==1;return b.split(start,1)[1].split(end,1)[0]
old_light=span(old);new_light=span(combined);assert old_light in old and new_light in combined and old_light!=new_light
assert b'Number.isInteger(value)'in new_light and b'count("csm.cascade_count"'in new_light and b'count("csm.resolution"'in new_light
old_animate=b"    animate(frame, options = {}) {\n";new_animate=old_animate+b"        assertEngineLive(this.raw);\n"
assert once(once(combined,new_light,old_light),new_animate,old_animate)==old
csm_js=z.read("actual-csm-engine.js");anim_js=z.read("actual-animation-engine.js")
assert csm_js==once(combined,new_animate,old_animate)and anim_js==once(combined,new_light,old_light)
assert once(csm_js,new_light,old_light)==once(anim_js,new_animate,old_animate)==old
receipt=json.loads(z.read("causal-views.json"));changed={"dist/engine.js","dist/engine.js.map","dist/controls.js","dist/controls.js.map"}
combined_dist={k:v for k,v in exp.items() if k.startswith("dist/")}
for n in changed:combined_dist[n]=pin(z.read("actual-combined-"+Path(n).name))
assert len(combined_dist)==30 and receipt["combinedDistMembers"]==combined_dist
assert set(receipt["combinedChangedDistMembers"])==changed and all(combined_dist[n]!=exp[n]for n in changed)
assert receipt["actualCombinedJavaScriptInverseExact"] and receipt["sourceInverseExact"] and receipt["engineDeclarationsUnchanged"]
csm_map=dict(exp);csm_map.update({"src/engine.ts":pin(csm_src),"dist/engine.js":pin(csm_js)})
anim_map=dict(exp);anim_map.update({"src/engine.ts":pin(anim_src),"dist/engine.js":pin(anim_js),"src/controls.ts":pin(source_controls),"dist/controls.js":pin(z.read("actual-combined-controls.js")),"dist/controls.js.map":pin(z.read("actual-combined-controls.js.map"))})
for label,want in (("csm",csm_map),("animation",anim_map)):
 row=receipt["views"][label];delta={n for n in want if want[n]!=exp[n]}
 assert row["all65"]==want and set(row["changedMembers"])==delta and row["baseArchiveSha256"]==report["archiveSha256"]
 assert row["originalEngineSourceMapRetainedNonexecuted"]is True and row["isolatedCompilerEmissionClaim"]is row["npmRepackClaim"]is False and len(want)==65
 assert want["dist/engine.js.map"]==exp["dist/engine.js.map"] and all(want[n]==v for n,v in exp.items()if n.startswith("wasm/")or n.endswith(".d.ts"))
pre=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
assert pre["packageMembers"]==exp and pre["exactAllBytes"]is True and post=={"originalMembers":65,"originalExactBeforeAfter":True,"causalViewsPostExact":{"csm":65,"animation":65},"originalNpmSha256":report["archiveSha256"]}
for row in adapt:
 f=Path(row["path"]).name;stem=Path(f).stem
 a=z.read(stem+".original.mjs");b=z.read(stem+".installed.mjs")
 assert pin(a)==[row["sourceBytes"],row["sourceSha256"]]and pin(b)==[row["adaptedBytes"],row["adaptedSha256"]]
 inv=b
 for x,y in reversed(pairs):inv=once(inv,y.encode(),x.encode())
 assert inv==a
 assert [i+1 for i,(x,y)in enumerate(zip(a.splitlines(),b.splitlines()))if x!=y]==row["changedLines"]
 assert a==baseline.read(stem+".original.mjs")and b==baseline.read(stem+".installed.mjs")
for label,count in(("sdk",336),("retained-renderer-loop",5),("sun-shadow",10),("animation",7)):
 assert z.read(label+"-exit.txt")==b"0\n"
 log=z.read(label+".log").decode()
 for k,v in (("tests",count),("pass",count),("fail",0),("skipped",0),("cancelled",0),("todo",0)):
  assert re.findall(r"(?m)^# "+k+r" (\d+)\s*$",log)==[str(v)],(label,k)
shadow=json.loads(z.read("sun-shadow-receipt.json"));animation=json.loads(z.read("animation-receipt.json"))
for r,label in ((shadow,"sun-shadow"),(animation,"animation")):
 assert r["classificationVerified"]is True and (r["classification"],r["targetPass"],r["originalExit"])==("no_gap_observed",True,0)
 assert r["logSha256"]==sha(z.read(label+".log"))
assert len(shadow["witnesses"])==8 and all(w["rawCalls"]==0 and w["sceneUnchanged"]and w["rejected"]and w["rgbaBefore"]==w["rgbaAfter"]=="7bbdcac997d379abbc9d40a7fc840aaa3145ff61bdb598831beed1fb3ea35676"for w in shadow["witnesses"])
oldshadow=json.loads(baseline.read("sun-shadow-receipt.json"));assert [(x["entry"],x["name"],x["rgbaBefore"],x["rgbaAfter"])for x in shadow["witnesses"]]==[(x["entry"],x["name"],x["rgbaBefore"],x["rgbaAfter"])for x in oldshadow["witnesses"]]
assert len(animation["targetRows"])==6 and animation["actualModuleAdmissionCases"]==6 and animation["structuralCustomControl"]is True
oldanim=json.loads(baseline.read("animation-receipt.json"));assert animation["customControl"]==oldanim["customControl"]
assert b"Version 6.0.2"in z.read("test-toolchain.log")
out={"artifact":17807723431,"bytes":p.stat().st_size,"sha256":sha(p.read_bytes()),"members":53,"manifestRows":52,"manifestSha256":sha(z.read("SHA256SUMS")),"priorNpm65Exact":True,"combinedDistChanged":sorted(changed),"combinedEmitted":{k:combined_dist[k]for k in sorted(changed)},"bothDeclarationsExact":True,"causalViews":{"csm":{"delta":sorted(n for n in csm_map if csm_map[n]!=exp[n]),"originalEngineMapRetained":True,"engineJs":pin(csm_js)},"animation":{"delta":sorted(n for n in anim_map if anim_map[n]!=exp[n]),"originalEngineMapRetained":True,"engineJs":pin(anim_js)}},"actualSdk":336,"retainedRendererLoop":5,"csmActual":10,"animationActual":7,"csmAllEightRgbaExact":True,"animationCustomControlExact":True,"sourceAndActualEmitInverseExact":True,"allExact":True}
print(json.dumps(out,indent=2))
