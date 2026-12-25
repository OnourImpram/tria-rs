#!/usr/bin/env python3
"""Independent optional-uniform A/B verifier; exact isolated source, native entries, unchanged plain post, images and timing."""
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

spec=importlib.util.spec_from_file_location("prior_ab",Path(__file__).with_name("verify-tria-ab.py"))
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
BASE="16ed53518b31250be406da5680cdd9f526a06573"
BASE_TREE="9c1ba5f8693c975ee67ea269545d5cc5356db778"
BASELINE_ACCEPTED=True  # exact accepted R47 main
SCOPE_PATH="scripts/tria-optional-uniform-ab-scope.json"
SCOPE_SHA="395170c7089a58233cf47aa0956f6b00bb6c19b68c855672edd8da065905333a"
W,H=v.W,v.H
VARIANTS=v.VARIANTS
OUTPUTS={"rgba8unorm","bgra8unorm","rgba8unorm-srgb","bgra8unorm-srgb"}


def draw_guard(raw,variant,n,device):
    assert raw["calls"]==2 and raw["counts"]==[1] and raw["unknown"]==0 and len(raw["draws"])==2
    assert device["format"] in OUTPUTS
    a,b=raw["draws"];scene_format=a["colorTargets"][0]
    assert scene_format in {"rgba16float","rgba8unorm"}
    common={"first":0,"firstInstance":0,"topology":"triangle-list","samples":1,"deviceId":device["deviceId"]}
    assert variant in ("baseline","candidate")
    vertex,fragment,label=("vs_unlit_opaque_untextured_static","fs_unlit_opaque_untextured_static","Tria static untextured opaque unlit cull")
    post="fs_post_linear_plain" if device["format"].endswith("-srgb") else "fs_post_linear_plain_encode"
    ea={"method":"drawIndexed","count":36,"instances":n,"baseVertex":0,**common,"vertexEntry":vertex,"fragmentEntry":fragment,"colorTargets":[scene_format]}
    eb={"method":"draw","count":3,"instances":1,**common,"vertexEntry":"vs_fullscreen","fragmentEntry":post,"colorTargets":[device["format"]]}
    assert a["pipelineLabel"] in (None,label)
    assert b["pipelineLabel"] in (None,"Tria Post plain linear -> target")
    assert {k:x for k,x in a.items() if k!="pipelineLabel"}==ea and {k:x for k,x in b.items() if k!="pipelineLabel"}==eb
    return {"sceneVertexEntry":vertex,"sceneEntry":fragment,"postEntry":post,"sceneFormat":scene_format,"outputFormat":device["format"],
            "sceneTriangles":n*12,"outputTriangles":1,"sceneDrawCalls":1,"outputDrawCalls":1}



OPTIONAL=(("Tria CustomFrameUniformV5",112),("Tria SplatViewportV5",16),
          ("Tria ParticleCamera plain",96),("Tria ParticleCamera textured",96),("Tria SsaoUniformV4",160))
REQUIRED=(("Tria GlobalsV5",272),("Tria CsmUniformV5",1600),("Tria IblUniformV5",192))

