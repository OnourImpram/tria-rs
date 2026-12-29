#!/usr/bin/env python3
"""Current-only exact Rustfmt literal oracle projection. Historical oracle unmodified."""
import difflib,hashlib,json,os,re,runpy,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
NAME='crates/tria/tests/r92_mat3_inverse.rs'
BEFORE={'bytes':18105,'sha256':'9206298f161ad7d1bac06142acfc21d35d4ad6b3f9ee2f09808898172b875e42'}
AFTER={'bytes':20450,'sha256':'c4eabac2cd074fd82d402aafa9352f3d2a9270d28ed57416a51ed257f40940dd'}
I=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
# Keep string and comment contents atomic, every remaining nonspace token.
# This exact frozen fixture has no nested comments or raw strings.
TOKEN=re.compile(r'//[^\n]*|/\*.*?\*/|r#*".*?"#*|"(?:\\.|[^"\\])*"|\b(?:0x[\da-fA-F_]+|\d[\w_.]*)\b|[A-Za-z_]\w*|[^\s]',re.S)
def audit(before,after):
    assert I(before)==BEFORE and I(after)==AFTER
    a,b=before.decode(),after.decode();at,bt=TOKEN.findall(a),TOKEN.findall(b)
    assert len(at)==3786 and len(bt)==3851
    additions=[]
    for op,i,j,k,l in difflib.SequenceMatcher(None,at,bt,autojunk=False).get_opcodes():
        if op=='equal':continue
        assert op=='insert' and i==j and bt[k:l]==[','] and l<len(bt) and k>=1
        assert bt[l] in (']','}')
        if bt[l]=='}':assert bt[max(0,k-3):k]==['context',':','"Mat3::inverse"']
        else:assert re.fullmatch(r'0x[0-9a-f]{8}|0\.0',bt[k-1])
        additions.append((k,bt[l]))
    assert len(additions)==65 and sum(v==']'for _,v in additions)==58 and sum(v=='}'for _,v in additions)==7
    removed={k for k,_ in additions};assert [t for k,t in enumerate(bt)if k not in removed]==at
    # The old source parser handles array trailing commas. Only this exact
    # formatter insertion in seven struct field positions needs projection.
    pattern=r'(context:\s*"Mat3::inverse"),'
    assert not re.search(pattern,a)
    projected,n=re.subn(pattern,r'\1',b);assert n==7
    restored,n=re.subn(r'(context:\s*"Mat3::inverse")(?=\s*\})',r'\1,',projected);assert n==7 and restored==b
    q=runpy.run_path(str(HERE/'old/oracle.py'));rows=q['cases']()
    # Historical source plus exact projected current literal test set. No
    # mutation of fixture, no old oracle patch, no different expected values.
    q['fixture_literals'](rows,a);q['fixture_literals'](rows,projected)
    out=(json.dumps({'format':'r92-mat3-exact-fraction-v1','rows':rows},sort_keys=True,separators=(',',':'))+'\n').encode()
    assert out==(HERE/'old/expected.json').read_bytes()
    return out
def main():
    p=json.loads((HERE/'current-pins.json').read_bytes());assert p['status']=='bound_exact_normalized_current'
    repo=Path.cwd().resolve();env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'}
    git=lambda *a:subprocess.check_output(['git','-C',str(repo),*a],env=env)
    before=git('show',p['preformat']+':'+NAME);after=git('show',p['normalized']+':'+NAME)
    assert after==git('show','HEAD:'+NAME)==(repo/NAME).read_bytes()
    for side,v in [('preformatFocused',before),('normalizedFocused',after)]:
        assert I(v)=={k:p[side]['files'][NAME][k]for k in ('bytes','sha256')}
    rows=[r for r in p['formatterFocusedRows']if r['path']==NAME];assert len(rows)==1 and rows[0]['changed']is True
    assert rows[0]['before']==BEFORE['sha256'] and rows[0]['before_bytes']==BEFORE['bytes'] and rows[0]['after']==AFTER['sha256'] and rows[0]['after_bytes']==AFTER['bytes']
    sys.stdout.buffer.write(audit(before,after))
if __name__=='__main__':main()
