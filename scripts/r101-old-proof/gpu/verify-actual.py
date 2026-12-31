#!/usr/bin/env python3
"""Strict independent audit of frozen R101 raw actual software Vulkan evidence."""
import argparse,hashlib,json,pathlib,re
def need(ok,what):
    if not ok: raise AssertionError(what)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(b):return {"bytes":len(b),"sha256":sha(b)}
def exact_rows(log, pattern, want):
    rows=[line.strip() for line in log.splitlines() if re.search(pattern,line)]
    need(len(rows)==want,(pattern,len(rows),want))
    return rows

p=argparse.ArgumentParser()
p.add_argument("--evidence",required=True)
p.add_argument("--phases",required=True)
p.add_argument("--expect",choices=["old","desired"],required=True)
p.add_argument("--exit",type=int,required=True)
p.add_argument("--receipt",required=True)
args=p.parse_args(); base=pathlib.Path(args.evidence)
manifest=pathlib.Path(args.phases).read_bytes()
need(sha(manifest)=="a192d78cbea1afaf0d2e44ed7e0f62562943bc04a44752b25504ed74444db4ae","frozen phase oracle")
plan=json.loads(manifest);need(len(plan["phases"])==33 and plan["rowBytes"]==64 and plan["mirrorCap"]==2097152,"frozen contract")
log_bytes=(base/"actual.log").read_bytes();log=log_bytes.decode("utf-8","strict")
metadata=json.loads((base/"metadata.json").read_bytes())
need(metadata["parent"]=="04604566bb3818e2dc8721cf27d21734ddabc000","exact accepted parent")
need(metadata["baseTree"]=="067aa0537c9001a71e2251ed8ae2c8a498906c2a","exact accepted parent tree")
need(re.fullmatch("[0-9a-f]{40}",metadata["commit"]) is not None and re.fullmatch("[0-9a-f]{40}",metadata["tree"]) is not None,"actual proof identity")
if args.expect=="old":
    need(metadata["tree"]=="34348c7094e089c809130b720e2f0e62984bb5ce","exact old test-only proof tree")
    need(metadata["oldPatchSha256"]=="b026a9f9b62f0d636bcf3c5b424f69aa3576df95719e8af4a542f9ae357207e8","old observer/fixture patch pin")
    need(args.exit==101,"old expected test failure only")
    need(log.count("R101 redundant native Full skin palette uploads")==1,"sole frozen old red")
    need(re.search(r"test result: FAILED\. 0 passed; 1 failed;",log) is not None,"actual old result")
    need(re.search(r"left: 42\s+right: 0",log) is not None,"actual old 42 desired differences")
else:
    need(args.exit==0,"desired actual exit00")
    need(re.search(r"test result: ok\. 1 passed; 0 failed;",log) is not None,"actual desired test result")
need(len(re.findall(r"running 1 test",log))==1,"one actual isolated test")
need(len(re.findall(r"thread .* panicked at",log))==(1 if args.expect=="old" else 0),"no unrelated panic")
need("could not compile" not in log and "did not run" not in log,"not compile failure/skip")
files={}
rawdir=base/"raw"
def get(name):
    f=rawdir/name;need(f.is_file() and not f.is_symlink(),("missing original raw",name))
    need(name not in files,("duplicate consumption",name))
    b=f.read_bytes();files[name]=pin(b);return b
