#!/usr/bin/env python3
"""Hosted old-R100 SDK proof. Uses the exact accepted R99 source + authenticated original npm bytes."""
import argparse
import hashlib
import io
import json
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

BASE = "cbb08792f5fd235deb08765d616d39da9b6d7da5"
TREE = "17cec5b0d434d328a4d15879d3483603a9ee7715"
ZIP_SHA = "66e192d3ef4009fe5609bef1ffbb486b306f6a7b4d49aa7d78aa9512b29d1d59"
TGZ_SHA = "b3ff93942d1b7a667040a2938a24379b58bced2dd5b9c5618940321ffb35bb34"
TGZ_BYTES = 3431853
MEMBERS = 70
PREFIX = "packages/tria-web/"
FIXTURE = "r100-light-binding"
GUARD_SHA = "134bf3f1da5d79a458ae59abce9a23a7fca8739cb10bf3b1f295012f287c79f2"
R44_SHA = "8554b848a1bc63136c1147e94955a855069dc51176e1c57adf5af8c2972dbbd4"
LOCK_SHA = "c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037"
PACKAGE_SHA = "ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"
IMPORTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
)
WASM = (
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../wasm/tria_wasm.js"', b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"', b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)
STRICT_MODES = (("ESNext", "Bundler"), ("NodeNext", "NodeNext"))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
    assert path.read_bytes() == data

def regular(path):
    assert stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink(), path
    return path.read_bytes()

def git(repo, *argv):
    return subprocess.check_output(["git", "-C", str(repo), *argv])

def old_blob(repo, path):
    return git(repo, "show", BASE + ":" + path)

def exact_old(repo, path):
    old = old_blob(repo, path)
    assert regular(repo / path) == old, path
    return old

def inverse(data, pairs):
    result = data
    for before, after in pairs:
        assert result.count(before) == 1 and result.count(after) == 0, before
        result = result.replace(before, after, 1)
    restored = result
    for before, after in reversed(pairs):
        assert restored.count(after) == 1
        restored = restored.replace(after, before, 1)
    assert restored == data
    return result

def guard(repo):
    path = repo / "scripts/verify-r100-light-binding.py"
    source = regular(path)
    assert sha(source) == GUARD_SHA
    scope = {"__name__": "r100_light_binding_frozen_guard", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), scope)
    return scope

def package_input(zip_path=None, tar_path=None):
    assert (zip_path is None) != (tar_path is None)
    if zip_path is not None:
        original = regular(zip_path)
        assert sha(original) == ZIP_SHA
        with zipfile.ZipFile(io.BytesIO(original)) as archive:
            name = "npm/tria-rs-web-1.0.0.tgz"
            assert archive.namelist().count(name) == 1
            data = archive.read(name)
        outer = {"path": str(zip_path.name), "sha256": sha(original), "bytes": len(original)}
    else:
        data = regular(tar_path)
        outer = None
    assert len(data) == TGZ_BYTES and sha(data) == TGZ_SHA
    return data, {"acceptedMainDiagnostic": outer, "bytes": len(data), "sha256": sha(data)}

