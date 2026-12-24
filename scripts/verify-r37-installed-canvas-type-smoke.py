#!/usr/bin/env python3
"""R37 test-only installed-consumer canvas declaration mutation diagnostic.

Run against one separately verified offline install of the exact final R36 npm
tar and a compiler from the locked TypeScript 6.0.2 stage. Never modify the
installed package; all intentional mutations occur in disposable consumer
copies. This is a compile-only coverage check, not a runtime or product fix.
"""
import hashlib, io, json, re, shutil, subprocess, sys, tarfile, tempfile, zipfile
from pathlib import Path, PurePosixPath

ZIP_BYTES = 4890750
ZIP_SHA = "c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d"
TAR_SHA = "075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a"
REPORT_SHA = "c6466ae3b0af720be210f058f6629077dff860078692e3ad62479ccc8a66abc6"
SMOKE_SHA = "f19697338d32dcbcbd4d7e56329188616a59eef0e9e70d81af862aa925ebff1f"
DECL_MEMBER = "dist/engine.d.ts"
DECL_SHA = "8785eab223850cf98f1daf71a392e19c0c850e98d14c8b1abc2a81a07e50f2c2"
MUTANT_SHA = "2ab29da431d9ab06a6375b71d084c7f9ff3ddd3d955be550d5533e7bb72bce3c"
OLD = b"renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;"
NEW = b"renderToCanvas(canvas: HTMLCanvasElement): void;"
TARGETS = {"html": 'document.createElement("canvas")',
           "offscreen": "new OffscreenCanvas(1, 1)",
           "invalid": "{ width: 1, height: 1 }"}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def safe(name):
    p = PurePosixPath(name)
    return p.as_posix() == name and not p.is_absolute() and ".." not in p.parts and "\\" not in name

def members(directory):
    assert directory.is_dir() and not directory.is_symlink()
    result = {}
    for p in sorted(directory.rglob("*")):
        assert not p.is_symlink()
        if p.is_file():
            result[p.relative_to(directory).as_posix()] = (p.stat().st_size, sha(p.read_bytes()))
        else:
            assert p.is_dir()
    return result

def diagnostics(log):
    rows = []
    for line in log.splitlines():
        if re.search(r"\berror TS\d+:", line):
            row = re.match(r"^(.*)\((\d+),(\d+)\): error TS(\d+): (.*)$", line)
            assert row, line
            path, rowline, column, code, message = row.groups()
            rows.append((Path(path).name, int(rowline), int(column), int(code), message))
    return rows

def compile_case(tsc, consumer, source, mode, label, evidence):
    src = consumer / "type-smoke.ts"
    src.write_bytes(source)
    module, resolution = ("ESNext", "Bundler") if mode == "bundler" else ("NodeNext", "NodeNext")
    config = {"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
              "lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},
              "files":["type-smoke.ts"]}
    conf = json.dumps(config, indent=2) + "\n"
    (consumer/"tsconfig.json").write_text(conf)
    (evidence/(label+".ts")).write_bytes(source)
    (evidence/(label+".tsconfig.json")).write_text(conf)
    p = subprocess.run(["node",str(tsc),"--project",str(consumer/"tsconfig.json"),"--pretty","false","--traceResolution"],
                       cwd=consumer, capture_output=True, timeout=120)
    (evidence/(label+".stdout.log")).write_bytes(p.stdout)
    (evidence/(label+".stderr.log")).write_bytes(p.stderr)
    log = (p.stdout+p.stderr).decode("utf-8")
    matches = re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '([^']+)'", log)
    expected = {"@tria-rs/web":"dist/index.d.ts","@tria-rs/web/gpu":"dist/gpu.d.ts"}
    assert len(matches)==2 and {a for a,b in matches}==set(expected), label
    for spec, path in matches:
        required=consumer/"node_modules/@tria-rs/web"/expected[spec]
        assert Path(path).resolve()==required.resolve(), (label,spec,path)
    return {"label":label,"exit":p.returncode,"diagnostics":diagnostics(log),
            "sourceSha256":sha(source),"configSha256":sha(conf.encode()),
            "stdoutSha256":sha(p.stdout),"stderrSha256":sha(p.stderr),
            "resolutionRows":[[spec,expected[spec]]for spec,path in matches]}

