import type { TriaEngine as CPU, Vec3Tuple } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset;
const a: Vec3Tuple = cpu.camera.fromScreen(48, 36, .5);
const b: Vec3Tuple = asset.camera.fromScreen(48, 36, .5);
console.log(a[0], a[1], a[2], b[0], b[1], b[2]);
// @ts-expect-error physical coordinates must be numbers
cpu.camera.fromScreen("48", 36, .5);
// @ts-expect-error depth is required explicitly
asset.camera.fromScreen(48, 36);
// @ts-expect-error result is a three-component tuple
const bad: readonly [number, number] = cpu.camera.fromScreen(0, 0, 0);
