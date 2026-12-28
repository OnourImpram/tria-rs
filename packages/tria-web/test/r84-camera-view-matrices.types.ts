import type { TriaEngine as CPU, Mat4 } from "@tria-rs/web";
import type { TriaEngine as Asset } from "@tria-rs/web/gpu";
declare const cpu: CPU, asset: Asset;
type ViewMatrices = { readonly view: Mat4; readonly projection: Mat4; readonly viewProjection: Mat4 };
const a: ViewMatrices = cpu.camera.getViewMatrices();
const b: ViewMatrices = asset.camera.getViewMatrices({ x: 24, y: 0, width: 48, height: 36 });
console.log(a.view, a.projection, b.viewProjection);
// @ts-expect-error all rectangle fields are required
cpu.camera.getViewMatrices({ x: 0, y: 0, width: 48 });
// @ts-expect-error physical coordinates are primitive numbers
asset.camera.getViewMatrices({ x: "24", y: 0, width: 48, height: 36 });
// @ts-expect-error result matrices are Float32Array, not Float64Array
const bad: { readonly view: Float64Array } = cpu.camera.getViewMatrices();
