// Five ordinary finite dyadic inverse and normal controls only.
// Exact input/desired words are independently computed with Fraction.
import assert from 'node:assert/strict';
import { Matrix3, Matrix4, REVISION } from './package/build/three.module.js';
assert.equal(REVISION, '188');
const cases = [
  {
    "name": "identity",
    "input": [
      1065353216,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      1065353216
    ],
    "required": [
      1065353216,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      1065353216
    ]
  },
  {
    "name": "ordinary_diagonal",
    "input": [
      1073741824,
      0,
      0,
      0,
      1082130432,
      0,
      0,
      0,
      1090519040
    ],
    "required": [
      1056964608,
      0,
      0,
      0,
      1048576000,
      0,
      0,
      0,
      1040187392
    ]
  },
  {
    "name": "ordinary_shear",
    "input": [
      1073741824,
      0,
      0,
      1065353216,
      1082130432,
      0,
      0,
      1073741824,
      1090519040
    ],
    "required": [
      1056964608,
      0,
      0,
      3187671040,
      1048576000,
      0,
      1023410176,
      3179282432,
      1040187392
    ]
  },
  {
    "name": "ordinary_reflection",
    "input": [
      3221225472,
      0,
      0,
      1065353216,
      1082130432,
      0,
      0,
      3221225472,
      1090519040
    ],
    "required": [
      3204448256,
      0,
      0,
      1040187392,
      1048576000,
      0,
      1023410176,
      1031798784,
      1040187392
    ]
  },
  {
    "name": "ordinary_signed_zero",
    "input": [
      0,
      3212836864,
      2147483648,
      1065353216,
      2147483648,
      0,
      2147483648,
      0,
      1065353216
    ],
    "required": [
      0,
      1065353216,
      0,
      3212836864,
      0,
      0,
      0,
      0,
      1065353216
    ]
  }
];
const buffer = new ArrayBuffer(4), view = new DataView(buffer);
function number(x) { view.setUint32(0,x); return view.getFloat32(0); }
function word(x) { view.setFloat32(0,x); return view.getUint32(0); }
const zero = w => (w & 0x7fffffff) === 0 ? 0 : w;
const transpose = x => Array.from({length:9}, (_,i) => x[3*(i%3)+Math.floor(i/3)]);
for (const c of cases) {
  const a = c.input.map(number);
  const m = new Matrix3().fromArray(a);
  const model = new Matrix4().fromArray([a[0],a[1],a[2],0,a[3],a[4],a[5],0,a[6],a[7],a[8],0,2,-3,4,1]);
  const inverse = m.clone().invert().elements.map(word);
  const normal = new Matrix3().getNormalMatrix(model).elements.map(word);
  console.log('R92_OFFICIAL_MAT3 '+JSON.stringify({name:c.name,input:c.input,model:model.elements.map(word),inverse,normal,revision:REVISION}));
  assert.deepEqual(inverse.map(zero),c.required);
  assert.deepEqual(normal.map(zero),transpose(c.required));
  assert.deepEqual(m.elements.map(word),c.input);
}
console.log('R92_OFFICIAL_MAT3_FINISHED 5');
