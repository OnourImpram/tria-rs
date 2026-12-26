#!/usr/bin/env python3
"""Strict actual R64 snapshot-overload admission/replay. Synthetic self-test isn't evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ENTRIES = ("CPU", "GPU-capable CPU")
CASES = ("control", "restore", "getters", "denials")
TITLES = (
    "legacy positional and raw validation control",
    "snapshot setter restores complete local pose and resources",
    "structural readonly snapshot reads declared values once",
    "snapshot validation remains atomic and disposal cannot reach raw",
)
MARKER = "# R64_TRANSFORM_SNAPSHOT "
SENTINEL = "R64_SNAPSHOT_OVERLOAD_REQUIRED"
OLD_ERROR = '`position` is {"position":[0.125,0.0625,0],"rotation":[0,0,1,0],"scale":[-0.75,1.25,1]}, expected 3 numbers'
STATUS = {"red": "confirmed_guarded_red", "green": "no_gap_observed"}
BLACK, RED, GREEN = [0,0,0,255], [255,0,0,255], [0,255,0,255]
HEX = re.compile(r"[0-9a-f]{64}")
TYPE_EXPECTED = (
    (7,67,"Readonly<NodeTransform>"),
    (8,73,"NodeTransform"),
    (10,27,"Readonly<NodeTransform>"),
    (11,29,"Readonly<NodeTransform>"),
)

def require(condition, why):
    if not condition:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def distinct_pairs(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,"duplicate witness key")
        result[key]=value
    return result

def exact(a,b):
    # Python numeric equality would otherwise equate false with 0 and true with 1.
    return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))

# Node's TAP reporter doubles the six backslashes inside the exact nested
# JSON spelling of the old position TypeError. Decode this one field token,
# only on old-red markers, and prove its byte-for-byte round trip. No general
# unescape, whitespace change, diagnostic relaxation or normalization elsewhere.
OLD_ERROR_JSON_TOKEN = '"errorMessage":' + json.dumps(OLD_ERROR, separators=(",", ":"))
OLD_ERROR_TAP_TOKEN = OLD_ERROR_JSON_TOKEN.replace("\\", "\\\\")

def decode_marker_payload(payload, mode):
    if OLD_ERROR_TAP_TOKEN not in payload:
        return json.loads(payload, object_pairs_hook=distinct_pairs), False
    require(mode == "red", "TAP error token is only valid in old-red evidence")
    require(payload.count(OLD_ERROR_TAP_TOKEN) == 1 and
            payload.count("\\") == OLD_ERROR_TAP_TOKEN.count("\\"),
            "unexpected extra TAP escape or duplicated old error token")
    decoded = payload.replace(OLD_ERROR_TAP_TOKEN, OLD_ERROR_JSON_TOKEN, 1)
    require(decoded.count(OLD_ERROR_JSON_TOKEN) == 1 and
            decoded.replace(OLD_ERROR_JSON_TOKEN, OLD_ERROR_TAP_TOKEN, 1) == payload,
            "old error token inverse not byte-exact")
    row = json.loads(decoded, object_pairs_hook=distinct_pairs)
    require(type(row) is dict and row.get("case") in (
        "restore-old-unsupported", "getters-old-unsupported", "denials-old-unsupported") and
        row.get("errorMessage") == OLD_ERROR,
        "escaped field is not the exact expected old target error")
    return row, True

def capture(row, probes):
    require(type(row) is dict and set(row) == {"sha256","probes"}, "capture schema")
    require(type(row["sha256"]) is str and HEX.fullmatch(row["sha256"]), "complete RGBA hash")
    require(row["probes"] == probes and all(type(v) is int for p in row["probes"] for v in p), "exact analytic RGBA probes")
    return row

def common(entry, case, before, after):
    return {"entry":entry,"case":case,"before":before,"next":after,"analyticHierarchy":True,"independentFullReference":True}

def expected(entry, before, after, mode):
    control = {**common(entry,"control",before,after),"positionalRawCalls":4,"legacyDefaultReset":True,
             "legacyArrayLike":True,"legacyGetterRejection":True,"nativeAtomicRotationReject":True,"authoredZeroNegativeScale":True}
    if mode == "red":
        return [control,*[{**common(entry,case+"-old-unsupported",before,after),"existingMethod":"function","nativeMethod":"function",
                           "errorClass":"TypeError","errorMessage":OLD_ERROR,"rawCalls":0,"unchanged":True} for case in CASES[1:]]]
    return [control,
        {**common(entry,"restore",before,after),"rawCalls":3,"oldRoundTripExact":True,"snapshotNonAliasing":True,
         "stableResources":True,"stableNodeIdentity":True},
        {**common(entry,"getters",before,after),"rawCalls":4,"propertyReads":[1,1,1],"lengthReads":[1,1,1],
         "elementReads":[[1,1,1],[1,1,1,1],[1,1,1]],"ownReads":{"position":1,"rotation":1,"scale":1},
         "noIterator":True,"ownedValidatedScalars":True},
        {**common(entry,"denials",before,after),"invalidDenied":12,"invalidRawCalls":0,"nativeInvalidRotationCalls":1,"staleNativeCalls":1,
         "disposedRawCalls":0,"reentrantDisposedRawCalls":0,"independentOwnerHealthy":True,"zeroNegativeScaleExact":True,
         "rejectionsAtomic":True,"totalRawCalls":6},
    ]

def classify_node(raw, rc, mode):
    text = raw.decode("utf-8")
    lines = text.splitlines()
    require(lines and lines[0]=="TAP version 13" and lines.count("1..8")==1, "exact TAP8")
    require(rc==(1 if mode=="red" else 0), "actual Node process exit")
    passes=2 if mode=="red" else 8
    for key, count in (("tests",8),("suites",0),("pass",passes),("fail",8-passes),("cancelled",0),("skipped",0),("todo",0)):
        require(re.findall(r"^# "+key+r" (\d+)$",text,re.M)==[str(count)], "TAP "+key)
    titles=[(entry,case,entry+": R64 "+title) for entry in ENTRIES for case,title in zip(CASES,TITLES)]
    outcomes=[("ok" if mode=="green" or case=="control" else "not ok",str(i+1),title) for i,(_,case,title) in enumerate(titles)]
    require(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==outcomes,"exact TAP identities/outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    require(len(blocks)==(6 if mode=="red" else 0), "failure block count")
    for block in blocks:
        rows=block.splitlines()
        require(rows.count("  failureType: 'testCodeFailure'")==1 and rows.count("  code: 'ERR_ASSERTION'")==1
                and rows.count("  name: 'AssertionError'")==1, "not ordinary guarded assertion")
        require([line for line in rows if line.startswith("  error:")] == ["  error: '"+SENTINEL+"'"], "unexpected failure instead of exact unsupported overload")
    marker_lines=[line for line in lines if line.startswith(MARKER)]
    require(len(marker_lines)==8,"exact one marker per test")
    decoded=[decode_marker_payload(line[len(MARKER):], mode) for line in marker_lines]
    rows=[row for row,_ in decoded]
    escaped_fields=sum(escaped for _,escaped in decoded)
    require(escaped_fields in ((0,6) if mode=="red" else (0,)), "mixed TAP old-error framing")
    buffers=[]
    for i,entry in enumerate(ENTRIES):
        control=rows[4*i]
        before=capture(control["before"],[RED,BLACK,GREEN])
        after=capture(control["next"],[BLACK,RED,GREEN])
        require(before["sha256"]!=after["sha256"],"before/desired full frames indistinguishable")
        require(exact(rows[4*i:4*i+4],expected(entry,before,after,mode)),"exact witnesses including actual independent controls")
        buffers.append((before,after))
    require(buffers[0]==buffers[1],"base/asset CPU exact full-frame and probe mismatch")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passes,"guardedRed":8-passes,
            "witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw),"tapEscapedOldErrorFields":escaped_fields}

def classify_types(raw, rc, mode):
    text=raw.decode("utf-8")
    if mode=="green":
        require(rc==0 and text=="","strict installed declarations not clean")
        diagnostics=[]
    else:
        require(rc in (1,2),"TypeScript ordinary diagnostic exit")
        pattern=re.compile(r"(?:.*[/\\])?r64-transform-snapshot\.types\.ts\((\d+),(\d+)\): error TS2345: "
                           r"Argument of type '(Readonly<NodeTransform>|NodeTransform)' is not assignable to parameter of type 'Vec3Tuple'\.")
        matches=[pattern.fullmatch(line) for line in text.splitlines()]
        require(len(matches)==4 and all(matches),"exact four substantive snapshot-only diagnostic rows")
        found=tuple((int(m.group(1)),int(m.group(2)),m.group(3)) for m in matches)
        require(found==TYPE_EXPECTED,"wrong positive overload diagnostics")
        diagnostics=[{"line":line,"column":col,"code":"TS2345","type":type_name} for line,col,type_name in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":diagnostics,"rawBytes":len(raw),"rawSha256":sha(raw)}

def read_exit(path):
    value=path.read_bytes()
    require(re.fullmatch(rb"(?:0|1|2)\n",value) is not None,"exact process exit file")
    return int(value)

def node_fixture(mode):
    """Pure parser test scaffold only; never a provider or native witness."""
    a={"sha256":"a"*64,"probes":[RED,BLACK,GREEN]}
    b={"sha256":"b"*64,"probes":[BLACK,RED,GREEN]}
    lines=["TAP version 13"]
    index=0
    for entry in ENTRIES:
        for row, title in zip(expected(entry,a,b,mode),TITLES):
            index+=1
            red=mode=="red" and row["case"]!="control"
            lines.extend([MARKER+json.dumps(row,separators=(",",":")),"# Subtest: "+entry+": R64 "+title,
                ("not ok" if red else "ok")+" "+str(index)+" - "+entry+": R64 "+title,"  ---","  duration_ms: 1"])
            if red:
                lines.extend(["  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'"])
            lines.append("  ...")
    passes=2 if mode=="red" else 8
    lines.extend(["1..8","# tests 8","# suites 0","# pass "+str(passes),"# fail "+str(8-passes),
                  "# cancelled 0","# skipped 0","# todo 0","# duration_ms 8"])
    return ("\n".join(lines)+"\n").encode()

def type_fixture():
    return ("\n".join(f"r64-transform-snapshot.types.ts({line},{col}): error TS2345: Argument of type '{ty}' is not assignable to parameter of type 'Vec3Tuple'."
                       for line,col,ty in TYPE_EXPECTED)+"\n").encode()

def self_test():
    old=node_fixture("red");new=node_fixture("green");types=type_fixture()
    require(classify_node(old,1,"red")["guardedRed"]==6,"old positive")
    tap_old=old.replace(OLD_ERROR_JSON_TOKEN.encode(),OLD_ERROR_TAP_TOKEN.encode())
    actual_encoding=classify_node(tap_old,1,"red")
    require(actual_encoding["guardedRed"]==6 and actual_encoding["tapEscapedOldErrorFields"]==6 and
            actual_encoding["rawSha256"]==sha(tap_old) and
            actual_encoding["witnesses"]==classify_node(old,1,"red")["witnesses"],
            "pure exact TAP-field framing positive")
    require(classify_node(new,0,"green")["positive"]==8,"new positive")
    require(len(classify_types(types,2,"red")["diagnostics"])==4,"types old")
    require(classify_types(b"",0,"green")["diagnostics"]==[],"types new")
    negatives=[
        lambda:classify_node(old,0,"red"),
        lambda:classify_node(old.replace(b"# skipped 0",b"# skipped 1"),1,"red"),
        lambda:classify_node(old.replace(SENTINEL.encode(),b"Error"),1,"red"),
        lambda:classify_node(old.replace(b'"existingMethod":"function"',b'"existingMethod":"undefined"'),1,"red"),
        lambda:classify_node(old.replace(b'"rawCalls":0',b'"rawCalls":1'),1,"red"),
        lambda:classify_node(old.replace(b'"unchanged":true',b'"unchanged":false'),1,"red"),
        lambda:classify_node(old.replace(b'"sha256":"'+b'b'*64+b'"',b'"sha256":"'+b'a'*64+b'"'),1,"red"),
        lambda:classify_node(new.replace(b'"disposedRawCalls":0',b'"disposedRawCalls":1'),0,"green"),
        lambda:classify_node(new.replace(b'"lengthReads":[1,1,1]',b'"lengthReads":[2,1,1]'),0,"green"),
        lambda:classify_node(new.replace(b'"legacyGetterRejection":true',b'"legacyGetterRejection":false'),0,"green"),
        lambda:classify_node(new.replace(b'"legacyGetterRejection":true',b'"legacyGetterRejection":1'),0,"green"),
        lambda:classify_node(new.replace(b'"legacyGetterRejection":true',b'"legacyGetterRejection":true,"legacyGetterRejection":true'),0,"green"),
        lambda:classify_node(old.replace(OLD_ERROR_JSON_TOKEN.encode(),OLD_ERROR_TAP_TOKEN.encode(),1),1,"red"),
        lambda:classify_node(tap_old.replace(OLD_ERROR_TAP_TOKEN.encode(),
            OLD_ERROR_TAP_TOKEN.replace(chr(92)*2,chr(92),1).encode(),1),1,"red"),
        lambda:classify_node(tap_old.replace(b"expected 3 numbers",b"expected 4 numbers",1),1,"red"),
        lambda:classify_node(tap_old.replace(b'"errorClass":"TypeError"',b'"errorClass":"TypeError\\x"',1),1,"red"),
        lambda:classify_node(tap_old.replace(OLD_ERROR_TAP_TOKEN.encode(),
            (OLD_ERROR_TAP_TOKEN+","+OLD_ERROR_TAP_TOKEN).encode(),1),1,"red"),
        lambda:classify_node(new.replace(b'"case":"restore",',b'"case":"restore",'+OLD_ERROR_TAP_TOKEN.encode()+b',',1),0,"green"),
        lambda:classify_types(types.replace(b"TS2345",b"TS2339"),2,"red"),
        lambda:classify_types(types+types,2,"red"),
        lambda:classify_types(b"warning",0,"green"),
    ]
    for i, probe in enumerate(negatives):
        try:probe()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("pure negative passed "+str(i))
    print("SYNTHETIC ONLY: 5 positive / 21 negative parser controls")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--kind",choices=("node","types"))
    p.add_argument("--mode",choices=tuple(STATUS))
    p.add_argument("--log",type=Path)
    p.add_argument("--exit",dest="exit_file",type=Path)
    p.add_argument("--stderr",type=Path)
    p.add_argument("--receipt",type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    require(all((a.kind,a.mode,a.log,a.exit_file,a.stderr,a.receipt)),"kind/mode/log/exit/stderr/receipt required")
    require(a.stderr.read_bytes()==b"","separate actual stderr not empty")
    raw=a.log.read_bytes();rc=read_exit(a.exit_file)
    result=(classify_node if a.kind=="node" else classify_types)(raw,rc,a.mode)
    result["stderrSha256"]=sha(b"");result["stderrBytes"]=0;result["exitSha256"]=sha(a.exit_file.read_bytes())
    require(not a.receipt.exists(),"refuse overwrite actual receipt")
    a.receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result["classification"])

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError) as exc:
        print("R64 inconclusive / rejected: "+str(exc),file=sys.stderr);sys.exit(1)
