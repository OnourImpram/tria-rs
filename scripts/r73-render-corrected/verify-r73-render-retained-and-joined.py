#!/usr/bin/env python3
"""Current actual R72 retained raw + admitted V4 R73 corrected proof join."""
import argparse,hashlib,json,pathlib,re,runpy
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
R72_PRIOR="4d777c88e1cd0ec5e63589ab9162583b007f939ddec0f7903481d11adf07cd78"
R72_GUARD="88dea20e7d81904c175b72e99c0f9e432311dc2b92c2701663b2fc6a3d91bbf6"
R72_BANK="6b7f420cf73e2e24f1983462e2b8c579f14f58b8e59c0f4acc9eaac7559f347d"
R72_MARKERS="e5416c7810e140fff40c947bfce1e5513e402955d69f4276467f84a0a4fe20df"
R73_OLD_RECEIPT="6077da2696a354306031bba252d989492c9a5fbba8a0201387432e2f72525c6d"
R73_OLD_JOIN="ab31995b0805708e9a0ebc376f56d35cedd5c59fe1dd00337012d70063aa4c59"
R73_OLD_BANK="807648161bffaec15bd98a39cc0eb26e30fda4dbd20d4946210f2babe3e53e6f"
R73_NEW_BANK="c2ef5d0e39e4417dd37d010463611ec6c01956070dd7764c567c7fbcdfb4742b"
R73_OLD_MARKERS="9cb6d9fbf808eb0b77006d36d28c5511fa98a0555c21ba888be7460ed8710dea"
R73_NEW_MARKERS="e878cb6ac7fdfbf10fc07821c5d6d8d1dada8b8b19f21716798494ca5fdbddf8"
def retained(root,helper,profile):
    old_bytes=(helper/"r72-prior-corrected-actual.json").read_bytes()
    assert H(old_bytes)==R72_PRIOR
    prior=json.loads(old_bytes)
    assert prior["classification"]=="R72_independent_actual_corrected_world_sprite_subviews_admitted"
    assert prior["artifact"]==17927642478 and prior["outer"]=={"bytes":130494,"sha256":"ef276ecc5bc806731123cab62e813d41f3d66ead5249faf473444c9994baa0b0"}
    assert prior["complete_current_raw"]==480 and prior["cross_profile_all240_byte_exact"] and prior["profiles"][profile]["raw_canonical_sha256"]==R72_BANK and prior["profiles"][profile]["marker_sha256"]==R72_MARKERS
    assert H((helper/"verify-r72-world-sprite-subview.py").read_bytes())==R72_GUARD
    M=runpy.run_path(str(helper/"verify-r72-world-sprite-subview.py"))
    want,marks,rows=M["expected"]("corrected")
    files={p.name:p for p in (root/"raw").iterdir() if p.is_file()}
    assert set(files)==set(want) and len(list((root/"raw").iterdir()))==240
    bank={n:p.read_bytes() for n,p in files.items()};assert bank==want and sum(map(len,bank.values()))==1523712
    for n,off,size,dep,target,combined,raw in M["CASES"]:
        if combined or raw:continue
        full="orthographic-full" if n.startswith("orthographic-") else "perspective-full"
        for ext in ("rgba","depth"):
            for arm in ("wanted-ref1","wanted-ref4"):
                assert bank[f"{n}--{arm}.{ext}"]==M["crop"](bank[f"{full}--wanted-ref1.{ext}"],off,size)
    log=(root/"run.log").read_text();assert (root/"run.exit").read_bytes()==b"0\n"
    test=M["TEST"];assert log.count("test "+test+" ... ")==1 and len(re.findall(r"(?m)^running 1 test\s*$",log))==1
    assert "error[E" not in log and "panicked at" not in log and M["TERMINAL"] not in log
    actual=[]
    for line in log.splitlines():
        if "R72_SPRITE_" in line:
            match=re.fullmatch(r"(?:test "+re.escape(test)+r" \.\.\. )?(R72_SPRITE_.+)",line)
            assert match is not None;actual.append(match[1])
    assert actual==marks and H("\n".join(marks).encode())==R72_MARKERS
    assert len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1
    raw={n:M["row"](b) for n,b in bank.items()}
    assert M["canon"](raw)==R72_BANK
    return {"classification":"actual_retained_r72_sprite_scope_exact","profile":profile,"historical_receipt_sha256":R72_PRIOR,
            "historical_artifact":17927642478,"raw_count":240,"raw_bytes":1523712,"raw_canonical_sha256":R72_BANK,
            "marker_sha256":R72_MARKERS,"actual_exit":0,"rows":rows,"raw":raw}
