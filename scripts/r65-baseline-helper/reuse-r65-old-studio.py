#!/usr/bin/env python3
"""Assemble exact prior real old Studio + pristine tracked static assets, without rebuilding."""
import hashlib, json, os, re, subprocess, sys
from pathlib import Path, PurePosixPath

base, original, output, evidence = (Path(x).resolve() for x in sys.argv[1:])
H = lambda b: hashlib.sha256(b).hexdigest()
G = lambda root, *a: subprocess.check_output(["git", "-C", str(root), *a])
assert G(base, "rev-parse", "HEAD").strip() == b"22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b"
assert G(base, "rev-parse", "HEAD^{tree}").strip() == b"932a4155d861d4b64e1c8369b5b5869dfced3be6"
assert not G(base, "status", "--porcelain", "--untracked-files=no")
assert original.is_dir() and not output.exists()
manifest = (original / "SHA256SUMS").read_bytes()
assert H(manifest) == "463887506eae2d21fecd5a7a02c74ba0b0529bf2d1241aa5b2f3cbd40ae58cfe"
items = {}
for line in manifest.decode("ascii").splitlines():
    m = re.fullmatch(r"([0-9a-f]{64})  \./(.+)", line)
    assert m
    sha, name = m.groups()
    q = PurePosixPath(name)
    assert q.as_posix() == name and not q.is_absolute() and ".." not in q.parts
    assert name not in items
    p = original / name
    assert p.is_file() and p.resolve() == p and H(p.read_bytes()) == sha
    items[name] = sha
assert len(items) == 54
actual = set()
for p in original.rglob("*"):
    assert not p.is_symlink()
    if p.is_file():
        actual.add(p.relative_to(original).as_posix())
    else:
        assert p.is_dir()
assert actual == set(items) | {"SHA256SUMS"}
assert (original/"notice/actual.exit").read_bytes() == b"1\n"
assert (original/"notice/guard.exit").read_bytes() == b"0\n"
assert (original/"skip/actual.exit").read_bytes() == b"2\n"
assert (original/"skip/guard.exit").read_bytes() == b"1\n"
assert b"ENOBUFS" in (original/"skip/actual.stderr").read_bytes()
assert (original/"skip/actual.json").read_bytes() == b""
html = (original/"studio.html").read_bytes()
binding_bytes = (original/"studio-pages.build.json").read_bytes()
assert len(html) == 3297532 and H(html) == "428fc37041096b53c11691f5efecb0287e79b7bf9a01ab7b878211fdbb98183f"
assert len(binding_bytes) == 25541 and H(binding_bytes) == "cab9b6c1d0f54854e0265fa79651f9289d07965581b58453f8df48c3e58b6f30"
binding = json.loads(binding_bytes)
assert binding['mode'] == 'fresh_build'
sys.path.insert(0, str(base/"scripts"))
os.chdir(base)
import build_pages as p
from artifact_inputs import verify_binding
from package import project, STUDIO, validate_studio
assert p.ROOT.resolve() == base
names = set(dict(project()))
files = p.collect_pages_static(base, names)
assert len(files) == 35 and sum(map(len, files.values())) == 756709
expected = p.validate_landing(files)
output.mkdir(parents=True)
p.copy_static(files, output)
studio = output / p.STUDIO_PAGE
studio.parent.mkdir(parents=True)
with studio.open("xb") as stream:
    stream.write(html)
assert validate_studio(studio) == binding["embedded_wasm_sha256"]
verify_binding(base, names, "studio", binding, {STUDIO: studio})
p.verify_output(files, output, expected)
assert set(expected) == set(files) | {p.STUDIO_PAGE, ".nojekyll"}
assert not G(base, "status", "--porcelain", "--untracked-files=no")
evidence.mkdir(parents=True, exist_ok=True)
(evidence/"studio-pages.build.json").write_bytes(binding_bytes)
(evidence/"studio.html").write_bytes(html)
receipt = {
    "classification":"reused_exact_previous_real_studio_build_for_test_only_observation",
    "compileOrigin":{"runId":51910477125,"jobId":160494371844,"artifactId":17897727140,
        "providerZipBytes":10994270,"providerZipSha256":"16df92298208a58e5a71c90f7af25e8b46701f7822240679ef3924ef9c7b20c1",
        "extractedManifestSha256":H(manifest),"manifestRows":len(items)},
    "observationHost":{"runId":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":os.environ["GITHUB_JOB"]},
    "buildSource":{"commit":G(base,"rev-parse","HEAD").decode().strip(),"tree":G(base,"rev-parse","HEAD^{tree}").decode().strip()},
    "studio":{"bytes":len(html),"sha256":H(html),"bindingBytes":len(binding_bytes),"bindingSha256":H(binding_bytes),
        "embeddedWasmSha256":binding["embedded_wasm_sha256"],"inputSha256":binding["inputs"]["sha256"],"inputCount":len(binding["inputs"]["files"])},
    "originalFailedSkip":{"exit":2,"guard":1,"stderrSha256":items["skip/actual.stderr"]},
    "originalPassedNotice":{"exit":1,"guard":0,"receiptSha256":items["notice/receipt.json"]},
    "staticFiles":{n:{"sha256":H(b),"bytes":len(b)} for n,b in sorted(files.items())},
    "outputCount":len(expected),"wasmRebuilt":False,
}
(evidence/"studio-reuse.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
print(json.dumps({k:v for k,v in receipt.items() if k!="staticFiles"},sort_keys=True))
