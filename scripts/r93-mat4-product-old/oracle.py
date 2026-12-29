#!/usr/bin/env python3
"""Independent exact represented R93 products and authored scene witnesses. No native/JS execution."""
import argparse,json,math,re,struct
from fractions import Fraction as F
from pathlib import Path
MAX=0x7f7fffff;SIGN=0x80000000;NAN=0x7fc00000;INF=0x7f800000
H=2**127; Z=0
I=[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
def finite(w):return w&INF!=INF
def value(w):return struct.unpack('>f',struct.pack('>I',w))[0]
def word(x):
    if math.isnan(x):return NAN
    try:return struct.unpack('>I',struct.pack('>f',x))[0]
    except OverflowError:return 0xff800000 if x<0 else INF
def fraction(w):
    assert finite(w),w
    e=(w>>23)&255;s=w&0x7fffff
    if e:s+=1<<23;e-=150
    else:e=-149
    return F(-s if w&SIGN else s)*F(2)**e
def round32(x):
    if x<0:return round32(-x)|SIGN
    if x==0:return 0
    if x>=fraction(MAX)+F(2)**103:return INF
    lo,hi=0,MAX
    while lo<hi:
        mid=(lo+hi+1)//2
        if fraction(mid)<=x:lo=mid
        else:hi=mid-1
    return min(range(lo,min(lo+1,MAX)+1),key=lambda k:(abs(fraction(k)-x),k&1))
def op(a,b,fn):
    if finite(a)and finite(b):
        q=fn(fraction(a),fraction(b))
        if q:return round32(q)
    return word(fn(value(a),value(b)))
def add(a,b):return op(a,b,lambda a,b:a+b)
def mul(a,b):return op(a,b,lambda a,b:a*b)
def rows_to_words(r):return [word(r[i][j])for j in range(4)for i in range(4)]
def row(r,vs):
    m=[x[:]for x in I];m[r]=list(vs);return m
def col(c,vs):
    m=[x[:]for x in I]
    for i,x in enumerate(vs):m[i][c]=x
    return m
def cols(updates):
    m=[x[:]for x in I]
    for j,vs in updates.items():
        for i,v in enumerate(vs):m[i][j]=v
    return m
def affine(s,t):
    r=[x[:]for x in I];r[0][0]=s;r[0][3]=t;return r
def legacy(a,b):
    result=[]
    for j in range(4):
        for i in range(4):
            q=[mul(a[i+4*k],b[4*j+k])for k in range(4)]
            result.append(add(add(add(q[0],q[1]),q[2]),q[3]))
    return result
def exact(a,b):
    if not all(map(finite,a+b)):return None
    return [sum(fraction(a[i+4*k])*fraction(b[4*j+k])for k in range(4))for j in range(4)for i in range(4)]
def exactly_f64(x):
    y=float(x);return math.isfinite(y)and F(y)==x

def direct_cases():
    # Authors supply exact dyadic matrices, not values obtained from the engine.
    negzero=-0.0;small=2.**-100
    dual=cols({0:(2,3,2,0),1:(1,1,1,0)})
    shear=[[1,2,0,3],[0,1,-2,0],[1,0,1,-1],[0,0,F(1,2),1]]
    shear2=[[2,0,1,1],[-1,1,0,0],[0,2,1,3],[F(1,2),0,0,1]]
    nonfinite=row(0,(H,1,-H,0));nonfinite[1][1]=math.nan
    mixed=row(0,(H,1,-H,0));mixed[1][0]=H
    cases=[
      ('positive_affine_translation','recover',affine(H,-H),affine(.5,2),True),
      ('reflected_affine_translation','recover',affine(-H,H),affine(.5,2),True),
      ('double_overflow_and_retained_finite_lane','recover',row(0,(H,1,-H,0)),dual,False),
      ('intermediate_add_overflow','recover',row(0,(H,H,-H,-H)),col(0,(1,1,1,1)),True),
      ('projective_bottom_row','recover',row(3,(H,-H,0,1)),col(3,(2,2,0,1)),True),
      ('lost_low_after_overflow','recover',row(0,(H,H,1,-H)),col(0,(2,-1,3,1)),False),
      ('ordinary_translation_times_scale','healthy',affine(1,3),affine(2,0),True),
      ('ordinary_scale_times_translation','healthy',affine(2,0),affine(1,3),True),
      ('ordinary_projective_shear','healthy',shear,shear2,True),
      ('finite_old_cancellation_retained','healthy',row(0,(H,1,-H,0)),col(0,(1,1,1,0)),False),
      ('finite_signed_zero_retained','healthy',row(0,(negzero,negzero,negzero,negzero)),I,False),
      ('finite_product_underflow_retained','healthy',affine(small,0),affine(small,0),False),
      ('truly_unrepresentable_product','deny',affine(H,0),affine(2,0),False),
      ('uncertified_huge_plus_unit','deny',row(0,(H,-H,H,1)),col(0,(2,2,1,1)),False),
      ('nonfinite_input_blocks_retry','deny',nonfinite,col(0,(2,3,2,0)),False),
      ('mixed_recoverable_and_unrepresentable','deny',mixed,col(0,(2,3,2,0)),False),
    ]
    ret=[]
    for name,cls,x,y,official in cases:
        a,b=map(rows_to_words,(x,y));o=legacy(a,b);ex=exact(a,b);bad=[i for i,v in enumerate(o)if not finite(v)]
        cert=[]if ex is None else [i for i in bad if exactly_f64(ex[i])and finite(round32(ex[i]))]
        required=o[:]
        if cls=='recover':
            assert bad and cert==bad and ex is not None,name
            for i in bad:required[i]=round32(ex[i]);assert finite(required[i])and fraction(required[i])==ex[i]
            assert required!=o and all(map(finite,required)),name
        elif cls=='healthy':assert not bad,name
        else:assert bad and (ex is None or cert!=bad),name
        # Retained legitimate finite loss is intentionally not 'repaired',
        # including another finite cell inside a recovered matrix.
        if name=='double_overflow_and_retained_finite_lane':assert bad==[0]and required[0]==word(3)and o[4]==required[4]==0 and ex[4]==1
        if name=='finite_old_cancellation_retained':assert o[0]==required[0]==0 and ex[0]==1
        if name=='finite_signed_zero_retained':assert o[0]==SIGN and required==o
        if name=='finite_product_underflow_retained':assert o[0]==0 and ex[0]>0
        if name=='mixed_recoverable_and_unrepresentable':assert cert==[0]and bad==[0,1]
        if name=='uncertified_huge_plus_unit':assert ex[0]==H+1 and not exactly_f64(ex[0])
        if official:
            assert ex is not None and all(map(finite,required))
            js=[word(sum(float(fraction(a[i+4*k]))*float(fraction(b[4*j+k]))for k in range(4)))for j in range(4)for i in range(4)]
            assert [0 if w&0x7fffffff==0 else w for w in js]==[0 if w&0x7fffffff==0 else w for w in required]
        ret.append({'name':name,'classification':cls,'lhs':a,'rhs':b,'legacy':o,'required':required,'exact':None if ex is None else [str(x)for x in ex],'certifiedFailedSlots':cert,'oldNonfiniteSlots':bad,'official':official})
    assert (sum(r['classification']=='recover' for r in ret),sum(r['classification']=='healthy' for r in ret),sum(r['classification']=='deny' for r in ret))==(6,6,4)
    return ret

def affine_words(scale,tx):return rows_to_words(affine(scale,tx))
def trs_words(scale,tx):return [word(tx),0,0,word(1),0,0,0,word(scale),word(1),word(1)]
def authored_row(i,parent,children,name,visible,scale,tx):return [i,parent,children,name,visible,trs_words(scale,tx),affine_words(scale,tx)]
def world_result(words):return {'ok':words}
def err():return {'err':'InvalidTransform'}
def all_world(words,parents,visible):
    return {'single':[world_result(w)for w in words],'snapshot':world_result([[i,parents[i],w,visible[i]]for i,w in enumerate(words)]),'matrices':world_result([[i,w]for i,w in enumerate(words)]),'visitExit':world_result(None),'visitRows':[[i,parents[i],w,visible[i]]for i,w in enumerate(words)]}
def partial_world(words,parents,visible,invalid):
    stop=min(invalid);return {'single':[err() if i in invalid else world_result(w)for i,w in enumerate(words)],'snapshot':err(),'matrices':err(),'visitExit':err(),'visitRows':[[i,parents[i],w,visible[i]]for i,w in enumerate(words[:stop])]}
def scene_cases():
    ret=[]
    for name,s,visible in [('positive_world',H,True),('reflected_hidden_world',-H,False),('ordinary_world',2,True)]:
        local=[affine_words(s,-s),affine_words(.5,2),affine_words(1,-1),affine_words(1,4)]
        child=affine_words(F(s,2),s);grand=affine_words(F(s,2),F(s,2));words=[local[0],child,grand,local[3]]
        assert exact(local[0],local[1])==list(map(fraction,child)) and exact(child,local[2])==list(map(fraction,grand))
        parents=[None,0,1,None];vis=[visible,visible,visible,True]
        authored=[authored_row(0,None,[1],'parent',visible,s,-s),authored_row(1,0,[2],'child',True,.5,2),authored_row(2,1,[],'grandchild',True,1,-1),authored_row(3,None,[],'other root',True,1,4)]
        required=all_world(words,parents,vis);is_red=not all(map(finite,legacy(local[0],local[1])))
        assert is_red==(name!='ordinary_world');old=partial_world(words,parents,vis,{1,2})if is_red else required
        ret.append({'name':name,'classification':'recover'if is_red else 'healthy','rootScale':word(s),'rootVisible':visible,'authored':authored,'requiredWords':words,'old':old,'required':required})
    return ret

def duplicate_cases():
    ret=[]
    for name,s,tx,dtx,old_failure in [('finite_duplicate',F(1,2),2,-H,True),('true_overflow_duplicate',2,0,0,True)]:
        src=affine_words(s,tx);child=affine_words(1,-1);dst=affine_words(H,dtx);tail=affine_words(1,0)
        sourcechild=affine_words(s,F(tx)-s);assert exact(src,child)==list(map(fraction,sourcechild));beforewords=[src,sourcechild,dst,dst]
        parents=[None,0,None,2];vis=[True,False,True,True];before=all_world(beforewords,parents,vis)
        authored=[authored_row(0,None,[1],'source',True,s,tx),authored_row(1,0,[],'source child',False,1,-1),authored_row(2,None,[3],'destination',True,H,dtx),authored_row(3,2,[],'tail',True,1,0)]
        assert not all(map(finite,legacy(dst,src)))
        old={'mapping':err(),'authored':authored,'world':before,'revisionChanged':False,'roots':[0,2],'len':4}
        if name=='finite_duplicate':
            copy=affine_words(F(H,2),H);copychild=affine_words(F(H,2),F(H,2));assert exact(dst,src)==list(map(fraction,copy))and exact(copy,child)==list(map(fraction,copychild))
            afterwords=beforewords+[copy,copychild];afterauth=[*authored[:2],authored_row(2,None,[3,4],'destination',True,H,dtx),authored[3],authored_row(4,2,[5],'source',True,s,tx),authored_row(5,4,[],'source child',False,1,-1)]
            required={'mapping':world_result([[0,4],[1,5]]),'authored':afterauth,'world':all_world(afterwords,parents+[2,4],vis+[True,False]),'revisionChanged':True,'roots':[0,2],'len':6}
        else:
            assert not all(map(finite,[round32(x)for x in exact(dst,src)]));afterwords=beforewords;required=old
        ret.append({'name':name,'classification':'recover'if name=='finite_duplicate'else 'deny','sourceScale':word(s),'sourceTranslation':word(tx),'destinationTranslation':word(dtx),'authoredBefore':authored,'beforeWorld':before,'beforeWords':beforewords,'requiredWords':afterwords,'old':old,'required':required})
    denied=ret[1];auth=[*denied['authoredBefore'][:2],authored_row(2,None,[3,4],'destination',True,H,0),denied['authoredBefore'][3],authored_row(4,2,[],'overflow',True,2,0)];words=denied['beforeWords']+[None]
    extra={'name':'true_overflow_world_after_rejected_copy','classification':'deny','authored':auth,'old':partial_world(words,[None,0,None,2,2],[True,False,True,True,True],{4}),'required':partial_world(words,[None,0,None,2,2],[True,False,True,True,True],{4})}
    return ret,extra

def render_arr(v):return '['+', '.join(f'0x{x:08x}'for x in v)+']'
def render_matrix_list(rows):return '[\n'+''.join('    '+render_arr(r)+',\n'for r in rows)+']'
def expected():
    cases=direct_cases();world=scene_cases();dup,extra=duplicate_cases()
    return {'schema':'tria-r93-mat4-product-independent-fraction-v1','nativeRuntime':False,'direct':cases,'world':world,'duplicate':dup,'overflowWorld':extra,'runtimeExpectations':{'oldRed':9,'healthy':4,'directRows':16,'sceneWorldRows':4,'duplicateRows':2,'allRawRowsPerProfile':22,'officialCases':sum(x['official']for x in cases)}}
def emit_rust(x):
    print('const CASES: [Case; 16] = [')
    for r in x['direct']:
        print('    Case {name: "'+r['name']+'", lhs: '+render_arr(r['lhs'])+', rhs: '+render_arr(r['rhs'])+', legacy: '+render_arr(r['legacy'])+', required: '+render_arr(r['required'])+', recover: '+('true'if r['classification']=='recover'else'false')+'},')
    print('];')
    for name,rows in [('WORLD_POSITIVE',x['world'][0]['requiredWords']),('WORLD_REFLECTED',x['world'][1]['requiredWords']),('WORLD_ORDINARY',x['world'][2]['requiredWords']),('DUP_FINITE_BEFORE',x['duplicate'][0]['beforeWords']),('DUP_FINITE_AFTER',x['duplicate'][0]['requiredWords']),('DUP_DENY_BEFORE',x['duplicate'][1]['beforeWords'])]:
        print(f'const {name}: [Words; {len(rows)}] = '+render_matrix_list(rows)+';')

def fixture_literals(path,x):
    s=path.read_text();start=s.index('// BEGIN INDEPENDENT FIXTURE WORDS');end=s.index('// END INDEPENDENT FIXTURE WORDS');q=s[start:end]
    rows=re.findall(r'Case\s*\{\s*name:\s*"([a-z0-9_]+)",\s*lhs:\s*\[([^\]]*)\],\s*rhs:\s*\[([^\]]*)\],\s*legacy:\s*\[([^\]]*)\],\s*required:\s*\[([^\]]*)\],\s*recover:\s*(true|false)\s*,?\s*\}',q)
    def ws(t):
        parts=[p.strip()for p in t.strip().rstrip(',').split(',')];assert all(re.fullmatch(r'0x[0-9a-f]{8}',v)for v in parts);return list(map(lambda v:int(v,16),parts))
    assert len(rows)==len(x['direct'])==16
    for (name,*w,rec),r in zip(rows,x['direct'],strict=True):assert name==r['name']and [ws(z)for z in w]==[r[k]for k in ('lhs','rhs','legacy','required')]and (rec=='true')==(r['classification']=='recover')
    for name,rr in [('WORLD_POSITIVE',x['world'][0]['requiredWords']),('WORLD_REFLECTED',x['world'][1]['requiredWords']),('WORLD_ORDINARY',x['world'][2]['requiredWords']),('DUP_FINITE_BEFORE',x['duplicate'][0]['beforeWords']),('DUP_FINITE_AFTER',x['duplicate'][0]['requiredWords']),('DUP_DENY_BEFORE',x['duplicate'][1]['beforeWords'])]:
        m=re.search(r'const\s+'+name+r'\s*:\s*\[Words;\s*(\d+)\]\s*=\s*\[(.*?)\];',q,re.S);assert m and int(m[1])==len(rr);assert [ws(z)for z in re.findall(r'\[([^\]]*)\]',m[2])]==rr,name

def main():
    p=argparse.ArgumentParser();p.add_argument('--emit-rust',action='store_true');p.add_argument('--fixture',type=Path);a=p.parse_args();x=expected()
    if a.emit_rust:emit_rust(x)
    else:
        if a.fixture:fixture_literals(a.fixture,x)
        print(json.dumps(x,sort_keys=True,indent=2)+'\n',end='')
if __name__=='__main__':main()
