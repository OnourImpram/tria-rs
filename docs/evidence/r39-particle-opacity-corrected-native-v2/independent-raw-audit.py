import hashlib,io,json,pathlib,re,stat,sys,zipfile
spec=json.loads(sys.stdin.read());p=pathlib.Path(sys.argv[1]);kind=sys.argv[4]
raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest()
assert len(raw)==int(sys.argv[2]) and sha==sys.argv[3],(len(raw),sha)
def digest(b):return hashlib.sha256(b).hexdigest()
z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
names=z.namelist();assert len(names)==len(set(names))
for i in z.infolist():
    pth=pathlib.PurePosixPath(i.filename)
    assert not pth.is_absolute() and ".." not in pth.parts and "\\" not in i.filename
    assert stat.S_IFMT(i.external_attr>>16)==stat.S_IFREG
f={n:z.read(n) for n in names}
manifest={}
for l in f["SHA256SUMS"].decode().splitlines():
    h,n=l.split("  ",1);n=n.removeprefix("./")
    assert n not in manifest and re.fullmatch("[0-9a-f]{64}",h)
    manifest[n]=h
assert set(manifest)==set(f)-{"SHA256SUMS"} and all(digest(f[n])==h for n,h in manifest.items())
assert f["source.txt"].decode().splitlines()==[spec[k] for k in ("helper","helper_tree","source","source_tree","source_parent")]
assert f["helper-paths.txt"].decode().splitlines()==sorted([".github/workflows/ci.yml",".github/workflows/r39-corrected-native-v2.yml"])
assert f["source-pins.tsv"].decode()==spec["pins"]
assert f["source-paths.txt"].decode().splitlines()==sorted(l.split("\t")[4] for l in spec["pins"].splitlines())
assert f["renderer-mode.txt"].decode().strip()==kind
assert f["renderer-guard.py"].decode()==spec["guard"]
assert digest(f["renderer-guard.py"])=="ad26e864d3f3882bae802919a9d945f8d782ecdf03d45f120ae54c8c9dff16bb"
if kind=="gpu":
    env=f["vulkan-env.txt"].decode()
    driver=re.findall(r"(?m)^VK_DRIVER_FILES=(/usr/share/vulkan/icd\.d/lvp_icd[^/\n]*\.json)$",env)
    icd=re.findall(r"(?m)^VK_ICD_FILENAMES=(/usr/share/vulkan/icd\.d/lvp_icd[^/\n]*\.json)$",env)
    assert len(driver)==1 and driver==icd
    assert "TRIA_R39_REQUIRE_SOFTWARE_VULKAN=1\n" in env and "WGPU_BACKEND=vulkan\n" in env
else:
    assert "vulkan-env.txt" not in f
rc={n:int(f[n+".exit"].decode().strip()) if n+".exit" in f else None for n in spec["commands"][kind]}
log=f[kind+".log"].decode(errors="replace")
ns={"__name__":"independent_exact_guard"};exec(compile(f["renderer-guard.py"],"<exact archived guard>","exec"),ns)
result=None;error=None;receipt_exact=False;receipt_sha=None
try:
    result=ns["classify"](log,rc[kind],kind=="gpu")
except ValueError as err:
    error=str(err)
if result is not None:
    receipt=f[kind+"-classification.json"]
    assert (json.dumps(result,indent=2)+"\n").encode()==receipt
    receipt_exact=True;receipt_sha=digest(receipt)
else:
    assert kind+"-classification.json" not in f
def markers(s,prefix):return [re.sub(r"^test \w+ \.\.\. ","",l) for l in s.splitlines() if re.sub(r"^test \w+ \.\.\. ","",l).startswith(prefix)]
rows=markers(log,"R39_PARTICLE_ALPHA_")
if result is not None:
    assert len(rows)==(121 if kind=="gpu" else 40)
old=None;extra={}
for n in spec["commands"][kind][1:]:
    if rc[n] is None:
        assert n+".log" not in f
        continue
    text=f[n+".log"].decode(errors="replace")
    extra[n]={"rc":rc[n],"raw_sha256":digest(f[n+".log"]),"results":re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$",text)}
    if n=="r35-particles":
        ns={"__name__":"independent_exact_old_guard"}
        assert digest(spec["old_guard"].encode())==spec["old_guard_sha256"]
        exec(compile(spec["old_guard"],"<exact original R35 guard>","exec"),ns)
        old=ns["classify"](text,rc[n]);assert old["status"]=="confirmed_no_gap"
        extra[n]["markers"]=markers(text,"R35_PARTICLE_")
    elif n=="shader-es300":
        extra[n]["wgsl"]=re.findall(r"(?m)^.*\[WGSL OK\].*$",text)
        extra[n]["es300"]=re.findall(r"(?m)^.*\[TIER1 ES300 OK\].*$",text)
        extra[n]["test_names"]=re.findall(r"(?m)^test (\w+) \.\.\.",text)
        extra[n]["interface"]=markers(text,"R38_TANGENT_INTERFACE")
    elif n=="gpu-lib":
        extra[n]["device_loss_ordering"]="known_device_loss_preflight_preserves_one_shot_fault_and_temporal_marker ... ok" in text
    if rc[n]!=0:extra[n]["failure_log"]=text
out={"kind":kind,"bytes":len(raw),"sha256":sha,"members":len(f),"manifest_entries":len(manifest),"zip_crc":True,"all_regular_unique_portable":True,"source_pins":len(spec["pins"].splitlines()),"primary_receipt_sha256":receipt_sha,"raw_log_sha256":digest(f[kind+".log"]),"guard_receipt_exact":receipt_exact,"actual_exits":rc,"classification":result,"classifier_error":error,"markers":rows,"additional":extra,"old_r35_classification":old,"toolchain":f["toolchain.txt"].decode(),"original_manifest_sha256":digest(f["SHA256SUMS"]),"archive_members":sorted(f)}
if kind=="gpu":out["software_vulkan_environment"]=f["vulkan-env.txt"].decode();out["vulkan_toolchain"]=f["vulkan-toolchain.txt"].decode()
if error is not None:out["primary_failure_log"]=log
print(json.dumps(out,separators=(",",":")))
