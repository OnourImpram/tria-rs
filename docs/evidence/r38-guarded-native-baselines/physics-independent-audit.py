#!/usr/bin/env python3
# Reproduce exact R38 native physics guarded-red evidence offline.
# The original raw archives are retained beside this script; no compiler, network or product writes.
import argparse
from pathlib import Path
assert __debug__, 'run without Python optimization'
here=Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
parser=argparse.ArgumentParser(description='Verify original R38 physics baseline ZIPs and replay the independent guard')
parser.add_argument('--debug',type=Path,default=here/'r38-physics-debug-baseline.zip')
parser.add_argument('--release',type=Path,default=here/'r38-physics-release-baseline.zip')
args=parser.parse_args()
PINS=[["crates/tria-physics/tests/r38_distance_joint_zero_gap.rs","41b0dd23e5417dc3bc7a86ea6f3814de3ba2e25c","8bc5d981b8c9eca443f450109d143d249cdf88d953aec0fdbdb2505e876ff7b3"],["crates/tria-wgpu/tests/r38_static_small_tangent.rs","c668b053556bffda7c98d8e4752972379648a363","e38db834366e6994fac7bec56854c2d3ef5ca0b41d1260ff8dfb2ecb9817eade"],["crates/tria/tests/r38_gltf_default_material.rs","04c04d3496c33f463c4d29a724af684160cb2867","508fc152e6ecbd838888846e6862d87b0391df6eaf3b673bad2767ae042f9c22"],["docs/R38_WEBGPU_REENTRANT_LOSS_RESIZE.md","6c145ac4f585603c4262e90397dd6c76478637cc","6649fa86cfdeb164d11ca370777c1a8961e201d853e89cf6995c1a8d5ceb0251"],["packages/tria-web/test/r38-default-material-raw.test.mjs","50824e504116176e40671d3db644707b0a57d472","144080a0dd006be0a700474c4bfd0e9f126e31e01eb5f2463c3062789c2ebf0d"],["packages/tria-web/test/r38-legacy-texture-owner.test.mjs","9710d68872b43877c567a8880acd5509593116f3","b30a1fc881d42d24dde0314e9e68aaebbb3c3d04e28a7cc2d273f6098f77bb2d"],["scripts/verify-r38-legacy-texture-owner.py","2118742ede3787869a58e8dadc4f1a8a889a756b","e143ca79980576ab0ba915ac108fad5f5d22aee359737fa6128677bcc96665ca"],["scripts/verify-r38-shared-relocation-receipt.py","6d8d96b6a5030435a1b86868d6467e762daa2856","52c6884120305140086f84991dc09ca00f8faf69e989ea11c25da0a948a98402"],["scripts/verify-webgpu-reentrant-loss-resize-receipt.py","bbbd4d040b126d5f4243ca0c17ce62938fa81618","09881ad474b525eecb1c541452a7b5ce1c48ec50a830f0977d0c1c69a25e7a3a"],["scripts/verify-webgpu-reentrant-loss-resize.cjs","5fd1c1a19e2482c7be81d46c407d725e4e40dd47","ee3a8bb3ba617d79af9fc36f9db16d15cb37ef28ea6f9aca8e8455d07a77bd5f"]]
PRIOR_ANCHORS=[{"path":"crates/tria-physics/src/lib.rs","blob":"cbc3ae6d46394a6eee1b5c42c5a52bef018d440e"},{"path":"crates/tria-physics/src/joint.rs","blob":"77d9ad73b1428b1e3eb0a2535e562b6c276f44de"},{"path":"crates/tria-physics/src/collision.rs","blob":"ef0889c755b1710a841d89fd6cc95eba7bf3cf6a"},{"path":"crates/tria-physics/tests/joints.rs","blob":"c7578b99530fb4e066b1b97fdebca2280d41636b"},{"path":"crates/tria-physics/tests/r8_joint_audit.rs","blob":"582ec1183cd1b9df09fc2b51cc2187d2d079baae"},{"path":"crates/tria-physics/tests/r35_frozen_kinematic_motion.rs","blob":"f7a7f715cfc77003434bb7e83890ba457df47816"},{"path":"crates/tria-physics/tests/r9_sleep_audit.rs","blob":"e2b13c9d526e8d80cbd1e485e1f9d16c15aa14b6"},{"path":"crates/tria-physics/Cargo.toml","blob":"847dcec684be4b92c617ceddc87540cd6d341e6e"},{"path":"crates/tria-math/src/vec3.rs","blob":"c9e994eef65960fed8693dc65abbaa4686e2ab23"},{"path":"crates/tria-math/src/quat.rs","blob":"5808ed0ab3868f699e2be589c34fb3bab7a68ae4"},{"path":"crates/tria-math/src/mat3.rs","blob":"2d2a04d8f25191445bbbb423fdd8b3fc490104bd"},{"path":"crates/tria-physics/src/precision.rs","blob":"700eb8fff176dbf03730e5c7a39879dfee89d218"}]
# R38 guarded positive-distance joint exact-zero-gap classifier.
# Pure stdlib independent represented-coordinate and mass-share oracle.
import json
import math
import re
import struct

