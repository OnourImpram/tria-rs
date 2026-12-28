#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
base=e5ab42d05b891e39f356ba754d6b190f7b034cad
base_tree=692c4c20b5714f2a889e74ec76c55338cfce6603
canonical_v1=aa6745582393a57601a5a215efc0b27f58df373a
canonical_v1_tree=81a3644cbd13ceb0e0b00961fcdef7059f8646f3
canonical=8973931060e66f2ab0b95d0a00552d02863a542f
canonical_tree=8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396
product=443f782bd8916db18040f0a954d09109964c7ca3
product_tree=bb9eb109124b4a6fb9ab6a4dd3a0c11419b1b5bb
formatted=e2c06144ba5352bed430f815bce0973006345aa9
formatted_tree=36abc6cbb59cd410586a1f6a809098649fa220cb
normalized=057f9d254e72b9b4ea7118c803394faff1006c6f
normalized_tree=68e2e3d61130dc0e9fb95c6d756e0aca0169fd2c
formatter_helper=5a4528004e202673f7afec63c05c07711d5ad631
p=scripts/r88-corrected-root
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R88_CORRECTED_HELPER_MAP_SHA:?missing immutable helper map pin}"
[[ "$TRIA_R88_CORRECTED_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
parent() { git cat-file commit "$1" | sed -n '/^$/q;s/^parent //p'; }
test "$(parent HEAD)" = "$normalized"
test "$(parent "$normalized")" = "$formatted"
test "$(parent "$formatted")" = "$product"
test "$(parent "$product")" = "$canonical"
test "$(parent "$canonical")" = "$canonical_v1"
test "$(parent "$canonical_v1")" = "$base"
for pair in "$base:$base_tree" "$canonical_v1:$canonical_v1_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$formatted:$formatted_tree" "$normalized:$normalized_tree"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=all)"
cmp <(git diff --name-only --no-renames "$base" "$canonical_v1" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only --no-renames "$base" "$canonical" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only --no-renames "$canonical" "$product" | sort) "$p/product-paths.txt"
cmp <(git diff --name-only --no-renames "$product" "$formatted" | sort) "$p/normalization-paths.txt"
cmp <(git diff --name-only --no-renames "$base" "$normalized" | sort) "$p/source-paths.txt"
cmp <(git diff --name-only --no-renames "$normalized" HEAD | sort) "$p/helper-paths.txt"
test "$(wc -l < "$p/canonical-paths.txt")" -eq 25
test "$(wc -l < "$p/product-paths.txt")" -eq 24
test "$(wc -l < "$p/normalization-paths.txt")" -eq 21
test "$(wc -l < "$p/source-paths.txt")" -eq 46
echo "d958e2d71e3303837f9575685c7995be8dae4615cdfd59e28c7bc39dbf8ca446  $p/canonical-paths.txt" | sha256sum -c -
echo "baa066c81bda6f9e9700ecd8051173a40045a3a3bb3e5255e64fbd5bfeeedf98  $p/formatter-rows.json" | sha256sum -c -
echo "8c517f18448ad1e6f39c02637ff15e47ab3f917ea3ad78ef15ac55018be9165d  $p/formatter-receipt.json" | sha256sum -c -
echo "c8328db120cefa32d476e2f56d7a1d61ac489db96f11acbee3566cde8abde9c4  $p/normalization-paths.txt" | sha256sum -c -
echo "eed7a665a8f5b7c211e315d09cc546e37dd6ad83ce84af314b204ca3c05d5655  $p/product-paths.txt" | sha256sum -c -
echo "172b1a4d5394a8b2c71e59d39b88f43cec10e29eddb97c7deb67e5305ec1419f  $p/source-paths.txt" | sha256sum -c -
echo "def1dbd697f012eed69d97f0a3897cd0da33ff6d2bee8ecc2f9f52f68bafe4b2  $p/source-pins.sha256" | sha256sum -c -
echo "36d37e5994003d10daaf47be5e19706842bf9ad5fe083f101b3d95f6705ac0ed  $p/fresh-v1-failure.json" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
printf '%s  %s\n' "$TRIA_R88_CORRECTED_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - "$base" "$base_tree" "$canonical_v1" "$canonical_v1_tree" "$canonical" "$canonical_tree" "$product" "$product_tree" "$formatted" "$formatted_tree" "$normalized" "$normalized_tree" "$formatter_helper" <<'PY'
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
root=Path.cwd()
p=Path('scripts/r88-corrected-root')
base,bt,v1,v1t,canon,ct,pre,pt,fmt,ft,norm,nt,formatter_helper=sys.argv[1:]
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*a):return subprocess.check_output(['git',*a])
def digest(b):return hashlib.sha256(b).hexdigest()
def obj_digest(kind,b):return hashlib.sha1(kind.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def identity(commit,tree,parents=None):
    need(re.fullmatch('[0-9a-f]{40}',commit) and re.fullmatch('[0-9a-f]{40}',tree),'exact commit/tree identities')
    b=git('cat-file','commit',commit);h=b.split(b'\n\n',1)[0].splitlines()
    need(obj_digest('commit',b)==commit and h[0]==b'tree '+tree.encode(),'raw commit/tree '+commit)
    if parents is not None:need([x.decode()[7:]for x in h if x.startswith(b'parent ')]==parents,'ordered parent '+commit)
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
identity(base,bt);identity(v1,v1t,[base]);identity(canon,ct,[v1]);identity(pre,pt,[canon]);identity(fmt,ft,[pre]);identity(norm,nt,[fmt]);identity(head,ht,[norm])
need(head==os.environ['GITHUB_SHA'],'actual helper checkout')
gpu_delta={
 'crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs':((24798,'f74c341da31eeeb34ede6402025fcd8bcac832f2c85e9965c2dc62df17690e81'),(26073,'c26f94542b949beb01059898f77c58ef34172ded1b13447f764a05d97617f132')),
 'scripts/r88-gpu-depth-resolve/verify.py':((15859,'e02a6c9b0c45b344c4574298f373a3c17ee5d3d2096ddc86751a05fccde2d2ea'),(25193,'6ae171a5d8ae83e79ad0e0ec11a940ae32eb3e552fb126c6b483d91bd29a7739')),
}
def status(a,b):
    rows=git('diff','--name-status','--no-renames',a,b).decode().splitlines()
    d={}
    for row in rows:
        fields=row.split('\t');need(len(fields)==2 and fields[1]not in d,'unique name/status row')
        d[fields[1]]=fields[0]
    return d
need(status(v1,canon)=={n:'M'for n in gpu_delta},'exact two approved GPU calibration-only canonical V2 modifications')
for name,(before,after) in gpu_delta.items():
    for ref,w in ((v1,before),(canon,after)):
        b=git('show',ref+':'+name);need((len(b),digest(b))==w,'exact calibrated canonical fixture path '+name)
doc='crates/tria-wgpu/tests/r88_gpu_depth_resolve_api.rs'
comment=b'/// Type-check the explicit Full4 minimum-depth capture signature.\n'
old=git('show',fmt+':'+doc);new=git('show',norm+':'+doc)
need(status(fmt,norm)=={doc:'M'} and len(old)==437 and len(new)==504 and digest(old)=='7e76933d336b732b78458e6e137c8e5e4e0edc4acb2ff8e99d4a47576d657272' and digest(new)=='f29286ff7f453bb1d48fc3042c64349de345d4a300a0bef91d70b925a6025da0','sole exact V2 comment-only test fixture correction')
need(obj_digest('blob',old)=='ef88c04920e39b914d59ac54dbd121893f0782ea' and obj_digest('blob',new)=='ec648a455732c53a74f011e719f03ba971a68b41' and new.count(comment)==1 and new.replace(comment,b'',1)==old and new==old.replace(b'pub fn r88_min_sample_depth_api(',comment+b'pub fn r88_min_sample_depth_api(',1),'literal doc inverse preserves all executable bytes')
def read(n):
    f=root/n
    need(f.is_file() and f.resolve()==f and not f.is_symlink(),'regular safe file '+str(n))
    return f.read_bytes()
def unique(items):
    d={}
    for k,v in items:
        need(k not in d,'duplicate JSON key '+k);d[k]=v
    return d
def strict(b):
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def paths(name):
    b=read(p/name);v=b.decode().splitlines()
    need(v==sorted(set(v)) and b==(''.join(n+'\n'for n in v)).encode(),'exact sorted unique path file '+name)
    need(all(re.fullmatch(r'[A-Za-z0-9_./-]+',n) and not n.startswith('/') and all(x not in ('','.','..')for x in n.split('/'))for n in v),'safe path list '+name)
    return v
C,P,N,S,H=(paths(n+'-paths.txt')for n in ('canonical','product','normalization','source','helper'))
need(len(C)==25 and len(P)==24 and len(N)==21 and len(S)==46,'exact source scope counts')
need(set(S)==set(C)|set(P) and set(N)<=set(S) and not set(S)&set(H),'closed product and separate helper path sets')
for a,b,names in ((base,v1,C),(base,canon,C),(canon,pre,P),(pre,fmt,N),(base,fmt,S),(base,norm,S)):
    d=status(a,b);need(set(d)==set(names) and set(d.values())<={'A','M'},'exact source additions/modifications '+a+' '+b)
need(status(pre,fmt)=={n:'M'for n in N} and all(n.endswith('.rs')for n in N),'normalization changes only exact admitted Rust bytes')
helper=status(norm,head)
need(helper=={n:('M'if n=='.github/workflows/ci.yml'else'A')for n in H},'helper delta only additions and ordinary CI replacement')
targeted=('scripts/r88-corrected-root/','scripts/r88-fresh-host/','scripts/r88-sdk-tangent-regeneration-corrected/','scripts/r88-studio-clip-preview-corrected-host/')
need('.github/workflows/ci.yml'in H and all(n.startswith(targeted) or n=='.github/workflows/ci.yml'for n in H),'isolated targeted fresh Web/Studio V2 helper paths')
def pins(file,expected,ref):
    raw=read(p/file);got={}
    for line in raw.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line)
        need(m is not None and m[2]not in got,'unique digest '+file)
        got[m[2]]=m[1]
    need(list(got)==sorted(expected) and set(got)==set(expected) and raw==(''.join(got[n]+'  '+n+'\n'for n in got)).encode(),'exact digest inventory '+file)
    for n,d in got.items():
        b=read(n);need(digest(b)==d and b==git('show',ref+':'+n)==git('show',head+':'+n),'literal direct source and checkout '+n)
        need(obj_digest('blob',b)==git('rev-parse',ref+':'+n).decode().strip(),'exact Git blob '+n)
