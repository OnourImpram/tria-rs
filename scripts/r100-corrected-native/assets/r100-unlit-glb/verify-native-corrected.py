#!/usr/bin/env python3
"""Original corrected native evidence versus V2 original immutable old archive."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import struct
import zipfile

H = lambda b: hashlib.sha256(b).hexdigest()
P = lambda b: {"bytes": len(b), "sha256": H(b)}
U = "KHR_materials_unlit"
INCOMPATIBLE = {
    "KHR_materials_emissive_strength",
    "KHR_materials_clearcoat",
    "KHR_materials_sheen",
    "KHR_materials_iridescence",
    "KHR_materials_transmission",
    "KHR_materials_specular",
    "KHR_materials_anisotropy",
    "KHR_materials_ior",
}
OLD_ARTIFACT = {
    "run":52834001309, "job":163550644597, "artifact":18274199250,
    "bytes":124399,
    "sha256":"b1623774cfbe6d6466473c2f38d017c7f23e988098f369a3f19bcd7410d834f6",
}

def glb(raw):
    assert raw[:4] == b"glTF" and struct.unpack_from("<II", raw, 4) == (2,len(raw))
    n = struct.unpack_from("<I", raw, 12)[0]
    assert n%4==0 and raw[16:20]==b"JSON" and raw[24+n:28+n]==b"BIN\0"
    assert struct.unpack_from("<I",raw,20+n)[0]==len(raw)-28-n
    return json.loads(raw[20:20+n]),raw[28+n:]

def remove_only_unlit(old,current):
    former,raw=glb(old);actual,raw2=glb(current)
    assert raw==raw2,"no changed geometry/texture stream"
    removed=set()
    for m in former["materials"]:
        e=m.get("extensions",{})
        if U in e:
            removed.update(set(e)&INCOMPATIBLE)
            for ext in set(e)&INCOMPATIBLE:del e[ext]
    assert removed
    retained={ext for m in former["materials"]for ext in m.get("extensions",{})}
    former["extensionsUsed"]=[x for x in former["extensionsUsed"] if x not in removed or x in retained]
    wanted=former["extensionsUsed"]
    assert set(wanted)==set(actual["extensionsUsed"]) and len(wanted)==len(actual["extensionsUsed"])
    # Order of global registration can change when first use was an unlit
    # material; all other authored JSON fields must remain exactly equal.
    former["extensionsUsed"]=sorted(wanted)
    actual["extensionsUsed"]=sorted(actual["extensionsUsed"])
    assert former==actual,"only unlit-incompatible extensions can differ"
    return sorted(removed)

def logs(e):
    out=(e/"observer.stdout").read_bytes()
    assert (e/"observer.exit").read_text().strip()=="0" and b"test result: ok. 1 passed; 0 failed;" in out
    assert b"error:"not in (e/"observer.stderr").read_bytes()
    tags=["triangle-flag","triangle-enum","physical","mixed","optical-opaque","optical-mask","flat-line-raw","flat-line-styled","flat-point-raw","flat-point-styled"]
    assert out.count(b"R100_UNLIT_NATIVE_CORRECTED ")==10
    for t in tags:
        flag=(b"suppressed=7 inactive_pixels_equal=1"if t.startswith("triangle-")else
              b"control=7 no_unlit=1"if t=="physical"else
              b"suppressed=3 physical_sibling_exact=1 pixel_equal=1"if t=="mixed"else
              b"typed_denials=4 unrelated_branch_unchanged=1"if t.startswith("optical-")else
              b"typed_denials=4 active_pixels_different=1")
        assert out.count(b"R100_UNLIT_NATIVE_CORRECTED "+t.encode()+b" "+flag)==1
    tests=[
        "effective_unlit_does_not_emit_incompatible_dormant_extensions",
        "physical_extensions_and_dormant_neutral_unlit_are_healthy_controls",
        "mixed_textured_mask_blend_preserves_distinct_extension_union_and_pixels",
        "active_unlit_optical_transmission_is_typed_and_filtered_by_export_scope",
        "flat_emissive_strength_is_visibly_active_and_cannot_be_silently_dropped",
    ]
    for name in ["desired-no-assets","desired-assets"]:
        b=(e/(name+".stdout")).read_bytes()
        assert (e/(name+".exit")).read_text().strip()=="0" and b"test result: ok. 5 passed; 0 failed;" in b
        assert b"error:"not in (e/(name+".stderr")).read_bytes()
        for test in tests:
            assert b.count(("test "+test+" ...").encode())==1
    return {name:P((e/name).read_bytes())for name in ["observer.stdout","observer.stderr","observer.exit","observer.command","desired-no-assets.stdout","desired-no-assets.stderr","desired-no-assets.exit","desired-no-assets.command","desired-assets.stdout","desired-assets.stderr","desired-assets.exit","desired-assets.command"]}

def verify(archive,corrected):
    old=archive.read_bytes()
    assert P(old)=={"bytes":OLD_ARTIFACT["bytes"],"sha256":OLD_ARTIFACT["sha256"]}
    with zipfile.ZipFile(archive)as z:
        baseline={profile:{n.split("/raw/",1)[1]:z.read(n)for n in z.namelist()if n.startswith(profile+"/raw/")}for profile in ["debug","release"]}
    assert len(baseline["debug"])==len(baseline["release"])==71 and baseline["debug"]==baseline["release"]
    results={}
    profiles={}
    for profile in ["debug","release"]:
        raw=corrected/profile/"raw"; e=corrected/profile
        after={f.name:f.read_bytes()for f in raw.iterdir()if f.is_file()and not f.is_symlink()}
        before=baseline[profile]
        missing={t+"-"+suffix+".glb"for t in ["optical-opaque","optical-mask"]for suffix in ["whole","branch"]}
        missing|={t+"-"+suffix+".glb"for t in ["flat-line-raw","flat-line-styled","flat-point-raw","flat-point-styled"]for suffix in ["whole","shared"]}
        assert len(missing)==12 and set(after)==set(before)-missing and len(after)==59
        compatible={
            "triangle-flag-whole.glb":"triangle-flag-normal.glb",
            "triangle-flag-branch.glb":"triangle-flag-normal.glb",
            "triangle-enum-whole.glb":"triangle-enum-normal.glb",
            "triangle-enum-branch.glb":"triangle-enum-normal.glb",
            "mixed-whole.glb":"mixed-normal.glb",
        }
        normalized={"mixed-left.glb"}|{t+"-triangle.glb"for t in ["flat-line-raw","flat-line-styled","flat-point-raw","flat-point-styled"]}
        matches={};semantic={}
        for n,b in after.items():
            if n in normalized:
                semantic[n]={"removedIncompatibleExtensions":remove_only_unlit(before[n],b),
                             "old":P(before[n]),"corrected":P(b)}
            else:
                reference=compatible.get(n,n)
                assert b==before[reference], "not exact authenticated old control: "+n
                matches[n]={"oldReference":reference,**P(b)}
        assert len(matches)==54 and len(semantic)==5
        for n in after:
            if n.endswith(".glb"):
                j,_=glb(after[n])
                for m in j["materials"]:
                    ext=set(m.get("extensions",{}))
                    assert not(U in ext and ext&INCOMPATIBLE),"no incompatible corrected wire"
        profiles[profile]=after
        results[profile]={"nativeLogReceipts":logs(e),"rawFiles":len(after),"literalToOldControlFiles":matches,
                          "onlyIncompatibleExtensionsRemoved":semantic,"deniedOldOutputNames":sorted(missing)}
    assert profiles["debug"]==profiles["release"],"all corrected cross-profile raw files exact"
    return {"classification":"observed_corrected_native_glb_unlit_exact","oldArtifact":OLD_ARTIFACT,
            "nativeObserverPasses":2,"frozenDesiredTestsPassed":20,
            "allCorrectedRawCrossProfileExact":True,"profiles":results}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--old-archive",type=Path,required=True);p.add_argument("--corrected",type=Path,required=True);a=p.parse_args()
    print(json.dumps(verify(a.old_archive,a.corrected),sort_keys=True,indent=2))
