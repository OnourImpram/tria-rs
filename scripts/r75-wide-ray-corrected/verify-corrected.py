#!/usr/bin/env python3
"""R75 exact old/new ray proof plus retained full geometry. Unbound until real format."""
import argparse,difflib,hashlib,json,pathlib,re,runpy,stat,subprocess,zipfile
H=lambda b:hashlib.sha256(b).hexdigest()
BASE="a36f07a7518b4dc631627225895ff6f54f23f13c";BASE_TREE="7b8f113a5c4f366cd998b1acbb37eab0e4617496"
TEST="ba75d9d6c4817d943e17d0e7dd5578691ad0b018";TEST_TREE="c55d977e3bf45125f162f242ece00cec75e5e951"
OLD_TEST="828ec12e9111a02294f862fdd2b588690f340864";OLD_TEST_TREE="720f9fafdea06aac35d14022f833a8549c42addb"
PRE_FORMAT='db618f5321ab32db3543f560f79ed882ce6cdedd';PRE_FORMAT_TREE='382e46d2f1027c18528b8040b87d5606d9c46235'
NORMALIZED='fc25953a97a2f700d39788a3a2e126965c443ab2';NORMALIZED_TREE='485b9b51192dd42b12de63eee00551ab2f21b729'
FORMAT_ORIGINAL_SHA='5096b439d34cc5592f7916a60a8f36974b0cded71e1db17426f7ad822c7fa8d2';FORMAT_ROWS_SHA='67063a88841b0639f1edbbf2f23c16139e799f48068e578d5c399fae70363fef'
OLD_HELPER="6ff978a81385a4e1d5adfa65f900946e9cbe7d38";OLD_HELPER_TREE="822d4bde8c142dfef8fbe57bbd483e0ac2d1296a"
OLD_SHA="d3300067be295f2ef2a9ad7b2121a7c80b2fda79f0b06c8aca96331e22df9b43";OLD_GUARD="1ac6ee2c58c2ed29a2840df418e2bfcb8add7ca83bdf3eec3ea0493868e4a849"
ANALYTIC="99ee9aa5420887cff9bca4145c6849a46fff5f351df9381bef824e5d4f92c427"
OLD_MARKERS="b16c198d2cf76b04077b17c3cceea15b83b829ef9a2697302b6cf94d82f1ddaa";NEW_MARKERS="aa1f68b63a755d7f6063f81a45818dc6b0467b6b04e2cfac6f1e3cae2fc098a7"
PRIOR_SHA="41d8c49cc4faa9cb7aae6319a31242f3d8c5ae67972fd2fb950b954331f15f82";PRIOR_MAP="6141d464331e3d458be5c1b93b53358470c88b82341c2c4f9b10c7c56febefdd"
PRIOR_CANONICAL="68a1ebbec9da26d59b303666408ade5cdc8a4123ef69d37c7130a9926ff114c2"
CLOSURE=("Cargo.toml","Cargo.lock","crates/tria-math","crates/tria-geometry")
BASE_CLOSURE="15543bd26b9cd17dbee16d41a382c79dfe98e9e7cb0865ff40666172d4593a2f";TEST_CLOSURE="b074bc397502982bccff6e3771629b49ba43475d7a79d561fb394d9398a017c5"
RAY_FILES={"crates/tria-geometry/src/ray.rs","crates/tria-geometry/src/bvh.rs"}
ASSET_FILES={"crates/tria-geometry/src/formats.rs","crates/tria-geometry/src/lib.rs"} # confirm exact other owner product before binding
FIXTURES={"crates/tria-geometry/tests/r75_wide_ray_nearest.rs","crates/tria-geometry/tests/r75_ply_bounded.rs"}
DOC="docs/WIDENED_OBJECT_SPACE_RAY_HITS.md"
NEW={
 "tests/r75_wide_ray_nearest.rs":{
  "r75_bruteforce_selects_true_nearer_triangle_before_narrowing","r75_healthy_closed_triangle_contacts","r75_healthy_misses_and_generic_bounds_callback","r75_healthy_true_ties_and_resolvable_depth","r75_near_first_preserves_selected_attributes_and_true_point","r75_split_bvh_selects_true_nearer_triangle_before_narrowing","r75_widened_direct_point_on_near_layer"},
 "tests/r75_ply_bounded.rs":{
  "r75_ply_bounded_exact_tiny_profile_and_each_preflight","r75_ply_bounded_checks_both_seam_expansions","r75_ply_bounded_default_web_profile_pinned"}
}
HELPERS={
 "wide-ray-oracle.py":"7f6ecf7a32923cac774c5072d79afb29335f0cb30cb33d8c52c4c428830a4a12",
 "verify-r75-wide-ray.py":"c5d4220d454411051f9d8cebbcddde540dad79c8198f5d73a9b98b89ac8344f6",
 "run-r75-wide-ray.sh":"6fffaacfd7ce9aec6b326133a9821fdc3a56a28b12dd017dfad1ba4649f7ac33",
 "geometry-inventory.py":"2eca7817d837277a39a8c5e39d788d57c2cb1a5bf967acc26466dc7a7548332f",
 "prior-geometry-actual.json":PRIOR_MAP,"prior-full-native-original.zip":PRIOR_SHA,"old-original.zip":OLD_SHA
}
def git(r,*args):return subprocess.check_output(["git","-C",str(r),*args])
def bind(repo,product):
 assert all(x is not None for x in (NORMALIZED,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA)),"unbound R75 helper cannot verify runtime"
 assert product==NORMALIZED and git(repo,"rev-parse",product+"^{tree}",PRE_FORMAT+"^{tree}").decode().splitlines()==[NORMALIZED_TREE,PRE_FORMAT_TREE]
 assert git(repo,"rev-parse",BASE+"^{tree}",TEST+"^{tree}").decode().splitlines()==[BASE_TREE,TEST_TREE]
 assert git(repo,"show","-s","--format=%P",TEST).decode().split()==[BASE]
 assert git(repo,"show","-s","--format=%P",product).decode().split()==[PRE_FORMAT]
 assert git(repo,"show","-s","--format=%P",PRE_FORMAT).decode().split()==[TEST]
 before=git(repo,"ls-tree","-r",BASE,"--",*CLOSURE);test=git(repo,"ls-tree","-r",TEST,"--",*CLOSURE);cur=git(repo,"ls-tree","-r",product,"--",*CLOSURE)
 assert len(before.splitlines())==67 and H(before)==BASE_CLOSURE
 assert len(test.splitlines())==69 and H(test)==TEST_CLOSURE # V2 exact identical to admitted V1 geometry scope
 assert len(cur.splitlines())==69
 delta=git(repo,"diff","--name-status",TEST,product,"--",*CLOSURE).decode().splitlines()
 assert all(x.startswith("M\t") for x in delta)
 names={x.split("\t")[1] for x in delta}
 assert RAY_FILES<=names<=RAY_FILES|ASSET_FILES|FIXTURES,delta
 assert git(repo,"diff","--name-status",TEST,product,"--",DOC).decode().splitlines()==["A\t"+DOC]
 files={}
 for n in sorted(names|FIXTURES|{DOC}):
  raw=git(repo,"show",product+":"+n)
  files[n]={"bytes":len(raw),"sha256":H(raw),"blob":git(repo,"rev-parse",product+":"+n).decode().strip()}
 return {"accepted_prior":BASE,"accepted_prior_tree":BASE_TREE,"test_only":TEST,"test_only_tree":TEST_TREE,"actual_old_test_only":OLD_TEST,"actual_old_test_tree":OLD_TEST_TREE,"test_geometry_closure_identical_to_old":True,"product":product,"product_tree":NORMALIZED_TREE,"preformat_product":PRE_FORMAT,"preformat_tree":PRE_FORMAT_TREE,"actual_formatter_original_sha256":FORMAT_ORIGINAL_SHA,"actual_formatter_rows_sha256":FORMAT_ROWS_SHA,"prior_dependency_closure_entries":67,"prior_dependency_closure_sha256":H(before),"test_dependency_closure_entries":69,"test_dependency_closure_sha256":H(test),"current_dependency_closure_entries":len(cur.splitlines()),"current_dependency_closure_sha256":H(cur),"product_and_fixture_files":files,"closure_delta":delta}
