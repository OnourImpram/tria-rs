import hashlib,io,json,pathlib,re,stat,sys,zipfile
spec=json.loads(sys.stdin.read()); p=pathlib.Path(sys.argv[1]); kind=sys.argv[4]
raw=p.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
assert len(raw)==int(sys.argv[2]) and sha==sys.argv[3],(len(raw),sha)
def digest(b):return hashlib.sha256(b).hexdigest()
z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
entries=z.infolist();names=z.namelist()
assert len(names)==len(set(names))
for i in entries:
    path=pathlib.PurePosixPath(i.filename)
    assert not path.is_absolute() and ".." not in path.parts and "\\" not in i.filename
    assert stat.S_IFMT(i.external_attr>>16)==stat.S_IFREG
f={n:z.read(n) for n in names}
manifest={}
for l in f["SHA256SUMS"].decode().splitlines():
    h,n=l.split("  ",1);n=n.removeprefix("./")
    assert n not in manifest and re.fullmatch("[0-9a-f]{64}",h)
    manifest[n]=h
assert set(manifest)==set(f)-{"SHA256SUMS"}
assert all(digest(f[n])==h for n,h in manifest.items())
assert f["source.txt"].decode().splitlines()==[spec[k] for k in ("helper","helper_tree","source","source_tree","source_parent")]
assert f["helper-paths.txt"].decode().splitlines()==sorted([".github/workflows/ci.yml",".github/workflows/r39-guarded-native-baselines.yml"])
assert f["source-paths.txt"].decode().splitlines()==spec["paths"]
assert f["source-fixtures.sha256"].decode()==spec["pins"]
assert sorted(f["source-fixtures.git-tree.txt"].decode().splitlines())==sorted(spec["tree"].splitlines())
assert f["renderer-mode.txt"].decode().strip()==kind
assert f["renderer-guard.py"].decode()==spec["guard"]
assert digest(f["renderer-guard.py"])=="ad26e864d3f3882bae802919a9d945f8d782ecdf03d45f120ae54c8c9dff16bb"
assert "No production code modified." in f["scope.txt"].decode()
if kind=="gpu":
    env=f["vulkan-env.txt"].decode()
    driver=re.findall(r"(?m)^VK_DRIVER_FILES=(/usr/share/vulkan/icd\.d/lvp_icd[^/\n]*\.json)$",env)
    icd=re.findall(r"(?m)^VK_ICD_FILENAMES=(/usr/share/vulkan/icd\.d/lvp_icd[^/\n]*\.json)$",env)
    assert len(driver)==1 and driver==icd
    assert "TRIA_R39_REQUIRE_SOFTWARE_VULKAN=1\n" in env and "WGPU_BACKEND=vulkan\n" in env
else:
    assert "vulkan-env.txt" not in f
rc=int(f[kind+".exit"].decode().strip())
log=f[kind+".log"].decode(errors="replace")
ns={"__name__":"independent_archive_guard_replay"};exec(compile(f["renderer-guard.py"],"<exact original guard>","exec"),ns)
result=ns["classify"](log,rc,kind=="gpu")
receipt=f[kind+"-classification.json"]
assert (json.dumps(result,indent=2)+"\n").encode()==receipt
assert result["status"] in ("confirmed_guarded_red","confirmed_no_gap")
prefix="R39_PARTICLE_ALPHA_"
markers=[re.sub(r"^test \w+ \.\.\. ","",l) for l in log.splitlines() if re.sub(r"^test \w+ \.\.\. ","",l).startswith(prefix)]
assert len(markers)==(121 if kind=="gpu" else 40)
out={"kind":kind,"bytes":len(raw),"sha256":sha,"members":len(f),"manifest_entries":len(manifest),"zip_crc":True,"all_regular_unique_portable":True,"source_pins":len(spec["paths"]),"receipt_sha256":digest(receipt),"raw_log_sha256":digest(f[kind+".log"]),"guard_receipt_exact":True,"actual_exit":rc,"classification":result,"markers":markers,"toolchain":f["toolchain.txt"].decode(),"original_manifest_sha256":digest(f["SHA256SUMS"]),"archive_members":sorted(f)}
if kind=="gpu":out["software_vulkan_environment"]=f["vulkan-env.txt"].decode();out["vulkan_toolchain"]=f["vulkan-toolchain.txt"].decode()
print(json.dumps(out,separators=(",",":")))