def prepare(repo, control, work, tar_data):
    """Copy only exact old product source + generated bindings; no old SDK repack."""
    assert git(repo, "rev-parse", BASE + "^{tree}").decode().strip() == TREE
    old_product_paths = [p for p in git(repo, "ls-tree", "-r", "--name-only", BASE, "--", PREFIX+"src", PREFIX+"wasm").decode().splitlines()]
    assert len(old_product_paths) == 20, old_product_paths
    current = {p.relative_to(repo).as_posix() for sub in ("src", "wasm") for p in (repo/PREFIX/sub).rglob("*") if p.is_file()}
    assert current == set(old_product_paths)
    source = work / "source"
    installed = work / "installed"
    product_map = {}
    for path in [*old_product_paths, PREFIX+"package.json", PREFIX+"package-lock.json", PREFIX+"tsconfig.json"]:
        blob = exact_old(repo, path)
        product_map[path] = sha(blob)
        save(source / path.removeprefix(PREFIX), blob)
    assert product_map[PREFIX+"package-lock.json"] == LOCK_SHA
    assert product_map[PREFIX+"package.json"] == PACKAGE_SHA
    lock = json.loads(regular(source/"package-lock.json"))
    assert lock["packages"]["node_modules/typescript"]["version"] == "6.0.2"
    assert lock["packages"]["node_modules/typescript"]["integrity"] == "sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ=="
    native = exact_old(repo, "crates/tria-wasm/src/lights.rs")
    assert not re.search(rb"\bfn\s+light_binding\s*\(", native)
    product_map["crates/tria-wasm/src/lights.rs"] = sha(native)
    target = installed / "node_modules/@tria-rs/web"
    member_rows = []
    names = set()
    old_tree_paths = set(git(repo, "ls-tree", "-r", "--name-only", BASE, "--", PREFIX).decode().splitlines())
    with tarfile.open(fileobj=io.BytesIO(tar_data), mode="r:gz") as archive:
        for item in archive:
            name = item.name
            parts = name.split("/")
            assert len(parts) >= 2 and parts[0] == "package" and all(p not in ("", ".", "..") for p in parts)
            assert "\\" not in name and name not in names and item.isfile(), name
            names.add(name)
            relative = "/".join(parts[1:])
            data = archive.extractfile(item).read()
            assert len(data) == item.size
            authored = PREFIX + relative
            if authored in old_tree_paths:
                assert data == exact_old(repo, authored), relative
                role = "exact old authored/generated"
            else:
                assert relative.startswith("dist/"), relative
                role = "authenticated canonical compiled"
            save(target / relative, data)
            member_rows.append({"path": name, "bytes": len(data), "sha256": sha(data), "role": role})
    assert len(names) == MEMBERS
    assert all("package/"+p.removeprefix(PREFIX) in names for p in old_product_paths)
    assert regular(target/"package.json")==regular(source/"package.json")
    save(installed/"package.json", b'{"private":true,"type":"module"}\n')
    g = guard(control)
    runtime = regular(control / PREFIX / "test" / (FIXTURE+".test.mjs"))
    typ = regular(control / PREFIX / "test" / (FIXTURE+".types.ts"))
    runtime_inst = inverse(runtime, IMPORTS+WASM)
    type_inst = inverse(typ, IMPORTS)
    assert (sha(runtime), sha(runtime_inst), sha(typ), sha(type_inst)) == (
        g["SOURCE_SHA"],g["INSTALLED_SHA"],g["SOURCE_TYPE_SHA"],g["INSTALLED_TYPE_SHA"])
    old_control = exact_old(repo, PREFIX+"test/r44-light-inspection.types.ts")
    assert sha(old_control) == R44_SHA
    source_control = inverse(old_control, tuple((after,before) for before,after in IMPORTS))
    save(source/"test"/(FIXTURE+".test.mjs"), runtime)
    save(source/"test"/(FIXTURE+".types.ts"), typ)
    save(installed/(FIXTURE+".test.mjs"), runtime_inst)
    save(installed/(FIXTURE+".types.ts"), type_inst)
    save(source/"test/r44-light-inspection.types.ts", source_control)
    save(installed/"r44-light-inspection.types.ts", old_control)
    return source, installed, {"base": BASE, "baseTree": TREE, "oldProductSha256": product_map,
        "members": member_rows, "memberCount": len(names), "sourceWasmAndSrcCount": len(old_product_paths),
        "sourceFixtureSha256": sha(runtime), "installedFixtureSha256": sha(runtime_inst),
        "sourceTypeFixtureSha256": sha(typ), "installedTypeFixtureSha256": sha(type_inst),
        "legacyTypeSourceSha256": sha(source_control), "legacyTypeInstalledSha256": sha(old_control),
        "runtimeLiteralReplacements": 6, "typeLiteralReplacements": 2, "legacyTypeLiteralReplacements": 2,
        "allInverseExact": True, "packageRebuilt": False}

