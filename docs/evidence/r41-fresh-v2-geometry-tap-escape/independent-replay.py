#!/usr/bin/env python3
"""Replay both existing R41 archive raw logs; no product, npm, or TS execution.
Usage: script OLD_GUARD V3_GUARD BASELINE_ZIP V2_SOURCE_FAILURE_ZIP RECEIPT
The explicit physical line pairs below are an independent, exact raw-byte
normalization of these two immutable original logs, not a general parser.
"""
import contextlib,hashlib,io,json,pathlib,re,subprocess,sys,tempfile,types,zipfile

def sha(b):return hashlib.sha256(b).hexdigest()
def load(p,expected):
    b=p.read_bytes();assert sha(b)==expected
    m=types.ModuleType('geometry_guard');exec(compile(b,str(p),'exec'),m.__dict__);return m
old_path,new_path,baseline,source,out=map(pathlib.Path,sys.argv[1:])
old=load(old_path,'40b0db33496bfb05d1c940e23e8598b0099846cfe3144f763f5e1d3387c5ca38')
new=load(new_path,'09d7068240e41043b22c96a81c63e9f8320d7f09286c0ecc11c94cb424085048')
test=io.StringIO()
with contextlib.redirect_stdout(test):new.self_test()
pure=json.loads(test.getvalue());assert pure['positiveBranches']==6 and len(pure['rejectedControls'])==30
plans=[(baseline,'720237056c11c6f95ba1909a61e2ce983e70cb25cd8b1f468879c0e2e690e5e6',155,'edges.log','edges-exit.txt','65e852f0a9cff39f3ba9680bf825123543c6ac3cd6eb11946aedeac2f1dfcb82','2101947556562d7745a40b6e1a0cbd0d57ed131605f83b9d28094206c94c3553',[(1,2,65538,3100),(4,5,65538,3108)],1,'confirmed_guarded_red',10),
(source,'9ff02183ebcfbfafe1750546130dd7f8bfa52f318518393989ea19ee409a8616',134,'focused-r41-geometry-edges.log','focused-r41-geometry-edges.exit','31d3316dcc1d773958d0fe429c2085c918658da0789b2f6bd446da9667983795','b1938881c401a758f7b6fcaef7b1f11a1547c16b194fe017e9ec2b4adb5e86f1',[(1,2,65538,3100),(3,4,65540,28073),(5,6,65538,3108),(7,8,65540,28081)],0,'no_gap_observed',14)]
rows=[]
for p,zipsha,zipcount,logname,exitname,logsha,logicalsha,pairs,expected_rc,classification,buffers in plans:
    data=p.read_bytes();assert sha(data)==zipsha
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=z.namelist();assert len(names)==len(set(names))==zipcount and z.testzip()is None
        raw=z.read(logname);rc=int(z.read(exitname));assert sha(raw)==logsha and rc==expected_rc
        physical=raw.split(b'\n');recovered=[];i=0
        starts={a:(b,n,m) for a,b,n,m in pairs};changes=[]
        while i<len(physical):
            if i not in starts:
                recovered.append(physical[i]);i+=1;continue
            j,n,m=starts[i];a,b=physical[i],physical[j];assert j==i+1 and len(a)==n and len(b)==m
            assert a.startswith(b'# R41_GEOMETRY_EDGES_WITNESS ')and b.startswith(b'# ')and b'# R41_GEOMETRY_EDGES_WITNESS 'not in b
            # Explicit inverse in a fixed byte partition; no use of new parser.
            payload=a[2:];decoded=payload.replace(b'\\\\',b'\\');tail=b[2:]
            assert decoded.replace(b'\\',b'\\\\')==payload and len(decoded)==65536
            assert b'\\' not in tail
            logical=b'# '+decoded+tail;assert logical[2:2+65536].replace(b'\\',b'\\\\')==payload and logical[2+65536:]==tail
            json.loads(logical.removeprefix(b'# R41_GEOMETRY_EDGES_WITNESS '))
            recovered.append(logical);changes.append({'physicalLinesOneBased':[i+1,j+1],'physicalLengths':[n,m],'decodedPredecessorPayload':len(decoded),'reversibleEscapeBytes':len(payload)-len(decoded)});i=j+1
        normalized=b'\n'.join(recovered);assert sha(normalized)==logicalsha
        r=new.runtime(raw.decode(),rc);original=old.runtime(normalized.decode(),rc)
        assert r==original and r['classification']==classification and r['fullRgbaBuffers']==buffers
        canonical={'schema':1,**r,'logSha256':logsha}
        # Audit concise hashes; raw full witnesses remain in original ZIP.
        rows.append({'archive':p.name,'archiveBytes':len(data),'archiveSha256':zipsha,'archiveMembers':zipcount,'log':logname,'logSha256':logsha,'logBytes':len(raw),'originalExit':rc,'normalizedLogSha256':logicalsha,'normalizedLogBytes':len(normalized),'physicalFrames':changes,'classification':classification,'runtimeSummary':r['tapSummary'],'fullRgbaBuffers':buffers,'unchangedOriginalSemanticOracle':True,'replayedReceiptSha256':sha(new.jsonbytes(canonical)),'fullRgbaDigests':[c['sha256'] for w in r['witnesses'] for c in w.values()if isinstance(c,dict)and 'sha256'in c]})
        if p==baseline:
            with tempfile.TemporaryDirectory() as t:
                d=pathlib.Path(t)
                for member in names:
                    if member.startswith('edges-types/'):
                        dest=d/pathlib.Path(member).name;dest.write_bytes(z.read(member))
                trc=int(z.read('edges-types-exit.txt'));types_actual=new.types(d);assert types_actual==old.types(d) and types_actual['classification']=='confirmed_guarded_red' and trc==1
                rows[-1]['types']={'originalExit':trc,'classification':types_actual['classification'],'unchangedOriginalSemanticOracle':True,'receiptSha256':sha(new.jsonbytes({'schema':1,**types_actual,'originalExit':trc}))}
receipt={'schema':1,'scope':'Parser-only replay of immutable actual prior installed baseline and fresh V2 focused source logs. No new Tria, TypeScript, npm or browser execution. V2 stopped before installed, aggregate SDK and new declaration gates.','guardOldSha256':sha(old_path.read_bytes()),'guardV3Sha256':sha(new_path.read_bytes()),'pure':pure,'actual':rows,'allExact':True}
out.write_bytes((json.dumps(receipt,indent=2)+'\n').encode());print(json.dumps({'allExact':True,'pure':[pure['positiveBranches'],len(pure['rejectedControls'])],'actual':[{k:r[k] for k in ('classification','originalExit','fullRgbaBuffers','replayedReceiptSha256')} for r in rows]},indent=2))
