#!/usr/bin/env python3
"""Exact archive-only R99 V2 branch TAP transport supplement; never changes raw or frozen guard."""
import hashlib,json,re
PP=b'# R99_BRANCH_WEB_BYTES ';SP=b'R99_BRANCH_WEB_BYTES '
F1=dict(bytes=22733,sha256='ab36f9b94a4848fb9c5aaebd553fe7c4e8dd424ccc4254519f99c0dab42c1edd')
F2=dict(bytes=1939,sha256='8a7a4d80180ae76bfc408fc6660856e06639e777e85a784c719cf654fbd2c9e5')
JOIN=dict(bytes=24669,sha256='98d0ebd9542347096a971684ca29a335c92522e164084dacff52254d6d5b581b')
ROW=dict(bytes=24645,sha256='bc0adfd7fa1928f48e2a5eded25b72f8bf26ba2e726d2214325b200612ddc9d3')
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
D=lambda v:H(json.dumps(v,sort_keys=True,separators=(',',':')).encode())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate JSON key');d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
SOURCE=dict(bytes=3686902,sha256='07d972948fb2d3de676344c433c73eb61fed22cae50ae760a9a051a0546b2370')
BLOCK=dict(bytes=225168,sha256='264d6b534fc5f01454903652e0f1ca07af482ed0edcbd21f987aea83f883b970')
def payloads(raw,tap):
    prefix=b'# 'if tap else b''
    out=[]
    for tag,count in ((b'R99_BRANCH_WEB ',8),(b'R99_BRANCH_WEB_BYTES ',25)):
        stem=prefix+tag;v=[x[len(stem):]for x in raw.splitlines()if x.startswith(stem)]
        need(len(v)==count,'exact marker count '+tag.decode());out.append(v)
    return out
def project(raw,source):
    need(type(raw)is bytes and type(source)is bytes and M(raw)==BLOCK and M(source)==SOURCE,'exact immutable actual V2 complete block and full original source')
    lines=raw.splitlines(keepends=True);need(len(lines)>28 and lines[26].startswith(PP) and lines[27].startswith(b'# ') and lines[28].startswith(b'# R99_BRANCH_WEB '),'exact observed adjacent continuation position and next logical descriptor')
    a,b=lines[26:28];need(M(a)==F1 and M(b)==F2 and a.endswith(b'\n')and b.endswith(b'\n')and b'\r' not in a+b,'exact original physical fragments')
    try:load(a[len(PP):-1])
    except json.JSONDecodeError as e:need(e.msg=='Unterminated string starting at'and e.pos==66,'exact first frozen parse refusal')
    else:raise ValueError('complete line cannot be projected')
    suffix=b[2:-1];need(bool(re.fullmatch(rb'[0-9a-f]+"\}',suffix))and len(suffix)==1936,'exact adjacent final hex string continuation only')
    joined=a[:-1]+b[2:];need(M(joined)==JOIN and M(joined[len(PP):-1])==ROW,'literal complete observed row')
    row=load(joined[len(PP):-1]);need(set(row)=={'entry','kind','label','hex'}and [row[k]for k in ('entry','kind','label')]==['GPU-capable CPU','branch','reload'],'same exact own schema and row identity')
    need(M(bytes.fromhex(row['hex']))==dict(bytes=12288,sha256='9a42486fb4cb09a782a683fcb998ca64d45ac169123eec160b0fd0e06a9b1094'),'literal actual wire')
    projected=b''.join(lines[:26]+[joined]+lines[28:]);before=len(a)-1;rebuilt=joined[:before]+b'\n'+b'# '+joined[before:]
    need(rebuilt==a+b and b''.join(lines[:26])+rebuilt+b''.join(lines[28:])==raw,'strict byte inverse original raw')
    need(payloads(projected,True)==payloads(source,False),'all eight logical and 25 physical literal to actual full source')
    return projected,dict(originalBlock=M(raw),projectedBlock=M(projected),originalFragments=[F1,F2],joined=JOIN,sourcePhysicalPayload=ROW,
        sourceGlobalLine=1784,installedGlobalLines=[5232,5233],blockLines=[27,28],removedTransportBytes=3,inverseExact=True,
        exactOneIncompletePhysicalRow=True,entry=row['entry'],kind=row['kind'],label=row['label'],wire=M(bytes.fromhex(row['hex'])))