pins('source-pins.sha256',S,norm)
failure=strict(read(p/'fresh-v1-failure.json'))
need(failure['schema']=='tria-r88-v1-fresh-web-studio-failure-independent-v1' and failure['actualSuccess'] is False and failure['noNewRuntimeClaim'] is True,'preserve independent actual V1 failure')
need(failure['provider']=={'run':52377253073,'job':162008342200,'artifact':18085171215,'wholeConclusion':'failure','original':{'bytes':2907605,'sha256':'9f9352f7b713696a9e1c752d4a7d202eee91b4fb154cbfe9541fe31508f080f9'},'log':{'bytes':174772,'sha256':'63d1d89a6a67c8123e155bc5551b80f064dbbebdbb7068768e53c4b1237ee340'}},'exact original failed partial artifact and complete log')
need(failure['source']=={'helper':'44e23bd721e1e9dd9578a0c2d0895a7533cb1622','tree':'031474fa085d806eedce17b42dcce85c9126361a','normalized':fmt} and failure['firstFailure']['location']['text']=='  --> tests/r88_gpu_depth_resolve_api.rs:6:1' and failure['firstFailure']['exit']['text']=='##[error]Process completed with exit code 101.','exact V1 failed source/diagnosis')
need(failure['studio']['actualObserver']=='skipped' and failure['studio']['actualUpload']=='failure_no_files' and failure['studio']['actualHardJoin']=='failure_skipped_observer' and failure['studio']['noActualStudioObservation'] is True and failure['studio']['noStudioOriginal'] is True,'no prior Studio runtime or reusable result')
prior=failure['web'];need(prior['actualNewWebBuild'] is False and prior['allSevenScopedStepsSkipped'] is True and prior['archiveOnlyInheritedTenFiles'] is True and prior['allTenGitDiskPriorLiteral'] is True and prior['crc']==10,'no prior fresh Web runtime or reusable result')
need(set(prior['members'])==set(git('ls-files','packages/tria-web/wasm').decode().splitlines()) and len(prior['members'])==10,'exact ten inherited files only in failed artifact')
for name,v in prior['members'].items():
    raw=read(name);need(raw==git('show',fmt+':'+name)==git('show',norm+':'+name)==git('show',head+':'+name) and v=={'bytes':len(raw),'sha256':digest(raw)},'inherited failed artifact bytes unchanged, never current build claim '+name)
