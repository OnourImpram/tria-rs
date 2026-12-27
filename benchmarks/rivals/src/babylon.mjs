import { Engine } from '@babylonjs/core/Engines/engine.js';
import { WebGPUEngine } from '@babylonjs/core/Engines/webgpuEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { Vector3, Quaternion, Matrix } from '@babylonjs/core/Maths/math.vector.js';
import { Color3, Color4 } from '@babylonjs/core/Maths/math.color.js';
import { FreeCamera } from '@babylonjs/core/Cameras/freeCamera.js';
import { DirectionalLight } from '@babylonjs/core/Lights/directionalLight.js';
import { HemisphericLight } from '@babylonjs/core/Lights/hemisphericLight.js';
import { PBRMaterial } from '@babylonjs/core/Materials/PBR/pbrMaterial.js';
import { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import '@babylonjs/core/Meshes/instancedMesh.js';
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import '@babylonjs/core/Materials/Textures/Loaders/index.js';
import { LoadAssetContainerAsync } from '@babylonjs/core/Loading/sceneLoader.js';
import '@babylonjs/loaders/glTF/2.0/index.js';
import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, cube, field, lift, eyeAt, MODEL_CAMERA } from './scenes.mjs';

export const version = Engine.Version;
export async function start({ canvas, backend, scene: name, count, model, instancedNodes }) {
  const kind = SCENES[name];
  let engine;
  if (backend === 'webgpu') {
    engine = new WebGPUEngine(canvas, { antialias: false, stencil: false });
    await engine.initAsync();
  } else {
    engine = new Engine(canvas, false, { stencil: false, preserveDrawingBuffer: false, audioEngine: false });
    if (engine.webGLVersion !== 2) throw new Error('Babylon.js did not get WebGL2');
  }
  const scene = new Scene(engine);
  scene.useRightHandedSystem = true;
  scene.skipPointerMovePicking = true;
  scene.clearColor = new Color4(...CLEAR, 1).toGammaSpace(true);
  const camera = new FreeCamera('camera', new Vector3(0, 0, 1), scene);
  camera.fov = FOV_Y;
  camera.minZ = NEAR;
  camera.maxZ = FAR;
  const sun = new DirectionalLight('sun', new Vector3(...SUN.direction.map(v => -v)), scene);
  sun.intensity = SUN.irradiance;
  const ambient = new HemisphericLight('ambient', new Vector3(0, 1, 0), scene);
  ambient.intensity = 0.6 / Math.PI;
  ambient.groundColor = new Color3(1, 1, 1);
  ambient.specular = Color3.Black();
  let update = () => {}, view = MODEL_CAMERA, variant = '';
  if (kind.model) {
    const url = URL.createObjectURL(new Blob([model]));
    const asset = await LoadAssetContainerAsync(url, scene, { pluginExtension: '.glb' });
    asset.addAllToScene();
    URL.revokeObjectURL(url);
  } else {
    const data = field(count), shape = cube();
    view = data.camera;
    const materials = PALETTE.map((rgb, i) => {
      const material = new PBRMaterial('m' + i, scene);
      material.albedoColor = new Color3(...rgb);
      material.roughness = ROUGHNESS;
      material.metallic = 0;
      return material;
    });
    const source = i => {
      const mesh = new Mesh('source' + i, scene), vertex = new VertexData();
      vertex.positions = shape.positions;
      vertex.normals = shape.normals;
      vertex.uvs = shape.uvs;
      vertex.indices = shape.indices;
      vertex.applyToMesh(mesh);
      mesh.material = materials[i];
      return mesh;
    };
    if (kind.instanced) {
      variant = 'thin instances';
      const groups = PALETTE.map((_, m) => data.objects.filter(o => o.material === m));
      const p = new Vector3(), q = new Quaternion(), s = new Vector3(), matrix = new Matrix();
      const buffers = groups.map(group => new Float32Array(16 * group.length));
      const write = time => groups.forEach((group, m) => {
        for (let i = 0; i < group.length; i += 1) {
          const o = group[i];
          p.set(o.position[0], time === null ? o.position[1] : lift(o, time), o.position[2]);
          Matrix.ComposeToRef(s.setAll(o.scale), q.set(...o.rotation), p, matrix);
          matrix.copyToArray(buffers[m], 16 * i);
        }
      });
      write(null);
      const meshes = groups.map((_, m) => {
        const mesh = source(m);
        mesh.thinInstanceSetBuffer('matrix', buffers[m], 16, !kind.moving);
        mesh.alwaysSelectAsActiveMesh = true;
        return mesh;
      });
      if (kind.moving) update = time => { write(time); for (const mesh of meshes) mesh.thinInstanceBufferUpdated('matrix'); };
    } else {
      variant = instancedNodes ? 'createInstance' : 'clone';
      const sources = PALETTE.map((_, m) => source(m));
      for (const mesh of sources) mesh.setEnabled(false);
      const meshes = data.objects.map((o, i) => {
        const mesh = instancedNodes ? sources[o.material].createInstance('n' + i) : sources[o.material].clone('n' + i);
        mesh.setEnabled(true);
        mesh.position.set(...o.position);
        mesh.rotationQuaternion = new Quaternion(...o.rotation);
        mesh.scaling.setAll(o.scale);
        return mesh;
      });
      if (kind.moving) update = time => { for (let i = 0; i < meshes.length; i += 1) meshes[i].position.y = lift(data.objects[i], time); };
    }
  }
  await scene.whenReadyAsync();
  const target = new Vector3(...view.target);
  return {
    variant,
    frame(time) {
      update(time);
      camera.position.set(...eyeAt(kind, view, time));
      camera.setTarget(target);
      engine.beginFrame();
      scene.render();
      engine.endFrame();
    },
  };
}
