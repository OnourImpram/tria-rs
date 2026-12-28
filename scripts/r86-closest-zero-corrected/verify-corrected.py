#!/usr/bin/env python3
"""R86 corrected native scoped proof: independent oracle, all old raw, no old runtime repeat."""
import hashlib,io,json,pathlib,re,runpy,shlex,sys,zipfile
if not __debug__:raise RuntimeError("strict assertions mandatory")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}
HERE=pathlib.Path(__file__).resolve().parent
old=runpy.run_path(str(HERE/"verify-old-retained.py"))
strict=old["strict"]
def prior(old_dir,official_tar):
    p=pathlib.Path(old_dir)
    pmap=strict((HERE/"admitted-old.json").read_bytes())
    assert pmap["run"]==52297384169 and pmap["job"]==161735477185 and pmap["artifact"]==18050452154 and pmap["archive"]=={"bytes":4534316,"sha256":"6570d658a8823efbcd95c7082a7196e707ac454eab765be780e91da5b6a7062e"}
    assert pmap["terminal_success"] and pmap["direct_source"]["helper"]=="44284fa5fc516f0b1151edd1bdbc7cc723f676b5"
    assert set(x.name for x in p.iterdir())==set(pmap["members"]) and all(x.is_file() and not x.is_symlink() for x in p.iterdir())
    members={x.name:x.read_bytes() for x in p.iterdir()}
    assert {k:R(v) for k,v in members.items()}==pmap["members"]
    assert strict(members["manifest.json"])=={k:R(v) for k,v in members.items() if k!="manifest.json"}
    original=members["original-physics.zip"]
    official=members["original-official.zip"]
    assert R(original)=={"bytes":36028,"sha256":"78e39b24904006edb9056a2c96c42767ca8092ac4117e51e23548a1b7a2083a4"}
    assert R(official)=={"bytes":4489862,"sha256":"00a50949f52e92c89f8406263001beca59073c3bc3214031d669ff3b6647f54c"}
    with zipfile.ZipFile(io.BytesIO(official)) as z:
        assert z.namelist()==["three-0.188.0.tgz"] and z.testzip() is None
        tar=z.read("three-0.188.0.tgz")
    assert tar==pathlib.Path(official_tar).read_bytes() and R(tar)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
    with zipfile.ZipFile(io.BytesIO(original)) as z:
        names=z.namelist();assert len(names)==len(set(names))==54 and z.testzip() is None
        rows={n:z.read(n) for n in names}
    assert strict(rows["manifest.json"])=={k:R(v) for k,v in rows.items() if k!="manifest.json"}
    assert rows["guard.exit"]==b"1\n" and "receipt.json" not in rows and b"retained==retained_markers()" in rows["guard.log"]
    class M:
        def __init__(self,k=""):self.k=k
        def __truediv__(self,n):return M(self.k+n)
        def read_bytes(self):return rows[self.k]
        def read_text(self):return self.read_bytes().decode()
    oracle_b=(HERE/"expected.json").read_bytes()
    assert R(oracle_b)=={"bytes":99926,"sha256":"8dee8f431862886de5912c1fac6585082fc385338ea36e4e6a89c61c6f2824fe"}
    proof=old["check_old"](M(),strict(oracle_b))
    proof_b=(json.dumps(proof,sort_keys=True,indent=2)+"\n").encode()
    assert proof_b==members["replayed-receipt.json"] and R(proof_b)=={"bytes":120987,"sha256":"2840f42cba1259fd404fc3a63183f601bb881b351db46647a9a971ef8632e54c"}
    summary=strict(members["replay-summary.json"])
    assert summary==pmap["actual_summary"] and R(members["replay-summary.json"])=={"bytes":1968,"sha256":"68eb4d3e1f577e80552ba8b962d671cb5e59fca5d76c075d341a29f4e576cf28"}
    assert summary["evidence"]["original_guard_exit"]==1 and summary["evidence"]["original_guard_reproduced"] and not summary["evidence"]["actual_runtime_repeated"]
    assert summary["evidence"]["negative_controls_rejected"]==["omitted-reference","mutated-reference","duplicated-reference","changed-runtime-miss"]
    assert proof["source"]["canonical"]=="fcd97a0697c7ab134dd668456ab0715a26687915" and proof["source"]["native_current_sha256"]=="0f948e4a5d0d6a8b956c7ddced44e8b9ab9b7cff2b82a6cf24d107186e264553"
    return proof,rows,{"original_job_failed_guard_preserved":True,"hosted_replay_passed":True,"prior_receipt":R(proof_b),"prior_summary":R(members["replay-summary.json"]),"old_original":R(original),"old_official":R(official),"official_inner_byte_equal":R(tar),"old_members":54,"replay_members":9,"source_v1_v2_literal_pin":"0f948e4a5d0d6a8b956c7ddced44e8b9ab9b7cff2b82a6cf24d107186e264553","negative_controls":summary["evidence"]["negative_controls_rejected"]}
