#!/usr/bin/env python3
"""Independent literal complete-buffer R83 test guard. No renderer imported."""
import argparse, hashlib, json, re, struct
from pathlib import Path

CASES = ["ramp","reverse-light","sun","two-lights","one-texel","zero-red","full-red","other-channels","source-view","hidden","back","partial","reversed","budget-256","end-positive","end-negative","zero-dot","width-256","normalized-light","steps-one","rotate","vertex-tint","perspective","no-lights","four-lights"]
DENIALS = ["invalid-duplicate","invalid-index","invalid-valid-first","invalid-budget","invalid-selected","invalid-caster","invalid-double-sided","invalid-unlit","invalid-blend","invalid-mask","invalid-transmission","invalid-standard","invalid-clearcoat","invalid-anisotropy","invalid-sheen","invalid-iridescence","invalid-emissive","invalid-alpha","invalid-custom","invalid-tangent-map","invalid-base-map","invalid-line","invalid-point","invalid-morph","invalid-skin","invalid-reflected","invalid-hidden","invalid-srgb","invalid-linear-filter","invalid-mip","invalid-compressed","invalid-repeat-u","invalid-mirror-v","invalid-height","invalid-width","invalid-camera-combined","invalid-jitter","invalid-tone-map","invalid-exposure","invalid-bloom","invalid-outline","invalid-overlay","invalid-particles","invalid-splats","invalid-ambient","invalid-hemisphere","invalid-sh9","invalid-ibl","invalid-fog","invalid-point-light","invalid-spot-light","invalid-area-light","invalid-csm","invalid-shadow-casters","invalid-light-budget","invalid-light-radiance","invalid-light-overflow","invalid-sun-radiance","invalid-camera"]
# Hand-authored IEC sRGB code table from signed dot quantiles and literal red samples.
# All are independently verified by actual separate baked unlit charts.
CODES = {"ramp":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"reverse-light":{"old":[[213,156,113],[156,113,82],[0,0,0],[0,0,0]],"desired":[[208,152,110],[165,120,86],[241,177,129],[99,71,50]]},"sun":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"two-lights":{"old":[[0,156,113],[0,113,82],[156,0,0],[213,0,0]],"desired":[[99,152,110],[241,120,86],[165,177,129],[208,71,50]]},"one-texel":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[194,142,103],[194,142,103],[194,142,103],[194,142,103]]},"zero-red":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[0,0,0],[0,0,0],[0,0,0],[0,0,0]]},"full-red":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[255,188,137],[255,188,137],[255,188,137],[255,188,137]]},"other-channels":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"source-view":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"hidden":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]]},"back":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"partial":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[0,0,0],[165,120,86],[213,156,113]]},"reversed":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[165,120,86],[165,120,86],[99,71,50]]},"budget-256":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"end-positive":{"old":[[255,188,137],[255,188,137],[255,188,137],[255,188,137]],"desired":[[208,152,110],[208,152,110],[208,152,110],[208,152,110]]},"end-negative":{"old":[[0,0,0],[0,0,0],[0,0,0],[0,0,0]],"desired":[[99,71,50],[99,71,50],[99,71,50],[99,71,50]]},"zero-dot":{"old":[[0,0,0],[0,0,0],[0,0,0],[0,0,0]],"desired":[[165,120,86],[165,120,86],[165,120,86],[165,120,86]]},"width-256":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"normalized-light":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"steps-one":{"old":[[0,0,0],[0,0,0],[0,0,0],[255,188,137]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"rotate":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"vertex-tint":{"old":[[0,0,0],[0,0,0],[113,113,58],[156,156,82]],"desired":[[71,71,34],[177,177,93],[120,120,61],[152,152,79]]},"perspective":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]},"no-lights":{"old":[[0,0,0],[0,0,0],[0,0,0],[0,0,0]],"desired":[[0,0,0],[0,0,0],[0,0,0],[0,0,0]]},"four-lights":{"old":[[0,0,0],[0,0,0],[156,113,82],[213,156,113]],"desired":[[99,71,50],[241,177,129],[165,120,86],[208,152,110]]}}
PROFILES = ("debug", "release")
WORKERS = (1, 4)
PRIOR_RECEIPT = "e63d00cf65ec2f6439fa3a59877cb0799babe67230675422e5c162fb38c7d1e7"
PRIOR_ORIGINAL = "fea3f2adf317ec1463843a40f45356b7e1b7c8c94ace4114190c6310ddd15b32"
SENTINEL = bytes([13,31,55,79])
def need(ok, message):
    if not ok:
        raise AssertionError(message)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def expected(label, attachment):
    if label.startswith("invalid-") or label == "legacy-invalid-camera":
        return (SENTINEL if attachment == "rgba" else struct.pack("<I",0x7fc02345))*4096
    if label == "desired-empty":
        case, mode = "ramp", "old"
    elif label == "desired-worker-clamp":
        case, mode = "ramp", "desired"
    elif label.startswith("legacy-baked-"):
        case, mode = label[len("legacy-baked-"):], "desired"
    elif label.startswith("legacy-"):
        case, mode = label[len("legacy-"):], "old"
    elif label.startswith("desired-"):
        case, mode = label[len("desired-"):], "desired"
    else:
        raise AssertionError("unknown label "+label)
    need(case in CASES,case)
    rgb = CODES[case][mode]
    rows=[]
    for y in range(64):
        for x in range(64):
            p=x//16
            covered=16<=y<48 and (case!="back" or p!=0)
            if attachment=="rgba":
                rows.append(bytes(rgb[p]+[255]) if covered else bytes(4))
            else:
                rows.append(struct.pack("<f", (0.75 if case=="perspective" else 0.5) if covered else 1.0))
    return b"".join(rows)

