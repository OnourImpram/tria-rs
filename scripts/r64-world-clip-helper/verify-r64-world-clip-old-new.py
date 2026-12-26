#!/usr/bin/env python3
"""Bind scoped corrected R64 raw captures to frozen independently verified baseline."""
import argparse
import hashlib
import json
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
OLD_SHA="e2e77a1d51a379d99944d848b9b4eb430d30e136476a31bb130ba2cf4ac5b876"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--old-map",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args();e=a.evidence
    assert H(a.old_map.read_bytes())==OLD_SHA
    old=json.loads(a.old_map.read_text())
    assert old["schema"]=="tria-r64-world-clip-verified-old-raw-v1"
    records={};profiles={}
    for profile in ("debug","release"):
        profiles[profile]={}
        for lane in ("main","varying"):
            baseline=old["lanes"][lane];prior=baseline["raw_sha256"]
            expected_changed=set(baseline["expected_changed_on_desired"])
            for phase in ("legacy","desired"):
                name=f"{lane}-{profile}-{phase}"
                assert (e/f"{name}.exit").read_bytes()==b"0\n"
                assert (e/f"{name}-guard.exit").read_bytes()==b"0\n"
                receipt=e/f"{name}.json";r=json.loads(receipt.read_text())
                assert r["phase"]==phase and r["exit"]==0
                assert r["actual_log_sha256"]==H((e/f"{name}.log").read_bytes())
                raw_dir=e/f"raw-{name}"
                hashes={}
                for f in sorted(raw_dir.iterdir()):
                    assert f.is_file() and not f.is_symlink() and f.stat().st_size==16384
                    hashes[f.name]=H(f.read_bytes())
                assert hashes==r["raw_sha256"] and len(hashes)==r["raw_count"]
                classification={("main","legacy"):"legacy_world_cutaway_capability_gap",("main","desired"):"explicit_cpu_world_cutaway_applied",("varying","legacy"):"legacy_varying_w_cutaway_gap",("varying","desired"):"varying_w_retained_raw_exact"}[lane,phase]
                assert r["classification"]==classification
                if lane=="main":
                    assert r["old_differences"]==baseline["old_differences"]
                    assert r["marker_count"]==(16 if phase=="legacy" else 26)
                    assert r["invalid_rows"]==(0 if phase=="legacy" else 9)
                    assert r["gaps"]==(13 if phase=="legacy" else 0)
                else:
                    for k,v in baseline["old_differences"].items():
                        if phase=="desired" and k in ("target_color","target_depth"):
                            assert r[k]==0
                        else:
                            assert r[k]==v
                extra=set(hashes)-set(prior);missing=set(prior)-set(hashes)
                changed={n for n in prior if n in hashes and hashes[n]!=prior[n]}
                assert not missing
                if phase=="legacy":
                    assert not changed and not extra and hashes==prior
                else:
                    assert changed==expected_changed
                    if lane=="main":
                        expected_invalid={f"invalid-{n}.{ext}" for n in ("out-of-range","duplicate","zero-normal","nan-normal","infinite-normal","nan-constant","infinite-constant","line-list","point-list") for ext in ("rgba","depth-f32le")}
                        assert extra==expected_invalid
                    else:
                        assert not extra
                unchanged=set(prior)&set(hashes)-changed
                assert len(unchanged)+len(changed)==len(prior)
                profiles[profile][f"{lane}-{phase}"]=hashes
                records[name]={"classification":classification,"receipt_sha256":H(receipt.read_bytes()),"raw_count":len(hashes),"same_count":len(unchanged),"changed_count":len(changed),"new_count":len(extra),"changed_names":sorted(changed),"new_names":sorted(extra)}
    assert profiles["debug"]==profiles["release"],"Cross-profile whole raw identity failed"
    assert len(records)==8
    out={"schema":"tria-r64-world-clip-corrected-old-new-v1","classification":"confirmed_no_gap_with_exact_legacy_and_retained_bytes","baseline_sha256":old["baseline_archive_sha256"],"old_map_sha256":OLD_SHA,"profiles_raw_exact":True,"raw_total":556,"raw_per_profile":278,"legacy_raw_per_profile":130,"desired_raw_per_profile":148,"desired_old_unchanged":76,"desired_old_targeted_changed":54,"desired_new_atomic":18,"records":records}
    assert sum(row["raw_count"] for row in records.values())==out["raw_total"]
    a.receipt.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in out.items() if k!="records"},sort_keys=True))
if __name__=="__main__":main()