def inputs(repo,helper,hd):
 pins=json.loads((hd/"current-pins.json").read_bytes());p=pins["product"]
 assert bind(repo,p)==pins
 assert git(repo,"rev-parse","HEAD","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}","HEAD~3","HEAD~3^{tree}","HEAD~4","HEAD~4^{tree}").decode().splitlines()==[helper,p,pins["product_tree"],PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert git(repo,"show","-s","--format=%P","HEAD").decode().split()==[p]
 assert not git(repo,"status","--porcelain","--untracked-files=no")
 assert git(repo,"ls-tree","-r","HEAD","--",*CLOSURE)==git(repo,"ls-tree","-r",p,"--",*CLOSURE)
 assert git(repo,"show","HEAD:"+DOC)==git(repo,"show",p+":"+DOC)
 delta=git(repo,"diff","--name-status","HEAD^","HEAD").decode().splitlines()
 assert delta and all(len(x.split("\t"))==2 and (x.split("\t")[1]==".github/workflows/ci.yml" or x.split("\t")[1].startswith((".github/workflows/r75-","scripts/r75-","scripts/verify-r75-"))) for x in delta),delta
 assert all(H((hd/n).read_bytes())==sha for n,sha in HELPERS.items())
 return {**pins,"actual_helper":helper,"actual_helper_tree":git(repo,"rev-parse","HEAD^{tree}").decode().strip(),"helper_only_delta":delta}
def manifest(rows,prefix=""):
 key=prefix+"SHA256SUMS";m={}
 for line in rows[key].decode().splitlines():
  x=re.fullmatch(r"([a-f0-9]{64})  \./(.+)",line);assert x
  n=prefix+x[2];assert n not in m;m[n]=x[1]
 assert set(m)=={n for n in rows if n.startswith(prefix) and n!=key}
 assert all(H(rows[n])==v for n,v in m.items())
 return len(m)
def old_actual(hd,e):
 p=hd/"old-original.zip";assert p.stat().st_size==12803 and H(p.read_bytes())==OLD_SHA
 d=e/"old-members";d.mkdir()
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==21
  rows={n:z.read(n) for n in z.namelist()}
  assert manifest(rows)==20 and manifest(rows,"focused/")==12
  lin=json.loads(rows["lineage.json"])
  assert (lin["accepted_main"],lin["accepted_tree"],lin["test_only"],lin["test_only_tree"],lin["actual_helper"],lin["actual_helper_tree"],lin["test_closure_sha256"])==(BASE,BASE_TREE,OLD_TEST,OLD_TEST_TREE,OLD_HELPER,OLD_HELPER_TREE,TEST_CLOSURE)
  assert {n:int(b) for n,b in rows.items() if n.endswith(".exit")}=={"focused.exit":0,"focused/debug-current.exit":101,"focused/release-current.exit":101,"focused/debug-spatial.exit":0,"focused/release-spatial.exit":0,"focused/guard.exit":0,"lineage.exit":0,"versions.exit":0}
  for i in z.infolist():
   n=i.filename;q=pathlib.PurePosixPath(n);assert not q.is_absolute() and ".." not in q.parts and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16)
   dst=d/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(rows[n])
 out=e/"old-guard-replay.json";scope=d/"focused"
 assert H((scope/"guard.json").read_bytes())==OLD_GUARD
 subprocess.run(["python3","-B",str(hd/"verify-r75-wide-ray.py"),"--phase","old","--dir",str(scope),"--out",str(out)],check=True)
 assert out.read_bytes()==(scope/"guard.json").read_bytes()
 return scope
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r"(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)",n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path not in maps:
  old=git(repo,"show",BASE+":"+path).decode().splitlines();new=git(repo,"show",product+":"+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],("unverified prior doc anchor",n)
 prev=maps[path][line]
 if prev!=line:shifts.append({"source":path,"current_line":line,"prior_line":prev})
 return m[1]+m[2]+str(prev)+m[4]
