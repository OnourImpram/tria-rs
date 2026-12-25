import ast,base64,contextlib,hashlib,io,json,pathlib,re,stat,sys,tempfile,zipfile
spec=json.loads(sys.stdin.read());p=pathlib.Path(sys.argv[1])
raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest()
assert len(raw)==int(sys.argv[2]) and sha==sys.argv[3],(len(raw),sha)
def digest(b):return hashlib.sha256(b).hexdigest()
z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
names=z.namelist();assert len(names)==len(set(names))
for i in z.infolist():
    n=pathlib.PurePosixPath(i.filename)
    assert not n.is_absolute() and ".." not in n.parts and "\\" not in i.filename and not stat.S_ISLNK(i.external_attr>>16),i.filename
f={n:z.read(n) for n in names if not n.endswith("/")}
manifest={}
for l in f["SHA256SUMS"].decode().splitlines():
    sha1,n=l.split("  ",1);n=n.removeprefix("./")
    assert n not in manifest and re.fullmatch("[0-9a-f]{64}",sha1)
    manifest[n]=sha1
assert set(manifest)==set(f)-{"SHA256SUMS"} and all(digest(f[n])==v for n,v in manifest.items())
assert f["source.txt"].decode().splitlines()==[spec[k] for k in ("helper","helper_tree","source","source_tree","source_parent")]
assert f["launch-head.txt"].decode().strip()==spec["helper"]
assert f["helper-paths.txt"].decode().splitlines()==sorted([".github/workflows/ci.yml",".github/workflows/r38-corrected-native-combined-v2.yml"])
assert f["source-pins.tsv"].decode()==spec["pins"]
sp=json.loads(f["source-pins-receipt.json"])
assert sp=={"source":spec["source"],"tree":spec["source_tree"],"changedPaths":123,"allModesBlobHashesByteCountsExact":True}
env=f["vulkan-env.txt"].decode()
assert "VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json\n" in env and "VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json\n" in env
rc={name:int(f[name+".exit"].decode().strip()) for name in spec["commands"]};assert len(rc)==18
for name,source in spec["guards"].items():
    assert f[name].decode()==source,name
    ast.parse(source)
replays={}
for file,prefix in (("r38-guard.py","primary"),("r37-guard.py","view"),("r36-guard.py","tangent")):
    ns={"__name__":"independent_original_guard"};exec(compile(f[file],"<exact original owner guard>","exec"),ns)
    for kind in ("cpu","gpu"):
        name=prefix+"-"+kind;res=ns["classify"](f[name+".log"].decode(errors="replace"),rc[name],kind=="gpu")
        receipt_name=name+"-classification.json"
        if receipt_name in f:
            assert (json.dumps(res,indent=2)+"\n").encode()==f[receipt_name],name
        replays[name]={"status":res["status"],"expected_archived_receipt":receipt_name in f,
                       "exact_receipt_if_present":receipt_name in f,
                       "receipt_sha256":digest(f[receipt_name]) if receipt_name in f else None,
                       "result":res}
with tempfile.TemporaryDirectory(prefix="r38-corrected-offline-audit-") as tmp:
    root=pathlib.Path(tmp)
    for n,b in f.items():
        p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    stream=io.StringIO();prev=sys.argv;error=None
    try:
        sys.argv=["<exact corrected wrapper>",str(root)]
        with contextlib.redirect_stdout(stream):exec(compile(f["r38-corrected-guard.py"],"<exact corrected wrapper>","exec"),{"__name__":"__main__"})
    except Exception as exc:
        error={"class":type(exc).__name__,"message":str(exc)}
    finally:sys.argv=prev
    names=[n for n in f if n.endswith("-classification.json") or n=="correction-receipt.json"]
    for n in names:assert (root/n).read_bytes()==f[n],n
    actual_markers=[l for l in f["correction-guard.log"].decode().splitlines() if l.startswith("R38_CORRECTED_")]
    replay_markers=[l for l in stream.getvalue().splitlines() if l.startswith("R38_CORRECTED_")]
    assert actual_markers==replay_markers,(actual_markers,replay_markers)
    if error is None:assert stream.getvalue().encode()==f["correction-guard.log"]
    else:
        assert error["class"] in f["correction-guard.log"].decode(),error
        if error["message"]:assert error["message"] in f["correction-guard.log"].decode(),error
marker_re=r"R(?:36_TANGENT_|36_ZERO_HAND_|37_ORTHO_VIEW_|38_TANGENT_)"
markers={}
results={}
for name in spec["commands"]:
    s=f[name+".log"].decode(errors="replace")
    markers[name]=[re.sub(r"^test \w+ \.\.\. ","",l) for l in s.splitlines() if re.match(r"^(?:test \w+ \.\.\. )?"+marker_re,l)]
    results[name]={"exit":rc[name],"log_sha256":digest(f[name+".log"]),
                   "test_results":re.findall(r"(?m)^test result:.*$",s)}
out={"original_zip_b64":base64.b64encode(raw).decode(),"bytes":len(raw),"sha256":sha,"members":len(f),"manifest_entries":len(manifest),"crc":True,
     "source_pins":123,"actual_rc":rc,"actual_results":results,"replays":replays,
     "wrapper_replay_error":error,"wrapper_markers":replay_markers,"wrapper_receipts_exact":names,
     "wrapper_receipt":json.loads(f["correction-receipt.json"]) if "correction-receipt.json"in f else None,
     "wrapper_receipt_sha256":digest(f["correction-receipt.json"]) if "correction-receipt.json"in f else None,
     "markers":markers,"toolchain":f["toolchain.txt"].decode(),"environment":env,"mesa":f["mesa-versions.txt"].decode(),
     "fmt_logs":{n:f[n+".log"].decode(errors="replace") for n in ("fmt-render","fmt-gpu")},
     "failure_logs":{n:f[n+".log"].decode(errors="replace")[-16000:] for n,v in rc.items() if v!=0}}
out.pop("original_zip_b64")
for value in out["replays"].values(): value.pop("result")
out["failure_logs"]={n:v for n,v in out["failure_logs"].items() if n not in ("fmt-render","fmt-gpu")}
print(json.dumps(out,separators=(",",":")))