def queue_guard(raw,variant):
    assert variant in ("baseline","candidate")
    assert set(raw)=={"actualNativeContext","sameConfiguredDevice","restored","events","errors"}
    assert raw["actualNativeContext"] is raw["sameConfiguredDevice"] is raw["restored"] is True
    assert raw["errors"]==[] and isinstance(raw["events"],list)
    writes=raw["events"][:-1]
    assert raw["events"][-1]=={"kind":"submit","commands":1} and len(writes)>=3
    known=dict(OPTIONAL+REQUIRED);optional=[];required=[];other=[]
    keys={"kind","label","bufferSize","usage","offset","dataOffset","sourceBytes","bytes"}
    def integer(x):return type(x) is int
    for w in writes:
        assert w["kind"]=="write" and type(w["label"]) is str
        assert set(w)==(keys|({"data"} if w["label"] in known else set()))
        assert all(integer(w[k]) for k in ("bufferSize","usage","offset","dataOffset","sourceBytes","bytes"))
        assert w["offset"]>=0 and w["offset"]%4==0 and w["dataOffset"]==0
        assert w["bytes"]>0 and w["bytes"]%4==0 and w["sourceBytes"]==w["bytes"]
        assert w["offset"]+w["bytes"]<=w["bufferSize"] and w["usage"]&8
        if w["label"] in known:
            assert w["bufferSize"]==w["bytes"]==known[w["label"]] and w["offset"]==0 and w["usage"]==72
            assert type(w["data"]) is list and len(w["data"])==w["bytes"] and all(integer(x) and 0<=x<=255 for x in w["data"])
        if w["label"] in dict(OPTIONAL):optional.append(w)
        else:
            other.append(w)
            if w["label"] in dict(REQUIRED):required.append(w)
    assert tuple((w["label"],w["bytes"]) for w in required)==REQUIRED
    assert tuple((w["label"],w["bytes"]) for w in optional)==(OPTIONAL if variant=="baseline" else ())
    data=bytes(required[0]["data"]);f=lambda b,k:struct.unpack_from("<f",b,k)[0]
    assert tuple(f(data,k) for k in (128,132,136,140,248,252))==(0,0,3,0,W,H)
    if variant=="baseline":
        c,s,p,t,a=(bytes(w["data"]) for w in optional)
        assert tuple(f(c,k) for k in (64,68,72,76))==(0,0,3,0)
        assert (f(s,0),f(s,4))==(W,H) and struct.unpack_from("<I",p,76)==(0,) and struct.unpack_from("<I",t,76)==(1,)
        assert (f(a,128),f(a,144),f(a,148))==(.5,W,H)
        assert all(b[:64]==data[:64] for b in (c,p,t,a))
    return {"optionalCalls":len(optional),"optionalBytes":sum(w["bytes"] for w in optional),
            "nativeWriteCalls":len(writes),"nativeWriteBytes":sum(w["bytes"] for w in writes),"otherWrites":other}

def queue_pair(a,b):
    assert (a["optionalCalls"],a["optionalBytes"],b["optionalCalls"],b["optionalBytes"])==(5,480,0,0)
    assert a["nativeWriteCalls"]-b["nativeWriteCalls"]==5 and a["nativeWriteBytes"]-b["nativeWriteBytes"]==480
    assert a["otherWrites"]==b["otherWrites"]

def source_scope(base,target,candidate,receipt):
    def git(root,*args):return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    assert Path(__file__).resolve().parent.parent==target.resolve() and git(base,"rev-parse","HEAD^{tree}")==BASE_TREE
    raw=(target/SCOPE_PATH).read_bytes();assert v.digest(raw)==SCOPE_SHA
    scope=json.loads(raw)
    delta=subprocess.check_output(["git","diff","--no-renames","--no-ext-diff","--no-textconv","--name-status",BASE,candidate,"--"],cwd=target)
    rows=delta.decode("utf-8").splitlines()
    required={p["path"]:("A" if p["old"] is None else "M") for p in scope["product"]}
    required.update({p:"A" for p in scope["harness"]})
    required.update({p:"M" for p in scope["requiredGenerated"]+scope["metadata"]})
    optional={p:"M" for p in scope["optionalGenerated"]+scope["optionalMetadata"]}
    seen={}
    for row in rows:
        status,p=row.split("\t")
        assert p not in seen and (required|optional).get(p)==status
        assert git(target,"ls-tree","HEAD","--",p).startswith("100644 blob ")
        if status=="M":assert git(base,"ls-tree","HEAD","--",p).startswith("100644 blob ")
        seen[p]=status
    assert all(seen.get(p)==s for p,s in required.items())
    for p in scope["product"]:
        a,b=base/p["path"],target/p["path"]
        assert (not a.exists() if p["old"] is None else a.is_file() and not a.is_symlink() and v.digest(a.read_bytes())==p["old"])
        assert b.is_file() and not b.is_symlink() and v.digest(b.read_bytes())==p["new"]
    assert receipt=={"ownerPatchSha256":scope["ownerPatchSha256"],"ownerSourceBase":scope["ownerSourceBase"],"paths":len(rows),"scopeSha256":SCOPE_SHA,"deltaSha256":v.digest(delta),"rows":rows}