def joined(repo,helper,hd,e):
 identity=inputs(repo,helper,hd);assert json.loads((e/"lineage.json").read_bytes())==identity
 for n in ("lineage","versions","fmt","clippy","focused","full-debug","full-release"):assert (e/(n+".exit")).read_bytes()==b"0\n",n
 v=(e/"versions.log").read_text();assert "rustc 1.101.0 (4fe83d837 2026-12-22)" in v and "cargo 1.101.0 (6b5fa4792 2026-12-16)" in v and "rustfmt 1." in v and "clippy 0.1.101" in v
 old=old_actual(hd,e);new=e/"focused";replay=e/"corrected-guard-replay.json"
 assert (new/"guard.exit").read_bytes()==b"0\n"
 subprocess.run(["python3","-B",str(hd/"verify-r75-wide-ray.py"),"--phase","corrected","--dir",str(new),"--out",str(replay)],check=True)
 assert replay.read_bytes()==(new/"guard.json").read_bytes()
 assert (old/"analytic.json").read_bytes()==(new/"analytic.json").read_bytes() and H((new/"analytic.json").read_bytes())==ANALYTIC
 model=e/"analytic-replay.json"
 subprocess.run(["python3","-B",str(hd/"wide-ray-oracle.py"),"--out",str(model)],check=True)
 assert model.read_bytes()==(new/"analytic.json").read_bytes()
 model_rows=json.loads(model.read_bytes())["cases_by_test"]
 oldg=json.loads((old/"guard.json").read_bytes());newg=json.loads((new/"guard.json").read_bytes())
 inv=runpy.run_path(str(hd/"geometry-inventory.py"))
 prior=inv["prior"](hd/"prior-full-native-original.zip");assert json.loads((hd/"prior-geometry-actual.json").read_bytes())==prior
 profiles={}
 for ph in ("debug","release"):
  raw=(e/f"full-{ph}.log").read_bytes();groups=inv["parse"](raw,focused=True);assert inv["totals"](groups)==(188,0,0,31)
  added={g["source"]:g for g in groups if g["source"] in NEW};assert set(added)==set(NEW)
  for name,wanted in NEW.items():
   g=added[name];assert g["passed"]==len(wanted) and g["ignored"]==0 and set(map(tuple,g["named"]))=={(n,"ok") for n in wanted}
  kept=[];maps={};shifts=[]
  for g in groups:
   if g["source"] in NEW:continue
   q=dict(g)
   if q["source"].startswith("Doc-tests "):q["named"]=sorted([[map_doc(n,repo,identity["product"],maps,shifts),v] for n,v in q["named"]])
   kept.append(q)
  assert inv["totals"](kept)==(178,0,0,29) and inv["canonical"](kept)==PRIOR_CANONICAL
  assert sorted(kept,key=lambda g:g["source"])==prior["profiles"][ph]["groups"]
  op=oldg["profiles"][ph];np=newg["profiles"][ph];old_t=op["target"];new_t=np["target"]
  assert (old_t["actual_exit"],old_t["passed"],old_t["failed"],old_t["markers"],old_t["marker_sha256_sorted_no_terminal_lf"])==(101,3,4,26,OLD_MARKERS)
  assert (new_t["actual_exit"],new_t["passed"],new_t["failed"],new_t["markers"],new_t["marker_sha256_sorted_no_terminal_lf"])==(0,7,0,26,NEW_MARKERS)
  changes=healthy=0
  for name,rows in model_rows.items():
   a=old_t["marker_rows_by_test"][name];b=new_t["marker_rows_by_test"][name]
   assert a==[r["old"] for r in rows] and b==[r["corrected"] for r in rows]
   changes+=sum(x!=y for x,y in zip(a,b));healthy+=sum(x==y for x,y in zip(a,b))
  assert (changes,healthy)==(14,12)
  assert op["retained_spatial"]["named_statuses"]==np["retained_spatial"]["named_statuses"]
  old_spatial=next(g["named"] for g in prior["profiles"][ph]["groups"] if g["source"]=="tests/spatial.rs")
  assert old_spatial==np["retained_spatial"]["named_statuses"]
  profiles[ph]={"full_geometry_tests":188,"failed":0,"ignored":0,"full_geometry_groups":31,"full_named_sha256":inv["canonical"](groups),"full_raw_sha256":H(raw),"retained_tests":178,"retained_groups":29,"retained_named_sha256":PRIOR_CANONICAL,"verified_doc_source_shifts":shifts,"old_actual_failed_tests":4,"old_actual_healthy_tests":3,"corrected_actual_tests":7,"marker_rows":26,"exact_changed_rows":14,"exact_unchanged_rows":12,"old_marker_sha256":OLD_MARKERS,"corrected_marker_sha256":NEW_MARKERS,"retained_spatial_names":old_spatial,"prior_spatial_actual_tests":11}
 assert profiles["debug"]["full_named_sha256"]==profiles["release"]["full_named_sha256"]
 return {"classification":"R75_actual_corrected_object_space_wide_ray_and_geometry_PASS","source":identity,"prior_actual":{"artifact":prior["artifact"],"sha256":PRIOR_SHA,"geometry_named_sha256":PRIOR_CANONICAL},"old_actual":{"artifact":17941654701,"sha256":OLD_SHA,"guard_sha256":OLD_GUARD,"guard_replayed_byte_identical":True},"actual_current_guard_sha256":H((new/"guard.json").read_bytes()),"analytic_sha256":ANALYTIC,"profiles":profiles,"strict":{n:{"exit":0,"raw_sha256":H((e/(n+".log")).read_bytes())} for n in ("fmt","clippy")},"scope":"Actual old/new object-space ray parameter ranking and point, full geometry including separate PLY target; no world/deformed/GPU/scene/solver/performance claim."}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--phase",choices=("bind","inputs","joined"),required=True);p.add_argument("--repo",type=pathlib.Path,required=True);p.add_argument("--product");p.add_argument("--helper");p.add_argument("--helper-dir",type=pathlib.Path);p.add_argument("--evidence",type=pathlib.Path);p.add_argument("--out",type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=="bind":
  assert a.product and not a.helper and not a.helper_dir and not a.evidence;result=bind(a.repo,a.product)
 else:
  assert a.helper and a.helper_dir and a.evidence and not a.product
  result=inputs(a.repo,a.helper,a.helper_dir) if a.phase=="inputs" else joined(a.repo,a.helper,a.helper_dir,a.evidence)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
