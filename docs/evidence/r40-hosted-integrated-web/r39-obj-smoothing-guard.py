import json,math,re,sys
from pathlib import Path

TARGET="r39_obj_smoothing_material_seam"
POS=["r39_control_obj_same_batch_smoothing_and_material_source","r39_control_obj_off_and_distinct_smoothing_groups_stay_hard","r39_control_obj_authored_normals_and_mesh_boundaries","r39_control_obj_uv_color_and_exact_budget","r39_control_obj_authored_smooth_stage_and_glb_reference"]
RED={"r39_desired_obj_smooth_across_material_switch":"material-switch","r39_desired_obj_smooth_across_repeated_material":"repeated-material","r39_desired_obj_smooth_across_uv_color_material_seam":"uv-color-seam","r39_desired_obj_smooth_facade_stage":"facade-stage","r39_desired_obj_smooth_exported_glb":"export-glb"}
NAMES=set(POS)|set(RED)
HARD=[[0,0,1],[0,0,1],[0,1,0],[0,1,0]]
WANT=[0,math.sqrt(.5),math.sqrt(.5)]

def require(value,reason):
    if not value:
        raise ValueError(reason)

def exact_names(rows,names):
    n=[row[0] for row in rows]
    return len(n)==len(names) and len(set(n))==len(names) and set(n)==set(names)

def valid_reference(value):
    return isinstance(value,list) and len(value)==4 and all(
        isinstance(v,list) and len(v)==3 and all(
            type(x) in (float,int) and math.isfinite(x) and abs(x-y)<1e-6
            for x,y in zip(v,WANT)) for v in value)

def classify_native(log,rc):
    try:
        require(rc in (0,101),"unexpected native exit")
        require(len(re.findall(r"(?m)^\s*Running tests/"+TARGET+r"\.rs \([^\n]+\)\s*$",log))==1,"exact native harness")
        require(len(re.findall(r"(?m)^running 10 tests\s*$",log))==1,"ten native tests")
        rows=re.findall(r"(?m)^test (\w+) \.\.\. (ok|FAILED|ignored)\s*$",log)
        require(exact_names(rows,NAMES),"exact ten distinct native rows")
        states=dict(rows)
        require(all(states[n]=="ok" for n in POS),"five positive controls")
        require("could not compile" not in log and not re.search(r"(?m)^error(?:\[E\d+\])?: (?!test failed, to rerun pass `-p tria --test "+TARGET+r"`\s*$)",log),"no compile/setup error")
        require(log.count("test result: ")==1,"one native harness summary")
        if rc==0:
            require(all(v=="ok" for v in states.values()) and log.count("test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;")==1 and "panicked at " not in log,"exact ten native no-gap")
            return {"status":"observed_no_gap","exit":rc,"rows":rows}
        require(all(states[n]=="FAILED" for n in RED),"five intended target failures")
        require(log.count("test result: FAILED. 5 passed; 5 failed; 0 ignored; 0 measured; 0 filtered out;")==1,"exact red summary")
        require(log.count("panicked at ")==5,"five target panics only")
        blocks=re.findall(r"(?ms)^---- (r39_desired_obj_\w+) stdout ----\s*\n(.*?)(?=^---- r39_desired_obj_\w+ stdout ----|^failures:\s*$|\Z)",log)
        require(exact_names(blocks,RED),"exact five named target failure blocks")
        observations=[]
        for name,block in blocks:
            route=RED[name]
            require(len(re.findall(r"(?m)^thread '"+re.escape(name)+r"'[^\r\n]* panicked at crates/tria/tests/"+TARGET+r"\.rs:\d+:\d+:\s*$",block))==1,name+" exact fixture panic site")
            pattern=r"(?m)^R39_OBJ_SMOOTHING/"+re.escape(route)+r": actual=(\[[^\n]+\]); reference=(\[[^\n]+\])\s*$"
            hits=re.findall(pattern,block)
            require(len(hits)==1,name+" exact comparison marker")
            actual,reference=map(json.loads,hits[0])
            require(isinstance(actual,list) and len(actual)==4 and all(
                isinstance(v,list) and len(v)==3 and all(type(x) in (int,float) and math.isfinite(x) for x in v)
                for v in actual) and actual==HARD,name+" exact +Z/+Y hard normals")
            require(valid_reference(reference),name+" independent analytic same-batch reference")
            observations.append({"test":name,"route":route,"actual":actual,"reference":reference})
        failures=re.findall(r"(?m)^ {4}(r39_desired_obj_\w+)\s*$",log)
        require(len(failures)==5 and set(failures)==set(RED),"exact native target failure list")
        require(log.count("error: test failed, to rerun pass `-p tria --test "+TARGET+"`")==1,"exact Cargo failure footer")
        return {"status":"confirmed_guarded_red","exit":rc,"rows":rows,"observations":observations}
    except Exception as error:
        return {"status":"inconclusive","exit":rc,"reason":str(error)}

