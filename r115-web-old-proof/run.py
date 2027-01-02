#!/usr/bin/env python3
"""One canonical OLD Web proof: SDK, DDS and real browser; no WASM rebuild."""
import hashlib, json, os, re, runpy, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
B="c2bf5088267ff9f70fe34e796b69641b6cba8970"
B_TREE="f90fb1350b11dc77841001ec6c92aa2e0d1ee3ae"
LANE_TREE="0e3be1805bace32c566f4cff1ea3e22e97309cb8"
PATCH_SHA="b813e5db9a5c187f35807bc1b9ff3e34500293d2f4169c3d61227155e238bbe1"
CANONICAL="553e8344fa977543027ca6fe5389d5179b248dda8f75cd01779dcc0792f8f176"
BINDING="c187d31a2187349f308f308fb9bfb689ad4f98106482ef0df13fba513dbbcbce"
INPUTS="949b9059e418cdb71eda5a3ca767b7ec39ba52763deb6b7b378918035363d758"
PINS={
 "packages/tria-web/test/r115-content-projection-oracle.mjs":"c1b926f4f66b185ed34cc67e31e58acdb69ba3752236d92e3aae4d79597e7990",
 "packages/tria-web/test/r115-content-projection.test.mjs":"99e46874fd2ffeb5484eada4395a07e79ad3d1c7a0ee87f024a55fd527d20b64",
 "scripts/r115-content-projection-browser.cjs":"82d46acfbc9614ef07a12c1cccd92fff76d0b2b1f79004f866b79bbe56c44294",
 "scripts/r115-content-projection-guard.py":"88a08a8607cbd1cad66ff1b3187db7914aada8c98fee096bdb87e165900296da",
 "crates/tria/tests/r115-dds24-dword.tsv":"5d938c3437005ed51ff5168c4316884cf3ca5cad13565dfc86517522e3b7950a",
 "packages/tria-web/test/r115-dds24-dword.test.mjs":"fe3b5296f6c742edf813274b042307a6913624c550865941c3257633b8d842bb",
 "scripts/verify-r115-dds24-dword.py":"b862be402deffaf8b1cdad578621dca1a7b5766279debf1a32bf5f96df755f08",
}
def sha(b):return hashlib.sha256(b).hexdigest()
def measure(b):return {"bytes":len(b),"sha256":sha(b)}
def read(p):
    assert p.is_file() and not p.is_symlink(),p
    return p.read_bytes()