def source_verify(variant,roots,receipt,candidate):
    root=roots[variant];revision=BASE if variant=="baseline" else candidate
    def git(*args):return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    assert git("rev-parse","HEAD")==receipt["revision"]==revision and git("rev-parse","HEAD^{tree}")==receipt["tree"]
    assert not git("status","--porcelain","--untracked-files=no")
    pkg="packages/tria-web"
    paths=set(git("ls-files",pkg+"/src",pkg+"/tsconfig.json",pkg+"/package.json",pkg+"/wasm",pkg+"/examples").splitlines())
    assert paths==set(receipt["sourceFiles"])
    for path,row in receipt["sourceFiles"].items():
        f=root/path;assert f.is_file() and not f.is_symlink()
        body=f.read_bytes();assert row=={"bytes":len(body),"sha256":v.digest(body)}
    # Independently require the exact tracked compiler input subset copied into
    # identical relative private layouts; retain all 30 exact emitted files.
    compile_inputs={p:x for p,x in receipt["sourceFiles"].items() if p in (pkg+"/package.json",pkg+"/tsconfig.json") or p.startswith(pkg+"/src/") or (p.startswith(pkg+"/wasm/") and p.endswith(".d.ts"))}
    assert receipt["compileInputs"]==compile_inputs
    assert len(compile_inputs)==16 and len(receipt["emitted"])==30
    binding_raw=(root/pkg/"wasm/BUILD_BINDING.json").read_bytes();binding=json.loads(binding_raw)
    assert binding["mode"]=="fresh_build"
    assert len(binding["inputs"]["files"])==(215 if variant=="baseline" else 216) and len(binding["outputs"])==11
    assert receipt["binding"]=={"sha256":v.digest(binding_raw),"inputCount":len(binding["inputs"]["files"]),"outputCount":len(binding["outputs"]),"outputs":binding["outputs"]}
    for path,expected in {**binding["inputs"]["files"],**binding["outputs"]}.items():assert v.digest((root/path).read_bytes())==expected
    for path,row in receipt["served"].items():
        assert path.startswith("/"+pkg+"/")
        key=path[1:]
        if key.startswith(pkg+"/dist/"):assert row==receipt["emitted"][key[len(pkg)+1:]]
        else:assert row==receipt["sourceFiles"][key]


