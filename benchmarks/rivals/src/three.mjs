import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, shapeOf, objectsOf, cloud, splatPly, crowd, lift, eyeAt, MODEL_CAMERA, GROUND, SHADOW } from './scenes.mjs';

/** One adapter for both renderers of three.js, `T` is `three` or `three/webgpu`. */
export async function create(T, makeRenderer, { GLTFLoader, clone, makeSplats }, { canvas, scene: name, count, model, width, height }) {
  const kind = SCENES[name];
  const renderer = await makeRenderer(canvas);
  if (renderer.debug) renderer.debug.checkShaderErrors = false; // as three.js advises for production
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
  if (kind.skinned) {
    const { places, camera: from } = crowd(count);
    view = from;
    const gltf = await new GLTFLoader().parseAsync(model, '');
    const mixers = places.map(place => {
      const copy = clone(gltf.scene), mixer = new T.AnimationMixer(copy);
      copy.position.set(...place);
      scene.add(copy);
      mixer.clipAction(gltf.animations[0]).play();
      return mixer;
    });
    update = time => { for (const mixer of mixers) mixer.setTime(time); };
  } else if (kind.points) {
    const { positions, colors, camera: from } = cloud(count);
    view = from;
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.BufferAttribute(positions, 3));
    geometry.setAttribute('color', new T.BufferAttribute(colors, 3));
    scene.add(new T.Points(geometry, new T.PointsMaterial({ size: 1, sizeAttenuation: false, vertexColors: true })));
  } else if (kind.splats) {
    const { file, camera: from } = splatPly(count);
    view = from;
    scene.add(makeSplats(file));
  } else if (kind.model) {
    const gltf = await new GLTFLoader().parseAsync(model, '');
    scene.add(gltf.scene);
  } else {
    const data = objectsOf(kind, count), shape = shapeOf(kind, count);
    view = data.camera;
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(shape.positions, 3));
    geometry.setAttribute('normal', new T.Float32BufferAttribute(shape.normals, 3));
    geometry.setAttribute('uv', new T.Float32BufferAttribute(shape.uvs, 2));
    geometry.setIndex(shape.indices);
    const materials = PALETTE.map(rgb => new T.MeshStandardMaterial({ color: new T.Color().setRGB(...rgb), roughness: ROUGHNESS, metalness: 0 }));
    if (kind.shadows) {
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = T.PCFShadowMap;
      sun.castShadow = true;
      sun.position.set(...SUN.direction.map(v => v * 60));
      sun.shadow.mapSize.setScalar(SHADOW.resolution);
      Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45, near: 1, far: SHADOW.far });
      sun.shadow.normalBias = 0.05;
      const ground = new T.Mesh(geometry, new T.MeshStandardMaterial({ color: new T.Color().setRGB(...GROUND.color), roughness: 1, metalness: 0 }));
      ground.position.y = -0.5;
      ground.scale.set(GROUND.size, 1, GROUND.size);
      ground.receiveShadow = true;
      scene.add(ground);
    }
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
          matrix.compose(p, q.set(o.rotation[0], o.rotation[1], o.rotation[2], o.rotation[3]), s.setScalar(o.scale));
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
        mesh.castShadow = mesh.receiveShadow = !!kind.shadows;
        scene.add(mesh);
        if (kind.frozen) { mesh.updateMatrixWorld(); mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false; }
        return mesh;
      });
      if (kind.frozen) variant += ', no matrix updates';
      if (kind.moving) update = time => { for (let i = 0; i < meshes.length; i += kind.every ?? 1) meshes[i].position.y = lift(data.objects[i], time); };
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