def join(root,helper):
    old_join=(helper/"old-line/joined.json").read_bytes()
    assert H(old_join)==R73_OLD_JOIN
    oj=json.loads(old_join);assert oj["classification"]=="R73_actual_two_profile_old_strict" and oj["complete_raw"]==744 and oj["complete_raw_bytes"]==4816896 and oj["cross_profile_whole_raw_exact"]
    assert (root/"line.exit").read_bytes()==b"0\n"
    line=json.loads((root/"line/joined.json").read_bytes())
    assert line["classification"]=="R73_actual_two_profile_corrected_strict" and line["complete_raw"]==744 and line["complete_raw_bytes"]==4816896 and line["cross_profile_whole_raw_exact"]
    receipt={};sprite={};primary={}
    for p in ("debug","release"):
        old=(helper/"old-line"/p/"receipt.json").read_bytes()
        assert H(old)==R73_OLD_RECEIPT and oj["profiles"][p]=={"marker_sha256":R73_OLD_MARKERS,"raw_canonical_sha256":R73_OLD_BANK,"receipt_sha256":R73_OLD_RECEIPT,"runtime":101}
        d=root/"line"/p;assert (d/"run.exit").read_bytes()==(d/"guard.exit").read_bytes()==b"0\n"
        b=(d/"receipt.json").read_bytes();r=json.loads(b)
        assert r["classification"]=="actual_corrected_world_line_subview_scope_exact" and r["raw_count"]==372 and r["raw_bytes"]==2408448 and r["healthy_rows"]==19
        assert r["raw_canonical_sha256"]==R73_NEW_BANK and r["runtime"]=={"actual_exit":0,"marker_sha256":R73_NEW_MARKERS,"markers":32,"rows":31,"unresolved":0}
        assert r["old_new"]=={"changed":48,"retained":324,"old_receipt_sha256":R73_OLD_RECEIPT}
        assert line["profiles"][p]=={"marker_sha256":R73_NEW_MARKERS,"raw_canonical_sha256":R73_NEW_BANK,"receipt_sha256":H(b),"runtime":0}
        primary[p]=r["raw"]
        q=root/"sprite"/p;assert (q/"run.exit").read_bytes()==(q/"guard.exit").read_bytes()==b"0\n"
        sb=(q/"receipt.json").read_bytes();s=json.loads(sb);assert s==retained(q,helper,p)
        sprite[p]=s["raw"];receipt[p]={"r73":H(b),"r72_retained":H(sb)}
    assert primary["debug"]==primary["release"] and sprite["debug"]==sprite["release"]
    for lane,count in (("line",372),("sprite",240)):
        d=root/lane/"debug/raw";r=root/lane/"release/raw"
        assert len(list(d.iterdir()))==len(list(r.iterdir()))==count and {n.name for n in d.iterdir()}=={n.name for n in r.iterdir()}
        assert all(n.read_bytes()==(r/n.name).read_bytes() for n in d.iterdir())
    return {"classification":"actual_r73_corrected_world_line_and_retained_r72_sprite_exact",
            "old_line_artifact":17932162946,"old_line_artifact_sha256":"b0595c77cde9fbd0d8527dff1e5401929523523163573982e2345b182b614806",
            "old_line_join_sha256":R73_OLD_JOIN,"new_line_complete_raw":744,"new_line_complete_bytes":4816896,"new_line_changed_per_profile":48,
            "new_line_retained_per_profile":324,"new_line_raw_canonical_sha256":R73_NEW_BANK,"new_line_marker_sha256":R73_NEW_MARKERS,
            "retained_sprite_complete_raw":480,"retained_sprite_complete_bytes":3047424,"retained_sprite_raw_canonical_sha256":R72_BANK,
            "retained_sprite_marker_sha256":R72_MARKERS,"profiles_whole_byte_exact":True,"receipts":receipt}
def main():
    a=argparse.ArgumentParser();a.add_argument("--mode",choices=["retained","join"],required=True);a.add_argument("--root",type=P,required=True);a.add_argument("--helper",type=P,required=True);a.add_argument("--profile",choices=["debug","release"]);a.add_argument("--out",type=P,required=True);q=a.parse_args()
    if q.mode=="retained":
        assert q.profile is not None;r=retained(q.root,q.helper,q.profile)
    else:
        assert q.profile is None;r=join(q.root,q.helper)
    q.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(r["classification"])
if __name__=="__main__":main()
