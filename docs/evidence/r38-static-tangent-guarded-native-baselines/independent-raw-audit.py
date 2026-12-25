import ast,hashlib,io,json,pathlib,re,stat,sys,zipfile
spec=json.loads(sys.stdin.read())
def digest(b):return hashlib.sha256(b).hexdigest()
result={}
for mode,exp in spec["modes"].items():
    p=pathlib.Path(f"tria-evidence/r38-render-{mode}-baseline.zip")
    raw=p.read_bytes();assert len(raw)==exp["bytes"] and digest(raw)==exp["sha"]
    z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
    names=z.namelist();assert len(names)==len(set(names))
    for i in z.infolist():
        n=pathlib.PurePosixPath(i.filename)
        assert not n.is_absolute() and ".." not in n.parts and "\\" not in i.filename and not stat.S_ISLNK(i.external_attr>>16),i.filename
    f={n:z.read(n) for n in names if not n.endswith("/")}
    manifest={}
    for l in f["SHA256SUMS"].decode().splitlines():
        sha,n=l.split("  ",1);n=n.removeprefix("./")
        assert n not in manifest and re.fullmatch("[0-9a-f]{64}",sha)
        manifest[n]=sha
    assert set(manifest)==set(f)-{"SHA256SUMS"}
    assert all(digest(f[n])==sha for n,sha in manifest.items())
    assert f["source.txt"].decode().splitlines()==spec["source"]
    assert f["helper-paths.txt"].decode().splitlines()==sorted([".github/workflows/ci.yml",".github/workflows/r38-guarded-native-baselines.yml"])
    assert f["source-paths.txt"].decode().splitlines()==sorted(x.split("  ",1)[1] for x in spec["hashes"])
    assert f["source-fixtures.sha256"].decode().splitlines()==spec["hashes"]
    assert sorted(f["source-fixtures.git-tree.txt"].decode().splitlines())==sorted(spec["git"])
    assert f["renderer-mode.txt"]==mode.encode()+b"\n" and f[mode+".exit"]==b"101\n"
    if mode=="gpu":
        env=f["vulkan-env.txt"].decode()
        assert "WGPU_BACKEND=vulkan\n" in env and "TRIA_R38_REQUIRE_SOFTWARE_VULKAN=1\n" in env and "VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json\n" in env and "VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json\n" in env
    guard=f["renderer-guard.py"];assert digest(guard)==spec["guard_sha"];ast.parse(guard.decode())
    ns={"__name__":"independent_raw_only"};exec(compile(guard,"<exact archived owner parser>","exec"),ns)
    log=f[mode+".log"].decode();r=ns["classify"](log,101,mode=="gpu")
    receipt=f[mode+"-classification.json"]
    assert (json.dumps(r,indent=2)+"\n").encode()==receipt
    assert r["status"]=="confirmed_guarded_red"
    assert (r["witnesses"],r["controls"],r["differing"],len(r["adapters"]))==((45,108,45,3) if mode=="gpu" else (15,36,15,0))
    markers=[l[l.index("R38_TANGENT_"):].strip() for l in log.splitlines() if "R38_TANGENT_" in l]
    assert len(markers)==exp["markers"]
    result[mode]={"archive_bytes":len(raw),"archive_sha256":digest(raw),"members":len(f),"manifest_entries":len(manifest),"archive_crc":True,"fixture_pins":len(spec["hashes"]),"guard_sha256":digest(guard),"receipt_sha256":digest(receipt),"raw_log_sha256":digest(f[mode+".log"]),"receipt_replay_exact":True,"receipt":r,"runtime_markers":markers,"toolchain":f["toolchain.txt"].decode(),"environment":f.get("vulkan-env.txt",b"").decode(),"actual_exit":101}
print(json.dumps(result,separators=(",",":")))
