#!/usr/bin/env python3
"""Strict join: independent admitted old R72 maps and newly actual raw, no native run."""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
def need(v,m):
    if not v:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return sha(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
OLD_RECEIPT="c8c990834439c3767bf842e0c17f16f62a70b9283e12c8f772631c9c1970e7cd"
OLD_BANK="27678fe44da855b52b1042b579a00174870c4c37debaf20a45808cb07bb6fd06"
NEW_BANK="6b7f420cf73e2e24f1983462e2b8c579f14f58b8e59c0f4acc9eaac7559f347d"
OLD_MARKERS="f36cbb978aacbab094027a9103875d3ed29f5abb088555305a863f76899828cd"
NEW_MARKERS="e5416c7810e140fff40c947bfce1e5513e402955d69f4276467f84a0a4fe20df"
TARGETS={"perspective-nw","perspective-ne","perspective-sw","perspective-se"}
TARGET_NAMES={f"{n}--{arm}.{ext}" for n in TARGETS for arm in ("subject1","subject4") for ext in ("rgba","depth")}
def audit(root,helper):
    pr=json.loads((helper/"prior-provenance.json").read_bytes())
    need(pr["provider"]=={"run":51986908931,"job":160735964543,"artifact":17927337051,"bytes":119942,"sha256":"a8a54b6c83a00d4a33fd32f4554e941933081bbc16088e37efee46f43eb5a962"},"exact historical original provider")
    need(pr["source"]=={"helper":"61c411572022db0506334e2f864f85563cc3e240","helper_tree":"786dbc9ce5063201dc66e2044ae0798e3e602f36","test":"0a507219d79b7b5b16eea2b588d21fd1165615c2","test_tree":"c75ba58e6e47a09d49b376b093afcbae6341f95e","accepted":"041c4a354b95fb56969fc8fb5ebc4992c8689754"},"exact historical direct source")
    need(pr["owner_receipts"]=={"debug":OLD_RECEIPT,"release":OLD_RECEIPT} and pr["independent_actual_sha256"]=="e021faca4e3235460c5e36897bd7048ed2f0b79773336812d74d6d30c6133ca1" and pr["raw_canonical_sha256"]==OLD_BANK,"exact historical admitted independent evidence")
    need(pr["joined_sha256"]=="a4f35ac4839b2e2c143538ce29778b73ab392a70d5c073d7475786da11a556eb" and pr["failed_setup_v1"]=={"helper":"b3bc52aa3e4266481682b18562d4eff801a98c98","tree":"8ead4d1020ea7aa5748b4626c01b80db8b2dee06","scope":"Orphan workflow dependency; zero actual jobs. V2 removed only that line."},"exact historical old join and retained workflow-only failure provenance")
    manifests={}
    for line in (root/"SHA256SUMS").read_text().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",line)
        need(m is not None and m[2] not in manifests,"unique exact current manifest")
        manifests[m[2]]=m[1]
    f={str(p.relative_to(root)):p for p in root.rglob("*") if p.is_file()}
    need(set(manifests)==set(f)-{"SHA256SUMS"} and len(manifests)==495,"exact current complete corrected inner proof")
    for n,d in manifests.items():need(sha(f[n].read_bytes())==d,"exact current manifest "+n)
    joined=json.loads((root/"joined.json").read_bytes())
    need(joined["classification"]=="R72_actual_two_profile_corrected_strict" and joined["complete_raw"]==480 and joined["complete_raw_bytes"]==3047424 and joined["cross_profile_whole_raw_exact"] is True,"actual corrected exact profile join")
    oldraw={};newraw={};profiles={}
    for profile in ("debug","release"):
        old=helper/"prior-old"/profile/"receipt.json";ob=old.read_bytes();o=json.loads(ob)
        need(sha(ob)==OLD_RECEIPT and o["classification"]=="guarded_old_world_sprite_subview_discrepancy" and o["runtime"]=={"actual_exit":101,"marker_sha256":OLD_MARKERS,"markers":21,"rows":20,"unresolved":4},"historical admitted actual old red")
        need(len(o["raw"])==240 and canon(o["raw"])==o["raw_canonical_sha256"]==OLD_BANK,"complete historical actual raw hashes")
        d=root/profile
        need((d/"run.exit").read_bytes()==(d/"guard.exit").read_bytes()==b"0\n","actual current real exits0")
        b=(d/"receipt.json").read_bytes();r=json.loads(b)
        need(r["classification"]=="actual_corrected_world_sprite_subview_scope_exact" and r["runtime"]=={"actual_exit":0,"marker_sha256":NEW_MARKERS,"markers":21,"rows":20,"unresolved":0} and r["healthy_rows"]==16 and r["old_new"]=={"changed":16,"retained":224,"old_receipt_sha256":OLD_RECEIPT},"corrected actual exact current scope")
        raw={p.name:{"bytes":len(p.read_bytes()),"sha256":sha(p.read_bytes())} for p in (d/"raw").iterdir()}
        need(len(raw)==240 and sum(v["bytes"] for v in raw.values())==1523712 and raw==r["raw"] and canon(raw)==r["raw_canonical_sha256"]==NEW_BANK,"all independently current raw complete hashes")
        need(set(raw)==set(o["raw"]) and {n for n in raw if raw[n]!=o["raw"][n]}==TARGET_NAMES and len(TARGET_NAMES)==16,"exact old→new change set only subject RGBA/depth")
        for name in TARGETS:
            for ext in ("rgba","depth"):
                want=(d/"raw"/f"{name}--wanted-ref1.{ext}").read_bytes()
                need(all((d/"raw"/f"{name}--{arm}.{ext}").read_bytes()==want for arm in ("wanted-ref4","subject1","subject4")),"corrected complete target worker/reference equality")
            need(r["rows"][name]["legacy"]==324 and r["rows"][name]["want"]==r["rows"][name]["actual"]==r["rows"][name]["prepared_or_raw_picks"]==256 and r["rows"][name]["color_diff"]==r["rows"][name]["depth_diff"]==0,"actual corrected exact target counts")
        need(all(r["rows"][n]==o["rows"][n] for n in r["rows"] if n not in TARGETS),"all16 old healthy controls retained")
        expected_profile={"receipt_sha256":sha(b),"raw_canonical_sha256":NEW_BANK,"marker_sha256":NEW_MARKERS,"runtime":0}
        need(joined["profiles"][profile]==expected_profile,"actual exact profile top receipt")
        oldraw[profile]=o["raw"];newraw[profile]=raw
        profiles[profile]={"receipt_sha256":sha(b),"prior_receipt_sha256":sha(ob),"raw_canonical_sha256":NEW_BANK,"changed":16,"retained":224,"rows":20,"healthy":16}
    need(oldraw["debug"]==oldraw["release"] and newraw["debug"]==newraw["release"],"both complete cross-profile maps byte hashes exact")
    return {"classification":"actual_R72_cpu_world_sprite_subviews_corrected_and_prior_exact","profiles":profiles,"actual_raw_count":480,"actual_raw_bytes":3047424,"independent_old_original_sha256":pr["provider"]["sha256"],"old_raw_map_sha256":OLD_BANK,"actual_current_raw_map_sha256":NEW_BANK,"all_current_raw_rehashed":True,"cross_profile_all240_exact":True,"retained_per_profile":224,"changed_per_profile":16,"scope":"Bounded native CPU world-sized sprite perspective subview extent and geometric picking, no GPU/Web pixel parity claim."}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=P,required=True);p.add_argument("--helper",type=P,required=True);p.add_argument("--out",type=P,required=True);a=p.parse_args()
    out=audit(a.root,a.helper);a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n");print(out["classification"])
if __name__=="__main__":main()