def exact_rejections(case, source, lines, argument, param):
    wanted=[]
    for line in lines:
        text = source.decode().splitlines()[line-1]
        target="offscreen" if argument=="OffscreenCanvas" and "offscreen" in text else "target"
        col=text.rfind(target)+1
        assert col>0
        wanted.append(("type-smoke.ts",line,col,2345,
                       f"Argument of type '{argument}' is not assignable to parameter of type '{param}'."))
    return case["exit"]==2 and case["diagnostics"]==wanted

def main():
    archive, installed, compiler, smoke_file, evidence = [Path(x).resolve()for x in sys.argv[1:]]
    assert not evidence.exists()
    evidence.mkdir()
    receipt={"classification":"incomplete","classificationVerified":False,"cases":[]}
    try:
        assert archive.stat().st_size==ZIP_BYTES and sha(archive.read_bytes())==ZIP_SHA
        smoke=smoke_file.read_bytes()
        assert sha(smoke)==SMOKE_SHA
        assert subprocess.check_output(["node",str(compiler),"--version"],text=True).strip()=="Version 6.0.2"
        with zipfile.ZipFile(archive)as z:
            names=z.namelist()
            assert len(names)==163==len(set(names)) and not z.testzip()
            rows=[(n.removeprefix("./"),h) for h,n in (l.split("  ",1)for l in z.read("SHA256SUMS").decode().splitlines())]
            manifest=dict(rows)
            assert len(rows)==len(manifest)==162 and set(manifest)==set(names)-{"SHA256SUMS"}
            assert all(safe(n)and sha(z.read(n))==h for n,h in manifest.items())
            report_bytes=z.read("npm/web-package-report.json")
            tar_bytes=z.read("npm/tria-rs-web-1.0.0.tgz")
            assert sha(report_bytes)==REPORT_SHA and sha(tar_bytes)==TAR_SHA
            report=json.loads(report_bytes)
            expected={r["path"]:(r["bytes"],r["sha256"])for r in report["files"]}
            assert len(expected)==65 and report["archiveSha256"]==TAR_SHA and report["archiveBytes"]==len(tar_bytes)
            with tarfile.open(fileobj=io.BytesIO(tar_bytes),mode="r:gz")as t:
                packed={}
                for m in t.getmembers():
                    assert m.isfile() and m.name.startswith("package/") and safe(m.name)
                    n=m.name.removeprefix("package/")
                    assert n not in packed
                    b=t.extractfile(m).read()
                    packed[n]=(len(b),sha(b))
                assert packed==expected
            independent={}
            for case,target in TARGETS.items():
                member="evidence/installed-r35-offscreen-type-"+case+".ts"
                raw=z.read(member)
                want=("\n".join(['import { TriaEngine as CpuEngine } from "@tria-rs/web";',
                    'import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";',
                    'const target = '+target+';',
                    'new CpuEngine(64, 48).renderToCanvas(target);',
                    'new AssetEngine(64, 48).renderToCanvas(target);',''])).encode()
                assert raw==want
                independent[case]=raw
        before=members(installed)
        assert before==expected
        decl=(installed/DECL_MEMBER).read_bytes()
        assert sha(decl)==DECL_SHA and decl.count(OLD)==1 and decl.count(NEW)==0
        mutated=decl.replace(OLD,NEW)
        assert sha(mutated)==MUTANT_SHA and mutated.replace(NEW,OLD)==decl
        (evidence/"original-engine.d.ts").write_bytes(decl)
        (evidence/"mutant-engine.d.ts").write_bytes(mutated)
        receipt.update({"originalArchiveSha256":ZIP_SHA,"originalNpmSha256":TAR_SHA,
          "originalNpmReportSha256":REPORT_SHA,"legacySmokeSha256":SMOKE_SHA,
          "originalDeclarationSha256":DECL_SHA,"intentionalMutantSha256":MUTANT_SHA,
          "changedMember":DECL_MEMBER,"compiler":"6.0.2","installedMembers":65})
        # Provisional enhanced consumer used only as an independent positive control.
        enhancement=(b'\n// R37 compile-only canvas admission and structural rejection controls.\n'
          b'const html = document.createElement("canvas");\n'
          b'const offscreen = new OffscreenCanvas(32, 32);\n'
          b'engine.renderToCanvas(html);\n'
          b'gpu.renderToCanvas(html);\n'
          b'engine.renderToCanvas(offscreen);\n'
          b'gpu.renderToCanvas(offscreen);\n'
          b'// @ts-expect-error The CPU entry rejects objects without a real canvas context.\n'
          b'engine.renderToCanvas({ width: 32, height: 32 });\n'
          b'// @ts-expect-error The asset-enabled entry rejects the same non-canvas objects.\n'
          b'gpu.renderToCanvas({ width: 32, height: 32 });\n')
        enhanced=smoke+enhancement
        enhanced_lines=[i+1 for i,l in enumerate(enhanced.decode().splitlines()) if l.endswith("renderToCanvas(offscreen);")]
        assert len(enhanced_lines)==2
        rows=[]
        with tempfile.TemporaryDirectory(prefix="tria-r37-type-smoke-")as td:
            td=Path(td)
            for view in ("original","mutant"):
                consumer=td/view
                package=consumer/"node_modules/@tria-rs/web"
                package.parent.mkdir(parents=True)
                shutil.copytree(installed,package)
                (consumer/"package.json").write_text('{"name":"tria-r37-test","private":true,"type":"module"}')
                expected_view=dict(expected)
                if view=="mutant":
                    (package/DECL_MEMBER).write_bytes(mutated)
                    expected_view[DECL_MEMBER]=(len(mutated),sha(mutated))
                assert members(package)==expected_view
                for mode in ("bundler","nodenext"):
                    for kind,raw in [("legacy",smoke),*independent.items(),("enhanced",enhanced)]:
                        label="-".join((view,mode,kind))
                        row=compile_case(compiler,consumer,raw,mode,label,evidence)
                        rows.append(row)
                        receipt["cases"]=rows
                assert members(package)==expected_view
        assert members(installed)==before
        assert len(rows)==20
        table={row["label"]:row for row in rows}
        checks=[]
        for view in ("original","mutant"):
            param="HTMLCanvasElement | OffscreenCanvas" if view=="original" else "HTMLCanvasElement"
            for mode in ("bundler","nodenext"):
                prefix=view+"-"+mode+"-"
                for kind in ("legacy","html","offscreen","invalid","enhanced"):
                    row=table[prefix+kind]
                    if kind=="invalid":
                        ok=exact_rejections(row,independent[kind],(4,5),"{ width: number; height: number; }",param)
                    elif view=="mutant"and kind=="offscreen":
                        ok=exact_rejections(row,independent[kind],(4,5),"OffscreenCanvas",param)
                    elif view=="mutant"and kind=="enhanced":
                        ok=exact_rejections(row,enhanced,enhanced_lines,"OffscreenCanvas",param)
                    else:
                        ok=row["exit"]==0 and row["diagnostics"]==[]
                    checks.append({"label":prefix+kind,"passes":ok})
        receipt["checks"]=checks
        receipt["originalPackageUnchanged"]=True
        receipt["enhancedSmokeSha256"]=sha(enhanced)
        receipt["expectedCaseCount"]=20
        assert all(x["passes"]for x in checks)
        receipt["classification"]="confirmed_consumer_smoke_gap"
        receipt["classificationVerified"]=True
    finally:
        (evidence/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))

if __name__=="__main__":
    main()
