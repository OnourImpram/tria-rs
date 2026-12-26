#!/usr/bin/env python3
"""Strict actual R74 native display capture old/desired, independent RGBA oracle."""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:{"bytes":len(b),"sha256":H(b)}
def need(v,m):
    if not v:raise AssertionError(m)
def canon(v):return H(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
WHITE=(255,255,255,255);SENT=(255,0,255,255)
A=((255,0,0,255),(0,255,0,255),(0,0,255,255),(137,99,207,255))
B=((207,137,99,255),(0,255,255,255),(255,255,0,255),(255,0,255,255))
LEGACY="r74_display_capture_legacy_host_copy"
DESIRED="r74_display_capture_direct_monitor_and_atomic_rejections"
API=((9,"capture_display"),(10,"render_with_display_maps"))
def source(p):
    return bytes(c for y in range(8) for x in range(8) for c in p[int(x>=4)+2*int(y>=4)])
def monitor(a,b):
    return bytes(c for y in range(16) for x in range(48) for c in (
        WHITE if 16<=x<32 or (x<16 and a is None) or (x>=32 and b is None)
        else (a if x<16 else b)[int(x%16>=8)+2*int(y>=8)]))
def expected(mode):
    files={};markers=[]
    def adapter(scope,tier="WebGpuFull",samples=1,fmt="Rgba8UnormSrgb"):
        markers.append(f"R74_CAPTURE_ADAPTER scope={scope} tier={tier} samples={samples} format={fmt}")
    def image(name,w,h,b):
        need(len(b)==w*h*4,name);files[name+".rgba"]=b
        markers.append(f"R74_CAPTURE_IMAGE case={name} width={w} height={h} bytes={len(b)} exact=true")
    def m(name,a=A,b=B):image(name,48,16,monitor(a,b))
    def sent(name,w=48,h=16):image(name,w,h,bytes(SENT)*w*h)
    if mode=="legacy":
        adapter("legacy-full1")
        image("legacy-source-a",8,8,source(A));image("legacy-source-b",8,8,source(B))
        m("legacy-monitor");m("legacy-unbound",None,None);sent("legacy-sentinel")
        markers.append("R74_CAPTURE_LEGACY host_copy=true texture_uploads=2 complete=5")
        need((len(files),sum(map(len,files.values())),len(markers))==(5,9728,7),"legacy literal inventory")
    else:
        adapter("desired-full1")
        m("direct-cold");m("direct-warm");m("direct-swapped",B,A);m("direct-after-clear")
        sent("ordinary-resize",24,24);m("direct-after-resize");m("direct-empty",None,None)
        adapter("foreign-full1");sent("sentinel-before")
        for n in ("duplicate","index","hidden","authored-map","selected","frame","owner"):sent("reject-"+n)
        markers.append("R74_CAPTURE_SOURCE_REJECTIONS zero=true excessive=true effects=true")
        m("direct-after-rejections")
        for scope,tier,samples,fmt in (("full4","WebGpuFull",4,"Rgba8UnormSrgb"),("tier1","WebGl2Downlevel",1,"Rgba8UnormSrgb"),("plain-unorm","WebGpuFull",1,"Rgba8Unorm")):
            adapter(scope,tier,samples,fmt);sent("mode-"+scope+"-ordinary",8,8)
            markers.append(f"R74_CAPTURE_DENIED_MODE scope={scope} typed=true")
        markers.append("R74_CAPTURE_DESIRED direct_texture_uploads=0 retained=true atomic=7 invalid_sources=3 unsupported_modes=3 complete=19")
        need((len(files),sum(map(len,files.values())),len(markers))==(19,49152,29),"desired literal inventory")
    return files,markers
def unique(pairs):
    d=dict(pairs);need(len(d)==len(pairs),"duplicate json key");return d
def compile_check(raw,err,code,mode):
    need(code==(101 if mode=="old" else 0),"actual API compile exit")
    rows=[json.loads(l,object_pairs_hook=unique) for l in raw.decode().splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":mode!="old"},"exact actual build terminal")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    diagnostics=[]
    if mode=="old":
        coded=[m for m in errors if m.get("code") is not None];other=[m for m in errors if m.get("code") is None]
        need(len(coded)==2 and all(m["code"]["code"]=="E0599" for m in coded),"exact two missing native methods")
        need(not other or len(other)==1 and other[0]["message"]=="aborting due to 2 previous errors","unrelated uncoded error")
        for m in coded:
            spans=[x for x in m["spans"] if x["is_primary"]]
            need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("tests/r74_display_capture_api.rs") and spans[0]["line_start"]==spans[0]["line_end"] and "Renderer" in m["message"],"exact frozen native API owner")
            name=re.search(r"no method named `([a-z_]+)`",m["message"]);need(name is not None,"missing method name")
            diagnostics.append({"line":spans[0]["line_start"],"method":name[1],"code":"E0599","message":m["message"],"file":spans[0]["file_name"]})
        diagnostics.sort(key=lambda x:x["line"])
        need(tuple((x["line"],x["method"]) for x in diagnostics)==API,"exact independent absence probe spans")
        stderr=err.decode()
        need(re.search(r'could not compile (`tria-wgpu`|"tria-wgpu") \(test (`r74_display_capture_api`|"r74_display_capture_api")\)',stderr) is not None and not re.search(r"^error(?!: could not compile)",stderr,re.M),"ordinary selected compile denial, not setup")
    else:need(not errors and not re.search(r"^error",err.decode(),re.M),"actual API success")
    return {"rc":code,"diagnostics":diagnostics,"jsonl":row(raw),"stderr":row(err)}
def runtime(bank,log,code,mode):
    want,marks=expected(mode);test=LEGACY if mode=="legacy" else DESIRED
    need(code==0 and set(bank)==set(want) and bank==want,"all actual native full literal RGBA bytes")
    need(log.count("test "+test+" ... ")==1 and len(re.findall(r"(?m)^running 1 test\s*$",log))==1 and "error[E" not in log and "panicked at" not in log,"selected actual native test, no failure")
    need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"exact actual selected terminal")
    observed=[];adapters=[]
    for l in log.splitlines():
        if "R74_CAPTURE_" not in l:continue
        match=re.fullmatch(r"(?:test "+re.escape(test)+r" \.\.\. )?(R74_CAPTURE_.+)",l)
        need(match is not None,"exact marker framing");value=match[1]
        if value.startswith("R74_CAPTURE_ADAPTER "):
            m=re.fullmatch(r"(R74_CAPTURE_ADAPTER scope=[a-z0-9-]+ tier=\w+ samples=\d+ format=\w+) (AdapterInfo \{.+\})",value)
            need(m is not None and "llvmpipe" in m[2].lower() and "backend: Vulkan" in m[2] and "device_type: Cpu" in m[2],"actual Vulkan llvmpipe device")
            observed.append(m[1]);adapters.append(value)
        else:observed.append(value)
    need(observed==marks,"all exact ordered actual marker rows")
    raw={n:row(b) for n,b in sorted(bank.items())}
    return {"actual_exit":0,"raw_count":len(raw),"raw_bytes":sum(map(len,bank.values())),"raw":raw,
            "raw_canonical_sha256":canon(raw),"marker_sha256":H("\n".join(observed).encode()),"markers":len(observed),"adapters":adapters}
