#!/usr/bin/env python3
"""Pack from a clean tree (no dist), then install and draw through each published entry point."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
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
        # Exercise the documented first-use command against the actual installed
        # package, not its source entry point or a copied WASM-only fixture.
        fixture=ROOT / "crates/tria-assets/fixtures/ribbon.glb"
        output=consumer / "ribbon-output"
        example=consumer / "node_modules/@tria-rs/web/examples/ribbon.mjs"
        subprocess.run(["node", str(example), str(fixture), str(output)], cwd=consumer, check=True)
        report=json.loads((output / "witness.json").read_text())
        assert report["backend"]=="cpu" and report["viewport"]==[192,144]
        assert report["asset"]=={"bytes":fixture.stat().st_size,
                                "sha256":hashlib.sha256(fixture.read_bytes()).hexdigest(), "warnings":[]}
        assert report["clip"]=={"name":"Lift and billow", "duration":1}
        poses=report["poses"]
        assert [(p["time"],p["liftY"],p["bounds"]["size"]) for p in poses]==[
            (0,0,[2,1,0]), (.5,.5,[2,1.5,.5]), (1,1,[2,2,1])]
        assert [p["hit"] for p in poses]==[
            {"node":"Ribbon","primitive":{"kind":"triangle","index":i}} for i in range(3)]
        assert all(0<p["changedPixels"]<=192*144 for p in poses)
        for pose in poses:
            lo,hi=pose["pixelBounds"]["min"],pose["pixelBounds"]["max"]
            assert 0<lo[0]<=hi[0]<191 and 0<lo[1]<=hi[1]<143
        assert len({p["rgbaSha256"] for p in poses})==3
        assert len({p["pngSha256"] for p in poses})==3
        for pose in poses:
            image=(output / pose["image"]).read_bytes()
            assert image.startswith(b"\x89PNG\r\n\x1a\n") and image[12:16]==b"IHDR"
            assert struct.unpack(">II", image[16:24])==(192,144)
            assert hashlib.sha256(image).hexdigest()==pose["pngSha256"]
        print("Packed ribbon example: CPU PNGs, all three pose bounds and geometric picks passed")
        print("Verified packed consumer:",archive.name)
if __name__=="__main__":
    main()
