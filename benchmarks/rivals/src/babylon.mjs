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
import { ShadowGenerator } from '@babylonjs/core/Lights/Shadows/shadowGenerator.js';
import '@babylonjs/core/Lights/Shadows/shadowGeneratorSceneComponent.js';
import { Material } from '@babylonjs/core/Materials/material.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { LoadAssetContainerAsync } from '@babylonjs/core/Loading/sceneLoader.js';
import '@babylonjs/loaders/glTF/2.0/index.js';
import { Bone } from '@babylonjs/core/Bones/bone.pure.js';
import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, shapeOf, objectsOf, cloud, splatPly, crowd, lift, eyeAt, MODEL_CAMERA, GROUND, SHADOW } from './scenes.mjs';

export const version = Engine.Version;
// The glTF loader gets this class through bone.js, which package.json calls free of side effects. esbuild then drops
// the call that sets the class up ("Bone is not a constructor"), so somebody has to use the module itself.
export { Bone };
export async function start({ canvas, backend, scene: name, count, model }, makeSplats) {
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
  let shadow = null, freeze = null;
  if (kind.skinned) {
    const { places, camera: from } = crowd(count);
    view = from;
    const url = URL.createObjectURL(new Blob([model]));
    const asset = await LoadAssetContainerAsync(url, scene, { pluginExtension: '.glb' });
    URL.revokeObjectURL(url);
    const groups = places.map(place => {
      const copy = asset.instantiateModelsToScene(name => name, false, { doNotInstantiate: true });
      copy.rootNodes[0].position.set(...place);
      const [group] = copy.animationGroups;
      group.start(true);
      group.pause();
      return group;
    });
    update = time => { for (const group of groups) group.goToFrame(((time % (group.to / 60)) * 60)); };
  } else if (kind.points) {
    const { positions, colors, camera: from } = cloud(count);
    view = from;
    const mesh = new Mesh('points', scene), vertex = new VertexData();
    vertex.positions = positions;
    vertex.colors = new Float32Array(4 * count).map((_, i) => (i % 4 === 3 ? 1 : new Color3(colors[Math.floor(i / 4) * 3 + (i % 4)], 0, 0).toGammaSpace(true).r));
    vertex.indices = Uint32Array.from({ length: count }, (_, i) => i);
    vertex.applyToMesh(mesh);
    const material = new StandardMaterial('points', scene);
    material.disableLighting = true;
    material.emissiveColor = new Color3(1, 1, 1);
    material.fillMode = Material.PointFillMode;
    material.pointSize = 1;
    mesh.material = material;
    mesh.hasVertexAlpha = false;
  } else if (kind.splats) {
    const { file, camera: from } = splatPly(count);
    view = from;
    await makeSplats(file, scene);
  } else if (kind.model) {
    const url = URL.createObjectURL(new Blob([model]));
    const asset = await LoadAssetContainerAsync(url, scene, { pluginExtension: '.glb' });
    asset.addAllToScene();
    URL.revokeObjectURL(url);
  } else {
    const data = objectsOf(kind, count), shape = shapeOf(kind, count);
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
      // As the glTF loader does: a right-handed scene takes clockwise fronts by default, and would show the insides of the cubes.
      mesh.sideOrientation = Material.CounterClockWiseSideOrientation;
      mesh.material = materials[i];
      return mesh;
    };
    if (kind.shadows) {
      sun.position = new Vector3(...SUN.direction.map(v => v * 60));
      sun.shadowFrustumSize = 90;
      sun.shadowMinZ = 1;
      sun.shadowMaxZ = SHADOW.far;
      shadow = new ShadowGenerator(SHADOW.resolution, sun);
      shadow.usePercentageCloserFiltering = true;
      shadow.filteringQuality = ShadowGenerator.QUALITY_MEDIUM;
      shadow.bias = 0.001; // the default leaves stripes on faces at a slant to the sun
      shadow.normalBias = 0.05;
      const ground = source(0), paint = new PBRMaterial('ground', scene);
      paint.albedoColor = new Color3(...GROUND.color);
      paint.roughness = 1;
      paint.metallic = 0;
      ground.material = paint;
      ground.position.y = -0.5;
      ground.scaling.set(GROUND.size, 1, GROUND.size);
      ground.receiveShadows = true;
    }
    if (kind.instanced) {
      variant = 'thin instances';
      const groups = PALETTE.map((_, m) => data.objects.filter(o => o.material === m));
      const p = new Vector3(), q = new Quaternion(), s = new Vector3(), matrix = new Matrix();
      const buffers = groups.map(group => new Float32Array(16 * group.length));
      const write = time => groups.forEach((group, m) => {
        for (let i = 0; i < group.length; i += 1) {
          const o = group[i];
          p.set(o.position[0], time === null ? o.position[1] : lift(o, time), o.position[2]);
          Matrix.ComposeToRef(s.setAll(o.scale), q.set(o.rotation[0], o.rotation[1], o.rotation[2], o.rotation[3]), p, matrix);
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
      // One node per object that shares its mesh: several times faster here than `clone`.
      variant = 'createInstance';
      const sources = PALETTE.map((_, m) => source(m));
      for (const mesh of sources) { mesh.isVisible = false; mesh.receiveShadows = !!shadow; }
      const meshes = data.objects.map((o, i) => {
        const mesh = sources[o.material].createInstance('n' + i);
        mesh.position.set(...o.position);
        mesh.rotationQuaternion = new Quaternion(...o.rotation);
        mesh.scaling.setAll(o.scale);
        if (shadow) shadow.addShadowCaster(mesh);
        if (kind.frozen) mesh.freezeWorldMatrix();
        return mesh;
      });
      if (kind.frozen) { variant += ', frozen'; for (const material of materials) material.freeze(); freeze = () => scene.freezeActiveMeshes(); }
      if (kind.moving) update = time => { for (let i = 0; i < meshes.length; i += kind.every ?? 1) meshes[i].position.y = lift(data.objects[i], time); };
    }
  }
  // `whenReadyAsync` asks only every 100 ms.
  while (!scene.isReady()) await new Promise(done => setTimeout(done));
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
      if (freeze) { freeze(); freeze = null; }
    },
  };
}
