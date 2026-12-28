#!/usr/bin/env python3
"""R85 fail-closed aggregate: actual files, exact old & adjacent anchors, statuses and final artifact manifest."""
import hashlib,json,re,sys
from pathlib import Path
import verify
def sha(b):return hashlib.sha256(b).hexdigest()
root=Path(sys.argv[1]).resolve()
before=len(sys.argv)==3 and sys.argv[2]=="--before-upload"
assert len(sys.argv)==(3 if before else 2)
def get(name):return (root/name).read_bytes()
def js(name):return json.loads(get(name))
for name in ("prior","prior-replay","preflight","private","legacy","desired","r83","r84","legacy-guard","desired-guard","adjacent-guard"):
    assert get(name+".status")==b"0\n",name
p=get("prior-pins.json")
assert len(p)==119173 and sha(p)=="56dfd28606ddbcd70c6f723aa0bf4e74139e93bc6e0fbddeca6d417d27b3a461"
pins=json.loads(p)
q=js("prior-check.json")
assert q=={**pins["old"],"all443_members_exact":True,"original_hosted_failure_preserved":True,"manifest_verified":442}
assert sha(get("prior-original-SHA256SUMS"))==pins["old"]["members"]["SHA256SUMS"]["sha256"]
o,l,d=(js(n+"-verified.json") if n!="prior" else js("prior-replay.json") for n in ("prior","legacy","desired"))
expected_old={n.removeprefix("raw/"):v for n,v in pins["old"]["members"].items() if n.startswith("raw/")}
assert len(expected_old)==424 and o["raw"]==l["raw"]==expected_old
assert o["lane"]=="old-red" and l["lane"]=="legacy" and d["lane"]=="desired"
assert o["compile_red"]=={"exact_missing_code_counts":{"E0432":1,"E0599":4},"sha256":pins["old"]["members"]["compile.log"]["sha256"]}
assert o["log"]==pins["old"]["members"]["runtime.log"]
assert all(x["raw_count"]==424 and x["raw_bytes"]==6946816 for x in (o,l,d))
assert l["prior_exact_comparison"]=={"changed":[],"changed_count":0,"retained":424}
wanted=set()
for m in verify.MODES:
    wanted.update(f"{m}/{n}-request.rgba" for n,red in verify.CHARTS.items() if red)
    wanted.update(f"{m}/{n}-request.rgba" for n,(_,_,_,ordinary) in verify.LIFE.items() if not ordinary and n!="cold-a")
    wanted.add(f"{m}/independent-device-cold-request.rgba")
assert len(wanted)==60 and d["prior_exact_comparison"]=={"changed":sorted(wanted),"changed_count":60,"retained":364}
def raw_map(lane):
    q={}
    for f in sorted((root/lane).rglob("*")):
        assert not f.is_symlink()
        if f.is_dir():continue
        assert f.is_file()
        b=f.read_bytes();assert len(b)==16384
        q[f.relative_to(root/lane).as_posix()]={"bytes":len(b),"sha256":sha(b)}
    return q
assert raw_map("legacy")==l["raw"] and raw_map("desired")==d["raw"]
assert set(l["raw"])==set(d["raw"]) and {n for n in l["raw"] if l["raw"][n]!=d["raw"][n]}==wanted
for n in wanted:
    if n.endswith("/independent-device-cold-request.rgba"):
        wanted_ref=n.replace("independent-device-cold-request","source-b-reference")
    else:
        wanted_ref=n.removesuffix("-request.rgba")+"-reference.rgba"
    assert get("desired/"+n)==get("legacy/"+wanted_ref),n
for lane,receipt,rows,writes,b in (("legacy",l,343,285,14927616),("desired",d,345,335,17546496)):
    assert receipt["trace"]=={"adapter":pins["old"]["adapter"],"trace_rows":rows,"cube_writes":writes,"cube_payload_bytes":b}
    log=get(lane+".log")
    assert receipt["log"]=={"bytes":len(log),"sha256":sha(log)}
