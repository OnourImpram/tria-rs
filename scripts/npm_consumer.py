#!/usr/bin/env python3
"""Pack from a clean tree (no dist), then install and draw through each published entry point."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from package import project
from web_sources import verify_current

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/tria-web"

def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out", type=Path, default=ROOT / "dist/npm")
    target = args.parse_args().out.resolve()
    verify_current(ROOT, {name for name,_ in project()}, require_tracked=True)
    target.mkdir(parents=True, exist_ok=True)
    npm = shutil.which("npm")
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder) / "package"
        shutil.copytree(PACKAGE, stage, ignore=shutil.ignore_patterns("dist","node_modules","*.tgz","__pycache__"))
        assert not (stage / "dist").exists()
        subprocess.run([npm,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=stage,check=True)
        subprocess.run([npm,"pack","--pack-destination",str(target),"--silent"],cwd=stage,check=True)
        meta=json.loads((stage/"package.json").read_text())
        name=meta["name"].removeprefix("@").replace("/","-")+"-"+meta["version"]+".tgz"
        archive=target/name
        consumer=Path(folder)/"consumer"
        consumer.mkdir()
        (consumer/"package.json").write_text('{"name":"tria-tarball-test","private":true,"type":"module"}')
        subprocess.run([npm,"install","--offline","--ignore-scripts","--no-audit","--no-fund",str(archive)],
                       cwd=consumer,check=True)
        (consumer/"run.mjs").write_text("""import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
for(const [entry,wasm] of [['@tria-rs/web','tria_wasm'],['@tria-rs/web/gpu','tria_wasm_gpu']]){
  const {initTriaSync,TriaEngine}=await import(entry);
  initTriaSync(readFileSync(new URL(import.meta.resolve('@tria-rs/web/wasm/'+wasm+'_bg.wasm'))));
  const e=new TriaEngine(48,48);
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  e.scene.addPrimitive('ball','sphere',e.materials.create({baseColor:[1,0.3,0.1,1]}));
  const bytes=e.renderCpu();
  assert.equal(bytes.length,48*48*4);
  assert.notDeepEqual([...bytes.slice(0,3)],[...bytes.slice((24*48+24)*4,(24*48+24)*4+3)]);
  e.dispose();
  console.log(entry+': tarball import, WASM init, 48x48 render passed');
}
""", encoding="utf8")
        subprocess.run(["node","run.mjs"],cwd=consumer,check=True)
        print("Verified packed consumer:",archive.name)
if __name__=="__main__":
    main()
