import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { create } from './three.mjs';
export const version = T.REVISION;
export const start = options => create(T, async canvas => {
  const renderer = new T.WebGPURenderer({ canvas, antialias: false });
  await renderer.init();
  if (!renderer.backend.isWebGPUBackend) throw new Error('three.js did not get WebGPU');
  return renderer;
}, { GLTFLoader, clone }, options);
