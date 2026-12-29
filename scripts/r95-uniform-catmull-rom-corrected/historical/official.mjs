// Selected ordinary dyadic uniform Catmull-Rom references only.
import {CatmullRomCurve3, Vector3, REVISION} from './package/build/three.module.js';
if (REVISION !== '188') throw Error('wrong official revision');
const rows = [
  ['constant_start', [[2,-3,4],[2,-3,4]], false, .5, 0, [2,-3,4]],
  ['constant_middle', [[2,-3,4],[2,-3,4]], false, .5, .5, [2,-3,4]],
  ['constant_end', [[2,-3,4],[2,-3,4]], false, .5, 1, [2,-3,4]],
  ['opposite_quarter', [[-4,0,0],[4,0,0]], false, .5, .25, [-2,0,0]],
  ['opposite_middle', [[-4,0,0],[4,0,0]], false, .5, .5, [0,0,0]],
  ['closed_first_half', [[4,0,0],[2,0,0],[-4,0,0],[2,0,0]], true, .5, .125, [3.5,0,0]],
  ['closed_wrap_half', [[4,0,0],[2,0,0],[-4,0,0],[2,0,0]], true, .5, .875, [3.5,0,0]],
  ['closed_custom_tension', [[4,0,0],[2,0,0],[-4,0,0],[2,0,0]], true, .25, .125, [3.25,0,0]],
  ['closed_join', [[4,0,0],[2,0,0],[-4,0,0],[2,0,0]], true, .5, 1, [4,0,0]],
];
for (const [name, points, closed, tension, t, expected] of rows) {
  const curve = new CatmullRomCurve3(points.map(p => new Vector3(...p)), closed, 'catmullrom', tension);
  const actual = curve.getPoint(t).toArray();
  if (actual.length !== 3 || actual.some((v,i) => !Number.isFinite(v) || v !== expected[i]))
    throw Error('ordinary official mismatch '+name);
  console.log(JSON.stringify({name, points, closed, tension, t, actual, expected}));
}
