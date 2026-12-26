#!/usr/bin/env python3
"""R69 corrected independent CPU opacity mask whole-image/depth and actual old map proof."""
import argparse,hashlib,json,pathlib,re,struct
H=lambda b:hashlib.sha256(b).hexdigest()
OLD_MAP="d559214468431c97878082378c0cc26d514f1635bd841070507d563e35d35460"
OLD_RAW_MAP="4637ab3da4aa7aa527b3a754f40333401aa3cf41885bb7fcbab9a9dc043c41f0"
OLD_MARKERS="5ccdad3090cfc28b2c2e87550716324ebe7fff1c45e89200e6cc65e7f81a659c"
LEGACY="r69_legacy_base_alpha_full_images"
DESIRED="r69_opacity_masks_full_images_and_empty_binding"
REJECT="r69_opacity_mask_admission_is_atomic"
UNIT="frame::tests::r69_opacity_green_constant_and_varying_level_zero"
CASES=[
 ("green-decoy-binary",3,2),("green-127-128",3,2),("repeat-shift",3,1),
 ("retained-source-uv0",3,1),("bilinear-crossing",3,2),("base-vertex-factor-intersection",1,0),
 ("inclusive-cutoff",3,2),("cutoff-zero",3,3),("white-green-noop",3,3),("base-alpha-retained",2,2)]
REJECTIONS=("ordinal","duplicate","missing-chart","srgb","compressed","cast","selected","no-cutoff","authored-blend","nonfinite-transform","finite-overflow-transform")
def need(x,m):
    if not x:raise AssertionError(m)
def statrow(b):return {"bytes":len(b),"sha256":H(b)}
def canon(x):return H(json.dumps(x,sort_keys=True,separators=(",",":")).encode())
def digest(lines):return H("\n".join(sorted(lines)).encode())
def literal(mask):
    rgba=bytearray();depth=bytearray()
    for y in range(64):
        for x in range(64):
            half=1 if 16<=x<32 else 2 if 32<=x<48 else 0
            near=(16<=y<48) and bool(mask&half)
            rgba.extend((255,0,0,255) if near else (0,0,255,255))
            depth.extend(struct.pack("<I",0x3e800000 if near else 0x3f400000))
    return bytes(rgba),bytes(depth)
def model():
    old={};new={};lm=[];dm=[];rm=[];changed=0
    for name,prior,wanted in CASES:
        past=literal(prior);future=literal(wanted)
        diff=(prior^wanted).bit_count()*512
        for workers in (1,4):
            k=f"cpu{workers}--{name}"
            for arm in ("actual","reference"):
                old[k+"--"+arm+".rgba"]=past[0];old[k+"--"+arm+".depth"]=past[1]
                new[k+"--"+arm+".rgba"]=future[0];new[k+"--"+arm+".depth"]=future[1]
            new[k+"--empty.rgba"]=past[0];new[k+"--empty.depth"]=past[1]
            lm.append(f"R69_OPACITY_LEGACY mode=cpu{workers} case={name} old_red={prior.bit_count()*512} requested_mask_red={wanted.bit_count()*512} hypothetical_changed_pixels={diff} legacy_rgba_depth=exact")
            dm.append(f"R69_OPACITY_CULLED mode=cpu{workers} case={name} old_red={prior.bit_count()*512} masked_red={wanted.bit_count()*512} changed_pixels={diff} rgba_depth=exact empty_legacy=exact geometry_pick=exact")
            changed+=diff
    lm.append(f"R69_OPACITY_LEGACY_SUMMARY rows=20 requested_pixels={changed} missing_binding_only=true")
    dm.append(f"R69_OPACITY_CULLED_SUMMARY rows=20 changed_pixels={changed}")
    rm=[f"R69_OPACITY_REJECT case={n} atomic_rgba_depth=exact" for n in REJECTIONS]+["R69_OPACITY_REJECT_SUMMARY cases=11 atomic=true"]
    need(len(old)==80 and len(new)==120 and changed==7168,"exact analytic old and desired inventory")
    need(digest(lm)==OLD_MARKERS,"exact frozen legacy markers")
    need(canon({n:statrow(b) for n,b in sorted(old.items())})==OLD_RAW_MAP,"exact actual old literal map")
    return old,new,lm,dm,rm
def markers(text,selectors):
    found=[];headers=[]
    prefix="(?:"+"|".join(re.escape(x) for x in selectors)+")"
    for line in text.splitlines():
        if "R69_OPACITY_" in line:
            m=re.fullmatch(r"(?:test ("+prefix+r") \.\.\. )?(R69_OPACITY_.+)",line)
            need(m is not None,"exact libtest marker framing")
            if m[1] is not None:headers.append(m[1])
            found.append(m[2])
        else:
            m=re.fullmatch(r"test ("+prefix+r") \.\.\. ok",line)
            if m is not None:headers.append(m[1])
    need(sorted(headers)==sorted(selectors),"exact selected test names")
    return found,headers
