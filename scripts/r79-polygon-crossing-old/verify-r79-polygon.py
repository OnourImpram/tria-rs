#!/usr/bin/env python3
"""Strict old/corrected native polygon boundary proof guard over actual raw logs."""
import argparse,collections,hashlib,json,math,re,struct
from fractions import Fraction as F
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:dict(bytes=len(b),sha256=H(b))
ORACLE_SHA='371663e9b85027ebf39206866b655a154b1d46f9556f7f4553e3b08f5cc9a0c8'
OFFICIAL_SHA='47a178ae4d95e5481eb82bdb2f5d2c7a657aa12e0ccf893dfd99b51a5780dad1'
PRIOR_TESTS=['r79_prior_large_valid_and_typed_denials','r79_prior_private_ply_cut_policy','r79_prior_valid_polygons_and_extrusions']
RETAINED={
 'polygon':['polygon::tests::concave_contours_extrude_to_their_true_volume_in_both_directions','polygon::tests::invalid_contours_are_rejected','polygon::tests::long_outlines_take_little_more_than_linear_work','polygon::tests::many_holes_keep_the_exact_area','polygon::tests::random_star_contours_with_a_hole_triangulate'],
 'extrude':['extrude::tests::bevels_are_closed_with_the_exact_volume_and_size','extrude::tests::bevels_that_close_gaps_and_wrong_settings_are_errors','extrude::tests::shapes_follow_curves_without_turning_around_them','extrude::tests::sharp_corners_are_cut_short','extrude::tests::steps_add_rows_and_side_uvs_measure_lengths'],
}
def need(v,msg):
    if not v:raise AssertionError(msg)
def oracle(path):
    b=path.read_bytes();need(H(b)==ORACLE_SHA,'exact independent polygon oracle');return json.loads(b)
def f64word(n):return struct.pack('>d',float(n)).hex()
def value(w):
    need(re.fullmatch('[0-9a-f]{8}',w) is not None,'literal f32 word')
    v=struct.unpack('>f',bytes.fromhex(w))[0];need(math.isfinite(v),'finite complete raw component');return F(v)
def points(words,arity=2):
    raw=words.split(',') if isinstance(words,str) else words;need(len(raw)%arity==0,'tuple arity')
    vals=[value(v) for v in raw];return [tuple(vals[i:i+arity]) for i in range(0,len(vals),arity)]
def ids(s):
    need(re.fullmatch(r'\d+(?:,\d+)*',s) is not None,'complete decimal indices');return [int(x) for x in s.split(',')]
def turn(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def area2(r):return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(r,r[1:]+r[:1]))
def tri_area(p,I):
    need(len(I)%3==0 and all(i<len(p) for i in I),'validated full index range')
    a=[turn(*(p[i] for i in I[k:k+3])) for k in range(0,len(I),3)]
    need(all(v>0 for v in a),'strict positive authored planar triangles')
    return sum(a)
def boundary(p,I,rings):
    expected={};at=0
    for i,r in enumerate(rings):
        ccw=(area2(r)>0)==(i==0)
        for j in range(len(r)):
            a,b=at+j,at+(j+1)%len(r);expected[min(a,b),max(a,b)]=1 if (a<b)==ccw else -1
        at+=len(r)
    need(at==len(p),'complete flattened rings')
    edges=collections.defaultdict(lambda:[0,0])
    for k in range(0,len(I),3):
        t=I[k:k+3]
        for j in range(3):
            a,b=t[j],t[(j+1)%3];e=edges[min(a,b),max(a,b)];e[0]+=1;e[1]+=1 if a<b else -1
    for key,(count,direction) in edges.items():
        need((count,direction)==((1,expected.pop(key)) if key in expected else (2,0)),'exact directed boundary and paired internal edges')
    need(not expected,'all authored boundary edges retained')
def parse_marker(text,expected_type,case,keys):
    seq=text.split(' ');need(seq[:2]==['R79_POLYGON_'+expected_type,'case='+case],('marker chronology',expected_type,case))
    fields=[w.split('=',1) for w in seq[2:]];need([v[0] for v in fields]==keys,'exact marker fields')
    return {k:v for k,v in fields}