excluded={'.github/workflows/ci.yml',str(p/'helper-pins.sha256')}
need(excluded<=set(H),'helper map and workflow accounted for')
pins('helper-pins.sha256',set(H)-excluded,head)
rows=strict(read(p/'formatter-rows.json'));receipt=strict(read(p/'formatter-receipt.json'))
scope=git('diff','--name-only','--no-renames',base,pre,'--','*.rs').decode().splitlines()
need(scope==sorted(set(scope)) and len(scope)==28,'complete final preformat Rust scope')
need(isinstance(rows,list) and len(rows)==len(scope) and [x['path']for x in rows]==scope,'actual formatter rows cover exact Rust scope')
need(set(receipt)=={'preformat','tree','base','helper','commands','rows','changed'},'exact original formatter receipt schema')
need(receipt['preformat']==pre and receipt['tree']==pt and receipt['base']==base and receipt['helper']==formatter_helper and re.fullmatch('[0-9a-f]{40}',formatter_helper),'actual prior formatter receipt identity')
manifests=['Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml']
commands=[{'phase':phase,'command':['cargo','fmt','--manifest-path',m,'--all']+(['--','--check']if phase=='check'else[]),'status':0}for phase in ('format','format-again','check')for m in manifests]
need(receipt['commands']==commands and len(commands)==15 and all(type(x['status'])is int for x in receipt['commands']),'all15 actual zero formatter invocations')
projection=[]
for x in rows:
    need(set(x)=={'path','before','after','before_bytes','after_bytes','changed','before_blob','after_blob'},'exact augmented formatter row schema')
    n=x['path'];b=git('show',pre+':'+n);a=git('show',fmt+':'+n)
    for k,ref,data in (('before',pre,b),('after',fmt,a)):
        need(type(x[k+'_bytes'])is int and len(data)==x[k+'_bytes'] and digest(data)==x[k] and obj_digest('blob',data)==x[k+'_blob']==git('rev-parse',ref+':'+n).decode().strip(),'exact formatter raw '+k+' '+n)
    need(type(x['changed'])is bool and x['changed']==(a!=b),'exact original formatter changed flag '+n)
    current=git('show',norm+':'+n)
    need(current==(new if n==doc else a) and current==read(n)==git('show',head+':'+n),'exact actual formatter V1 bytes plus sole V2 doc repair '+n)
    projection.append({k:v for k,v in x.items()if k not in ('before_blob','after_blob')})
need(receipt['rows']==projection and type(receipt['changed'])is int and receipt['changed']==len(N) and sorted(x['path']for x in rows if x['changed'])==N,'literal actual receipt rows and changed paths')
print('R88 V2 root source/historical formatter and failed partial proof PASS canonical25=',len(C),'product=',len(P),'formatter_rows=',len(rows),'changed=',len(N),'source=',len(S),'helper=',len(H),'commands=',len(commands),sep='')
PY
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R88_ROOT_CORRECTED_V2_EXACT helper=%s tree=%s normalized=%s formatted_v1=%s product=%s canonical=%s canonical_v1=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$formatted" "$product" "$canonical" "$canonical_v1" "$base"