def terminal(text,target,count,unit=False):
    ref=r"unittests src/lib\.rs" if unit else r"tests/"+re.escape(target)+r"\.rs"
    need(len(re.findall(r"(?m)^\s*Running "+ref+r" \([^\n]+\)\s*$",text))==1,"exact running target "+target)
    need(len(re.findall(r"(?m)^running "+str(count)+r" tests?\s*$",text))==1,"exact test count "+target)
    filtered=r"\d+" if unit else "0"
    need(len(re.findall(r"(?m)^test result: ok\. "+str(count)+r" passed; 0 failed; 0 ignored; 0 measured; "+filtered+r" filtered out; finished in [^\n]+$",text))==1,"exact all green summary "+target)
    need("panicked at" not in text and not re.search(r"(?m)^error",text),"no unrelated runtime/compiler error "+target)
def readraw(root,expected):
    paths={p.name:p for p in root.iterdir()}
    need(set(paths)==set(expected) and all(p.is_file() and not p.is_symlink() for p in paths.values()),"complete exclusive full raw inventory")
    actual={name:p.read_bytes() for name,p in paths.items()}
    for n,b in expected.items():need(actual[n]==b,"whole analytic RGBA/depth "+n)
    return actual
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,required=True);p.add_argument("--old-map",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args();E=a.root
    old,new,lm,dm,rm=model()
    mapbytes=a.old_map.read_bytes();need(H(mapbytes)==OLD_MAP,"exact immutable actual old archive map bytes")
    prior=json.loads(mapbytes)
    need(prior["legacy_both_profiles"]["raw"]=={n:statrow(b) for n,b in sorted(old.items())},"exact independently bound historical complete raw")
    need(prior["raw_map_canonical_sha256"]==OLD_RAW_MAP,"exact admitted old map digest")
    profiles={};data={}
    for profile in ("debug","release"):
        D=E/profile
        for target in ("legacy","desired","private"):
            need((D/(target+".exit")).read_bytes()==b"0\n","actual corrected "+profile+" "+target+" exit")
        l=(D/"legacy.log").read_text();terminal(l,"r69_opacity_mask_legacy",1)
        got,heads=markers(l,[LEGACY]);need(got==lm and heads==[LEGACY],"exact old-compatible chronological markers")
        d=(D/"desired.log").read_text();terminal(d,"r69_opacity_mask_desired",2)
        got,heads=markers(d,[DESIRED,REJECT])
        need((heads==[DESIRED,REJECT] and got==dm+rm) or (heads==[REJECT,DESIRED] and got==rm+dm),"exact ordered desired and rejection marker groups")
        u=(D/"private.log").read_text();terminal(u,UNIT,1,unit=True)
        need(len(re.findall(r"(?m)^test "+re.escape(UNIT)+r" \.\.\. ok$",u))==1,"exact actual private green numerical unit")
        lo=readraw(D/"legacy-raw",old);dn=readraw(D/"desired-raw",new)
        need({n:statrow(b) for n,b in sorted(lo.items())}==prior["legacy_both_profiles"]["raw"],"all80 actual corrected legacy buffers equal original old")
        changed=sum(dn[n]!=lo[n] for n in lo);same=len(lo)-changed
        need((changed,same)==(56,24),"only exact intended historical opacity target differences")
        empty={n:dn[n] for n in dn if "--empty." in n}
        need(len(empty)==40 and all(b==lo[n.replace("--empty.","--actual.")] for n,b in empty.items()),"all40 empty buffers equal actual old per profile")
        data[profile]=(lo,dn)
        profiles[profile]={"legacy_rows":20,"desired_rows":20,"typed_atomic_denials":11,"private_green_unit_passed":True,
            "legacy_marker_digest":digest(lm),"desired_marker_digest":digest(dm),"denial_marker_digest":digest(rm),"desired_named_order":heads,
            "legacy_full_raw":80,"desired_full_raw":120,"retained_old_raw":80,"intended_changed_desired_vs_old":56,
            "retained_desired_vs_old":24,"empty_raw_exact":40,"legacy_raw_canonical_sha256":canon({n:statrow(b) for n,b in sorted(lo.items())}),
            "desired_raw_canonical_sha256":canon({n:statrow(b) for n,b in sorted(dn.items())}),
            "raw_bytes":sum(map(len,lo.values()))+sum(map(len,dn.values()))}
    need(data["debug"]==data["release"],"all200 complete current debug/release pairs exact")
    report={"classification":"actual_corrected_native_CPU_opacity_masks_all_independent_controls_pass",
      "prior_old_map_sha256":OLD_MAP,"prior_original":prior["provider"],"profiles":profiles,"current_complete_raw_buffers":400,
      "current_complete_raw_bytes":6553600,"retained_legacy_raw_buffers":160,"desired_raw_buffers":240,
      "desired_vs_historical_old_changed":112,"desired_vs_historical_old_retained":48,"empty_binding_raw_exact":80,
      "actual_legacy_rows":40,"actual_desired_rows":40,"actual_typed_atomic_denials":22,"actual_private_green_unit_passes":2,
      "complete_debug_release_exact":True,"targeted_changed_pixels_each_profile":7168,
      "scope":"Exact native CPU bound MASK coverage and legacy, no GPU/Web/GLB or shadow/picker extension."}
    a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(report["classification"])
if __name__=="__main__":main()
