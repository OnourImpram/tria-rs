// Apart, so that the other scenes do not load the code for splats.
import { GaussianSplattingMesh } from '@babylonjs/core/Meshes/GaussianSplatting/gaussianSplattingMesh.js';
import '@babylonjs/core/Engines/Extensions/engine.rawTexture.js';
import { version, start as open } from './babylon.mjs';
export { version };
export const start = options => open(options, async (file, scene) => {
  const mesh = new GaussianSplattingMesh('splats', null, scene);
  const { buffer } = await GaussianSplattingMesh.ConvertPLYWithSHToSplatAsync(file);
  await mesh.updateDataAsync(buffer);
});
