import type { TriaEngine as CPU, Vec3Tuple } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset, n: Vec3Tuple;
const a: [number,number,number] = cpu.scene.localNormalToWorld(1,n);
const b: [number,number,number] = cpu.scene.worldNormalToLocal(1,n);
const c: [number,number,number] = asset.scene.localNormalToWorld(1,n);
const d: [number,number,number] = asset.scene.worldNormalToLocal(1,n);
a[0]=1; b[0]=1; c[0]=1; d[0]=1;
// @ts-expect-error normal must have exactly three numeric components
cpu.scene.localNormalToWorld(1,[0,1]);
// @ts-expect-error node ID is numeric
asset.scene.worldNormalToLocal("1",n);
// @ts-expect-error normal components are numeric
cpu.scene.worldNormalToLocal(1,[1,"0",0]);
// @ts-expect-error result has exactly three components
const bad: [number,number] = asset.scene.localNormalToWorld(1,n);
