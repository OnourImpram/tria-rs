// Actual official Three r188 Vector2/Vector4; exact finite native f32 source words.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import crypto from 'node:crypto';
const [pkg,raw]=process.argv.slice(2);
const pins={2:'de315b89dceb9a9988f356ac1f63e0fa385d11ed3abf615fc5f1b1943b4b556d',4:'3c2bf9e575112617bbd1c6235d85cb85a90c23d390337d490e75c2ef01b82cbd'};
if(JSON.parse(fs.readFileSync(path.join(pkg,'package.json'))).version!=='0.188.0')throw Error('wrong Three version');
const constructors={};
for(const n of [2,4]){
  const file=path.join(pkg,'src/math/Vector'+n+'.js');
  if(crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')!==pins[n])throw Error('source hash mismatch');
  constructors[n]=(await import(pathToFileURL(file)))['Vector'+n];
}
function read(word){const b=Buffer.alloc(4);b.writeUInt32LE(word);return b.readFloatLE();}
const records={},angles={};
for(const line of fs.readFileSync(raw,'utf8').split('\n')){
  let m=line.match(/R107_VECTOR (\w+) (\[[0-9, ]+\]) /);
  if(m&&!m[1].startsWith('invalid_')){
    if(records[m[1]])throw Error('duplicate vector');
    const words=JSON.parse(m[2]),v=new constructors[words.length](...words.map(read));
    records[m[1]]={source:words,length:v.length(),unit:v.clone().normalize().toArray()};
  }
  m=line.match(/R107_ANGLE (\w+) (\[[0-9, ]+\]) /);
  if(m){
    if(angles[m[1]])throw Error('duplicate angle');
    const words=JSON.parse(m[2]),v=new constructors[2](...words.map(read));
    angles[m[1]]={source:words,value:v.angleTo(v)};
  }
}
if(Object.keys(records).length!==24||Object.keys(angles).length!==2)throw Error('wrong inventory');
console.log(JSON.stringify({version:'0.188.0',pins,records,angles}));
