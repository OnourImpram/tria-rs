import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, cube, field, lift, eyeAt, MODEL_CAMERA } from './scenes.mjs';

/** One adapter for both renderers of three.js, `T` is `three` or `three/webgpu`. */
export async function create(T, makeRenderer, GLTFLoader, { canvas, scene: name, count, model, width, height }) {
  const kind = SCENES[name];
  const renderer = await makeRenderer(canvas);
  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  renderer.toneMapping = T.NoToneMapping;
  const scene = new T.Scene();
  scene.background = new T.Color().setRGB(...CLEAR);
  const camera = new T.PerspectiveCamera((FOV_Y * 180) / Math.PI, width / height, NEAR, FAR);
  const sun = new T.DirectionalLight(new T.Color(...SUN.color), SUN.irradiance);
  sun.position.set(...SUN.direction);
  scene.add(sun, new T.AmbientLight(0xffffff, 0.6));
  let update = () => {}, view = MODEL_CAMERA, variant = '';
  if (kind.model) {
    const gltf = await new GLTFLoader().parseAsync(model.slice(0), '');
    scene.add(gltf.scene);
  } else {
    const data = field(count), shape = cube();
    view = data.camera;
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(shape.positions, 3));
    geometry.setAttribute('normal', new T.Float32BufferAttribute(shape.normals, 3));
    geometry.setAttribute('uv', new T.Float32BufferAttribute(shape.uvs, 2));
    geometry.setIndex(shape.indices);
    const materials = PALETTE.map(rgb => new T.MeshStandardMaterial({ color: new T.Color().setRGB(...rgb), roughness: ROUGHNESS, metalness: 0 }));
    if (kind.instanced) {
      variant = 'InstancedMesh';
      const groups = PALETTE.map((_, m) => data.objects.filter(o => o.material === m));
      const matrix = new T.Matrix4(), p = new T.Vector3(), q = new T.Quaternion(), s = new T.Vector3();
      const meshes = groups.map((group, m) => {
        const mesh = new T.InstancedMesh(geometry, materials[m], group.length);
        if (kind.moving) mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
        mesh.frustumCulled = false;
        scene.add(mesh);
        return mesh;
      });
      const write = time => groups.forEach((group, m) => {
        for (let i = 0; i < group.length; i += 1) {
          const o = group[i];
          p.set(o.position[0], time === null ? o.position[1] : lift(o, time), o.position[2]);
          matrix.compose(p, q.set(...o.rotation), s.setScalar(o.scale));
          meshes[m].setMatrixAt(i, matrix);
        }
        meshes[m].instanceMatrix.needsUpdate = true;
      });
      write(null);
      if (kind.moving) update = write;
    } else {
      variant = 'Mesh';
      const meshes = data.objects.map(o => {
        const mesh = new T.Mesh(geometry, materials[o.material]);
        mesh.position.set(...o.position);
        mesh.quaternion.set(...o.rotation);
        mesh.scale.setScalar(o.scale);
        scene.add(mesh);
        return mesh;
      });
      if (kind.moving) update = time => { for (let i = 0; i < meshes.length; i += 1) meshes[i].position.y = lift(data.objects[i], time); };
    }
  }
  return {
    variant,
    frame(time) {
      update(time);
      camera.position.set(...eyeAt(kind, view, time));
      camera.lookAt(...view.target);
      renderer.render(scene, camera);
    },
  };
}