def emit(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n",encoding="utf8")
def exec_capture(out,name,args,cwd,expected=0,env=None,timeout=180):
    out.mkdir(parents=True,exist_ok=True)
    args=list(map(str,args))
    emit(out/(name+".command.json"),{"argv":args,"cwd":str(cwd),"expectedExit":expected})
    try:r=subprocess.run(args,cwd=cwd,env=env,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        (out/(name+".stdout")).write_bytes(exc.stdout or b"")
        (out/(name+".stderr")).write_bytes(exc.stderr or b"")
        (out/(name+".exit")).write_text("timeout\n")
        raise
    (out/(name+".stdout")).write_bytes(r.stdout);(out/(name+".stderr")).write_bytes(r.stderr)
    (out/(name+".exit")).write_text(str(r.returncode)+"\n")
    assert r.returncode==expected,(name,r.returncode,expected)
    return r.stdout
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
def inventory(root):
    assert root.is_dir() and root.resolve()==root
    assert all(not p.is_symlink() for p in root.rglob("*"))
    return {p.relative_to(root).as_posix():measure(read(p)) for p in root.rglob("*") if p.is_file()}
def main():
    assert len(sys.argv)==3,"run.py EVIDENCE TEMP-LANE-PARENT"
    out=Path(sys.argv[1]).resolve();tmp=Path(sys.argv[2]).resolve()
    out.mkdir(parents=True,exist_ok=False);tmp.mkdir(parents=True,exist_ok=False)
    cmd=out/"commands";sdk=out/"sdk";asset=out/"asset";sdk.mkdir();asset.mkdir()
    lane=tmp/"lane";stage=tmp/"stage";consumer=tmp/"consumer";patch=ROOT/"r115-web-old-proof"/"lane.patch"
    assert sha(read(patch))==PATCH_SHA
    assert git(ROOT,"rev-parse",B+"^{tree}").strip().decode()==B_TREE
    exec_capture(cmd,"worktree",["git","worktree","add","--detach",lane,B],ROOT)
    exec_capture(cmd,"patch",["git","apply","--index","--whitespace=error",patch],lane)
    assert git(lane,"write-tree").strip().decode()==LANE_TREE
    assert git(lane,"diff","--cached","--name-only").decode().splitlines()==sorted(PINS)
    for name,h in PINS.items():assert sha(read(lane/name))==h
    commit_env={**os.environ,"GIT_AUTHOR_NAME":"Tria proof","GIT_AUTHOR_EMAIL":"proof@tria.invalid","GIT_COMMITTER_NAME":"Tria proof","GIT_COMMITTER_EMAIL":"proof@tria.invalid","GIT_AUTHOR_DATE":"2027-01-02T12:00:00Z","GIT_COMMITTER_DATE":"2027-01-02T12:00:00Z"}
    exec_capture(cmd,"commit",["git","-c","commit.gpgsign=false","commit","-m","R115 OLD Web test-only lane"],lane,env=commit_env)
    assert git(lane,"rev-parse","HEAD^").strip().decode()==B
    assert git(lane,"rev-parse","HEAD^{tree}").strip().decode()==LANE_TREE
    assert not git(lane,"status","--porcelain","--untracked-files=no")
    emit(out/"source-origin.json",{"base":B,"baseTree":B_TREE,"laneCommit":git(lane,"rev-parse","HEAD").strip().decode(),"laneTree":LANE_TREE,"patch":measure(read(patch)),"pins":PINS})
    sys.path.insert(0,str(lane/"scripts"))
    from package import project
    from web_sources import verify_current
    from npm_package_inventory import expected_members,verify_tarball
    sources=dict(project(root=lane));binding=verify_current(lane,set(sources),require_tracked=True)
    assert binding["mode"]=="fresh_build" and len(binding["inputs"]["files"])==479 and len(binding["outputs"])==11
    assert binding["inputs"]["sha256"]==INPUTS
    assert sha(read(lane/"packages/tria-web/wasm/BUILD_BINDING.json"))==BINDING
    emit(out/"compiler-binding.json",binding)
    package_sources={name.removeprefix("packages/tria-web/"):p for name,p in sources.items() if name.startswith("packages/tria-web/")}
    for name,p in package_sources.items():
        q=stage/name;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
    assert not (stage/"dist").exists()
    meta=json.loads(read(stage/"package.json"));expected=expected_members(package_sources,meta);assert len(expected)==70
    assert exec_capture(cmd,"node-version",["node","--version"],stage).strip()==b"v24.22.3"
    assert exec_capture(cmd,"npm-version",["npm","--version"],stage).strip()==b"11.19.1"
    exec_capture(cmd,"npm-ci",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],stage,timeout=300)
    assert exec_capture(cmd,"typescript-version",["node",stage/"node_modules/typescript/bin/tsc","--version"],stage).strip()==b"Version 6.0.2"
    # npm prepack performs the only TypeScript emit. No source or WASM rebuild.
    exec_capture(cmd,"npm-pack",["npm","pack","--pack-destination",out,"--silent"],stage,timeout=300)
    archive=out/"tria-rs-web-1.0.0.tgz"
    assert measure(read(archive))=={"bytes":3853434,"sha256":CANONICAL}
    rep=verify_tarball(archive,stage,expected);rep.update(name=meta["name"],version=meta["version"],toolchain={"node":"v24.22.3","npm":"11.19.1","typescript":"Version 6.0.2"})
    expected_inv={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]}for x in rep["files"]}
    assert len(expected_inv)==70
    report=out/"web-package-report.json";emit(report,rep)
    consumer.mkdir();(consumer/"package.json").write_text('{"name":"r115-old-proof","private":true,"type":"module"}')
    exec_capture(cmd,"npm-install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],consumer)
    installed=consumer/"node_modules/@tria-rs/web";assert inventory(installed)==expected_inv
    emit(out/"installed-before.json",expected_inv)
    sdk_guard=runpy.run_path(str(lane/"scripts/r115-content-projection-guard.py"))
    asset_guard=runpy.run_path(str(lane/"scripts/verify-r115-dds24-dword.py"))
    sdk_name="r115-content-projection.test.mjs";oracle="r115-content-projection-oracle.mjs";dds="r115-dds24-dword.test.mjs";corpus="r115-dds24-dword.tsv"
    fixture=lane/"packages/tria-web/test"
    # Exactly one source and installed test invocation for each new suite.
    for name,guard,bundle in ((sdk_name,sdk_guard,sdk),(dds,asset_guard,asset)):
        src=fixture/name;dst=consumer/name;dst.write_bytes(guard["transform"](read(src)))
        shutil.copy2(src,bundle/("source-"+name));shutil.copy2(dst,bundle/("installed-"+name))
    shutil.copy2(fixture/oracle,consumer/oracle);shutil.copy2(fixture/oracle,sdk/("source-"+oracle));shutil.copy2(consumer/oracle,sdk/("installed-"+oracle))
    shutil.copy2(lane/"crates/tria/tests"/corpus,consumer/corpus);shutil.copy2(consumer/corpus,asset/corpus)
    exec_capture(sdk,"legacy-r36",["node","--test","--test-reporter=tap",fixture/"r36-content-box-queries.test.mjs"],lane)
    legacy=read(sdk/"legacy-r36.stdout").decode();assert not read(sdk/"legacy-r36.stderr")
    assert re.findall(r"(?m)^# (tests|pass|fail) (\d+)$",legacy)==[("tests","2"),("pass","2"),("fail","0")]
    for name,bundle in ((sdk_name,sdk),(dds,asset)):
        exec_capture(bundle,"source",["node","--test","--test-reporter=tap",fixture/name],lane,1)
        exec_capture(bundle,"installed",["node","--test","--test-reporter=tap",consumer/name],consumer,1)
    # Actual Chromium executable launch path and PID come from Playwright's
    # raw debug launch trace (not chromium.executablePath, which may be full Chrome).
    env={**os.environ,"DEBUG":"pw:browser","DEBUG_COLORS":"0"}
    exec_capture(sdk,"genuine-browser",["node",lane/"scripts/r115-content-projection-browser.cjs","old",stage,installed,report,archive,sdk/"browser"],lane,1,env=env,timeout=300)
    assert not read(sdk/"genuine-browser.stdout")
    debug=read(sdk/"genuine-browser.stderr").decode("utf8","strict")
    launches=re.findall(r"(?m)^.*?pw:browser <launching> (\S+)(?: |$)",debug)
    pids=re.findall(r"(?m)^.*?pw:browser <launched> pid=(\d+)",debug)
    assert len(launches)==len(pids)==1 and int(pids[0])>0
    executable=Path(launches[0]);assert executable.is_absolute() and executable.is_file()
    assert executable.resolve().is_relative_to(Path(env["PLAYWRIGHT_BROWSERS_PATH"]).resolve())
    browser=json.loads(read(sdk/"browser/report.json"))
    assert browser["browser"] and browser["exit"]==1
    raw_names={x["rgba"]["path"] for x in browser["cases"]}
    assert len(raw_names)==12 and {x.name for x in (sdk/"browser").iterdir()}==raw_names|{"report.json"}
    assert all((sdk/"browser"/x).is_file() and not (sdk/"browser"/x).is_symlink() for x in raw_names|{"report.json"})
    pw_version=exec_capture(cmd,"playwright-version",["node","-p","require(\"playwright/package.json\").version"],lane).decode().strip()
    assert pw_version=="1.62.1" and "playwright" in env.get("NODE_PATH","")
    emit(sdk/"actual-browser-executable.json",{"playwright":pw_version,"reportedChromiumVersion":browser["browser"],"actualLaunchedPath":str(executable),"resolvedPath":str(executable.resolve()),"pid":int(pids[0]),"executable":measure(executable.read_bytes()),"launchLog":measure(read(sdk/"genuine-browser.stderr")),"inventory":[{"name":x,**measure(read(sdk/"browser"/x))}for x in sorted(raw_names|{"report.json"})]})
    exec_capture(sdk,"guard",["python3",lane/"scripts/r115-content-projection-guard.py","old","--evidence",sdk,"--source-fixture",fixture/sdk_name,"--installed-fixture",consumer/sdk_name,"--source-oracle",fixture/oracle,"--installed-oracle",consumer/oracle,"--archive",archive,"--package-report",report],lane)
    assert not read(sdk/"guard.stderr");sdk_result=json.loads(read(sdk/"guard.stdout"));assert sdk_result["status"]=="PASS"
    receipts=[]
    for route,executed in (("source",fixture/dds),("installed",consumer/dds)):
        exec_capture(asset,route+"-guard",["python3",lane/"scripts/verify-r115-dds24-dword.py","--root",lane,"--mode","old","--route",route,"--stdout",asset/(route+".stdout"),"--stderr",asset/(route+".stderr"),"--exit",asset/(route+".exit"),"--executed-fixture",executed],lane)
        assert not read(asset/(route+"-guard.stderr"));receipts.append(json.loads(read(asset/(route+"-guard.stdout"))))
    a,b=receipts
    for k in ("tests","passed","failed","rows","divergences","retained","markerSha256","retainedMarkerSha256"):assert a[k]==b[k]
    assert [a[k] for k in ("tests","passed","failed","rows","divergences","retained")]==[4,3,1,25,3,22]
    assert inventory(installed)==expected_inv and verify_tarball(archive,stage,expected)["files"]==rep["files"]
    emit(out/"installed-after.json",inventory(installed))
    assert not git(lane,"status","--porcelain","--untracked-files=no")
    emit(out/"receipt.json",{"schema":"tria-r115-old-web-shared-proof-v1","status":"PASS","scope":"actual OLD evidence only; additive SDK absence not defect, narrow DDS capability mismatch; CPU paths only","canonical":measure(read(archive)),"members":70,"compilerInputs":479,"boundOutputs":11,"sourceTree":LANE_TREE,"sourceOrigin":json.loads(read(out/"source-origin.json")),"sdk":{"source":sdk_result["source"],"installed":sdk_result["installed"],"genuineCases":sdk_result["browser"]["actualCases"]},"asset":{"literalSourceInstalledEqual":True,"source":a,"installed":b},"onePack":True,"oneInstall":True,"oneBrowser":True,"noWasmRecompile":True})
if __name__=="__main__":main()