def input_row(m,n,c):
    want='R79_POLYGON_INPUT case='+n+' api='+c['api']+' outer='+','.join(c['outer'])+' holes='+(';'.join(','.join(h) for h in c['holes']) or '-')
    need(m==want,'exact represented authored boundary '+n)
def cross_row(m,n,c):
    want='R79_POLYGON_CROSS case='+n+' pairs='+','.join(f"{r['pair'][0]}:{r['pair'][1]}" for r in c['crossings'])+' signed_area2_bits='+c['signedArea2Bits']
    need(m==want,'exact independent strict crossing and signed winding-area '+n)
def tri_row(m,n,c,old=False):
    d=parse_marker(m,'TRI',n,['indices','area2_bits']);I=ids(d['indices'])
    rings=[points(c['outer'])]+[points(h) for h in c['holes']];p=[v for r in rings for v in r]
    need(f64word(tri_area(p,I))==d['area2_bits']==c['area2Bits'],'independent positive triangle sum equals exact winding area')
    if old:need(I==c['oldSourcePredictedIndices'],'exact modeled invalid old indices, now actual')
    else:
        need(len(I)==3*c['triangles'],'complete valid triangle count');boundary(p,I,rings)
    return I
def parse_mesh(m,n):
    d=parse_marker(m,'MESH',n,['vertices','positions','normals','uv','indices','bounds'])
    p=points(d['positions'],3);normal=points(d['normals'],3);uv=points(d['uv'],2);I=ids(d['indices']);bounds=points(d['bounds'],3)
    need(int(d['vertices'])==len(p)==len(normal)==len(uv) and len(I)%3==0 and all(i<len(p) for i in I),'complete mesh streams and index range')
    need(bounds==[tuple(min(q[i] for q in p) for i in range(3)),tuple(max(q[i] for q in p) for i in range(3))],'exact mesh bounds')
    return p,normal,uv,I
def shape_row(m,n,c,I,ply=False):
    p,norm,uv,actual=parse_mesh(m,n);q=points(c['outer'])+[v for h in c['holes'] for v in points(h)]
    need(p==[(*v,F(0)) for v in q] and norm==[(F(0),F(0),F(1))]*len(p) and uv==([(F(0),F(0))]*len(p) if ply else q) and actual==I,'complete shape/legacy PLY vertex and index witness')
def extrude_row(m,n,c,I,valid):
    p,norm,uv,indices=parse_mesh(m,n)
    rings=[points(c['outer'])]+[points(h) for h in c['holes']];q=[v for r in rings for v in r];k=len(q)
    # Inputs used here already have the expected normalized winding.
    need(all((area2(r)>0)==(i==0) for i,r in enumerate(rings)),'own extrusion input winding')
    expected=[(*v,F(2)) for v in q]+[(*v,F(0)) for v in q]
    cap=I+[i for a,b,c0 in zip(I[::3],I[1::3],I[2::3]) for i in (a+k,c0+k,b+k)]
    for ring in rings:
        for a,b in zip(ring,ring[1:]+ring[:1]):
            start=len(expected);expected.extend([(*a,F(0)),(*b,F(0)),(*a,F(2)),(*b,F(2))])
            cap.extend([start,start+1,start+3,start,start+3,start+2])
    need(p==expected and indices==cap,'exact extrusion cap/wall order and complete represented positions')
    need(norm[:k]==[(F(0),F(0),F(1))]*k and norm[k:2*k]==[(F(0),F(0),F(-1))]*k,'exact opposed cap normals')
    need(uv[:2*k]==q+q,'exact cap authored UVs')
    # Exact coordinate edge pairing and volume, independent of indexed seam copies.
    if valid:
        edges=collections.defaultdict(lambda:[0,0]);vol=F(0)
        for j in range(0,len(indices),3):
            t=[p[i] for i in indices[j:j+3]];a,b,c0=t
            vol+=sum(a[i]*(b[(i+1)%3]*c0[(i+2)%3]-b[(i+2)%3]*c0[(i+1)%3]) for i in range(3))
            for a,b in zip(t,t[1:]+t[:1]):
                need(a!=b,'no geometric zero edge');e=edges[min(a,b),max(a,b)];e[0]+=1;e[1]+=1 if a<b else -1
        need(all(e==[2,0] for e in edges.values()) and vol==F(c['area2Exact'])*6,'exact closed outward extrusion and independent volume6')
    return len(p),len(indices)//3
