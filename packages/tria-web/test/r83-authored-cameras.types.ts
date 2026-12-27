import {TriaEngine as Base} from "@tria-rs/web";
import {TriaEngine as Asset, Model} from "@tria-rs/web/gpu";
declare const base: Base;
declare const asset: Asset;
declare const model: Model;

type P = {readonly kind:"perspective";readonly yfov:number;readonly znear:number;readonly aspectRatio:number|null;readonly zfar:number|null};
type O = {readonly kind:"orthographic";readonly xmag:number;readonly ymag:number;readonly znear:number;readonly zfar:number};
type Snapshot = {
 readonly definitions: readonly {readonly index:number;readonly name:string|null;readonly projection:P|O}[];
 readonly bindings: readonly {readonly sourceNode:number;readonly cameraIndex:number;readonly nodeId:number|null}[];
};
const snapshot:Snapshot = model.getAuthoredCameras();
const bounded:Snapshot = model.getAuthoredCameras(242);
const camera: P|O|undefined = snapshot.definitions[0]?.projection;
if(camera?.kind==="perspective"){
 const aspect:number|null=camera.aspectRatio;
 void aspect;
}else if(camera?.kind==="orthographic"){
 const x:number=camera.xmag;
 void x;
}
const node:number|null|undefined=bounded.bindings[0]?.nodeId;
void node;
void asset;
// @ts-expect-error the ordinary base module owns no asset model loader.
base.models.loadGltf("{}");
// @ts-expect-error byte cap is a primitive number, not a string.
model.getAuthoredCameras("242");
// @ts-expect-error byte cap is not a caller-supplied options object.
model.getAuthoredCameras({maxBytes:242});