R38_TEST = "distance_joint_positive_length_recovers_coincident_distinct_centers"
R38_CASES = ("collapsed_direct", "collapsed_reset", "positive_gap", "crossed_gap",
             "tiny_crossed_gap", "ambiguous_centers", "fixed_pair")
R38_CANDIDATES = ("collapsed_direct", "collapsed_reset")
R38_MODES = ("fixed_a", "equal", "unequal", "both_fixed")
R38_PLACEMENTS = ("origin_x", "translated_neg_y")
R38_BOOL = ("false", "true")
R38_ORDER = [(case, mode, placement, reverse, swapped)
             for case in R38_CASES for mode in R38_MODES
             if (case=="fixed_pair") == (mode=="both_fixed")
             for placement in R38_PLACEMENTS for reverse in R38_BOOL for swapped in R38_BOOL]
R38_FAULTS = ["/".join(row) for row in R38_ORDER if row[0] in R38_CANDIDATES]
R38_KEYS = (
    "case mass placement reverse swapped observed steps admitted rejected_invalid unrelated "
    "contacts triggers target_length inverse direction local initial_positions initial_anchors "
    "target_positions first_positions first_anchors final_positions final_anchors final_gap "
    "gap_length velocity omega"
).split()
_R38_NUM = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_R38_ZERO = [0.0,0.0,0.0]
_R38_LENGTH = 0.75
_R38_TINY = 3.0/1_048_576.0

def _r38_f(x):
    v = struct.unpack("<f", struct.pack("<f",x))[0]
    assert math.isfinite(v), "nonfinite represented value"
    return v

def _r38_scalar(raw,narrow=True):
    assert _R38_NUM.fullmatch(raw), "malformed scalar"
    v=float(raw)
    assert math.isfinite(v), "nonfinite scalar"
    return _r38_f(v) if narrow else v

def _r38_number(value,narrow=True):
    assert type(value) in (float,int) and math.isfinite(value), "nonfinite array value"
    return _r38_f(float(value)) if narrow else float(value)

def _r38_array(raw,count,narrow=True):
    a=json.loads(raw)
    assert isinstance(a,list) and len(a)==count, "wrong array shape"
    return [_r38_number(v,narrow) for v in a]

def _r38_pair(raw):
    a=json.loads(raw)
    assert isinstance(a,list) and len(a)==2 and all(isinstance(row,list) and len(row)==3 for row in a), "wrong position/anchor pair shape"
    return [[_r38_number(v) for v in row] for row in a]

def _r38_add(a,b):
    return [_r38_f(x+y) for x,y in zip(a,b)]

def _r38_sub(a,b):
    return [_r38_f(x-y) for x,y in zip(a,b)]

def _r38_mul(a,v):
    return [_r38_f(x*v) for x in a]

def _r38_gap(anchors):
    return _r38_sub(anchors[1],anchors[0])

def _r38_anchors(positions,local):
    return [_r38_add(p,a) for p,a in zip(positions,local)]

def _r38_moment(positions,masses):
    if min(masses)==0.0:
        return None
    return [masses[0]*positions[0][i]+masses[1]*positions[1][i] for i in range(3)]