def selected(data,rc,phase,mode,o):
    s=data.decode();need('error[E' not in s and 'could not compile' not in s and not re.search(r'(?m)^error:(?! test failed,)',s),'actual Rust runtime, no setup/compile red')
    old=phase=='desired' and mode=='old'
    tests=PRIOR_TESTS if phase=='prior' else ['r79_desired_'+n.replace('-','_') for n in sorted(o['desired'])]
    count=len(tests);passed=0 if old else count;failed=count if old else 0
    need(rc==(101 if old else 0),'exact cargo process exit')
    need(re.findall(r'(?m)^running (\d+) tests?\s*$',s)==[str(count)],'exact selected harness count')
    want=f"test result: {'FAILED' if old else 'ok'}. {passed} passed; {failed} failed; 0 ignored; 0 measured; {10-count} filtered out; finished in "
    need(len(re.findall(r'(?m)^'+re.escape(want)+r'[0-9.]+s$',s))==1,'exact terminal actual summary')
    markers=[];starts=[]
    for l in s.splitlines():
        if 'R79_POLYGON_' not in l:continue
        m=re.fullmatch(r'(?:test (r79_[a-z0-9_]+) \.\.\. )?(R79_POLYGON_.*)',l);need(m is not None,'exact unaltered native marker framing')
        if m[1]:starts.append(m[1])
        markers.append(m[2])
    need(starts==tests,'all actual selected named test starts')
    pos=0
    def take():
        nonlocal pos
        need(pos<len(markers),'missing raw marker');v=markers[pos];pos+=1;return v
    def deny(n,error='InvalidPrimitive'):need(take()==f'R79_POLYGON_DENIAL case={n} error={error}','exact typed denial '+n)
    extra={}
    if phase=='prior':
        c=o['prior']['large-parabola'];input_row(take(),'large-parabola',c);tri_row(take(),'large-parabola',c)
        for n in o['priorDenials']:deny(n)
        deny('vertex-cap','TooManyVertices')
        c=o['desired']['cross-base'];shape_row(take(),'private-ply-legacy',c,c['oldSourcePredictedIndices'],ply=True);shape_row(take(),'private-ply-bounded',c,c['oldSourcePredictedIndices'],ply=True)
        deny('private-ply-corner-cap','PLY_polygon_corner_limit_exceeded')
        ti={}
        for n in o['priorOrder']:
            c=o['prior'][n];input_row(take(),n,c);ti[n]=tri_row(take(),n,c)
        c=o['prior']['one-hole'];shape_row(take(),'valid-shape-hole',c,ti['one-hole'])
        need(extrude_row(take(),'valid-extrude-hole',c,ti['one-hole'],True)==(48,32),'exact complete valid extrusion roster')
        need(take()=='R79_POLYGON_VOLUME case=valid-extrude-hole volume6_bits='+f64word(264)+' closed=true','exact independent volume marker')
    else:
        for n,c in sorted(o['desired'].items()):
            input_row(take(),n,c);cross_row(take(),n,c)
            if not old:deny(n)
            elif c['api']=='triangulate':tri_row(take(),n,c,True)
            elif c['api']=='shape':shape_row(take(),n,c,c['oldSourcePredictedIndices'])
            else:need(extrude_row(take(),n,c,c['oldSourcePredictedIndices'],False)==(36,20),'complete invalid old extrusion roster')
    need(pos==len(markers)==o['counts'][phase+'Markers'],'exact complete marker roster')
    if old:
        want={('r79_desired_'+n.replace('-','_'),str(c['oldPanicLine']),n) for n,c in o['desired'].items()}
        m=re.findall(r"(?m)^thread '([^']+)' \([^\n]+\) panicked at (?:[^\n]*?/)?tests/r79_polygon_crossings\.rs:(\d+):\d+:\s*\nR79 proper boundary crossing must be rejected: ([a-z-]+)$",s)
        need(len(m)==7 and set(m)==want and s.count('panicked at')==7 and len(re.findall(r'(?m)^FAILED$',s))==7,'sole exact old runtime boundary assertion failures')
    else:need('panicked at' not in s and 'FAILED' not in s and len(re.findall(r'(?m)^ok$',s))==count,'every named selected success')
    return dict(exit=rc,passed=passed,failed=failed,tests=tests,markers=len(markers),markerSHA256=H('\n'.join(markers).encode()),actualLog=row(data),**extra)
