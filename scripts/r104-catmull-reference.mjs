import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const pin='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9';
const sourcePin='175bf59e21fc5dec3f1744d1c5d229fb53438904f61f6a77a038e6af36dc3ddb';
const hash=(x)=>createHash('sha256').update(x).digest('hex');
const tar=process.argv[2];
if(!tar || hash(readFileSync(tar))!==pin) throw Error('official tar SHA mismatch');
const dir=mkdtempSync(join(tmpdir(),'r104-three-'));
try {
  execFileSync('tar',['-xzf',tar,'-C',dir]);
  const root=join(dir,'package');
  const source=join(root,'src/extras/curves/CatmullRomCurve3.js');
  if(hash(readFileSync(source))!==sourcePin) throw Error('reference source mismatch');
  const { CatmullRomCurve3 }=await import(pathToFileURL(source));
  const { Vector3 }=await import(pathToFileURL(join(root,'src/math/Vector3.js')));
  const A=[0,0,0],B=[1,1,.5],C=[2,0,-.5],D=[3,2,1];
  const cases=[
    ['predecessor',[A,A,B,C,D],false,false,false],
    ['successor',[A,B,C,C,D],false,false,false],
    ['both',[A,A,B,B,D],false,false,false],
    ['reverse_mirror',[A,A,B,C,D],false,true,true],
    ['closed',[B,B,C,A,A],true,false,false],
  ];
  console.log(JSON.stringify({type:'source',version:'0.188.0',tar:pin,source:sourcePin}));
  for(const [name,p,closed,reverse,mirror] of cases){
    const points=(reverse?[...p].reverse():p).map(v=>new Vector3(...(mirror?[-v[0],v[1],-v[2]]:v)));
    for(const mode of ['centripetal','chordal']){
      const curve=new CatmullRomCurve3(points,closed,mode);
      for(let i=0;i<5;i++){
        let t=.25+i*.0625;
        if(closed)t=Math.fround((4+i*.25)/5);
        else if(reverse)t=1-t;
        const value=curve.getPoint(t).toArray();
        if(!value.every(Number.isFinite))throw Error('reference nonfinite');
        console.log(JSON.stringify({type:'point',name,mode,i,t,value}));
      }
    }
  }
} finally {rmSync(dir,{recursive:true,force:true});}