def _r38_model(order):
    case,mode,placement,_,_=order
    masses={"fixed_a":[0.0,1.0],"equal":[1.0,1.0],
            "unequal":[1.0,2.0],"both_fixed":[0.0,0.0]}[mode]
    inverse=[1.0/m if m>0 else 0.0 for m in masses]
    origin,direction=([0.0,0.0,0.0],[1.0,0.0,0.0]) if placement=="origin_x" else ([3.0,-2.0,1.0],[0.0,-1.0,0.0])
    initial_signed_gap={"positive_gap":0.375,"crossed_gap":-0.375,
                        "tiny_crossed_gap":-_R38_TINY}.get(case,0.0)
    ambiguous=case=="ambiguous_centers"
    unchanged_boundary=case in ("ambiguous_centers","fixed_pair")
    initial=[origin,origin] if ambiguous else [
        _r38_sub(origin,_r38_mul(direction,0.5)),
        _r38_add(origin,_r38_mul(direction,_r38_f(0.5+initial_signed_gap)))]
    local=[_R38_ZERO,_R38_ZERO] if ambiguous else [_r38_mul(direction,0.5),_r38_mul(direction,-0.5)]
    initial_anchors=_r38_anchors(initial,local)
    assert initial_anchors==[origin,_r38_add(origin,_r38_mul(direction,initial_signed_gap))]
    assert _r38_gap(initial_anchors)==_r38_mul(direction,initial_signed_gap)
    center_sep=_r38_sub(initial[1],initial[0])
    if ambiguous:
        assert center_sep==_R38_ZERO and local==[_R38_ZERO,_R38_ZERO]
    else:
        assert sum(x*y for x,y in zip(center_sep,direction))>0.5
    if case=="tiny_crossed_gap":
        assert math.hypot(*_r38_gap(initial_anchors))==_R38_TINY and 0<_R38_TINY<1e-5
    signed_target=-_R38_LENGTH if initial_signed_gap<0 else _R38_LENGTH
    if unchanged_boundary:
        target=initial
        signed_target=0.0
    else:
        assert sum(inverse)>0.0
        delta=signed_target-initial_signed_gap
        target=[]
        for i in range(2):
            share=(1.0 if i else -1.0)*delta*inverse[i]/sum(inverse)
            exact=[x+share*d for x,d in zip(initial[i],direction)]
            rounded=[_r38_f(v) for v in exact]
            assert rounded==exact, "independent binary target must be representable"
            target.append(rounded)
    target_anchors=_r38_anchors(target,local)
    target_gap=_r38_gap(target_anchors)
    assert target_gap==_r38_mul(direction,signed_target)
    assert _r38_moment(initial,masses)==_r38_moment(target,masses)
    return {"masses":masses,"inverse":inverse,"direction":direction,"local":local,
            "initial":initial,"initial_anchors":initial_anchors,"target":target,
            "target_anchors":target_anchors,"target_gap":target_gap,
            "unchanged_boundary":unchanged_boundary,"initial_signed_gap":initial_signed_gap}

def _r38_row(line,order):
    parts=re.split(r" (?=[a-z_][a-z0-9_]*=)",line)
    vals=dict(part.split("=",1) for part in parts)
    assert len(parts)==len(R38_KEYS) and list(vals)==R38_KEYS, "row schema or duplicate field"
    assert tuple(vals[k] for k in ("case","mass","placement","reverse","swapped"))==order, "case order or identity"
    case,mode,placement,_,_=order
    assert vals["steps"]=="64", "incomplete repeated-step control"
    assert all(vals[k]=="true" for k in ("admitted","rejected_invalid","unrelated")), "admission/transaction/unrelated state guard"
    assert vals["contacts"]=="0" and vals["triggers"]=="0", "held pair or unrelated contact"
    assert _r38_scalar(vals["target_length"])==_R38_LENGTH
    m=_r38_model(order)
    assert _r38_array(vals["inverse"],2,False)==m["inverse"], "independent mass ratio"
    assert _r38_array(vals["direction"],3)==m["direction"], "represented fixture direction"
    assert _r38_pair(vals["local"])==m["local"], "local anchors"
    assert _r38_pair(vals["initial_positions"])==m["initial"], "represented initial centers"
    assert _r38_pair(vals["initial_anchors"])==m["initial_anchors"], "represented initial anchors"
    assert _r38_pair(vals["target_positions"])==m["target"], "independent expected position"
    first=_r38_pair(vals["first_positions"])
    first_anchors=_r38_pair(vals["first_anchors"])
    final=_r38_pair(vals["final_positions"])
    final_anchors=_r38_pair(vals["final_anchors"])
    assert first==final and first_anchors==final_anchors, "64-step state stability"
    assert first_anchors==_r38_anchors(first,m["local"]), "independent actual anchor construction"
    assert _r38_pair(vals["velocity"])==[_R38_ZERO,_R38_ZERO], "position-only response injected linear motion"
    assert _r38_pair(vals["omega"])==[_R38_ZERO,_R38_ZERO], "collinear arms injected angular motion"
    actual_gap=_r38_gap(final_anchors)
    assert _r38_array(vals["final_gap"],3)==actual_gap
    assert _r38_scalar(vals["gap_length"])==_r38_f(math.hypot(*actual_gap)), "independent final length"
    fault=False
    if case in R38_CANDIDATES:
        assert m["initial"]!=m["target"] and m["initial_anchors"][0]==m["initial_anchors"][1]
        collapsed=first==m["initial"] and actual_gap==_R38_ZERO
        restored=first==m["target"] and actual_gap==m["target_gap"]
        assert collapsed!=restored, "exact candidate classification"
        assert vals["observed"]==("collapsed" if collapsed else "restored")
        fault=collapsed
    else:
        assert vals["observed"]=="control"
        assert first==m["target"] and actual_gap==m["target_gap"], "nonzero/ambiguous/fixed control"
    assert _r38_moment(final,m["masses"])==_r38_moment(m["initial"],m["masses"]), "center of mass moment"
    for i in range(2):
        if m["masses"][i]==0.0:
            assert final[i]==m["initial"][i], "fixed pose changed"
    return vals,fault

