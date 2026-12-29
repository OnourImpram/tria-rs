#!/usr/bin/env python3
"""Lossless, bounded Node TAP comment continuation for two PCD healthy markers.

Only the reporter transport is decoded; the canonical fixture, actual assertions,
all eight raw marker schemas, and frozen guard remain unchanged. Original stdout
is retained by the owner runner, and the receipt separates raw and decoded bytes.
"""
import hashlib,json,re
MARK=b"# R89_PCD_EXPORT_WEB "
LIMIT=65538  # Node TAP comment prefix plus its 65536-byte text fragment.
TAIL=re.compile(rb'[0-9a-f]+","glb":"[0-9a-f]+"}')
HEX=re.compile(rb"[0-9a-f]+")
M=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def need(v,m):
    if not v:raise ValueError(m)
def unique(items):
    d={}
    for k,v in items:need(k not in d,"duplicate JSON field "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def decode(raw):
    # Actual old reporter output uses LF. Keep every other original line
    # literally; only remove the one LF and '# ' boundary per split marker.
    need(raw.endswith(b"\n") and b"\r"not in raw,"exact LF TAP byte stream")
    rows=raw.split(b"\n");out=[];joins=[];i=0
    while i<len(rows):
        l=rows[i]
        if l.startswith(MARK):
            need(len(l)<=LIMIT,"unexpected oversized reporter comment")
            if len(l)==LIMIT:
                head=l[len(MARK):]
                # Only known large healthy RGBA/GLB marker may be split.
                need(head.startswith(b'{"entry":')and b'"case":"healthy"'in head and head.count(b'"frame":"')==1 and b',"glb":"'not in head,"only exact healthy frame field continuation")
                frag=head.split(b'"frame":"',1)[1]
                need(HEX.fullmatch(frag) is not None and len(frag)<61440,"exact first contiguous partial RGBA hex")
                need(i+1<len(rows) and rows[i+1].startswith(b"# "),"immediate TAP continuation prefix")
                next_line=rows[i+1];tail=next_line[2:]
                need(2<len(next_line)<LIMIT and TAIL.fullmatch(tail)is not None,"exact single adjacent RGBA/GLB continuation")
                whole=head+tail;v=load(whole)
                need(v.get("case")=="healthy" and v.get("entry")in ("CPU","GPU-capable CPU") and isinstance(v.get("frame"),str)and len(v["frame"])==61440 and HEX.fullmatch(v["frame"].encode())is not None and isinstance(v.get("glb"),str)and HEX.fullmatch(v["glb"].encode())is not None,"full reconstructed exact healthy field shape")
                joined=MARK+whole
                joins.append(dict(entry=v["entry"],sourceLine=i+1,continuationLine=i+2,first=M(l+b"\n"),tail=M(next_line+b"\n"),decoded=M(joined+b"\n")))
                out.append(joined);i+=2;continue
        # A second independent continuation or an orphan is never skipped.
        if l.startswith(b"# "):need(TAIL.fullmatch(l[2:])is None,"orphan or duplicate TAP continuation")
        out.append(l);i+=1
    need(len(joins)in (0,2)and (not joins or [x["entry"]for x in joins]==["CPU","GPU-capable CPU"]),"exact two distinct route continuations or no split")
    decoded=b"\n".join(out)
    need(len(raw)-len(decoded)==3*len(joins),"lossless boundary removal only")
    return decoded,dict(schema="R89 exact TAP reporter continuation v1",raw=M(raw),decoded=M(decoded),joins=joins)
def replay_web(g,raw,stderr,rc,phase):
    decoded,transport=decode(raw)
    v=g["web"](decoded.decode(),stderr.decode(),rc,phase)
    need(v["stdout"]==transport["decoded"],"literal frozen guard replay bytes")
    # Preserve exact actual stdout provenance; label the decoded view.
    v["stdout"]=transport["raw"];v["transport"]=transport
    return v
def pure_negative_controls(g,raw,stderr,rc):
    v=replay_web(g,raw,stderr,rc,"old");need(len(v["transport"]["joins"])==2,"genuine observed split positive")
    lines=raw.split(b"\n");i=next(k for k,l in enumerate(lines)if l.startswith(MARK)and len(l)==LIMIT);first,tail=lines[i:i+2]
    variants={}
    def rep(name,seq):variants[name]=b"\n".join(lines[:i]+seq+lines[i+2:])
    rep("nonadjacent",[first,b"# Subtest: interposed",tail])
    rep("wrong-prefix",[first,b"  "+tail[2:]])
    rep("truncated-tail",[first,tail[:-1]])
    rep("missing-tail",[first])
    rep("extra-continuation",[first,tail,tail])
    rep("arbitrary-comment",[first,b"# arbitrary data",tail])
    rep("malformed-hex-tail",[first,b"# z"+tail[3:]])
    rep("duplicate-marker",[first,tail,first,tail])
    rep("unexpected-schema",[first.replace(b'"case":"healthy"',b'"case":"another"',1),tail])
    first_bad=first.replace(b'"sha256":"a5f53b9a341afdc6ef190cc37ea1d6df8e6ddfdaacae232f82d71144f10551a6"',b'"sha256":"b5f53b9a341afdc6ef190cc37ea1d6df8e6ddfdaacae232f82d71144f10551a6"',1)
    need(first_bad!=first and len(first_bad)==len(first),"mutated supplied actual healthy frame digest")
    rep("unexpected-hash",[first_bad,tail])
    results={}
    for name,b in variants.items():
        try:replay_web(g,b,stderr,rc,"old")
        except (ValueError,KeyError,TypeError)as exc:results[name]=dict(denied=True,bytes=M(b),error=type(exc).__name__+": "+str(exc))
        else:raise ValueError("negative parser control accepted "+name)
    need(len(results)==10 and all(x["denied"]for x in results.values()),"all ten pure negative parser controls")
    return dict(classification="pure replay of actual original and synthetic transport mutations only",completed=10,mutations=results,positive=v)
