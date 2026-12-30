#!/usr/bin/env python3
"""Strict current corrected Physics source closure; original independent oracle and exact formatter proof."""
import argparse,hashlib,json,os,re,runpy,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'prior-old/verify-source.py'),run_name='r97_exact_original_source')
P=OLD['P'];info,git,commit,snap,check_file=map(OLD.get,('info','git','commit','snap','check_file'))
F=P['fixture']['path'];PRODUCT={'crates/tria-physics/src/lib.rs','crates/tria-geometry/src/lib.rs','crates/tria-geometry/src/vox.rs'}
PROD='crates/tria-physics/src/lib.rs'
PRODUCT_PIN={'bytes':189393,'sha256':'cbc0978539ee0b30c7407453f94ad2b865da31b8e6a7cb21a07538675db2e298','blob':'be4b5a6dd13b5cffe43b9a618fe79ebb9e7459cf','mode':'100644'}
ROOT='scripts/r97-corrected-root'
ORACLE_PIN={'bytes':19975,'sha256':'ede5d7577d2d2d7336e59def7361bb7caa31c366c09775b5dee20986d978bb55'}
EXPECTED_PIN={'bytes':42823,'sha256':'1922bb1879100432288d4edb18dbb3df09e7cb00fbaa70cf7f4396cdd4845ca2'}
def strict(b):
    def pairs(v):
        d={}
        for k,x in v:assert k not in d,k;d[k]=x
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p):
    assert p.is_file()and not p.is_symlink()and p.resolve()==p;return p.read_bytes()
def tracked(repo,head,path):
    b=read(repo/path);assert b==git(repo,'show',head+':'+path);return b
def delta(repo,a,b):
    rows={}
    for l in git(repo,'diff','--name-status','--no-renames',a,b,'--',*P['focus']).decode().splitlines():
        s,n=l.split('\t');assert s in ('A','M')and n not in rows;rows[n]=s
    return rows
def token_projection(b):
    # Entire frozen authored source is ASCII. Strings, identifiers, numbers,
    # comments and punctuation retained exactly. Ignore only lexical
    # whitespace and optional trailing separators before matched delimiters.
    # Parentheses require an earlier comma at that delimiter depth, so a
    # single-element tuple cannot be mistaken for a parenthesized expression.
    s=b.decode('ascii')
    pat=re.compile(r'//[^\n]*|"(?:[^"\\]|\\.)*"|[A-Za-z_][A-Za-z0-9_]*|[0-9][A-Za-z0-9_]*|[^\s]')
    raw=[m.group().rstrip()for m in pat.finditer(s)]
    out=[];stack=[];removed=[]
    for i,t in enumerate(raw):
        if t in ('{','[','('):stack.append([t,0])
        if t==',' and i+1<len(raw) and stack:
            closing={"{":"}","[":"]","(":")"}[stack[-1][0]]
            if raw[i+1]==closing and (closing!=')' or stack[-1][1]>0):
                removed.append(i);continue
            stack[-1][1]+=1
        if t in ('}',']',')'):
            assert stack and {'{':'}','[':']','(':')'}[stack.pop()[0]]==t
        out.append(t)
    assert not stack
    def encode(rows):return json.dumps(rows,ensure_ascii=True,separators=(',',':')).encode()
    # The sequence and exact removed positions are recorded; reinsert at
    # original positions to prove projection inverse, no fixture is rewritten.
    inv=out[:]
    for i in removed:inv.insert(i,',')
    assert inv==raw
    return out,dict(rawTokens=len(raw),projectionTokens=len(out),trailingCommaPositions=removed,rawTokenPin=info(encode(raw)),projectedTokenPin=info(encode(out)),inverseExact=True)
def fixture_tokens(before,after):
    a,pa=token_projection(before);b,pb=token_projection(after)
    assert a==b,'formatter fixture token projection differs; require review, never weaken oracle'
    return dict(before=pa,after=pb,exactProjection=True,stringsNumbersCommentsAndOtherTokensLiteral=True)
def format_join(repo,pre,norm,pre_scope,current_scope,rows,receipt):
    assert receipt['preformat']==pre['commit'] and receipt['tree']==pre['tree'] and receipt['base']==P['base']
    assert len(receipt['commands'])==15 and all(x['status']==0 for x in receipt['commands'])
    manifests=['Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml']
    commands=[dict(phase=phase,command=['cargo','fmt','--manifest-path',m,'--all']+(['--','--check']if phase=='check'else[]),status=0)for phase in ('format','format-again','check')for m in manifests]
    assert receipt['commands']==commands
    rr={x['path']:x for x in rows};assert len(rr)==len(rows) and list(rr)==sorted(rr)
    assert [{k:x[k]for k in ('path','before','after','before_bytes','after_bytes','changed')}for x in rows]==receipt['rows']
    assert set(pre_scope['files'])==set(current_scope['files'])
    expect_changed={n for n in pre_scope['files']if pre_scope['files'][n]!=current_scope['files'][n]}
    scoped=[]
    for n in sorted(pre_scope['files']):
        b,a=pre_scope['files'][n],current_scope['files'][n]
        if n in rr:
            x=rr[n]
            assert x==dict(path=n,before=b['sha256'],after=a['sha256'],before_bytes=b['bytes'],after_bytes=a['bytes'],changed=b!=a,before_blob=b['blob'],after_blob=a['blob']),n
            scoped.append(x)
        else:assert b==a,n
    assert {x['path']for x in scoped if x['changed']}==expect_changed and set(delta(repo,pre['commit'],norm['commit']))==expect_changed
    assert F in rr and PROD in rr
    return scoped
