import { TriaEngine as Base, type GeometryId } from "@tria-rs/web";
import { TriaEngine as Assets } from "@tria-rs/web/gpu";
declare const cpu: Base;
declare const asset: Assets;
const a: GeometryId = cpu.geometries.edges(0);
const b: GeometryId = cpu.geometries.edges(a, .02);
const c: GeometryId = asset.geometries.edges(0);
const d: GeometryId = asset.geometries.edges(c, Math.PI);
