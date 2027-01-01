#!/usr/bin/env python3
"""Exact R109 text source/installed witness. No build, pack, install or remote calls."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

P=argparse.ArgumentParser()
for k in ("lane","consumer","out"):
    P.add_argument("--"+k,type=Path,required=True)
A=P.parse_args()
L,Q,O=map(Path.resolve,(A.lane,A.consumer,A.out))
S=L/"packages/tria-web"
assert not O.exists() and (Q/"node_modules/@tria-rs/web/package.json").is_file()
O.mkdir()
H=lambda b:hashlib.sha256(b).hexdigest()
ENTRY=("base","gpu-entry-cpu")
SHA_FONT="2d5e56d3456f7d81758a7c10816728edc173d9b1f7b0c13634c984000e88b26a"
TYPES="r109-text-geometry.types.ts"
PIN={
 "r109-text-geometry.test.mjs":"b141d70d2f55340326920a0ff0f31189510e2647c0a254b3efbc4bfbbc838f3b",
 "r109-text-safety-supplement.test.mjs":"c63466badfb65ceec554a7d105472e224012d592ab92ef45002265a4c6a32082",
 "r109-text-parity.test.mjs":"5bbdabc0e0a9e0df37952abbfbef87d469da188173747ca98aed1b242373e74e",
 TYPES:"3dd81e297bb0ccdc0d5a19b4a4db24c1930993f25dbfe9f4bd9bde05180f3034"}
INSTALLED_PIN={
 "r109-text-geometry.test.mjs":"32b27c04e5bd64583870251377031a4e26032d7f1ff9dc9280ba6aecc57dce0f",
 "r109-text-safety-supplement.test.mjs":"e70a2ab04334b171d28ece1462ee4893eb8a11e556f8fc72ac6713c6ba751f0f",
 "r109-text-parity.test.mjs":"553a703e5fc6036bfca3ecaaa218966660bfedfe34169affdb905b2f105fefb2",
 TYPES:"b25a2992d63a0906b5375afe5efc06008760663b41ae752f60738182eefe295a"}
IMPORTS=[
 ("../src/index.ts","@tria-rs/web"),
 ("../src/gpu.ts","@tria-rs/web/gpu"),
 ("../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"),
 ("../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js")]
CASES_SDK=("output-one-byte-under","source-one-byte-over","text-one-scalar-over","size-infinite","size-zero","depth-negative","bevel-admission","shared-backing","bad-font")
CASES_RAW=("raw-output-one-byte-under","raw-source-one-byte-over","raw-text-one-scalar-over","raw-size-infinite","raw-size-zero","raw-depth-negative","raw-bevel","raw-bad-font")
GEOM_TITLES=("healthy existing SDK independent rectangle, render, pick, GLB","healthy existing raw independent geometry","missing SDK font geometry, analytic rectangle and independent input ownership","missing raw font geometry and bounded admission")
SAFETY_TITLES=("R109 safety healthy SDK allocator/payload control","R109 safety healthy raw allocator/payload control","R109 safety SDK output/source/text boundary and atomic ID rejection","R109 safety raw output/source/text boundary and atomic ID rejection")
SPEC={
 "r109-text-geometry.test.mjs":("R109_WEB_TEXT",[e+" "+x for e in ENTRY for x in GEOM_TITLES],4),
 "r109-text-safety-supplement.test.mjs":("R109_TEXT_SAFETY",[e+" "+x for e in ENTRY for x in SAFETY_TITLES],38),
 "r109-text-parity.test.mjs":("R109_TEXT_PARITY",["R109 exact independent source/SDK/raw text packets on both CPU-capable entries"]+[e+" exact ordinary text input and owner fence" for e in ENTRY],4)
}
def jsload(s):
    def pairs(kv):
        out={}
        for k,v in kv:
            assert k not in out
            out[k]=v
        return out
    return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def transform(source,name):
    assert H(source)==PIN[name],name
    repl=IMPORTS.copy()
    if name!=TYPES:
        sep=", " if name=="r109-text-geometry.test.mjs" else ","
        for mod in ("tria_wasm","tria_wasm_gpu"):
            repl.append((f'new URL("../wasm/{mod}_bg.wasm"{sep}import.meta.url)',f'new URL(import.meta.resolve("@tria-rs/web/wasm/{mod}_bg.wasm"))'))
    out=source
    for a,b in repl:
        a,b=a.encode(),b.encode()
        assert out.count(a)==1,(name,a)
        out=out.replace(a,b)
    back=out
    for a,b in reversed(repl):
        a,b=a.encode(),b.encode()
        assert back.count(b)==1,(name,b)
        back=back.replace(b,a)
    assert back==source and H(out)==INSTALLED_PIN[name]
    return out,repl
def capture(d,label,cmd,cwd):
    (d/(label+".command.json")).write_text(json.dumps(cmd)+"\n")
    r=subprocess.run(cmd,cwd=cwd,capture_output=True)
    (d/(label+".stdout")).write_bytes(r.stdout)
    (d/(label+".stderr")).write_bytes(r.stderr)
    (d/(label+".exit")).write_text(str(r.returncode)+"\n")
    return r
def hexsha(s):return isinstance(s,str) and re.fullmatch("[a-f0-9]{64}",s) is not None
def check_rows(name,rows):
    if name.startswith("r109-text-geometry."):
        assert [(r["entry"],r["case"]) for r in rows]==[(e,c) for e in ENTRY for c in ("healthy-sdk","healthy-raw")]
        for r in rows:
            if r["case"]=="healthy-sdk":
                assert set(r)=={"entry","case","fontBytes","fontSha256","rgba","glb"} and r["fontBytes"]==420 and r["fontSha256"]==SHA_FONT and hexsha(r["rgba"]) and hexsha(r["glb"])
            else: assert set(r)=={"entry","case","packet"} and hexsha(r["packet"])
    elif "safety" in name:
        assert [(r["entry"],r["case"]) for r in rows]==[(e,c) for e in ENTRY for c in ("healthy-sdk-id-payload","healthy-raw-id-payload",*CASES_SDK,*CASES_RAW)]
        for r in rows:
            c=r["case"]
            if c.startswith("healthy-"):
                assert set(r)=={"entry","case","knownId","payload","telemetry"} and r["knownId"]==2 and r["payload"]==152 and isinstance(r["telemetry"],dict)
            else:
                i=(CASES_RAW if c.startswith("raw-") else CASES_SDK).index(c)
                assert set(r)=={"entry","case","error","expectedNext","actualNext","existingUnchanged"}
                assert type(r["expectedNext"]) is int and r["actualNext"]==r["expectedNext"]==i+5 and r["existingUnchanged"] is True
                err=r["error"];assert set(err)=={"name","message"} and err["name"] in ("Error","TypeError","RangeError") and isinstance(err["message"],str) and err["message"]
    else:
        assert [(r["text"],r["depth"]) for r in rows]==[(x,y) for x in ("I","O") for y in (0,.2)]
        for r in rows:assert set(r)=={"text","depth","bytes","sha256"} and type(r["bytes"]) is int and 20<r["bytes"]<=16*1024*1024+20 and hexsha(r["sha256"])
        assert rows[0]["bytes"]==172 and rows[1]["bytes"]==932
def tap(r,name):
    prefix,titles,n=SPEC[name]
    assert r.returncode==0 and not r.stderr
    log=r.stdout.decode()
    assert log.splitlines().count("TAP version 13")==1
    assert re.findall(r"^# Subtest: (.+)$",log,re.M)==titles
    assert re.findall(r"^ok \d+ - (.+)$",log,re.M)==titles
    assert not re.search(r"^not ok ",log,re.M)
    assert re.findall(r"^1\.\.(\d+)$",log,re.M)==[str(len(titles))]
    for key,val in {"tests":len(titles),"pass":len(titles),"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert re.findall(r"^# "+key+r" (\d+)$",log,re.M)==[str(val)]
    rows=[jsload(x.removeprefix("# "+prefix+" ")) for x in log.splitlines() if x.startswith("# "+prefix+" ")]
    assert len(rows)==n
    check_rows(name,rows)
    return rows
result={"tests":{},"types":[],"failures":[]}
for name in SPEC:
    d=O/name;d.mkdir()
    src=S/"test"/name;target=Q/name;assert not target.exists()
    original=src.read_bytes();installed,repl=transform(original,name)
    target.write_bytes(installed);(d/"source.mjs").write_bytes(original);(d/"installed.mjs").write_bytes(installed)
    outcomes=[]
    for mode,path,cwd in (("source",src,L),("installed",target,Q)):
        r=capture(d,mode,["node","--test","--test-reporter=tap",str(path)],cwd)
        try:outcomes.append(tap(r,name))
        except Exception as e:result["failures"].append({"scope":name,"mode":mode,"error":repr(e)})
    if len(outcomes)==2:
        if outcomes[0]!=outcomes[1]:result["failures"].append({"scope":name,"mode":"source-installed-marker-join","error":"row mismatch"})
        else:result["tests"][name]={"sourceSHA256":H(original),"installedSHA256":H(installed),"inverseExact":True,"replacements":len(repl),"countEach":len(SPEC[name][1]),"markerRowsEach":len(outcomes[0]),"markerJoin":True}
d=O/"types";d.mkdir();src=S/"test"/TYPES;target=Q/TYPES
assert not target.exists()
original=src.read_bytes();installed,repl=transform(original,TYPES)
target.write_bytes(installed);(d/"source.ts").write_bytes(original);(d/"installed.ts").write_bytes(installed)
compiler=S/"node_modules/typescript/bin/tsc";assert compiler.is_file()
for mode,path in (("source",src),("installed",target)):
    for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        label=mode+"-"+res;cfg=d/(label+".json")
        cfg.write_text(json.dumps({"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":res,"allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(path)]},sort_keys=True)+"\n")
        r=capture(d,label,["node",str(compiler),"--project",str(cfg)],Q)
        if r.returncode or r.stderr or r.stdout:result["failures"].append({"scope":"types","mode":label,"error":"nonzero or diagnostics"})
        else:result["types"].append(label)
result["typesFixture"]={"sourceSHA256":H(original),"installedSHA256":H(installed),"inverseExact":True,"replacements":len(repl)}
result["scope"]="actual fresh Web SDK and raw text paths on both CPU-capable entries, not physical GPU"
result["status"]="FAIL" if result["failures"] else "PASS"
(O/"receipt.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
assert not result["failures"] and len(result["types"])==4 and len(result["tests"])==3 and sum(x["countEach"] for x in result["tests"].values())==19
