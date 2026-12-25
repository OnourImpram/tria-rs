import { TriaEngine as Base, type GeometryId } from "@tria-rs/web";
import { TriaEngine as Assets } from "@tria-rs/web/gpu";
declare const cpu: Base;
declare const asset: Assets;
const source: GeometryId = cpu.geometries.create({positions:[0,0,0,1,0,0,0,1,0]});
cpu.geometries.info(source);
asset.geometries.info(asset.geometries.primitive("box"));
