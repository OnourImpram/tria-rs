// Called only by differential.py with the pinned archive's temporary core module.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const THREE = await import(pathToFileURL(process.argv[2]).href);
if (THREE.REVISION !== "188dev") throw new Error("Unexpected core module revision");

function run(line) {
  const values = line.trim().split(/\s+/).map(Number);
  let i = 0;
  const value = () => values[i++];
  const vector = () => new THREE.Vector3(value(), value(), value());
  function object() {
    const node = new THREE.Object3D();
    node.position.copy(vector());
    node.quaternion.setFromAxisAngle(vector().normalize(), value());
    node.scale.copy(vector());
    return node;
  }

  const parent = object();
  const child = object();
  parent.add(child);
  parent.updateMatrixWorld(true);
  const point = vector();
  const eye = vector();
  const target = vector();
  const fov = value(), aspect = value(), near = value(), far = value();
  const x = value(), y = value();
  const left = value(), right = value(), bottom = value(), top = value();
  const perspective = new THREE.PerspectiveCamera(fov * 180 / Math.PI, aspect, near, far);
  const orthographic = new THREE.OrthographicCamera(left, right, top, bottom, near, far);

  function ray(camera) {
    camera.coordinateSystem = THREE.WebGPUCoordinateSystem;
    camera.position.copy(eye);
    camera.lookAt(target);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
    // Match the near-plane origin convention in both camera models.
    const origin = new THREE.Vector3(x, y, 0).unproject(camera);
    const direction = new THREE.Vector3(x, y, 0.5).unproject(camera).sub(origin).normalize();
    return { origin: origin.toArray(), direction: direction.toArray() };
  }

  const p = ray(perspective);
  const o = ray(orthographic);
  const probe = new THREE.Ray(vector(), vector().normalize());
  const triangle = probe.intersectTriangle(vector(), vector(), vector(), false, new THREE.Vector3());
  const box = probe.intersectBox(new THREE.Box3(vector(), vector()), new THREE.Vector3());
  if (i !== values.length) throw new Error("Unexpected fixture length");
  const world = child.matrixWorld;
  const result = {
    local: parent.matrix.elements,
    world: world.elements,
    inverse: world.clone().invert().elements,
    point: point.clone().applyMatrix4(world).toArray(),
    normal: point.clone().applyNormalMatrix(new THREE.Matrix3().getNormalMatrix(world)).toArray(),
    view: perspective.matrixWorldInverse.elements,
    perspective: perspective.projectionMatrix.elements,
    view_projection: perspective.projectionMatrix.clone().multiply(perspective.matrixWorldInverse).elements,
    orthographic: orthographic.projectionMatrix.elements,
    perspective_origin: p.origin,
    perspective_direction: p.direction,
    orthographic_origin: o.origin,
    orthographic_direction: o.direction,
    ray_triangle: triangle?.toArray() ?? [],
    ray_box: box?.toArray() ?? [],
  };
  if (!Object.values(result).every(group => group.every(Number.isFinite))) {
    throw new Error("Non-finite reference result");
  }
  return result;
}

for (const line of readFileSync(0, "utf8").trim().split("\n")) {
  process.stdout.write(JSON.stringify(run(line)) + "\n");
}
