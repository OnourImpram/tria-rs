// Compile only, do not execute; public declarations from installed npm.
import { TriaEngine as CpuEngine, type FileData as CpuFileData } from "@tria-rs/web";
import { TriaEngine as AssetEngine, type FileData as AssetFileData } from "@tria-rs/web/gpu";

declare const cpu: CpuEngine;
declare const asset: AssetEngine;
const buffer = new ArrayBuffer(4);
const bytes = new Uint8Array(4);
const cpuBytes: CpuFileData = bytes;
const assetBytes: AssetFileData = buffer;
const results: number[] = [
  cpu.splats.loadPly(buffer), cpu.splats.loadPly(bytes, 1),
  asset.splats.loadPly(assetBytes), asset.splats.loadPly(cpuBytes, 1),
  cpu.splats.shDegree(), asset.splats.shDegree(),
  cpu.splats.project(), asset.splats.project(), cpu.telemetry().splats,
];
// @ts-expect-error Count is a number, not a string.
cpu.splats.loadPly(bytes, "1");
// @ts-expect-error PLY file input is a byte view or ArrayBuffer.
asset.splats.loadPly("ply");
// @ts-expect-error Float32Array is not a PLY file byte view.
cpu.splats.loadPly(new Float32Array(4));
// @ts-expect-error DataView is not a PLY file byte view.
asset.splats.loadPly(new DataView(buffer));
void results;