def retained(data,rc,group):
    s=data.decode();names=RETAINED[group]
    need(rc==0 and 'panicked at' not in s and 'error[E' not in s,'actual retained existing lib suite')
    need(re.findall(r'(?m)^test (\S+) \.\.\. ok$',s)==names,'exact retained named tests '+group)
    need(len(re.findall(r'(?m)^test result: ok\. 5 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s$',s))==1,'exact retained aggregate')
    return dict(exit=rc,passed=5,tests=names,actualLog=row(data))
def official(b,o):
    need(H(b)==OFFICIAL_SHA,'complete local official r188 actual raw identity')
    data=json.loads(b);need(data['revision']=='188' and data['oracleSHA256']==ORACLE_SHA and data['validCases']==7 and data['invalidObservedCases']==2,'bound official reference')
    for c in data['cases']:
        n=c['case'];target=o['prior'][n] if c['validInput'] else o['desired'][n]
        rings=[points(target['outer'])]+[points(h) for h in target['holes']];p=[v for r in rings for v in r]
        total=tri_area(p,[i for t in c['indices'] for i in t])
        need(f64word(total)==c['sumArea2Bits'],'independent official raw triangle sum')
        if c['validInput']:need(f64word(total)==target['area2Bits'],'valid official area parity')
        else:need(total==21 and f64word(total)!=target['area2Bits'],'descriptive invalid official outcome, not validity contract')
    return dict(receipt=row(b),validCases=7,invalidObservedCases=2)
def audit(root,mode,o,old=None):
    profiles={}
    for p in ('debug','release'):
        d=root/p;profiles[p]={}
        for phase in ('prior','desired'):
            profiles[p][phase]=selected((d/(phase+'.log')).read_bytes(),int((d/(phase+'.exit')).read_text()),phase,mode,o)
        for group in RETAINED:
            profiles[p][group]=retained((d/(group+'.log')).read_bytes(),int((d/(group+'.exit')).read_text()),group)
    for phase in ('prior','desired'):
        need(profiles['debug'][phase]['markerSHA256']==profiles['release'][phase]['markerSHA256'],'exact cross-profile complete marker rows')
    result=dict(mode=mode,classification='actual_old_polygon_crossing_admission' if mode=='old' else 'actual_corrected_polygon_crossing_rejection',profiles=profiles,official=official((root/'official.actual.json').read_bytes(),o),exactCrossProfileRaw=True,priorMarkers=27,desiredMarkers=21)
    if mode=='corrected':
        need(old and old['classification']=='actual_old_polygon_crossing_admission' and old['exactCrossProfileRaw'],'immutable admitted old actual')
        for p in ('debug','release'):
            need(profiles[p]['prior']['markerSHA256']==old['profiles'][p]['prior']['markerSHA256'],'complete healthy mesh/tri/PLY old-new byte identity')
        result['oldHealthyExact']=True
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--oracle',type=Path,required=True);p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('old','corrected'),required=True);p.add_argument('--old-receipt',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    o=oracle(a.oracle);old=json.loads(a.old_receipt.read_bytes()) if a.old_receipt else None
    r=audit(a.root,a.mode,o,old);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(r['classification'])
if __name__=='__main__':main()