def corrected(e,prior_proof,old_rows,prior_result):
    oracle=strict((HERE/"expected.json").read_bytes())
    tests=sorted(oracle["test_rows"])
    assert len(tests)==9 and len(oracle["rows"])==274 and len(oracle["source_markers"])==41
    cmds={}
    for line in (e/"commands.log").read_text().splitlines():
        key,cmd=line.split("\t",1);assert key not in cmds
        cmds[key]=shlex.split(cmd)
    assert list(cmds)==["source","versions","prior","fetch","official"]+[f"{p}-{t}" for p in ("debug","release") for t in tests+["retained"]]+["guard"]
    assert cmds["source"][:2]==["python3","-B"] and cmds["source"][2].endswith("/verify-source.py")
    assert cmds["fetch"]==["cargo","fetch","--locked"]
    assert cmds["official"][0]=="node" and cmds["official"][1].endswith("/official.mjs")
    for key in ("source","versions","prior","fetch","official-archive","official"):assert (e/(key+".exit")).read_bytes()==b"0\n"
    assert strict((e/"prior.json").read_bytes())==prior_result
    assert (e/"official-archive.log").read_text().strip().endswith("three-0.188.0.tgz: OK")
    assert (e/"official.log").read_bytes()==old_rows["official.log"] and strict((e/"official.log").read_bytes())==prior_proof["official"]
    versions=(e/"versions.log").read_text()
    assert all(s in versions for s in ("rustc 1.101.0 (4fe83d837 2026-12-22)","cargo 1.101.0 (6b5fa4792 2026-12-16)","rustfmt 1.","clippy 0.1.101","v24.22.3"))
    source=strict((e/"source.log").read_bytes())
    assert source["canonical_v1"]=="fcd97a0697c7ab134dd668456ab0715a26687915" and source["canonical_v2"]=="d8573f7b834a13e6554901a1245949b29e8a1321" and source["old_scope_v1_v2_equal"] and source["current_pins_exact"] and source["normalized"]=="bc802e78a9ed8dee4db80cac616c31d847eb4355" and source["normalized_tree"]=="abecdbf5c032a81491cd16e432d6b3d6de65e1ce"
    profiles={}
    for profile in ("debug","release"):
        allrows={};sources={};named={};healthy=0;recovered=0
        prior_profile=prior_proof["profiles"][profile]
        for test in tests:
            key=f"{profile}-{test}"
            assert cmds[key]==old["command_expected"](profile,test) and (e/(key+".exit")).read_bytes()==b"0\n"
            raw=(e/(key+".log")).read_bytes();t=raw.decode()
            assert not re.search(r"error\[E\d+\]|could not compile|panicked at |R86_EXACT_MEMBERSHIP case=",t)
            assert re.findall(r"(?m)^running (\d+) tests?\s*$",t)==["1"]
            assert re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ",t)==[test]
            assert old["SUMMARY"].findall(t)==[("ok","1","0","0","0","8")]
            rr,ss=old["parse_observation"](t)
            keys={k for k in oracle["rows"] if oracle["cases"][k.split(" ",1)[0]]["test"]==test}
            assert set(rr)==keys and len(rr)==oracle["test_rows"][test]
            assert set(ss)=={c for c,x in oracle["cases"].items() if x["test"]==test}
            for k,row in rr.items():
                want=oracle["rows"][k];prior_row=prior_profile["exact_rows"][k]
                assert row=={"query":want["query"],"observed":want["corrected_expected"]}
                if want["old_predicted"]==want["corrected_expected"]:
                    assert row==prior_row
                    healthy+=1
                else:
                    assert prior_row=={"query":want["query"],"observed":"none"} and row["observed"]!="none"
                    recovered+=1
            for c,row in ss.items():
                assert row==prior_profile["source_markers"][c]
            assert not set(allrows)&set(rr) and not set(sources)&set(ss)
            allrows.update(rr);sources.update(ss);named[test]={"exit":0,"rows":len(rr),**R(raw)}
        key=f"{profile}-retained";assert cmds[key]==old["command_expected"](profile,"retained") and (e/(key+".exit")).read_bytes()==b"0\n"
        raw=(e/(key+".log")).read_bytes();t=raw.decode()
        assert sorted(re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ",t))==sorted(old["TEST_NAMES"])
        sums=old["SUMMARY"].findall(t)
        assert len(sums)==5 and sorted(int(x[1]) for x in sums)==[2,2,2,4,4] and all(x[0]=="ok" and all(y=="0" for y in x[2:]) for x in sums)
        retained=sorted(re.findall(r"(R63_SURFACE_[^\r\n]+|R71_WORLD_[^\r\n]+)",t))
        assert retained==old["retained_markers"]()==prior_profile["retained_markers"]
        assert (len(allrows),len(sources),len(retained),healthy,recovered)==(274,41,58,168,106)
        profiles[profile]={"actual_passed":9,"actual_retained_tests":14,"healthy_literal_rows":168,"newly_admitted_rows":106,"exact_rows":allrows,"source_markers":sources,"retained_markers":retained,"raw_named_commands":named,"retained_log":R(raw)}
    for k in ("exact_rows","source_markers","retained_markers"):
        assert profiles["debug"][k]==profiles["release"][k]
    return {"classification":"R86 actual corrected exact-zero membership scope","source":source,"admitted_old":prior_result,"oracle":R((HERE/"expected.json").read_bytes()),"official":prior_proof["official"],"profiles":profiles,"scope":"Computed-zero unresolved certificate recovery on represented finite coordinates only; original prior runtime failures are preserved by admitted hosted V2 pure replay, all 106 new rows and 168 old healthy +58 retained marker rows exact each profile. No exact projection, physical simulation or broader world/official parity claim."}
def main():
    mode=sys.argv[1]
    if mode=="prior":
        _,_,result=prior(sys.argv[2],sys.argv[3])
        out=pathlib.Path(sys.argv[4]);assert not out.exists()
        out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    elif mode=="corrected":
        e=pathlib.Path(sys.argv[2]);p,old_rows,result=prior(sys.argv[3],sys.argv[4])
        out=pathlib.Path(sys.argv[5]);assert not out.exists()
        out.write_text(json.dumps(corrected(e,p,old_rows,result),sort_keys=True,indent=2)+"\n")
    else:raise ValueError(mode)
if __name__=="__main__":main()
