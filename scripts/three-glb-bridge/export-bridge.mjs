// Original procedural fixture, exported by the official pinned Three.js addon.
import * as THREE from "three";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";

export async function exportBridge() {
  if (THREE.REVISION !== "188") throw Error(`Expected Three.js r188, got ${THREE.REVISION}`);
  const scene = new THREE.Scene();
  scene.name = "BridgeScene";
  const group = new THREE.Group();
  group.name = "BridgeGroup";
  group.position.set(0.25, 0.25, 0);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute([-1,-.75,0, 1,-.75,0, 0,.75,0], 3));
  geometry.setAttribute("normal", new THREE.Float32BufferAttribute([0,0,1, 0,0,1, 0,0,1], 3));
  geometry.setIndex([0,1,2]);
  const material = new THREE.MeshBasicMaterial({ color: new THREE.Color(0, 0, 1) });
  material.name = "BridgeBlue";
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = "BridgeTriangle";
  mesh.position.set(0.25, -0.25, 0);
  group.add(mesh);
  scene.add(group);
  scene.updateMatrixWorld(true);
  try {
    const bounds = new THREE.Box3().setFromObject(scene);
    const world = mesh.getWorldPosition(new THREE.Vector3()).toArray();
    if (JSON.stringify(world) !== "[0.5,0,0]" ||
        JSON.stringify(bounds.min.toArray()) !== "[-0.5,-0.75,0]" ||
        JSON.stringify(bounds.max.toArray()) !== "[1.5,0.75,0]") throw Error("Unexpected source-scene bounds");
    const glb = await new GLTFExporter().parseAsync(scene, { binary: true, trs: true, onlyVisible: true });
    if (!(glb instanceof ArrayBuffer) || glb.byteLength < 28 || glb.byteLength > 1024*1024) {
      throw Error("Expected a small binary GLB");
    }
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", glb));
    const sha256 = Array.from(digest, x => x.toString(16).padStart(2,"0")).join("");
    return {glb,receipt:{threeRevision:THREE.REVISION, bytes:glb.byteLength, sha256, world,
      bounds:{min:bounds.min.toArray(),max:bounds.max.toArray()}}};
  } finally {
    geometry.dispose(); material.dispose();
  }
}
