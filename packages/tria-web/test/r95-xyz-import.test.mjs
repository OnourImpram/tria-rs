// R95 test-first explicit bounded ordinary local XYZ/XYZRGB point cloud.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const Q={"denials":[{"error":"XYZ requires 1 to 250000 points","name":"empty","wire":{"bytes":0,"fnv":"cbf29ce484222325","hex":"","sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}},{"error":"XYZ requires 1 to 250000 points","name":"comments","wire":{"bytes":15,"fnv":"18fafa848c546512","hex":"20092320636f6d6d656e740d0a090a","sha256":"3c231f1e95741a1e603d84017c1dcdd945a84e3233dc547ff701991c853f5da0"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"bare-cr","wire":{"bytes":11,"fnv":"bcf55620e6a53b75","hex":"30203020300d3120302030","sha256":"fde5725d522c96f45ef664efe329e2d2d829c2ceb5663bb3fa067bba63a50548"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"final-cr","wire":{"bytes":6,"fnv":"8e2e45ec12f58db6","hex":"30203020300d","sha256":"c62ffdb45c7d06079c172329dd060e502bd4c950d531fdc0be548ae8a8bcb19c"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"comment-cr","wire":{"bytes":11,"fnv":"dcd6cf03e536f084","hex":"2320610d620a3020302030","sha256":"4046b4cf53fd44874d135b607c4262ca330deb4bd6ea39b60151826518c07c30"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"bom","wire":{"bytes":8,"fnv":"b060fb65f270f310","hex":"efbbbf3020302030","sha256":"7ec5d26a146531158a32f08df3f9da07fbd7065063a847a128e646f10248b41b"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"nul","wire":{"bytes":5,"fnv":"7b1e4c259e5a560f","hex":"3020302000","sha256":"f297a5ff8636bf229f166e37e3fcba383cf8c79d8131fc66b11ac8cc331928ea"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"comment-nul","wire":{"bytes":10,"fnv":"4817e4c9c33b4824","hex":"232078000a3020302030","sha256":"72a6ffc2ccfb7d751ccb27938e54a6e952505ff697864aeaf40bc89c933939db"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"formfeed","wire":{"bytes":5,"fnv":"fab3cccc5a8d2c93","hex":"300c302030","sha256":"96b13bc2440463b06c488dc2f0606fe7a5ba7d9e6b2ecbe92a34264baa2e36c4"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"vertical-tab","wire":{"bytes":5,"fnv":"afddd8d54dc2be84","hex":"300b302030","sha256":"4719fb32c871b032a20eb947dedc442ccdfbc9be979b8f5ff16fd697ed7c63ea"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"delete","wire":{"bytes":10,"fnv":"c493cc903fe9c50d","hex":"2320787f0a3020302030","sha256":"e05e2d699800258a5806fe072b74bdbdeb1520041ce93a5fbc2cff2133c26871"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"utf8-comment","wire":{"bytes":10,"fnv":"f27816f64966f788","hex":"2320c3a90a3020302030","sha256":"8e383fbe62df63220bc8e9dc0c9db2cfd2b8353ba10e2896f2d954991078ca8f"}},{"error":"XYZ input must be ASCII text with LF or CRLF","name":"invalid-utf8","wire":{"bytes":5,"fnv":"7b1ee1259e5b533e","hex":"30203020ff","sha256":"9d54e1723b0d61d14b155ff2995cb56eba27c36feda284e2223173edbb25f1db"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"short","wire":{"bytes":3,"fnv":"4e4872181d328e57","hex":"302030","sha256":"933305f987bcf5fb6c250018e35a6eee1528f06013807a4136ec13622909af97"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"extra","wire":{"bytes":7,"fnv":"8dede3243708d354","hex":"30203020302031","sha256":"0d02030f73f805aa8330b5fa65b248165a7b97ce8329f8bbdf547a2ae18ace16"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"alpha","wire":{"bytes":13,"fnv":"f8eda64ba18903b3","hex":"30203020302031203220332034","sha256":"27044a610e0a0f99208dd3316e83d6d944d0d9fe00ddd8286be7b1d345af847d"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"mixed-forward","wire":{"bytes":17,"fnv":"faa876b304ed5d85","hex":"30203020300a3120322033203020302030","sha256":"cb3f94520310c60ebe6822027175aa1c5c5b8a47d075c4523ce574c36e167ba4"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"mixed-reverse","wire":{"bytes":17,"fnv":"48022693e9396145","hex":"30203020302030203020300a3120322033","sha256":"595f9e3aa7e210c47c4ce848417f8e2e04c22a48e21e65d893e2d7a8a8509774"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"inline","wire":{"bytes":12,"fnv":"935f9a50b7834e00","hex":"30203020302023207461696c","sha256":"05c40de130d009fcfbcc9956423a1b918b2f18a8801ce35c96cddb25a4183ee7"}},{"error":"XYZ requires uniform rows of 3 or 6 fields","name":"header","wire":{"bytes":12,"fnv":"6c4dbd0f68763aa1","hex":"58595a5247420a3020302030","sha256":"e52d99670fff68425d0f4ab8cc870123106b10d0c764ef52b6498bf14d844ea1"}},{"error":"XYZ position must be a finite decimal f32","name":"nan","wire":{"bytes":7,"fnv":"4fa52d3d82e6f23a","hex":"4e614e20302030","sha256":"d5217d3caa0e1b2cfba248b86b12986186f96c7eb2da5d78d33a02cfd02b4c5a"}},{"error":"XYZ position must be a finite decimal f32","name":"inf","wire":{"bytes":7,"fnv":"2a1281327d2ac7a0","hex":"3020696e662030","sha256":"43669e04d155f455d50a5abde784df8825470be8150d96c7b0ddda740ab2ad20"}},{"error":"XYZ position must be a finite decimal f32","name":"overflow","wire":{"bytes":9,"fnv":"3e64a167a38cf9ec","hex":"302030203165393939","sha256":"4bcbe08d09d2797c8f64d5e9c3a2a0445a6f19419e40af87cfd8507c98cef106"}},{"error":"XYZ position must be a finite decimal f32","name":"hex","wire":{"bytes":7,"fnv":"cdc877d70924aaec","hex":"30783120302030","sha256":"1ff72ae8ea9738512a2f2a3dcbae9518437ffe4649c108469e9fb9de11e9cb85"}},{"error":"XYZ position must be a finite decimal f32","name":"underscore","wire":{"bytes":7,"fnv":"d65759442518547b","hex":"315f3020302030","sha256":"3209f6bb9d6666f06a9065dd5209d365a2302de311e0966eee8b82069ab3d5fa"}},{"error":"XYZ position must be a finite decimal f32","name":"exponent","wire":{"bytes":7,"fnv":"4ed81d0484c4db30","hex":"31652b20302030","sha256":"35077bfdfcd0dbe78971869e1994c6911748d5aa4967b0c49e0856095fbf3223"}},{"error":"XYZ position must be a finite decimal f32","name":"comma","wire":{"bytes":7,"fnv":"86bdf6375adf5680","hex":"312c3020302030","sha256":"46656e96e247c6135cc083ba3fd646245ab9a4cb3fa7e4d8bfe4d70d5901165c"}},{"error":"XYZ position must be a finite decimal f32","name":"dot","wire":{"bytes":5,"fnv":"1178bc7d563fe861","hex":"2e20302030","sha256":"b14a539bf2dc166adc40b46407089d67b982fe999ff04aa17f59b67b315d7cf4"}},{"error":"XYZ position must be a finite decimal f32","name":"late","wire":{"bytes":17,"fnv":"475dd26e08caa1fb","hex":"30203020300a31203120310a2120302030","sha256":"0371b761a103bdfb98e061ff972855b0dbb4493c2c33fc60fb8e4be28265eb2b"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-negative","wire":{"bytes":12,"fnv":"45080f15fc2c8293","hex":"3020302030202d3120302030","sha256":"1824076bdf322302aa2e2497d1619d2d35b1a1b3e0913a7c06636ad811134f4c"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-plus","wire":{"bytes":12,"fnv":"d9581859cc0f23e9","hex":"3020302030202b3120302030","sha256":"652b0f2bf5fbd41018e4ea5d968e7fdf9efbdf003ac01827d30e467b2d86cc96"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-fraction","wire":{"bytes":13,"fnv":"e7d59f8f4dd96d9a","hex":"302030203020312e3020302030","sha256":"584e0abdd4d2bd12f76dc068c2e07c07c5a9b10301fa24624a115785d1c6380a"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-exp","wire":{"bytes":13,"fnv":"cb3a67c82f29adf6","hex":"30203020302031653120302030","sha256":"6ace72ac43ae29bbcd69baf1ce28daa08db9905f22810c6bae790533659e8115"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-over","wire":{"bytes":13,"fnv":"ad3d4d705c78b55a","hex":"30203020302032353620302030","sha256":"fc898e3245a349c77c7de40c48f0af51f55c0ca199813edc7ab316e7bfa700f6"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-malformed","wire":{"bytes":13,"fnv":"82c943daac3f1cc7","hex":"30203020302030307820302030","sha256":"4960196d06ac7b2ab5edf88fc2e145d041a921942fffc0d3e28446edd095a0b0"}},{"error":"XYZ RGB must be unsigned decimal bytes","name":"rgb-huge","wire":{"bytes":30,"fnv":"fad13f6c9b927551","hex":"302030203020393939393939393939393939393939393939393920302030","sha256":"611efe6eee29410ca8ddc87ede80ee8593e5ff3bcd4e776401a572ba364f9b39"}}],"errors":{"ascii":"XYZ input must be ASCII text with LF or CRLF","bytes":"XYZ source byte limit exceeded","line":"XYZ physical line exceeds 4096 bytes","points":"XYZ requires 1 to 250000 points","position":"XYZ position must be a finite decimal f32","rgb":"XYZ RGB must be unsigned decimal bytes","shape":"XYZ requires uniform rows of 3 or 6 fields"},"limits":{"250000":{"bytes":1750000,"fnv":"78d72a3114b563f5","sha256":"1e4c34fa54cedecef1e34253d74153316a4596433b9a8d24a2274adab11fc034"},"250001":{"bytes":1750007,"fnv":"dda3b343f21847d6","sha256":"eeb5c18556d1bc103cd63f6657784e802eff9ae6715a9fb8712a001c8247da70"},"8388607":{"bytes":8388607,"fnv":"c6329e9d02457470","sha256":"14f39fbc2a000a1d3fd2e72870e0d1e37d3966a7e331f77def08bf3778167dda"},"8388608":{"bytes":8388608,"fnv":"0d778ccadc042998","sha256":"1720775e95a1c4ca5f12a58ff6ea329517d0b04e64ca899692951cb3d7491bce"},"8388609":{"bytes":8388609,"fnv":"e64e1cb3db1327a0","sha256":"be45efbb8863acf858c4e5f3dd5f265b54bae29a10a7e7fae1617f7a5bb55902"},"comment4096":{"bytes":4105,"fnv":"e4da323d5417b71a","sha256":"7ab77121f42d0a5cc4aa609cf79af508bfe8c91aea61cb6c4c0c580b1c799f50"},"comment4097":{"bytes":4106,"fnv":"affaf39f7333e9c6","sha256":"c1260a112bb565324372d8397baaf3ad0cf8d764e3a752b90b036431f778a319"},"data4096":{"bytes":4096,"fnv":"445fbeebfa9134e8","sha256":"bc0bfdd41dd5fef491926e76595f55e9a03e22dc7aef074cd7c1bcbdae1ccb94"},"data4097":{"bytes":4097,"fnv":"bfe632fac4bcafd8","sha256":"2bf3e82d4af5c7c36097e99262ad40972b3daaf3bdc729ce598d2be257aea1fa"},"singleton":{"bytes":7,"fnv":"3391ef249527c986","hex":"302030202d300a","sha256":"5f0390ca1f5a4a0594515faef43e287fdb28c894d55c290b912da9a1c3b83dc7"}},"officialMidtoneTolerance":2e-07,"ply":{"bytes":161,"fnv":"93aacced2803de76","hex":"706c790a666f726d617420617363696920312e300a656c656d656e742076657274657820350a70726f706572747920666c6f617420780a70726f706572747920666c6f617420790a70726f706572747920666c6f6174207a0a656e645f6865616465720a2d3120302035652d310a2b31202d2e30202e32350a2d31203020302e350a2e3235202b2e3735202d2e350a2b2e35202d35652d3120312e3235652d310a","sha256":"0ffc2eebeafdda4cda7c4d0fddaa5548d1c1aa131fd9733e358ed82bb286f024"},"positions":[[-1.0,0.0,0.5],[1.0,-0.0,0.25],[-1.0,0.0,0.5],[0.25,0.75,-0.5],[0.5,-0.5,0.125]],"positives":{"endpoints":{"linearMathematical":[[1.0,0.0,0.0],[0.0,1.0,0.0],[0.0,0.0,1.0],[1.0,1.0,0.0],[1.0,0.0,1.0]],"packet":{"bytes":280,"fnv":"aa760287946d35c1","hex":"0100000002000000050000000500000004000000000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000803f00000000000000000000803f000000000000803f000000000000803f00000000000000000000803f0000803f0000803f0000803f000000000000803f0000803f000000000000803f0000803f0000000001000000020000000300000004000000","sha256":"c111a512835db7565c6a124a753c9e62b23fa3cc5104dee792bc6f01e2643cd7"},"pcd":{"bytes":325,"fnv":"72faa10d270e6148","hex":"2320547269612e72730a56455253494f4e202e370a4649454c445320782079207a206e6f726d616c5f78206e6f726d616c5f79206e6f726d616c5f7a207267620a53495a4520342034203420342034203420340a5459504520462046204620462046204620550a434f554e5420312031203120312031203120310a574944544820350a48454947485420310a56494557504f494e5420302030203020312030203020300a504f494e545320350a444154412062696e6172790a000080bf000000000000003f0000000000000000000000000000ff000000803f000000800000803e00000000000000000000000000ff0000000080bf000000000000003f000000000000000000000000ff0000000000803e0000403f000000bf00000000000000000000000000ffff000000003f000000bf0000003e000000000000000000000000ff00ff00","sha256":"7e1b608d9c34e53aeb7cfd7aa164dd981fb9bdc1da86db7cab9eee41ff928248"},"positions":"000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e","rgb":[[255,0,0],[0,255,0],[0,0,255],[255,255,0],[255,0,255]],"xyz":{"bytes":143,"fnv":"9fc0b6473fd9a154","hex":"200923206f7264696e617279206c6f63616c20636c6f75640d0a20090d0a202d3120302035652d312032353520303030203030300d0a2b31202d2e30202e3235203020323535203009200a2d31203020302e3520302030203235350a2e3235202b2e3735202d2e35203235352032353520300d0a2b2e35202d35652d3120312e3235652d3120323535203020323535","sha256":"d30b2ca8a42521a485a5376c82b4d54a32a8f9ff7937dd4c236f519d649245a6"}},"midtones":{"linearMathematical":[[0.003676507324047436,0.05126945837404324,0.21586050011389926],[0.0003035269835488375,0.0021246888848418626,0.9559733532492861],[0.0,1.0,0.014443843596092545],[0.12743768043564743,0.5775804404296506,0.01520851442291271],[0.005605391624202723,1.0,0.0]],"pcd":{"bytes":325,"fnv":"0903df8b376f781d","hex":"2320547269612e72730a56455253494f4e202e370a4649454c445320782079207a206e6f726d616c5f78206e6f726d616c5f79206e6f726d616c5f7a207267620a53495a4520342034203420342034203420340a5459504520462046204620462046204620550a434f554e5420312031203120312031203120310a574944544820350a48454947485420310a56494557504f494e5420302030203020312030203020300a504f494e545320350a444154412062696e6172790a000080bf000000000000003f00000000000000000000000080400c000000803f000000800000803e000000000000000000000000fa070100000080bf000000000000003f00000000000000000000000020ff00000000803e0000403f000000bf00000000000000000000000021c864000000003f000000bf0000003e00000000000000000000000000ff1100","sha256":"bc8aab496d8010e2e791a61ee28379db621e20265e017f01d2bf7e9d2d4bf672"},"positions":"000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e","rgb":[[12,64,128],[1,7,250],[0,255,32],[100,200,33],[17,255,0]],"xyz":{"bytes":144,"fnv":"2efca57505959e79","hex":"200923206f7264696e617279206c6f63616c20636c6f75640d0a20090d0a202d3120302035652d312030313220303634203132380d0a2b31202d2e30202e3235203120372032353009200a2d31203020302e352030203235352033320a2e3235202b2e3735202d2e3520313030203230302033330d0a2b2e35202d35652d3120312e3235652d31203137203235352030","sha256":"c4279babdc61d78b0d714854a46ce16e531dbf461e7f7611091a1d12561865bc"}},"plain":{"linearMathematical":null,"packet":{"bytes":200,"fnv":"3c376d0092f507dd","hex":"0100000002000000050000000500000000000000000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001000000020000000300000004000000","sha256":"6b93704520a6ab486e2e9a5a03a7886936e4117ab5dfadc96beab98d8c493a67"},"pcd":{"bytes":295,"fnv":"a9d0019cd02dc0c6","hex":"2320547269612e72730a56455253494f4e202e370a4649454c445320782079207a206e6f726d616c5f78206e6f726d616c5f79206e6f726d616c5f7a0a53495a452034203420342034203420340a545950452046204620462046204620460a434f554e542031203120312031203120310a574944544820350a48454947485420310a56494557504f494e5420302030203020312030203020300a504f494e545320350a444154412062696e6172790a000080bf000000000000003f0000000000000000000000000000803f000000800000803e000000000000000000000000000080bf000000000000003f0000000000000000000000000000803e0000403f000000bf0000000000000000000000000000003f000000bf0000003e000000000000000000000000","sha256":"6e313a11a8376e98479f33a26e3c3390d26347bdf89b4094b2556fc4997761c1"},"positions":"000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e","rgb":null,"xyz":{"bytes":95,"fnv":"f8293ddf864eead8","hex":"200923206f7264696e617279206c6f63616c20636c6f75640d0a20090d0a202d3120302035652d310d0a2b31202d2e30202e323509200a2d31203020302e350a2e3235202b2e3735202d2e350d0a2b2e35202d35652d3120312e3235652d31","sha256":"fc23f74f4f8c542a280abefd87d29b5f2d59f77ecabf5859151cc2edf556c765"}}},"schema":"r95-xyz-import-authored-oracle-v1"};
const CAP=8388608,W=48,H=40,API="fromXyz",RAW="import_xyz",P=Q.positions;
const TAGS=["plain","endpoints","midtones"], LIMITS=["singleton","comment4096","comment4097","data4096","data4097","250000","250001","8388607","8388608","8388609"];
const sha=b=>createHash("sha256").update(b).digest("hex"),pair=b=>({bytes:b.byteLength,sha256:sha(b)}),hx=b=>Buffer.from(b).toString("hex"),unhex=x=>Buffer.from(x,"hex"),mark=o=>console.log("R95_XYZ_WEB "+JSON.stringify(o));
const one=unhex(Q.limits.singleton.hex), wire=(tag,k)=>unhex(Q.positives[tag][k].hex);
for(const tag of TAGS)for(const k of ["xyz","pcd"]){const b=wire(tag,k);assert.equal(b.length,Q.positives[tag][k].bytes);assert.equal(sha(b),Q.positives[tag][k].sha256);}
const pcd=(e,tag)=>e.geometries.fromPcd(wire(tag,"pcd")),rawPcd=(r,tag)=>r.import_pcd(wire(tag,"pcd"));
function own(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
function rawOwn(t,Raw){const e=new Raw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,4),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,16);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;}
const glb=e=>Buffer.from(e.exportGlb({camera:false})),frame=e=>Buffer.from(e.renderCpu()),state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()}),rawState=r=>({json:r.export_scene_json(),glb:Buffer.from(r.export_scene_glb(false)),telemetry:r.telemetry_json()});
function attrs(e,id,tag){
 const a=e.geometries.readAttributes(id);assert.equal(a.topology,"points");
 assert.deepEqual([...a.indices],[0,1,2,3,4]);assert.deepEqual([...a.positions],P.flat());assert.deepEqual([...a.normals],Array(15).fill(0));assert.deepEqual([...a.uvs],Array(10).fill(0));
 for(const k of ["uvs1","sourceUv0","tangents"])assert.equal(a[k],null);
 if(tag==="plain")assert.equal(a.colors,null);
 else{
  assert.equal(a.colors.length,20);
  for(let i=0;i<5;i++){assert.equal(a.colors[i*4+3],1);for(let c=0;c<3;c++){const v=Q.positives[tag].linearMathematical[i][c];assert.ok(Math.abs(a.colors[i*4+c]-v)<=Q.officialMidtoneTolerance);if(tag==="endpoints")assert.equal(a.colors[i*4+c],v);}}
 }
 return a;
}
function packet(r,id){return Buffer.from(r.geometry_attributes_snapshot(id,2048));}
function pcdExact(e,r,id,rid,tag){
 const expected=wire(tag,"pcd");assert.deepEqual(Buffer.from(e.geometries.exportPcd(id,CAP)),expected);assert.deepEqual(Buffer.from(r.export_geometry_pcd(rid,CAP)),expected);
}
function attach(e,r,g,id){
 const m=e.materials.create({unlit:true});e.scene.addMesh("ordinary XYZ",g,m);
 const rm=r.set_material(undefined,"unlit",Float64Array.of(1));r.add_node("ordinary XYZ",undefined,id,rm,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);
}
function pictures(e,r){
 const rgba=frame(e),b=glb(e);assert.equal(rgba.length,W*H*4);assert.ok(rgba.some((x,i)=>i%4!==3&&x>40));
 assert.deepEqual(rgba,Buffer.from(r.render_cpu()));assert.deepEqual(b,Buffer.from(r.export_scene_glb(false)));
 return {rgba,b,control:{frame:pair(rgba),glb:pair(b)}};
}
function exactError(fn,label,klass=Error){assert.throws(fn,e=>{assert.ok(e instanceof klass);assert.equal(e.message,label);return true;});}
function reference(t,Engine,Raw){
 const e=own(t,Engine),r=rawOwn(t,Raw),rows={};
 for(const tag of TAGS){
  const g=pcd(e,tag),rid=rawPcd(r,tag),a=attrs(e,g,tag),p=packet(r,rid);
  if(Q.positives[tag].packet)assert.deepEqual(p,unhex(Q.positives[tag].packet.hex));
  pcdExact(e,r,g,rid,tag);rows[tag]={packet:hx(p),pcd:hx(wire(tag,"pcd")),colors:a.colors===null?null:[...a.colors]};
  e.geometries.remove(g);r.remove_geometry(rid);
 }
 const p=e.geometries.fromPly(unhex(Q.ply.hex)),rp=r.import_ply(unhex(Q.ply.hex));attrs(e,p,"plain");assert.deepEqual(packet(r,rp),unhex(Q.positives.plain.packet.hex));e.geometries.remove(p);r.remove_geometry(rp);
 const g=pcd(e,"endpoints"),rid=rawPcd(r,"endpoints");attach(e,r,g,rid);
 const pic=pictures(e,r);
 return {e,r,g,rid,rows,...pic,control:{...pic.control,packet:pair(packet(r,rid))}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f.e),rb=rawState(f.r);
 assert.throws(()=>f.e.geometries[API](wire("plain","xyz")),TypeError);assert.throws(()=>f.r[RAW](wire("plain","xyz")),TypeError);
 assert.deepEqual(state(f.e),before);assert.deepEqual(rawState(f.r),rb);
 mark({entry,case:kind+"-absent",control:f.control,types,errorClass:"TypeError",unchanged:true});assert.fail("R95_XYZ_REQUIRED "+kind);
}
function padding(n){
 const b=Buffer.alloc(n);one.copy(b);let i=one.length;
 while(n-i>=4097){b[i]=35;b.fill(120,i+1,i+4096);b[i+4096]=10;i+=4097;}
 if(i<n){b[i]=35;b.fill(120,i+1);}return b;
}
function line(n,comment){return comment?Buffer.concat([Buffer.from("#"),Buffer.alloc(n-1,120),Buffer.from("\r\n"),one]):Buffer.concat([Buffer.from("0 0 -0"),Buffer.alloc(n-6,32)]);}
function bound(name){
 if(name==="singleton")return [one,1,null];
 if(name==="comment4096")return [line(4096,true),1,null];
 if(name==="comment4097")return [line(4097,true),0,Q.errors.line];
 if(name==="data4096")return [line(4096,false),1,null];
 if(name==="data4097")return [line(4097,false),0,Q.errors.line];
 if(name==="250000"||name==="250001"){const n=Number(name);return [Buffer.alloc(n*one.length,one),n===250000?n:0,n===250001?Q.errors.points:null];}
 const n=Number(name);return [padding(n),n<=CAP?1:0,n>CAP?Q.errors.bytes:null];
}
function boundedAttrs(e,r,g,rid,n){
 const a=e.geometries.readAttributes(g);assert.equal(a.topology,"points");assert.equal(a.indices.length,n);assert.equal(a.positions.length,n*3);assert.equal(a.normals.length,n*3);assert.equal(a.uvs.length,n*2);assert.equal(a.colors,null);
 for(let i=0;i<n;i++){assert.equal(a.indices[i],i);assert.equal(a.positions[3*i],0);assert.equal(a.positions[3*i+1],0);assert.ok(Object.is(a.positions[3*i+2],-0));}
 assert.ok(a.normals.every(x=>Object.is(x,0))&&a.uvs.every(x=>Object.is(x,0)));
 const b=Buffer.from(r.geometry_attributes_snapshot(rid,64*1024*1024));assert.equal(b.length,20+n*36);
 assert.deepEqual([0,4,8,12,16].map(i=>b.readUInt32LE(i)),[1,2,n,n,0]);
 for(let i=0;i<n;i++){assert.equal(b.readUInt32LE(20+12*i),0);assert.equal(b.readUInt32LE(24+12*i),0);assert.equal(b.readUInt32LE(28+12*i),0x80000000);assert.equal(b.readUInt32LE(20+n*32+4*i),i);}
 assert.ok(b.subarray(20+n*12,20+n*32).every(x=>x===0));
 return pair(b);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R95 retained PCD PLY point controls",t=>{
  const f=reference(t,Engine,Raw),clone=f.e.geometries.clone(f.g),a=attrs(f.e,f.g,"endpoints");
  f.e.geometries.updatePositionsRange(clone,0,[-.5,0,.5],2048);assert.deepEqual(attrs(f.e,f.g,"endpoints"),a);f.e.geometries.remove(clone);
  assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.b);assert.throws(()=>f.e.geometries.fromPcd(Buffer.from("bad")));assert.throws(()=>f.e.geometries.fromPly(Buffer.from("bad")));assert.deepEqual(attrs(f.e,f.g,"endpoints"),a);
  mark({entry,case:"healthy",control:f.control,rows:f.rows,frame:hx(f.rgba),glb:hx(f.b),retained:true,clone:true});
 });
 test(entry+": R95 owned XYZ XYZRGB ordered exact clouds",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"owned");const {e,r}=f,rows={};
  for(const tag of TAGS){
   const input=wire(tag,"xyz"),padded=Buffer.concat([Buffer.from("bad"),input,Buffer.from("bad")]),view=new Uint8Array(padded.buffer,padded.byteOffset+3,input.length);
   const g=e.geometries[API](view),id=r[RAW](input),a=attrs(e,g,tag),ref=pcd(e,tag),refRaw=rawPcd(r,tag);
   assert.deepEqual(a,attrs(e,ref,tag));const p=packet(r,id);assert.deepEqual(p,packet(r,refRaw));assert.equal(hx(p),f.rows[tag].packet);pcdExact(e,r,g,id,tag);
   view.fill(0);input.fill(0);assert.deepEqual(attrs(e,g,tag),a);assert.deepEqual(packet(r,id),p);
   const clone=e.geometries.clone(g);e.geometries.updatePositionsRange(clone,0,[-.5,0,.5],2048);assert.deepEqual(attrs(e,g,tag),a);e.geometries.remove(clone);
   rows[tag]={xyz:Q.positives[tag].xyz.hex,pcd:Q.positives[tag].pcd.hex,packet:hx(p),colors:a.colors===null?null:[...a.colors]};
   e.geometries.remove(g);e.geometries.remove(ref);r.remove_geometry(id);r.remove_geometry(refRaw);
  }
  const e2=own(t,Engine),r2=rawOwn(t,Raw),g=e2.geometries[API](wire("endpoints","xyz")),rid=r2[RAW](wire("endpoints","xyz"));attach(e2,r2,g,rid);
  const a=attrs(e2,g,"endpoints"),p=pictures(e2,r2);assert.deepEqual(p.rgba,f.rgba);assert.deepEqual(p.b,f.b);e2.dispose();assert.deepEqual([...a.positions],P.flat());
  mark({entry,case:"owned",control:f.control,rows,frame:hx(p.rgba),glb:hx(p.b),samePcd:true,rawExact:true,clone:true,retiredCopy:true});
 });
 test(entry+": R95 complete XYZ byte line and point caps",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"caps");const {e,r}=f,rows=[];
  for(const name of LIMITS){
   const [b,n,error]=bound(name),pin=Q.limits[name];assert.equal(b.length,pin.bytes);assert.equal(sha(b),pin.sha256);
   const before=state(e),rb=rawState(r);
   if(error!==null){
    if(name==="8388609")exactError(()=>e.geometries[API](b),"asset source byte limit exceeded",RangeError);else exactError(()=>e.geometries[API](b),error);
    exactError(()=>r[RAW](b),error);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
    rows.push({name,input:pair(b),points:0,error,packet:null});
   }else{
    const g=e.geometries[API](b),rid=r[RAW](b);const p=boundedAttrs(e,r,g,rid,n);e.geometries.remove(g);r.remove_geometry(rid);
    assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
    rows.push({name,input:pair(b),points:n,error:null,packet:p});
   }
  }
  mark({entry,case:"caps",control:f.control,rows,exact:true,unchanged:true});
 });
 test(entry+": R95 strict XYZ syntax and atomic intrinsic file boundary",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials");const {e,r,g,rid}=f;
  const before=state(e),rb=rawState(r),rows=[];
  for(const q of Q.denials){const b=unhex(q.wire.hex);exactError(()=>e.geometries[API](b),q.error);exactError(()=>r[RAW](b),q.error);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);rows.push({name:q.name,wire:q.wire.hex,error:q.error});}
  const dead=own(t,Engine);dead.dispose();
  const b=wire("plain","xyz"),detached=new Uint8Array(b);structuredClone(detached.buffer,{transfer:[detached.buffer]});const deadBuffer=new ArrayBuffer(32);structuredClone(deadBuffer,{transfer:[deadBuffer]});
  let touched=0,calls=0;const poison=()=>{touched++;throw Error("hostile metadata");};
  const fake={get buffer(){return poison();},get byteLength(){return poison();},get length(){return poison();},valueOf:poison,toString:poison};
  const bad=[undefined,null,"0 0 0",{},[],new Uint16Array(9),new DataView(new ArrayBuffer(8)),new SharedArrayBuffer(8),new Uint8Array(new SharedArrayBuffer(8)),fake,detached,deadBuffer,padding(CAP+1)];
  const original=Raw.prototype[RAW];
  try{Raw.prototype[RAW]=function(){calls++;throw Error("unexpected raw call");};
   for(const x of bad)assert.throws(()=>e.geometries[API](x));assert.throws(()=>dead.geometries[API](b));assert.equal(calls,0);assert.equal(touched,0);
  }finally{Raw.prototype[RAW]=original;}
  assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
  const first=e.geometries[API](b),firstRaw=r[RAW](b);assert.equal(first,g+1);assert.equal(firstRaw,rid+1);e.geometries.remove(first);r.remove_geometry(firstRaw);
  const view=new Uint8Array(b),ab=new Uint8Array(b).buffer;
  for(const key of ["length","byteLength","byteOffset","buffer",Symbol.toStringTag])Object.defineProperty(view,key,{get:poison,configurable:true});
  Object.defineProperty(ab,"byteLength",{get:poison,configurable:true});
  const crossView=runInNewContext("new Uint8Array(data)",{data:[...b]}),crossAB=runInNewContext("new Uint8Array(data).buffer",{data:[...b]});
  for(const good of [view,ab,crossView,crossAB]){const id=e.geometries[API](good);attrs(e,id,"plain");assert.deepEqual(Buffer.from(e.geometries.exportPcd(id,CAP)),wire("plain","pcd"));e.geometries.remove(id);}
  assert.equal(touched,0);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g,"endpoints").positions,Float32Array.from(P.flat()));assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.b);
  mark({entry,case:"denials",control:f.control,rows,typed:36,invalidJs:bad.length+1,rawCalls:calls,coercions:touched,crossRealm:2,poisonedGenuine:2,unchanged:true,noIdConsumed:true});
 });
}
