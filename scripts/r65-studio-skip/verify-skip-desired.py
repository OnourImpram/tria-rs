"""Independent desired-only R65 same-node and native focus verifier.

The formal V5/V6 baseline comparator remains separate. This supplemental
proof uses the exact same current built Studio, actual host and prior raw
desired run; no synthetic DOM or GPU availability promise.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import argparse, importlib.util, json, subprocess

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("formal_skip",HERE/"verify-skip.py")
formal=importlib.util.module_from_spec(spec)
spec.loader.exec_module(formal)
SCOPE="Actual single native Studio bypass identity, sequential focus and external control focus retention"
FILES=("scripts/r65-studio-skip/skip-desired-browser.cjs","scripts/r65-studio-skip/verify-skip-desired.py")
SKIP=formal.SKIP

def pair(data):return {"bytes":len(data),"sha256":sha256(data).hexdigest()}

def active(a,id,tag,visible):
    formal.keys(a,("id","tag","focusVisible","documentHasFocus"))
    assert (a["id"],a["tag"])==(id,tag) and a["documentHasFocus"] is True
    assert type(a["focusVisible"]) is bool and (visible is None or a["focusVisible"] is visible)

def placement(a,cpu_adjacent,focused):
    formal.keys(a,("same","count","tag","type","text","parent","beforeHeader","afterCPU","hidden","position","opacity","pointerEvents","clipPath"))
    assert a["same"] is True and type(a["count"]) is int and a["count"]==1
    assert a["tag"]=="BUTTON" and a["type"]=="button" and a["text"]=="Skip to viewport"
    assert a["parent"]==("viewport" if cpu_adjacent else "BODY")
    assert a["beforeHeader"] is (not cpu_adjacent) and a["afterCPU"] is cpu_adjacent
    assert a["hidden"] is False and a["position"]=="fixed"
    assert a["opacity"]==("1" if focused else "0") and a["pointerEvents"]==("auto" if focused else "none")
    # Canonical equivalent serialization of the one explicit collapsed inset.
    assert a["clipPath"]=="none" if focused else a["clipPath"] in ("inset(50%)","inset(50% 50% 50% 50%)")

def shot(a,addr,id,tag,adjacent,focus_visible=None,skip_focused=False):
    formal.keys(a,("address","active","placement"))
    assert a["address"]==addr
    active(a["active"],id,tag,focus_visible)
    placement(a["placement"],adjacent,skip_focused)

def external(e,addr,adjacent,id,name):
    formal.keys(e,("canvas","pointer","beforeEngine","afterEngine","backend","frame"))
    assert e["canvas"] in ("cpu","gpu") and e["beforeEngine"] in ("cpu","auto")
    assert e["afterEngine"]=="cpu"
    shot(e["pointer"],addr,"viewport","DIV",adjacent)
    shot(e["backend"],addr,"engine","SELECT",adjacent)
    formal.frame(e["frame"],id,name)

def check_route(r,spec,cold):
    label,view,w,h,entry,slug,frag,id,name,key=spec
    keys=("label","w","h","cold","supportsMoveBefore","initial","external")
    if not cold:keys+=("key","first","header","returned","viewport","afterViewport","backViewport")
    formal.keys(r,keys)
    assert (r["label"],r["w"],r["h"])==(label,w,h)
    assert r["cold"] is cold and type(r["supportsMoveBefore"]) is bool
    a=r["initial"]["address"]
    formal.addr(a,formal.PREFIX+"studio/","?scene="+slug+"&keep=opaque%20value",frag)
    initial_adjacent=frag=="#cpu"
    shot(r["initial"],a,"","BODY",initial_adjacent)
    if cold:
        assert initial_adjacent
        external(r["external"],a,True,id,name)
    else:
        assert r["key"]==key
        for k,focus_id,tag in (("first",SKIP,"BUTTON"),("header","home-link","A"),("returned",SKIP,"BUTTON"),
                              ("viewport","viewport","DIV"),("afterViewport","play","BUTTON"),("backViewport","viewport","DIV")):
            shot(r[k],a,focus_id,tag,False,True,focus_id==SKIP)
        external(r["external"],a,False,id,name)
    return {"route":label,"view":view,"coldExternal":cold,"initialCpuAdjacency":initial_adjacent,
            "oneOriginalNode":True,"nativeTabAndShiftTab":not cold,"nativeActivation":key if not cold else None,
            "viewportAndPlaySequence":not cold,"pointerFocusRetained":True,"backendFocusRetained":True,
            "actualCPUFrame":evidence_frame(r["external"]["frame"]),"exactAddress":True,
            "supportsMoveBefore":r["supportsMoveBefore"]}

def evidence_frame(f):return {"scene":f["scene"],"w":f["w"],"h":f["h"],"sha256":f["rgbaSha256"],"uniqueColors":f["uniqueColors"]}

def inspect(raw,prior_bytes,runner_exit,base_exit):
    assert runner_exit==base_exit==0
    prior=json.loads(prior_bytes);formal_result=formal.inspect(prior_bytes,base_exit)
    assert formal_result["classification"]=="observed_no_gap" and formal_result["allExact"]
    r=json.loads(raw)
    formal.keys(r,("schema","scope","source","baseRaw","files","playwright","browser","routes","coldExternal","signals"))
    assert r["schema"]=="tria-r65-studio-skip-desired-v1" and r["scope"]==SCOPE
    assert r["source"]==prior["source"] and r["baseRaw"]==pair(prior_bytes)
    assert r["playwright"]==prior["playwright"] and r["browser"]==prior["browser"]
    assert r["signals"]=={"errors":[],"external":[],"http":[]}
    assert set(r["files"])==set(FILES)
    for p in r["files"].values():formal.keys(p,("bytes","sha256"));assert type(p["bytes"]) is int and p["bytes"]>0 and formal.SHA(p["sha256"])
    assert len(r["routes"])==4 and len(r["coldExternal"])==2
    routes=[check_route(x,s,False) for x,s in zip(r["routes"],formal.ROUTES,strict=True)]
    cold=[check_route(x,s,True) for x,s in zip(r["coldExternal"],formal.ROUTES[:2],strict=True)]
    return {"scope":SCOPE,"classification":"confirmed_actual_single_node_and_retained_focus","allExact":True,"source":r["source"],"files":r["files"],
            "baseRaw":r["baseRaw"],"raw":pair(raw),"previousFormalDesired":True,"routes":routes,"coldExternal":cold,
            "browser":r["browser"],"playwright":r["playwright"],"signals":r["signals"]}

def self_test():
    # Independent pure checks of the supplemental desired-only lane; no browser claim.
    def make(spec,cold):
        l,view,w,h,entry,slug,frag,id,name,key=spec
        addr={"path":"/tria-rs/studio/","search":"?scene="+slug+"&keep=opaque%20value","hash":frag,"historyLength":2,"navigationEntries":1,"timeOrigin":7.0}
        def s(name,tag,adj=False,visible=True):
            focus=name==SKIP
            return {"address":deepcopy(addr),"active":{"id":name,"tag":tag,"focusVisible":visible,"documentHasFocus":True},
                    "placement":{"same":True,"count":1,"tag":"BUTTON","type":"button","text":"Skip to viewport",
                                 "parent":"viewport" if adj else "BODY","beforeHeader":not adj,"afterCPU":adj,
                                 "hidden":False,"position":"fixed","opacity":"1" if focus else "0","pointerEvents":"auto" if focus else "none","clipPath":"none" if focus else "inset(50%)"}}
        r={"label":l,"w":w,"h":h,"cold":cold,"supportsMoveBefore":True,"initial":s("","BODY",frag=="#cpu",False),
           "external":{"canvas":"cpu","pointer":s("viewport","DIV",cold),"beforeEngine":"cpu","afterEngine":"cpu","backend":s("engine","SELECT",cold),
                       "frame":{"scene":id,"serial":1,"backend":"CPU · Rust/WASM","name":name,"w":100,"h":100,"uniqueColors":60,"rgbaSha256":"a"*64}}}
        if not cold:
            r.update(key=key,first=s(SKIP,"BUTTON"),header=s("home-link","A"),returned=s(SKIP,"BUTTON"),viewport=s("viewport","DIV"),
                     afterViewport=s("play","BUTTON"),backViewport=s("viewport","DIV"))
        return r
    for s in formal.ROUTES:assert check_route(make(s,False),s,False)["oneOriginalNode"]
    for s in formal.ROUTES[:2]:assert check_route(make(s,True),s,True)["pointerFocusRetained"]
    def reject(f,cold=False):
        s=formal.ROUTES[0];r=make(s,cold);f(r)
        try:check_route(r,s,cold)
        except (AssertionError,KeyError,ValueError,TypeError):return
        raise AssertionError("Malformed supplemental desired proof accepted")
    reject(lambda r:r["initial"]["placement"].update(afterCPU=False))
    reject(lambda r:r["first"]["placement"].update(same=False))
    reject(lambda r:r["first"]["placement"].update(count=2))
    reject(lambda r:r["first"]["active"].update(focusVisible=False))
    reject(lambda r:r["first"]["placement"].update(parent="viewport"))
    reject(lambda r:r["header"]["active"].update(id="viewport"))
    reject(lambda r:r["returned"]["placement"].update(opacity="0"))
    reject(lambda r:r["viewport"]["active"].update(id=SKIP))
    reject(lambda r:r["afterViewport"]["active"].update(id=SKIP))
    reject(lambda r:r["backViewport"]["active"].update(id=SKIP))
    reject(lambda r:r["backViewport"]["address"].update(hash="#viewport"))
    reject(lambda r:r["external"]["pointer"]["active"].update(id=SKIP))
    reject(lambda r:r["external"]["backend"]["active"].update(id=SKIP))
    reject(lambda r:r["external"]["frame"].update(uniqueColors=1))
    reject(lambda r:r["external"]["pointer"]["placement"].update(beforeHeader=True),True)
    reject(lambda r:r["external"]["backend"]["placement"].update(same=False),True)
    print("Parser-only supplemental desired checks: six exact routes; sixteen malformed observations rejected. No actual browser claim.")

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true")
    for n in ("raw","runner-exit","base-raw","base-runner-exit","test-source","build-source","pages","binding","expected-host"):p.add_argument("--"+n,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    assert all(getattr(a,n.replace("-","_")) is not None for n in ("raw","runner-exit","base-raw","base-runner-exit","test-source","build-source","pages","binding","expected-host"))
    base_raw=a.base_raw.read_bytes();raw=a.raw.read_bytes();expected=json.loads(a.expected_host.read_bytes())
    assert a.runner_exit.read_bytes()==a.base_runner_exit.read_bytes()==b"0\n"
    result=inspect(raw,base_raw,0,0)
    assert formal.verify_source(base_raw,a.test_source,a.build_source,a.pages,a.binding,expected,"desired")==result["source"]
    for n,pin in result["files"].items():
        b=(a.test_source/n).read_bytes()
        assert b==subprocess.check_output(["git","-C",str(a.test_source),"show","HEAD:"+n]) and pair(b)==pin,n
    print(json.dumps(result,indent=2))

if __name__=="__main__":main()
