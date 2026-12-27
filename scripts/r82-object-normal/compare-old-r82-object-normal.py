#!/usr/bin/env python3
"""Join every current retained raw SHA to admitted previous actual bytes."""
import argparse
import hashlib
import json
import re
from pathlib import Path

OLD_SHA="4e442e6a1f90e531657535797aa62003b48f6a376d551d4c7812b815166f878f"
RECEIPT_SHA="e30372690e16ccfb9a7fce0d6edbd62c3b455b9191f2b30d260e535451ed8327"

def need(ok,message):
    if not ok:
        raise AssertionError(message)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def strict(raw):
    def unique(items):
        result={}
        for key,value in items:
            need(key not in result,"duplicate JSON key")
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique)

def pins(path):
    raw=path.read_bytes()
    need(sha(raw)==OLD_SHA,"admitted old pin file bytes")
    old=strict(raw)
    need(old["schema"]=="r82-object-normal-admitted-old-raw-v1" and old["independentReceiptSha256"]==RECEIPT_SHA,"admitted old independent receipt")
    host=old["actualOld"]
    need((host["run"],host["job"],host["artifact"],host["zipSha256"])==(52152602874,161266796161,17992792525,"359ff04db768adb24f59103aedd5cea8c8a914d1ffbeba8b935f311bcbf573f5"),"old provider identity")
    maps=old["rawSha256"]
    need(set(maps)=={"debug","release"} and maps["debug"]==maps["release"] and len(maps["debug"])==684 and old["rawCountBoth"]==1368 and old["profilesExact"] is True,"old exact profiles/raw inventory")
    return old

def check(old,new):
    need(new["schema"]=="r82-object-normal-proof-v1" and new["phase"]=="corrected","corrected frozen guard receipt")
    need(new["primaryRaw"]==888 and new["retainedRaw"]==1016 and new["allRaw"]==1904 and new["rawBytes"]==31195136 and new["profileAndWorkersExact"] is True,"corrected complete raw inventory")
    current=new["rawSha256"]; prior=old["rawSha256"]
    need(set(current)=={"debug","release"} and current["debug"]==current["release"] and len(current["debug"])==952,"corrected exact profile equality")
    extras={}
    for profile in ("debug","release"):
        for name,expected in prior[profile].items():
            need(current[profile].get(name)==expected,f"admitted old raw drift {profile}/{name}")
        difference=set(current[profile])-set(prior[profile])
        need(len(difference)==268,"new desired raw inventory per profile")
        need(all(n.startswith("object/desired-") or n.startswith("object/invalid-") for n in difference),"new desired scope only")
        need(all(re.fullmatch("[0-9a-f]{64}",current[profile][n]) for n in difference),"new desired SHA format")
        extras[profile]=sorted(difference)
    need(extras["debug"]==extras["release"],"identical desired names")
    return {"schema":"r82-object-normal-corrected-old-join-v1","oldPinSha256":OLD_SHA,"oldReceiptSha256":RECEIPT_SHA,"oldRun":52152602874,"oldJob":161266796161,"oldArtifact":17992792525,"retainedRawExact":1368,"desiredRaw":536,"allRaw":1904,"bothProfilesExact":True,"typedAtomicDenials":164,"oldCompleteRawSha256Exact":True}

def self_test(old):
    # Only a synthetic structural check, never a producer/runtime receipt.
    prior=old["rawSha256"]["debug"].copy()
    prior.update({f"object/desired-synthetic-{i}.rgba":"1"*64 for i in range(268)})
    good={"schema":"r82-object-normal-proof-v1","phase":"corrected","primaryRaw":888,"retainedRaw":1016,"allRaw":1904,"rawBytes":31195136,"profileAndWorkersExact":True,"rawSha256":{"debug":prior.copy(),"release":prior.copy()}}
    check(old,good)
    import copy
    for variant in range(4):
        bad=copy.deepcopy(good)
        name=next(iter(old["rawSha256"]["debug"]))
        if variant==0:
            bad["rawSha256"]["debug"][name]="f"*64
            bad["rawSha256"]["release"][name]="f"*64
        elif variant==1:
            del bad["rawSha256"]["debug"][name]
            del bad["rawSha256"]["release"][name]
        elif variant==2:
            bad["phase"]="old"
        else:
            bad["rawSha256"]["debug"]["object/desired-synthetic-1.rgba"]="2"*64
        try:
            check(old,bad)
        except AssertionError:
            continue
        raise AssertionError(f"corruption {variant} falsely admitted")
    print("R82 pure historical join self-test 1 structural + 4 corruptions; no runtime")

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--old",type=Path,required=True)
    ap.add_argument("--current",type=Path)
    ap.add_argument("--self-test",action="store_true")
    ns=ap.parse_args()
    old=pins(ns.old)
    if ns.self_test:
        self_test(old)
    else:
        need(ns.current is not None,"current actual guard receipt")
        result=check(old,strict(ns.current.read_bytes()))
        print(json.dumps(result,sort_keys=True,indent=2))
