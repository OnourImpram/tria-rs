// Ordinary represented plane/ray references only. No extreme binary32 or epsilon claim.
import { Plane, Ray, Vector3, REVISION } from './package/build/three.module.js';
if (REVISION !== '188') throw Error('wrong official revision');
const v = a => new Vector3(...a);
const positive = new Plane().setFromNormalAndCoplanarPoint(v([0,0,2]).normalize(), v([1,2,3]));
const negative = new Plane().setFromNormalAndCoplanarPoint(v([0,0,-2]).normalize(), v([1,2,3]));
const z = new Plane(v([0,0,1]), -4);
const x = new Plane(v([1,0,0]), 0);
const rows=[
 ['constructor_ordinary_point',[...positive.normal.toArray(),positive.constant]],
 ['constructor_negative_axis',[...negative.normal.toArray(),negative.constant]],
 ['distance_ordinary_positive',z.distanceToPoint(v([0,0,6]))],
 ['distance_ordinary_negative',z.distanceToPoint(v([0,0,0]))],
 ['ray_ordinary',new Ray(v([0,0,8]),v([0,0,-1])).distanceToPlane(z)],
 ['ray_parallel',new Ray(v([-1,0,0]),v([0,1,0])).distanceToPlane(x)],
];
for(const [name,value] of rows)console.log(JSON.stringify({name,value}));
