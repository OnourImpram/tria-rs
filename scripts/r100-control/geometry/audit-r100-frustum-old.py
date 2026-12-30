#!/usr/bin/env python3
"""Read back the original hosted old-proof ZIP, no execution or reconstructed observations."""
import hashlib,importlib.util,json,re,stat,sys,tempfile,zipfile
from pathlib import Path,PurePosixPath
BASE="cbb08792f5fd235deb08765d616d39da9b6d7da5"
TREE="17cec5b0d434d328a4d15879d3483603a9ee7715"
GUARD_SHA="b185c21dee017f37254c46fd42cec2e220b78fdfdd732a856281bb2567cf9957"
PATCH_SHA="74602268c3dd95968de1de84fd634bca3c8598ab4e51f97fefa13e4bc11563d4"
FILES={
 "crates/tria-geometry/src/bvh.rs":"78a9cd361f3fa3691bb36a2bbec3579f54b4c3d364303dbab34aa621d7781799",
 "crates/tria-geometry/src/frustum.rs":"2f6101ecf7e59647c82382160441b3d7dfca35b2bbd7566e9ab6e12af2266171",
 "crates/tria-geometry/src/bvh/r100_frustum_subtree_tests.rs":"9b4bebffd313ed6205ceca1274f75e1c04917de4c5b5daad7704e62df3ea88f3",
 "scripts/r100/verify-r100-frustum-subtree.py":GUARD_SHA,
}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def rec(raw):return {"bytes":len(raw),"sha256":sha(raw)}
def need(ok,reason):
 if not ok:raise ValueError(reason)
def main(archive,guard,commit,tree):
 need(sha(guard.read_bytes())==GUARD_SHA,"frozen guard source identity")
 spec=importlib.util.spec_from_file_location("frozen_r100",guard)
 g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
 with zipfile.ZipFile(archive)as z:
  ns=z.namelist()
  need(len(ns)==len(set(ns)),"duplicate member")
  need(all(not i.is_dir() and stat.S_IFMT(i.external_attr>>16)in(0,stat.S_IFREG) for i in z.infolist()),"only regular members")
  need(all(PurePosixPath(n).as_posix()==n and not n.startswith("/") and ".." not in PurePosixPath(n).parts and "\\" not in n for n in ns),"safe member paths")
  expected={"source.json","rustc.txt","cargo.txt","SHA256SUMS"}
  for profile in ("debug","release"):
   expected|={profile+"/"+n for n in ("stdout.log","stderr.log","exit.txt","receipt.json","guard.stderr","guard.exit")}
   expected|={profile+"/raw/"+case+".ids" for case in g.CASES}
  need(set(ns)==expected,"exact 42-member proof inventory")
  m={}
  for line in z.read("SHA256SUMS").decode().splitlines():
   h,p=line.split("  ",1)
   need(re.fullmatch("[0-9a-f]{64}",h) is not None and p.startswith("./"),"manifest row")
   p=p[2:];need(p not in m,"duplicate manifest row");m[p]=h
  need(set(m)==expected-{"SHA256SUMS"} and all(sha(z.read(p))==h for p,h in m.items()),"complete original checksums")
  source=json.loads(z.read("source.json"))
  need(source=={"source":{"commit":commit,"tree":tree},"baseline":{"commit":BASE,"tree":TREE},"files":FILES,"oldInstrumentationOnly":True,"frozenPatchSha256":PATCH_SHA},"actual exact source/old instrumentation identity")
  need(z.read("rustc.txt").startswith(b"rustc ") and z.read("cargo.txt").startswith(b"cargo "),"actual toolchain receipts")
  profiles={}
  for profile in ("debug","release"):
   p=profile+"/"
   need(z.read(p+"guard.exit")==b"0\n" and not z.read(p+"guard.stderr"),"actual proof guard exit")
   out,err,rc=[z.read(p+n)for n in ("stdout.log","stderr.log","exit.txt")]
   with tempfile.TemporaryDirectory()as raw:
    directory=Path(raw)
    for case in g.CASES:(directory/(case+".ids")).write_bytes(z.read(p+"raw/"+case+".ids"))
    independent=g.verify("old",out.decode(),err.decode(),int(rc.strip()),directory)
   independent["providerLogs"]={"stdout":rec(out),"stderr":rec(err),"exit":rec(rc)}
   need(independent==json.loads(z.read(p+"receipt.json")),"exact independently reverified actual receipt")
   profiles[profile]=independent
  need(profiles["debug"]["cases"]==profiles["release"]["cases"],"debug/release complete results and actual calls exact")
  result={"source":source["source"],"baseline":source["baseline"],"archive":rec(archive.read_bytes()),"members":len(ns),"checksums":len(m),"profiles":profiles,"debugReleaseRawAndCountsExact":True,"scope":"actual old work calls, 5 work-only reds and 6 positives/profile; not elapsed performance"}
  print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4])
