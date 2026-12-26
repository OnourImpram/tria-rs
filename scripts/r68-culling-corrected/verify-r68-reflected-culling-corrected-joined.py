#!/usr/bin/env python3
"""Join corrected native complete raw and exact historical old runtime witness."""
import argparse,hashlib,json,pathlib,re,subprocess,sys,tempfile
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise AssertionError(m)
OLD_SHA="2818c613bb0869d62b9b7b7f39dc2d5afbe5559c39f6a3e49b6d6d0ace231c98"
OLD_JOIN="7efe42701acdaddb48f3981dccbe2280bc20bb6bc3ec161448cfbefedc8c277b"
OLD_INDEPENDENT="c942fadc91c81d6210398eaad8415f95ef00658d949264c7240e6e8433e18c7c"
OLD_PINS={"cpu":"7e1ab3f848728600f61759036921ab8154034014f30c83fcf6dfee8a511fa188",
          "gpu-primary":"fffbdabd0589490f70c2f84bc84da6740cca587d9624ff3d6ac9d077a88cf949",
          "gpu-pair":"1eb743c9bcb11972f4609c1453e859a7b7d02c842366ef1e19173acddd389091"}
CONFIGS={
 "cpu-debug":("cpu",38,8,30,152,2490368,16,"a81e750e54231f6d2474963add18948c815c2c911e2539a0b84b5161534a17bb","r68_reflected_static_culling"),
 "cpu-release":("cpu",38,8,30,152,2490368,16,"a81e750e54231f6d2474963add18948c815c2c911e2539a0b84b5161534a17bb","r68_reflected_static_culling"),
 "gpu-primary":("gpu-primary",72,27,45,144,2359296,27,"7c1c43b537a987da5cc567fe44a517fddb878312cb99cd23aaa4af520fa11f26","r68_reflected_static_culling"),
 "gpu-pair":("gpu-pair",12,6,6,24,393216,6,"fef7b986e0e9b976e3d589f1a3e52b1c3425ce21b19152a239b953ed1d120a54","r68_reflected_same_mesh_batches"),
 "gpu-order":("supplement",2,0,2,6,98304,0,"27977625b71aee573137c374923b043347f8ea960f04a8f31c6047be285f9102","r68_reflected_intra_group_order")}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,required=True);p.add_argument("--helpers",type=pathlib.Path,required=True)
    a=p.parse_args();E=a.root.resolve();G=a.helpers.resolve()
    prior_join=(G/"old-joined-offline-v2.json").read_bytes();ind=(G/"old-independent-actual-v2.json").read_bytes()
    need(H(prior_join)==OLD_JOIN and H(ind)==OLD_INDEPENDENT,"exact immutable old offline-derived join and independent proof")
    i=json.loads(ind);j=json.loads(prior_join)
    need(i["original_outer_sha256"]==OLD_SHA and i["artifact_id"]==17907179102 and i["actual_runtime_exits"]==[101]*4
        and i["original_classifier_exits"]==[1,1,0,0] and i["original_joined_exit"]==1
        and i["offline_repaired_classifier_exits"]==[0]*4 and i["offline_repaired_join_exit"]==0
        and i["all_original_raw472_independent_exact"],"historical genuine reds; originally failed wrapper, offline repair only")
    need(j["total_rows"]==160 and j["total_guarded_old_runtime_gap_rows"]==49 and j["total_healthy_control_rows"]==111 and j["total_complete_raw_files"]==472,"exact old scope")
    exits={p.relative_to(E).as_posix():p.read_bytes() for p in E.rglob("*.exit")}
    need(exits=={f"{n}/{e}.exit":b"0\n" for n in CONFIGS for e in ("actual","guard")},"exact five healthy actual test and five guard exits before own join")
    checkout=(E/"checkout.txt").read_text().splitlines()
    need(len(checkout)==2 and all(re.fullmatch(r"[0-9a-f]{40}",x) for x in checkout),"actual helper source/tree")
    need("rustc 1.101.0" in (E/"toolchain-host.txt").read_text(),"actual pinned Rust")
    summary={};maps={}
    with tempfile.TemporaryDirectory() as td:
        t=pathlib.Path(td)
        for scope,(key,rows,targets,controls,count,raw_bytes,changed,marker,test) in CONFIGS.items():
            D=E/scope;dest=t/(scope+".json")
            need(len(re.findall(rb"(?m)^\s*Running tests/"+test.encode()+rb"\.rs \([^\n]+\)\s*$",(D/"actual.log").read_bytes()))==1,"exact integration target "+scope)
            if key=="supplement":
                script=G/"verify-r68-reflected-intra-group-order.py";extra=[];old=None
            else:
                old=G/f"old-actual-{key}.json"
                need(H(old.read_bytes())==OLD_PINS[key],"exact historical old map "+key)
                scope_key=scope
                need(j["scopes"][scope_key]["receipt_sha256"]==OLD_PINS[key],"old joined receipt binding "+scope)
                extra=["--phase","corrected","--old-receipt",str(old)]
                if key=="gpu-pair":script=G/"verify-r68-reflected-same-mesh-batches.py"
                else:
                    script=G/"verify-r68-reflected-static-culling.py"
                    extra+=["--backend","cpu" if key=="cpu" else "gpu"]
            q=subprocess.run([sys.executable,"-B",str(script),"--log",str(D/"actual.log"),"--exit",str(D/"actual.exit"),
                 "--raw",str(D/"raw"),"--receipt",str(dest),*extra],capture_output=True)
            b=(D/"receipt.json").read_bytes()
            need(q.returncode==0 and not q.stderr and q.stdout==(D/"guard.log").read_bytes() and dest.read_bytes()==b,"exact actual owner receipt replay "+scope)
            r=json.loads(b)
            need(r["exit"]==0 and r["rows"]==rows and r["gaps"]==0 and r["raw_bytes"]==raw_bytes and len(r["raw"])==count and r["marker_sha256_sorted_no_terminal_lf"]==marker,"exact corrected expected scope "+scope)
            data={k:(D/"raw"/k).read_bytes() for k in r["raw"]}
            need(sum(map(len,data.values()))==raw_bytes and all(r["raw"][k]=={"bytes":len(v),"sha256":H(v)} for k,v in data.items()),"complete actual file map "+scope)
            if old:
                prev=json.loads(old.read_bytes())
                need(r["target_rows"]==targets and r["controls" if key=="gpu-pair" else "healthy_controls"]==controls
                     and (r["old_receipt_bound"] if key=="gpu-pair" else r["exact_old_receipt_bound"]),"exact original target and healthy controls "+scope)
                actual_changed=sorted(n for n in r["raw"] if r["raw"][n]!=prev["raw"][n])
                need(len(actual_changed)==changed and actual_changed==r["expected_changed_old_new" if key=="gpu-pair" else "expected_old_new_changed_raw"],"only exact old target buffers changed "+scope)
            else:
                need(r["shadow_draws_both"]==1 and r["actual_color_draws"]==4 and r["legacy_double_control_draws"]==2,"supplemental order/shadow commands")
            maps[scope]=data;summary[scope]={"rows":rows,"targets_now_green":targets,"retained_control_rows":controls,
                "raw_files":count,"raw_bytes":raw_bytes,"changed_historical_buffers":changed,"receipt_sha256":H(b),"marker_sha256":marker}
    need(maps["cpu-debug"]==maps["cpu-release"],"exact CPU full corrected profiles")
    print(json.dumps({"classification":"confirmed_corrected_R68_reflected_culling_and_same_group_order_with_exact_old_raw_binding",
       "helper_checkout":{"commit":checkout[0],"tree":checkout[1]},
       "historical_original_artifact":17907179102,"historical_original_failed_wrapper":True,"historical_original_sha256":OLD_SHA,
       "old_runtime_targets_now_green":49,"retained_old_controls":111,"new_corrected_only_order_controls":2,
       "total_rows":162,"complete_raw_files":478,"complete_raw_bytes":7831552,
       "only_65_historical_target_buffers_changed":True,"407_historical_buffers_exact_retained":True,
       "all_five_actual_and_guard_exits_green":True,"cpu_debug_release_exact":True,"scopes":summary,
       "scope":"Native CPU and native software Vulkan finite static reflected color faces. No browser, hardware, arbitrary posed, shadow-pixel or performance claim."},indent=2,sort_keys=True))
if __name__=="__main__":main()