def command(out, name, argv, cwd):
    result = subprocess.run([str(a) for a in argv], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout,stderr = result.stdout, result.stderr
    save(out/(name+".stdout"),stdout)
    save(out/(name+".stderr"),stderr)
    row = {"argv":[str(a) for a in argv], "cwd":str(cwd), "exit":result.returncode,
           "stdout":{"file":name+".stdout","bytes":len(stdout),"sha256":sha(stdout)},
           "stderr":{"file":name+".stderr","bytes":len(stderr),"sha256":sha(stderr)}}
    save(out/(name+".command.json"),json_bytes(row))
    return result,row

ABSENCE = b'''import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {initTriaSync as initBase,TriaEngine as Base,Lights as BaseLights} from "../src/index.ts";
import {initTriaSync as initAssets,TriaEngine as Assets,Lights as AssetLights} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
for(const [entry,Engine,Lights,Raw] of [["CPU",Base,BaseLights,BaseRaw],["GPU-capable CPU",Assets,AssetLights,AssetRaw]]){
 const e=new Engine(8,8);try{
 const id=e.lights.addPoint({position:[1,2,3],color:[.25,.5,1],intensity:2,range:1});
 assert.deepEqual(e.lights.get(id),{kind:"point",position:[1,2,3],color:[.25,.5,1],intensity:2,range:1});
 const sdk=typeof e.lights.getBinding, sdkProto=typeof Lights.prototype.getBinding, raw=typeof Raw.prototype.light_binding;
 assert.equal(sdk,"undefined");assert.equal(sdkProto,"undefined");assert.equal(raw,"undefined");
 assert.equal(e.telemetry().frame_count,0);
 console.log(JSON.stringify({entry,id,sdk,sdkProto,raw,legacyKind:e.lights.get(id).kind,frames:e.telemetry().frame_count}));
 }finally{e.dispose();}
}
'''

def absence(source, installed, out):
    translated=inverse(ABSENCE,IMPORTS+WASM)
    save(source/"test/absence.mjs",ABSENCE)
    save(installed/"absence.mjs",translated)
    save(out/"absence-source.mjs",ABSENCE)
    save(out/"absence-installed.mjs",translated)
    rows=[]
    expected=[dict(entry=e,id=0,sdk="undefined",sdkProto="undefined",raw="undefined",legacyKind="point",frames=0)
              for e in ("CPU","GPU-capable CPU")]
    for name,root,path in (("source",source,"test/absence.mjs"),("installed",installed,"absence.mjs")):
        result,record=command(out,"absence-"+name,["node",path],root)
        assert result.returncode==0 and not result.stderr
        observed=[json.loads(l) for l in result.stdout.splitlines()]
        assert observed==expected
        rows.append({**record,"rows":observed})
    assert rows[0]["stdout"]["sha256"]==rows[1]["stdout"]["sha256"]
    return {"sourceProbeSha256":sha(ABSENCE),"installedProbeSha256":sha(translated),"rows":rows}

def runtime(control, source, installed, out):
    g=guard(control);observed=[];runs=[]
    for name,root,path in (("source",source,"test/"+FIXTURE+".test.mjs"),("installed",installed,FIXTURE+".test.mjs")):
        result,record=command(out,"runtime-"+name,["node","--test","--test-reporter=tap",path],root)
        assert result.returncode==1 and not result.stderr
        row=g["validate"](result.stdout.decode(),"red")
        runs.append(record);observed.append(row)
    assert observed[0]==observed[1]
    return {"guard":observed[0],"commands":runs}

def type_diagnostics(data, kind):
    """Only the frozen missing public symbols may explain the strict red run."""
    rows=[]
    for line in data.decode("utf-8").splitlines():
        match=re.fullmatch(r"(.+)\((\d+),(\d+)\): error TS(\d+): (.+)", line)
        assert match, line
        path,line_no,col,code,message=match.groups()
        assert re.split(r"[/\\]",path)[-1] == FIXTURE+".types.ts", path
        rows.append({"line":int(line_no),"column":int(col),"code":int(code),"message":message})
    assert len(rows) in (4,5), rows
    assert len({r["line"] for r in rows})==len(rows)
    by_line={r["line"]:r for r in rows}
    assert [r["line"] for r in rows]==sorted(by_line)
    assert set(by_line) in ({2,3,5,6},{2,3,5,6,23}), rows
    modules=("../src/index.ts","../src/gpu.ts") if kind=="source" else ("@tria-rs/web","@tria-rs/web/gpu")
    for n,col,module in ((2,51,modules[0]),(3,36,modules[1])):
        r=by_line[n]
        assert r["column"]==col and r["code"] in (2305,2724)
        assert r["message"].startswith('Module \'"'+module+'"\' has no exported member')
        assert "'LightBinding'." in r["message"], r
    for n,col in ((5,33),(6,37)):
        r=by_line[n]
        assert r["column"]==col and r["code"] in (2339,2551)
        assert r["message"].startswith("Property 'getBinding' does not exist on type 'Lights'."),r
    if 23 in by_line:
        # Missing imported binding is an error-type in old TS. A compiler
        # may separately report this readonly expectation as unused while
        # recovering. It is never counted as an additional API failure.
        r=by_line[23]
        assert r["code"]==2578 and 2<=r["column"]<=5 and r["message"]=="Unused '@ts-expect-error' directive."
    return rows

def types(compiler, source, installed, out):
    assert compiler.name=="tsc" and compiler.parent.name=="bin"
    package_json=regular(compiler.parent.parent/"package.json")
    meta=json.loads(package_json)
    assert meta["name"]=="typescript" and meta["version"]=="6.0.2"
    version,version_receipt=command(out,"typescript-version",["node",compiler,"--version"],source)
    assert version.returncode==0 and version.stdout.strip()==b"Version 6.0.2" and not version.stderr
    runs=[]
    for route,root,folder in (("source",source,"test/"),("installed",installed,"")):
        for module,resolution in STRICT_MODES:
            for mode,filename in (("legacy","r44-light-inspection.types.ts"),("new",FIXTURE+".types.ts")):
                label=f"type-{route}-{resolution}-{mode}"
                config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                    "lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],
                    "allowImportingTsExtensions":True,"pretty":False},"files":[folder+filename]}
                cfg=root/(label+".json")
                save(cfg,json_bytes(config));save(out/(label+".config.json"),regular(cfg))
                result,record=command(out,label,["node",compiler,"--project",cfg],root)
                assert not result.stderr
                if mode=="legacy":
                    assert result.returncode==0 and not result.stdout, label
                    diags=[]
                else:
                    assert result.returncode!=0, label
                    diags=type_diagnostics(result.stdout,route)
                runs.append({"route":route,"resolution":resolution,"case":mode,"diagnostics":diags,**record})
    assert len(runs)==8 and sum(r["case"]=="legacy" for r in runs)==4
    for route in ("source","installed"):
        new=[r for r in runs if r["route"]==route and r["case"]=="new"]
        assert new[0]["diagnostics"]==new[1]["diagnostics"]
    return {"compilerVersion":"6.0.2","compilerEntrySha256":sha(regular(compiler)),
        "compilerPackageSha256":sha(package_json),"versionCommand":version_receipt,"runs":runs,
        "strictLegacyPositiveCount":4,"strictNewGuardedRedCount":4}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True,help="clean exact accepted R99 main checkout")
    p.add_argument("--control",type=Path,required=True,help="separate frozen helper/control checkout")
    inp=p.add_mutually_exclusive_group(required=True)
    inp.add_argument("--diagnostics-zip",type=Path);inp.add_argument("--tarball",type=Path)
    p.add_argument("--compiler",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    repo=a.repo.resolve();control=a.control.resolve();out=a.out.resolve();compiler=a.compiler.resolve()
    assert repo!=control
    assert git(repo,"rev-parse","HEAD").decode().strip()==BASE and git(repo,"rev-parse","HEAD^{tree}").decode().strip()==TREE
    assert not git(repo,"status","--porcelain","--untracked-files=no")
    assert not git(control,"status","--porcelain","--untracked-files=no")
    out.mkdir(parents=True,exist_ok=False)
    tar_data,tar_proof=package_input(a.diagnostics_zip,a.tarball)
    with tempfile.TemporaryDirectory(prefix="tria-r100-sdk-old-") as folder:
        source,installed,mapped=prepare(repo,control,Path(folder),tar_data)
        node,node_receipt=command(out,"node-version",["node","--version"],source)
        assert node.returncode==0 and re.fullmatch(rb"v24\.\d+\.\d+\s*",node.stdout) and not node.stderr
        base_proof={"schema":"tria-r100-light-binding-old-proof-v1","provenance":mapped,"canonicalPackage":tar_proof,
            "helperHead":git(control,"rev-parse","HEAD").decode().strip(),
            "helperTree":git(control,"rev-parse","HEAD^{tree}").decode().strip(),
            "mainTrackedClean":True,"controlTrackedClean":True,
            "harnessSha256":sha(regular(Path(__file__).resolve())),"guardSha256":GUARD_SHA,
            "nodeVersion":node.stdout.decode().strip(),"nodeVersionReceipt":node_receipt}
        save(out/"source-inventory.json",json_bytes(base_proof))
        proof={**base_proof,"rawAndSdkAbsence":absence(source,installed,out),
               "runtime":runtime(control,source,installed,out),
               "types":types(compiler,source,installed,out),
               "verdict":"GO exact old source and canonical installed guarded red; NOT a corrected product proof"}
    save(out/"proof.json",json_bytes(proof))
    files=[x for x in sorted(out.iterdir()) if x.is_file()]
    save(out/"SHA256SUMS",("".join(f"{sha(regular(f))}  {f.name}\n" for f in files)).encode())
    print("R100_SDK_OLD_PROOF",sha(regular(out/"proof.json")),"runtime 2×(3 pass/11 classified missing API), strict types 4 positive/4 classified red, canonical package reused")

if __name__=="__main__":
    main()