def verify_current(repo,require_host=True,c=None,root_dir=None):
    if c is None:c=strict(read(HERE/'current-source.json'))
    assert c['status']=='bound_exact_normalized_and_formatter','unbound cannot certify actual source'
    chain=c['chain'];assert len(chain)==4 and chain[:2]==[dict(commit=P['base'],tree=P['baseTree'],parents=P['baseParents']),dict(commit=P['canonical'],tree=P['canonicalTree'],parents=[P['base']])]
    for i,x in enumerate(chain):
        assert commit(repo,x['commit'],x['tree'],x['parents'])==x
        if i:assert x['parents']==[chain[i-1]['commit']]
    base,canon,pre,norm=chain
    prior=c['oldHelper'];assert prior==dict(commit='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc',tree='f833a50fee93eec2bcf4474f76c8895723b43ff9',parents=[canon['commit']])
    assert commit(repo,prior['commit'],prior['tree'],prior['parents'])==prior
    head=git(repo,'rev-parse','HEAD').decode().strip();tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip()
    if require_host:
        assert head==os.environ['GITHUB_SHA'];helper=commit(repo,head,tree,[norm['commit']])
        assert not git(repo,'status','--porcelain','--untracked-files=no')
        root_dir=repo/ROOT
        for n,h in c['originalOwnerCopies'].items():
            curr=tracked(repo,head,str((HERE/'prior-old'/n).relative_to(repo)))
            assert info(curr)==h and curr==git(repo,'show',prior['commit']+':scripts/r97-center-impulse-old/'+n)
    else:
        assert (head,tree)==(norm['commit'],norm['tree']);helper=None
        assert not git(repo,'status','--porcelain','--untracked-files=all')
    assert snap(repo,base['commit'])==P['baseScope']
    canon_scope=OLD['projected']();assert canon_scope==c['canonicalScope']==snap(repo,canon['commit'])==snap(repo,prior['commit'])
    pre_scope=snap(repo,pre['commit']);scope=snap(repo,norm['commit'])
    assert pre_scope==c['preformatScope'] and scope==c['normalizedScope']==snap(repo,head)
    assert pre_scope['files'][PROD]==PRODUCT_PIN
    assert set(delta(repo,canon['commit'],pre['commit']))==PRODUCT, 'only own physics product and known cross-owner VOX sources'
    assert len(canon_scope['files'])==125 and len(scope['files'])==len(pre_scope['files'])==126
    for n,v in canon_scope['files'].items():
        if n not in PRODUCT:assert pre_scope['files'][n]==v,n
    for n,v in scope['files'].items():
        check_file(repo,n,v,head);assert git(repo,'show',head+':'+n)==git(repo,'show',norm['commit']+':'+n),n
    fr=c['formatter'];assert set(fr)=={'run','job','artifact','archive','log','receipt','rows','rootGuard','scopedRows'}
    assert all(type(fr[k]) is int and fr[k]>0 for k in ('run','job','artifact'))
    root_dir=root_dir.resolve()
    r_b=read(root_dir/'formatter-receipt.json');r_rows=read(root_dir/'formatter-rows.json');r_guard=read(root_dir/'verify.sh')
    assert info(r_b)==fr['receipt'] and info(r_rows)==fr['rows'] and info(r_guard)==fr['rootGuard']
    receipt,rows=strict(r_b),strict(r_rows)
    assert format_join(repo,pre,norm,pre_scope,scope,rows,receipt)==fr['scopedRows']
    before=git(repo,'show',canon['commit']+':'+F);assert before==git(repo,'show',pre['commit']+':'+F)
    after=tracked(repo,head,F);assert fixture_tokens(before,after)==c['fixtureTokens']
    return dict(classification='actual_r97_center_impulse_corrected_exact_focused_source'if require_host else'preflight_only_exact_source_no_runtime',chain=chain+([helper]if helper else[]),scope=scope,canonicalScope=canon_scope['closure'],preformatScope=pre_scope['closure'],formatter=fr,fixtureTokens=c['fixtureTokens'],threeJsPhysicsCounterpart=False)
def oracle(repo):
    c=strict(read(HERE/'current-source.json'));verify_current(repo,c=c)
    o=read(HERE/'prior-old/oracle.py');e=read(HERE/'prior-old/expected.json')
    assert info(o)==ORACLE_PIN and info(e)==EXPECTED_PIN
    q=strict(subprocess.check_output([sys.executable,'-B',str(HERE/'prior-old/oracle.py')]))
    assert set(q)=={'oracle','source'} and q['oracle']==strict(e)
    before=git(repo,'show',P['canonical']+':'+F)
    assert q['source'].encode()==before and info(before)=={k:P['fixture'][k]for k in ('bytes','sha256')}
    assert fixture_tokens(before,read(repo/F))==c['fixtureTokens']
    return e
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--oracle',action='store_true');p=a.parse_args()
    repo=Path.cwd().resolve()
    if p.oracle:sys.stdout.buffer.write(oracle(repo))
    else:print(json.dumps(verify_current(repo),sort_keys=True,indent=2))
