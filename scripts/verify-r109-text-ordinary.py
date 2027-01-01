#!/usr/bin/env python3
"""R109 ordinary text joined witness. Reuse source aggregate and one installed package.
Never rebuild, pack, install, rerun source, or run external tools except installed
Node fixtures and source type checks through the canonical staging consumer.
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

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
    for key,val in {"tests":len(titles),"suites":0,"pass":len(titles),"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert re.findall(r"^# "+key+r" (\d+)$",log,re.M)==[str(val)]
    rows=[jsload(x.removeprefix("# "+prefix+" ")) for x in log.splitlines() if x.startswith("# "+prefix+" ")]
    assert len(rows)==n
    check_rows(name,rows)
    assert_old_healthy(name,rows)
    return rows

# Actual OLD provider run 53121391572, exact 4 healthy geometry +4 healthy
# safety rows from nested raw actual stdout, not a synthetic baseline.
OLD_RGBA="f59dbb56c85242b600e3c1d86ccad5b0a2d6a0408463d633a01c4fad58672e2c"
OLD_GLB="0e2200a50fdc513958e8b7f0500137e71e2a7f0abdd57dd4955ab21c24ecf49f"
OLD_PACKET="745989b5043751c69ac188cacc2f1fe04f08c385c07daa09cd1f4b966cee9ec4"
OLD_TELEMETRY={"active_particles":0,"draws":0,"frame_count":0,"height":80,"nodes":0,"physics_bodies":0,"shaders":0,"splats":0,"triangles":0,"version":"1.0.0","width":80}
OLD_GEOM=[r for e in ENTRY for r in (
    {"entry":e,"case":"healthy-sdk","fontBytes":420,"fontSha256":SHA_FONT,"rgba":OLD_RGBA,"glb":OLD_GLB},
    {"entry":e,"case":"healthy-raw","packet":OLD_PACKET})]
OLD_SAFETY=[{"entry":e,"case":c,"knownId":2,"payload":152,"telemetry":OLD_TELEMETRY}
            for e in ENTRY for c in ("healthy-sdk-id-payload","healthy-raw-id-payload")]
def assert_old_healthy(name,rows):
    if name=="r109-text-geometry.test.mjs":assert rows==OLD_GEOM
    if name=="r109-text-safety-supplement.test.mjs":
        assert [r for r in rows if r["case"].startswith("healthy-")]==OLD_SAFETY
def meta(result):
    return {"exit":result.returncode,
            "stdoutBytes":len(result.stdout),"stdoutSha256":H(result.stdout),
            "stderrBytes":len(result.stderr),"stderrSha256":H(result.stderr)}
def installed_type(source):
    return transform(source,TYPES)[0]
def packed(stage,consumer):
    # This function runs once, against the package already built and installed
    # by npm_consumer.py. The installed type fixture is already in its aggregate
    # Bundler/NodeNext test with all existing fixtures.
    tests={}
    for name in SPEC:
        original=(stage/"test"/name).read_bytes()
        installed,repl=transform(original,name)
        target=consumer/name
        assert not target.exists()
        target.write_bytes(installed)
        r=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True)
        print(r.stdout.decode(),end="",flush=True)
        if r.stderr:print(r.stderr.decode(),end="",flush=True)
        rows=tap(r,name)
        tests[name]={"sourceFixtureSha256":H(original),"installedFixtureSha256":H(installed),
                     "literalReplacements":len(repl),"inverseExact":True,
                     "tests":len(SPEC[name][1]),"passed":len(SPEC[name][1]),"markerRows":len(rows),
                     "rows":rows,"actualTapStdout":r.stdout.decode(),**meta(r)}
    typ=stage/"test"/TYPES
    original=typ.read_bytes()
    installed,repl=transform(original,TYPES)
    assert installed==(consumer/TYPES).read_bytes()
    checks={}
    config_path=consumer/"r109-text-source-tsconfig.json"
    assert not config_path.exists()
    compiler=stage/"node_modules/typescript/bin/tsc"
    for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":res,
                 "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                 "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        r=subprocess.run(["node",str(compiler),"--project",str(config_path),"--pretty","false"],cwd=consumer,capture_output=True)
        if r.stdout:print(r.stdout.decode(),end="",flush=True)
        if r.stderr:print(r.stderr.decode(),end="",flush=True)
        assert r.returncode==0 and not r.stderr and not r.stdout
        checks[res]=meta(r)
        print("R109 direct-source strict text declarations passed:",res)
    config_path.unlink()
    return {"tests":tests,"sourceTypeFixtureSha256":H(original),"installedTypeFixtureSha256":H(installed),
            "typeLiteralReplacements":len(repl),"typeInverseExact":True,
            "sourceTypeChecks":checks,"sourceTypeResolutions":["Bundler","NodeNext"]}

def source_observation(stdout):
    # Accept the actual aggregate reporter (spec/TAP), never rerun or create
    # artificial per-fixture TAP. Titles are scoped to our frozen names.
    lines=stdout.splitlines()
    spec=[l for l in lines if l.startswith("ℹ tests ")]
    aggregate=[l for l in lines if l.startswith("# tests ")]
    assert len(spec)+len(aggregate)==1
    prefix="ℹ " if spec else "# "
    total_line=(spec or aggregate)[0]
    assert re.fullmatch(re.escape(prefix)+r"tests [1-9][0-9]*",total_line)
    total=int(total_line.split()[-1]);assert total>=19
    for key,val in {"suites":0,"pass":total,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [l for l in lines if l.startswith(prefix+key+" ")]==[f"{prefix}{key} {val}"]
    if not spec:
        # Aggregate TAP top-level plan counts top-level subtests, whereas
        # # tests includes descendants. Verify both without conflating them.
        plan=[int(m[1]) for l in lines if (m:=re.fullmatch(r"1\.\.([1-9][0-9]*)",l))]
        assert lines.count("TAP version 13")==1 and len(plan)==1 and plan[0]<=total
        results=[(m[1],int(m[2])) for l in lines if (m:=re.match(r"^(ok|not ok) ([1-9][0-9]*) - ",l))]
        assert results==[("ok",i) for i in range(1,plan[0]+1)]
    out={}
    for name,(marker,titles,n) in SPEC.items():
        own="|".join(re.escape(t) for t in titles)
        pattern=re.compile((r"✔ ("+own+r") \([0-9]+(?:\.[0-9]+)?ms\)") if spec else (r"ok [1-9][0-9]* - ("+own+r")"))
        assert [m[1] for l in lines if (m:=pattern.fullmatch(l))]==titles
        if not spec:assert [l.removeprefix("# Subtest: ") for l in lines if l.startswith("# Subtest: ") and l.removeprefix("# Subtest: ") in titles]==titles
        tag=("" if spec else "# ")+marker+" "
        raw=[l.removeprefix(tag) for l in lines if l.startswith(tag)]
        assert len(raw)==sum(marker+" " in l for l in lines)==n
        rows=[jsload(s) for s in raw]
        check_rows(name,rows);assert_old_healthy(name,rows)
        out[name]={"tests":len(titles),"passed":len(titles),"markerRows":n,"rows":rows}
    return {"reporter":"spec" if spec else "tap","aggregateTests":total,"aggregatePasses":total,"tests":out}

def join(source_log,package_report,source_dir):
    from types import SimpleNamespace
    for name in PIN:
        original=(source_dir/name).read_bytes()
        transform(original,name)
    source=source_observation(source_log.read_text(encoding="utf-8"))
    packed=jsload(package_report.read_text(encoding="utf-8"))["textGeometryWitness"]
    assert set(packed)=={"tests","sourceTypeFixtureSha256","installedTypeFixtureSha256","typeLiteralReplacements",
                         "typeInverseExact","sourceTypeChecks","sourceTypeResolutions","types"}
    assert set(packed["tests"])==set(SPEC)
    for name,w in packed["tests"].items():
        raw=w["actualTapStdout"].encode()
        assert set(w)=={"sourceFixtureSha256","installedFixtureSha256","literalReplacements","inverseExact","tests","passed","markerRows","rows","actualTapStdout","exit","stdoutBytes","stdoutSha256","stderrBytes","stderrSha256"}
        expected={"sourceFixtureSha256":PIN[name],"installedFixtureSha256":INSTALLED_PIN[name],
                  "literalReplacements":6,"inverseExact":True,**source["tests"][name],
                  "actualTapStdout":w["actualTapStdout"],"exit":0,"stdoutBytes":len(raw),"stdoutSha256":H(raw),
                  "stderrBytes":0,"stderrSha256":H(b"")}
        assert w==expected
        # Revalidate exact existing actual installed stdout (no fresh run).
        assert tap(SimpleNamespace(returncode=0,stdout=raw,stderr=b""),name)==w["rows"]
    assert packed["sourceTypeFixtureSha256"]==PIN[TYPES] and packed["installedTypeFixtureSha256"]==INSTALLED_PIN[TYPES]
    assert packed["typeLiteralReplacements"]==4 and packed["typeInverseExact"] is True
    assert packed["sourceTypeResolutions"]==["Bundler","NodeNext"]
    assert packed["sourceTypeChecks"]=={mode:{"exit":0,"stdoutBytes":0,"stdoutSha256":H(b""),"stderrBytes":0,"stderrSha256":H(b"")} for mode in ("Bundler","NodeNext")}
    assert packed["types"]=={"fixtureSha256":INSTALLED_PIN[TYPES],"resolutions":["Bundler","NodeNext"]}
    return {"schema":"tria-r109-bounded-text-ordinary-source-installed-v1","source":source,
            "installed":packed,"sourceLogSha256":H(source_log.read_bytes()),"packageReportSha256":H(package_report.read_bytes()),
            "sourceInstalledMarkerRowsExact":True,"historicalOldHealthyExact":True,
            "sourceInstalledStrictTypeResolutions":["Bundler","NodeNext"],"noRepeatedRuntime":True}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("source-log","package-report","source-dir"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(join(a.source_log,a.package_report,a.source_dir),sort_keys=True,separators=(",",":")))
