#!/usr/bin/env python3
"""Join four exact old R68 actual reflection scopes; source-neutral offline replay."""
import argparse,hashlib,json,pathlib,re,subprocess,sys,tempfile
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,why):
    if not v:raise AssertionError(why)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,required=True)
    p.add_argument("--helpers",type=pathlib.Path,required=True)
    a=p.parse_args();E=a.root.resolve();G=a.helpers.resolve()
    configs={
      "cpu-debug":("cpu",38,8,30,152,2490368,"6e0ca6988db5e75d7cda2788291ca797e5be77c1ea370f47925b53e8ffef9eed"),
      "cpu-release":("cpu",38,8,30,152,2490368,"6e0ca6988db5e75d7cda2788291ca797e5be77c1ea370f47925b53e8ffef9eed"),
      "gpu-primary":("gpu",72,27,45,144,2359296,"82780c863f45818fe6edc2901feb01ace2d6221cdd520b041ffc34921f81dc0b"),
      "gpu-pair":("pair",12,6,6,24,393216,"74f4d60777dd8683cf062e77aff292750a52e6b0d816218ed12dff8d61ac1b25")}
    actual_exits={p.relative_to(E).as_posix():p.read_bytes() for p in E.rglob("*.exit")}
    need(actual_exits=={f"{n}/{e}.exit":b"101\n" if e=="actual" else b"0\n" for n in configs for e in ("actual","guard")},
         "exact four guarded runtime-red and four healthy classifier exits before own join")
    checkout=(E/"checkout.txt").read_text().splitlines()
    need(len(checkout)==2 and all(re.fullmatch(r"[0-9a-f]{40}",r) for r in checkout),"actual helper source/tree receipt")
    need("rustc 1.101.0" in (E/"toolchain-host.txt").read_text() and "cargo 1.101.0" in (E/"toolchain-host.txt").read_text(),"actual pinned toolchain")
    maps={};summary={};receipts={}
    with tempfile.TemporaryDirectory() as td:
        t=pathlib.Path(td)
        for name,(backend,rows,gaps,controls,n,raw_bytes,marker_sha) in configs.items():
            D=E/name;dest=t/(name+".json")
            if backend=="pair":
                script=G/"verify-r68-reflected-same-mesh-batches.py"; extra=[]
                test="r68_reflected_same_mesh_batches"
            else:
                script=G/"verify-r68-reflected-static-culling.py";extra=["--backend",backend]
                test="r68_reflected_static_culling"
            raw_log=(D/"actual.log").read_bytes()
            need(len(re.findall(rb"(?m)^\s*Running tests/"+test.encode()+rb"\.rs \([^\n]+\)\s*$",raw_log))==1,
                 "exact actual target header "+name)
            q=subprocess.run([sys.executable,"-B",str(script),"--phase","old","--log",str(D/"actual.log"),
                "--exit",str(D/"actual.exit"),"--raw",str(D/"raw"),"--receipt",str(dest),*extra],capture_output=True)
            actual=(D/"receipt.json").read_bytes()
            need(q.returncode==0 and q.stderr==b"" and q.stdout==(D/"guard.log").read_bytes() and dest.read_bytes()==actual,
                 "exact strict owner receipt replay "+name)
            r=json.loads(actual)
            need(r["phase"]=="old" and r["exit"]==101 and r["rows"]==rows and r["gaps"]==gaps and
                 r["target_rows"]==gaps and r["controls" if backend=="pair" else "healthy_controls"]==controls and
                 r["raw_bytes"]==raw_bytes and len(r["raw"])==n and
                 r["marker_sha256_sorted_no_terminal_lf"]==marker_sha,"exact predeclared expected actual scope "+name)
            data={k:(D/"raw"/k).read_bytes() for k in r["raw"]}
            need(sum(map(len,data.values()))==raw_bytes and all(r["raw"][k]=={"bytes":len(v),"sha256":H(v)} for k,v in data.items()),"actual complete raw map "+name)
            maps[name]=data;receipts[name]=r
            summary[name]={"rows":rows,"guarded_old_gaps":gaps,"healthy_controls":controls,"raw_files":n,
                "raw_bytes":raw_bytes,"receipt_sha256":H(actual),"marker_sha256":marker_sha}
    need(maps["cpu-debug"]==maps["cpu-release"],"exact CPU debug/release whole raw")
    need(receipts["cpu-debug"]["raw"]==receipts["cpu-release"]["raw"],"exact CPU profile receipt map")
    print(json.dumps({"classification":"confirmed_R68_old_reflected_single_sided_runtime_gaps_and_all_controls",
        "helper_checkout":{"commit":checkout[0],"tree":checkout[1]},
        "total_rows":160,"total_guarded_old_runtime_gap_rows":49,"total_healthy_control_rows":111,
        "total_complete_raw_files":472,"total_complete_raw_bytes":7733248,"all_four_actual_expected_red_exits":True,
        "all_four_guards_green":True,"cpu_debug_release_exact":True,"scopes":summary,
        "scope":"Actual native CPU and llvmpipe Vulkan fixture scenes only: static authored face parity, CPU depth/geometric picker, GPU warm unique and same-Arc commands. No physical GPU or broad Three.js parity claim."},
        sort_keys=True,indent=2))
if __name__=="__main__":main()
