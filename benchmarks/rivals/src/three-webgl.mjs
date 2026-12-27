import * as T from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { create } from './three.mjs';
export const version = T.REVISION;
export const start = options => create(T, canvas => new T.WebGLRenderer({ canvas, antialias: false }), { GLTFLoader, clone }, options);