def labels(phase):
    old=[x for c in CASES for x in ("legacy-"+c,"legacy-baked-"+c)]+["legacy-invalid-camera"]
    new=["desired-"+c for c in CASES]+["desired-empty","desired-worker-clamp"]+DENIALS
    return old, new if phase=="corrected" else []

def exit_of(root, name):
    return int((root/(name+".exit")).read_text().strip())
def output(root,name,kind):
    return (root/(name+"."+kind)).read_text()
def one_test(root,base,needle):
    need(exit_of(root,base)==0,base+" exit")
    stdout=output(root,base,"stdout");stderr=output(root,base,"stderr")
    need(re.search(r"(?m)^running 1 test$",stdout) is not None,base+" not one actual test")
    need(re.search(r"(?m)^test (?:[^ ]*::)?"+re.escape(needle)+r" \.\.\. ok$",stdout) is not None,base+" test name")
    need(re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;",stdout) is not None,base+" result")
    need("error[" not in stderr and "error:" not in stderr,base+" errors")
    return stdout

def marker_lines(text,prefix):
    return [line for line in text.splitlines() if line.startswith(prefix)]
def marker_set(prefix, worker_list, expected_labels, terminal, denials=False):
    rows=[]
    for worker in worker_list:
        for label in expected_labels:
            rows.append(f"{prefix} case={label} workers={worker} attachments=exact")
            if denials and label in DENIALS:
                rows.append(f"R83_TOON_DENIAL case={label} workers={worker} typed=exact atomic=exact")
    return rows+[terminal]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=["old","corrected"],required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--retained-pins",type=Path,required=True)
    p.add_argument("--old-pins",type=Path)
    arg=p.parse_args()
    old,new=labels(arg.phase)
    prior=json.loads(arg.retained_pins.read_bytes())
    need(prior["receiptSha256"]==PRIOR_RECEIPT and prior["originalSha256"]==PRIOR_ORIGINAL,"retained actual identity")
    retained=prior["raw"]
    need(len(retained)==888,"retained complete inventory")
    allraw={}; r83raw={}; r82raw={}; comparisons={}; counts={}
    for profile in PROFILES:
        root=arg.root/profile
        legacy=one_test(root,"legacy","r83_legacy_toon_gradient_authoring_and_ordinary_controls")
        need(marker_lines(legacy,"R83_TOON_")==marker_set(
            "R83_TOON_LEGACY",WORKERS,old,
            "R83_TOON_LEGACY_TERMINAL cases=25 baked=25 images=102 raw_buffers=204"),profile+" legacy markers")
        api=output(root,"api","stderr")
        if arg.phase=="old":
            need(exit_of(root,"api")!=0,profile+" intended missing additive method unexpectedly exists")
            need(re.findall(r"(?m)^error\[(E\d+)\]:",api)==["E0599"],profile+" sole code")
            need("no method named `render_with_toon_gradients`" in api,profile+" intended method")
            need(re.search(r"r83_toon_gradient_api\.rs:6:\d+",api) is not None,profile+" exact sentinel")
            need(len(re.findall(r"(?m)^error: ",api))==1,profile+" unrelated compile errors")
        else:
            need(exit_of(root,"api")==0 and "error[" not in api and "error:" not in api,profile+" desired API")
            desired=one_test(root,"desired","r83_desired_toon_gradients_and_atomic_admission")
            need(marker_lines(desired,"R83_TOON_")==marker_set(
                "R83_TOON_DESIRED",WORKERS,new,
                "R83_TOON_DESIRED_TERMINAL cases=25 images=172 raw_buffers=344 denials=118",True),profile+" desired markers")
        for key,test in [
            ("toon-band","toon_light_takes_the_nearest_band"),
            ("toon-surface","toon_surface_reflects_banded_diffuse_light_alone"),
            ("toon-directionals","directional_lights_add_up_on_every_lit_model"),
            ("r82-legacy","r82_legacy_object_normal_authoring_and_ordinary_controls"),
            ("r82-desired","r82_desired_object_normal_maps_and_atomic_admission"),
        ]:
            one_test(root,key,test)
        paths={f"{label}-w{worker}.{a}" for label in old+new for worker in WORKERS for a in ("rgba","depth")}
        need({p.name for p in (root/"toon").iterdir() if p.is_file()}==paths,profile+" exact new raw inventory")
        for label in old+new:
            for worker in WORKERS:
                for a in ("rgba","depth"):
                    n=f"{label}-w{worker}.{a}"
                    path=f"{profile}/toon/{n}"
                    data=(root/"toon"/n).read_bytes()
                    need(data==expected(label,a),path+" complete literal oracle")
                    r83raw[path]=allraw[path]=sha(data)
        expected_r82={k.split("/",2)[-1]:h for k,h in retained.items() if k.startswith(profile+"/object/")}
        need(len(expected_r82)==444,profile+" retained inventory")
        observed={p.name for p in (root/"r82").iterdir() if p.is_file()}
        need(observed==set(expected_r82),profile+" retained raw paths")
        for name,h in expected_r82.items():
            data=(root/"r82"/name).read_bytes()
            need(len(data)==16384 and sha(data)==h,profile+"/"+name+" exact retained R82")
            path=f"{profile}/r82/{name}";r82raw[path]=allraw[path]=sha(data)
        counts[profile]=dict(old=len(old)*4,desired=len(new)*4,retained=len(expected_r82))
    for label in old+new:
        for a in ("rgba","depth"):
            keys=[f"{p}/toon/{label}-w{w}.{a}" for p in PROFILES for w in WORKERS]
            need(len({r83raw[k] for k in keys})==1,label+" profile/worker equality")
    for c in CASES:
        labels_pair=("legacy-"+c,"legacy-baked-"+c)
        old_color=expected(labels_pair[0],"rgba");baked=expected(labels_pair[1],"rgba")
        diff=sum(a!=b for a,b in zip(struct.iter_unpack("<I",old_color),struct.iter_unpack("<I",baked)))
        need((diff==0)==(c in ("hidden","no-lights")),c+" intended separation")
        comparisons[c]=diff
        if arg.phase=="corrected":
            for p in PROFILES:
                for w in WORKERS:
                    for a in ("rgba","depth"):
                        need(r83raw[f"{p}/toon/desired-{c}-w{w}.{a}"]==r83raw[f"{p}/toon/legacy-baked-{c}-w{w}.{a}"],c+" actual baked join")
                    need(r83raw[f"{p}/toon/desired-{c}-w{w}.depth"]==r83raw[f"{p}/toon/legacy-{c}-w{w}.depth"],c+" ordinary depth join")
    if arg.phase=="corrected":
        need(arg.old_pins is not None,"actual old proof required")
        historical=json.loads(arg.old_pins.read_bytes())
        need(historical["phase"]=="old" and historical["actualRaw"]==1296,"admitted exact old inventory")
        old_all={k:v for k,v in allraw.items() if "/r82/" in k or "/toon/legacy-" in k}
        need(historical["rawSha256"]==old_all,"all actual old buffers retained literally")
    need(len(r83raw)==(408 if arg.phase=="old" else 1096),"new raw cardinality")
    need(len(r82raw)==888,"prior raw cardinality")
    need(len(allraw)==(1296 if arg.phase=="old" else 1984),"all raw cardinality")
    print(json.dumps(dict(schema="r83-toon-gradient-actual-raw-v1",phase=arg.phase,
        actualRaw=len(allraw),bytes=len(allraw)*16384,rawSha256=allraw,
        ownRaw=len(r83raw),retainedR82Raw=len(r82raw),profileCounts=counts,
        priorActualReceipt=PRIOR_RECEIPT,intendedChangedPixelsUnique=comparisons,
        desiredDenials=0 if arg.phase=="old" else 236,
        oldSoleMissingAPI=(arg.phase=="old"),allAttachmentsExact=True),sort_keys=True,indent=2))
if __name__ == "__main__":
    main()