def classify_r38_physics(log,rc):
    rows=[]
    faults=[]
    try:
        actual=[line[line.index("R38_DISTANCE ")+len("R38_DISTANCE "):].strip()
                for line in log.splitlines() if "R38_DISTANCE " in line]
        assert len(actual)==152, "incomplete/extra guarded row inventory"
        for line,order in zip(actual,R38_ORDER):
            row,fault=_r38_row(line,order)
            rows.append(row)
            if fault:
                faults.append("/".join(order))
        markers=[]
        for line in log.splitlines():
            if "R38_DISTANCE_COMPLETE" in line:
                part=line[line.index("R38_DISTANCE_COMPLETE"):].strip()
                parsed=re.fullmatch(r"R38_DISTANCE_COMPLETE rows=152 controls=104 candidates=48 faults=(\[[^\]\r\n]*\])",part)
                assert parsed, "malformed completion marker"
                markers.append(json.loads(parsed.group(1)))
        assert markers==[faults], "completion fault inventory disagreement"
        red_result="test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out;"
        green_result="test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"
        assert log.count("test result: ")==1, "wrong harness count"
        if faults==R38_FAULTS:
            panic="R38 guarded positive-distance joint remains collapsed with distinct centers: "+json.dumps(R38_FAULTS)
            assert rc==101 and log.count(panic)==1 and log.count("panicked at ")==1
            assert log.count(red_result)==1 and re.search(r"thread '"+R38_TEST+r"'[^\r\n]* panicked at ",log)
            verdict="confirmed_guarded_red"
        elif not faults:
            assert rc==0 and log.count(green_result)==1
            assert "panicked at " not in log and "R38 guarded positive-distance joint remains collapsed with distinct centers:" not in log
            verdict="no_gap"
        else:
            raise AssertionError("partial/mixed candidate outcomes")
        return {"verdict":verdict,"rc":rc,"rows":rows,"faults":faults,"controls":104,"candidates":48}
    except (AssertionError,ValueError,OverflowError,IndexError,KeyError,struct.error,TypeError) as exc:
        return {"verdict":"inconclusive_guard_or_compile","rc":rc,"rows":rows,"faults":faults,
                "reason":str(exc) or type(exc).__name__}