def self_test():
    header=f"    Running tests/{TARGET}.rs (target/debug/deps/{TARGET}-fixture)\n\nrunning 10 tests\n"
    all_ok=header+"".join(f"test {n} ... ok\n" for n in POS+list(RED))
    all_ok+="\ntest result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
    red=header+"".join(f"test {n} ... ok\n" for n in POS)+"".join(f"test {n} ... FAILED\n" for n in RED)
    red+="\nfailures:\n\n"
    for n,route in RED.items():
        red+=f"---- {n} stdout ----\n\nthread '{n}' (1) panicked at crates/tria/tests/{TARGET}.rs:100:5:\n"
        red+=f"R39_OBJ_SMOOTHING/{route}: actual={json.dumps(HARD)}; reference={json.dumps([WANT]*4)}\n"
    red+="\nfailures:\n"+"".join(f"    {n}\n" for n in RED)
    red+=f"\ntest result: FAILED. 5 passed; 5 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\nerror: test failed, to rerun pass `-p tria --test {TARGET}`\n"
    cases=[
        ("expected guarded red",red,101,"confirmed_guarded_red"),
        ("expected no gap",all_ok,0,"observed_no_gap"),
        ("wrong exit",red,1,"inconclusive"),
        ("positive failure",red.replace(f"test {POS[0]} ... ok",f"test {POS[0]} ... FAILED"),101,"inconclusive"),
        ("unknown error",red+"error: build failed\n",101,"inconclusive"),
        ("wrong route",red.replace("R39_OBJ_SMOOTHING/material-switch:", "R39_OBJ_SMOOTHING/other:"),101,"inconclusive"),
        ("wrong actual",red.replace(json.dumps(HARD),json.dumps([[0,0,1]]*4),1),101,"inconclusive"),
        ("wrong analytic reference",red.replace(json.dumps([WANT]*4),json.dumps(HARD),1),101,"inconclusive"),
        ("wrong panic path",red.replace(f"crates/tria/tests/{TARGET}.rs:100:5","crates/tria/src/import.rs:100:5",1),101,"inconclusive"),
        ("duplicate row",red.replace(f"test {POS[0]} ... ok",f"test {POS[0]} ... ok\ntest {POS[0]} ... ok"),101,"inconclusive"),
        ("unexpected failed no-gap",all_ok.replace(f"test {POS[0]} ... ok",f"test {POS[0]} ... FAILED"),0,"inconclusive"),
        ("compile output",f"error[E0308]: mismatched types\nerror: could not compile `tria` (test \"{TARGET}\")\n",101,"inconclusive"),
    ]
    for name,log,rc,want in cases:
        actual=classify_native(log,rc)
        assert actual["status"]==want,(name,actual,want)
    return {"scope":"pure synthetic classifier controls only; no native test runtime","passed":len(cases),"cases":[c[0] for c in cases]}

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        print(json.dumps(self_test(),indent=2))
    else:
        log=Path(sys.argv[1]).read_text()
        rc=int(Path(sys.argv[2]).read_text())
        result=classify_native(log,rc)
        print(json.dumps(result,indent=2))
        sys.exit(0 if result["status"] in ("confirmed_guarded_red","observed_no_gap") else 1)
