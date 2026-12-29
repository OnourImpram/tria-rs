// Genuine official r188 ordinary dyadic concepts only.
// No binary64 extreme, epsilon, typed-error or f32 overflow equivalence is claimed.
import { Sphere } from "./package/src/math/Sphere.js";
import { Vector3 } from "./package/src/math/Vector3.js";
import { REVISION } from "./package/src/constants.js";
import assert from "node:assert/strict";

const wordBuf = new ArrayBuffer(4);
const view = new DataView(wordBuf);
function fp(word) {
  view.setUint32(0, word, false);
  return view.getFloat32(0, false);
}
function bits(value) {
  view.setFloat32(0, value, false);
  return view.getUint32(0, false);
}
const vec = (words) => new Vector3(...words.map(fp));
const sphere = ([x,y,z,r]) => new Sphere(vec([x,y,z]), fp(r));
const out = (name, kind, payload) => console.log(JSON.stringify({revision:REVISION, scope:"ordinary exact dyadic geometry only", name, kind, ...payload}));
assert.equal(REVISION,"188");
const construct = [
  {
    "name": "ordinary_three_four",
    "points": [
      [
        3225419776,
        3229614080,
        0
      ],
      [
        1077936128,
        1082130432,
        0
      ]
    ],
    "required": [
      0,
      0,
      0,
      1084227584
    ]
  },
  {
    "name": "ordinary_translated",
    "points": [
      [
        1090519040,
        3221225472,
        1065353216
      ],
      [
        1096810496,
        1086324736,
        1065353216
      ]
    ],
    "required": [
      1093664768,
      1073741824,
      1065353216,
      1084227584
    ]
  },
  {
    "name": "ordinary_singleton",
    "points": [
      [
        1077936128,
        3221225472,
        1065353216
      ]
    ],
    "required": [
      1077936128,
      3221225472,
      1065353216,
      0
    ]
  },
  {
    "name": "duplicate_zero",
    "points": [
      [
        0,
        0,
        0
      ],
      [
        0,
        0,
        0
      ]
    ],
    "required": [
      0,
      0,
      0,
      0
    ]
  }
];
const contains = [
  {
    "name": "point_ordinary_inside",
    "sphere": [
      0,
      0,
      0,
      1065353216
    ],
    "point": [
      1056964608,
      0,
      0
    ],
    "required": true
  },
  {
    "name": "point_ordinary_tangent",
    "sphere": [
      0,
      0,
      0,
      1065353216
    ],
    "point": [
      1065353216,
      0,
      0
    ],
    "required": true
  },
  {
    "name": "point_ordinary_outside",
    "sphere": [
      0,
      0,
      0,
      1065353216
    ],
    "point": [
      1073741824,
      0,
      0
    ],
    "required": false
  }
];
const overlap = [
  {
    "name": "sphere_ordinary_tangent",
    "left": [
      0,
      0,
      0,
      1065353216
    ],
    "right": [
      1073741824,
      0,
      0,
      1065353216
    ],
    "required": [
      true,
      true
    ]
  },
  {
    "name": "sphere_ordinary_overlap",
    "left": [
      0,
      0,
      0,
      1065353216
    ],
    "right": [
      1069547520,
      0,
      0,
      1065353216
    ],
    "required": [
      true,
      true
    ]
  },
  {
    "name": "sphere_ordinary_disjoint",
    "left": [
      0,
      0,
      0,
      1065353216
    ],
    "right": [
      1077936128,
      0,
      0,
      1065353216
    ],
    "required": [
      false,
      false
    ]
  }
];
for (const row of construct) {
  const s = new Sphere().setFromPoints(row.points.map(vec));
  const result = [...s.center.toArray(),s.radius];
  const f32Words = result.map(bits);
  assert.deepEqual(f32Words,row.required);
  out(row.name,"construct",{points:row.points,result,f32Words});
}
for (const row of contains) {
  const result = sphere(row.sphere).containsPoint(vec(row.point));
  assert.equal(result,row.required);
  out(row.name,"contains",{sphere:row.sphere,point:row.point,result});
}
for (const row of overlap) {
  const a=sphere(row.left), b=sphere(row.right);
  const result = [a.intersectsSphere(b),b.intersectsSphere(a)];
  assert.deepEqual(result,row.required);
  out(row.name,"overlap",{left:row.left,right:row.right,result});
}