def main(argv):
    assert BASELINE_ACCEPTED, "optional-uniform A/B draft: accepted R47 baseline pin required"
    directory,base,target,candidate,output=map(Path,argv);candidate=str(candidate)
    raw=(directory/"tria-optional-uniform-ab.json").read_bytes();report=json.loads(raw)
    assert report["schema"]==1 and report["experiment"]=="optional-uniform-r48" and report["status"]=="VERIFIED"
    assert report["viewport"]=={"width":W,"height":H,"samples":1,"devicePixelRatio":1}
    assert report["config"]=={"sides":[16,32],"warmBlocks":2,"warmPasses":1,"blocks":2,"passes":3}
    profile=report["browser"]
    assert profile["requestedProfile"]=="software-vulkan-headful" and profile["mode"]=="headful-x11" and profile["browserVersion"]
    assert report["tools"]=={"typescript":"6.0.2","playwright":"1.62.1"}
    roots={"baseline":base,"candidate":target}
    source_scope(base,target,candidate,report["sourceScope"])
    for variant in VARIANTS:source_verify(variant,roots,report["variants"][variant],candidate)
    assert report["variants"]["baseline"]["emitted"]==report["variants"]["candidate"]["emitted"]
    assert set(report["harness"])=={"scripts/benchmark-tria-optional-uniform-ab.mjs","scripts/tria-optional-uniform-ab-gate.mjs",SCOPE_PATH,"scripts/tria-ab-gate.mjs","scripts/same-scene-browser.mjs","scripts/same-scene-gate.mjs","scripts/same-scene-observers.mjs","scripts/browser-launch.cjs"}
    for path,h in report["harness"].items():assert v.digest((target/path).read_bytes())==h
    for filename in ("same-scene.html","same-scene.mjs","same-scene-page.mjs"):
        key="packages/tria-web/examples/"+filename
        assert report["variants"]["baseline"]["sourceFiles"][key]==report["variants"]["candidate"]["sourceFiles"][key]
    seen={"tria-optional-uniform-ab.json"}
    def read(e):
        name=e["file"];assert Path(name).name==name and name not in seen
        seen.add(name);p=directory/name;assert p.is_file() and not p.is_symlink()
        body=p.read_bytes();assert len(body)==e["bytes"] and v.digest(body)==e["sha256"];return body
    results=[]
    assert [w["side"] for w in report["workloads"]]==[16,32]
    for item in report["workloads"]:
        side=item["side"];n=side*side
        assert item["instances"]==n and item["triangles"]==12*n and item["status"]=="VERIFIED" and item["fixtureSha256"]==v.FIXTURE_SHA[side]
        refs={};cpu={};scenes={};images={};formats={};entries={};queues={}
        for variant in VARIANTS:
            route=item[variant];c=route["cpu"];cpu[variant]=read(c["rgba"])
            assert v.png_rgba(read(c["png"]))==cpu[variant]
            scenes[variant]=read(c["scene"])
            assert c["telemetry"]["nodes"]==c["telemetry"]["draws"]==n and c["telemetry"]["triangles"]==12*n
            fg,counts=v.inspect(cpu[variant],side);assert c["visual"]["foreground"]==fg and c["visual"]["paletteCounts"]==counts
            assert route["setup"]["backend"]=="webgpu" and route["setup"]["reused"] is False
            served=report["variants"][variant]["served"]
            for row in route["received"]:assert row["status"]==200 and {"bytes":row["bytes"],"sha256":row["sha256"]}==served[row["path"]]
            for name in ("examples/same-scene.html","examples/same-scene.mjs","examples/same-scene-page.mjs","dist/gpu.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_gpu_bg.wasm"):
                assert "/packages/tria-web/"+name in {r["path"] for r in route["received"]}
            refs[variant]=route["pre"]["device"]
            for phase in ("pre","post"):
                pic=route[phase];dev=pic["device"];v.verify_device(dev,refs[variant],profile)
                assert pic["stats"]==v.stats(n) and pic["screenshotPhysical"]==[W,H]
                draw=draw_guard(pic["sampleEvidence"],variant,n,dev);assert draw==pic["nativeDrawAccounting"]
                assert dev["adapter"]["vendor"]=="google" and dev["adapter"]["architecture"]=="swiftshader" and dev["adapter"]["isFallbackAdapter"] is True
                queue=queue_guard(pic["optionalUniformTrace"],variant);assert queue==pic["optionalUniformAccounting"]
                queues[(variant,phase)]=queue
                formats[(variant,phase)]=(draw["sceneFormat"],draw["outputFormat"])
                entries[(variant,phase)]=(draw["sceneVertexEntry"],draw["sceneEntry"],draw["postEntry"])
                body=read(pic["rgba"]);assert v.png_rgba(read(pic["png"]))==body
                fg,counts=v.inspect(body,side);assert pic["visual"]["foreground"]==fg and pic["visual"]["paletteCounts"]==counts
                v.same(v.pair(cpu[variant],body),pic["pairedCpu"]);images[(variant,phase)]=body
        assert len(set(formats.values()))==1
        assert entries[("baseline","pre")]==entries[("baseline","post")] and entries[("candidate","pre")]==entries[("candidate","post")]
        assert entries[("baseline","pre")]==entries[("candidate","pre")]
        for variant in VARIANTS:assert queues[(variant,"pre")]==queues[(variant,"post")]
        queue_pair(queues[("baseline","pre")],queues[("candidate","pre")])
        queue_pair(queues[("baseline","post")],queues[("candidate","post")])
        assert cpu["baseline"]==cpu["candidate"] and scenes["baseline"]==scenes["candidate"]
        assert all(body==images[("baseline","pre")] for body in images.values())
        for k in ("adapter","format","features"):assert refs["baseline"][k]==refs["candidate"][k]
        for variant in VARIANTS:v.timing_row(item["first"][variant],1,refs[variant],profile,n)
        v.schedule(item["warm"],1,refs,profile,n);v.schedule(item["measured"],3,refs,profile,n)
        summary=v.summarize(item["measured"])
        summary["blocks"]=[{"block":b,**v.summarize(item["measured"][b*4:b*4+4])} for b in range(2)]
        v.same(summary,item["summary"])
        results.append({"side":side,"rgbaSha256":v.digest(images[("baseline","pre")]),"cpuSha256":v.digest(cpu["baseline"]),
                        "nativeTargets":list(formats[("baseline","pre")]),"baselineSceneEntries":list(entries[("baseline","pre")][:2]),
                        "candidateSceneEntries":list(entries[("candidate","pre")][:2]),"unchangedPostEntry":entries[("baseline","pre")][2],"nativeQueue":{k:{x:n for x,n in queues[(k,"pre")].items() if x!="otherWrites"} for k in VARIANTS},"summary":summary})
    assert seen=={p.name for p in directory.iterdir()} and len(seen)==29
    output.write_text(json.dumps({"verified":True,"experiment":"optional-uniform-r48","reportSha256":v.digest(raw),
      "images":12,"rgba":12,"scenes":4,"workloads":results},indent=2)+"\n")
    print("Independent exact optional-uniform A/B native queue and unchanged scene/targets/post, images, timings and isolated source verified.")


if __name__=="__main__":
    if len(sys.argv)!=6:raise SystemExit("verify-tria-optional-uniform-ab.py RESULT_DIR BASELINE_ROOT CANDIDATE_ROOT CANDIDATE_SHA RECEIPT")
    main(sys.argv[1:])
