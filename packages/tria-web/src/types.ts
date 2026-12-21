/** 3D vector tuple `[x, y, z]`. */
export type Vec3Tuple = readonly [number, number, number];

/** Linear RGBA color tuple `[r, g, b, a]` in `[0, 1]`. */
export type RgbaTuple = readonly [number, number, number, number];

/** Linear RGB radiance tuple `[r, g, b]`. */
export type RgbTuple = readonly [number, number, number];

/** Quaternion tuple `[x, y, z, w]`. */
export type QuatTuple = readonly [number, number, number, number];

/** Built-in procedural primitive mesh kinds supported by `TriaEngine`. */
export type PrimitiveKind =
  | "box"
  | "sphere"
  | "plane"
  | "cylinder"
  | "torus"
  | "cone"
  | "capsule"
  | "icosahedron";

/** Built-in `tria-shader` procedural WGSL presets. */
export type ShaderPreset =
  | "hologram"
  | "marble"
  | "toon"
  | "water"
  | "dissolve"
  | "iridescent_plasma"
  | "displaced_waves";

/** Built-in deterministic `tria-particles` emitter presets. */
export type ParticlePreset = "sparks" | "fire" | "smoke" | "snow" | "fountain";

/** Perspective camera setup options. */
export interface CameraOptions {
  eye: Vec3Tuple;
  target: Vec3Tuple;
  fovY?: number;
  near?: number;
  far?: number;
}

/** Physical PBR material parameters. */
export interface PhysicalMaterialOptions {
  baseColor?: RgbaTuple;
  metallic?: number;
  roughness?: number;
  clearcoat?: number;
  iridescence?: number;
}

/** Point light configuration. */
export interface PointLightOptions {
  position: Vec3Tuple;
  color: RgbTuple;
  intensity: number;
  range: number;
}

/** Spot light configuration. */
export interface SpotLightOptions {
  position: Vec3Tuple;
  direction: Vec3Tuple;
  color: RgbTuple;
  intensity: number;
  range: number;
  innerAngle: number;
  outerAngle: number;
}

/** Raycast pick hit returned by `TriaEngine.pick()`. */
export interface PickResult {
  nodeId: number;
  distance: number;
  position: Vec3Tuple;
  uv: readonly [number, number];
}

/** Structured telemetry snapshot returned by `TriaEngine.telemetry()`. */
export interface EngineTelemetry {
  version: string;
  frame_count: number;
  width: number;
  height: number;
  nodes: number;
  draws: number;
  triangles: number;
  physics_bodies: number;
  active_particles: number;
  splats: number;
  shaders: number;
}