assert o["trace"]==l["trace"]
a=js("adjacent-verified.json")
assert a["adapter"]==d["trace"]["adapter"] and a["historical_raw_hash_exact"]==459
assert (a["r83_current_charts"],a["r83_current_typed_denials"],a["r84_current_charts"],a["r84_current_healthy"],a["r84_current_typed_denials"])==(50,33,14,22,37)
for lane,count in (("r83",222),("r84",237)):
    assert len(a[lane])==count and raw_map(lane)==a[lane]==pins["adjacent"]["members"][lane]
private=get("private.log").decode()
assert private.count("running 1 test")==1
assert re.search(r"test ibl::r85_strict_ibl_trust_requires_originating_completed_write \.\.\. ok",private)
assert len(re.findall(r"test result: ok\. 1 passed; 0 failed;",private))==1 and "panicked at " not in private
assert get("source-check.json")==get("restored-source-check.json")
source=js("source-check.json")
assert source["tracked_clean"] is True and source["all_worktree_sha_and_git_blob_exact"] is True
candidates=get("icd-candidates.txt").decode().splitlines()
assert len(candidates)==1 and re.fullmatch(r"/usr/share/vulkan/icd\.d/lvp_icd[^/]*\.json",candidates[0])
icd=candidates[0]
assert get("icd-owner.txt").decode() in (f"mesa-vulkan-drivers:amd64: {icd}\n",f"mesa-vulkan-drivers: {icd}\n")
ip=get("icd.sha256").decode()
assert re.fullmatch(r"[0-9a-f]{64}  "+re.escape(icd)+r"\n",ip)
env=get("environment.log").decode().splitlines()
assert env.count("ICD="+icd)==1 and env.count("VK_DRIVER_FILES="+icd)==1 and env.count(ip.rstrip("\n"))==1
assert any("release: 1.101.0" in v for v in env) and any(v.startswith("cargo 1.101.0 ") for v in env)
assert any("llvmpipe" in v.lower() for v in env) and any("PHYSICAL_DEVICE_TYPE_CPU" in v for v in env)
result=dict(schema="R85-corrected-native-IBL-yaw-aggregate-v1",source=source,prior_archive=pins["old"]["archive"],prior_artifact=pins["old"]["artifact"],old_hosted_failure_preserved=True,old_replay_pass=True,legacy_all424_prior_exact=True,desired_target_changes=60,desired_retained=364,primary_current_raw424=424,adjacent_historical_full_raw_sha_exact=459,current_raw_count=1307,current_raw_bytes=1307*16384,typed_portable=73,injected_abort=4,consumed_backend_callback=2,strict_private_regular=1,legacy_trace=l["trace"],desired_trace=d["trace"],adapter=d["trace"]["adapter"],icd=icd,icd_sha256=ip.split()[0],scope="Native Vulkan CPU software llvmpipe only; actual whole images and queue write bytes, no physical device or speed inference.",receipt_sha={name:sha(get(name)) for name in ("prior-replay.json","prior-check.json","legacy-verified.json","desired-verified.json","adjacent-verified.json","source-check.json","environment.log","private.log")})
payload=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
if before:
    sys.stdout.buffer.write(payload)
else:
    assert get("runner.status")==b"0\n" and get("verified.json")==payload
    files={}
    for f in root.rglob("*"):
        assert not f.is_symlink()
        if f.is_dir():continue
        assert f.is_file()
        n=f.relative_to(root).as_posix()
        if n!="SHA256SUMS":files[n]=sha(f.read_bytes())
    manifest={}
    for line in get("SHA256SUMS").decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",line)
        assert m and m[2] not in manifest
        assert all(x not in ("",".","..") for x in m[2].split("/")) and "\\" not in m[2]
        manifest[m[2]]=m[1]
    assert files==manifest
    print("R85_FINAL_HARD_JOIN_PASS",len(files),sha(payload),len(wanted),1307)
