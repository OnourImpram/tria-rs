#!/usr/bin/env python3
"""Strict R63 additive material clone old/new guards, actual logs only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ENTRIES=("CPU","GPU-capable CPU")
CASES=("control","independent","shared-texture","denials")
TITLES=(
    "existing shared edit and independent authored material controls",
    "clone preserves state and supports independent material edits",
    "cloned material shares actual texture pixels and sampler, not a deep copy",
    "raw and public owner denials are atomic, including disposed owner",
)
ASSET_ROUTES=("JSON","GLB")
ASSET_TITLES=(
    "existing imported complementary sampling and texture ownership",
    "unattached clone retains imported textures after model removal",
)
MSG="R63_CLONE_REQUIRED: missing additive material clone"
MARKER="# R63_MATERIAL_CLONE "
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
HEX=re.compile(r"[a-f0-9]{64}")
BLACK=[0,0,0,255];RED=[255,0,0,255];CYAN=[0,255,255,255]
BLUE=[0,0,255,255];GREEN=[0,255,0,255];YELLOW=[255,255,0,255]


def require(good,message):
    if not good:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def capture(row,colors=None):
    require(type(row) is dict and set(row)=={"sha256","probes"},"capture schema")
    require(type(row["sha256"]) is str and HEX.fullmatch(row["sha256"]),"full RGBA digest")
    probes=row["probes"]
    require(type(probes) is list and len(probes)==2,"two analytic probes")
    require(all(type(p) is list and len(p)==4 and p[3]==255
                and all(type(v) is int and 0<=v<=255 for v in p) for p in probes),"opaque byte probes")
    if colors is not None:
        require(probes==colors,"analytic pixel mismatch")
    return row


def absent(row,entry,case,before):
    require(row=={"entry":entry,"case":case+"-absent","publicType":"undefined","rawType":"undefined",
                  "before":before,"unchanged":True},"exact missing method witness")


def classify_node(raw,rc,mode):
    text=raw.decode("utf8")
    lines=text.splitlines()
    require(lines and lines[0]=="TAP version 13" and lines.count("1..12")==1,"not exact TAP12")
    require(rc==(1 if mode=="red" else 0),"unexpected Node exit")
    passes=4 if mode=="red" else 12
    for key,count in {"tests":12,"suites":0,"pass":passes,"fail":12-passes,
                      "cancelled":0,"skipped":0,"todo":0}.items():
        require(re.findall(r"^# "+key+r" (\d+)$",text,re.M)==[str(count)],"TAP "+key)
    titles=[(entry,case,entry+": R63 "+title)
            for entry in ENTRIES for case,title in zip(CASES,TITLES)]
    titles.extend((ENTRIES[1],route+("-control" if i==0 else "-imported"),ENTRIES[1]+": R63 "+route+" "+title)
                  for route in ASSET_ROUTES for i,title in enumerate(ASSET_TITLES))
    expected=[("ok" if mode=="green" or case.endswith("control") else "not ok",str(i+1),title)
              for i,(_,case,title) in enumerate(titles)]
    require(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==expected,"wrong exact TAP identities/outcomes")
    failures=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    require(len(failures)==(8 if mode=="red" else 0),"failure block count")
    for body in failures:
        needed=("  failureType: 'testCodeFailure'","  error: |-","    "+MSG,
                "  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  expected: 'function'",
                "  actual: 'undefined'","  operator: 'strictEqual'","    + 'undefined'","    - 'function'")
        require(all(body.splitlines().count(v)==1 for v in needed),"not exact deliberate additive absence")
    rows=[json.loads(line.removeprefix(MARKER)) for line in lines if line.startswith(MARKER)]
    require(len(rows)==12,"one raw witness per test")
    controls=[]
    for i,entry in enumerate(ENTRIES):
        control,*target=rows[4*i:4*i+4]
        require(set(control)=={"entry","case","before","sharedEdit","independentEdit","sourceEdit","pixelEdit",
                               "samplerEdit","retiredSource","fullReferenceExact","analyticPicks","sharedGlb"},"core positive schema")
        require(control["entry"]==entry and control["case"]=="control" and
                all(control[k] is True for k in ("fullReferenceExact","analyticPicks","sharedGlb")),"missing core controls")
        before=capture(control["before"],[CYAN,CYAN])
        shared=capture(control["sharedEdit"],[BLUE,BLUE])
        independent=capture(control["independentEdit"],[CYAN,RED])
        source=capture(control["sourceEdit"],[GREEN,RED])
        pixels=capture(control["pixelEdit"],[YELLOW,YELLOW])
        sample=capture(control["samplerEdit"],[BLUE,BLUE])
        retired=capture(control["retiredSource"],[BLACK,RED])
        require(shared==sample and len({v["sha256"] for v in (before,shared,independent,source,pixels,retired)})==6,
                "full independent snapshots do not separate")
        controls.append((before,shared,independent,source,pixels,sample,retired))
        if mode=="red":
            for case,row in zip(CASES[1:],target):
                absent(row,entry,case,before)
        else:
            require(target[0]=={"entry":entry,"case":"independent","before":before,"afterCloneEdit":independent,
                               "afterSourceEdit":source,"retiredSource":retired,"independentIds":True,"fullReferenceExact":True,
                               "glbIndependentMaterialSameTexture":True,"noAutomaticRebind":True,"lifetimeExact":True},
                    "independent clone state/image/GLB/lifetime")
            require(target[1]=={"entry":entry,"case":"shared-texture","before":before,"pixelEdit":pixels,"samplerEdit":sample,
                               "sameTextureId":True,"ownedOldPixels":True,"detachIndependent":True,
                               "releaseAfterLastMaterial":True,"fullReferenceExact":True},"shared texture view edit proof")
            require(target[2]=={"entry":entry,"case":"denials","before":before,"invalidDenied":10,"invalidRawCalls":0,
                               "staleNativeCalls":1,"stalePointerCalls":0,"noIdConsumption":True,"rawIndependentValues":True,
                               "unrelatedOwnerHealthy":True,"fullReferenceExact":True},"invalid/stale/disposed/ownership proof")
    require(controls[0]==controls[1],"dual actual CPU controls differ")
    for i,route in enumerate(ASSET_ROUTES):
        original,target=rows[8+2*i:10+2*i]
        alias=route=="JSON";count=2 if alias else 3
        require(set(original)=={"entry","case","before","updated","aliased","textureCount","importedTextureLifetime",
                                "complementaryGlb","bakedReferencesExact"},"import control schema")
        require(original["entry"]==ENTRIES[1] and original["case"]==route+"-control" and
                original["aliased"] is alias and original["textureCount"]==count and
                all(original[k] is True for k in ("importedTextureLifetime","complementaryGlb","bakedReferencesExact")),
                "imported alias/split prior controls")
        before=capture(original["before"]);updated=capture(original["updated"])
        require(before["sha256"]!=updated["sha256"] and before["probes"]!=updated["probes"],
                "independent baked MR control did not separate")
        require(all(p!=BLACK for p in before["probes"]+updated["probes"]),"unexpected blank imported probe")
        if mode=="red":
            absent(target,ENTRIES[1],route+"-imported",before)
        else:
            require(target=={"entry":ENTRIES[1],"case":route+"-imported","before":before,"updated":updated,
                             "aliased":alias,"textureCount":count,"originalMaterialAndGeometryRetired":True,
                             "unattachedCloneRetainedViews":True,"complementaryGlb":True,
                             "bakedReferencesExact":True,"allTexturesRelease":True},"imported clone ownership/hidden view proof")
    return {"classification":STATUS[mode],"rc":rc,"tests":12,"positive":passes,"guardedRed":12-passes,
            "witnesses":rows,"rawSha256":sha(raw),"rawBytes":len(raw)}


def classify_types(raw, rc, mode):
    text = raw.decode("utf8")
    if mode == "green":
        require(rc == 0 and not text.strip(), "strict installed declarations did not pass")
        diagnostics = []
    else:
        require(rc in (1, 2), "not an ordinary TypeScript diagnostic exit")
        rows = text.splitlines()
        pattern = re.compile(
            r"(?:.*[/\\])?r63-material-clone\.types\.ts"
            r"\((5|6),(\d+)\): error TS2339: Property 'clone' "
            r"does not exist on type 'Materials'\."
        )
        matches = [pattern.fullmatch(line) for line in rows]
        require(len(matches) == 2 and all(matches), "exactly two positive missing-method diagnostics required")
        require([m.group(1) for m in matches] == ["5", "6"], "both public entries required")
        diagnostics = [{"line": int(m.group(1)), "column": int(m.group(2)), "code": "TS2339"} for m in matches]
    return {"classification": STATUS[mode], "rc": rc, "diagnostics": diagnostics,
            "rawSha256": sha(raw), "rawBytes": len(raw)}


def classify_native(raw, rc, mode):
    """Cargo --lib --no-run --message-format=json stdout, not concatenated stderr."""
    rows = [json.loads(line) for line in raw.decode("utf8").splitlines()]
    require(rows and rows[-1].get("reason") == "build-finished", "missing exact build conclusion")
    reported = [r["message"] for r in rows if r.get("reason") == "compiler-message"]
    # rustc may emit a final abort summary without a code/span in addition to
    # the substantive root error. No other compiler errors are allowed.
    errors = [m for m in reported if m.get("level") == "error"]
    substantive = [m for m in errors if m.get("code") is not None or m.get("spans")]
    summaries = [m for m in errors if m not in substantive]
    if mode == "green":
        require(rc == 0 and rows[-1].get("success") is True and not errors, "native compile not green")
        diagnostics = []
    else:
        require(rc == 101 and rows[-1].get("success") is False, "not standard Cargo compile-red")
        require(len(substantive) == 1, "unrelated native diagnostics")
        require(len(summaries) <= 1 and all(re.fullmatch(r"aborting due to 1 previous error", m["message"])
                                            for m in summaries), "unexpected native error summary")
        error = substantive[0]
        require(error.get("code", {}).get("code") == "E0599", "wrong Rust diagnostic")
        require("no method named `clone_material`" in error["message"],
                "wrong missing raw method")
        span = [v for v in error["spans"] if v["is_primary"]]
        require(len(span) == 1 and span[0]["file_name"].endswith("src/materials/r63_clone_tests.rs")
                and span[0]["line_start"] == span[0]["line_end"] == 19,
                "wrong exact compile-red source span")
        diagnostics = [{"code": "E0599", "span": span[0], "message": error["message"]}]
    return {"classification": STATUS[mode], "rc": rc, "diagnostics": diagnostics,
            "rawSha256": sha(raw), "rawBytes": len(raw)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lane", choices=("node", "types", "native"))
    parser.add_argument("mode", choices=tuple(STATUS))
    parser.add_argument("raw", type=Path)
    parser.add_argument("exit_code", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        rc_text = args.exit_code.read_text().strip()
        require(re.fullmatch(r"\d+", rc_text), "missing process exit")
        result = globals()["classify_" + args.lane](args.raw.read_bytes(), int(rc_text), args.mode)
    except (ValueError, AssertionError, UnicodeError, KeyError, IndexError, TypeError) as error:
        result = {"classification": "inconclusive", "error": str(error)}
        args.receipt.write_text(json.dumps(result, indent=2) + "\n")
        return 2
    result["lane"] = args.lane
    result["mode"] = args.mode
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
