import {TriaEngine as Base} from "@tria-rs/web";
import {TriaEngine as Asset, Model, type ObjModelOptions} from "@tria-rs/web/gpu";
declare const base: Base;
declare const asset: Asset;
const options: ObjModelOptions = {name:"OBJ", position:[0,1,0], visible:true};
const sidecars: ReadonlyMap<string,ArrayBuffer|Uint8Array> = new Map([["demo.mtl",new Uint8Array(0)]]);
const model: Model = asset.models.loadObj(new Uint8Array(0),sidecars,options);
void model;
// @ts-expect-error base engine is not asset-capable.
base.models.loadObj(new Uint8Array(0));
// @ts-expect-error no implicit URL loading.
asset.models.loadObj("local.obj",sidecars);
// @ts-expect-error explicit genuine sidecar map contract.
asset.models.loadObj(new Uint8Array(0),{"demo.mtl":new Uint8Array(0)});
// @ts-expect-error OBJ has no glTF variant selector.
asset.models.loadObj(new Uint8Array(0),sidecars,{materialVariant:0});
