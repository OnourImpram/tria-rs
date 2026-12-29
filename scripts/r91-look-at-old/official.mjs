// R91 ordinary exact cardinal orientation only. No extreme/parallel parity claim.
import { Matrix4, Vector3, REVISION } from './package/build/three.module.js';
import assert from 'node:assert/strict';
const cases = [
  {
    "name": "ordinary_z",
    "eye": [
      0,
      0,
      1084227584
    ],
    "target": [
      0,
      0,
      0
    ],
    "up": [
      0,
      1065353216,
      0
    ],
    "required": [
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      3231711232,
      1065353216
    ]
  },
  {
    "name": "ordinary_roll",
    "eye": [
      0,
      0,
      1084227584
    ],
    "target": [
      0,
      0,
      0
    ],
    "up": [
      1065353216,
      0,
      0
    ],
    "required": [
      0,
      1065353216,
      0,
      0,
      3212836864,
      0,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      3231711232,
      1065353216
    ]
  },
  {
    "name": "ordinary_x_translated",
    "eye": [
      1073741824,
      1077936128,
      1082130432
    ],
    "target": [
      1077936128,
      1077936128,
      1082130432
    ],
    "up": [
      0,
      1065353216,
      0
    ],
    "required": [
      0,
      0,
      3212836864,
      0,
      0,
      1065353216,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      3229614080,
      3225419776,
      1073741824,
      1065353216
    ]
  },
  {
    "name": "ordinary_scaled_up",
    "eye": [
      0,
      0,
      1084227584
    ],
    "target": [
      0,
      0,
      0
    ],
    "up": [
      0,
      1090519040,
      0
    ],
    "required": [
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      3231711232,
      1065353216
    ]
  }
];
assert.equal(REVISION, '188');
const buf = new DataView(new ArrayBuffer(4));
const fromWord = w => { buf.setUint32(0, w); return buf.getFloat32(0); };
const toWord = x => { buf.setFloat32(0, x); const w=buf.getUint32(0); return (w & 0x7fffffff) === 0 ? 0 : w; };
const vec = words => new Vector3(...words.map(fromWord));
for (const c of cases) {
  // Three's lookAt writes camera-world axes, not Tria's inverse view.
  // Supply the same represented eye translation and invert the world matrix.
  const eye=vec(c.eye), target=vec(c.target), up=vec(c.up);
  const m=new Matrix4().lookAt(eye,target,up).setPosition(eye).invert();
  const view=m.elements.map(toWord);
  assert.deepEqual(view,c.required);
  console.log(JSON.stringify({revision:REVISION, scope:'ordinary cardinal look-at view only', name:c.name, eye:c.eye, target:c.target, up:c.up, view}));
}
