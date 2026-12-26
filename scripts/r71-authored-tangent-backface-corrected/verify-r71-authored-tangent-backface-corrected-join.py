#!/usr/bin/env python3
"""Strict join of independently admitted old tangent evidence with current complete raw.
No native execution here. No cross-host speed or broad parity claim.
"""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
def need(v,m):
    if not v:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return sha(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
OLD_PINS={"debug":"1d1a3a221b5a22ce91a33e997c0d1f6d5770bf704beb307e6b794c874951d234","release":"14c0ca6a321c791c1534c1f34fe64cfc40a9ffcf663582e59f23721ff5b1c82d"}
OLD_BANK="46479aac7a4326257b1af6b01c08ec67a68c28b1b0ecf2798699185ba6e34bc9"
OLD_MARKERS="60685682dd9ebbfef6c42893c9bbd333f78ed061b83817c946982dfb035a0257"
NEW_MARKERS="4e5579e8fb9e12ccd6034b740b173987accad54102e2f041aa7e7bf4738f6d4a"
TARGETS={"back-positive","back-negative","back-contracted","back-perspective","back-standard-light"}
TARGET_NAMES={f"{n}--{arm}.rgba" for n in TARGETS for arm in ("subject1","subject4")}
def audit(root,helper):
    pr=json.loads((helper/"prior-provenance.json").read_bytes())
    need(pr["provider"]=={"run":51976364272,"job":160702567479,"artifact":17923560471,"bytes":84258,"sha256":"7a18897fcdf4d1c15033a83189e8ca401835f6e1dcc4fb00bc8ed3af1966f55f","file_id":"file_00000000e02892a7b9355ad90b3815ac"},"exact historical original provider")
    need(pr["source"]=={"commit":"60a10f2b744f7b5b259ef07b70d119d06e500a26","tree":"1256e6c5e671ada0ef17ad48a9004042ea4668a3"},"exact historical test source")
    need(pr["owner_receipts"]==OLD_PINS and pr["independent_actual_sha256"]=="d34775dc38f46e3738fb7700d0aeafc00e3b2e9bc2b85373ac2efd53f9166150","exact historical owner and independent provenance")
    need(pr["raw_canonical_sha256"]==OLD_BANK and pr["joined_sha256"]=="58478b4ce04ccb03b9861368e445abcee31ae9d23a43c095227d685c5555fc20","exact historical raw and joined proof")
    manifests={}
    for line in (root/"SHA256SUMS").read_text().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",line)
        need(m is not None and m[2] not in manifests,"exact unique current manifest")
        manifests[m[2]]=m[1]
    files={str(p.relative_to(root)):p for p in root.rglob("*") if p.is_file()}
    need(set(manifests)==set(files)-{"SHA256SUMS"} and len(manifests)==319,"exact complete corrected proof members")
    for n,d in manifests.items():need(sha(files[n].read_bytes())==d,"current manifest raw "+n)
    oldraw={};newraw={};profiles={}
    joined=json.loads((root/"joined.json").read_bytes())
    need(joined["classification"]=="R71_actual_two_profile_corrected_strict" and joined["complete_raw"]==304 and joined["complete_raw_bytes"]==4980736 and joined["cross_profile_whole_raw_exact"] is True,"actual exact profile join")
    for profile in ("debug","release"):
        old=helper/"prior-old"/profile/"receipt.json";ob=old.read_bytes();o=json.loads(ob)
        need(sha(ob)==OLD_PINS[profile] and o["classification"]=="guarded_old_authored_tangent_backface_discrepancy" and o["runtime"]["actual_exit"]==101 and o["runtime"]["unresolved"]==5 and o["runtime"]["marker_sha256"]==OLD_MARKERS,"historical actual admitted red")
        need(len(o["raw"])==152 and canon(o["raw"])==o["raw_canonical_sha256"]==OLD_BANK,"historical complete raw bank")
        d=root/profile;need((d/"run.exit").read_bytes()==(d/"guard.exit").read_bytes()==b"0\n","current actual two exits0")
        b=(d/"receipt.json").read_bytes();r=json.loads(b)
        need(r["classification"]=="actual_corrected_authored_tangent_backface_scope_exact" and r["phase"]=="corrected" and r["runtime"]["actual_exit"]==0 and r["runtime"]["unresolved"]==0 and r["runtime"]["rows"]==19 and r["runtime"]["marker_sha256"]==NEW_MARKERS and r["healthy_rows"]==14,"current exact actual control rows")
        need(r["old_new"]=={"changed":10,"retained":142,"old_map_sha256":sha(ob)},"current exact admitted old prior")
        raw={p.name:{"bytes":len(p.read_bytes()),"sha256":sha(p.read_bytes())} for p in (d/"raw").iterdir()}
        need(len(raw)==152 and sum(x["bytes"] for x in raw.values())==2490368 and raw==r["raw"] and canon(raw)==r["raw_canonical_sha256"],"independently rehashed complete current raw")
        need(set(raw)==set(o["raw"]),"same old/current complete names")
        changed={n for n in raw if raw[n]!=o["raw"][n]};need(changed==TARGET_NAMES,"exact only ten requested RGBA changes")
        for name in TARGETS:
            ref=(d/"raw"/f"{name}--wanted-ref.rgba").read_bytes()
            need((d/"raw"/f"{name}--subject1.rgba").read_bytes()==(d/"raw"/f"{name}--subject4.rgba").read_bytes()==ref,"whole corrected target equals actual independent retained reference")
        oldraw[profile]=o["raw"];newraw[profile]=raw
        need(joined["profiles"][profile]=={"receipt_sha256":sha(b),"raw_canonical_sha256":canon(raw),"marker_sha256":NEW_MARKERS,"runtime":0},"exact actual joined receipt fields")
        profiles[profile]={"receipt_sha256":sha(b),"old_receipt_sha256":sha(ob),"current_raw_canonical_sha256":canon(raw),"changed":10,"retained":142,"rows":19,"healthy":14}
    need(oldraw["debug"]==oldraw["release"] and newraw["debug"]==newraw["release"],"actual complete both profiles raw equality")
    return {"classification":"actual_R71_cpu_authored_tangent_backface_corrected_and_prior_exact","profiles":profiles,"actual_raw_count":304,"actual_raw_bytes":4980736,"independent_old_original_sha256":pr["provider"]["sha256"],"old_raw_map_sha256":OLD_BANK,"all_current_raw_rehashed":True,"cross_profile_all152_exact":True,"unchanged_per_profile":142,"changed_per_profile":10,"same_backend_profile_only":True,"scope":"Bounded native CPU normal-map authored backface fix. No GPU/Web or universal Three parity."}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=P,required=True);p.add_argument("--helper",type=P,required=True);p.add_argument("--out",type=P,required=True);a=p.parse_args()
    out=audit(a.root,a.helper);a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n");print(out["classification"])
if __name__=="__main__":main()
