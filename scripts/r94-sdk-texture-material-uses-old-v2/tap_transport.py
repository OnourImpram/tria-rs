#!/usr/bin/env python3
"""Scoped lossless Node TAP reporter decoding for R94's two control scene JSON fields.
No fixture changes, no generalized escape repair, no raw evidence replacement.
"""
import hashlib,json
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
PREFIX=b"# R94_TEXTURE_USES_WEB "
BEGIN=b',"json":"'
END=b'","oldRemoveCount":'
ENTRIES=("CPU","GPU-capable CPU")
def need(v,m):
    if not v:raise ValueError(m)
def strict_json(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate projected JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def project(raw):
    lines=raw.splitlines(keepends=True);projected=[];inverse=[];edits=[];marker_count=0
    for i,line in enumerate(lines):
        if not line.startswith(PREFIX):
            projected.append(line);inverse.append(line);continue
        marker_count+=1
        expected=[entry for entry in ENTRIES if line.startswith(PREFIX+b'{"entry":"'+entry.encode()+b'","case":"control","gold":')]
        if not expected:
            need(b'"case":"control"'not in line and b'\\' not in line,"other R94 marker not a control transport")
            projected.append(line);inverse.append(line);continue
        need(len(expected)==1 and len(edits)<2 and expected[0]==ENTRIES[len(edits)],"two ordered genuine R94 control marker entries")
        need(line.endswith(b'\n')and len(line)<65536 and line.count(BEGIN)==line.count(END)==1,"complete unsplit exact scoped TAP control marker")
        lo=line.index(BEGIN)+len(BEGIN);hi=line.index(END,lo);escaped=line[lo:hi]
        need(b'\\' not in line[:lo]and b'\\' not in line[hi:] and escaped.count(b'\\')==480 and escaped.count(b'\\\\')==240,"exact old healthy embedded JSON reporter escape cardinality; no other escapes")
        restored=escaped.replace(b'\\\\',b'\\')
        need(restored.replace(b'\\',b'\\\\')==escaped and escaped.count(b'\\')==2*restored.count(b'\\')==480,"literal lossless paired-backslash inverse only inside scene JSON field")
        new=line[:lo]+restored+line[hi:]
        obj=strict_json(new[len(PREFIX):])
        need(obj["entry"]==expected[0] and obj["case"]=="control" and isinstance(strict_json(obj["gold"]["json"]),dict) and (json.dumps(obj,separators=(",",":"),ensure_ascii=False)+"\n").encode()==new[len(PREFIX):],"exact original logical marker structure and canonical compact bytes")
        inv=new[:lo]+restored.replace(b'\\',b'\\\\')+new[lo+len(restored):]
        need(inv==line,"exact complete original TAP line inverse")
        projected.append(new);inverse.append(inv)
        edits.append(dict(entry=expected[0],line=i+1,before=M(line),after=M(new),embeddedFieldBefore=M(escaped),embeddedFieldAfter=M(restored),pairedBackslashes=240,inverseExact=True))
    need(marker_count==8 and len(edits)==2 and b''.join(inverse)==raw,"exact eight current marker rows, two scoped inverse edits; all other TAP bytes literal")
    normalized=b''.join(projected)
    need(len(raw)-len(normalized)==480,"exact only 480 duplicated reporter backslash bytes removed")
    return normalized,dict(scope="R94 Node TAP two complete control marker embedded JSON reporter escapes only",originalRaw=M(raw),projectedGuardInput=M(normalized),edits=edits,otherRawBytesLiteral=True,inverseExact=True,markerCount=8,notSplitOrTruncated=True)
def receipt(g,raw,rc,mode,prior=None):
    normalized,proof=project(raw)
    q=g["node"](normalized,rc,mode,prior)
    need(dict(bytes=q["rawBytes"],sha256=q["rawSha256"])==proof["projectedGuardInput"],"frozen guard evaluated exact projected input")
    # Original actual raw stdout remains untouched in the owner evidence.
    q["rawBytes"]=len(raw);q["rawSha256"]=H(raw)
    q["tapProjection"]=proof
    return q
