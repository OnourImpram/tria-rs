"""R64 baseline test-only immutable hosted Studio pin. No provider ID before upload."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--source",required=True,type=Path)
p.add_argument("--preview",required=True,type=Path)
p.add_argument("--binding",required=True,type=Path)
p.add_argument("--head",required=True)
p.add_argument("--tree",required=True)
a=p.parse_args();source=a.source.resolve();preview=a.preview.resolve();binding_path=a.binding.resolve()
G=lambda *args:subprocess.check_output(["git","-C",str(source),*args])
H=lambda b:hashlib.sha256(b).hexdigest()
A="0ee78676809bbe507e9ff48d6924e01a017a0df1"
T="f948f958f91e5d276e5efb52dd2dd5108f98a4da"
INPUT="c9f4c1351e01835b0ff21afa6cfebe2c9ea3f231ac85fa5e36bd523749828b61"
TEMPLATE="f75e4b3f05c478fc962c98f488f3eddc00fd7c67c798ab873258940b19c186c0"
assert all(re.fullmatch("[0-9a-f]{40}",x) for x in (a.head,a.tree))
assert G("rev-parse","HEAD").decode().strip()==a.head==os.environ["GITHUB_SHA"]
assert G("rev-parse","HEAD^{tree}").decode().strip()==a.tree
assert G("rev-parse",A+"^{tree}").decode().strip()==T
# Both the helper and accepted original direct Git objects must be present.
# No reliance on fresh toolchain output alone or a guessed future artifact ID.
assert G("status","--porcelain","--untracked-files=no")==b""
names=set(G("ls-tree","-r","--name-only",a.head).decode().splitlines())
sys.path.insert(0,str(source/"scripts"))
from artifact_inputs import input_snapshot,verify_binding
from build_pages import validate_studio,STUDIO
assert STUDIO=="dist/Tria-Studio.html"
s=input_snapshot(source,names,"studio")
assert len(s["files"])==213 and s["sha256"]==INPUT
assert H(json.dumps(s["files"],sort_keys=True,separators=(",",":")).encode())==INPUT
for name,digest in s["files"].items():
 raw=G("show",a.head+":"+name);assert raw==G("show",A+":"+name)==(source/name).read_bytes()
 assert H(raw)==digest
assert s["files"]["apps/studio/index.html"]==TEMPLATE
assert not a.binding.is_symlink() and binding_path.is_file() and not a.preview.is_symlink()
built=preview/"studio/index.html"
assert built.is_file() and not built.is_symlink() and built.resolve()==built
raw_binding=binding_path.read_bytes();binding=json.loads(raw_binding)
verify_binding(source,names,"studio",binding,{STUDIO:built})
assert binding["inputs"]==s
embedded=validate_studio(built);assert embedded==binding["embedded_wasm_sha256"]
b=built.read_bytes();assert 0<len(b)<=8*1024*1024 and binding["outputs"]=={STUDIO:H(b)}
run=int(os.environ["GITHUB_RUN_ID"]);attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]);job=os.environ["GITHUB_JOB"]
assert run>0 and attempt>0 and re.fullmatch("[A-Za-z0-9_-]+",job)
print(json.dumps({"mode":"hosted-build","sourceCommit":a.head,"sourceTree":a.tree,"templateSha256":TEMPLATE,
 "studioSha256":H(b),"studioBytes":len(b),"acceptedMain":A,"acceptedTree":T,"studioInputCount":213,"studioInputSha256":INPUT,
 "studioBindingSha256":H(raw_binding),"embeddedWasmSha256":embedded,"buildRunId":run,"buildRunAttempt":attempt,
 "buildJobName":job},indent=2))