def read_run(root,mode):
    d=root/mode;files={p.name:p.read_bytes() for p in (d/"raw").iterdir() if p.is_file()}
    need(len(files)==len(list((d/"raw").iterdir())),"exclusive raw files")
    return runtime(files,(d/"run.log").read_text(),int((d/"run.exit").read_text()),mode)
def audit(root,mode,prior=None):
    results={}
    for p in ("debug","release"):
        d=root/p
        results[p]={"legacy":read_run(d,"legacy"),"api":compile_check((d/"api.jsonl").read_bytes(),(d/"api.stderr").read_bytes(),int((d/"api.exit").read_text()),mode)}
        if mode=="corrected":results[p]["desired"]=read_run(d,"desired")
    for lane in ("legacy",) if mode=="old" else ("legacy","desired"):
        a=root/"debug"/lane/"raw";b=root/"release"/lane/"raw"
        need({p.name for p in a.iterdir()}=={p.name for p in b.iterdir()} and all(p.read_bytes()==(b/p.name).read_bytes() for p in a.iterdir()),"complete debug/release direct raw equality")
    out={"classification":"actual_old_positive_copy_and_guarded_missing_display_capture_api" if mode=="old" else "actual_corrected_direct_native_display_capture_and_exact_legacy",
         "mode":mode,"complete_legacy_raw":10,"complete_legacy_bytes":19456,"profiles_whole_byte_exact":True,"profiles":results}
    if mode=="corrected":
        need(prior is not None,"immutable actual old receipt required");old_bytes=prior.read_bytes();old=json.loads(old_bytes)
        need(old["classification"]=="actual_old_positive_copy_and_guarded_missing_display_capture_api" and old["mode"]=="old" and old["complete_legacy_raw"]==10 and old["profiles_whole_byte_exact"],"actual historical admitted baseline")
        for p in ("debug","release"):
            need(old["profiles"][p]["api"]["rc"]==101 and [(x["line"],x["method"]) for x in old["profiles"][p]["api"]["diagnostics"]]==list(API),"historical missing API evidence")
            need(old["profiles"][p]["legacy"]["raw"]==results[p]["legacy"]["raw"] and old["profiles"][p]["legacy"]["marker_sha256"]==results[p]["legacy"]["marker_sha256"],"exact retained old full RGBA")
            legacy=results[p]["legacy"]["raw"];desired=results[p]["desired"]["raw"]
            for key in ("direct-cold","direct-warm","direct-after-clear","direct-after-resize","direct-after-rejections"):
                need(desired[key+".rgba"]==legacy["legacy-monitor.rgba"],"actual no-stage monitor equivalent to retained host copy")
            need(desired["direct-empty.rgba"]==legacy["legacy-unbound.rgba"],"empty bindings exact ordinary")
            for n in ("sentinel-before","reject-duplicate","reject-index","reject-hidden","reject-authored-map","reject-selected","reject-frame","reject-owner"):
                need(desired[n+".rgba"]==legacy["legacy-sentinel.rgba"],"actual full target unchanged after denied operation")
        out.update({"old_receipt":row(old_bytes),"complete_desired_raw":38,"complete_desired_bytes":98304,"all_legacy_raw_retained":True})
    return out
