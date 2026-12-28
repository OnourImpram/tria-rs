#!/usr/bin/env python3
# Pure actual old-proof classifier. No Rust/Node runtime invoked here.
import ast,hashlib,json,pathlib,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE="e5ab42d05b891e39f356ba754d6b190f7b034cad"
CANONICAL="aa6745582393a57601a5a215efc0b27f58df373a"
TREE="81a3644cbd13ceb0e0b00961fcdef7059f8646f3"
CASES=json.loads((HERE/"cases.json").read_bytes())["cases"]
EXPECTED=json.loads((HERE/"expected.json").read_bytes())["rows"]
NAMES=[x["name"] for x in CASES]
assert NAMES==[x["name"] for x in EXPECTED] and len(NAMES)==18
RED=["r88_"+x for x in NAMES[:6]]
HEALTHY={"r88_retained_ordinary_and_signed_zero_values":NAMES[9:13],"r88_retained_true_zero_unresolved_and_invalid_denials":[NAMES[i] for i in [6,7,8,13,14,15,16,17]]}
GROUPS={"numerics":[
"normalizes_large_tiny_and_subnormal_inputs","quaternion_basis_recovers_arbitrary_half_turns_and_rejects_reflections","slerp_obeys_shortest_arc_and_antipodal_equivalence","inverse_roundtrips_affine_and_projective_matrices","inverse_transpose_preserves_orthogonality_after_nonuniform_scale","projection_rejects_degenerate_or_unrepresentable_values","inverse_rejects_dependent_axes_without_rejecting_disparate_scales"],
"mat4":["mat4::tests::"+n for n in ["asymmetric_frustum_slice_corners_project_to_both_ndc_axes","translation_transforms_point","multiplication_composes_translation_and_scale","perspective_maps_near_and_far_to_webgpu_depth_range","look_at_maps_target_to_negative_view_z","rejects_non_finite_transformed_positions","rejects_degenerate_projection_parameters"]],
"aabb":["aabb::tests::intersection_and_union","aabb::tests::rejects_inverted_bounds"]}
BY_NAME={v["name"]:(v,e) for v,e in zip(CASES,EXPECTED)}
ROW=re.compile(r"R88_HOMOGENEOUS ([a-z0-9_]+) matrix=(\[[0-9, ]+\]) point=(\[[0-9, ]+\]) raw=(\[[0-9, ]+\]) hit=(None|Some\(\[[0-9, ]+\]\)) bound=(None|Some\(\[\[[0-9, ]+\], \[[0-9, ]+\]\]\)) affine=(true|false)(?=\r?$)",re.M)
SUMMARY=re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\r\n]+$",re.M)
def sha(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def words(v,n):
 assert isinstance(v,list) and len(v)==n and all(type(x)==int and 0<=x<=0xffffffff for x in v)
 return [f"{x:08x}" for x in v]
def opt(x):return None if x=="None" else ast.literal_eval(x[5:-1])
def norm_nan(word):
 x=int(word,16)
 return "7fc00000" if x&0x7f800000==0x7f800000 and x&0x007fffff else word
def actual_rows(txt,wanted):
 hits=list(ROW.finditer(txt))
 assert len(hits)==txt.count("R88_HOMOGENEOUS ")==len(wanted) and [m[1] for m in hits]==wanted
 result=[]
 for m in hits:
  n=m[1];c,e=BY_NAME[n];mat,p,raw=[words(ast.literal_eval(m[i]),width) for i,width in [(2,16),(3,3),(4,4)]]
  h,b=opt(m[5]),opt(m[6])
  got=None if h is None else words(h,3)
  bound=None if b is None else [words(v,3) for v in b]
  assert b is None or len(b)==2
  assert mat==c["matrix"] and p==c["point"] and [norm_nan(w) for w in raw]==e["rawWords"] and got==e["expectedOld"] and (m[7]=="true")==e["affine"],n
  assert bound==(None if e["oldBounds"] is None else [e["oldBounds"],e["oldBounds"]]),n
  result.append(dict(name=n,matrix=mat,point=p,actualRawWords=raw,actualHit=got,actualBound=bound,affine=m[7]=="true"))
 return result
def number(p):return int(p.read_text().strip())
def log(root,name,rc):
 p=root/(name+".log");b=p.read_bytes()
 assert number(root/(name+".exit"))==rc and number(root/(name+".tee.exit"))==0,(name,"exit")
 t=b.decode("utf-8").replace("\r\n","\n")
 assert not re.search(r"^error\[E\d+\]:|^error: could not compile|^error: failed to (?:download|resolve)",t,re.M),(name,"compile/bootstrap")
 return t,sha(b)
def summary(t,kind,p,f,filtered=None):
 m=SUMMARY.findall(t)
 assert len(m)==1,m
 k,a,b,i,me,fi=m[0]
 assert (k,int(a),int(b),int(i),int(me))==(kind,p,f,0,0),m
 if filtered is not None:assert int(fi)==filtered,m
 return dict(status=k,passed=int(a),failed=int(b),ignored=int(i),measured=int(me),filtered=int(fi))
def main(root):
 root=Path(root)
 src=json.loads((root/"source.log").read_bytes())
 assert number(root/"source.exit")==number(root/"source.tee.exit")==0
 assert src["base"]==BASE and src["canonical"]==CANONICAL and src["canonicalTree"]==TREE and len(src["focusedFiles"])==92
 assert number(root/"oracle.exit")==number(root/"oracle.tee.exit")==0 and (root/"oracle.log").read_bytes()==(HERE/"expected.json").read_bytes()
 assert number(root/"versions.exit")==number(root/"versions.tee.exit")==0
 v=(root/"versions.log").read_text()
 assert "rustc 1.101.0 " in v and "cargo 1.101.0 " in v and "rustfmt " in v and "clippy " in v and "v24." in v
 proof={}
 for profile in ["debug","release"]:
  rows=[];tests={};kept={}
  for name in RED+list(HEALTHY):
   red=name in RED;wanted=[name.removeprefix("r88_")] if red else HEALTHY[name]
   t,h=log(root,profile+"-"+name,101 if red else 0)
   assert len(re.findall(r"^running 1 test$",t,re.M))==1
   assert len(re.findall(r"^test "+re.escape(name)+r" \.\.\.",t,re.M))==1,(name,"actual named test")
   s=summary(t,"FAILED" if red else "ok",0 if red else 1,1 if red else 0,7)
   if red:
    case=wanted[0]
    assert len(re.findall(r"thread '"+re.escape(name)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r88_homogeneous_point\.rs:\d+:\d+:",t))==1
    assert t.count("assertion `left == right` failed: R88_HOMOGENEOUS_REQUIRED "+case)==1 and re.search(r"^    "+re.escape(name)+r"$",t,re.M)
    assert len(re.findall(r"panicked at ",t))==1 and "R88_HOMOGENEOUS_BOUND_REQUIRED" not in t
   else:
    assert "panicked at " not in t and "R88_HOMOGENEOUS_REQUIRED" not in t
   rows.extend(actual_rows(t,wanted));tests[name]=dict(log=h,exit=101 if red else 0,summary=s)
  assert len(rows)==len({r["name"] for r in rows})==18 and {r["name"] for r in rows}==set(NAMES)
  assert sum(r["actualHit"] is not None for r in rows)==4
  for group,names in GROUPS.items():
   t,h=log(root,profile+"-"+group,0)
   actual=re.findall(r"^test ([^\s]+) \.\.\. ok$",t,re.M)
   assert sorted(actual)==sorted(names) and len(actual)==len(names) and "panicked at " not in t
   kept[group]=dict(log=h,actualNames=actual,summary=summary(t,"ok",len(names),0))
  proof[profile]=dict(actualRows=rows,namedTests=tests,retained=kept,oldActualRuntimeRed=6,healthy=2,retainedCount=16)
 # Across profiles only raw NaN payload/sign may differ; retain both full rows.
 def canonical(r):return {**r,"actualRawWords":[norm_nan(w) for w in r["actualRawWords"]]}
 assert [canonical(r) for r in proof["debug"]["actualRows"]]==[canonical(r) for r in proof["release"]["actualRows"]]
 assert number(root/"official.exit")==0 and (root/"official.stderr").read_bytes()==b""
 observed=[json.loads(l) for l in (root/"official.stdout").read_text().splitlines()]
 want=["retained_ordinary_identity","retained_ordinary_affine","retained_negative_w_signed_zero"]
 assert [r["name"] for r in observed]==want
 for r in observed:
  c,e=BY_NAME[r["name"]]
  assert r==dict(scope="ordinary public Matrix4/Vector3 homogeneous apply",revision="188",name=r["name"],matrix=[int(x,16) for x in c["matrix"]],point=[int(x,16) for x in c["point"]],result=[int(x,16) for x in e["expectedOld"]]),r
 ref=json.loads((root/"official-source.json").read_bytes())
 assert ref["tar"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9") and ref["version"]=="0.188.0"
 print(json.dumps(dict(classification="actual_old_named_runtime_red_and_retained_profiles_verified",source=src,profiles=proof,official=observed,officialSource=ref,officialScope="ordinary only; no extreme or invalid Option equivalence",actualNativeRuntime=True,oracleRuntime=False),sort_keys=True,indent=2))
if __name__=="__main__":main(sys.argv[1])
