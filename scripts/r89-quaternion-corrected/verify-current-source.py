#!/usr/bin/env python3
"""Strict corrected source and complete focused Git closure. Unbound placeholders cannot run."""
import hashlib,json,os,runpy,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/"previous/verify-source.py"))
P=json.loads((HERE/"current-pins.json").read_bytes())
B="6ed7ff8397fcfb49ac061867947e83d28545a8fa";BT="44542958b40ee8b7e568b28ce1d5b079bb2ef201"
C="d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8";CT="a138bd11f7e29c1367d6334f38cf85deaedae2f7"
H="a861301a0fb3d143109fa5d3ec4f92cbc939e6a4";HT="05f0d329b3b661a0cd688f1262d217ed5490f5a7"
PRODUCT="crates/tria-math/src/quat.rs";FIXTURE="crates/tria/tests/r89_quaternion_rotation.rs"
def git(*a):return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def text(*a):return git(*a).decode().strip()
def info(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def snap(c):
 raw=git("ls-tree","-r","-z",c,"--",*OLD["PINS"]["focus"])
 files=OLD["records"](raw)
 for n,row in files.items():
  b=git("show",c+":"+n);assert OLD["blob"](b)==row["git_blob"]
  row.update(info(b))
 return {"closure":{**info(raw),"entries":len(files)},"files":files}
def main():
 assert P["base"]==B and P["baseTree"]==BT and P["canonical"]==C and P["canonicalTree"]==CT
 assert P["oldHelper"]==H and P["oldHelperTree"]==HT
 for name in ("preformat","preformatTree","normalized","normalizedTree"):
  assert len(P[name])==40 and all(x in "0123456789abcdef"for x in P[name]),"immutable binding required"
 pre,pt,norm,nt=[P[n]for n in ("preformat","preformatTree","normalized","normalizedTree")]
 OLD["commit"](B,BT);OLD["commit"](C,CT,B);OLD["commit"](H,HT,C)
 OLD["commit"](pre,pt,C);OLD["commit"](norm,nt,pre)
 head=text("rev-parse","HEAD");tree=text("rev-parse","HEAD^{tree}")
 assert head==os.environ["GITHUB_SHA"];OLD["commit"](head,tree,norm)
 assert not git("status","--porcelain","--untracked-files=no")
 oldsnap=snap(C);oldpins=OLD["PINS"];f=oldpins["fixture"]
 assert snap(B)==dict(closure=oldpins["baseClosure"],files=oldpins["baseFiles"])
 assert oldsnap==snap(H)==dict(closure=oldpins["projectedCanonicalClosure"],files={**oldpins["baseFiles"],FIXTURE:{**{k:f[k]for k in ("bytes","sha256","git_blob")},"mode":"100644"}})==P["oldCanonicalFocus"]
 pre_snap=snap(pre);norm_snap=snap(norm)
 assert pre_snap==P["preformatFocus"] and norm_snap==P["normalizedFocus"]==snap(head)
 assert len(pre_snap["files"])==len(norm_snap["files"])==40 and pre_snap["files"].keys()==norm_snap["files"].keys()
 assert {n for n,r in pre_snap["files"].items()if r!=oldsnap["files"][n]}=={PRODUCT}|set(P["approvedOtherProducts"])
 assert pre_snap["files"][PRODUCT]==P["exactAuthorizedProduct"]
 assert set(P["approvedOtherProducts"])=={"crates/tria-geometry/src/lib.rs","crates/tria-geometry/src/pcd.rs","crates/tria/src/lib.rs"}
 assert all(pre_snap["files"][n]==row for n,row in P["approvedOtherProducts"].items())
 assert P["singleOwnerProjectedPreformatFocus"]["closure"]["sha256"]=="87b16c4355c2735397c0d1f0c7e78a6554869d30baeec94302b3fe3a03a97fbc"
 assert all(P["singleOwnerProjectedPreformatFocus"]["files"][n]==row for n,row in pre_snap["files"].items()if n not in P["approvedOtherProducts"])
 assert {n for n,r in norm_snap["files"].items()if r!=pre_snap["files"][n]}<={PRODUCT,FIXTURE}|set(P["approvedOtherProducts"])
 assert P["formatter"]["rows"] and P["formatter"]["artifact"] and P["formatter"]["run"]
 # Root combined guard independently enforces exact actual formatter raw before/after for all files.
 for name,row in norm_snap["files"].items():
  b=Path(name).read_bytes()
  assert Path(name).is_file() and not Path(name).is_symlink() and b==git("show",norm+":"+name)==git("show",head+":"+name)
  assert {**info(b),"mode":row["mode"],"git_blob":OLD["blob"](b)}==row
 for f in (HERE/"previous").iterdir():
  assert f.is_file()and not f.is_symlink()and f.read_bytes()==git("show",H+":scripts/r89-quaternion-old/"+f.name),f.name
 assert info((HERE/"prior-old.json").read_bytes())==P["priorOld"]
 print(json.dumps(dict(classification="actual_corrected_exact_focused_source",base=B,baseTree=BT,canonical=C,canonicalTree=CT,
  oldHelper=H,oldHelperTree=HT,preformat=pre,preformatTree=pt,normalized=norm,normalizedTree=nt,helper=head,helperTree=tree,
  focusedClosure=norm_snap["closure"],focusedFiles=norm_snap["files"],formatter=P["formatter"],actualHostedSource=True),sort_keys=True,indent=2))
if __name__=="__main__":main()