count=0;modereports={}
want_old=args.expect=="old"
for mode,samples in [("full1",1),("full4",4)]:
    for role in ("candidate","reference"):
        row=exact_rows(log,r"R101_SKIN_ADAPTER mode="+mode+r" role="+role+r" ",1)[0]
        need("tier=WebGpuFull" in row and "samples="+str(samples)+" " in row and "llvmpipe" in row.lower() and "device_type: Cpu" in row and "backend: Vulkan" in row,("actual adapter samples",row))
    prior_capacity=0; replay=None;total=0;calls=0;unresolved=0;refbytes=0;results=[]
    for phase in plan["phases"]:
        n=phase["name"];cap=phase["capacity"];expect=phase["old"] if want_old else phase["desired"]
        ref=get(f"{mode}-{n}-reference.upload");need(pin(ref)=={"bytes":phase["tableBytes"],"sha256":phase["tableSha256"]},("independent expected reference active table",mode,n))
        rb=get(f"{mode}-{n}-reference.rgba");need(len(rb)==256*128*4 and sha(rb)==phase["expectedRgbaSha256"],("independent reference image",mode,n))
        act=get(f"{mode}-{n}-candidate.upload");need(pin(act)=={"bytes":expect["bytes"],"sha256":expect["sha256"]},("candidate write call payload exact",mode,n))
        off=expect["offset"];need(off%64==0 and len(act)%64==0 and off+len(act)<=len(ref)<=cap,("aligned in bounds",mode,n))
        if prior_capacity!=cap:
            replay=bytearray([0xcd])*cap;prior_capacity=cap
            need(off==0 and len(act)==len(ref),"complete initialization upon replacement")
        need(replay is not None,"allocated replay")
        need(act==ref[off:off+len(act)],("actual queue payload reference span",mode,n))
        replay[off:off+len(act)]=act;need(replay[:len(ref)]==ref,("complete exact current active prefix replay",mode,n))
        image=phase["candidateImage"]
        if image:
            got=get(f"{mode}-{n}-candidate.rgba")
            need(got==rb,("actual candidate vs independently exact reference image",mode,n))
            need(sha(got)==phase["expectedRgbaSha256"],("analytic candidate image",mode,n))
        for role,exp,img in [("candidate",expect,image),("reference",phase["old"],True)]:
            row=f"R101_SKIN_ROW mode={mode} phase={n} role={role} calls={exp['calls']} offset={exp['offset']} bytes={exp['bytes']} capacity={cap} image={str(img).lower()} table_exact=true"
            need(len(exact_rows(log,re.escape(row),1))==1,"actual trace")
        if phase["fault"] in ("typed","backend"):
            row=f"R101_SKIN_ABORT mode={mode} phase={n} typed={str(phase['fault']=='typed').lower()} real_backend={str(phase['fault']=='backend').lower()} consumed_once=true writes=1"
            exact_rows(log,re.escape(row),1)
        if phase["fault"]=="portable":
            need(get(f"{mode}-portable-denial-candidate.upload")==b"","real nonfinite palette preflight zero writes")
            exact_rows(log,re.escape(f"R101_SKIN_PORTABLE mode={mode} nonfinite_palette=true typed_frame=true writes=0"),1)
        counts=expect["calls"];calls+=counts;total+=len(act);refbytes+=len(ref)
        differs=expect["calls"]!=phase["desired"]["calls"] or expect["offset"]!=phase["desired"]["offset"] or expect["bytes"]!=phase["desired"]["bytes"]
        unresolved+=int(differs)
        results.append({"phase":n,"rows":len(ref)//64,"capacity":cap,"observed_from_trace":{"calls":counts,"offset":off,**pin(act)},"oracle":phase["desired"],"reference":pin(ref),"image":pin(rb) if image else None,"actualAbort":phase["fault"] if not image else None})
    need((calls,total,refbytes,unresolved)==((33,19726528,19726528,21) if want_old else (18,10293760,19726528,0)),("actual mode totals",mode))
    exact_rows(log,re.escape(f"R101_SKIN_MODE mode={mode} phases=33 unresolved={unresolved} calls={calls} bytes={total} reference_bytes={refbytes} raw=131"),1)
    count+=unresolved
    modereports[mode]={"calls":calls,"bytes":total,"referenceBytes":refbytes,"unresolved":unresolved,"results":results}
need(len(exact_rows(log,r"R101_SKIN_ROW ",132))==132,"all actual role traces")
need(all(f.is_file() and not f.is_symlink() for f in rawdir.iterdir()),"no alternate raw directory")
need(len(files)==262 and set(files)=={f.name for f in rawdir.iterdir()},"exact full raw inventory")
exact_rows(log,re.escape(f"R101_SKIN_DONE phase={'legacy' if want_old else 'desired'} modes=2 targets=42 unresolved={count} raw=262"),1)
out={"classification":"strict_old_red_with_positive_actual_queue_and_readback" if want_old else "strict_corrected_actual_queue_and_readback","source":metadata,"actualLog":pin(log_bytes),"exit":args.exit,"frozenPhases":pin(manifest),"rawFiles":files,"modes":modereports,"scope":"Software llvmpipe CPU Vulkan only; queue-call payload bytes and actual readback, no performance timings or physical VRAM claims. Trace replay is host reconstruction, independent analytic pixels are actual GPU-path readback."}
pathlib.Path(args.receipt).write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print(out["classification"],"262 actual raw files, both modes, unresolved",count)

