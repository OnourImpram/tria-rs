import { TriaEngine as Base, type GeometryId } from "@tria-rs/web";
import { TriaEngine as Assets } from "@tria-rs/web/gpu";
declare const cpu: Base;
declare const asset: Assets;
cpu.geometries.info("bad");
cpu.geometries.edges(0, "bad");
asset.geometries.info("bad");
asset.geometries.edges(0, "bad");
