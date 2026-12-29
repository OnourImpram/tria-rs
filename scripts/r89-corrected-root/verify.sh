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
formatted=9daa6348d09721a5ddeb38f68c4fcae11f565c62
formatted_tree=5c453b746fa07a1f0628af83652980dfc6c01550
middle=d60b65b47bbbe375428fbf4fb1bb555793285b6c
middle_tree=8be8c8f30de706397113b7b48e51dd4a33bb1dbf
normalized=1cfb06fede2560e01318de2a7a3b3037e6d89ab9
normalized_tree=50e5ba0f9e5bd730c4901b4101b9b379332f3b8e
formatter_helper=377f01513de9e180934436f9d7228d012ba9d564
formatter_tree=439c7132a94ee9d2fcbc5cde701ab83f555a6622
p=scripts/r89-corrected-root
: "${GITHUB_SHA:?missing exact helper commit}"
: "${TRIA_R89_CORRECTED_HELPER_MAP_SHA:?missing immutable helper map pin}"
[[ "$TRIA_R89_CORRECTED_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
parent() { git cat-file commit "$1" | sed -n '/^$/q;s/^parent //p'; }
test "$(parent HEAD)" = "$normalized"
test "$(parent "$normalized")" = "$middle"
test "$(parent "$middle")" = "$formatted"
test "$(parent "$formatted")" = "$product"
test "$(parent "$product")" = "$canonical"
test "$(parent "$canonical")" = "$base"
for pair in "$base:$base_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$formatted:$formatted_tree" "$middle:$middle_tree" "$normalized:$normalized_tree"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=all)"
cmp <(git diff --name-only --no-renames "$base" "$canonical" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only --no-renames "$canonical" "$product" | sort) "$p/product-paths.txt"
cmp <(git diff --name-only --no-renames "$product" "$formatted" | sort) "$p/normalization-paths.txt"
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
echo "41846f9fdae65c0c23027536fb175ec6a3eba1c42ae017fcd6efe50ab0e6b5ef  $p/source-pins.sha256" | sha256sum -c -
echo "a6b56394401be1e90503f02a9f9813aee17eac16358a80f62d17333e3c95d1d6  $p/fresh-v1-failure.json" | sha256sum -c -
echo "8169d34075ae47e55c076ebfeed9bf757642698bf2eb458c9a26a97351b53689  scripts/r89-fresh-host/prior-r89-fresh-v2-failure.json" | sha256sum -c -
echo "58fad8ed66fce7acee962da1bc2bd329b1b34f527fb22c168ec4281eaa954f28  scripts/r89-studio-local-scale-corrected-host/prior-studio-v2-independent.json" | sha256sum -c -
echo "24220262587426966ccbbac96e7f174c9ce3e2bca289e7ad0b697d9642d3e7d4  scripts/r89-fresh-host/prior-r89-gpu-strict-v2.log" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
printf '%s  %s\n' "$TRIA_R89_CORRECTED_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B - "$base" "$base_tree" "$canonical" "$canonical_tree" "$product" "$product_tree" "$formatted" "$formatted_tree" "$middle" "$middle_tree" "$normalized" "$normalized_tree" "$formatter_helper" "$formatter_tree" <<'PY'
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
root=Path.cwd()
p=Path('scripts/r89-corrected-root')
base,bt,canon,ct,pre,pt,fmt,ft,mid,mt,norm,nt,formatter_helper,formatter_tree=sys.argv[1:]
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
identity(base,bt);identity(canon,ct,[base]);identity(pre,pt,[canon]);identity(fmt,ft,[pre]);identity(mid,mt,[fmt]);identity(norm,nt,[mid]);identity(head,ht,[norm]);identity('49dd109ed020a4f999cb62294c0ad0b0a83bc12f','cd6f31cbaf5b5784e9a6e451a1fb6db33c7b8de4',[mid]);identity(formatter_helper,formatter_tree,[pre]);identity("903cb3d8632b032103a713687e43dacdd8941578","2d936c9924f8fb22f6cb8522942e2b5770235490",[fmt])
need(head==os.environ['GITHUB_SHA'],'actual helper checkout')
def status(a,b):
    rows=git('diff','--name-status','--no-renames',a,b).decode().splitlines()
    d={}
    for row in rows:
        fields=row.split('\t');need(len(fields)==2 and fields[1]not in d,'unique name/status row')
        d[fields[1]]=fields[0]
    return d
need(status(pre,formatter_helper)=={'.github/workflows/ci.yml':'M','scripts/r89-format-proof.py':'A'},'exact isolated formatter helper delta')
# Only two private, unreferenced test-fixture declarations failed strict GPU
# all-target Clippy. No product source/runtime assertion or warning waiver.
fix='crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_support/mod.rs'
old=git('show',fmt+':'+fix);new=git('show',mid+':'+fix)
gone=b'const BLACK: [u8; 4] = [0, 0, 0, 255];\nconst GREEN: [u8; 4] = [0, 255, 0, 255];\n'
need(status(fmt,mid)=={fix:'M'} and (len(old),digest(old),obj_digest('blob',old))==(29717,'e25fbe43772b15e73ef249fcc657c33238229b677c42b67dbd82da59d01c95bd','c76dd17d128a206a998968c3302a967fd2278523') and (len(new),digest(new),obj_digest('blob',new))==(29637,'373000c6417319693d6c9aa25cbe10673942a29a87cf51bbeba57a8dc3ebd495','fd88601a1ab6560c2e7abb404dcf2c3f178b400d'),'exact sole V2 dead private declarations removal')
need(old.count(gone)==1 and old.replace(gone,b'',1)==new and len(re.findall(rb'\bBLACK\b',old))==len(re.findall(rb'\bGREEN\b',old))==1,'literal removal and independent use absence')
wasm_fix='crates/tria-wasm/src/geometry/r89_pcd_export_controls.rs'
wasm_before=git('show',mid+':'+wasm_fix);wasm_after=git('show',norm+':'+wasm_fix);unused_import=b'use super::*;\n'
need(status(mid,norm)=={wasm_fix:'M'} and (len(wasm_before),digest(wasm_before),obj_digest('blob',wasm_before))==(3314,'afe3eaad9d35df8020968ca6e1d1c3570117b0660081aa41696db7bfe384f157','7b3bc41cd925c8f39ecbc77ef36d7ee87efcad1d') and (len(wasm_after),digest(wasm_after),obj_digest('blob',wasm_after))==(3300,'0dbb74b2c9c98ba9559dda2960ad5a09a88ce244c11df3c51efc6bd19a5c4665','83b9c656ebf89f7bef9aa28b8cc8a7c4f0ece190'),'exact sole V3 standalone test unused import removal')
need(wasm_before.count(unused_import)==1 and wasm_before.replace(unused_import,b'',1)==wasm_after and git('show',fmt+':'+wasm_fix)==wasm_before,'literal test-only removal, no allow or source behavior change')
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
        base_bytes=git('show',base+':'+n);need(c.startswith(base_bytes) and b.endswith(c[len(base_bytes):]),'literal canonical cfg(test) registration '+n)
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
for a,b,names in ((base,canon,C),(canon,pre,P),(pre,fmt,N),(base,fmt,S),(base,mid,S),(base,norm,S)):
    d=status(a,b);need(set(d)==set(names) and set(d.values())<={'A','M'},'exact source additions/modifications '+a+' '+b)
need(status(pre,fmt)=={n:'M'for n in N} and all(n.endswith('.rs')for n in N),'normalization changes only exact admitted Rust bytes')
helper=status(norm,head)
need(helper=={n:('M'if n=='.github/workflows/ci.yml'else'A')for n in H},'helper delta only additions and ordinary CI replacement')
targeted=('scripts/r89-corrected-root/','scripts/r89-fresh-host/','scripts/r89-sdk-visibility-snapshot-corrected/','scripts/r89-pcd-export-corrected/','scripts/r89-studio-local-scale-corrected-host/')
need('.github/workflows/ci.yml'in H and all((n.startswith(targeted)or n=='.github/workflows/ci.yml')for n in H),'isolated targeted fresh Web V3 and prior Studio reuse helper paths')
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
need(failure['schema']=='tria-r89-independent-first-corrected-studio-skipped-v1' and failure['admission']=='NOT_ADMITTED_STUDIO_OR_WEB_CURRENT','exact independently confirmed V1 failure and no current scope admission')
need(failure['provider']=={'run':52410332349,'job':162120517625,'artifact':18097707136,'conclusion':'failure','immutableHelper':'903cb3d8632b032103a713687e43dacdd8941578','tree':'2d936c9924f8fb22f6cb8522942e2b5770235490','original':{'bytes':2919695,'sha256':'d425b9c48ab4f6f98364211835d586e5ae843cb89b310546682acc5d6c6f14dc'},'decodedLog':{'bytes':178875,'sha256':'948402527e3f892a78b9f5b29aa28548940b0d0892c1a68d73b173dd69ef7073'}},'actual original V1 artifact and complete log exact')
need(failure['scope']=={'studioObserver':'skipped','studioUpload':'failure_no_files','studioHardJoin':'failure','freshWebBuild':'skipped','currentStudioRuntimePerformed':False,'currentWebRuntimePerformed':False,'priorOldStudioIndependentAdmissionUnchanged':True},'no prior new Studio or Web observation to reuse')
need(failure['diagnostic']['fixture']==fix and failure['diagnostic']['exactCurrent']=={'bytes':len(old),'sha256':digest(old)} and failure['diagnostic']['proposedOnlyDeleteTwoUnusedConstants']=={'bytes':len(new),'sha256':digest(new)} and failure['diagnostic']['blackGreenOnlyUseIsDeclaration'] is True,'exact failed and repaired fixture byte pins')
need(failure['all10CrcInheritedLiteral'] is True and failure['inheritedBindingInputCount']==357 and failure['inheritedBindingInputSha256']=='f9da6decccca418115950e35bacadda05fead525860c1964a4dea607f7d252fb','exact historical inherited files only')
prior=failure['inheritedGenerated'];need(set(prior)==set(git('ls-files','packages/tria-web/wasm').decode().splitlines()) and len(prior)==10,'exact ten inherited files in original partial')
for name,v in prior.items():
    raw=read(name);need(raw==git('show',fmt+':'+name)==git('show',norm+':'+name)==git('show',head+':'+name) and v=={'bytes':len(raw),'sha256':digest(raw)},'inherited original partial literal, not fresh proof '+name)
partial=strict(read('scripts/r89-fresh-host/prior-r89-fresh-v2-failure.json'))
need(partial['schema']=='tria-r89-fresh-web-v2-failure-independent-v1' and partial['run']==52412225115 and partial['job']==162126848402 and partial['artifact']==18100240023 and partial['providerConclusion']=='failure' and partial['checkout']=='49dd109ed020a4f999cb62294c0ad0b0a83bc12f' and partial['tree']=='cd6f31cbaf5b5784e9a6e451a1fb6db33c7b8de4' and partial['normalized']==mid and partial['normalizedTree']==mt,'actual immutable failed V2 source')
need(partial['original']=={'bytes':2937168,'sha256':'eaf0559212c16932c6c463f678d569961c5a63d2166ed40af32c5cfc3226937c'} and partial['providerLog']=={'bytes':285024,'sha256':'a791798b4576f7ce391a79567a071981d3047a312ba7b86859d79eb2ba4f6564'} and partial['crc']==35 and len(partial['allMembers'])==35,'exact independently admitted V2 partial original all35')
need(partial['diagnosedFixture']['path']==wasm_fix and partial['diagnosedFixture']['line']==3 and partial['diagnosedFixture']['source']=={'bytes':len(wasm_before),'sha256':digest(wasm_before)} and partial['diagnosedFixture']['removed']==unused_import.decode() and partial['standaloneClippyCommandExit']==101 and partial['standaloneObserverShellExit']==1,'actual original standalone failure exact')
need(partial['noCurrentWebProducerExecuted'] is True and all(partial[x] is False for x in ('newWebCompileExecuted','newTypeScriptEmissionExecuted','newCanonicalPackExecuted','newSdkRuntimeExecuted','newFocusedPcdOwnerRuntimeExecuted','newFocusedSdkOwnerRuntimeExecuted')) and partial['bothOwnerPartialInconclusiveNotCurrent'] is True and partial['all10InheritedOnlyExact'] is True,'V2 Web current did not execute, no fresh result to reuse')
need(partial['gpuStrictActualSuccess'] is True and partial['gpuStrictLogSlice']=={'bytes':12503,'sha256':'24220262587426966ccbbac96e7f174c9ce3e2bca289e7ad0b697d9642d3e7d4'} and partial['studioStrictAllThreeActualSuccess'] is True and len(partial['studioStrictFiles'])==10 and all(partial['studioStrictFiles'][n]['sha256']=='9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa' and partial['studioStrictFiles'][n]['bytes']==2 for n in partial['studioStrictFiles'] if n.endswith('.exit')),'actual prior successful GPU and Studio strict checks')
need(partial['studioSeparateHardJoinSuccess'] is True and partial['studioActualCount']==500 and partial['studioOriginalArtifact']==18099156894 and partial['studioObservedActualSuccess'] is True,'prior actual scoped Studio succeeded despite V2 whole failure')
studio=strict(read('scripts/r89-studio-local-scale-corrected-host/prior-studio-v2-independent.json'))
need(studio['schema']=='tria-r89-independent-corrected-studio-actual-v2' and studio['status']=='ACTUAL_CURRENT_SCOPED_AND_TERMINAL_JOIN_PASS' and studio['source']['normalized']=={'commit':mid,'tree':mt} and studio['source']['sourceInputCount']==279 and studio['source']['sourceInputSha']=='5f7723a00e7c71d86701c190b971a0290e2096ab48fb2ea99d6a930999bbf75f','exact prior independent Studio source and scoped admission')
need(studio['provider']['original']=={'bytes':8024434,'sha256':'f309e3b716b8a1e944c3801d01c01e8274706fc11907bcb7cda7604bd5b2f769'} and studio['provider']['terminal']['log']==partial['providerLog'] and studio['provider']['terminal']['scopedStudioHardJoin']=='success' and studio['provider']['terminal']['providerReportedWholeConclusion']=='failure' and studio['currentCrc']==500 and studio['currentManifest']==499 and len(studio['allCurrentMembers'])==500 and studio['nativeRawCount']==38 and studio['browserRawCount']==432 and studio['all216OldLiteral'] is True and studio['additional254BrowserRaw'] is True,'complete immutable prior scoped Studio successfully observed and joined')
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
    n=x['path'];b=git('show',pre+':'+n);a=git('show',fmt+':'+n)
    for k,ref,data in (('before',pre,b),('after',fmt,a)):
        need(type(x[k+'_bytes'])is int and len(data)==x[k+'_bytes'] and digest(data)==x[k] and obj_digest('blob',data)==x[k+'_blob']==git('rev-parse',ref+':'+n).decode().strip(),'exact formatter raw '+k+' '+n)
    need(type(x['changed'])is bool and x['changed']==(a!=b),'exact original formatter changed flag '+n)
    current=git('show',norm+':'+n)
    need(current==(new if n==fix else wasm_after if n==wasm_fix else a) and current==read(n)==git('show',head+':'+n),'exact actual formatter V1 bytes plus only V2 and V3 approved test deletions '+n)
    projection.append({k:v for k,v in x.items()if k not in ('before_blob','after_blob')})
need(receipt['rows']==projection and type(receipt['changed'])is int and receipt['changed']==len(N) and sorted(x['path']for x in rows if x['changed'])==N,'literal actual receipt rows and changed paths')
print('R89 V3 root source/historical formatter and original partial+Studio reuse proof PASS canonical31=',len(C),'product=',len(P),'formatter_rows=',len(rows),'changed=',len(N),'source=',len(S),'helper=',len(H),'commands=',len(commands),sep='')
PY
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R89_ROOT_CORRECTED_V3_EXACT helper=%s tree=%s normalized=%s normalized_v2=%s formatted_v1=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$middle" "$formatted" "$product" "$canonical" "$base"
