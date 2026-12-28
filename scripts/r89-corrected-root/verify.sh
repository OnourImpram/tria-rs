#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
base=6ed7ff8397fcfb49ac061867947e83d28545a8fa
base_tree=44542958b40ee8b7e568b28ce1d5b079bb2ef201
canonical=d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8
canonical_tree=a138bd11f7e29c1367d6334f38cf85deaedae2f7
product=6b340d4ee74f9d0097dcd62edd864ec7e601d2c7
product_tree=3300cbbf66c3a91f10fef434c15ce70a05235cc8
normalized=9daa6348d09721a5ddeb38f68c4fcae11f565c62
normalized_tree=5c453b746fa07a1f0628af83652980dfc6c01550
formatter_helper=377f01513de9e180934436f9d7228d012ba9d564
formatter_tree=439c7132a94ee9d2fcbc5cde701ab83f555a6622
p=scripts/r89-corrected-root
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R89_CORRECTED_HELPER_MAP_SHA:?missing immutable helper map pin}"
[[ "$TRIA_R89_CORRECTED_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
parent() { git cat-file commit "$1" | sed -n '/^$/q;s/^parent //p'; }
test "$(parent HEAD)" = "$normalized"
test "$(parent "$normalized")" = "$product"
test "$(parent "$product")" = "$canonical"
test "$(parent "$canonical")" = "$base"
for pair in "$base:$base_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$normalized:$normalized_tree"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=all)"
cmp <(git diff --name-only --no-renames "$base" "$canonical" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only --no-renames "$canonical" "$product" | sort) "$p/product-paths.txt"
cmp <(git diff --name-only --no-renames "$product" "$normalized" | sort) "$p/normalization-paths.txt"
cmp <(git diff --name-only --no-renames "$base" "$normalized" | sort) "$p/source-paths.txt"
cmp <(git diff --name-only --no-renames "$normalized" HEAD | sort) "$p/helper-paths.txt"
test "$(wc -l < "$p/canonical-paths.txt")" -eq 31
test "$(wc -l < "$p/product-paths.txt")" -eq 28
test "$(wc -l < "$p/normalization-paths.txt")" -eq 23
test "$(wc -l < "$p/source-paths.txt")" -eq 55
echo "b496225de327c4a7c5dabbd34966bdb9882ab898205741067d1e66546027aa4b  $p/canonical-paths.txt" | sha256sum -c -
echo "cb3a40b674b08ee5a2b0e1947aca726cfcfdd602b887fed39239b0a8ac8c263e  $p/formatter-rows.json" | sha256sum -c -
echo "87c3bab7998b65c0578de07bd76f4233a02dafbeb68a3c272b66542dbb553e37  $p/formatter-receipt.json" | sha256sum -c -
echo "46a43f195455d9b549206f529c07129175a383760ff380375bfa030df70cae40  $p/normalization-paths.txt" | sha256sum -c -
echo "b13bf29bde55bac40af28a4637a67a644e9362db6ac3fe431842cc31fef28806  $p/product-paths.txt" | sha256sum -c -
echo "cb638383610f7fab0b98afb287fd0fef148d08998dca502b97d3c6b412879b16  $p/source-paths.txt" | sha256sum -c -
echo "1db10ca4d9ef5c4faaddd620bed9a0da228b0c9176678f27f0aef86ab3b57a04  $p/source-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
printf '%s  %s\n' "$TRIA_R89_CORRECTED_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - "$base" "$base_tree" "$canonical" "$canonical_tree" "$product" "$product_tree" "$normalized" "$normalized_tree" "$formatter_helper" "$formatter_tree" <<'PY'
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
root=Path.cwd()
p=Path('scripts/r89-corrected-root')
base,bt,canon,ct,pre,pt,norm,nt,formatter_helper,formatter_tree=sys.argv[1:]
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
identity(base,bt);identity(canon,ct,[base]);identity(pre,pt,[canon]);identity(norm,nt,[pre]);identity(head,ht,[norm]);identity(formatter_helper,formatter_tree,[pre])
need(head==os.environ['GITHUB_SHA'],'actual helper checkout')
def status(a,b):
    rows=git('diff','--name-status','--no-renames',a,b).decode().splitlines()
    d={}
    for row in rows:
        fields=row.split('\t');need(len(fields)==2 and fields[1]not in d,'unique name/status row')
        d[fields[1]]=fields[0]
    return d
need(status(pre,formatter_helper)=={'.github/workflows/ci.yml':'M','scripts/r89-format-proof.py':'A'},'exact isolated formatter helper delta')
# Admit only the exact test-verifier correction, and preserve every other frozen
# fixture byte before Rustfmt. The three shared source modules retain their
# literal canonical test registrations and are also product paths.
overlay='scripts/r89-studio-local-scale/verify-scale.py'
need(digest(git('show',canon+':'+overlay))=='9dcd4bcb0876058efdd4f47d692e47885c4107010447bb1559b081fbdb743adc','exact frozen V1 Studio verifier')
need(digest(git('show',pre+':'+overlay))=='c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d','exact approved Studio verifier-only overlay')
registration={'apps/studio/src/lib.rs','crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs'}
canonical_delta=status(base,canon)
need(len(canonical_delta)==31 and set(n for n,v in canonical_delta.items()if v=='M')==registration and list(canonical_delta.values()).count('A')==28,'exact canonical addition/registration split')
for n in canonical_delta:
    c=git('show',canon+':'+n);b=git('show',pre+':'+n)
    if n in registration:
        old=git('show',base+':'+n);need(c.startswith(old) and b.endswith(c[len(old):]),'literal canonical cfg(test) registration '+n)
    elif n!=overlay:need(c==b,'immutable frozen fixture before formatter '+n)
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
need(len(C)==31 and len(P)==28 and len(N)==23 and len(S)==55,'exact source scope counts')
need(set(S)==set(C)|set(P) and set(N)<=set(S) and not set(S)&set(H),'closed product and separate helper path sets')
for a,b,names in ((base,canon,C),(canon,pre,P),(pre,norm,N),(base,norm,S)):
    d=status(a,b);need(set(d)==set(names) and set(d.values())<={'A','M'},'exact source additions/modifications '+a+' '+b)
need(status(pre,norm)=={n:'M'for n in N} and all(n.endswith('.rs')for n in N),'normalization changes only exact admitted Rust bytes')
helper=status(norm,head)
need(helper=={n:('M'if n=='.github/workflows/ci.yml'else'A')for n in H},'helper delta only additions and ordinary CI replacement')
need('.github/workflows/ci.yml'in H and all((n.startswith('scripts/')or n=='.github/workflows/ci.yml')for n in H),'isolated helper paths')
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
excluded={'.github/workflows/ci.yml',str(p/'helper-pins.sha256')}
need(excluded<=set(H),'helper map and workflow accounted for')
pins('helper-pins.sha256',set(H)-excluded,head)
rows=strict(read(p/'formatter-rows.json'));receipt=strict(read(p/'formatter-receipt.json'))
scope=git('diff','--name-only','--no-renames',base,pre,'--','*.rs').decode().splitlines()
need(scope==sorted(set(scope)) and len(scope)==32,'complete final preformat Rust scope')
need(isinstance(rows,list) and len(rows)==len(scope) and [x['path']for x in rows]==scope,'actual formatter rows cover exact Rust scope')
need(set(receipt)=={'preformat','tree','base','helper','commands','rows','changed'},'exact original formatter receipt schema')
need(receipt['preformat']==pre and receipt['tree']==pt and receipt['base']==base and receipt['helper']==formatter_helper and re.fullmatch('[0-9a-f]{40}',formatter_helper),'actual prior formatter receipt identity')
manifests=['Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml']
commands=[{'phase':phase,'command':['cargo','fmt','--manifest-path',m,'--all']+(['--','--check']if phase=='check'else[]),'status':0}for phase in ('format','format-again','check')for m in manifests]
need(receipt['commands']==commands and len(commands)==15 and all(type(x['status'])is int for x in receipt['commands']),'all15 actual zero formatter invocations')
projection=[]
for x in rows:
    need(set(x)=={'path','before','after','before_bytes','after_bytes','changed','before_blob','after_blob'},'exact augmented formatter row schema')
    n=x['path'];b=git('show',pre+':'+n);a=git('show',norm+':'+n)
    for k,ref,data in (('before',pre,b),('after',norm,a)):
        need(type(x[k+'_bytes'])is int and len(data)==x[k+'_bytes'] and digest(data)==x[k] and obj_digest('blob',data)==x[k+'_blob']==git('rev-parse',ref+':'+n).decode().strip(),'exact formatter raw '+k+' '+n)
    need(type(x['changed'])is bool and x['changed']==(a!=b) and a==read(n)==git('show',head+':'+n),'exact actual normalized bytes '+n)
    projection.append({k:v for k,v in x.items()if k not in ('before_blob','after_blob')})
need(receipt['rows']==projection and type(receipt['changed'])is int and receipt['changed']==len(N) and sorted(x['path']for x in rows if x['changed'])==N,'literal actual receipt rows and changed paths')
print('R89 root source/formatter proof PASS canonical31=',len(C),'product=',len(P),'formatter_rows=',len(rows),'changed=',len(N),'source=',len(S),'helper=',len(H),'commands=',len(commands),sep='')
PY
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R89_ROOT_CORRECTED_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
