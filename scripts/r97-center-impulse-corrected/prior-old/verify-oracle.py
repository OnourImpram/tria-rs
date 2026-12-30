#!/usr/bin/env python3
"""Replay independent test-only Fraction oracle, prove exact fixture and expected data."""
import hashlib,json,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def rec(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def strict(b):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,'duplicate oracle key '+k);out[k]=v
        return out
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def verify_oracle(fixture):
    e=(HERE/'expected.json').read_bytes()
    need(rec(e)==dict(bytes=42823,sha256='1922bb1879100432288d4edb18dbb3df09e7cb00fbaa70cf7f4396cdd4845ca2'),'frozen expectation')
    oracle=HERE/'oracle.py'
    need(rec(oracle.read_bytes())==dict(bytes=19975,sha256='ede5d7577d2d2d7336e59def7361bb7caa31c366c09775b5dee20986d978bb55'),'frozen Fraction source')
    obj=strict(subprocess.check_output([sys.executable,'-B',str(oracle)]))
    need(set(obj)=={'source','oracle'}and obj['oracle']==strict(e),'complete independent oracle values')
    actual=fixture.read_bytes()
    need(rec(actual)==dict(bytes=29088,sha256='2eb1947f4876c7cef45dfb7506799c8490a99767e8323b4e23bb34642d0bf452')and obj['source'].encode()==actual,'exact frozen source generated independently')
    return e
if __name__=='__main__':
    need(len(sys.argv)==2,'single frozen fixture path')
    sys.stdout.buffer.write(verify_oracle(Path(sys.argv[1])))
