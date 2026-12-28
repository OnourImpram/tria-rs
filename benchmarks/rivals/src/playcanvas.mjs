import * as pc from 'playcanvas';
import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, shapeOf, objectsOf, cloud, splatPly, crowd, lift, eyeAt, MODEL_CAMERA, GROUND, SHADOW } from './scenes.mjs';

export const version = pc.version;
export async function start({ canvas, backend, scene: name, count, model, width, height }, splats) {
  const kind = SCENES[name];
  const device = await pc.createGraphicsDevice(canvas, { deviceTypes: [backend === 'webgpu' ? pc.DEVICETYPE_WEBGPU : pc.DEVICETYPE_WEBGL2], antialias: false, stencil: false });
  if ((backend === 'webgpu') !== device.isWebGPU) throw new Error('PlayCanvas did not get ' + backend);
  device.maxPixelRatio = 1;
  const options = new pc.AppOptions();
  options.graphicsDevice = device;
  if (kind.frozen) options.batchManager = pc.BatchManager;
  options.componentSystems = [pc.RenderComponentSystem, pc.CameraComponentSystem, pc.LightComponentSystem, ...(kind.skinned ? [pc.AnimComponentSystem] : []), ...(splats?.systems ?? [])];
  options.resourceHandlers = [pc.TextureHandler, pc.ContainerHandler, ...(kind.skinned ? [pc.AnimClipHandler, pc.AnimStateGraphHandler] : []), ...(splats?.handlers ?? [])];
  const app = new pc.AppBase(canvas);
  app.init(options);
  app.setCanvasFillMode(pc.FILLMODE_NONE);
  app.setCanvasResolution(pc.RESOLUTION_FIXED, width, height);
  app.autoRender = false;
  // One sun needs no clusters. With WebGPU this version cannot do without them.
  if (!device.isWebGPU) app.scene.clusteredLightingEnabled = false;
  app.start();
  pc.AppBase.cancelTick(app); // The page draws the frames. The own loop of the app would update a second time in between, by the clock on the wall.
  app.scene.ambientLight = srgb([0.6 / Math.PI, 0.6 / Math.PI, 0.6 / Math.PI]);
  app.scene.exposure = 1;
  const camera = new pc.Entity('camera');
  camera.addComponent('camera', { clearColor: srgb(CLEAR), fov: (FOV_Y * 180) / Math.PI, nearClip: NEAR, farClip: FAR, toneMapping: pc.TONEMAP_LINEAR, gammaCorrection: pc.GAMMA_SRGB });
  app.root.addChild(camera);
  const sun = new pc.Entity('sun');
  sun.addComponent('light', { type: 'directional', intensity: SUN.irradiance / Math.PI, castShadows: false });
  sun.setRotation(new pc.Quat().setFromDirections(new pc.Vec3(0, 1, 0), new pc.Vec3(...SUN.direction)));
  app.root.addChild(sun);
  let update = () => {}, view = MODEL_CAMERA, variant = '';
  const loadAsset = async (type, file, name) => {
    const url = URL.createObjectURL(new Blob([file]));
    const asset = new pc.Asset('model', type, { url, filename: name });
    await new Promise((done, fail) => { asset.on('load', done); asset.on('error', fail); app.assets.add(asset); app.assets.load(asset); });
    return asset;
  };
  if (kind.skinned) {
    const { places, camera: from } = crowd(count);
    view = from;
    const { resource } = await loadAsset('container', model, 'model.glb');
    const track = resource.animations[0].resource;
    for (const place of places) {
      const entity = resource.instantiateRenderEntity();
      entity.setLocalPosition(...place);
      app.root.addChild(entity);
      entity.addComponent('anim', { activate: true });
      entity.anim.assignAnimation('run', track);
    }
  } else if (kind.points) {
    const { positions, colors, camera: from } = cloud(count);
    view = from;
    const mesh = new pc.Mesh(device), material = new pc.StandardMaterial();
    mesh.setPositions(positions);
    mesh.setColors(Float32Array.from({ length: 4 * count }, (_, i) => (i % 4 === 3 ? 1 : colors[Math.floor(i / 4) * 3 + (i % 4)])));
    mesh.update(pc.PRIMITIVE_POINTS);
    material.useLighting = false;
    material.diffuse = new pc.Color(0, 0, 0); // white by default, and still lit by the ambient light
    material.emissive = new pc.Color(1, 1, 1);
    material.emissiveVertexColor = true;
    material.update();
    const entity = new pc.Entity();
    entity.addComponent('render', { meshInstances: [new pc.MeshInstance(mesh, material)], castShadows: false });
    app.root.addChild(entity);
  } else if (kind.splats) {
    const { file, camera: from } = splatPly(count);
    view = from;
    const asset = await loadAsset('gsplat', file, 'splats.ply'), entity = new pc.Entity();
    entity.addComponent('gsplat', { asset });
    app.root.addChild(entity);
  } else if (kind.model) {
    const url = URL.createObjectURL(new Blob([model]));
    const asset = new pc.Asset('model', 'container', { url, filename: 'model.glb' });
    await new Promise((done, fail) => { asset.on('load', done); asset.on('error', fail); app.assets.add(asset); app.assets.load(asset); });
    app.root.addChild(asset.resource.instantiateRenderEntity());
  } else {
    const data = objectsOf(kind, count), shape = shapeOf(kind, count);
    view = data.camera;
    const mesh = new pc.Mesh(device);
    mesh.setPositions(shape.positions);
    mesh.setNormals(shape.normals);
    mesh.setUvs(0, shape.uvs);
    mesh.setIndices(shape.indices);
    mesh.update(pc.PRIMITIVE_TRIANGLES);
    const materials = PALETTE.map(rgb => {
      const material = new pc.StandardMaterial();
      material.diffuse = srgb(rgb);
      material.useMetalness = true;
      material.metalness = 0;
      material.gloss = 1 - ROUGHNESS;
      material.update();
      return material;
    });
    if (kind.shadows) {
      Object.assign(sun.light, { castShadows: true, shadowType: pc.SHADOW_PCF3_32F, shadowResolution: SHADOW.resolution, shadowDistance: SHADOW.far, numCascades: 1, shadowBias: 0.2, normalOffsetBias: 0.05 });
      const paint = new pc.StandardMaterial();
      paint.diffuse = srgb(GROUND.color);
      paint.useMetalness = true;
      paint.metalness = 0;
      paint.gloss = 0;
      paint.update();
      const ground = new pc.Entity();
      ground.addComponent('render', { meshInstances: [new pc.MeshInstance(mesh, paint)], castShadows: false, receiveShadows: true });
      ground.setLocalPosition(0, -0.5, 0);
      ground.setLocalScale(GROUND.size, 1, GROUND.size);
      app.root.addChild(ground);
    }
    if (kind.instanced) {
      variant = 'setInstancing';
      const groups = PALETTE.map((_, m) => data.objects.filter(o => o.material === m));
      const p = new pc.Vec3(), q = new pc.Quat(), s = new pc.Vec3(), matrix = new pc.Mat4();
      const buffers = groups.map(group => new Float32Array(16 * group.length));
      const write = time => groups.forEach((group, m) => {
        for (let i = 0; i < group.length; i += 1) {
          const o = group[i];
          p.set(o.position[0], time === null ? o.position[1] : lift(o, time), o.position[2]);
          matrix.setTRS(p, q.set(o.rotation[0], o.rotation[1], o.rotation[2], o.rotation[3]), s.set(o.scale, o.scale, o.scale));
          buffers[m].set(matrix.data, 16 * i);
        }
      });
      write(null);
      const format = pc.VertexFormat.getDefaultInstancingFormat(device);
      const vertexBuffers = groups.map((group, m) => {
        const buffer = new pc.VertexBuffer(device, format, group.length, { usage: kind.moving ? pc.BUFFER_DYNAMIC : pc.BUFFER_STATIC, data: buffers[m] });
        const instance = new pc.MeshInstance(mesh, materials[m]);
        instance.setInstancing(buffer);
        instance.cull = false;
        const entity = new pc.Entity();
        entity.addComponent('render', { meshInstances: [instance], castShadows: false });
        app.root.addChild(entity);
        return buffer;
      });
      if (kind.moving) update = time => { write(time); vertexBuffers.forEach((buffer, m) => buffer.setData(buffers[m])); };
    } else {
      variant = kind.frozen ? 'Entity, static batches' : 'Entity';
      const group = kind.frozen ? app.batcher.addGroup('still', false, 1000).id : -1;
      const entities = data.objects.map(o => {
        const entity = new pc.Entity();
        entity.addComponent('render', { meshInstances: [new pc.MeshInstance(mesh, materials[o.material])], castShadows: !!kind.shadows, receiveShadows: !!kind.shadows, batchGroupId: group });
        entity.setLocalPosition(...o.position);
        entity.setLocalRotation(...o.rotation);
        entity.setLocalScale(o.scale, o.scale, o.scale);
        app.root.addChild(entity);
        return entity;
      });
      if (kind.moving) update = time => { for (let i = 0; i < entities.length; i += kind.every ?? 1) { const o = data.objects[i]; entities[i].setLocalPosition(o.position[0], lift(o, time), o.position[2]); } };
    }
  }
  const target = new pc.Vec3(...view.target);
  let last = 0;
  return {
    variant,
    frame(time) {
      update(time);
      camera.setPosition(...eyeAt(kind, view, time));
      camera.lookAt(target);
      app.update(Math.max(0, time - last));
      last = time;
      app.render();
    },
  };
}
/** PlayCanvas takes colors in sRGB. */
function srgb(rgb) { return new pc.Color(...rgb.map(v => (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055))); }
