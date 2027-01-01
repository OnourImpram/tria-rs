#!/usr/bin/env python3
"""Strict raw observer for the six deliberately false PLY marker forms; no runtime execution."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

ENC = ('ascii', 'binary_little_endian', 'binary_big_endian')
NL = ('lf', 'crlf')
POS = ((-.75, -.5, 0.), (.75, -.5, 0.), (-.25, .75, 0.))
UV = ((.125, .25), (.75, .5), (.25, .875))
RGB = ((255, 0, 0), (0, 255, 0), (0, 0, 255))
DECL = ('element vertex 3\n' + ''.join(f'property float {n}\n' for n in ('x','y','z','nx','ny','nz','u','v'))
        + ''.join(f'property uchar {n}\n' for n in ('red','green','blue')) + 'element face 1\nproperty list uchar int vertex_indices\n')
ASCII = b'-0.75 -0.5 0 0 0 1 0.125 0.25 255 0 0\n0.75 -0.5 0 0 0 1 0.75 0.5 0 255 0\n-0.25 0.75 0 0 0 1 0.25 0.875 0 0 255\n3 0 1 2\n'
META = 'comment literal end_header marker\n'
META_OBJ = 'obj_info literal end_header marker\n'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def wire(enc,nl,early='',late='',term='end_header\n',size=None):
    newline='\n' if nl=='lf' else '\r\n'
    def header(late):
        return f'ply\nformat {enc} 1.0\n{early}{DECL}{late}{term}'.replace('\n',newline).encode()
    if size is not None:
        late='comment '+'x'*(size-len(header('comment \n')))+'\n'
    h=header(late)
    if enc=='ascii':
        body=ASCII.replace(b'\n',newline.encode())
    else:
        order='<' if enc=='binary_little_endian' else '>'
        body=b''.join(struct.pack(order+'8f3B',*p,0.,0.,1.,*uv,*rgb) for p,uv,rgb in zip(POS,UV,RGB))+struct.pack(order+'B3i',3,0,1,2)
    return len(h),h+body

def expected(kind,old):
    rows={}
    def add(case,enc,nl,route,got,**kw):
        h,b=wire(enc,nl,**kw)
        key=(route,case,enc,nl)
        assert key not in rows
        rows[key]=(h,len(b),got,sha(b))
    for enc in ENC:
        for nl in NL:
            for route in (('legacy','bounded') if kind=='native' else ('base','asset')):
                add('plain',enc,nl,route,'mesh',early='comment harmless\nobj_info ordinary\n')
                add('missing',enc,nl,route,'denied',term='')
                add('extra',enc,nl,route,'denied',term='end_header extra\n')
                add('comment',enc,nl,route,'old-false-marker' if old else 'mesh',early=META)
                add('obj-info',enc,nl,route,'old-false-marker' if old else 'mesh',early=META_OBJ)
                for case,late in [('fake-comment','comment end_header\n'),('fake-obj-info','obj_info end_header\n')]:
                    add(case,enc,nl,route,'old-admitted' if old else 'denied',late=late,term='')
            if kind=='native':
                for case,got in [('exact-cap','mesh'),('short-cap','denied'),('source-cap','denied')]:
                    add(case,enc,nl,'bounded',got,early='comment harmless\nobj_info ordinary\n')
    for nl in NL:
        for route in (('legacy','bounded') if kind=='native' else ('base','asset')):
            tail='old-false-marker-body' if kind=='native' else 'old-false-marker'
            add('comment-tail','ascii',nl,route,tail if old else 'mesh',late='comment end_header\n')
            if kind=='web':
                add('exact-cap','ascii',nl,route,'mesh',size=65536)
                add('oversize','ascii',nl,route,'denied',size=65537)
                add('decoy-exact-cap','ascii',nl,route,'old-false-marker' if old else 'mesh',early=META,size=65536)
                add('decoy-oversize','ascii',nl,route,'old-false-marker' if old else 'denied',early=META,size=65537)
        if kind=='native':
            for case,got in [('decoy-exact-cap','mesh'),('decoy-short-cap','denied'),('decoy-source-cap','denied')]:
                add(case,'ascii',nl,'bounded','old-false-marker' if old and case!='decoy-source-cap' else got,early=META,size=65536)
    return rows

def verify(kind,old,stdout,stderr,code):
    want=expected(kind,old)
    got={}
    raw=[]
    for line in stdout.splitlines():
        if 'R110_PLY_HEADER ' not in line:
            continue
        rest=line.split('R110_PLY_HEADER ',1)[1]
        if kind=='native':
            match=re.fullmatch(r'native (\S+) (\S+) (lf|crlf) (legacy|bounded) (\d+) (\d+) (\S+)',rest)
            assert match, line
            case,enc,nl,route,h,n,status=match.groups()
            key=(route,case,enc,nl)
            value=(int(h),int(n),status)
        else:
            row=json.loads(rest)
            assert set(row)=={'entry','case','enc','nl','header','bytes','sha','got'}
            key=(row['entry'],row['case'],row['enc'],row['nl'])
            value=(row['header'],row['bytes'],row['got'],row['sha'])
        assert key not in got,key
        got[key]=value
        raw.append('R110_PLY_HEADER '+rest)
    target={k:(v[:3] if kind=='native' else v) for k,v in want.items()}
    assert got==target, {'missing':sorted(set(target)-set(got)), 'extra':sorted(set(got)-set(target)), 'different':{str(k):[got[k],target[k]] for k in got.keys() & target.keys() if got[k]!=target[k]}}
    sentinel=('R110_PLY_HEADER_METADATA_REQUIRED','R110_PLY_HEADER_STANDALONE_REQUIRED','R110_PLY_HEADER_CAP_REQUIRED')
    if kind=='native':
        titles={'healthy_real_terminators_and_malformed_controls':'ok','literal_marker_inside_metadata_is_not_the_terminator':'FAILED' if old else 'ok','metadata_marker_cannot_admit_an_unterminated_header':'FAILED' if old else 'ok','cap_counts_the_actual_terminator_not_metadata':'FAILED' if old else 'ok'}
        # With --nocapture, libtest prints the first marker on the title line and result on its own line.
        # Parse results using title positions, never an aggregate-only pass.
        observed_titles=re.findall(r'^test (\w+) \.\.\. ',stdout,re.M)
        assert len(observed_titles)==len(titles) and set(observed_titles)==set(titles),observed_titles
        for name,status in titles.items():
            m=re.search(r'^test '+re.escape(name)+r' \.\.\. (.*?)(?=^test |^failures:|\Z)',stdout,re.M|re.S)
            assert m and m.group(1).strip().endswith(status),(name,status)
        summary=re.findall(r'^test result: ([^\n]+)$',stdout,re.M)
        assert len(summary)==1 and summary[0].startswith(('FAILED. 1 passed; 3 failed' if old else 'ok. 4 passed; 0 failed')+'; 0 ignored; 0 measured; 0 filtered out;'),summary
        assert code==(101 if old else 0)
        assert stderr.count('panicked at')==(3 if old else 0)
        for s in sentinel: assert stderr.count(s)==(1 if old else 0),(s,stderr.count(s))
    else:
        titles=['real terminators and malformed controls','literal marker in comment and obj_info','fake marker cannot admit missing terminator','bounded scan counts real terminator']
        results=re.findall(r'^(ok|not ok) (\d+) - ([^\n]+)$',stdout,re.M)
        assert len(results)==8 and [int(n) for _,n,_ in results]==list(range(1,9)),results
        actual=dict((name,status=='ok') for status,_,name in results)
        assert len(actual)==8 and actual=={f'R110 {entry} {name}':not old or i==0 for entry in ('base','asset') for i,name in enumerate(titles)},actual
        for label,n in [('tests',8),('pass',2 if old else 8),('fail',6 if old else 0),('cancelled',0),('skipped',0),('todo',0)]:
            assert re.findall(r'^# '+label+r' (\d+)$',stdout,re.M)==[str(n)],label
        assert re.findall(r'^1\.\.(\d+)$',stdout,re.M)==['8']
        assert code==(1 if old else 0) and not stderr
        for s in sentinel: assert stdout.count(s)==(2 if old else 0),(s,stdout.count(s))
    return {'kind':kind,'expect':'old' if old else 'new','rows':len(got),'oldDivergences':sum(v[2].startswith('old-') for v in got.values()),'literalRowsSha256':sha(('\n'.join(raw)+'\n').encode()),'stdoutSha256':sha(stdout.encode()),'stderrSha256':sha(stderr.encode()),'exit':code}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('kind',choices=['native','web']);p.add_argument('expect',choices=['old','new']);p.add_argument('stdout',type=Path);p.add_argument('stderr',type=Path);p.add_argument('exit',type=int)
    a=p.parse_args(); print(json.dumps(verify(a.kind,a.expect=='old',a.stdout.read_text(),a.stderr.read_text(),a.exit),sort_keys=True))

if __name__=='__main__': main()
