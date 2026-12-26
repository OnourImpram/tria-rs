#!/usr/bin/env python3
"""R67 actual native SDK corrected four-profile host runner. Temporary helper only."""
import argparse, hashlib, json, os, pathlib, subprocess, sys, runpy, stat
P=pathlib.Path
SOURCE="6fcbd6aca68196b8c8aba6d562fad95a42fe9947"
TREE="351ca0d0a81434eab5c1a3bb4d1f402ad47c1941"
PINS={
 "crates/tria-wasm/src/geometry.rs":"17e308ee1cb54eee9952acbdbe47a857153e7d5c832cb334deac2850a933936f",
 "crates/tria-wasm/src/geometry/r67_affine_controls.rs":"797c2de6d4147ef49c5745f8fe9592528030ee9d198d4538964cd52ab582fe5e",
 "crates/tria-wasm/src/geometry/r67_affine_tests.rs":"b67c4f9c75f5b37a64f5d4e32de96bd9dba51765d6cdb574e64142b544cdef77",
 "scripts/verify-r67-geometry-affine.py":"74a1f4f1d45bbae5749f864088a7f60612f7893f377a3e2e6627c6c54e1de59c",
 "packages/tria-web/test/r67-geometry-affine.test.mjs":"541376e10edd20a7548a372b7c55e61fe925abb64198f581ed9efa815834eb38",
 "packages/tria-web/test/r67-geometry-affine.types.ts":"0900055a1e28340ba5805575ddd312c90ed8713191f452b2a18e1a0abf0fab3f",
}
OLD_PIN="976c3d5235b2bdf55eadf7bf30df4dc20a27804448b904cc14408eb2c03ec70f"
h=lambda b:hashlib.sha256(b).hexdigest()
def put(path,obj):path.write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n")
def need(ok,msg):
 if not ok:raise ValueError(msg)
def main():
 a=argparse.ArgumentParser(description=__doc__)
 a.add_argument("--out",required=True,type=P)
 args=a.parse_args();root=P.cwd().resolve();out=args.out.resolve();need(not out.exists(),"new absent evidence directory required");out.mkdir(parents=True)
 git=lambda *args:subprocess.check_output(["git",*args],cwd=root)
 guardfile=root/"scripts/verify-r67-geometry-affine.py"
 fail=[]
 try:
  checkout=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
  need(checkout[0]==os.environ["GITHUB_SHA"] and git("rev-parse","HEAD^").decode().strip()==SOURCE,"exact helper parent")
  need(git("rev-parse",SOURCE+"^{tree}").decode().strip()==TREE and not git("status","--porcelain","--untracked-files=no"),"exact clean normalized source tree")
  files={}
  for n,digest in PINS.items():
   data=(root/n).read_bytes()
   need(data==git("cat-file","blob",SOURCE+":"+n)==git("cat-file","blob","HEAD:"+n) and h(data)==digest,"exact normalized source "+n)
   files[n]={"sha256":digest,"bytes":len(data)}
  oldpath=root/"scripts/r67-sdk-native-corrected/old-admission.json";oldraw=oldpath.read_bytes()
  need(h(oldraw)==OLD_PIN and oldraw==git("cat-file","blob","HEAD:scripts/r67-sdk-native-corrected/old-admission.json"),"exact admitted old baseline source")
  old=json.loads(oldraw);need(len(old["receipts"])==8 and old["provider"]["sha256"]=="5919000188ba49a0004a602f80427662077dacf723ea03d80285ea8f11671ada","old native identity")
  guard=runpy.run_path(str(guardfile));versions={}
  for exe,flags in [("rustc",["-Vv"]),("cargo",["-V"])]:
   value=subprocess.check_output([exe,*flags],cwd=root);(out/(exe+".txt")).write_bytes(value);versions[exe]=value.decode()
  need(versions["rustc"].splitlines()[0].startswith("rustc 1.101.0 ") and versions["cargo"].startswith("cargo 1.101.0 "),"pinned actual toolchain")
  put(out/"source-pin.json",{"helper":checkout,"source":SOURCE,"tree":TREE,"files":files,"oldSha256":h(oldraw),"toolchain":versions})
  (out/"prior-old-admission.json").write_bytes(oldraw)
  for feature in ["base","assets"]:
   for profile in ["debug","release"]:
    label=f"native-{feature}-{profile}"
    old_control=old["receipts"][label+"-healthy"]["receipt"];old_compile=old["receipts"][label+"-compile"]["receipt"]
    need(old_control["classification"]=="old_healthy_control" and old_control["rc"]==0 and old_control["passed"]==1 and
      old_control["markers"]==[guard["NATIVE_CONTROL"]] and old_control["namedTests"]==[guard["NATIVE_NAMES"][0]] and
      old_compile["classification"]=="confirmed_guarded_red" and old_compile["rc"]==101 and old_compile["diagnostic"]["code"]=="E0599" and
      "transformed_geometry" in old_compile["diagnostic"]["message"],"exact old positive and specific missing raw API "+label)
    cmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
    if feature=="assets":cmd+=["--features","assets"]
    if profile=="release":cmd+=["--release"]
    cmd+=["geometry::r67_affine","--","--show-output","--test-threads=1"]
    print("R67 corrected actual",label,flush=True)
    p=subprocess.run(cmd,cwd=root,capture_output=True)
    (out/(label+".stdout")).write_bytes(p.stdout);(out/(label+".stderr")).write_bytes(p.stderr)
    rc=(str(p.returncode)+"\n").encode();(out/(label+".exit")).write_bytes(rc);put(out/(label+".command.json"),{"argv":cmd,"cwd":str(root),"exit":p.returncode})
    try:
     result=guard["classify_native_host"](p.stdout,p.stderr,p.returncode,"green")
     need(result["passed"]==4 and result["markers"]==sorted([*old_control["markers"],*guard["NATIVE_MARKERS"]]),"true corrected guard with exact old healthy marker")
     result.update({"exitSha256":h(rc),"oldControlStdoutSha256":old_control["stdoutSha256"],"oldCompileStdoutSha256":old_compile["stdoutSha256"],"oldControlMarkerExact":True})
     put(out/(label+".receipt.json"),result);print(label,"4/4 exact markers",flush=True)
    except (ValueError,KeyError,TypeError) as err:
     fail.append(label);(out/(label+".guard-failed.txt")).write_text(str(err)+"\n")
     print(label,"failed",str(err),file=sys.stderr,flush=True)
  status=git("status","--porcelain","--untracked-files=no");(out/"checkout-status-after.txt").write_bytes(status)
  need(not status,"tracked source mutated by host runner")
  need(not fail,"actual corrected native failure: "+", ".join(fail))
  put(out/"summary.json",{"classification":"no_gap_observed","profiles":4,"tests":16,"oldLegacyControls":4,"newDesired":12,"allExact":True})
  return 0
 except Exception as exc:
  (out/"failure.txt").write_text(str(exc)+"\n");print(str(exc),file=sys.stderr);return 1
 finally:
  inventory={}
  for p in sorted(out.rglob("*")):
   s=p.lstat();need(not stat.S_ISLNK(s.st_mode),"unsafe evidence symlink")
   if stat.S_ISDIR(s.st_mode):continue
   need(stat.S_ISREG(s.st_mode),"unsafe evidence member")
   data=p.read_bytes();inventory[p.relative_to(out).as_posix()]={"bytes":len(data),"sha256":h(data)}
  put(out/"manifest.json",{"scope":"Actual corrected native affine host proof, including original failures if any","files":inventory})
if __name__=="__main__":sys.exit(main())