def self_test():
    def synthetic_runtime(mode):
        bank,marks=expected(mode);test=LEGACY if mode=="legacy" else DESIRED
        actual=[s+' AdapterInfo { name: "llvmpipe", device_type: Cpu, backend: Vulkan }' if s.startswith("R74_CAPTURE_ADAPTER ") else s for s in marks]
        log="running 1 test\ntest "+test+" ... "+"\n".join(actual)+"\nok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
        return bank,log
    def diagnostic(line,name):
        return {"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":f"no method named `{name}` found for mutable reference `&mut Renderer` in the current scope","spans":[{"file_name":"tests/r74_display_capture_api.rs","line_start":line,"line_end":line,"is_primary":True}]}}
    old=b"\n".join(json.dumps(x).encode() for x in [*[diagnostic(l,n) for l,n in API],{"reason":"build-finished","success":False}])+b"\n"
    err=b"error: could not compile `tria-wgpu` (test `r74_display_capture_api`) due to 2 previous errors\n"
    need(compile_check(old,err,101,"old")["rc"]==101,"synthetic old missing method")
    good=b'{"reason":"build-finished","success":true}\n'
    need(compile_check(good,b"",0,"corrected")["rc"]==0,"synthetic corrected API")
    for mode in ("legacy","desired"):
        bank,log=synthetic_runtime(mode);runtime(bank,log,0,mode)
        checks=[(dict(bank),log.replace("backend: Vulkan","backend: Gl"),0),(dict(bank),log,101),(dict(bank),log.replace("exact=true","exact=false",1),0)]
        bad=dict(bank);n=next(iter(bad));b=bad[n];bad[n]=bytes([b[0]^1])+b[1:];checks.append((bad,log,0))
        for b,l,c in checks:
            try:runtime(b,l,c,mode);raise RuntimeError("bad runtime accepted")
            except AssertionError:pass
    for raw,stderr,rc,m in ((old.replace(b"E0599",b"E0308"),err,101,"old"),(old,err,0,"old"),(old.replace(b"capture_display",b"wrong"),err,101,"old"),(old,err+b"error: unrelated\n",101,"old"),(good,b"",101,"corrected")):
        try:compile_check(raw,stderr,rc,m);raise RuntimeError("bad compile accepted")
        except AssertionError:pass
    print("Parser-only: four positive controls and thirteen malformed observations rejected. No native runtime claim.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["old","corrected"]);p.add_argument("--root",type=P);p.add_argument("--old-receipt",type=P);p.add_argument("--out",type=P);p.add_argument("--self-test",action="store_true");a=p.parse_args()
    if a.self_test:self_test();return
    need(a.mode and a.root and a.out,"actual proof arguments");r=audit(a.root,a.mode,a.old_receipt);a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(r["classification"])
if __name__=="__main__":main()
