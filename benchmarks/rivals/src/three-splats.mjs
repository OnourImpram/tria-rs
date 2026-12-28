// Apart, so that the other scenes do not load the code for splats.
import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { GaussianSplat } from 'three/examples/jsm/objects/GaussianSplat.js';
import { GaussianSplatPLYLoader } from 'three/examples/jsm/loaders/GaussianSplatPLYLoader.js';
import { create } from './three.mjs';
export const version = T.REVISION;
const makeSplats = file => new GaussianSplat(new GaussianSplatPLYLoader().parse(file), { antialiased: false });
// The splats of three.js have no version for `WebGLRenderer`. `WebGPURenderer` draws them with WebGL2 as well.
export const start = options => create(T, async canvas => {
  const renderer = new T.WebGPURenderer({ canvas, antialias: false, forceWebGL: options.backend === 'webgl2' });
  await renderer.init();
  if (!!renderer.backend.isWebGPUBackend !== (options.backend === 'webgpu')) throw new Error('three.js did not get ' + options.backend);
  return renderer;
}, { GLTFLoader, clone, makeSplats }, options);