import zipfile,hashlib,stat
sha=lambda b:hashlib.sha256(b).hexdigest()
source_text='e41773bb494dd4d2e8c4f283062f294362bf85c7\n040421301b461bb7a85ac865c2c3d67634c5f6c4\n58eaa7fb9463174b0f5016a80c0ca83383078588\n53d497e44c8118fd09dfbd5014df9d9d7f082819\nad9391c249681ae1e474d73f525ccce0743fa429\n'
names={'SHA256SUMS','helper-paths.txt','physics-classification.json','physics-guard.py','physics.exit','physics.log','profile.txt','scope.txt','source-fixtures.git-tree.txt','source-fixtures.sha256','source-paths.txt','source.txt','toolchain.txt'}
expected=[('debug',14201,'e9f21b40c164e64fb31aaaf1743300d58d2aaa8c04fb4fc636b9e32084e697d9'),('release',14192,'e0f2dc4f1f2850792157ce6d31d503cf1f0e7bebc1d770d108b9ab6fb203fda7')]
reports=[]; row_sets=[]; classifications=[]
for profile,size,digest in expected:
    path=args.debug if profile=='debug' else args.release
    data=open(path,'rb').read()
    assert len(data)==size and sha(data)==digest
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and len(z.namelist())==len(names) and set(z.namelist())==names
        assert all(not f.is_dir() and ((f.external_attr>>16)&0o170000) in (0,stat.S_IFREG) for f in z.infolist())
        files={n:z.read(n) for n in names}
    manifest={}
    for l in files['SHA256SUMS'].decode().splitlines():
        h,n=l.split('  ./',1); assert n not in manifest and n in names and sha(files[n])==h; manifest[n]=h
    assert set(manifest)==names-{'SHA256SUMS'}
    assert files['source.txt'].decode()==source_text
    assert files['profile.txt'].decode()==profile+'\n'
    assert files['physics.exit']==b'101\n'
    assert files['helper-paths.txt']==b'.github/workflows/ci.yml\n.github/workflows/r38-guarded-native-baselines.yml\n'
    assert files['source-fixtures.git-tree.txt'].decode()==''.join('100644 blob '+b+'\t'+p+'\n' for p,b,h in PINS)
    assert files['source-fixtures.sha256'].decode()==''.join(h+'  '+p+'\n' for p,b,h in PINS)
    assert files['source-paths.txt'].decode()==''.join(p+'\n' for p,b,h in PINS)
    guard=files['physics-guard.py']
    assert sha(guard)=='b1db0c3999e9fabcbbeb5b94f50b13a48ba78604da5ef1bf19de73d99a2685cc'
    scope={}; exec(compile(guard,'embedded-physics-guard.py','exec'),scope)
    log=files['physics.log'].decode(); rc=int(files['physics.exit'])
    independent=classify_r38_physics(log,rc)
    embedded=scope['classify_r38_physics'](log,rc)
    actual=json.loads(files['physics-classification.json'])
    assert independent==embedded==actual and actual['verdict']=='confirmed_guarded_red'
    assert len(actual['rows'])==152 and actual['controls']==104 and actual['candidates']==48 and actual['faults']==R38_FAULTS
    rendered=(json.dumps(independent,indent=2)+'\n').encode()
    assert rendered==files['physics-classification.json']
    rows=[l for l in log.splitlines() if l.startswith('R38_DISTANCE case=')]
    assert len(rows)==152
    row_sets.append(rows);classifications.append(rendered)
    reports.append({'profile':profile,'archive_size':size,'archive_sha256':digest,'members':len(names),'manifest_members':len(manifest),'manifest_sha256':sha(files['SHA256SUMS']),'classification_sha256':sha(rendered),'log_sha256':sha(files['physics.log']),'guard_sha256':sha(guard),'row_sha256':sha(('\n'.join(rows)+'\n').encode()),'source_pins':len(PINS),'rc':rc,'rows':len(rows),'controls':actual['controls'],'faults':len(actual['faults']),'verdict':actual['verdict']})
assert row_sets[0]==row_sets[1] and classifications[0]==classifications[1]
rows=json.loads(classifications[0])['rows']
controls=[r for r in rows if r['observed']=='control']
stable=[{k:v for k,v in r.items() if r['case'] not in R38_CANDIDATES or k not in ('observed','first_positions','first_anchors','final_positions','final_anchors','final_gap','gap_length')} for r in rows]
digest=lambda x:sha((json.dumps(x,indent=2)+'\n').encode())
print(json.dumps({'source':'58eaa7fb9463174b0f5016a80c0ca83383078588','source_tree':'53d497e44c8118fd09dfbd5014df9d9d7f082819','helper':'e41773bb494dd4d2e8c4f283062f294362bf85c7','helper_tree':'040421301b461bb7a85ac865c2c3d67634c5f6c4','run':51689153188,'jobs':{'debug':159783043314,'release':159783043233},'artifacts':{'debug':17810526838,'release':17809588430},'common_fixture_source_pins':PINS,'prior_physics_source_anchors':PRIOR_ANCHORS,'reports':reports,'rows_identical_both_profiles':True,'classification_identical_both_profiles':True,'control_sha256':digest(controls),'stable_input_and_compatibility_sha256':digest(stable),'measurements':[
 {k:r[k] for k in ['case','mass','placement','initial_positions','target_positions','final_positions','final_gap','gap_length','velocity','omega']}
 for r in rows if r['placement']=='origin_x' and r['reverse']=='false' and r['swapped']=='false' and r['case']=='collapsed_direct'
]},indent=2))
