#!/usr/bin/env python3
"""Exact R87 old native compiler source and frozen fixture closure."""
import hashlib,json,os,re,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path.cwd().resolve()
h=lambda b:hashlib.sha256(b).hexdigest()
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a])
def strict(b):
    def unique(rows):
        d={}
        for k,v in rows:
            assert k not in d,k
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def paths(ref):
    all_paths=g('ls-tree','-r','--name-only','-z',ref).decode().rstrip('\0').split('\0')
    assert len(all_paths)==len(set(all_paths))
    prefixes=tuple(f'crates/tria-{n}/' for n in ('render','geometry','math','scene','camera'))
    return sorted(n for n in all_paths if n.startswith(prefixes) or n in ('Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml') or n.startswith('.cargo/') or ((n.startswith('apps/') or n.startswith('crates/')) and n.endswith('/Cargo.toml')))
def tree(ref):return g('rev-parse',ref+'^{tree}').decode().strip()
def parents(ref):return g('show','-s','--format=%P',ref).decode().strip().split()
b=strict((here/'binding.json').read_bytes())
assert b['schema']=='tria-r87-native-anisotropy-old-source-binding-v1'
assert b['candidate']=='dbd7a29f7722ca16372fae38300ad6821f827c73' and b['acceptedTree']==b['candidateTree']=='713be7e1139f384a3cbd9c2cfbd5a901301d721b'
accepted,canonical=b['acceptedMain'],b['canonical']
head,head_tree=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert all(re.fullmatch(r'[0-9a-f]{40}',v) for v in (accepted,canonical,head,head_tree,b['canonicalTree']))
assert os.environ.get('GITHUB_SHA',head)==head
assert parents(head)==[canonical] and tree(canonical)==b['canonicalTree']
assert parents(canonical)==[accepted] and tree(accepted)==b['acceptedTree']
assert tree(b['candidate'])==b['acceptedTree']
assert not g('status','--porcelain','--untracked-files=no')
n=paths(canonical);old=paths(accepted)
assert paths(head)==n and set(old)<=set(n)
assert n== (here/'source-paths.txt').read_text().splitlines() and len(n)==b['sourceCount']
assert h((here/'source-paths.txt').read_bytes())==b['sourcePathsSha256']
s=(here/'source.sha256').read_bytes();assert h(s)==b['sourceSha256']
rows={}
for line in s.decode().splitlines():
    m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line)
    assert m and m[2] not in rows,line
    rows[m[2]]=m[1]
assert list(rows)==n
assert sorted(set(n)-set(old))==b['newClosurePaths']
for p in n:
    disk=(root/p).read_bytes()
    c=g('show',canonical+':'+p)
    assert disk==c==g('show','HEAD:'+p) and h(c)==rows[p],p
    if p in old:assert c==g('show',accepted+':'+p),p
for p,o in b['frozenFixtureFiles'].items():
    data=(root/p).read_bytes()
    blob=g('rev-parse',canonical+':'+p).decode().strip()
    assert p in b['newClosurePaths'] and len(data)==o['bytes'] and h(data)==o['sha256'] and blob==o['blob'],p
old_receipt=(here/'admitted-r86-raw.json').read_bytes();origin=(here/'admitted-r86-origin.json').read_bytes()
assert h(origin)==b['admittedR86OriginSha256'] and h(old_receipt)==b['admittedR86VerifierSha256']=='c1e33fd612aabc05a5b5300b0806846391401ab525ea3efd52d3fc0671df5159'
o=strict(origin);d=strict(old_receipt)
assert o['verifier']['sha256']==h(old_receipt) and o['verifier']['bytes']==len(old_receipt)
assert (o['run'],o['job'],o['artifact'])==(52303935266,161757607680,18054275788)
assert d['phase']=='corrected' and d['actualRaw']==5224 and d['ownRaw']==1592 and d['bytes']==5224*16384 and d['allRgbaExact'] is True and d['allDepthAnalytic'] is True
assert len(d['rawSha256'])==5224 and all(re.fullmatch('[a-f0-9]{64}',v) for v in d['rawSha256'].values())
m={k:v for k,v in d['rawSha256'].items() if '/sheen/' in k}
assert len(m)==o['retained']['raw']==1592 and o['retained']['bytes']==1592*16384
assert h(json.dumps(m,sort_keys=True,separators=(',',':')).encode())==o['retained']['sha256OfCanonicalMap']
print(head);print(head_tree);print(canonical);print(b['canonicalTree']);print(accepted);print(b['acceptedTree'])
print(f'R87_SOURCE_CHECK_PASS closure={len(n)} retained={len(old)} new={len(b["newClosurePaths"])} prior_raw={len(m)}')
