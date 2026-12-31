#!/usr/bin/env python3
"""Join actual OLD and NEW R105 raw evidence; no product execution or fixture generation."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

PINS={
 "native":("c2650a83c00573df74d600387b06e3233e3509fb9e21875d005897a20e16adfe","2e7e82136b5e14c26f395a0a9704eccaa7508d1f240283c25df5ab9b9e3e51e6","05dadcc5b32719f32259f168c4bc31ca2ddfd5e87e51b0400acf4276eabcce97",92,57),
 "web":("1bc4fd3c19f8a86f25e7382682c2f79440896fc9f63c04fce654de7d7c60fa66","6b3297d123aa96560a53316edb389745d39a7acf03b57786aeea39042e8d92c6","74f41ee5f9179a0c357efef4917624b1606bdeeb143025c55d3521c712b01f8b",90,55),
}
ERR="invalid asset: invalid attribute component or normalization"
def sha(b):return hashlib.sha256(b).hexdigest()
def join(mode,old,new):
    oldsha,newsha,retainedsha,count,retainedcount=PINS[mode]
    assert sha(old)==oldsha
    assert sha(new)==newsha
    oldlines=old.splitlines();newlines=new.splitlines()
    assert len(oldlines)==len(newlines)==count
    retained=[];changed=0;seen=set()
    for a,b in zip(oldlines,newlines):
        ra=json.loads(a);rb=json.loads(b)
        assert ra["case"] not in seen;seen.add(ra["case"])
        if ra["status"]=="old-accept":
            assert ra["result"]["accepted"] is True
            if mode=="native":
                assert ra["result"]["old"] is True
                ra["result"]={"old":False,"accepted":False,"error":ERR}
            else:ra["result"]={"accepted":False,"error":"Error: "+ERR,"unchanged":True}
            assert json.dumps(ra,sort_keys=(mode=="native"),separators=(",",":"),ensure_ascii=False).encode()==b
            changed+=1
        else:
            assert a==b
            retained.append(b)
        assert ra==rb
    assert len(retained)==retainedcount and sha(b"\n".join(retained))==retainedsha
    assert changed==35
    assert Counter((json.loads(b)["status"],json.loads(b)["result"]["accepted"]) for b in newlines)=={("legal",True):35,("old-accept",False):35,("retained-denial",False):retainedcount-35}
    return {"mode":mode,"actualOldRows":count,"actualNewRows":count,"changedToTypedDenial":changed,"literalRetainedRows":retainedcount,"oldRawSha256":oldsha,"newRawSha256":newsha,"retainedRawSha256":retainedsha,"oldRawBytes":len(old),"newRawBytes":len(new)}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=PINS,required=True);p.add_argument("--old",type=Path,required=True);p.add_argument("--new",type=Path,required=True);p.add_argument("--receipt",type=Path);a=p.parse_args()
    result=join(a.mode,a.old.read_bytes(),a.new.read_bytes())
    line=json.dumps(result,sort_keys=True)+"\n"
    if a.receipt:a.receipt.write_text(line)
    print(line,end="")
