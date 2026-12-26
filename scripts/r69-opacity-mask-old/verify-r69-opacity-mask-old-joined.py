#!/usr/bin/env python3
"""Replay both separately captured actual R69 positive/missing-API profiles."""
import argparse,hashlib,json,pathlib,re,subprocess,sys,tempfile
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise AssertionError(m)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,required=True);p.add_argument("--helpers",type=pathlib.Path,required=True);p.add_argument("--fixture",type=pathlib.Path,required=True)
    a=p.parse_args();E=a.root.resolve();G=a.helpers.resolve();F=a.fixture.resolve()
    check=(E/"checkout.txt").read_text().splitlines()
    need(len(check)==2 and all(re.fullmatch(r"[0-9a-f]{40}",x) for x in check),"actual exact source receipt")
    need("rustc 1.101.0" in (E/"toolchain-host.txt").read_text(),"pinned actual Rust")
    wanted={f"{p}/{n}.exit":b"101\n" if n=="desired" else b"0\n" for p in ("debug","release") for n in ("legacy","desired","guard")}
    need({p.relative_to(E).as_posix():p.read_bytes() for p in E.rglob("*.exit")}==wanted,"exact old runtime-green/missing-API exit matrix")
    receipts={};maps={}
    with tempfile.TemporaryDirectory() as td:
        T=pathlib.Path(td)
        for profile in ("debug","release"):
            D=E/profile;out=T/(profile+".json")
            q=subprocess.run([sys.executable,"-B",str(G/"verify-r69-opacity-mask-old.py"),"--dir",str(D),"--fixture",str(F),"--out",str(out)],capture_output=True)
            b=(D/"receipt.json").read_bytes()
            need(q.returncode==0 and not q.stderr and q.stdout==(D/"guard.log").read_bytes() and out.read_bytes()==b,"exact owner replay "+profile)
            data=json.loads(b);need(data["legacy"]["rows"]==20 and data["legacy"]["raw_count"]==80 and data["legacy"]["raw_bytes"]==1310720,"actual full legacy inventory")
            x={n:(D/"raw"/n).read_bytes() for n in data["legacy"]["raw"]}
            need(all(data["legacy"]["raw"][n]=={"bytes":len(v),"sha256":H(v)} for n,v in x.items()),"complete raw digest "+profile)
            maps[profile]=x;receipts[profile]={"sha256":H(b),"marker_digest":data["legacy"]["markers_sha256_sorted_no_terminal_lf"]}
    need(maps["debug"]==maps["release"],"exact whole legacy debug/release")
    print(json.dumps({"classification":"actual_old_cpu_base_alpha_positive_and_missing_additive_opacity_mask",
      "checkout":check,"legacy_rows":40,"complete_raw_buffers":160,"complete_raw_bytes":2621440,
      "both_legacy_runtime_green":True,"both_missing_additive_api_diagnostics":True,
      "whole_legacy_profiles_exact":True,"scope":"Native CPU existing base-alpha behavior only. Requested independent opacity map has no old API; no actual old visual bug or desired runtime claim.","profiles":receipts},indent=2,sort_keys=True))
if __name__=="__main__":main()
