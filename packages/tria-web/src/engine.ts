/// <reference lib="esnext.disposable" preserve="true" />
import type { TriaEngine as RawEngine } from "../wasm/tria_wasm.js";
import { FrameLoop, OrbitControls, trackRendererLoop, untrackRendererLoop } from "./controls.ts";
import { AssetTransfer, sourceFileBytes } from "./asset-transport.ts";
import { fetchBytes, readPixels } from "./images.ts";
import { arrayBufferBytes, exactOrdinaryTypedView, fixedOrdinaryArrayBufferBytes, fixedOrdinaryTypedView, isOrdinaryArrayBuffer, localTypedView, ordinaryTypedView, requiredTypedView } from "./views.ts";
import {
  checkId,
  checkNumber,
  checkOptions,
  checkTuple,
  checkViewportDimensions,
  floats,
  indices,
  vec3,
  type Keys,
} from "./options.ts";
import type {
  PostProcessOptions,
  ToneMap,
  AnimateOptions,
  Bounds,
  BodyId,
  PhysicsRaycastHit,
  JointId,
  CameraOptions,
  CameraRay,
  CameraState,
  CameraViewMatrices,
  CameraViewRegion,
  OrthographicCameraOptions,
  OrthographicCameraState,
  OrthographicBoundsOptions,
  OrthographicBoundsState,
  DirectionalLightOptions,
  EngineTelemetry,
  FileData,
  SpzV3Metadata,
  EulerOrder,
  GeometryId,
  GeometryInfo,
  GeometryMeshSnapshot,
  GeometryAttributeSnapshot,
  GeometryIndexRange,
  GeometryVertexAttribute,
  GeometryClosestSurfacePoint,
  GeometryOptions,
  TextGeometryOptions,
  GlbExportOptions,
  HdrEnvironmentOptions,
  HdrEnvironmentPixels,
  HemisphereLightOptions,
  ImageSource,
  PixelSource,
  LightBinding,
  LightId,
  LightShadowOptions,
  LightValues,
  LineStyle,
  Mat4,
  MaterialId,
  MaterialOptions,
  MaterialValues,
  NodeId,
  NodePartBinding,
  NodeResourceUse,
  NodeHierarchyRow,
  NodeVisibility,
  NodeOptions,
  NodeShadowOptions,
  NodeTransform,
  NodeTransformBatch,
  NodeValues,
  SubtreeCopy,
  OrbitOptions,
  ParticlePreset,
  PickResult,
  DrawPickResult,
  DrawSurfacePickResult,
  PixelPickResult,
  RawRayPickOptions,
  RawRayPickResult,
  RawPointPixelPickResult,
  WorldRay,
  PointLightOptions,
  PointStyle,
  PrimitiveKind,
  QuatTuple,
  RectLightOptions,
  RgbaTuple,
  RgbTuple,
  ScreenPoint,
  ShaderPreset,
  ShadingModel,
  SizeUnit,
  SpotLightOptions,
  SunShadowOptions,
  TextureId,
  TextureMaterialSlot,
  TextureMaterialUse,
  TextureMetadata,
  TextureOptions,
  TexturePixelSnapshot,
  TexturePixelRegion,
  TextureSamplingOptions,
  TextureTransportOptions,
  UvTransform,
  Vec3Tuple,
} from "./types.ts";

// One internal owner token per raw engine, shared by facades. The token does
// not retain the engine wrapper; an independently live raw engine has its own
// lifetime. Keep the public facade constructors and WASM ABI unchanged.
interface EngineLifetime { disposed: boolean }
const engineLifetimes = new WeakMap<RawEngine, EngineLifetime>();
function lifetimeOf(raw: RawEngine): EngineLifetime {
  let lifetime = engineLifetimes.get(raw);
  if (!lifetime) {
    lifetime = { disposed: false };
    engineLifetimes.set(raw, lifetime);
  }
  return lifetime;
}

/** @internal Reject a disposed SDK owner before marshalling data into WASM. */
export function assertEngineLive(raw: RawEngine): void {
  if (lifetimeOf(raw).disposed) throw new Error("TriaEngine has been disposed");
}

/** Draw-layer masks must survive the unsigned WASM boundary without coercion. */
function checkDrawLayerMask(mask: number): number {
  if (!Number.isInteger(mask) || mask < 0 || mask > 0xffffffff) {
    throw new TypeError("`mask` must be an integer from 0 to 4294967295");
  }
  return mask;
}

function toBounds(v: ArrayLike<number>, at = 0): Bounds {
  const [min, max] = [vec3(v, at), vec3(v, at + 3)];
  return {
    min,
    max,
    center: [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2],
    size: [max[0] - min[0], max[1] - min[1], max[2] - min[2]],
  };
}

/** CSS content extent for the two content-box coordinate queries. */
function contentBoxSize(element: HTMLElement): [number, number] {
  const [width, height] = [element.clientWidth, element.clientHeight];
  // A real element may belong to another window. Keep dimension-only
  // structural callers working outside the DOM without a global window.
  const view = element.ownerDocument?.defaultView;
  if (element.nodeType !== 1 || !view || typeof view.getComputedStyle !== "function") {
    return [width, height];
  }
  const style = view.getComputedStyle(element);
  const pixels = (value: string): number => Number.parseFloat(value) || 0;
  // Client dimensions already exclude borders, but still include padding.
  return [
    Math.max(0, width - pixels(style.paddingLeft) - pixels(style.paddingRight)),
    Math.max(0, height - pixels(style.paddingTop) - pixels(style.paddingBottom)),
  ];
}

const CAMERA_KEYS: Keys<CameraOptions> = { eye: true, target: true, up: true, fovY: true, near: true, far: true };
const WORLD_RAY_KEYS: Keys<WorldRay> = { origin: true, direction: true };
const RAW_RAY_PICK_KEYS: Keys<RawRayPickOptions> = { radius: true, near: true, far: true };
const ORTHOGRAPHIC_CAMERA_KEYS: Keys<OrthographicCameraOptions> = {
  eye: true, target: true, up: true, xMag: true, yMag: true, near: true, far: true,
};
const ORTHOGRAPHIC_BOUNDS_KEYS: Keys<OrthographicBoundsOptions> = {
  eye: true, target: true, up: true, left: true, right: true, bottom: true, top: true, near: true, far: true,
};

/** The camera of an engine, `engine.camera`. */
export class Camera {
  private readonly raw: RawEngine;
  private orbiting: OrbitControls | null = null;

  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /**
   * Places a perspective camera at `eye` and turns it to `target`.
   * This also returns from orthographic mode. Omitted up stays as before;
   * omitted projection settings retain the last perspective setup.
   * For a non-Y-up view, end orbit first. An invalid view leaves the previous
   * active camera and controls unchanged.
   */
  lookAt(options: CameraOptions): this {
    assertEngineLive(this.raw);
    checkOptions("camera", options, CAMERA_KEYS);
    assertEngineLive(this.raw);
    // The raw perspective packet remains available while orthographic is
    // active, so returning to perspective keeps its previous projection defaults.
    const now = this.raw.camera_values();
    const { up = this.getUp(), fovY = now[6], near = now[7], far = now[8] } = options;
    // Snapshot each admitted indexed component once; do not consult a caller's
    // iterator or reread a getter after validation.
    const vector = (name: string, value: Vec3Tuple): Float32Array => {
      if (typeof value !== "object" || value === null || value.length !== 3) {
        throw new TypeError(`\`${name}\` is ${JSON.stringify(value) ?? String(value)}, expected 3 numbers`);
      }
      const packed = new Float32Array(3);
      for (let i = 0; i < 3; i += 1) packed[i] = checkNumber(`${name}[${i}]`, value[i]);
      return packed;
    };
    const e = vector("eye", options.eye), t = vector("target", options.target), u = vector("up", up);
    const f = checkNumber("fovY", fovY), n = checkNumber("near", near), a = checkNumber("far", far);
    assertEngineLive(this.raw);
    this.raw.set_camera_with_up(e, t, u, f, n, a);
    return this;
  }

  /**
   * Activates a symmetric orthographic camera with explicit authored half-extents,
   * near/far clipping distances and pose. Resize preserves the half-extents.
   * End orbit first; legacy fit(), orbit, scene JSON export and Gaussian splat projection
   * are not supported in orthographic mode. Failed adoption is atomic.
   */
  setOrthographic(options: OrthographicCameraOptions): this {
    assertEngineLive(this.raw);
    checkOptions("orthographic camera", options, ORTHOGRAPHIC_CAMERA_KEYS);
    // Materialize declared fields and each vector component exactly once. Do
    // not let a later caller getter or iterator change validated native inputs.
    const { eye, target, up, xMag, yMag, near, far } = options;
    const scalar = (name: string, value: number): number => {
      const n = checkNumber(name, value);
      if (!Number.isFinite(n) || !Number.isFinite(Math.fround(n))) {
        throw new TypeError(`\`${name}\` must be a finite Float32 number`);
      }
      return n;
    };
    const vector = (name: string, value: Vec3Tuple): Float32Array => {
      if (typeof value !== "object" || value === null || value.length !== 3) {
        throw new TypeError(`\`${name}\` must contain three finite numbers`);
      }
      const packed = new Float32Array(3);
      for (let i = 0; i < 3; i += 1) packed[i] = scalar(`${name}[${i}]`, value[i]);
      return packed;
    };
    const e = vector("eye", eye), t = vector("target", target), u = vector("up", up);
    const x = scalar("xMag", xMag), y = scalar("yMag", yMag);
    const n = scalar("near", near), f = scalar("far", far);
    assertEngineLive(this.raw);
    this.raw.set_orthographic_camera(e, t, u, x, y, n, f);
    return this;
  }

  /**
   * Activates explicitly ordered, possibly asymmetric orthographic bounds in
   * view-space units, without moving the authored eye. Resize preserves every
   * bound. End orbit first; the same perspective-only restrictions as
   * setOrthographic apply. Rejected input leaves the active camera unchanged.
   */
  setOrthographicBounds(options: OrthographicBoundsOptions): this {
    assertEngineLive(this.raw);
    checkOptions("orthographic bounds", options, ORTHOGRAPHIC_BOUNDS_KEYS);
    // Snapshot the caller's declared values and each component once, before
    // touching the raw engine. Reject nonfinite and nonzero-underflow inputs.
    const { eye, target, up, left, right, bottom, top, near, far } = options;
    const scalar = (name: string, value: number): number => {
      const n = checkNumber(name, value), narrowed = Math.fround(n);
      if (!Number.isFinite(n) || !Number.isFinite(narrowed) || (n !== 0 && narrowed === 0)) {
        throw new TypeError(`\`${name}\` must be a finite, representable Float32 number`);
      }
      return narrowed;
    };
    const vector = (name: string, value: Vec3Tuple): Float32Array => {
      if (typeof value !== "object" || value === null || value.length !== 3) {
        throw new TypeError(`\`${name}\` must contain three finite numbers`);
      }
      const packed = new Float32Array(3);
      for (let i = 0; i < 3; i += 1) packed[i] = scalar(`${name}[${i}]`, value[i]);
      return packed;
    };
    const e = vector("eye", eye), t = vector("target", target), u = vector("up", up);
    const l = scalar("left", left), r = scalar("right", right);
    const b = scalar("bottom", bottom), h = scalar("top", top);
    const n = scalar("near", near), f = scalar("far", far);
    assertEngineLive(this.raw);
    this.raw.set_orthographic_camera_bounds(e, t, u, l, r, b, h, n, f);
    return this;
  }

  /** Owned exact active orthographic bounds, or null while perspective is active. */
  getOrthographicBounds(): OrthographicBoundsState | null {
    assertEngineLive(this.raw);
    const v = this.raw.orthographic_camera_bounds_values();
    if (v.length === 0) return null;
    if (v.length !== 15 || !v.every(Number.isFinite)) {
      throw new Error("invalid orthographic camera bounds snapshot");
    }
    return { eye: vec3(v), target: vec3(v, 3), up: vec3(v, 6),
      left: v[9], right: v[10], bottom: v[11], top: v[12], near: v[13], far: v[14] };
  }

  /**
   * Owned symmetric orthographic setup, or null while perspective is active.
   * Throws for asymmetric bounds; use getOrthographicBounds to retain their offsets.
   */
  getOrthographic(): OrthographicCameraState | null {
    const v = this.getOrthographicBounds();
    if (v === null) return null;
    if (v.left !== -v.right || v.bottom !== -v.top) {
      throw new Error("asymmetric orthographic camera; use getOrthographicBounds()");
    }
    return { eye: v.eye, target: v.target, up: v.up,
      xMag: v.right, yMag: v.top, near: v.near, far: v.far };
  }

  /** Active perspective pose and projection; throws while orthographic is active. */
  get(): CameraState {
    assertEngineLive(this.raw);
    if (this.raw.orthographic_camera_values().length !== 0) {
      throw new Error("the active camera is orthographic; use getOrthographicBounds()");
    }
    const v = this.raw.camera_values();
    return { eye: vec3(v), target: vec3(v, 3), fovY: v[6], near: v[7], far: v[8] };
  }

  /** Authored world-up direction of the active camera. */
  getUp(): Vec3Tuple {
    assertEngineLive(this.raw);
    return vec3(this.raw.camera_up());
  }

  /**
   * Unbounded world-space ray from the near plane, through normalized device
   * coordinates with positive Y up. Direction is unit length; coordinates
   * outside [-1, 1] are allowed.
   */
  ray(ndcX: number, ndcY: number): CameraRay {
    if (!Number.isFinite(ndcX) || !Number.isFinite(ndcY)) {
      throw new TypeError("camera ray coordinates must be finite numbers");
    }
    const values = this.raw.camera_ray(ndcX, ndcY);
    return { origin: vec3(values), direction: vec3(values, 3) };
  }

  /**
   * Like ray(), with continuous top-left-origin physical pixels or CSS content-box
   * offsets of an element. Element size uses client dimensions minus resolved
   * CSS padding (client-size rounding applies). Coordinates outside are allowed
   * for dragging. Returns null if there is no size. Nonfinite coordinates throw.
   */
  rayAt(x: number, y: number, element?: HTMLElement): CameraRay | null {
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new TypeError("camera ray coordinates must be finite numbers");
    }
    const [width, height] = element
      ? contentBoxSize(element) : [this.raw.width(), this.raw.height()];
    if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) return null;
    return this.ray(x / width * 2 - 1, 1 - y / height * 2);
  }

  /**
   * Moves back or forth until a node, or the whole scene, fits into the picture. Also fits the
   * near and far plane to it. Returns false if there is no mesh to look at.
   */
  fit(nodeId?: NodeId, margin = 1.1): boolean {
    return this.raw.fit_camera(nodeId === undefined ? undefined : checkId("nodeId", nodeId), margin);
  }

  /**
   * Fits a node's subtree, or the whole scene, in the active orthographic
   * camera. Uses the conservative world bounds (hidden nodes count), retains
   * authored view orientation, rectangle aspect and relative optical offset,
   * and fits the depth planes. Margin must be a finite Float32-representable
   * number >= 1; default 1.1. Empty bounds return false. Invalid or
   * unrepresentable requests leave the active camera unchanged.
   * Does not render or edit the authored scene. Legacy fit() remains perspective-only.
   */
  fitOrthographic(nodeId?: NodeId, margin = 1.1): boolean {
    assertEngineLive(this.raw);
    const id = nodeId === undefined ? undefined : checkId("nodeId", nodeId);
    if (!Number.isFinite(margin) || !Number.isFinite(Math.fround(margin)) || margin < 1) {
      throw new RangeError("orthographic fit margin must be finite and >= 1");
    }
    return this.raw.fit_orthographic_camera(id, margin);
  }

  /**
   * Lets mouse, pen and touch on `element` move a nonvertical +Y-up camera,
   * until `dispose()`. A rolled or overhead view is not an orbit camera.
   *
   * Drag turns, right button, Shift drag or two fingers slide, wheel or pinch zoom. The camera
   * moves in {@link EngineBase.update}, which {@link EngineBase.animate} calls. An engine has
   * one set of controls, so a second successful call replaces the first.
   * Rejected options or a failed start leave the previous controls active.
   */
  orbit(element: HTMLElement, options: OrbitOptions = {}): OrbitControls {
    assertEngineLive(this.raw);
    if (this.raw.orthographic_camera_values().length !== 0) {
      throw new Error("orbit controls do not support an orthographic camera");
    }
    this.orbiting = new OrbitControls(this.raw, element, options);
    return this.orbiting;
  }

  /** Ends the controls of {@link orbit}, if there are any. */
  endOrbit(): void {
    this.orbiting?.dispose();
    this.orbiting = null;
  }

  /**
   * Where a world point is in the picture, or `null` for one behind the camera. In pixels of
   * the engine, or in CSS pixels of `element` to place a label over it.
   */
  toScreen(point: Vec3Tuple, element?: HTMLElement): ScreenPoint | null {
    checkTuple("point", point, 3);
    const v = this.raw.project_point(point[0], point[1], point[2]);
    if (v.length === 0) return null;
    const [width, height] = [this.raw.width(), this.raw.height()];
    const visible = v[0] >= 0 && v[0] <= width && v[1] >= 0 && v[1] <= height && v[2] >= 0 && v[2] <= 1;
    const x = element ? (v[0] / width) * element.clientWidth : v[0];
    const y = element ? (v[1] / height) * element.clientHeight : v[1];
    return { x, y, depth: v[2], visible };
  }

  /**
   * Unprojects continuous top-left-origin physical engine pixels and explicit
   * WebGPU clip depth in [0, 1] through the active unjittered camera, returning
   * an owned world-space point. Depth is not linear distance; 0 and 1 are the
   * near and far clip planes when representable. Finite offscreen coordinates
   * are allowed. No CSS scaling, rendering, scene posing or history advance.
   * Invalid inputs or an unrepresentable homogeneous inverse throw.
   */
  fromScreen(x: number, y: number, depth: number): Vec3Tuple {
    assertEngineLive(this.raw);
    const scalar = (name: string, value: number): number => {
      if (!Number.isFinite(value)) {
        throw new TypeError(`\`${name}\` must be a finite number`);
      }
      const narrowed = Math.fround(value);
      if (!Number.isFinite(narrowed) || (value !== 0 && narrowed === 0)) {
        throw new TypeError(`\`${name}\` must be a finite, representable Float32 number`);
      }
      return narrowed;
    };
    const px = scalar("x", x), py = scalar("y", y), z = scalar("depth", depth);
    // Check the original depth, not only its rounded representation.
    if (depth < 0 || depth > 1) throw new RangeError("clip depth must be between 0 and 1");
    const point = localTypedView(this.raw.unproject_point(px, py, z), "Float32Array");
    if (!point || point.length !== 3 || !arrayBufferBytes(point.buffer) ||
        !point.every(Number.isFinite)) {
      throw new Error("invalid screen-world point packet");
    }
    return [point[0], point[1], point[2]];
  }

  /**
   * Snapshot the active unjittered view, projection and combined matrices,
   * or crop them to a contained rectangle in top-left physical engine pixels.
   * The active perspective aspect or fixed orthographic bounds are retained;
   * cropping preserves world-to-view and WebGPU clip depth [0, 1]. Each
   * column-major Float32 matrix is a separate owned 16-element array.
   * Malformed, out-of-bounds or unrepresentable regions throw. This is a
   * mathematical query, not a render, camera change or tiled effect pipeline.
   */
  getViewMatrices(region?: CameraViewRegion): CameraViewMatrices {
    assertEngineLive(this.raw);
    let packed = new Uint32Array(0);
    if (region !== undefined) {
      if (typeof region !== "object" || region === null) {
        throw new TypeError("camera view region must be an object");
      }
      const read = (key: keyof CameraViewRegion): number => {
        const value = region[key];
        assertEngineLive(this.raw);
        if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value > 0xffffffff) {
          throw new TypeError("camera view region fields must be unsigned 32-bit integers");
        }
        return value;
      };
      packed = new Uint32Array([read("x"), read("y"), read("width"), read("height")]);
    }
    assertEngineLive(this.raw);
    const matrices = localTypedView(this.raw.camera_view_matrices(packed), "Float32Array");
    if (!matrices || matrices.length !== 48 || !arrayBufferBytes(matrices.buffer) ||
        !matrices.every(Number.isFinite)) {
      throw new Error("invalid camera view matrices packet");
    }
    return {
      view: matrices.slice(0, 16),
      projection: matrices.slice(16, 32),
      viewProjection: matrices.slice(32, 48),
    };
  }
}

const GEOMETRY_KEYS: Keys<GeometryOptions> = {
  positions: true,
  indices: true,
  normals: true,
  uvs: true,
  uvs1: true,
  colors: true,
  tangents: true,
  topology: true,
};

// Capture the constructor before a caller can replace it or its prototype
// methods. The selected range copies primitive values without iteration.
const IndexRangeArray = Uint32Array;
const UvRangeArray = Float32Array;

const TEXT_GEOMETRY_KEYS: Keys<TextGeometryOptions> = {
  size: true, depth: true, bevelSize: true, bevelSegments: true, maxBytes: true,
};
const TextOptionArray = Float64Array;
const charCode = String.prototype.charCodeAt;
function checkedTextScalars(text: string): void {
  if (typeof text !== "string") throw new TypeError("text must be a string");
  if (text.length > 2048) throw new RangeError("text scalar length limit exceeded");
  let count = 0;
  for (let i = 0; i < text.length; i++) {
    const c = charCode.call(text, i);
    if (c >= 0xd800 && c <= 0xdbff) {
      const next = charCode.call(text, ++i);
      if (!(next >= 0xdc00 && next <= 0xdfff)) throw new TypeError("text contains an unpaired surrogate");
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      throw new TypeError("text contains an unpaired surrogate");
    }
    if (++count > 1024) throw new RangeError("text scalar length limit exceeded");
  }
}
/** Meshes from your own data, `engine.geometries`. */
export class Geometries {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /**
   * Creates a new static geometry from caller-owned simple TrueType glyf text.
   * Fixed 8 MiB font source and 1024-scalar text limits precede WASM marshalling.
   * No variable/CFF/collection/composite outlines, shaping or bevel support.
   * Native work/mesh limits are independent of these transport checks.
   */
  fromText(font: FileData, text: string, options: TextGeometryOptions = {}): GeometryId {
    assertEngineLive(this.raw);
    checkOptions("text geometry", options, TEXT_GEOMETRY_KEYS);
    assertEngineLive(this.raw);
    checkedTextScalars(text);
    const sizeValue = options.size;
    const size = sizeValue === undefined ? 1 : sizeValue;
    assertEngineLive(this.raw);
    const depthValue = options.depth;
    const depth = depthValue === undefined ? 0.2 : depthValue;
    assertEngineLive(this.raw);
    const bevelSizeValue = options.bevelSize;
    const bevelSize = bevelSizeValue === undefined ? 0 : bevelSizeValue;
    assertEngineLive(this.raw);
    const bevelSegmentsValue = options.bevelSegments;
    const bevelSegments = bevelSegmentsValue === undefined ? 0 : bevelSegmentsValue;
    assertEngineLive(this.raw);
    const maxBytesValue = options.maxBytes;
    const maxBytes = maxBytesValue === undefined ? 16 * 1024 * 1024 : maxBytesValue;
    assertEngineLive(this.raw);
    if (!Number.isFinite(size) || size < 0.01 || size > 100) throw new RangeError("text size out of range");
    if (!Number.isFinite(depth) || depth < 0 || depth > size || (depth > 0 && depth < 0.00001)) {
      throw new RangeError("text depth out of range");
    }
    if (bevelSize !== 0 || bevelSegments !== 0) throw new RangeError("text bevel unsupported");
    if (!Number.isInteger(maxBytes) || maxBytes < 1 || maxBytes > 16 * 1024 * 1024) {
      throw new RangeError("text output maxBytes out of range");
    }
    const bytes = fixedOrdinaryTypedView(font, "Uint8Array") ?? fixedOrdinaryArrayBufferBytes(font);
    if (!bytes) throw new TypeError("font must be attached ordinary fixed ArrayBuffer or Uint8Array");
    if (bytes.length > 8 * 1024 * 1024) throw new RangeError("font source byte limit exceeded");
    assertEngineLive(this.raw);
    return this.raw.create_text_geometry(bytes.view, text,
      new TextOptionArray([size, depth, bevelSize, bevelSegments]), maxBytes);
  }

  /**
   * Parses binary or ASCII STL bytes into a new independent static geometry.
   * The actual ArrayBuffer or Uint8Array view is capped at 8 MiB before the
   * WASM copy. Existing parser normals, indexed positions and any admitted
   * linear facet RGBA colors are retained. No node, material, URL or blend
   * policy is inferred; explicitly attach the geometry to a node.
   */
  fromStl(data: FileData): GeometryId {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data, 8 * 1024 * 1024);
    assertEngineLive(this.raw);
    return this.raw.import_stl(bytes);
  }

  /**
   * Parses caller-owned ordinary ASCII or binary PLY into an independent
   * static geometry ID on either CPU-capable entry. The actual source view
   * is limited to 8 MiB before the WASM copy, and the native ordinary-mesh
   * reader enforces additional logical input, work and output limits.
   * No implicit node, material, URL or Gaussian-splat loading is performed.
   */
  fromPly(data: FileData): GeometryId {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data, 8 * 1024 * 1024);
    assertEngineLive(this.raw);
    return this.raw.import_ply(bytes);
  }

  /**
   * Parses caller-owned ordinary PCD v0.7 ASCII, little-endian binary or
   * field-major LZF binary_compressed into independent static point geometry.
   * The exact source view is capped at 8 MiB before the WASM copy; the native
   * parser preserves admitted point order, authored normals and packed RGB.
   * Consistent positive WIDTH × HEIGHT = POINTS grids are flattened in
   * original row-major order; grid metadata is not retained.
   * No node, material, URL or Gaussian-splat resource is inferred.
   */
  fromPcd(data: FileData): GeometryId {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data, 8 * 1024 * 1024);
    assertEngineLive(this.raw);
    return this.raw.import_pcd(bytes);
  }

  /**
   * Parses caller-owned ordinary headerless ASCII XYZ or XYZRGB as a new
   * independent static point geometry on either CPU-capable entry. The
   * actual ordinary ArrayBuffer or Uint8Array view is capped at 8 MiB before
   * the WASM copy; the native parser caps lines at 4096 bytes and points at
   * 250,000. Rows have uniform finite xyz or xyz plus unsigned sRGB bytes.
   * Point order and signed zero are preserved, with identity indices and
   * no welding, zero normals/UVs and optional opaque linear RGBA. No
   * implicit node, material, URL or Gaussian-splat loading is performed.
   */
  fromXyz(data: FileData): GeometryId {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data, 8 * 1024 * 1024);
    if (!isOrdinaryArrayBuffer(bytes.buffer)) {
      throw new TypeError("expected ordinary XYZ bytes backed by an ArrayBuffer");
    }
    assertEngineLive(this.raw);
    return this.raw.import_xyz(bytes);
  }

  /**
   * Parses caller-owned ordinary legacy VTK 2.0/3.0 ASCII or big-endian
   * binary indexed triangular POLYDATA as new independent static geometry.
   * The actual ordinary ArrayBuffer or Uint8Array view is capped at 8 MiB
   * before WASM copying; the native parser caps vertices and triangles at
   * 250,000 each. Finite F32 positions and optional authored normals, ordered
   * triangle indices and optional opaque linear vertex colors are retained.
   * No implicit node, material, URL, arbitrary attributes or topology conversion.
   */
  fromVtk(data: FileData): GeometryId {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data, 8 * 1024 * 1024);
    if (!isOrdinaryArrayBuffer(bytes.buffer)) {
      throw new TypeError("expected ordinary VTK bytes backed by an ArrayBuffer");
    }
    assertEngineLive(this.raw);
    return this.raw.import_vtk(bytes);
  }

  /**
   * Parses caller-owned ordinary single-model MagicaVoxel VOX v150 or v200
   * bytes as new independent centered Y-up static triangle geometry.
   * The exact ordinary ArrayBuffer or Uint8Array view is capped at 8 MiB
   * before WASM copying. Native limits are 1..256 per dimension, 4,194,304
   * cells, 250,000 unique voxels and 62,500 exposed unit faces. Referenced
   * opaque palette colors become linear RGBA. No greedy meshing, scene,
   * material, URL, animation or format inference.
   */
  fromVox(data: FileData): GeometryId {
    assertEngineLive(this.raw);
    const bytes = sourceFileBytes(data, 8 * 1024 * 1024);
    if (!isOrdinaryArrayBuffer(bytes.buffer)) {
      throw new TypeError("expected ordinary VOX bytes backed by an ArrayBuffer");
    }
    assertEngineLive(this.raw);
    return this.raw.import_vox(bytes);
  }

  /** Adds a mesh. Any number of nodes can show it. */
  create(options: GeometryOptions): GeometryId {
    checkOptions("geometry", options, GEOMETRY_KEYS);
    const positions = floats("positions", options.positions);
    if (positions === undefined) throw new TypeError("`positions` is missing");
    return this.raw.create_geometry(
      positions,
      indices("indices", options.indices),
      floats("normals", options.normals),
      floats("uvs", options.uvs),
      floats("uvs1", options.uvs1),
      floats("colors", options.colors),
      floats("tangents", options.tangents),
      options.topology,
    );
  }

  /**
   * Replaces the given lists, in every node that shows the mesh. The others stay, and normals
   * that were computed are computed again. If the number of vertices changes, pass every list
   * that the mesh has. Imported skin and morph streams cannot be resized with this API:
   * keep their vertex count or create a new geometry and use scene.setMesh().
   */
  update(id: GeometryId, options: Partial<GeometryOptions>): this {
    checkOptions("geometry", options, GEOMETRY_KEYS);
    this.raw.update_geometry(
      checkId("geometryId", id),
      floats("positions", options.positions),
      indices("indices", options.indices),
      floats("normals", options.normals),
      floats("uvs", options.uvs),
      floats("uvs1", options.uvs1),
      floats("colors", options.colors),
      floats("tangents", options.tangents),
      options.topology,
    );
    return this;
  }

  /**
   * Replaces a nonempty contiguous interval of stored index items, not whole
   * primitive ordinals. The topology, vertex/index counts, geometry ID and
   * every existing binding stay. Independently cloned geometries and prior
   * owned snapshots are unaffected. Skin and morph streams are rejected.
   * The explicit maxBytes limits the complete represented static mesh (up to
   * 64 MiB), not just the selected input. Only selected indices cross the JS
   * boundary; the native same-cardinality rebuild and temporary transport
   * storage are additional. Computed normals follow the existing update
   * policy; authored normals and other streams (including tangents) stay.
   * An exact no-op retains the allocation and cached primitive. No rendering
   * or GPU sub-buffer upload is implied.
   */
  updateIndexRange(
    id: GeometryId,
    firstIndex: number,
    indices: Uint32Array | Uint16Array | readonly number[],
    maxBytes: number,
  ): this {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(id) || id < 0 || id > 0xffffffff ||
        !Number.isSafeInteger(firstIndex) || firstIndex < 0 || firstIndex > 0xffffffff) {
      throw new RangeError("geometryId and firstIndex must be unsigned 32-bit integers");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("maxBytes must be a whole number of bytes from 0 to 64 MiB");
    }
    const typed = ordinaryTypedView(indices, "Uint32Array") ??
      ordinaryTypedView(indices, "Uint16Array");
    const source = typed?.view ?? (Array.isArray(indices) ? indices : null);
    if (!source) throw new TypeError("indices must be an array or ordinary Uint16Array or Uint32Array");
    const count = typed ? typed.length : source.length;
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(count) || count <= 0 ||
        firstIndex + count > 0xffffffff || count * 4 > maxBytes) {
      throw new RangeError("geometry index range must be nonempty and within the index and byte budget");
    }
    const snapshot = new IndexRangeArray(count);
    for (let i = 0; i < count; i++) {
      const value = source[i];
      assertEngineLive(this.raw);
      if (!Number.isSafeInteger(value) || value < 0 || value > 0xffffffff) {
        throw new RangeError("indices must contain unsigned 32-bit integers");
      }
      snapshot[i] = value;
    }
    assertEngineLive(this.raw);
    this.raw.update_geometry_indices_range(id, firstIndex, snapshot, maxBytes);
    assertEngineLive(this.raw);
    return this;
  }

  /**
   * Edits contiguous xyz positions starting at a zero-based stored vertex,
   * keeping this static geometry ID and every existing binding. Other stored
   * streams stay; automatically computed normals follow the existing update
   * policy. Independently cloned geometries are unaffected. Skin and morph
   * streams are rejected. The complete stored payload must fit maxBytes (at
   * most 64 MiB); the input snapshot and native rebuild add temporary memory.
   * An exact no-op retains the allocation; this is not a GPU sub-buffer upload.
   */
  updatePositionsRange(id: GeometryId, firstVertex: number, positions: Float32Array | readonly number[], maxBytes = 64 * 1024 * 1024): this {
    assertEngineLive(this.raw);
    const geometryId = checkId("geometryId", id);
    if (!Number.isInteger(firstVertex) || firstVertex < 0 || firstVertex > 0xffffffff) {
      throw new RangeError("`firstVertex` must be a whole number in [0, 4294967295]");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number in [0, 67108864]");
    }
    const source = localTypedView(positions, "Float32Array") ??
      (Array.isArray(positions) ? positions : null);
    if (source === null) throw new TypeError("positions must be an array or Float32Array");
    const count = source.length;
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(count) || count <= 0 || count % 3 !== 0 || count > maxBytes / 4) {
      throw new RangeError("positions must be nonempty xyz triples within maxBytes");
    }
    const snapshot = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      const value = source[i];
      assertEngineLive(this.raw);
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw new TypeError("positions must contain finite numbers");
      }
      const rounded = Math.fround(value);
      if (!Number.isFinite(rounded) || (value !== 0 && rounded === 0)) {
        throw new RangeError("position element is outside float32 range");
      }
      snapshot[i] = rounded;
    }
    assertEngineLive(this.raw);
    this.raw.update_geometry_positions_range(geometryId, firstVertex, snapshot, maxBytes);
    return this;
  }

  /**
   * Edits nonempty contiguous RGBA quads starting at a zero-based stored vertex
   * of an existing static color stream. Finite Float32 values are preserved
   * without clamping, including signed zero. All users of this geometry ID
   * see the edit; independent clones and all other streams stay unchanged.
   * The explicit maxBytes budget bounds the complete stored payload (including
   * hidden UV0), at most 64 MiB; transport and rebuild temporaries are additional.
   * Skin and morph streams and a missing color stream are rejected. An exact
   * bitwise no-op retains the allocation. No GPU sub-buffer upload is implied.
   */
  updateColorsRange(id: GeometryId, firstVertex: number, rgba: Float32Array | readonly number[], maxBytes: number): this {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new RangeError("`geometryId` must be a whole number in [0, 4294967295]");
    }
    if (!Number.isInteger(firstVertex) || firstVertex < 0 || firstVertex > 0xffffffff) {
      throw new RangeError("`firstVertex` must be a whole number in [0, 4294967295]");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number in [0, 67108864]");
    }
    const typed = localTypedView(rgba, "Float32Array");
    if (typed && !arrayBufferBytes(typed.buffer)) {
      throw new TypeError("RGBA input must have ordinary ArrayBuffer storage");
    }
    const source = typed ?? (Array.isArray(rgba) ? rgba : null);
    if (source === null) throw new TypeError("RGBA input must be an array or Float32Array");
    const count = source.length;
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(count) || count <= 0 || count % 4 !== 0 || count > maxBytes / 4) {
      throw new RangeError("RGBA input must be nonempty color quads within maxBytes");
    }

    const snapshot = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      const value = source[i];
      assertEngineLive(this.raw);
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw new TypeError("RGBA input must contain finite numbers");
      }
      const rounded = Math.fround(value);
      if (!Number.isFinite(rounded) || (value !== 0 && rounded === 0)) {
        throw new RangeError("RGBA element is outside Float32 range");
      }
      snapshot[i] = rounded;
    }
    assertEngineLive(this.raw);
    this.raw.update_geometry_colors_range(id, firstVertex, snapshot, maxBytes);
    assertEngineLive(this.raw);
    return this;
  }

  /**
   * Edits nonempty contiguous pairs of stored primary sampling UVs starting
   * at a zero-based vertex. All other stored attributes (including normals,
   * UV1, complementary imported UV0 and tangents), topology, normal update
   * policy, geometry ID and existing node bindings stay. Independent clones
   * and owned snapshots are unaffected. Finite Float32 values are not
   * clamped; signed zero is retained. Skin and morph streams are rejected.
   * The explicit maxBytes budget bounds the complete static mesh (including
   * hidden UV0), at most 64 MiB. Only selected pairs cross the JS boundary;
   * snapshot and native mesh-copy temporaries are additional. An exact
   * bitwise no-op retains the allocation and cached primitive. No tangent
   * regeneration, rendering or GPU sub-buffer upload is implied.
   */
  updateUvsRange(id: GeometryId, firstVertex: number, uvs: Float32Array | readonly number[], maxBytes: number): this {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(id) || id < 0 || id > 0xffffffff ||
        !Number.isSafeInteger(firstVertex) || firstVertex < 0 || firstVertex > 0xffffffff) {
      throw new RangeError("geometryId and firstVertex must be unsigned 32-bit integers");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("maxBytes must be a whole number of bytes from 0 to 64 MiB");
    }
    const typed = ordinaryTypedView(uvs, "Float32Array");
    const source = typed?.view ?? (Array.isArray(uvs) ? uvs : null);
    if (source === null) throw new TypeError("UV input must be an array or ordinary Float32Array");
    const count = typed ? typed.length : source.length;
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(count) || count <= 0 || count % 2 !== 0 ||
        firstVertex + count / 2 > 0xffffffff || count * 4 > maxBytes) {
      throw new RangeError("UV input must be nonempty pairs within the vertex and byte budget");
    }
    const snapshot = new UvRangeArray(count);
    for (let i = 0; i < count; i++) {
      const value = source[i];
      assertEngineLive(this.raw);
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw new TypeError("UV input must contain finite numbers");
      }
      const rounded = Math.fround(value);
      if (!Number.isFinite(rounded) || (value !== 0 && rounded === 0)) {
        throw new RangeError("UV element is outside Float32 range");
      }
      snapshot[i] = rounded;
    }
    assertEngineLive(this.raw);
    this.raw.update_geometry_uvs_range(id, firstVertex, snapshot, maxBytes);
    assertEngineLive(this.raw);
    return this;
  }

  /** A built-in shape, about one unit large. Every call and `addPrimitive` share one mesh. */
  primitive(kind: PrimitiveKind): GeometryId {
    return this.raw.primitive_geometry(kind);
  }

  /**
   * Creates an independent static geometry ID with all stored mesh attributes.
   * The immutable data may initially be shared, but later updates or removal of
   * either geometry do not alter the other. No nodes, materials, skin or morph
   * animation bindings are copied; geometry containing skin or morph streams
   * is rejected. This is a local mesh resource, not a posed instance.
   */
  clone(id: GeometryId): GeometryId {
    assertEngineLive(this.raw);
    return this.raw.clone_geometry(checkId("geometryId", id));
  }

  /**
   * Merges compatible stored static geometries in one local coordinate space, in input order.
   * Every source must have the same topology, optional stream presence and normal update policy.
   * Repeated IDs repeat their stored vertices and indices. Skin or morph streams are rejected.
   * The explicit limits count vertices and indices; stored payload and the ID list are each
   * capped at 64 MiB, before output copying. Temporary transport memory is additional.
   * Returns a new independent geometry ID. Existing nodes, materials and resources are unchanged:
   * explicitly bind the result to a node. No transforms, welding or posed geometry are evaluated.
   */
  mergeCompatible(ids: Uint32Array | readonly GeometryId[], maxVertices: number, maxIndices: number): GeometryId {
    assertEngineLive(this.raw);
    for (const [name, value] of [["maxVertices", maxVertices], ["maxIndices", maxIndices]] as const) {
      if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {
        throw new RangeError(`\`${name}\` must be a whole number in [0, 4294967295]`);
      }
    }
    // A genuine Uint32Array is rewrapped with its intrinsic layout, never caller metadata.
    const view = localTypedView(ids, "Uint32Array");
    const list = Array.isArray(ids) ? ids : view;
    if (list === null) {
      throw new TypeError("geometry IDs must be an array or Uint32Array");
    }
    const count = list.length;
    assertEngineLive(this.raw);
    if (!Number.isInteger(count) || count < 0 || count > 64 * 1024 * 1024 / 4) {
      throw new RangeError("geometry ID list exceeds 64 MiB");
    }
    const snapshot = new Uint32Array(count);
    if (view !== null) {
      snapshot.set(view);
    } else {
      for (let i = 0; i < count; i++) {
        const id = list[i];
        assertEngineLive(this.raw);
        snapshot[i] = checkId("geometryId", id);
      }
    }
    assertEngineLive(this.raw);
    return this.raw.merge_compatible_geometries(snapshot, maxVertices, maxIndices);
  }

  /**
   * Bakes a column-major local affine matrix into a new independent static geometry ID.
   * The matrix must contain exactly 16 finite float32-representable numbers, with bottom
   * row [0, 0, 0, 1], and represent an invertible affine transform. Positions, normals
   * and tangent directions are transformed; reflections reverse triangle winding and
   * tangent handedness. Other stored streams and the normal update policy are retained.
   * The stored mesh payload must fit maxBytes (at most 64 MiB; transport is additional).
   * Rejects skin or morph streams and numerically unusable transforms before resource
   * creation. No existing geometry, material, node or posed geometry is changed.
   */
  transformed(id: GeometryId, matrix: Float32Array | readonly number[], maxBytes = 64 * 1024 * 1024): GeometryId {
    assertEngineLive(this.raw);
    const geometryId = checkId("geometryId", id);
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number in [0, 67108864]");
    }
    const view = localTypedView(matrix, "Float32Array");
    const list = Array.isArray(matrix) ? matrix : view;
    if (list === null) throw new TypeError("matrix must be an array or Float32Array");
    const count = list.length;
    assertEngineLive(this.raw);
    if (count !== 16) throw new RangeError("matrix must have 16 column-major numbers");
    const snapshot = new Float32Array(16);
    for (let i = 0; i < 16; i++) {
      const value = list[i];
      assertEngineLive(this.raw);
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw new TypeError("matrix must have 16 finite numbers");
      }
      // Check the authored bottom row before conversion: rounding must not
      // turn a projective matrix into an apparently valid affine matrix.
      if (i % 4 === 3 && value !== (i === 15 ? 1 : 0)) {
        throw new RangeError("matrix must have affine bottom row [0, 0, 0, 1]");
      }
      const rounded = Math.fround(value);
      if (!Number.isFinite(rounded) || (value !== 0 && rounded === 0)) {
        throw new RangeError("matrix element is outside float32 range");
      }
      snapshot[i] = rounded;
    }
    assertEngineLive(this.raw);
    return this.raw.transformed_geometry(geometryId, snapshot, maxBytes);
  }

  /**
   * Recomputes area-weighted base normals from the stored indexed triangles, for every
   * node using this geometry. Retains its ID, vertex and index order, other authored
   * streams and existing normal update policy. Unused or degenerate vertices with no
   * usable normal keep their authored normal. Does not weld vertices or evaluate a
   * posed mesh. Lines, points, tangent streams and nonempty normal/tangent morph
   * deltas are rejected before any mutation; rebuild dependent streams separately.
   */
  recomputeSmoothNormals(id: GeometryId): this {
    assertEngineLive(this.raw);
    this.raw.recompute_geometry_smooth_normals(checkId("geometryId", id));
    return this;
  }

  /**
   * Recomputes (or replaces) the stored per-vertex tangent xyzw stream of one
   * nonempty static indexed triangle geometry, using its base normals and
   * primary sampling UVs. Both entries use the existing native tangent algorithm,
   * including its represented UV-chart and degenerate/unused-vertex policies.
   * All other stored streams, the ID, attached users and normal-update policy
   * are retained; independent clones and earlier owned readbacks do not change.
   * The explicit integer maxBytes in [0, 64 MiB] bounds the complete destination
   * payload including hidden UV0 and new tangents; scratch/rebuild memory is
   * additional. At most 250,000 vertices and 750,000 index occurrences are
   * admitted. Skin/morph streams and empty/nontriangle geometry are rejected.
   * Exact bitwise no-ops preserve the allocation and primitive cache; a changed
   * stream evicts the primitive cache entry. No rendering, pose sampling, or
   * MikkTSpace grouping/splitting is performed.
   */
  recomputeTangents(id: GeometryId, maxBytes: number): this {
    assertEngineLive(this.raw);
    // Do not stringify or coerce invalid caller values when reporting an error.
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 64 MiB");
    }
    this.raw.recompute_geometry_tangents(id, maxBytes);
    return this;
  }

  /**
   * Derives a new line geometry from the stored local triangle mesh. Open borders and
   * creases sharper than `angleRadians` (default 0.02 radians) are retained. The finite
   * angle must be between 0 and Math.PI, inclusive. This is an independent snapshot,
   * not the world-space or currently skinned/morphed shape of an instance.
   */
  edges(id: GeometryId, angleRadians = 0.02): GeometryId {
    assertEngineLive(this.raw);
    const geometryId = checkId("geometryId", id);
    checkNumber("angleRadians", angleRadians);
    if (!Number.isFinite(angleRadians) || angleRadians < 0 || angleRadians > Math.PI) {
      throw new RangeError("`angleRadians` must be a finite number from 0 to Math.PI");
    }
    return this.raw.geometry_edges(geometryId, angleRadians);
  }

  /**
   * Copies one stored ordinary static local mesh to an owned binary little-endian PLY.
   * The complete file budget is an integer from 0 to 8 MiB (default 8 MiB).
   * Retains nonempty triangles or identity-indexed points, normals, primary UVs
   * and optional RGBA. Extra streams, lossy topology and out-of-range colors
   * are rejected. No scene transforms, materials, render or download.
   */
  exportPly(id: GeometryId, maxBytes = 8 * 1024 * 1024): Uint8Array {
    assertEngineLive(this.raw);
    const geometryId = checkId("geometryId", id);
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 8 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 8 MiB");
    }
    return this.raw.export_geometry_ply(geometryId, maxBytes);
  }

  /**
   * Copies one stored nonempty static local line geometry to owned binary
   * little-endian edge-only PLY. The required complete file budget is an
   * integer from 0 to 8 MiB; at most 250,000 stored vertices and 750,000 index
   * items. All supported vertex attributes and ordered edge pairs are retained.
   * Rejects other topology, extra streams and out-of-range linear colors.
   * No scene, material, pose, network request or automatic download.
   */
  exportPlyEdges(id: GeometryId, maxBytes: number): Uint8Array {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 8 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 8 MiB");
    }
    return this.raw.export_geometry_ply_edges(id, maxBytes);
  }

  /**
   * Copies one stored nonempty static local triangle mesh to owned binary STL.
   * The complete file budget is an integer from 0 to 8 MiB (default 8 MiB).
   * Stores ordered facet positions and geometric normals, not primary UVs or
   * authored vertex normals. Colors, extra streams, lines and points are rejected.
   * No scene transforms, materials, render or download.
   */
  exportStl(id: GeometryId, maxBytes = 8 * 1024 * 1024): Uint8Array {
    assertEngineLive(this.raw);
    const geometryId = checkId("geometryId", id);
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 8 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 8 MiB");
    }
    return this.raw.export_geometry_stl(geometryId, maxBytes);
  }

  /**
   * Copies one stored nonempty static local triangle geometry to an owned
   * Magics-style binary STL file, with explicitly representable flat facet
   * RGB and one common alpha8. The required complete file budget is an integer
   * from 0 to 8 MiB and at most 250,000 stored vertices. No other extra streams,
   * scene transforms, material export, fetch or automatic download.
   */
  exportStlMagics(id: GeometryId, maxBytes: number): Uint8Array {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 8 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 8 MiB");
    }
    return this.raw.export_geometry_stl_magics(id, maxBytes);
  }

  /**
   * Copies one nonempty stored static local mesh to owned UTF-8 Wavefront OBJ.
   * The complete file budget is an integer from 0 to 8 MiB (default 8 MiB).
   * Triangle, line and point occurrence order is retained. Applicable UVs and
   * normals and optional opaque sRGB RGB use the existing raw OBJ encoding.
   * Extra streams and nonopaque or out-of-range linear colors are rejected.
   * No scene transforms, materials, render or download.
   */
  exportObj(id: GeometryId, maxBytes = 8 * 1024 * 1024): Uint8Array {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 8 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 8 MiB");
    }
    return this.raw.export_geometry_obj(id, maxBytes);
  }

  /**
   * Copies one stored nonempty static local identity-indexed point cloud to an
   * owned ordinary binary PCD file. The required complete file budget is an
   * integer from 0 to 8 MiB, with at most 250,000 stored points. Preserves the
   * represented finite position/normal words and only exactly representable
   * opaque sRGB8 colors. Primary UVs must be bitwise zero; any extra stream
   * or lossy index order is rejected. No scene, pose, network or download.
   */
  exportPcd(id: GeometryId, maxBytes: number): Uint8Array {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 8 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 8 MiB");
    }
    return this.raw.export_geometry_pcd(id, maxBytes);
  }

  /**
   * Finds the closest point on one stored static indexed triangle surface.
   * Without a matrix the query, returned position and distance are local units;
   * an explicit 16-number column-major affine matrix selects world units (including
   * singular collapse, reflection or shear). The finite nonnegative cutoff is
   * inclusive; equal distances prefer the lower original triangle ordinal.
   * The whole stored triangle-occurrence count must fit maxTriangles (1 to 250,000),
   * even for a miss. Empty/nontriangle geometry or an unrepresentable hit returns
   * null. Skin/morph streams, missing IDs and malformed inputs are rejected.
   * No scene placement, visibility, pose, rendering, resource creation or mutation.
   * Returned position, index triplet and barycentric tuples are independent copies.
   */
  closestSurfacePoint(
    id: GeometryId, point: Vec3Tuple, maxDistance: number, maxTriangles: number,
    matrix?: Mat4 | readonly number[],
  ): GeometryClosestSurfacePoint | null {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxTriangles) || maxTriangles < 1 || maxTriangles > 250000) {
      throw new RangeError("`maxTriangles` must be an integer in [1, 250000]");
    }
    const narrow = (value: number): number => {
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw new TypeError("closest surface inputs must be finite numbers");
      }
      const rounded = Math.fround(value);
      if (!Number.isFinite(rounded) || (value !== 0 && rounded === 0)) {
        throw new RangeError("closest surface input is outside Float32 range");
      }
      return rounded;
    };
    const cutoff = narrow(maxDistance);
    if (maxDistance < 0) throw new RangeError("`maxDistance` must be nonnegative");
    const snapshot = (value: Vec3Tuple | Mat4 | readonly number[], size: number): Float32Array => {
      if (typeof value !== "object" || value === null) {
        throw new TypeError("closest surface point/matrix must be a numeric list");
      }
      // Read a genuine typed array through its intrinsic view, not caller-owned
      // metadata. Shared backing memory cannot be an independent snapshot.
      const typed = localTypedView(value, "Float32Array");
      if ((ArrayBuffer.isView(value) && !typed) || (typed && !arrayBufferBytes(typed.buffer))) {
        throw new TypeError("closest surface typed input must be an ordinary Float32Array");
      }
      const list = typed ?? value;
      const length = list.length;
      assertEngineLive(this.raw);
      if (length !== size) throw new RangeError("closest surface point/matrix has the wrong length");
      const packed = new Float32Array(size);
      for (let i = 0; i < size; i++) {
        const element = list[i];
        assertEngineLive(this.raw);
        if (size === 16 && i % 4 === 3 && element !== (i === 15 ? 1 : 0)) {
          throw new RangeError("closest surface matrix must have affine bottom row [0, 0, 0, 1]");
        }
        packed[i] = narrow(element);
      }
      return packed;
    };
    const query = snapshot(point, 3);
    const model = matrix === undefined ? new Float32Array() : snapshot(matrix, 16);
    assertEngineLive(this.raw);
    const packet = this.raw.geometry_closest_surface_point(id, query, cutoff, maxTriangles, model);
    assertEngineLive(this.raw);
    const result = localTypedView(packet, "Float64Array");
    if (!result || !arrayBufferBytes(result.buffer)) throw new Error("invalid closest surface result");
    if (result.length === 0) return null;
    if (result.length !== 11 || !result.every(Number.isFinite)) {
      throw new Error("invalid closest surface result");
    }
    const [triangle, distance, x, y, z, a, b, c, u, v, w] = result;
    if (!Number.isInteger(triangle) || triangle < 0 || triangle >= maxTriangles ||
        distance < 0 || distance > cutoff ||
        ![a, b, c].every(i => Number.isInteger(i) && i >= 0 && i <= 0xffffffff) ||
        ![u, v, w].every(weight => weight >= 0 && weight <= 1) ||
        Math.abs(u + v + w - 1) > 2 * 2 ** -23) {
      throw new Error("invalid closest surface result");
    }
    return { triangle, distance, position: [x, y, z], vertices: [a, b, c], barycentric: [u, v, w] };
  }

  /**
   * Copies the stored local xyz positions and explicit indices of a mesh in one synchronous
   * read, with independent caller-owned arrays. Not a world-space or skinned/morphed pose.
   * `maxBytes` is an integer combined array-payload budget in [0, 64 MiB], default 64 MiB.
   * The native read checks this before copying; temporary transport memory is additional.
   * Editing the returned arrays does not edit the geometry: use update() for changes.
   */
  readMesh(id: GeometryId, maxBytes = 64 * 1024 * 1024): GeometryMeshSnapshot {
    assertEngineLive(this.raw);
    const geometryId = checkId("geometryId", id);
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 64 MiB");
    }
    const packet = this.raw.geometry_mesh_snapshot(geometryId, maxBytes);
    const header = 12;
    if (packet.byteLength < header) throw new Error("invalid geometry snapshot header");
    const view = new DataView(packet.buffer, packet.byteOffset, packet.byteLength);
    const code = view.getUint32(0, true);
    const vertexCount = view.getUint32(4, true);
    const indexCount = view.getUint32(8, true);
    const topology = code === 0 ? "triangles" : code === 1 ? "lines" : code === 2 ? "points" : null;
    const positionCount = vertexCount * 3;
    const positionBytes = positionCount * 4;
    const payload = positionBytes + indexCount * 4;
    if (topology === null || payload > maxBytes || packet.byteLength !== header + payload) {
      throw new Error("invalid geometry snapshot packet");
    }
    const positions = new Float32Array(positionCount);
    const indices = new Uint32Array(indexCount);
    for (let i = 0; i < positionCount; i++) {
      positions[i] = view.getFloat32(header + i * 4, true);
    }
    const indexStart = header + positionBytes;
    for (let i = 0; i < indexCount; i++) {
      indices[i] = view.getUint32(indexStart + i * 4, true);
    }
    return { positions, indices, topology };
  }

  /**
   * Copies all represented static local vertex attributes and explicit indices together.
   * The complete stream payload is bounded by maxBytes from zero to 64 MiB, excluding
   * packet headers and temporary transport memory. Optional absent streams are null.
   * Primary UVs are the stored sampling UVs, with complementary imported UV0 separate.
   * Returned typed arrays are caller-owned, independent of future edits/disposal.
   * Skin/morph streams are not supported; no pose sampling, rendering or mutation.
   */
  readAttributes(id: GeometryId, maxBytes = 64 * 1024 * 1024): GeometryAttributeSnapshot {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(id) || id < 0 || id > 0xffffffff) {
      throw new RangeError("`geometryId` must be an unsigned 32-bit integer");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 64 MiB");
    }
    const packet = localTypedView(this.raw.geometry_attributes_snapshot(id, maxBytes), "Uint8Array");
    const header = 20;
    // Use intrinsic view metadata and ordinary, non-shared backing storage.
    if (!packet || !arrayBufferBytes(packet.buffer) || packet.byteLength < header ||
        packet.byteLength > header + maxBytes) {
      throw new Error("invalid geometry attribute snapshot header");
    }
    const view = new DataView(packet.buffer, packet.byteOffset, packet.byteLength);
    const version = view.getUint32(0, true);
    const code = view.getUint32(4, true);
    const vertexCount = view.getUint32(8, true);
    const indexCount = view.getUint32(12, true);
    const flags = view.getUint32(16, true);
    const topology = code === 0 ? "triangles" : code === 1 ? "lines" : code === 2 ? "points" : null;
    const group = code === 0 ? 3 : code === 1 ? 2 : 1;
    const stride = 32 + ((flags & 1) ? 8 : 0) + ((flags & 2) ? 8 : 0) +
      ((flags & 4) ? 16 : 0) + ((flags & 8) ? 16 : 0);
    // All products of u32 counts and these fixed strides are safe JS integers.
    const payload = vertexCount * stride + 4 * indexCount;
    if (version !== 1 || topology === null || flags > 15 || indexCount % group !== 0 ||
        payload > maxBytes || packet.byteLength !== header + payload) {
      throw new Error("invalid geometry attribute snapshot packet");
    }
    let at = header;
    const readFloats = (size: number): Float32Array => {
      const values = new Float32Array(vertexCount * size);
      for (let i = 0; i < values.length; i++, at += 4) {
        const value = view.getFloat32(at, true);
        if (!Number.isFinite(value)) throw new Error("invalid geometry attribute snapshot value");
        values[i] = value;
      }
      return values;
    };
    const positions = readFloats(3);
    const normals = readFloats(3);
    const uvs = readFloats(2);
    const uvs1 = (flags & 1) ? readFloats(2) : null;
    const sourceUv0 = (flags & 2) ? readFloats(2) : null;
    const colors = (flags & 4) ? readFloats(4) : null;
    const tangents = (flags & 8) ? readFloats(4) : null;
    const indices = new Uint32Array(indexCount);
    for (let i = 0; i < indexCount; i++, at += 4) {
      const index = view.getUint32(at, true);
      if (index >= vertexCount) throw new Error("invalid geometry attribute snapshot index");
      indices[i] = index;
    }
    return { positions, indices, topology, normals, uvs, uvs1, sourceUv0, colors, tangents };
  }

  /**
   * Copies one interval of one represented stored static local vertex stream.
   * The explicit maxBytes limits the selected float32 payload to 0..64 MiB;
   * temporary transport memory is additional. Optional absent streams fail, even
   * for empty intervals. No pose/GPU reads, mutation or whole-geometry copy.
   * Returned values in vertex order are caller-owned, including signed zeros.
   */
  readAttributeRange(
    id: GeometryId,
    attribute: GeometryVertexAttribute,
    firstVertex: number,
    vertexCount: number,
    maxBytes: number,
  ): Float32Array {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(id) || id < 0 || id > 0xffffffff ||
        !Number.isSafeInteger(firstVertex) || firstVertex < 0 || firstVertex > 0xffffffff ||
        !Number.isSafeInteger(vertexCount) || vertexCount < 0 || vertexCount > 0xffffffff) {
      throw new RangeError("geometryId, firstVertex and vertexCount must be unsigned 32-bit integers");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("maxBytes must be a whole number of bytes from 0 to 64 MiB");
    }
    let code: number;
    let width: number;
    switch (attribute) {
      case "positions": code = 0; width = 3; break;
      case "normals": code = 1; width = 3; break;
      case "uvs": code = 2; width = 2; break;
      case "uvs1": code = 3; width = 2; break;
      case "sourceUv0": code = 4; width = 2; break;
      case "colors": code = 5; width = 4; break;
      case "tangents": code = 6; width = 4; break;
      default: throw new TypeError("invalid geometry vertex attribute selector");
    }
    // A u32 count and fixed widths keep these arithmetic products exact in JS.
    const elements = vertexCount * width;
    if (firstVertex + vertexCount > 0xffffffff || elements * 4 > maxBytes) {
      throw new RangeError("geometry attribute range exceeds vertex or byte budget");
    }
    const rawRange = this.raw.geometry_attribute_range(id, code, firstVertex, vertexCount, maxBytes);
    assertEngineLive(this.raw);
    const view = localTypedView(rawRange, "Float32Array");
    if (!view || view.length !== elements || !arrayBufferBytes(view.buffer)) {
      throw new Error("invalid geometry attribute range result");
    }
    for (const value of view) {
      if (!Number.isFinite(value)) throw new Error("invalid geometry attribute range value");
    }
    return new Float32Array(view);
  }

  /**
   * Copies an arbitrary interval of authored stored index items, without copying
   * positions/attributes or sampling a deformed pose. The explicit maxBytes
   * limits only the selected u32 payload to 0..64 MiB. A valid empty interval,
   * including at the end, returns an owned empty array. Header and temporary
   * transport memory are additional; returned metadata and indices describe the
   * same stored geometry read, including skin/morph authored connectivity.
   */
  readIndexRange(
    id: GeometryId,
    firstIndex: number,
    indexCount: number,
    maxBytes: number,
  ): GeometryIndexRange {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(id) || id < 0 || id > 0xffffffff ||
        !Number.isSafeInteger(firstIndex) || firstIndex < 0 || firstIndex > 0xffffffff ||
        !Number.isSafeInteger(indexCount) || indexCount < 0 || indexCount > 0xffffffff) {
      throw new RangeError("geometryId, firstIndex and indexCount must be unsigned 32-bit integers");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("maxBytes must be a whole number of bytes from 0 to 64 MiB");
    }
    const end = firstIndex + indexCount;
    if (end > 0xffffffff || indexCount * 4 > maxBytes) {
      throw new RangeError("geometry index range exceeds index or byte budget");
    }

    const rawRange = this.raw.geometry_index_range(id, firstIndex, indexCount, maxBytes);
    assertEngineLive(this.raw);
    const header = 5;
    const packet = exactOrdinaryTypedView(rawRange, "Uint32Array", header + indexCount);
    if (!packet) throw new Error("invalid geometry index range result");
    const code = packet[0], vertexCount = packet[1], totalIndexCount = packet[2];
    const offset = packet[3], count = packet[4];
    const topology = code === 0 ? "triangles" : code === 1 ? "lines" : code === 2 ? "points" : null;
    const group = code === 0 ? 3 : code === 1 ? 2 : 1;
    if (topology === null || totalIndexCount % group !== 0 ||
        (totalIndexCount !== 0 && vertexCount === 0) || offset !== firstIndex ||
        count !== indexCount || end > totalIndexCount) {
      throw new Error("invalid geometry index range packet");
    }
    const indices = new IndexRangeArray(indexCount);
    for (let i = 0; i < indexCount; i++) {
      const index = packet[header + i];
      if (index >= vertexCount) throw new Error("invalid geometry index range value");
      indices[i] = index;
    }
    assertEngineLive(this.raw);
    return { topology, vertexCount, totalIndexCount, firstIndex: offset, indices };
  }

  /** Counts and bounds of a mesh. */
  info(id: GeometryId): GeometryInfo {
    const v = this.raw.geometry_info(checkId("geometryId", id));
    return { vertices: v[0], indices: v[1], bounds: v.length > 2 ? toBounds(v, 2) : null };
  }

  /** Frees the memory of a mesh. Throws while a node still shows it. */
  remove(id: GeometryId): void {
    this.raw.remove_geometry(checkId("geometryId", id));
  }
}

const TEXTURE_KEYS: Keys<TextureOptions> = { colorSpace: true, wrapU: true, wrapV: true, filter: true };
const TEXTURE_SAMPLING_KEYS: Keys<TextureSamplingOptions> = { wrapU: true, wrapV: true, filter: true };
const TEXTURE_TRANSPORT_KEYS: Keys<TextureTransportOptions> = { signal: true, maxSourceBytes: true };

function textureFilter(options: TextureOptions): "linear" | "nearest" {
  checkOptions("texture", options, TEXTURE_KEYS);
  const { filter = "linear" } = options;
  if (filter !== "linear" && filter !== "nearest") {
    throw new TypeError(`\`filter\` is ${String(filter)}, use linear or nearest`);
  }
  return filter;
}

// The selected-region boundary copies indexed bytes with the captured constructor.
const TextureRegionArray = Uint8Array;

/** Images for materials, `engine.textures`. */
export class Textures {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /**
   * Adds an image: pixels in memory, or anything that a browser can draw, such as an
   * `ImageBitmap`, a loaded `<img>`, a canvas or a video frame.
   */
  create(source: ImageSource, options: TextureOptions = {}): TextureId {
    return this.upload(source, options);
  }

  private upload(source: ImageSource, options: TextureOptions, beforeUpload?: () => void): TextureId {
    const filter = textureFilter(options);
    const { colorSpace = "srgb", wrapU = "repeat", wrapV = "repeat" } = options;
    const { width, height, data } = readPixels(source);
    // A decoded load may be cancelled or lose its owner during option reads
    // or image readback. Admission must be checked before native allocation.
    beforeUpload?.();
    return this.raw.create_texture_with_filter(width, height, data, colorSpace, wrapU, wrapV, filter);
  }

  /**
   * Downloads and decodes an image, and adds it. Needs a browser.
   * Separate opt-in transport options bound source bytes and cancel before adoption.
   * Without them, loading keeps its previous transport behavior.
   */
  async load(
    url: string | URL,
    options: TextureOptions = {},
    transport?: TextureTransportOptions,
  ): Promise<TextureId> {
    textureFilter(options);
    if (transport !== undefined) {
      checkOptions("texture transport", transport, TEXTURE_TRANSPORT_KEYS);
      const transfer = new AssetTransfer(transport, () => assertEngineLive(this.raw));
      return transfer.run(async () => {
        const { bytes } = await transfer.fetchSource(url);
        return transfer.withImageBitmap(bytes, image => this.upload(image, options, () => transfer.check()));
      });
    }
    assertEngineLive(this.raw);
    const bytes = await fetchBytes(url);
    assertEngineLive(this.raw);
    const blob = new Blob([bytes]);
    const image = await createImageBitmap(blob, {
      premultiplyAlpha: "none",
      colorSpaceConversion: "none",
    });
    try {
      assertEngineLive(this.raw);
      return this.upload(image, options, () => assertEngineLive(this.raw));
    } finally {
      image.close();
    }
  }

  /**
   * Clones a stored decoded level-zero texture as an independently editable ID.
   * Immutable source pixels are shared internally; current color and sampling
   * settings (including imported sampling-view metadata) are preserved.
   * No material is rebound. Rebind explicitly before editing the copy.
   * Removed IDs, disposed engines, compressed textures and stored mip pyramids
   * are rejected.
   */
  clone(id: TextureId): TextureId {
    assertEngineLive(this.raw);
    return this.raw.clone_texture(checkId("textureId", id));
  }

  /**
   * Takes new pixels, for a canvas or video that changes. Every material that shows the texture
   * changes. The size may differ, the options stay.
   */
  update(id: TextureId, source: ImageSource): this {
    const { width, height, data } = readPixels(source);
    this.raw.update_texture(checkId("textureId", id), width, height, data);
    return this;
  }

  /**
   * Edits a stored decoded level-zero RGBA8 rectangle at a zero-based top-left
   * pixel coordinate. The texture size, ID, material bindings and sampling
   * metadata stay; independently cloned IDs are unaffected. The nonempty
   * tightly packed, unpremultiplied pixel input is copied, not retained.
   * The complete resident RGBA payload must fit maxBytes (0–64 MiB, default
   * 64 MiB), even for an exact no-op; temporary transport/rebuild memory is
   * additional. Compressed, stored-mipped and active CPU-mip views are rejected.
   * Invalid edits change nothing. Exact no-ops keep the existing allocation.
   * A real edit rebuilds the immutable backing; no GPU subimage upload is implied.
   */
  updateRegion(id: TextureId, x: number, y: number, pixels: Readonly<PixelSource>, maxBytes = 64 * 1024 * 1024): this {
    assertEngineLive(this.raw);
    // Fixed error text avoids invoking arbitrary coercion hooks on hostile IDs,
    // coordinates or dimensions.
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff ||
        !Number.isInteger(x) || x < 0 || x > 0xffffffff ||
        !Number.isInteger(y) || y < 0 || y > 0xffffffff) {
      throw new TypeError("texture ID and region coordinates must be unsigned 32-bit integers");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 64 MiB");
    }
    if (typeof pixels !== "object" || pixels === null) throw new TypeError("region pixels must be a PixelSource");
    const width = pixels.width;
    assertEngineLive(this.raw);
    const height = pixels.height;
    assertEngineLive(this.raw);
    if (!Number.isInteger(width) || width <= 0 || width > 0xffffffff ||
        !Number.isInteger(height) || height <= 0 || height > 0xffffffff) {
      throw new RangeError("texture region dimensions must be positive unsigned 32-bit integers");
    }
    const length = width * height * 4;
    if (!Number.isSafeInteger(length) || length > maxBytes) {
      throw new RangeError("texture region RGBA bytes exceed maxBytes");
    }
    const data = pixels.data;
    assertEngineLive(this.raw);
    // Rewrap the genuine byte view through its intrinsic layout, including
    // offset subarrays and foreign realms; own metadata and proxies cannot
    // supply the length. Shared and detached backing stores are not admitted.
    const view = localTypedView(data, "Uint8Array") ?? localTypedView(data, "Uint8ClampedArray");
    if (!view || view.length !== length || arrayBufferBytes(view.buffer) === null) {
      throw new TypeError("texture region data must be an exact RGBA8 byte view of an ordinary ArrayBuffer");
    }
    const snapshot = new Uint8Array(view);
    assertEngineLive(this.raw);
    this.raw.update_texture_region(id, x, y, width, height, snapshot, maxBytes);
    return this;
  }

  /**
   * Changes a texture's wrapping or filter without replacing its pixels or ID.
   * All materials showing it use the new sampler. Omitted settings stay.
   * Invalid options change nothing; color space and other sampling-view
   * metadata stay. Other texture IDs are unaffected.
   */
  setSampling(id: TextureId, options: TextureSamplingOptions): this {
    assertEngineLive(this.raw);
    const texture = checkId("textureId", id);
    checkOptions("texture sampling", options, TEXTURE_SAMPLING_KEYS);
    const { wrapU, wrapV, filter } = options;
    const admit = (name: string, value: unknown, allowed: readonly string[]): void => {
      if (value !== undefined && (typeof value !== "string" || !allowed.includes(value))) {
        throw new TypeError(`\`${name}\` is ${String(value)}, use ${allowed.join(", ")}`);
      }
    };
    admit("wrapU", wrapU, ["repeat", "mirror", "clamp"]);
    admit("wrapV", wrapV, ["repeat", "mirror", "clamp"]);
    admit("filter", filter, ["linear", "nearest"]);
    // Structural option getters may synchronously dispose the owner.
    assertEngineLive(this.raw);
    this.raw.set_texture_sampling(texture, wrapU, wrapV, filter);
    return this;
  }

  /**
   * Reinterprets the stored decoded level-zero RGB texels as sRGB or linear
   * without converting or copying pixels. The texture ID, sampling metadata,
   * and material bindings stay; other texture IDs are unaffected.
   * Compressed textures, stored mip pyramids and removed IDs are rejected.
   * A texture used by any live normal, metallic-roughness or occlusion map
   * must stay linear, including when its material is not bound to a node.
   * Invalid edits change nothing.
   */
  setColorSpace(id: TextureId, colorSpace: "srgb" | "linear"): this {
    assertEngineLive(this.raw);
    const texture = checkId("textureId", id);
    // Reject nonliteral values without invoking user coercion hooks.
    if (colorSpace !== "srgb" && colorSpace !== "linear") {
      throw new TypeError("`colorSpace` must be srgb or linear");
    }
    this.raw.set_texture_color_space(texture, colorSpace);
    return this;
  }

  /**
   * Copies the stored decoded level-zero RGBA8 pixels, top row first, and current
   * sampling/color settings. No color conversion, filtering, mip or GPU readback.
   * `maxBytes` is an integer RGBA payload budget in [0, 64 MiB], default 64 MiB,
   * checked by native code before copying; temporary transport memory is additional.
   * GPU-compressed textures cannot be read this way. The independent data remains
   * usable after the texture or engine is removed; use update() to apply edits.
   */
  readPixels(id: TextureId, maxBytes = 64 * 1024 * 1024): TexturePixelSnapshot {
    assertEngineLive(this.raw);
    const textureId = checkId("textureId", id);
    if (!Number.isInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 64 MiB");
    }
    const packet = this.raw.texture_pixel_snapshot(textureId, maxBytes);
    const header = 28;
    if (packet.byteLength < header) throw new Error("invalid texture snapshot header");
    const view = new DataView(packet.buffer, packet.byteOffset, packet.byteLength);
    const width = view.getUint32(0, true);
    const height = view.getUint32(4, true);
    const color = view.getUint32(8, true);
    const u = view.getUint32(12, true);
    const v = view.getUint32(16, true);
    const sampling = view.getUint32(20, true);
    const flag = view.getUint32(24, true);
    const payload = width * height * 4;
    if (width === 0 || height === 0 || !Number.isSafeInteger(payload) ||
        payload > maxBytes || packet.byteLength !== header + payload ||
        color > 1 || u > 2 || v > 2 || sampling > 1 || flag > 1 ||
        (flag !== 0 && sampling !== 0)) {
      throw new Error("invalid texture snapshot packet");
    }
    const wraps = ["repeat", "mirror", "clamp"] as const;
    return {
      width, height, data: packet.slice(header),
      colorSpace: color === 0 ? "srgb" : "linear",
      wrapU: wraps[u], wrapV: wraps[v],
      filter: sampling === 0 ? "linear" : "nearest",
      linearLevelZero: flag === 1,
    };
  }

  /**
   * Copies a nonempty rectangle of original stored decoded level-zero RGBA8
   * pixels, using zero-based top-left coordinates. The explicit 0–64 MiB
   * maxBytes budget bounds only width * height * 4 selected bytes; header
   * and transport memory are additional. Decoded stored mip pyramids are
   * read at level zero; compressed textures are rejected. The result owns
   * tightly packed unpremultiplied RGBA8 bytes and metadata from one native
   * packet. No full-image copy, filtering, color conversion or GPU readback.
   */
  readRegion(
    id: TextureId,
    x: number,
    y: number,
    width: number,
    height: number,
    maxBytes: number,
  ): TexturePixelRegion {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(id) || id < 0 || id > 0xffffffff ||
        !Number.isSafeInteger(x) || x < 0 || x > 0xffffffff ||
        !Number.isSafeInteger(y) || y < 0 || y > 0xffffffff ||
        !Number.isSafeInteger(width) || width <= 0 || width > 0xffffffff ||
        !Number.isSafeInteger(height) || height <= 0 || height > 0xffffffff) {
      throw new RangeError("textureId, x and y must be unsigned 32-bit integers; width and height must be positive unsigned 32-bit integers");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("maxBytes must be a whole number of bytes from 0 to 64 MiB");
    }
    const endX = x + width, endY = y + height;
    const payload = width * height * 4;
    if (endX > 0xffffffff || endY > 0xffffffff ||
        !Number.isSafeInteger(payload) || payload > maxBytes) {
      throw new RangeError("texture region exceeds coordinate or byte budget");
    }

    const rawRegion = this.raw.texture_pixel_region(id, x, y, width, height, maxBytes);
    assertEngineLive(this.raw);
    const header = 44;
    const packet = exactOrdinaryTypedView(rawRegion, "Uint8Array", header + payload);
    if (!packet) throw new Error("invalid texture region result");
    // Decode the little-endian header through primitive indexed access. Neither
    // mutable backing-buffer metadata nor iterator/species methods are used.
    const word = (at: number): number =>
      (packet[at] | (packet[at + 1] << 8) | (packet[at + 2] << 16) | (packet[at + 3] << 24)) >>> 0;
    const textureWidth = word(0), textureHeight = word(4);
    const left = word(8), top = word(12), w = word(16), h = word(20);
    const color = word(24), u = word(28), v = word(32), sampling = word(36), flag = word(40);
    const fullPixels = textureWidth * textureHeight;
    if (textureWidth === 0 || textureHeight === 0 || !Number.isSafeInteger(fullPixels) ||
        fullPixels > 64 * 1024 * 1024 ||
        left !== x || top !== y || w !== width || h !== height ||
        endX > textureWidth || endY > textureHeight ||
        color > 1 || u > 2 || v > 2 || sampling > 1 || flag > 1 ||
        (flag === 1 && sampling !== 0)) {
      throw new Error("invalid texture region packet");
    }

    const data = new TextureRegionArray(payload);
    for (let i = 0; i < payload; i++) data[i] = packet[header + i];
    assertEngineLive(this.raw);
    const wraps = ["repeat", "mirror", "clamp"] as const;
    return {
      textureWidth, textureHeight, x: left, y: top, width: w, height: h, data,
      colorSpace: color === 0 ? "srgb" : "linear", wrapU: wraps[u], wrapV: wraps[v],
      filter: sampling === 0 ? "linear" : "nearest", linearLevelZero: flag === 1,
    };
  }

  /**
   * Returns an owned, constant-size observation of the live stored texture.
   * This includes dimensions, sampler/color interpretation, stored and
   * theoretical mip counts, storage family and a cached decoded alpha proof.
   * No texel copy, decoding, upload, filtering, GPU readback or rendering.
   * Invalid or retired IDs throw; earlier records remain independent.
   */
  getMetadata(id: TextureId): TextureMetadata {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("textureId must be an unsigned 32-bit integer");
    }
    const rawPacket = this.raw.texture_metadata_snapshot(id);
    assertEngineLive(this.raw);
    const packet = localTypedView(rawPacket, "Uint32Array");
    const invalid = () => new Error("invalid texture metadata snapshot packet");
    if (!packet || !arrayBufferBytes(packet.buffer) || packet.length !== 12) {
      throw invalid();
    }
    const width = packet[0], height = packet[1], color = packet[2];
    const u = packet[3], v = packet[4], sampling = packet[5], flag = packet[6];
    const storedMipLevels = packet[7], maxMipLevels = packet[8], storage = packet[9];
    const knownAlpha = packet[10], alpha = packet[11];
    const pixels = width * height;
    if (width === 0 || height === 0 || !Number.isSafeInteger(pixels) ||
        pixels > 64 * 1024 * 1024 ||
        color > 1 || u > 2 || v > 2 || sampling > 1 || flag > 1 ||
        (flag === 1 && sampling !== 0) ||
        maxMipLevels !== 32 - Math.clz32(Math.max(width, height)) ||
        storedMipLevels < 1 || storedMipLevels > maxMipLevels ||
        storage > 3 || knownAlpha > 1 || alpha > 255 ||
        (knownAlpha === 0 && alpha !== 0) ||
        (storage !== 0 && (width % 4 !== 0 || height % 4 !== 0 || knownAlpha !== 0))) {
      throw invalid();
    }
    const wraps = ["repeat", "mirror", "clamp"] as const;
    const formats = ["rgba8", "bc7-rgba", "etc2-rgba8", "astc-4x4-rgba"] as const;
    return {
      width, height, colorSpace: color === 0 ? "srgb" : "linear",
      wrapU: wraps[u], wrapV: wraps[v],
      filter: sampling === 0 ? "linear" : "nearest", linearLevelZero: flag === 1,
      storedMipLevels, maxMipLevels, storageFormat: formats[storage],
      constantAlphaByte: knownAlpha === 1 ? alpha : null,
    };
  }

  /**
   * Returns independent records of the live registered materials referencing
   * this exact texture view, ordered by material ID. Each record lists its
   * authored slots in base-color, normal, metallic-roughness, occlusion,
   * emissive and matcap order. The explicit whole-registry cap (0–65536)
   * includes unbound materials and unrelated materials, not just matches.
   * Throws for invalid/retired IDs, an exceeded cap or an inconsistent
   * registry. No texel copy, node traversal, rendering or mutation.
   */
  materialUses(id: TextureId, maxMaterials: number): readonly TextureMaterialUse[] {
    assertEngineLive(this.raw);
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("textureId must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxMaterials) || maxMaterials < 0 || maxMaterials > 65536) {
      throw new RangeError("maxMaterials must be a whole number from 0 to 65536");
    }
    const rawPacket = this.raw.texture_material_uses(id, maxMaterials);
    assertEngineLive(this.raw);
    const packet = localTypedView(rawPacket, "Uint32Array");
    const invalid = () => new Error("invalid texture material-use snapshot packet");
    if (!packet || !arrayBufferBytes(packet.buffer) ||
        packet.length % 2 !== 0 || packet.length / 2 > maxMaterials) {
      throw invalid();
    }
    const names: readonly TextureMaterialSlot[] = [
      "texture", "normalTexture", "metallicRoughnessTexture", "occlusionTexture",
      "emissiveTexture", "matcapTexture",
    ];
    const rows: TextureMaterialUse[] = [];
    let previous = -1;
    for (let i = 0; i < packet.length; i += 2) {
      const materialId = packet[i], mask = packet[i + 1];
      if (materialId <= previous || mask === 0 || mask > 63) throw invalid();
      const slots: TextureMaterialSlot[] = [];
      for (let bit = 0; bit < names.length; bit++) {
        if ((mask & (1 << bit)) !== 0) slots.push(names[bit]);
      }
      rows.push({ materialId, slots });
      previous = materialId;
    }
    return rows;
  }

  /** Width and height in pixels. */
  size(id: TextureId): [number, number] {
    const [width, height] = this.raw.texture_size(checkId("textureId", id));
    return [width, height];
  }

  /** Frees the memory of an image. Throws while a material still shows it. */
  remove(id: TextureId): void {
    this.raw.remove_texture(checkId("textureId", id));
  }
}

type FieldKind =
  | "number"
  | "flag"
  | "rgb"
  | "rgba"
  | "cutoff"
  | "texture"
  | "uv"
  | "model"
  | "line"
  | "point";

/** How each option is passed. A field that is missing in {@link MaterialOptions} or here does not compile. */
const MATERIAL_FIELDS: Readonly<Record<keyof MaterialOptions, FieldKind>> = {
  baseColor: "rgba",
  metallic: "number",
  roughness: "number",
  emissive: "rgb",
  emissiveStrength: "number",
  unlit: "flag",
  texture: "texture",
  alphaCutoff: "cutoff",
  blend: "flag",
  normalTexture: "texture",
  normalScale: "number",
  metallicRoughnessTexture: "texture",
  occlusionTexture: "texture",
  occlusionStrength: "number",
  emissiveTexture: "texture",
  baseColorUv: "uv",
  normalUv: "uv",
  metallicRoughnessUv: "uv",
  occlusionUv: "uv",
  emissiveUv: "uv",
  clearcoat: "number",
  clearcoatRoughness: "number",
  sheenColor: "rgb",
  sheenRoughness: "number",
  iridescence: "number",
  iridescenceIor: "number",
  iridescenceThickness: "number",
  ior: "number",
  specular: "number",
  specularColor: "rgb",
  anisotropy: "number",
  anisotropyRotation: "number",
  transmission: "number",
  matcapTexture: "texture",
  doubleSided: "flag",
  shadingModel: "model",
  line: "line",
  point: "point",
};

const FIELD_SIZE: Readonly<Record<FieldKind, number>> = {
  number: 1,
  flag: 1,
  rgb: 3,
  rgba: 4,
  cutoff: 1,
  texture: 1,
  uv: 5,
  model: 2,
  line: 5,
  point: 6,
};

const UV_KEYS: Keys<UvTransform> = { offset: true, scale: true, rotation: true };
const LINE_STYLE_KEYS: Keys<LineStyle> = {
  width: true,
  units: true,
  dash: true,
  gap: true,
  dashOffset: true,
};
const POINT_STYLE_KEYS: Keys<PointStyle> = { size: true, units: true, rotation: true, anchor: true };
const SIZE_UNITS: readonly SizeUnit[] = ["pixels", "world"];

function unitNumber(name: string, unit: SizeUnit): number {
  const index = SIZE_UNITS.indexOf(unit);
  if (index < 0) {
    throw new TypeError(`\`${name}\` is ${JSON.stringify(unit)}, use "pixels" or "world"`);
  }
  return index;
}

/** In the order of their numbers in `crates/tria-wasm/src/materials.rs`. */
const MODELS = ["standard", "physical", "unlit", "matcap", "normal", "depth"] as const;

function modelNumbers(model: ShadingModel): [number, number] {
  if (typeof model === "object" && model !== null) {
    checkOptions("shadingModel", model, { toon: true, shader: true });
    if ("toon" in model) return [6, checkNumber("toon", model.toon)];
    if ("shader" in model) return [7, checkId("shader", model.shader)];
  }
  const index = MODELS.indexOf(model as (typeof MODELS)[number]);
  if (index < 0) {
    const names = MODELS.map((name) => `"${name}"`).join(", ");
    throw new TypeError(
      `\`shadingModel\` is ${JSON.stringify(model)}, use ${names}, { toon: steps } or { shader: id }`,
    );
  }
  return [index, 0];
}

/** Numbers of one option, `FIELD_SIZE` of them. */
function fieldNumbers(name: string, kind: FieldKind, value: unknown): ArrayLike<number> {
  switch (kind) {
    case "number":
      return [checkNumber(name, value as number)];
    case "flag":
      if (typeof value !== "boolean") {
        throw new TypeError(`\`${name}\` is ${JSON.stringify(value)}, expected true or false`);
      }
      return [value ? 1 : 0];
    case "rgb":
      return checkTuple(name, value as RgbTuple, 3);
    case "rgba": {
      const color = value as RgbTuple | RgbaTuple;
      if (color?.length !== 3) return checkTuple(name, color, 4);
      checkTuple(name, color, 3);
      return [color[0], color[1], color[2], 1];
    }
    case "cutoff":
      if (value === null) return [NaN];
      if (Number.isNaN(value)) throw new TypeError(`\`${name}\` is NaN, expected a number or null`);
      return [checkNumber(name, value as number)];
    case "texture":
      return [value === null ? -1 : checkId(name, value as TextureId)];
    case "uv": {
      const uv = value as UvTransform;
      checkOptions(name, uv, UV_KEYS);
      const offset = checkTuple(`${name}.offset`, uv.offset ?? [0, 0], 2);
      const scale = checkTuple(`${name}.scale`, uv.scale ?? [1, 1], 2);
      const rotation = checkNumber(`${name}.rotation`, uv.rotation ?? 0);
      return [offset[0], offset[1], scale[0], scale[1], rotation];
    }
    case "model":
      return modelNumbers(value as ShadingModel);
    case "line": {
      if (value === null) return new Array<number>(5).fill(NaN);
      const line = value as LineStyle;
      checkOptions(name, line, LINE_STYLE_KEYS);
      const width = checkNumber(`${name}.width`, line.width ?? 1);
      // NaN in the first raw style field is reserved for explicit null removal.
      if (Number.isNaN(width)) throw new TypeError(`\`${name}.width\` is NaN, expected a number; set \`${name}\` to null to remove the style`);
      return [
        width,
        unitNumber(`${name}.units`, line.units ?? "pixels"),
        checkNumber(`${name}.dash`, line.dash ?? 0),
        checkNumber(`${name}.gap`, line.gap ?? 0),
        checkNumber(`${name}.dashOffset`, line.dashOffset ?? 0),
      ];
    }
    case "point": {
      if (value === null) return new Array<number>(6).fill(NaN);
      const point = value as PointStyle;
      checkOptions(name, point, POINT_STYLE_KEYS);
      const given = point.size ?? 1;
      const both = typeof given === "number" ? [given, given] : given;
      const size = checkTuple(`${name}.size`, both, 2);
      const width = size[0];
      if (Number.isNaN(width)) throw new TypeError(`\`${name}.size[0]\` is NaN, expected a number; set \`${name}\` to null to remove the style`);
      const anchor = checkTuple(`${name}.anchor`, point.anchor ?? [0.5, 0.5], 2);
      return [
        width,
        size[1],
        unitNumber(`${name}.units`, point.units ?? "world"),
        checkNumber(`${name}.rotation`, point.rotation ?? 0),
        anchor[0],
        anchor[1],
      ];
    }
  }
}

function fieldValue(kind: FieldKind, v: Float64Array): unknown {
  switch (kind) {
    case "number":
      return v[0];
    case "flag":
      return v[0] !== 0;
    case "rgb":
      return vec3(v);
    case "rgba":
      return [...v];
    case "cutoff":
      return Number.isNaN(v[0]) ? null : v[0];
    case "texture":
      return v[0] < 0 ? null : v[0];
    case "uv":
      return { offset: [v[0], v[1]], scale: [v[2], v[3]], rotation: v[4] };
    case "model":
      return v[0] === 6 ? { toon: v[1] } : v[0] === 7 ? { shader: v[1] } : MODELS[v[0]];
    case "line":
      if (Number.isNaN(v[0])) return null;
      return { width: v[0], units: SIZE_UNITS[v[1]], dash: v[2], gap: v[3], dashOffset: v[4] };
    case "point":
      if (Number.isNaN(v[0])) return null;
      return {
        size: [v[0], v[1]],
        units: SIZE_UNITS[v[2]],
        rotation: v[3],
        anchor: [v[4], v[5]],
      };
  }
}

type MaterialEntry = [keyof MaterialOptions, unknown];

/** Snapshot declared top-level material fields, including structural accessors. */
function materialEntries(options: MaterialOptions): MaterialEntry[] {
  checkOptions("material", options, MATERIAL_FIELDS);
  // Retain the existing order of own enumerable fields, then admit only
  // declared options present through a nonenumerable or prototype property.
  const own = Object.keys(options).filter(name => Object.hasOwn(MATERIAL_FIELDS, name)) as (keyof MaterialOptions)[];
  const seen = new Set(own);
  const inherited = (Object.keys(MATERIAL_FIELDS) as (keyof MaterialOptions)[])
    .filter(name => !seen.has(name) && name in options);
  return [...own, ...inherited].map(name => [name, options[name]]);
}

/** Materials, `engine.materials`. */
export class Materials {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  private write(id: MaterialId | undefined, entries: readonly MaterialEntry[]): MaterialId {
    const names: string[] = [];
    const values: number[] = [];
    for (const [name, value] of entries) {
      if (value === undefined) continue;
      names.push(name);
      const numbers = fieldNumbers(name, MATERIAL_FIELDS[name], value);
      for (let i = 0; i < numbers.length; i += 1) values.push(numbers[i]);
    }
    const fields = names.join(",");
    const packed = Float64Array.from(values);
    // A declared option or nested value getter can synchronously dispose the owner.
    assertEngineLive(this.raw);
    return this.raw.set_material(id, fields, packed);
  }

  /**
   * Adds a material. What is left out has the default of {@link MaterialOptions}.
   * Declared top-level properties are read once, including class accessors.
   */
  create(options: MaterialOptions = {}): MaterialId {
    assertEngineLive(this.raw);
    const entries = materialEntries(options);
    const snapshot = Object.assign(Object.create(null), Object.fromEntries(entries)) as MaterialOptions;
    const layered = (snapshot.clearcoat ?? 0) > 0 || (snapshot.iridescence ?? 0) > 0;
    if (layered && snapshot.shadingModel === undefined) {
      const index = entries.findIndex(([name]) => name === "shadingModel");
      if (index === -1) entries.push(["shadingModel", "physical"]);
      else entries[index] = ["shadingModel", "physical"];
    }
    return this.write(undefined, entries);
  }

  /**
   * Changes the given options, in every node that shows the material.
   * Declared top-level properties are read once; undefined leaves a setting unchanged.
   */
  update(id: MaterialId, options: MaterialOptions): this {
    assertEngineLive(this.raw);
    this.write(checkId("materialId", id), materialEntries(options));
    return this;
  }

  /**
   * Copies the current material values to a new, independently editable ID.
   * Texture IDs and custom shaders stay shared; this does not rebind any node.
   * A texture stays live while either material uses it, even without a node.
   * Throws for a removed or invalid source or a disposed engine.
   */
  clone(id: MaterialId): MaterialId {
    assertEngineLive(this.raw);
    return this.raw.clone_material(checkId("materialId", id));
  }

  /** All settings as they are now. */
  get(id: MaterialId): MaterialValues {
    const fields = Object.entries(MATERIAL_FIELDS);
    const names = fields.map(([name]) => name).join(",");
    const values = this.raw.material_values(checkId("materialId", id), names);
    let at = 0;
    const entries = fields.map(([name, kind]) => {
      const start = at;
      at += FIELD_SIZE[kind];
      return [name, fieldValue(kind, values.subarray(start, at))];
    });
    return Object.fromEntries(entries) as MaterialValues;
  }

  /** Adds a material that draws with a shader of `engine.shaderGraph`. */
  fromShader(shaderId: number): MaterialId {
    return this.create({ shadingModel: { shader: checkId("shaderId", shaderId) } });
  }

  /** Frees a material. Throws while a node still shows it. Its textures stay. */
  remove(id: MaterialId): void {
    this.raw.remove_material(checkId("materialId", id));
  }
}

const DIRECTIONAL_KEYS: Keys<DirectionalLightOptions> = {
  direction: true,
  color: true,
  intensity: true,
  node: true,
};
const POINT_KEYS: Keys<PointLightOptions> = {
  position: true,
  color: true,
  intensity: true,
  range: true,
  castShadow: true,
  node: true,
};
const SPOT_KEYS: Keys<SpotLightOptions> = {
  ...POINT_KEYS,
  direction: true,
  innerAngle: true,
  outerAngle: true,
};
const RECT_KEYS: Keys<RectLightOptions> = {
  position: true,
  rotation: true,
  color: true,
  intensity: true,
  width: true,
  height: true,
  node: true,
};
const SHADOW_KEYS: Keys<LightShadowOptions> = { near: true, bias: true };
const SUN_SHADOW_KEYS: Keys<SunShadowOptions> = {
  cascades: true,
  resolution: true,
  maxDistance: true,
  lambda: true,
  depthBias: true,
  normalBias: true,
};
const HEMISPHERE_KEYS: Keys<HemisphereLightOptions> = { skyColor: true, groundColor: true, intensity: true };

/** Option names and sizes of each kind of light, in the order of `add_light` in Rust. */
const LIGHT_LAYOUT = {
  directional: [["direction", 3], ["color", 3], ["intensity", 1]],
  point: [["position", 3], ["color", 3], ["intensity", 1], ["range", 1]],
  spot: [
    ["position", 3],
    ["direction", 3],
    ["color", 3],
    ["intensity", 1],
    ["range", 1],
    ["innerAngle", 1],
    ["outerAngle", 1],
  ],
  rect: [["position", 3], ["rotation", 4], ["color", 3], ["intensity", 1], ["width", 1], ["height", 1]],
} as const;
type LightKind = keyof typeof LIGHT_LAYOUT;
type AnyLight = Partial<DirectionalLightOptions & PointLightOptions & SpotLightOptions & RectLightOptions>;

/** Lights, shadows, fog and image based lighting, `engine.lights`. */
export class Lights {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** Numbers of a light, with `base` for what the options leave out. */
  private pack(kind: LightKind, options: AnyLight, base?: ArrayLike<number>): Float32Array {
    const values: number[] = [];
    for (const [name, size] of LIGHT_LAYOUT[kind]) {
      const value = (options as Readonly<Record<string, number | ArrayLike<number> | undefined>>)[name];
      if (value === undefined && base !== undefined) {
        for (let i = 0; i < size; i += 1) values.push(base[values.length]);
      } else if (size === 1) {
        values.push(checkNumber(name, value as number));
      } else {
        const tuple = checkTuple(name, value as ArrayLike<number>, size);
        for (let i = 0; i < size; i += 1) values.push(tuple[i]);
      }
    }
    return Float32Array.from(values);
  }

  private finish(id: LightId, options: AnyLight): void {
    const { castShadow, node } = options;
    // Validate the attachment before changing shadow state. Both operations are
    // synchronous; a subsequent attach cannot fail once the node and light
    // have been checked. The caller can still rollback a rejected light edit.
    const above = node == null ? undefined : checkId("node", node);
    if (above !== undefined) this.raw.node_name(above);
    if (castShadow !== undefined) {
      if (typeof castShadow !== "boolean" && typeof castShadow !== "object") {
        throw new TypeError("`castShadow` must be a boolean or shadow options");
      }
      const shadow = typeof castShadow === "object" ? castShadow : {};
      checkOptions("castShadow", shadow, SHADOW_KEYS);
      const near = checkNumber("shadow.near", shadow.near ?? 0.1);
      const bias = checkNumber("shadow.bias", shadow.bias ?? 0);
      this.raw.set_light_shadow(id, castShadow !== false, near, bias);
    }
    if (node !== undefined) this.raw.attach_light(id, above);
  }

  private add(kind: LightKind, options: AnyLight, base?: ArrayLike<number>): LightId {
    const id = this.raw.add_light(kind, this.pack(kind, options, base));
    try {
      this.finish(id, options);
    } catch (error) {
      this.raw.remove_light(id);
      throw error;
    }
    return id;
  }

  private change(kind: LightKind, id: LightId, options: AnyLight): this {
    const found = this.raw.light_kind(checkId("lightId", id));
    if (found !== kind) throw new TypeError(`light ${id} is a ${found} light, not a ${kind} light`);
    const before = this.raw.light_values(id);
    // Explicit detachment freezes the current world pose, not the last draw.
    // Resolve only omitted pose fields: a fully supplied world pose can even
    // detach a light from a node whose composed transform is invalid.
    const omittedPose = kind === "directional" ? options.direction === undefined
      : kind === "point" ? options.position === undefined
      : kind === "spot" ? options.position === undefined || options.direction === undefined
      : options.position === undefined || options.rotation === undefined;
    const base = options.node === null && omittedPose ? this.raw.light_resolved_values(id) : before;
    this.raw.set_light(id, this.pack(kind, options, base));
    try {
      this.finish(id, options);
    } catch (error) {
      this.raw.set_light(id, before);
      throw error;
    }
    return this;
  }

  /** Sets the sun. `direction` points from the surface towards it and must not be zero. */
  setSun(direction: Vec3Tuple, color: RgbTuple): this {
    checkTuple("sun direction", direction, 3);
    checkTuple("sun color", color, 3);
    this.raw.set_sun(direction[0], direction[1], direction[2], color[0], color[1], color[2]);
    return this;
  }

  /** Turns the sun off. A new engine has one. */
  clearSun(): this {
    this.raw.clear_sun();
    return this;
  }

  /** Turns cascaded shadow maps of the sun on, or off with `false`. */
  setSunShadow(options: SunShadowOptions | boolean = {}): this {
    if (options === false) {
      this.raw.clear_csm();
      return this;
    }
    const chosen = options === true ? {} : options;
    checkOptions("sun shadow", chosen, SUN_SHADOW_KEYS);
    // Reject values that would be truncated or wrapped by wasm-bindgen's u32
    // conversion. Native validation still owns the admitted integer ranges.
    const count = (name: string, value: number): number => {
      if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {
        throw new TypeError(`\`${name}\` must be an integer between 0 and 4294967295`);
      }
      return value;
    };
    this.raw.set_csm(
      count("csm.cascade_count", chosen.cascades ?? 4),
      count("csm.resolution", chosen.resolution ?? 1024),
      chosen.maxDistance ?? 120,
      chosen.lambda ?? 0.65,
      chosen.depthBias ?? 0.0015,
      chosen.normalBias ?? 0.02,
    );
    return this;
  }

  /** Short form of {@link setSunShadow}. */
  enableCsm(cascadeCount = 4, resolution = 1024, maxDistance = 120.0): this {
    return this.setSunShadow({ cascades: cascadeCount, resolution, maxDistance });
  }

  /** Adds a directional light without a shadow. The sun is the one that can cast shadows. */
  addDirectional(options: DirectionalLightOptions): LightId {
    checkOptions("directional light", options, DIRECTIONAL_KEYS);
    checkTuple("direction", options.direction, 3);
    return this.add("directional", options, [0, 1, 0, 1, 1, 1, 1]);
  }

  /** Changes the given options of a directional light. */
  updateDirectional(id: LightId, options: Partial<DirectionalLightOptions>): this {
    checkOptions("directional light", options, DIRECTIONAL_KEYS);
    return this.change("directional", id, options);
  }

  /** Adds a point light. `range` must be greater than 0, the light ends there. */
  addPoint(options: PointLightOptions): LightId {
    checkOptions("point light", options, POINT_KEYS);
    return this.add("point", options);
  }

  /** Changes the given options of a point light. */
  updatePoint(id: LightId, options: Partial<PointLightOptions>): this {
    checkOptions("point light", options, POINT_KEYS);
    return this.change("point", id, options);
  }

  /** Adds a spot light. The angles are half-angles, `0 <= innerAngle <= outerAngle <= PI`. */
  addSpot(options: SpotLightOptions): LightId {
    checkOptions("spot light", options, SPOT_KEYS);
    return this.add("spot", options);
  }

  /** Changes the given options of a spot light. */
  updateSpot(id: LightId, options: Partial<SpotLightOptions>): this {
    checkOptions("spot light", options, SPOT_KEYS);
    return this.change("spot", id, options);
  }

  /** Adds a glowing rectangle. It is not drawn, so add an emissive plane to see it. */
  addRect(options: RectLightOptions): LightId {
    checkOptions("rect light", options, RECT_KEYS);
    checkTuple("position", options.position, 3);
    return this.add("rect", options, [0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1]);
  }

  /** Changes the given options of a rect light. */
  updateRect(id: LightId, options: Partial<RectLightOptions>): this {
    checkOptions("rect light", options, RECT_KEYS);
    return this.change("rect", id, options);
  }

  /**
   * Copied current world-resolved values of one regular light, with no draw.
   * Follows a node's current pose, including the native last-pose fallback for
   * collapsed axes. Does not expose attachment, shadow or special sun settings.
   */
  get(id: LightId): LightValues {
    assertEngineLive(this.raw);
    const light = checkId("lightId", id);
    const kind = this.raw.light_kind(light);
    const v = this.raw.light_resolved_values(light);
    switch (kind) {
      case "directional":
        return { kind, direction: vec3(v), color: vec3(v, 3), intensity: v[6] };
      case "point":
        return { kind, position: vec3(v), color: vec3(v, 3), intensity: v[6], range: v[7] };
      case "spot":
        return { kind, position: vec3(v), direction: vec3(v, 3), color: vec3(v, 6),
          intensity: v[9], range: v[10], innerAngle: v[11], outerAngle: v[12] };
      case "rect":
        return { kind, position: vec3(v), rotation: [v[3], v[4], v[5], v[6]], color: vec3(v, 7),
          intensity: v[10], width: v[11], height: v[12] };
      default:
        throw new Error("unknown light kind: " + kind);
    }
  }

  /**
   * Owned authored attachment and point/spot shadow settings of one regular
   * light, independent of world-pose resolution. Node 0 is a valid attachment,
   * null means free. The shadow holds stored f32 values widened to numbers,
   * before any renderer-specific clamp or bias adjustment. Does not draw.
   */
  getBinding(id: LightId): LightBinding {
    assertEngineLive(this.raw);
    // Do not interpolate or otherwise coerce a hostile nonnumeric ID.
    if (typeof id !== "number" || !Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("lightId must be an unsigned 32-bit integer");
    }
    const rawPacket = this.raw.light_binding(id);
    assertEngineLive(this.raw);
    const invalid = () => new Error("invalid authored light binding packet");
    let packet: Float64Array | null;
    try {
      packet = localTypedView(rawPacket, "Float64Array");
    } catch {
      throw invalid();
    }
    if (!packet || !isOrdinaryArrayBuffer(packet.buffer) || packet.length !== 5) throw invalid();
    const hasNode = packet[0], node = packet[1], hasShadow = packet[2];
    const near = packet[3], bias = packet[4];
    const flag = (value: number) => Object.is(value, 0) || value === 1;
    if (!flag(hasNode) || !flag(hasShadow)) throw invalid();
    if (hasNode === 0 ? !Object.is(node, 0) :
        (!Number.isInteger(node) || node < 0 || node > 0xffffffff || Object.is(node, -0))) {
      throw invalid();
    }
    if (hasShadow === 0 ? (!Object.is(near, 0) || !Object.is(bias, 0)) :
        (!Number.isFinite(near) || near <= 0 || !Object.is(Math.fround(near), near) ||
          !Number.isFinite(bias) || bias < 0 || !Object.is(Math.fround(bias), bias))) {
      throw invalid();
    }
    return {
      node: hasNode === 1 ? node : null,
      shadow: hasShadow === 1 ? { near, bias } : null,
    };
  }

  /** Removes a directional, point, spot or rect light with its shadow. */
  remove(id: LightId): void {
    this.raw.remove_light(checkId("lightId", id));
  }

  /** All directional, point, spot and rect lights, also those of loaded models, but not the sun. */
  ids(): LightId[] {
    return [...this.raw.light_ids()];
  }

  /** Light from sky and ground. It has no effect while image based lighting is on. */
  setHemisphere(options: HemisphereLightOptions): this {
    checkOptions("hemisphere light", options, HEMISPHERE_KEYS);
    const { skyColor: sky, groundColor: ground, intensity = 1 } = options;
    checkTuple("skyColor", sky, 3);
    checkTuple("groundColor", ground, 3);
    this.raw.set_hemisphere(sky[0], sky[1], sky[2], ground[0], ground[1], ground[2], intensity);
    return this;
  }

  /** Turns the light from sky and ground off. */
  clearHemisphere(): this {
    this.raw.clear_hemisphere();
    return this;
  }

  /**
   * Light that reaches everything from everywhere. A new engine has a faint blue one, and black
   * turns it off. It has no effect while image based lighting is on.
   */
  setAmbient(color: RgbTuple): this {
    checkTuple("ambient color", color, 3);
    this.raw.set_ambient(color[0], color[1], color[2]);
    return this;
  }

  /** Fades far things into a color. */
  setFogExp2(color: RgbTuple, density: number): this {
    checkTuple("fog color", color, 3);
    this.raw.set_fog_exp2(color[0], color[1], color[2], density);
    return this;
  }

  /** Turns the fog off. */
  clearFog(): this {
    this.raw.clear_fog();
    return this;
  }

  /** Lights the scene with a neutral studio from all sides, reflections included. */
  enableStudioIbl(intensity = 1.0): this {
    this.raw.enable_studio_ibl(intensity);
    return this;
  }

  /**
   * Lights PBR surfaces with caller-provided Radiance RGBE (.hdr) file bytes or
   * packed equirectangular linear RGB float pixels. Native diffuse and glossy IBL
   * is prepared synchronously and the image is copied; the caller may reuse its
   * buffer afterwards. This is lighting, not a background image or texture ID.
   * The per-map bound is 4 Mi pixels (dimensions up to 4096, encoded size up to
   * 32 MiB). Invalid inputs leave the previous environment intact.
   */
  setHdrEnvironment(source: FileData | HdrEnvironmentPixels, options: HdrEnvironmentOptions = {}): this {
    assertEngineLive(this.raw);
    checkOptions("HDR environment", options, { intensity: true } satisfies Keys<HdrEnvironmentOptions>);
    const { intensity = 1 } = options;
    if (typeof intensity !== "number" || intensity < 0 || !Number.isFinite(Math.fround(intensity))) {
      throw new TypeError("HDR environment intensity must be a finite nonnegative f32 number");
    }
    assertEngineLive(this.raw);
    const bytes = localTypedView(source, "Uint8Array") ?? arrayBufferBytes(source);
    if (bytes) {
      if (bytes.byteLength > 32 * 1024 * 1024) throw new RangeError("HDR environment encoded byte limit exceeded");
      assertEngineLive(this.raw);
      this.raw.set_hdr_environment(bytes, intensity);
    } else {
      if (typeof source !== "object" || source === null || ArrayBuffer.isView(source)) {
        throw new TypeError("HDR environment expects RGBE bytes or HDR RGB pixels");
      }
      const { width, height, data } = source as HdrEnvironmentPixels;
      if (!Number.isInteger(width) || !Number.isInteger(height) || width < 1 || height < 1 ||
          width > 4096 || height > 4096 || width * height > 4 * 1024 * 1024) {
        throw new RangeError("HDR environment requires positive whole dimensions at most 4096 and 4 Mi pixels");
      }
      const rgb = requiredTypedView("HDR environment data", data, "Float32Array");
      if (rgb.length !== width * height * 3) {
        throw new RangeError("HDR environment expects exactly width * height * 3 RGB values");
      }
      assertEngineLive(this.raw);
      this.raw.set_hdr_environment_pixels(width, height, rgb, intensity);
    }
    return this;
  }

  /** Turns image based lighting off. */
  clearIbl(): this {
    this.raw.clear_ibl();
    return this;
  }
}

/** Names of {@link NodeOptions}. */
export const NODE_KEYS: Keys<NodeOptions> = {
  parent: true,
  position: true,
  rotation: true,
  euler: true,
  scale: true,
  visible: true,
};

const NODE_SHADOW_KEYS: Keys<NodeShadowOptions> = { cast: true, receive: true };

const NODE_TRANSFORM_KEYS: Keys<NodeTransform> = { position: true, rotation: true, scale: true };

/** One declared local TRS tuple, materialized before consulting another caller property. */
function snapshotTransformTuple(name: string, value: ArrayLike<number>, length: number): number[] {
  if (typeof value !== "object" || value === null || value.length !== length) {
    throw new TypeError(`\`${name}\` must contain ${length} numbers`);
  }
  const checked: number[] = [];
  for (let i = 0; i < length; i++) checked.push(checkNumber(`${name}[${i}]`, value[i]));
  return checked;
}

function scales(scale: number | Vec3Tuple): ArrayLike<number> {
  return typeof scale === "number" ? [scale, scale, scale] : checkTuple("scale", scale, 3);
}

/** Place of a new node in the form of `add_node` in Rust. */
interface Placement {
  /** Node above it. */
  parent: NodeId | undefined;
  /** Position, rotation and scale. */
  trs: Float32Array;
  /** Whether it is switched on. */
  visible: boolean;
}

/** Checks where a new node goes. */
export function placement(
  raw: RawEngine,
  options: NodeOptions,
): Placement {
  const { parent, position = [0, 0, 0], euler, scale = 1, visible = true } = options;
  if (euler !== undefined && options.rotation !== undefined) {
    throw new TypeError("pass `rotation` or `euler`, not both");
  }
  let rotation: ArrayLike<number> = options.rotation ?? [0, 0, 0, 1];
  if (euler !== undefined) {
    checkTuple("euler", euler, 3);
    rotation = raw.euler_rotation(euler[0], euler[1], euler[2], "XYZ");
  }
  const trs = new Float32Array(10);
  trs.set(checkTuple("position", position, 3));
  trs.set(checkTuple("rotation", rotation, 4), 3);
  trs.set(scales(scale), 7);
  const above = parent === undefined || parent === null ? undefined : checkId("parent", parent);
  return { parent: above, trs, visible };
}

// Batch transport uses captured constructors and primitive validators. In
// particular, a plain-array getter must not substitute a validator or copier.
const TransformBatchIds = Uint32Array;
const TransformBatchValues = Float32Array;
const TransformBatchBuffer = ArrayBuffer;
const transformBatchHasOwn = Object.hasOwn;
const batchIsArray = Array.isArray;
const batchIsInteger = Number.isInteger;
const batchIsSafeInteger = Number.isSafeInteger;
const batchIsFinite = Number.isFinite;
const batchFround = Math.fround;

function packedBatch(
  raw: RawEngine,
  ids: Uint32Array | readonly NodeId[],
  values: Float32Array | readonly number[],
  stride: number,
  name: string,
): [Uint32Array, Float32Array] {
  assertEngineLive(raw);
  const idView = fixedOrdinaryTypedView(ids, "Uint32Array");
  const valueView = fixedOrdinaryTypedView(values, "Float32Array");
  if (!idView && !batchIsArray(ids)) {
    throw new TypeError("`ids` must be an ordinary fixed Uint32Array or a dense array of node ids");
  }
  if (!valueView && !batchIsArray(values)) {
    throw new TypeError(`\`${name}\` must be an ordinary fixed Float32Array or a dense array of numbers`);
  }

  // No caller property reads intervene when both inputs are fixed typed
  // arrays, so the native copy can use their plain local views directly.
  // A mixed input instead takes ownership of the typed partner *before*
  // reading even the ordinary array's length: a getter may alter its bytes
  // or detach its backing buffer while the rest of the request is read.
  let packedIds: Uint32Array | undefined = idView?.view;
  let packedValues: Float32Array | undefined = valueView?.view;
  if (idView && !valueView) {
    packedIds = new TransformBatchIds(idView.length);
    for (let i = 0; i < idView.length; i++) packedIds[i] = idView.view[i];
  } else if (valueView && !idView) {
    packedValues = new TransformBatchValues(valueView.length);
    for (let i = 0; i < valueView.length; i++) packedValues[i] = valueView.view[i];
  }

  const count = idView ? idView.length : ids.length;
  assertEngineLive(raw);
  if (!batchIsSafeInteger(count) || count < 0 || !batchIsSafeInteger(count * stride)) {
    throw new RangeError("ids length must be a nonnegative, representable record count");
  }
  const length = valueView ? valueView.length : values.length;
  assertEngineLive(raw);
  if (!batchIsSafeInteger(length) || length < 0 || length !== count * stride) {
    throw new RangeError(`${name} length must equal ids.length * ${stride}`);
  }

  // Read each own ordinary index once; never iterate, interpolate caller
  // values into errors or coerce them before validating their primitive type.
  if (!packedIds) {
    packedIds = new TransformBatchIds(count);
    for (let i = 0; i < count; i++) {
      const present = transformBatchHasOwn(ids, i);
      assertEngineLive(raw);
      if (!present) throw new TypeError("ids must not contain holes");
      const id = ids[i];
      assertEngineLive(raw);
      if (typeof id !== "number" || !batchIsInteger(id) || id < 0 || id > 0xffffffff) {
        throw new TypeError("ids must contain unsigned 32-bit integers");
      }
      packedIds[i] = id;
    }
  }
  if (!packedValues) {
    packedValues = new TransformBatchValues(length);
    for (let i = 0; i < length; i++) {
      const present = transformBatchHasOwn(values, i);
      assertEngineLive(raw);
      if (!present) throw new TypeError(`${name} must not contain holes`);
      const value = values[i];
      assertEngineLive(raw);
      if (typeof value !== "number") {
        throw new TypeError(`${name} must contain numbers`);
      }
      const narrowed = batchFround(value);
      if (!batchIsFinite(narrowed)) {
        throw new TypeError(`${name} must contain finite Float32 numbers`);
      }
      packedValues[i] = narrowed;
    }
  }
  assertEngineLive(raw);
  return [packedIds, packedValues];
}

/** Snapshot a checked point before crossing the native boundary. */
function convertNodePoint(
  raw: RawEngine, nodeId: NodeId, point: Vec3Tuple, toLocal: boolean,
): [number, number, number] {
  assertEngineLive(raw);
  const id = checkId("nodeId", nodeId);
  if (typeof point !== "object" || point === null || point.length !== 3) {
    throw new TypeError("`point` must contain three finite Float32 numbers");
  }
  const packed = new Float32Array(3);
  // A structural getter can mutate the caller's array or dispose its owner.
  // Read each declared index once, without consulting the iterator.
  for (let i = 0; i < 3; i += 1) {
    const value = point[i];
    if (typeof value !== "number" || !Number.isFinite(value) ||
        !Number.isFinite(Math.fround(value))) {
      throw new TypeError(`\`point[${i}]\` must be a finite Float32 number`);
    }
    packed[i] = value;
  }
  assertEngineLive(raw);
  const result = toLocal ? raw.node_world_to_local(id, packed) : raw.node_local_to_world(id, packed);
  if (result.length !== 3) throw new Error("invalid native point result");
  const x = result[0], y = result[1], z = result[2];
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) {
    throw new Error("invalid native point result");
  }
  return [x, y, z];
}

/** Snapshot a finite nonzero normal and validate the owned native result. */
function convertNodeNormal(
  raw: RawEngine, nodeId: NodeId, normal: Vec3Tuple, toLocal: boolean,
): [number, number, number] {
  assertEngineLive(raw);
  // Reject hostile numeric coercions before crossing the unsigned ABI.
  if (!Number.isInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
    throw new TypeError("`nodeId` must be an integer from 0 to 4294967295");
  }
  if (typeof normal !== "object" || normal === null) {
    throw new TypeError("`normal` must contain three finite Float32 numbers");
  }
  const length = normal.length;
  assertEngineLive(raw);
  if (length !== 3) throw new TypeError("`normal` must contain three finite Float32 numbers");
  const packed = new Float32Array(3);
  for (let i = 0; i < 3; i += 1) {
    const value = normal[i];
    // Structural getters may dispose the engine. Stop immediately before
    // reading another component or invoking any native method.
    assertEngineLive(raw);
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new TypeError("normal components must be finite numbers");
    }
    const narrowed = Math.fround(value);
    if (!Number.isFinite(narrowed) || (value !== 0 && narrowed === 0)) {
      throw new RangeError("normal component is outside Float32 range");
    }
    packed[i] = narrowed;
  }
  if (packed[0] === 0 && packed[1] === 0 && packed[2] === 0) {
    throw new RangeError("normal must be nonzero");
  }
  assertEngineLive(raw);
  const packet = toLocal
    ? raw.node_world_normal_to_local(nodeId, packed) : raw.node_local_normal_to_world(nodeId, packed);
  assertEngineLive(raw);
  const result = localTypedView(packet, "Float32Array");
  if (!result || result.length !== 3 || !arrayBufferBytes(result.buffer) ||
      !result.every(Number.isFinite)) {
    throw new Error("invalid native normal result");
  }
  const x = result[0], y = result[1], z = result[2];
  if (Math.abs(Math.hypot(x, y, z) - 1) > 1e-6) {
    throw new Error("invalid native unit normal result");
  }
  return [x, y, z];
}

// A captured constructor prevents user-replaced globals and species from
// participating in the owned input snapshot.
const DirectionVectorArray = Float32Array;

/** Snapshot a nonzero linear direction and validate the native unit result. */
function convertNodeDirection(
  raw: RawEngine, nodeId: NodeId, direction: Vec3Tuple, toLocal: boolean,
): [number, number, number] {
  assertEngineLive(raw);
  if (!Number.isInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
    throw new TypeError("`nodeId` must be an unsigned 32-bit integer");
  }
  if (typeof direction !== "object" || direction === null) {
    throw new TypeError("direction must contain three finite Float32 numbers");
  }
  const length = direction.length;
  assertEngineLive(raw);
  if (length !== 3) throw new TypeError("direction must contain three finite Float32 numbers");
  const packed = new DirectionVectorArray(3);
  // Structural inputs are snapshotted by indexed reads only. After each
  // caller-controlled read, stop immediately if it disposed the owner.
  for (let i = 0; i < 3; i += 1) {
    const value = direction[i];
    assertEngineLive(raw);
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new TypeError("direction components must be finite numbers");
    }
    const narrowed = Math.fround(value);
    if (!Number.isFinite(narrowed) || (value !== 0 && narrowed === 0)) {
      throw new RangeError("direction component is outside Float32 range");
    }
    packed[i] = narrowed;
  }
  if (packed[0] === 0 && packed[1] === 0 && packed[2] === 0) {
    throw new RangeError("direction must be nonzero");
  }
  assertEngineLive(raw);
  const packet = toLocal
    ? raw.node_world_direction_to_local(nodeId, packed)
    : raw.node_local_direction_to_world(nodeId, packed);
  assertEngineLive(raw);
  // Require the native packet's actual brand, ordinary backing and length,
  // not shadowable metadata. Copy only three indexed numbers into a tuple.
  const result = exactOrdinaryTypedView(packet, "Float32Array", 3);
  if (!result) throw new Error("invalid native direction result");
  const x = result[0], y = result[1], z = result[2];
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z) ||
      Math.abs(Math.hypot(x, y, z) - 1) > 1e-6) {
    throw new Error("invalid native unit direction result");
  }
  assertEngineLive(raw);
  return [x, y, z];
}

/** The node tree, `engine.scene`. */
export class Scene {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  private add(
    name: string,
    geometry: GeometryId | undefined,
    material: MaterialId | undefined,
    options: NodeOptions,
  ): NodeId {
    checkOptions("node", options, NODE_KEYS);
    const { parent, trs, visible } = placement(this.raw, options);
    return this.raw.add_node(name, parent, geometry, material, trs, visible);
  }

  /** Adds an empty node that others can be below, to move, hide or remove them together. */
  addGroup(name: string, options: NodeOptions = {}): NodeId {
    return this.add(name, undefined, undefined, options);
  }

  /** Adds a node that shows a geometry with a material. */
  addMesh(name: string, geometryId: GeometryId, materialId: MaterialId, options: NodeOptions = {}): NodeId {
    return this.add(name, checkId("geometryId", geometryId), checkId("materialId", materialId), options);
  }

  /** Adds a built-in shape with the same local placement options as addMesh. */
  addPrimitive(name: string, kind: PrimitiveKind, materialId: MaterialId, options: NodeOptions): NodeId;

  /** Adds a built-in shape with optional position and scale, about one unit large. */
  addPrimitive(name: string, kind: PrimitiveKind, materialId: MaterialId,
    position?: Vec3Tuple, scale?: number | Vec3Tuple): NodeId;

  addPrimitive(
    name: string,
    kind: PrimitiveKind,
    materialId: MaterialId,
    positionOrOptions: Vec3Tuple | NodeOptions = [0, 0, 0],
    scale?: number | Vec3Tuple,
  ): NodeId {
    const material = checkId("materialId", materialId);
    // Preserve the legacy array-like position path, including JS typed arrays.
    if (typeof positionOrOptions === "object" && positionOrOptions !== null && !("length" in positionOrOptions)) {
      if (scale !== undefined) throw new TypeError("pass scale in NodeOptions, not as a fifth argument");
      checkOptions("node", positionOrOptions, NODE_KEYS);
      const { parent, trs, visible } = placement(this.raw, positionOrOptions);
      return this.raw.add_node(name, parent, this.raw.primitive_geometry(kind), material, trs, visible);
    }
    // Validate legacy placement before interning a previously unseen primitive.
    const { parent, trs, visible } = placement(this.raw, { position: positionOrOptions as Vec3Tuple, scale });
    return this.raw.add_node(name, parent, this.raw.primitive_geometry(kind), material, trs, visible);
  }

  /**
   * Appends an unskinned authored copy below `parent`, or at the top with null.
   * Returns fresh IDs in original depth-first order. Names, local transforms,
   * visibility, ordered mesh parts, shadows and current morph weights are copied.
   * Geometry, material and shader resources are shared; edits to shared resources
   * affect both. No skin, model playback, lights, physics or selection is copied.
   * Invalid IDs, unrepresentable transforms or any skinned part throw without mutation.
   * Removing the copy retires its nodes, not the shared resources.
   */
  duplicateSubtree(source: NodeId, parent: NodeId | null = null): SubtreeCopy {
    assertEngineLive(this.raw);
    const id = checkId("source nodeId", source);
    const above = parent === null ? undefined : checkId("parent", parent);
    const pairs = this.raw.duplicate_unskinned_subtree(id, above);
    const mapping = new Map<NodeId, NodeId>();
    for (let i = 0; i < pairs.length; i += 2) mapping.set(pairs[i], pairs[i + 1]);
    return { root: pairs[1], mapping };
  }

  /**
   * Removes a node with everything below it, its lights and its physics. Geometries and
   * materials stay for other nodes, except those of a loaded model whose root is removed.
   * Returns the number of nodes that are gone.
   */
  remove(nodeId: NodeId): number {
    return this.raw.remove_node(checkId("nodeId", nodeId));
  }

  /** Sets position, rotation and scale within the parent in one call. Omitted rotation and scale reset to the defaults. */
  setTransform(nodeId: NodeId, position: Vec3Tuple, rotation?: QuatTuple, scale?: Vec3Tuple): this;
  /**
   * Restores a complete authored local transform, for example from getTransform()
   * or get(id).transform, without changing the parent, mesh or other node state.
   * Each declared numeric value is copied once, then the native setter validates
   * and commits the whole transform. Invalid input leaves the node unchanged.
   */
  setTransform(nodeId: NodeId, transform: Readonly<NodeTransform>): this;
  setTransform(
    nodeId: NodeId,
    position: Vec3Tuple | Readonly<NodeTransform>,
    rotation: QuatTuple = [0, 0, 0, 1],
    scale: Vec3Tuple = [1, 1, 1],
  ): this {
    const id = checkId("nodeId", nodeId);
    assertEngineLive(this.raw);
    // Preserve the positional array-like route, including cross-realm arrays.
    if (typeof position === "object" && position !== null && !("length" in position)) {
      assertEngineLive(this.raw);
      if (arguments.length !== 2) {
        throw new TypeError("pass a local transform snapshot without positional rotation or scale arguments");
      }
      checkOptions("node transform", position, NODE_TRANSFORM_KEYS);
      // Snapshot each tuple before reading the next declared property: a
      // structural getter can return or modify the same caller-owned array.
      const p = snapshotTransformTuple("position", position.position, 3);
      const q = snapshotTransformTuple("rotation", position.rotation, 4);
      const s = snapshotTransformTuple("scale", position.scale, 3);
      assertEngineLive(this.raw);
      this.raw.set_node_transform(id, p[0], p[1], p[2], q[0], q[1], q[2], q[3], s[0], s[1], s[2]);
      return this;
    }
    const p = checkTuple("position", position as Vec3Tuple, 3);
    const q = checkTuple("rotation", rotation, 4);
    const s = checkTuple("scale", scale, 3);
    this.raw.set_node_transform(id,
      checkNumber("position[0]", p[0]), checkNumber("position[1]", p[1]), checkNumber("position[2]", p[2]),
      checkNumber("rotation[0]", q[0]), checkNumber("rotation[1]", q[1]), checkNumber("rotation[2]", q[2]), checkNumber("rotation[3]", q[3]),
      checkNumber("scale[0]", s[0]), checkNumber("scale[1]", s[1]), checkNumber("scale[2]", s[2]));
    return this;
  }

  /** Position, rotation and scale within the parent. */
  getTransform(nodeId: NodeId): NodeTransform {
    const v = this.raw.node_values(checkId("nodeId", nodeId));
    return { position: vec3(v), rotation: [v[3], v[4], v[5], v[6]], scale: vec3(v, 7) };
  }

  /**
   * A copied snapshot of a node, without drawing or changing the scene.
   * visibleInHierarchy tests only the node's and ancestors' switches.
   * Like worldMatrix(), an invalid current world transform can throw.
   */
  get(nodeId: NodeId): NodeValues {
    assertEngineLive(this.raw);
    const id = checkId("nodeId", nodeId);
    const parent = this.getParent(id);
    const visible = this.isVisible(id);
    let visibleInHierarchy = visible;
    for (let ancestor = parent; visibleInHierarchy && ancestor !== null; ancestor = this.getParent(ancestor)) {
      visibleInHierarchy = this.isVisible(ancestor);
    }
    return {
      id, name: this.getName(id), parent, children: this.children(id),
      transform: this.getTransform(id), worldMatrix: this.worldMatrix(id),
      visible, visibleInHierarchy, shadows: this.getShadows(id),
      geometries: this.getGeometries(id), materials: this.getMaterials(id),
    };
  }

  /** Moves a node within its parent. */
  setPosition(nodeId: NodeId, x: number, y: number, z: number): this {
    this.raw.set_node_position(checkId("nodeId", nodeId),
      checkNumber("x", x), checkNumber("y", y), checkNumber("z", z));
    return this;
  }

  /** Turns a node within its parent, by a quaternion. */
  setRotation(nodeId: NodeId, x: number, y: number, z: number, w: number): this {
    this.raw.set_node_rotation(checkId("nodeId", nodeId),
      checkNumber("x", x), checkNumber("y", y), checkNumber("z", z), checkNumber("w", w));
    return this;
  }

  /** Turns a node within its parent, by three angles in radians. */
  setEuler(nodeId: NodeId, x: number, y: number, z: number, order: EulerOrder = "XYZ"): this {
    const id = checkId("nodeId", nodeId);
    const q = this.raw.euler_rotation(checkNumber("x", x), checkNumber("y", y), checkNumber("z", z), order);
    this.raw.set_node_rotation(id, q[0], q[1], q[2], q[3]);
    return this;
  }

  /** Resizes a node within its parent, evenly with one number. */
  setScale(nodeId: NodeId, x: number, y = x, z = x): this {
    this.raw.set_node_scale(checkId("nodeId", nodeId),
      checkNumber("x", x), checkNumber("y", y), checkNumber("z", z));
    return this;
  }

  /** Column-major matrix from the node to the world. */
  worldMatrix(nodeId: NodeId): Mat4 {
    return this.raw.node_world(checkId("nodeId", nodeId));
  }

  /** Position of the node in the world. */
  worldPosition(nodeId: NodeId): [number, number, number] {
    return vec3(this.worldMatrix(nodeId), 12);
  }

  /**
   * Sets a desired authored column-major world matrix while keeping the
   * same parent. Accepts exactly sixteen finite float32-representable values,
   * including affine bottom row [0, 0, 0, 1], in a genuine ordinary-backed
   * Float32Array or an array with every element present. The explicit
   * maxVisited (1..16384) counts current ancestors, the selected node and all
   * descendants, including hidden nodes, but not unrelated siblings/roots.
   * Copies input before one raw call. Rejects singular parents, unrepresentable
   * local TRS and invalid current or staged affected authored worlds without
   * mutation. Reconstruction uses represented f32 tolerance 2e-5 (magnitude
   * floor 1) per basis column and translation component. A bit-identical
   * current world is a checked no-op. Does not render, reparent, change
   * descendant local transforms or evaluate animation, physics or skin pose.
   */
  setWorldMatrix(nodeId: NodeId, matrix: Float32Array | readonly number[], maxVisited: number): this {
    assertEngineLive(this.raw);
    if (!Number.isInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
      throw new TypeError("`nodeId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxVisited) || maxVisited < 1 || maxVisited > 16384) {
      throw new TypeError("world matrix edit limit must be an integer from 1 to 16384");
    }
    const typed = localTypedView(matrix, "Float32Array");
    if (typed && !isOrdinaryArrayBuffer(typed.buffer)) {
      throw new TypeError("world matrix must have ordinary ArrayBuffer storage");
    }
    const source = typed ?? (Array.isArray(matrix) ? matrix : null);
    if (source === null) throw new TypeError("world matrix must be an array or Float32Array");
    const count = source.length;
    assertEngineLive(this.raw);
    if (count !== 16) throw new RangeError("world matrix must have 16 column-major numbers");
    const snapshot = new Float32Array(16);
    for (let i = 0; i < 16; i++) {
      if (!typed) {
        const own = Object.hasOwn(source, i);
        assertEngineLive(this.raw);
        if (!own) throw new TypeError("world matrix must not contain holes");
      }
      const value = source[i];
      assertEngineLive(this.raw);
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw new TypeError("world matrix must contain finite numbers");
      }
      if (i % 4 === 3 && value !== (i === 15 ? 1 : 0)) {
        throw new RangeError("world matrix must have affine bottom row [0, 0, 0, 1]");
      }
      const rounded = Math.fround(value);
      if (!Number.isFinite(rounded) || (value !== 0 && rounded === 0)) {
        throw new RangeError("world matrix element is outside float32 range");
      }
      snapshot[i] = rounded;
    }
    assertEngineLive(this.raw);
    this.raw.set_node_world_matrix(nodeId, snapshot, maxVisited);
    assertEngineLive(this.raw);
    return this;
  }

  /**
   * Converts a node-local point through its current authored hierarchy.
   * Returns an owned position, without changing the input, scene or frame.
   * A finite forward transform may collapse an axis.
   */
  localToWorld(nodeId: NodeId, point: Vec3Tuple): [number, number, number] {
    return convertNodePoint(this.raw, nodeId, point, false);
  }

  /**
   * Converts a world point into current node-local coordinates.
   * Throws for numerically singular or unrepresentable inverses, invalid
   * points or nonfinite results. Returns an owned position without rendering.
   */
  worldToLocal(nodeId: NodeId, point: Vec3Tuple): [number, number, number] {
    return convertNodePoint(this.raw, nodeId, point, true);
  }

  /**
   * Converts an authored local normal through the inverse-transpose of the
   * current world linear basis. Returns an owned unit tuple, including
   * nonuniform scale, shear and reflection; ignores translation.
   * Throws for zero/nonfinite input, invalid nodes or a singular or
   * unrepresentable linear inverse. No scene, pose or rendering changes.
   */
  localNormalToWorld(nodeId: NodeId, normal: Vec3Tuple): [number, number, number] {
    return convertNodeNormal(this.raw, nodeId, normal, false);
  }

  /**
   * Converts a world normal to the current authored node-local space with
   * the transposed world linear basis, using the same inverse admission.
   * Returns an owned unit tuple; this is not a point or posed normal query.
   */
  worldNormalToLocal(nodeId: NodeId, normal: Vec3Tuple): [number, number, number] {
    return convertNodeNormal(this.raw, nodeId, normal, true);
  }

  /**
   * Converts a local direction through the current authored world linear
   * basis, ignoring translation. Returns an owned unit tuple, not a point or
   * an inverse-transpose normal. A singular forward basis is allowed when
   * the selected direction does not collapse to zero. No scene or pose edit.
   */
  localDirectionToWorld(nodeId: NodeId, direction: Vec3Tuple): [number, number, number] {
    return convertNodeDirection(this.raw, nodeId, direction, false);
  }

  /**
   * Converts a world direction through the inverse current authored linear
   * basis, ignoring translation. Returns an owned unit tuple. Rejects invalid
   * nodes, zero/nonfinite directions and singular or unrepresentable linear
   * inverses. Does not render or evaluate a posed mesh.
   */
  worldDirectionToLocal(nodeId: NodeId, direction: Vec3Tuple): [number, number, number] {
    return convertNodeDirection(this.raw, nodeId, direction, true);
  }

  /**
   * World box around a node with everything below it, or around the whole scene. Hidden nodes
   * count. The box of a skinned mesh may be larger than its pose. `null` if there is no mesh.
   */
  worldBounds(nodeId?: NodeId): Bounds | null {
    const v = this.raw.world_bounds(nodeId === undefined ? undefined : checkId("nodeId", nodeId));
    return v.length === 0 ? null : toBounds(v);
  }

  /** Name of a node. */
  getName(nodeId: NodeId): string {
    return this.raw.node_name(checkId("nodeId", nodeId));
  }

  /** Renames a node. Names need not be unique. */
  setName(nodeId: NodeId, name: string): this {
    this.raw.set_node_name(checkId("nodeId", nodeId), name);
    return this;
  }

  /** First node with this name in the order of the tree, in the scene or at and below `under`. */
  find(name: string, under?: NodeId): NodeId | undefined {
    return this.findAll(name, under)[0];
  }

  /** All nodes with this name in the order of the tree. */
  findAll(name: string, under?: NodeId): NodeId[] {
    return [...this.raw.find_nodes(name, under === undefined ? undefined : checkId("under", under))];
  }

  /** All nodes, or those at and below `under`, each before its children. */
  ids(under?: NodeId): NodeId[] {
    return [...this.raw.find_nodes(undefined, under === undefined ? undefined : checkId("under", under))];
  }

  /** Whether the node is switched on, independently of its draw-layer masks. */
  isVisible(nodeId: NodeId): boolean {
    return this.raw.node_visible(checkId("nodeId", nodeId));
  }

  /**
   * Owned authored visibility rows in scene tree order, including hidden
   * descendants, off-camera nodes and masked attachments. With an optional
   * subtree root, effective visibility still includes its outside ancestors.
   * The explicit 1..16384 limit counts all selected nodes and those ancestors;
   * exceeding it or an invalid/stale ID throws without a partial snapshot.
   * No transforms, pose, materials, camera, draw layers or rendering are evaluated.
   */
  visibilitySnapshot(maxVisited: number, under?: NodeId): NodeVisibility[] {
    assertEngineLive(this.raw);
    if (!Number.isInteger(maxVisited) || maxVisited < 1 || maxVisited > 16384) {
      throw new TypeError("visibility snapshot limit must be an integer from 1 to 16384");
    }
    if (under !== undefined &&
        (!Number.isInteger(under) || under < 0 || under > 0xffffffff)) {
      throw new TypeError("`under` must be an unsigned 32-bit integer");
    }
    const rawPacket = this.raw.node_visibility_snapshot(maxVisited, under);
    assertEngineLive(this.raw);
    const packet = localTypedView(rawPacket, "Uint32Array");
    const invalid = () => new Error("invalid authored visibility snapshot packet");
    if (!packet || !arrayBufferBytes(packet.buffer) || packet.length % 5 !== 0 ||
        packet.length / 5 > maxVisited ||
        (under !== undefined && (packet.length === 0 || packet[0] !== under))) {
      throw invalid();
    }
    const result: NodeVisibility[] = [];
    const seen = new Set<NodeId>();
    const ancestors: NodeVisibility[] = [];
    let outsideParent: NodeId | undefined;
    for (let i = 0; i < packet.length; i += 5) {
      const id = packet[i], hasParent = packet[i + 1], parentWord = packet[i + 2];
      const local = packet[i + 3], effective = packet[i + 4];
      if (hasParent > 1 || local > 1 || effective > 1 ||
          (hasParent === 0 && parentWord !== 0) ||
          (hasParent === 1 && parentWord === id) ||
          effective > local || seen.has(id) || id === outsideParent) throw invalid();
      const parent = hasParent === 1 ? parentWord : null;
      const visible = local === 1, visibleInHierarchy = effective === 1;
      if (i === 0) {
        if (parent === null) {
          if (visibleInHierarchy !== visible) throw invalid();
        } else {
          if (under === undefined || packet.length / 5 + 1 > maxVisited) throw invalid();
          // The selected root's immediate parent is outside the returned
          // subtree. Its full ancestry is counted and validated by native.
          outsideParent = parent;
        }
      } else if (parent === null) {
        if (under !== undefined || visibleInHierarchy !== visible) throw invalid();
        ancestors.length = 0;
      } else {
        // The parent must still be on the current preorder branch. A
        // previously closed sibling or later node cannot be its parent.
        while (ancestors.length && ancestors[ancestors.length - 1].id !== parent) {
          ancestors.pop();
        }
        const ancestor = ancestors[ancestors.length - 1];
        if (!ancestor || visibleInHierarchy !== (ancestor.visibleInHierarchy && visible)) {
          throw invalid();
        }
      }
      const row: NodeVisibility = { id, parent, visible, visibleInHierarchy };
      seen.add(id);
      ancestors.push(row);
      result.push(row);
    }
    return result;
  }

  /**
   * Returns an owned authored hierarchy in root/child preorder, including
   * hidden descendants, from one bounded raw snapshot. With a selected root,
   * its actual parent is retained and its outside ancestors count toward the
   * visit bound, but are not returned. Includes copied local TRS, column-major
   * forward world matrices, exact names and authored visibility. Visit bound
   * 1..16384, byte bound 16..16777216 (including the packet header). No pose,
   * scene edit or render occurs. Throws on invalid/stale IDs, exhausted limits,
   * invalid authored worlds or malformed packets, without partial rows.
   */
  hierarchySnapshot(maxVisited: number, maxBytes: number, under?: NodeId): readonly NodeHierarchyRow[] {
    assertEngineLive(this.raw);
    if (!Number.isInteger(maxVisited) || maxVisited < 1 || maxVisited > 16384) {
      throw new TypeError("hierarchy snapshot limit must be an integer from 1 to 16384");
    }
    if (!Number.isInteger(maxBytes) || maxBytes < 16 || maxBytes > 16777216) {
      throw new TypeError("hierarchy snapshot byte limit must be an integer from 16 to 16777216");
    }
    if (under !== undefined &&
        (!Number.isInteger(under) || under < 0 || under > 0xffffffff)) {
      throw new TypeError("`under` must be an unsigned 32-bit integer");
    }
    const rawPacket = this.raw.node_hierarchy_snapshot(maxVisited, maxBytes, under);
    assertEngineLive(this.raw);
    const invalid = () => new Error("invalid authored hierarchy snapshot packet");
    let packet: Uint8Array | null;
    try {
      packet = localTypedView(rawPacket, "Uint8Array");
    } catch {
      throw invalid();
    }
    if (!packet || !isOrdinaryArrayBuffer(packet.buffer) ||
        packet.length < 16 || packet.length > maxBytes) throw invalid();
    const view = new DataView(packet.buffer, packet.byteOffset, packet.byteLength);
    if (view.getUint32(0, true) !== 0x31534854) throw invalid(); // THS1
    const count = view.getUint32(4, true);
    const nameBytes = view.getUint32(8, true);
    const visited = view.getUint32(12, true);
    const table = 16 + 124 * count;
    if (count > maxVisited || visited < count || visited > maxVisited ||
        table + nameBytes !== packet.length ||
        (under === undefined ? visited !== count : count === 0)) throw invalid();

    type MutableRow = NodeHierarchyRow & { children: NodeId[] };
    const result: MutableRow[] = [];
    const ancestors: MutableRow[] = [];
    const seen = new Set<NodeId>();
    const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
    let outsideParent: NodeId | undefined;
    let nameOffset = 0;
    // A returned internal edge must agree with the authored translation.
    // Compose exactly the represented f32 products and left-associated sums
    // of Mat4::mul_mat4's translation column. Its ordinary finite values
    // remain unchanged; only failed components may use the native certified
    // widened four-term sum. An outside parent's world is not in this packet.
    const translation = (parentWorld: Mat4, position: Vec3Tuple, axis: number): number | undefined => {
      const a = parentWorld[axis] * position[0];
      const b = parentWorld[axis + 4] * position[1];
      const c = parentWorld[axis + 8] * position[2];
      const d = parentWorld[axis + 12];
      const f32 = Math.fround;
      const ordinary = f32(f32(f32(f32(a) + f32(b)) + f32(c)) + f32(d));
      if (Number.isFinite(ordinary)) return ordinary;
      const twoSum = (x: number, y: number): [number, number] => {
        const sum = x + y;
        const yVirtual = sum - x;
        return [sum, (x - (sum - yVirtual)) + (y - yVirtual)];
      };
      let high = 0, low = 0;
      for (const term of [a, b, c, d]) {
        const [sum, error] = twoSum(high, term);
        const [residual, secondary] = twoSum(low, error);
        if (secondary !== 0) return undefined;
        high = sum;
        low = residual;
      }
      const [sum, remainder] = twoSum(high, low);
      const narrowed = f32(sum);
      return remainder === 0 && Number.isFinite(sum) && Number.isFinite(narrowed)
        ? narrowed : undefined;
    };
    for (let i = 0; i < count; i++) {
      const o = 16 + 124 * i;
      const id = view.getUint32(o, true);
      const parentWord = view.getUint32(o + 4, true);
      const flags = view.getUint32(o + 8, true);
      const offset = view.getUint32(o + 12, true);
      const length = view.getUint32(o + 16, true);
      const parent = (flags & 1) !== 0 ? parentWord : null;
      const visible = (flags & 2) !== 0, visibleInHierarchy = (flags & 4) !== 0;
      if (flags > 7 || (parent === null && parentWord !== 0) ||
          parent === id || (visibleInHierarchy && !visible) || seen.has(id) ||
          id === outsideParent || offset !== nameOffset || length > nameBytes - nameOffset) {
        throw invalid();
      }
      let parentRow: MutableRow | undefined;
      if (i === 0) {
        if (under !== undefined && id !== under) throw invalid();
        if (parent === null) {
          if (visited !== count || visibleInHierarchy !== visible) throw invalid();
        } else {
          if (under === undefined || visited <= count) throw invalid();
          outsideParent = parent;
        }
      } else if (parent === null) {
        if (under !== undefined || visibleInHierarchy !== visible) throw invalid();
        ancestors.length = 0;
      } else {
        while (ancestors.length && ancestors[ancestors.length - 1].id !== parent) {
          ancestors.pop();
        }
        parentRow = ancestors[ancestors.length - 1];
        if (!parentRow || visibleInHierarchy !== (parentRow.visibleInHierarchy && visible)) {
          throw invalid();
        }
      }

      const f = (j: number) => view.getFloat32(o + 20 + 4 * j, true);
      const worldMatrix = new Float32Array(16);
      for (let j = 0; j < 16; j++) worldMatrix[j] = f(10 + j);
      const transform: NodeTransform = {
        position: [f(0), f(1), f(2)],
        rotation: [f(3), f(4), f(5), f(6)],
        scale: [f(7), f(8), f(9)],
      };
      if (!transform.position.every(Number.isFinite) ||
          !transform.rotation.every(Number.isFinite) ||
          !transform.scale.every(Number.isFinite) ||
          transform.rotation.every(v => v === 0) ||
          !worldMatrix.every(Number.isFinite) ||
          worldMatrix[3] !== 0 || worldMatrix[7] !== 0 ||
          worldMatrix[11] !== 0 || worldMatrix[15] !== 1) throw invalid();
      if (parent === null || parentRow !== undefined) {
        for (let axis = 0; axis < 3; axis++) {
          const expected = parent === null
            ? transform.position[axis]
            : translation(parentRow!.worldMatrix, transform.position, axis);
          // Numeric equality accepts either zero sign without rewriting the
          // represented packet bits in the returned local or world matrix.
          if (expected === undefined || worldMatrix[12 + axis] !== expected) throw invalid();
        }
      }
      let name: string;
      try {
        name = decoder.decode(packet.subarray(table + offset, table + offset + length));
      } catch {
        throw invalid();
      }
      nameOffset += length;
      const row: MutableRow = { id, parent, children: [], name, transform, worldMatrix, visible, visibleInHierarchy };
      if (parentRow) parentRow.children.push(id);
      seen.add(id);
      ancestors.push(row);
      result.push(row);
    }
    if (nameOffset !== nameBytes) throw invalid();
    return result;
  }

  /** Shows or hides a node with everything below it. */
  setVisible(nodeId: NodeId, visible: boolean): this {
    this.raw.set_node_visible(checkId("nodeId", nodeId), visible);
    return this;
  }

  /**
   * Sets every current draw attachment on a mesh node to this unsigned 32-bit mask.
   * Does not change authored visibility, descendants or any resources. A group
   * without attachments, stale ID or malformed mask throws without changing them.
   */
  setDrawLayerMask(nodeId: NodeId, mask: number): this {
    assertEngineLive(this.raw);
    this.raw.set_node_draw_layer_mask(checkId("nodeId", nodeId), checkDrawLayerMask(mask));
    return this;
  }

  /**
   * Sets one draw attachment at its zero-based getDrawLayerMasks() index.
   * Keeps other parts, geometry, material, skin/morph bindings, descendants
   * and authored visibility unchanged. Zero excludes this attachment only.
   * A same-mask write is a no-op. Invalid inputs, stale IDs or stale attachment
   * resources throw without changing the node.
   */
  setDrawLayerMaskAt(nodeId: NodeId, partIndex: number, mask: number): this {
    assertEngineLive(this.raw);
    if (!Number.isInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
      throw new TypeError("`nodeId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(partIndex) || partIndex < 0 || partIndex > 0xffffffff) {
      throw new TypeError("`partIndex` must be an integer from 0 to 4294967295");
    }
    this.raw.set_node_draw_layer_mask_at(nodeId, partIndex, checkDrawLayerMask(mask));
    return this;
  }

  /**
   * Owned draw-layer masks in the same attachment order as getMaterials() and
   * getGeometries(). A live group has no masks. Material replacement preserves
   * them; setMesh() creates a single attachment on all layers.
   */
  getDrawLayerMasks(nodeId: NodeId): number[] {
    assertEngineLive(this.raw);
    return [...this.raw.node_draw_layer_masks(checkId("nodeId", nodeId))];
  }

  /**
   * Sets the stage-wide active unsigned 32-bit draw-layer mask. Attachments
   * participate when their mask intersects this one and their node is visible.
   * Defaults to all bits active (0xffffffff); zero hides all draw attachments,
   * not lights, particles or splats. Not a camera-specific layer setting.
   */
  setActiveDrawLayerMask(mask: number): this {
    assertEngineLive(this.raw);
    this.raw.set_active_draw_layer_mask(checkDrawLayerMask(mask));
    return this;
  }

  /** Current stage-wide active draw-layer mask, as an unsigned number. */
  getActiveDrawLayerMask(): number {
    assertEngineLive(this.raw);
    return this.raw.active_draw_layer_mask();
  }

  /**
   * Selects a node with everything below it, or takes it out of the selection. Selected nodes
   * get the outline of {@link PostProcessOptions}. Scene files do not hold the selection.
   */
  setSelected(nodeId: NodeId, selected: boolean): this {
    this.raw.set_node_selected(checkId("nodeId", nodeId), selected);
    return this;
  }

  /**
   * Whether a node and everything below it now casts and receives shadows. What is left out
   * stays, and nodes that are added later do both.
   */
  setShadows(nodeId: NodeId, options: NodeShadowOptions): this {
    checkOptions("node shadow", options, NODE_SHADOW_KEYS);
    for (const [name, value] of Object.entries(options)) {
      if (value !== undefined && typeof value !== "boolean") {
        throw new TypeError(`\`${name}\` is ${JSON.stringify(value)}, expected true or false`);
      }
    }
    this.raw.set_node_shadows(checkId("nodeId", nodeId), options.cast, options.receive);
    return this;
  }

  /** Whether the mesh of a node casts and receives shadows. */
  getShadows(nodeId: NodeId): Required<NodeShadowOptions> {
    const id = checkId("nodeId", nodeId);
    return { cast: this.raw.node_casts_shadow(id), receive: this.raw.node_receives_shadow(id) };
  }

  /** The node above, or `null` at the top. */
  getParent(nodeId: NodeId): NodeId | null {
    return this.raw.node_parent(checkId("nodeId", nodeId)) ?? null;
  }

  /**
   * Moves a node below another one, or to the top with `null`. It keeps its local transform,
   * or its place in the world with `keepWorld`.
   */
  setParent(nodeId: NodeId, parent: NodeId | null, keepWorld = false): this {
    const above = parent === null ? undefined : checkId("parent", parent);
    this.raw.set_node_parent(checkId("nodeId", nodeId), above, keepWorld);
    return this;
  }

  /**
   * Moves disjoint selected subtrees beneath one existing parent (or to roots
   * with null), preserving their current world transforms within the native
   * represented-matrix tolerance. Changed roots append in selection order;
   * same-parent selections and empty selections are no-ops.
   * Rejects duplicate, nested, stale, cyclic or unrepresentable moves atomically.
   * Node identities, descendant locals and resources are retained. External
   * animation keys, skins and physics state are not automatically adapted.
   */
  reparentManyPreservingWorld(ids: Uint32Array | readonly NodeId[], parent: NodeId | null): this {
    assertEngineLive(this.raw);
    const view = localTypedView(ids, "Uint32Array");
    if (!view && !Array.isArray(ids)) {
      throw new TypeError("`ids` must be a Uint32Array or an array of node ids");
    }
    let packed: Uint32Array;
    if (view) packed = view;
    else {
      const count = ids.length;
      if (!Number.isInteger(count) || count < 0 || count > 0xffffffff) {
        throw new TypeError("`ids` length must be an unsigned integer");
      }
      packed = new Uint32Array(count);
      for (let i = 0; i < count; i++) packed[i] = checkId(`ids[${i}]`, ids[i]);
    }
    const destination = parent === null ? undefined : checkId("parent", parent);
    // An array accessor can dispose the owner while materializing the IDs.
    assertEngineLive(this.raw);
    if (packed.length !== 0) this.raw.reparent_many_preserving_world(packed, destination);
    return this;
  }

  /** Nodes directly below, or at the top of the scene. */
  children(nodeId?: NodeId): NodeId[] {
    return [...this.raw.node_children(nodeId === undefined ? undefined : checkId("nodeId", nodeId))];
  }

  /** Materials of a node, one for each part of its mesh. Empty for a group. */
  getMaterials(nodeId: NodeId): MaterialId[] {
    return [...this.raw.node_materials(checkId("nodeId", nodeId))];
  }

  /** Gives every part of a mesh node another material. */
  setMaterial(nodeId: NodeId, materialId: MaterialId): this {
    this.raw.set_node_material(checkId("nodeId", nodeId), checkId("materialId", materialId));
    return this;
  }

  /**
   * Replaces one material at the zero-based index returned by getMaterials() and
   * getGeometries(). Other parts, geometry, skin/morph animation and render layers
   * stay. No material or texture is freed; release unused resources separately.
   * Throws without changing the node for an invalid index, ID or incompatible
   * complementary-UV material.
   */
  setMaterialAt(nodeId: NodeId, partIndex: number, materialId: MaterialId): this {
    assertEngineLive(this.raw);
    const node = checkId("nodeId", nodeId), material = checkId("materialId", materialId);
    if (!Number.isInteger(partIndex) || partIndex < 0 || partIndex > 0xffffffff) {
      throw new TypeError("`partIndex` must be an integer from 0 to 4294967295");
    }
    this.raw.set_node_material_at(node, partIndex, material);
    return this;
  }

  /** Geometries of a node, one for each part. Empty for a group. */
  getGeometries(nodeId: NodeId): GeometryId[] {
    return [...this.raw.node_geometries(checkId("nodeId", nodeId))];
  }

  /**
   * Owned, aligned authored geometry/material/mask rows in the original part
   * order of one live node, including hidden or inactive attachments.
   * Explicit limits count 1..4096 parts and 1..65536 live registered geometries
   * plus materials; an empty group needs no resource scan. Invalid/stale IDs,
   * missing or ambiguous registrations and exceeded limits throw without a
   * partial snapshot. Does not evaluate transforms, pose or rendering.
   */
  partBindings(nodeId: NodeId, maxParts: number, maxResources: number): NodePartBinding[] {
    assertEngineLive(this.raw);
    if (!Number.isInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
      throw new TypeError("`nodeId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxParts) || maxParts < 1 || maxParts > 4096) {
      throw new TypeError("part snapshot limit must be an integer from 1 to 4096");
    }
    if (!Number.isInteger(maxResources) || maxResources < 1 || maxResources > 65536) {
      throw new TypeError("resource snapshot limit must be an integer from 1 to 65536");
    }
    const rawPacket = this.raw.node_part_bindings_snapshot(nodeId, maxParts, maxResources);
    assertEngineLive(this.raw);
    const packet = localTypedView(rawPacket, "Uint32Array");
    const invalid = () => new Error("invalid authored part binding snapshot packet");
    if (!packet || !arrayBufferBytes(packet.buffer) || packet.length % 4 !== 0 ||
        packet.length / 4 > maxParts) {
      throw invalid();
    }
    const result: NodePartBinding[] = [];
    const geometries = new Set<GeometryId>();
    const materials = new Set<MaterialId>();
    for (let i = 0; i < packet.length; i += 4) {
      const partIndex = packet[i], geometryId = packet[i + 1], materialId = packet[i + 2];
      if (partIndex !== i / 4) throw invalid();
      geometries.add(geometryId);
      materials.add(materialId);
      // Native checks the full live registry budget. The returned distinct
      // IDs are a lower bound, which can be checked without querying it again.
      if (geometries.size + materials.size > maxResources) throw invalid();
      result.push({ partIndex, geometryId, materialId, layerMask: packet[i + 3] });
    }
    return result;
  }

  /**
   * Returns independent authored attachment rows for the exact registered
   * geometry or material, ordered by node ID and original part index.
   * Explicit limits of 0..65536 count all live registered nodes and their
   * authored parts, not just matches. Includes hidden/inactive and zero-mask
   * attachments, even on deforming geometry. Invalid/stale IDs, inconsistent
   * registrations or exceeded limits throw without a partial snapshot.
   * No visibility, pose, rendering, or mutation; resource clones are distinct.
   */
  resourceUses(kind: "geometry" | "material", id: GeometryId | MaterialId,
               maxNodes: number, maxParts: number): readonly NodeResourceUse[] {
    assertEngineLive(this.raw);
    let kindCode: number;
    switch (kind) {
      case "geometry": kindCode = 0; break;
      case "material": kindCode = 1; break;
      default: throw new TypeError('resource use kind must be "geometry" or "material"');
    }
    if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
      throw new TypeError("resource ID must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxNodes) || maxNodes < 0 || maxNodes > 65536 ||
        !Number.isInteger(maxParts) || maxParts < 0 || maxParts > 65536) {
      throw new TypeError("resource use limits must be integers from 0 to 65536");
    }
    const rawPacket = this.raw.resource_node_uses(kindCode, id, maxNodes, maxParts);
    assertEngineLive(this.raw);
    const packet = localTypedView(rawPacket, "Uint32Array");
    const invalid = () => new Error("invalid authored resource use snapshot packet");
    if (!packet || !isOrdinaryArrayBuffer(packet.buffer) || packet.length % 3 !== 0 ||
        packet.length / 3 > maxParts) {
      throw invalid();
    }
    const rows: NodeResourceUse[] = [];
    let previousNode = -1, previousPart = -1, nodes = 0, parts = 0;
    for (let i = 0; i < packet.length; i += 3) {
      const nodeId = packet[i], partIndex = packet[i + 1], layerMask = packet[i + 2];
      if (nodeId < previousNode || partIndex >= maxParts ||
          (nodeId === previousNode && partIndex <= previousPart)) {
        throw invalid();
      }
      // A node with a matching ordinal k has at least k+1 authored parts,
      // even when lower ordinals do not match. Check this observable lower
      // bound and distinct nodes without making any additional raw queries.
      if (nodeId === previousNode) {
        parts += partIndex - previousPart;
      } else {
        nodes++;
        parts += partIndex + 1;
      }
      if (nodes > maxNodes || parts > maxParts) throw invalid();
      rows.push({ nodeId, partIndex, layerMask });
      previousNode = nodeId;
      previousPart = partIndex;
    }
    return rows;
  }

  /**
   * Rebinds one static triangular attachment at its zero-based getGeometries()
   * index. Keeps all other attachments, materials, masks and node state; no
   * geometry is cloned, freed or adopted. Rejects a stale ID, invalid part,
   * non-triangle selected/replacement mesh, skin/morph bindings anywhere on the
   * node or incompatible complementary UVs before rebinding anything.
   */
  setGeometryAt(nodeId: NodeId, partIndex: number, geometryId: GeometryId): this {
    assertEngineLive(this.raw);
    const node = checkId("nodeId", nodeId), geometry = checkId("geometryId", geometryId);
    if (!Number.isInteger(partIndex) || partIndex < 0 || partIndex > 0xffffffff) {
      throw new TypeError("`partIndex` must be an integer from 0 to 4294967295");
    }
    this.raw.set_node_geometry_at(node, partIndex, geometry);
    return this;
  }

  /**
   * Atomically replaces one static triangular part's geometry, material and
   * unsigned draw-layer mask at its original attachment index. Supply the
   * explicit complete-node part limit (1..4096). Validates every current
   * attachment and the final geometry/material UV compatibility before
   * either a no-op or a single edit. Rejects skin/morph bindings anywhere on
   * this node. Other parts, authored node state and resources stay unchanged.
   */
  replacePart(nodeId: NodeId, partIndex: number, geometryId: GeometryId,
              materialId: MaterialId, layerMask: number, maxParts: number): this {
    assertEngineLive(this.raw);
    for (const [name, value] of [
      ["nodeId", nodeId], ["partIndex", partIndex], ["geometryId", geometryId],
      ["materialId", materialId], ["layerMask", layerMask],
    ] as const) {
      if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {
        throw new TypeError("`" + name + "` must be an unsigned 32-bit integer");
      }
    }
    if (!Number.isInteger(maxParts) || maxParts < 1 || maxParts > 4096) {
      throw new TypeError("part replacement limit must be an integer from 1 to 4096");
    }
    this.raw.replace_node_part_binding(nodeId, partIndex, geometryId, materialId,
      layerMask, maxParts);
    assertEngineLive(this.raw);
    return this;
  }

  /**
   * Atomically replaces a nonempty subset of one node's authored parts.
   * Supply four unsigned 32-bit words per row:
   * [partIndex, geometryId, materialId, layerMask], with unique, optionally
   * unsorted indices. The explicit maxParts (1..4096) bounds the complete
   * current node and the replacement row count. Copies the input before one
   * raw call. All current and replacement handles must be live and uniquely
   * registered, selected meshes must be static triangle lists, and no
   * attachment on the node may carry skin or morph data. Validates final UV
   * pairs and the entire request before an edit. Equal tuples are a no-op;
   * other parts, node state and resource ownership stay unchanged.
   */
  replaceParts(nodeId: NodeId, parts: Uint32Array | readonly number[], maxParts: number): this {
    assertEngineLive(this.raw);
    if (!Number.isInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
      throw new TypeError("`nodeId` must be an unsigned 32-bit integer");
    }
    if (!Number.isInteger(maxParts) || maxParts < 1 || maxParts > 4096) {
      throw new TypeError("part replacement limit must be an integer from 1 to 4096");
    }
    const typed = localTypedView(parts, "Uint32Array");
    if (typed && !isOrdinaryArrayBuffer(typed.buffer)) {
      throw new TypeError("part replacements must have ordinary ArrayBuffer storage");
    }
    const source = typed ?? (Array.isArray(parts) ? parts : null);
    if (source === null) throw new TypeError("part replacements must be an array or Uint32Array");
    const count = source.length;
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(count) || count <= 0 || count % 4 !== 0 || count > maxParts * 4) {
      throw new TypeError("part replacements must be nonempty quadruples within maxParts");
    }
    const snapshot = new Uint32Array(count);
    for (let i = 0; i < count; i++) {
      if (!typed && !Object.hasOwn(source, i)) {
        throw new TypeError("part replacements must not contain holes");
      }
      assertEngineLive(this.raw);
      const value = source[i];
      assertEngineLive(this.raw);
      if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {
        throw new TypeError("part replacements must contain unsigned 32-bit integers");
      }
      snapshot[i] = value;
    }
    assertEngineLive(this.raw);
    this.raw.replace_node_part_bindings(nodeId, snapshot, maxParts);
    assertEngineLive(this.raw);
    return this;
  }

  /**
   * Shows one geometry with one material in place of the old mesh. Detaches the old
   * mesh-specific skin and morph animation bindings, but keeps node transform animation.
   * Use setMaterial() to keep the existing mesh deformation.
   */
  setMesh(nodeId: NodeId, geometryId: GeometryId, materialId: MaterialId): this {
    this.raw.set_node_mesh(
      checkId("nodeId", nodeId),
      checkId("geometryId", geometryId),
      checkId("materialId", materialId),
    );
    return this;
  }

  /**
   * Copies selected authored local transforms for packed updates and undo.
   * Input order and repeated IDs are retained. The independent typed results
   * contain the exact represented position xyz, quaternion xyzw and scale xyz
   * per ID, including nonunit quaternions, negative and signed-zero scales.
   * The explicit 0–16 MiB maxBytes bounds 44 bytes per record (ID plus
   * ten floats); header and temporary transport memory are additional.
   * Empty selections are valid with zero budget. Accepts ordinary fixed
   * Uint32Array storage or a dense numeric array, never shared, resizable
   * or detached backing storage. No world, hierarchy, pose or render is
   * evaluated, and an invalid/stale record rejects the entire selection.
   */
  readTransformsBatch(ids: Uint32Array | readonly NodeId[], maxBytes: number): NodeTransformBatch {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 16 * 1024 * 1024) {
      throw new RangeError("transform batch maxBytes must be a whole number from 0 to 16 MiB");
    }
    const typed = fixedOrdinaryTypedView(ids, "Uint32Array");
    if (!typed && !Array.isArray(ids)) {
      throw new TypeError("transform batch IDs must be an ordinary fixed Uint32Array or a dense array");
    }
    const count = typed ? typed.length : ids.length;
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(count) || count < 0 || count > Math.floor(maxBytes / 44)) {
      throw new RangeError("transform batch ID count exceeds maxBytes");
    }

    // Keep the result IDs independent even of the transport allocation.
    // Ordinary arrays may have accessors; do not invoke iteration or coercion.
    const selected = new TransformBatchIds(count);
    const transport = new TransformBatchIds(count);
    for (let i = 0; i < count; i++) {
      if (!typed) {
        const present = transformBatchHasOwn(ids, i);
        assertEngineLive(this.raw);
        if (!present) throw new TypeError("transform batch IDs must not contain holes");
      }
      const id = typed ? typed.view[i] : ids[i];
      assertEngineLive(this.raw);
      if (!Number.isInteger(id) || id < 0 || id > 0xffffffff) {
        throw new TypeError("transform batch IDs must be unsigned 32-bit integers");
      }
      selected[i] = id;
      transport[i] = id;
    }
    assertEngineLive(this.raw);
    const rawPacket = this.raw.node_transforms_batch(transport, maxBytes);
    assertEngineLive(this.raw);
    const packet = fixedOrdinaryTypedView(rawPacket, "Uint32Array");
    const invalid = () => new Error("invalid authored transform batch packet");
    if (!packet || packet.length !== 2 + 11 * count ||
        packet.view[0] !== 0x31535442 || packet.view[1] !== count) {
      throw invalid();
    }

    // Copy represented bits into one new local backing buffer; in particular
    // the sign of zero and exact quaternion words must not be normalized.
    const buffer = new TransformBatchBuffer(40 * count);
    const transforms = new TransformBatchValues(buffer);
    const words = new TransformBatchIds(buffer);
    for (let i = 0; i < count; i++) {
      const row = 2 + i * 11, offset = i * 10;
      if (packet.view[row] !== selected[i]) throw invalid();
      for (let j = 0; j < 10; j++) {
        words[offset + j] = packet.view[row + j + 1];
        if (!Number.isFinite(transforms[offset + j])) throw invalid();
      }
      if (transforms[offset + 3] === 0 && transforms[offset + 4] === 0 &&
          transforms[offset + 5] === 0 && transforms[offset + 6] === 0) {
        throw invalid();
      }
    }
    assertEngineLive(this.raw);
    return { ids: selected, transforms };
  }

  /**
   * Packed local matrix update (`ids.length * 16` column-major floats).
   * Invalid input, unknown ids or matrices that cannot be decomposed to TRS
   * throw and move nothing. Returns record count; the last duplicate id wins.
   * Two fixed ordinary typed arrays avoid extra JavaScript copies. A mixed
   * input snapshots the typed partner before reading the dense numeric array.
   * Shared, resizable and detached buffers are rejected.
   */
  updateInstancesBatch(ids: Uint32Array | readonly NodeId[], matrices: Float32Array | readonly number[]): number {
    const [packedIds, packedMatrices] = packedBatch(this.raw, ids, matrices, 16, "matrices");
    const count = this.raw.update_instances_batch(packedIds, packedMatrices);
    assertEngineLive(this.raw);
    return count;
  }

  /**
   * Packed local TRS update: 10 floats per node (position xyz, rotation xyzw,
   * scale xyz). Preserves authored components, including zero or negative scale.
   * Invalid input or an unknown id throws and moves nothing. Returns record
   * count; the last duplicate id wins. Use two fixed ordinary typed arrays
   * for large batches. A mixed input snapshots its typed partner first;
   * plain arrays must be dense and shared, resizable or detached buffers
   * are not accepted.
   */
  updateTransformsBatch(ids: Uint32Array | readonly NodeId[], transforms: Float32Array | readonly number[]): number {
    const [packedIds, packedTransforms] = packedBatch(this.raw, ids, transforms, 10, "transforms");
    const count = this.raw.update_transforms_batch(packedIds, packedTransforms);
    assertEngineLive(this.raw);
    return count;
  }
}

/** Reject a nonzero mass that wasm-bindgen would silently round to static zero. */
function physicsMass(value: number): number {
  const mass = checkNumber("mass", value);
  if (!Number.isFinite(mass) || mass < 0) {
    throw new RangeError(`\`mass\` is ${mass}, expected a finite number >= 0`);
  }
  if (mass > 0 && Math.fround(mass) === 0) {
    throw new RangeError(`\`mass\` is ${mass}, expected a positive mass representable as nonzero f32 or exactly zero`);
  }
  return mass;
}

/** Rigid-body physics facade synced with the WASM scene graph. */
export class Physics {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** Adds an endless floor at this height. */
  addGround(y = 0): BodyId {
    return this.raw.add_physics_ground(checkNumber("height", y));
  }

  /** Lets a node fall and bounce as a ball. Mass 0 makes it immovable. */
  addSphere(nodeId: NodeId, radius: number, mass: number): BodyId {
    return this.raw.add_physics_sphere(checkId("nodeId", nodeId), checkNumber("radius", radius), physicsMass(mass));
  }

  /** Lets a node fall and tumble as a box. Mass 0 makes it immovable. */
  addBox(nodeId: NodeId, halfExtents: Vec3Tuple, mass: number): BodyId {
    checkTuple("halfExtents", halfExtents, 3);
    return this.raw.add_physics_box(
      checkId("nodeId", nodeId),
      halfExtents[0],
      halfExtents[1],
      halfExtents[2],
      physicsMass(mass),
    );
  }

  /**
   * A capsule aligned with the node's local +Y. Its cylinder extends `halfHeight` on each
   * side of the center, plus the radius of its rounded ends. Mass 0 makes it immovable.
   */
  addCapsule(nodeId: NodeId, radius: number, halfHeight: number, mass: number): BodyId {
    return this.raw.add_physics_capsule(
      checkId("nodeId", nodeId),
      checkNumber("radius", radius),
      checkNumber("halfHeight", halfHeight),
      physicsMass(mass),
    );
  }

  /**
   * The nearest solid physics collider along a world-space ray, ignoring visibility and
   * render-only meshes. Direction need not be normalized. A miss returns null.
   */
  raycast(origin: Vec3Tuple, direction: Vec3Tuple, maxDistance: number): PhysicsRaycastHit | null {
    const hit = this.raw.raycast_physics(
      Float32Array.from(checkTuple("origin", origin, 3)),
      Float32Array.from(checkTuple("direction", direction, 3)),
      checkNumber("maxDistance", maxDistance),
    );
    if (hit.length === 0) return null;
    return { bodyId: hit[0], distance: hit[1], point: vec3(hit, 2), normal: vec3(hit, 5) };
  }

  /**
   * Snapshots a triangle geometry as fixed terrain at a world-space pose. Counter-clockwise
   * faces are solid from the front. Later geometry edits/removal do not move this collider.
   * It stays until scene import or engine disposal. No node, material or visible object is added.
   */
  addStaticMesh(geometryId: GeometryId, position: Vec3Tuple = [0, 0, 0], rotation: QuatTuple = [0, 0, 0, 1]): BodyId {
    return this.raw.add_physics_mesh(checkId("geometryId", geometryId),
      Float32Array.from(checkTuple("position", position, 3)), Float32Array.from(checkTuple("rotation", rotation, 4)));
  }

  /** Let two bodies swivel at a common world-space point. Linked bodies do not collide with each other. */
  joinBall(a: BodyId, b: BodyId, anchor: Vec3Tuple): JointId {
    return this.raw.join_physics_ball(checkId("bodyA", a), checkId("bodyB", b), Float32Array.from(checkTuple("anchor", anchor, 3)));
  }

  /** Permit relative rotation only around an axis through the given world-space point. */
  joinHinge(a: BodyId, b: BodyId, anchor: Vec3Tuple, axis: Vec3Tuple): JointId {
    return this.raw.join_physics_hinge(checkId("bodyA", a), checkId("bodyB", b),
      Float32Array.from(checkTuple("anchor", anchor, 3)), Float32Array.from(checkTuple("axis", axis, 3)));
  }

  /** Keep the initial, nonzero distance between a world-space anchor on each body. */
  joinDistance(a: BodyId, b: BodyId, anchorA: Vec3Tuple, anchorB: Vec3Tuple): JointId {
    return this.raw.join_physics_distance(checkId("bodyA", a), checkId("bodyB", b),
      Float32Array.from(checkTuple("anchorA", anchorA, 3)), Float32Array.from(checkTuple("anchorB", anchorB, 3)));
  }

  /** Detach a joint. Removing a bound scene node also detaches every joint on that body. */
  removeJoint(jointId: JointId): void {
    this.raw.remove_physics_joint(checkId("jointId", jointId));
  }

  /**
   * Advances by `dt` seconds and moves the nodes. Returns the number of bodies.
   * Invertible sheared parents permit position updates but retain the node's
   * local rotation if the parent cannot be decomposed to TRS. Singular parents
   * retain the previous local pose.
   */
  step(dt: number): number {
    return this.raw.step_physics(checkNumber("dt", dt));
  }
}

/** 3D Gaussian Splatting cloud facade backed by `tria-splats`. */
export class Splats {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** Loads packed splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`). */
  loadPacked(data: Float32Array): number {
    return this.raw.load_splats_packed(requiredTypedView("data", data, "Float32Array"));
  }

  /**
   * Loads a standard vertex-only float32 3DGS PLY (ASCII or binary little-endian)
   * with complete degree 0–3 spherical harmonics. Failed input preserves the current
   * cloud. A successful load clears the old projection; call project() before drawing.
   * Count, input and decoded-storage limits apply. The hard count cap is 2 million.
   */
  loadPly(data: FileData, maxSplats = 2_000_000): number {
    // A delayed file read can outlive the engine. Check before even creating
    // the byte view or calling the generated glue, which copies the input.
    assertEngineLive(this.raw);
    if (!Number.isInteger(maxSplats) || maxSplats < 0 || maxSplats > 2_000_000) {
      throw new RangeError("maxSplats must be an integer between 0 and 2000000");
    }
    const bytes = localTypedView(data, "Uint8Array") ?? arrayBufferBytes(data);
    if (!bytes) throw new TypeError("expected PLY bytes as an ArrayBuffer or Uint8Array");
    if (bytes.byteLength > 256 * 1024 * 1024) throw new RangeError("PLY byte size exceeds safety limit");
    return this.raw.load_splats_ply(bytes, maxSplats);
  }

  /**
   * Loads one bounded standalone gzip SPZ version 3 cloud from caller bytes.
   * Returns copied count, version and authored antialias metadata; the flag
   * does not select a renderer mode. A rejected load preserves the old cloud
   * and projection; success clears the projection until project() is called.
   */
  loadSpzV3(data: FileData, maxSplats = 2_000_000): SpzV3Metadata {
    assertEngineLive(this.raw);
    if (!Number.isInteger(maxSplats) || maxSplats < 0 || maxSplats > 2_000_000) {
      throw new RangeError("maxSplats must be an integer between 0 and 2000000");
    }
    const bytes = localTypedView(data, "Uint8Array") ?? arrayBufferBytes(data);
    if (!bytes) throw new TypeError("expected SPZ bytes as an ArrayBuffer or Uint8Array");
    if (bytes.byteLength > 256 * 1024 * 1024) throw new RangeError("SPZ byte size exceeds safety limit");
    const metadata = this.raw.load_splats_spz_v3(bytes, maxSplats);
    // The native bounded v3 decoder guarantees this exact three-value packet.
    return { count: metadata[0], version: metadata[1] as 3, antialiased: metadata[2] === 1 };
  }

  /** Loaded spherical harmonic degree, even for an empty schema (0 when there is no cloud). */
  shDegree(): number {
    return this.raw.splat_sh_degree();
  }

  /** Projects and sorts loaded splats using the active camera. Repeat after moving it. */
  project(): number {
    return this.raw.project_splats_batch();
  }
}

/** Deterministic GPU-ready particle system facade backed by `tria-particles`. */
export class Particles {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** Adds an emitter. The same `seed` gives the same particles. */
  addPreset(preset: ParticlePreset, origin: Vec3Tuple = [0, 0, 0], seed = 2026n): number {
    return this.raw.add_particle_preset(preset, origin[0], origin[1], origin[2], seed);
  }

  /** Advances all emitters by `dt` seconds. Returns the number of live particles. */
  stepBatch(dt: number): number {
    return this.raw.step_particles_batch(dt);
  }
}

/** Rust-native WGSL shader graph facade backed by `tria-shader`. */
export class ShaderGraph {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** Compiles a built-in shader for `materials.fromShader()`, with up to 16 numbers for it. */
  compilePreset(preset: ShaderPreset, uniformParams: Float32Array = new Float32Array(0)): number {
    return this.raw.compile_shader_preset(preset, requiredTypedView("uniformParams", uniformParams, "Float32Array"));
  }

  /** WGSL source of a shader. */
  getWgsl(shaderId: number): string | undefined {
    return this.raw.get_shader_wgsl(checkId("shaderId", shaderId));
  }
}

/** In the order of `TONE_MAPS` in `crates/tria-wasm/src/post.rs`. */
const TONE_MAPS = ["reinhard", "aces", "agx", "cineon", "neutral", "linear"] as const;
type EffectKind = "number" | "flag" | "rgba" | "toneMap";
const EFFECT_FIELDS: Readonly<Record<keyof PostProcessOptions, EffectKind>> = {
  toneMap: "toneMap",
  exposure: "number",
  bloomEnabled: "flag",
  bloomThreshold: "number",
  bloomIntensity: "number",
  ssaoEnabled: "flag",
  ssaoRadius: "number",
  ssaoBias: "number",
  ssaoIntensity: "number",
  dofEnabled: "flag",
  dofFocusDistance: "number",
  dofAperture: "number",
  dofMaxBlur: "number",
  motionBlurEnabled: "flag",
  motionBlurShutter: "number",
  outlineWidth: "number",
  outlineColor: "rgba",
  outlineHiddenColor: "rgba",
  filmGrain: "number",
  vignette: "number",
  chromaticAberration: "number",
  fxaaEnabled: "flag",
  taaEnabled: "flag",
  taaBlend: "number",
  ssrEnabled: "flag",
  ssrIntensity: "number",
  ssrMaxDistance: "number",
  volumetricFogEnabled: "flag",
  volumetricFogDensity: "number",
  volumetricFogAnisotropy: "number",
};

/** Image effects, `engine.postProcess`. */
export class PostProcess {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** ACES tone mapping, bloom, ambient occlusion, vignette and FXAA, or none of them. */
  setCinematic(enabled: boolean): this {
    this.raw.set_post_process_cinematic(enabled);
    return this;
  }

  /**
   * Changes the given effects. The others stay as they are.
   * Declared top-level properties are read once, including class accessors.
   * Invalid input leaves the previous settings unchanged.
   */
  set(options: PostProcessOptions): this {
    assertEngineLive(this.raw);
    checkOptions("post process", options, EFFECT_FIELDS);
    // Keep own enumerable field order, then admit only declared options
    // present through a nonenumerable or prototype property.
    const own = Object.keys(options).filter(name => Object.hasOwn(EFFECT_FIELDS, name)) as (keyof PostProcessOptions)[];
    const seen = new Set(own);
    const additional = (Object.keys(EFFECT_FIELDS) as (keyof PostProcessOptions)[])
      .filter(name => !seen.has(name) && name in options);
    const entries = [...own, ...additional].map(name => [name, options[name]] as const);
    const names: string[] = [];
    const values: number[] = [];
    for (const [name, value] of entries) {
      if (value === undefined) continue;
      const kind = EFFECT_FIELDS[name];
      names.push(name);
      if (kind === "toneMap") {
        const index = TONE_MAPS.indexOf(value as ToneMap);
        if (index < 0) {
          const known = TONE_MAPS.map((mode) => `"${mode}"`).join(", ");
          throw new TypeError(`\`toneMap\` is ${JSON.stringify(value)}, use one of ${known}`);
        }
        values.push(index);
      } else {
        values.push(...Array.from(fieldNumbers(name, kind, value)));
      }
    }
    const fields = names.join(",");
    const packed = Float64Array.from(values);
    // User option and nested value getters may synchronously dispose the owner.
    assertEngineLive(this.raw);
    this.raw.set_post_process(fields, packed);
    return this;
  }

  /** All effects as they are now. */
  get(): Required<PostProcessOptions> {
    const fields = Object.entries(EFFECT_FIELDS);
    const values = this.raw.post_process_values(fields.map(([name]) => name).join(","));
    let at = 0;
    const entries = fields.map(([name, kind]) => {
      if (kind === "toneMap") return [name, TONE_MAPS[values[at++]]];
      const start = at;
      at += FIELD_SIZE[kind];
      return [name, fieldValue(kind, values.subarray(start, at))];
    });
    return Object.fromEntries(entries) as Required<PostProcessOptions>;
  }
}

/**
 * Everything `TriaEngine` offers, independent of the WebAssembly module behind it.
 * Create a `TriaEngine` of `@tria-rs/web` or `@tria-rs/web/gpu` instead.
 *
 * All heavy state (`Stage`, `PhysicsWorld`, `ParticleSystem`, `SplatCloud`,
 * `SoftwareFramebuffer`) stays inside Rust/WASM linear memory; JavaScript drives
 * frames via coarse-grained and packed typed-array calls.
 */
export abstract class EngineBase {
  private readonly raw: RawEngine;
  private readonly memory: () => WebAssembly.Memory;
  private readonly loops = new Set<FrameLoop>();
  private readonly lifetime: EngineLifetime;
  /** Node tree. */
  public readonly scene: Scene;
  /** Camera and its controls. */
  public readonly camera: Camera;
  /** Meshes. */
  public readonly geometries: Geometries;
  /** Images. */
  public readonly textures: Textures;
  /** Materials. */
  public readonly materials: Materials;
  /** Lights, shadows and fog. */
  public readonly lights: Lights;
  /** Rigid bodies. */
  public readonly physics: Physics;
  /** Gaussian splats. */
  public readonly splats: Splats;
  /** Particle emitters. */
  public readonly particles: Particles;
  /** Built-in shaders. */
  public readonly shaderGraph: ShaderGraph;
  /** Effects on the finished picture. */
  public readonly postProcess: PostProcess;

  protected constructor(raw: RawEngine, memory: () => WebAssembly.Memory) {
    this.raw = raw;
    this.memory = memory;
    this.lifetime = lifetimeOf(raw);
    this.scene = new Scene(this.raw);
    this.camera = new Camera(this.raw);
    this.geometries = new Geometries(this.raw);
    this.textures = new Textures(this.raw);
    this.materials = new Materials(this.raw);
    this.lights = new Lights(this.raw);
    this.physics = new Physics(this.raw);
    this.splats = new Splats(this.raw);
    this.particles = new Particles(this.raw);
    this.shaderGraph = new ShaderGraph(this.raw);
    this.postProcess = new PostProcess(this.raw);
  }

  /** Width of the picture in pixels. */
  get width(): number {
    return this.raw.width();
  }

  /** Height of the picture in pixels. */
  get height(): number {
    return this.raw.height();
  }

  /** Resizes the picture. `GpuRenderer.render()` does it to fit its canvas. */
  resize(width: number, height: number): this {
    checkViewportDimensions(width, height);
    this.raw.resize(width, height);
    return this;
  }

  /** Linear color behind the scene. */
  setClearColor(rgba: RgbaTuple): this {
    this.raw.set_clear_color(rgba[0], rgba[1], rgba[2], rgba[3]);
    return this;
  }

  /** Clock of animated shaders. */
  setTime(seconds: number): this {
    this.raw.set_time(seconds);
    return this;
  }

  /** Renders one frame via the deterministic CPU `SoftwareFramebuffer` and returns RGBA8 bytes. */
  renderCpu(): Uint8Array {
    return this.raw.render_cpu();
  }

  /**
   * Renders one CPU frame to a 2D `HTMLCanvasElement` or `OffscreenCanvas`,
   * including in a dedicated worker with OffscreenCanvas and ImageData support.
   * Resizes the canvas to the engine viewport if needed, copies RGBA bytes from
   * WASM linear memory into an ImageData buffer, and calls `putImageData`.
   * Rejects an incompatible canvas context before drawing or resizing.
   */
  renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void {
    assertEngineLive(this.raw);
    // Reject another context type before rendering or resizing its drawing buffer.
    const ctx = canvas.getContext("2d") as CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D | null;
    if (!ctx) throw new Error("Failed to acquire 2D blit context");
    const ptr = this.raw.render_cpu_ptr();
    const w = this.raw.width();
    const h = this.raw.height();
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;
    const view = new Uint8ClampedArray(this.memory().buffer, ptr, w * h * 4);
    const img = new ImageData(new Uint8ClampedArray(view), w, h);
    ctx.putImageData(img, 0, 0);
  }

  /**
   * Advances model animations and camera controls by `dt` seconds. {@link animate} calls it.
   * Returns whether anything still moves, so a page can stop drawing when it is false.
   */
  update(dt: number): boolean {
    return this.raw.update(dt);
  }

  /**
   * Calls `frame` before every repaint with the seconds since the last one and since the start.
   *
   * It runs {@link update} first and draws with `options.renderer` afterwards. The loop rests
   * while the page is hidden, without a jump in time after that, and ends with `stop()`, when
   * the engine or SDK GPU renderer is freed, or when `frame` throws. A custom renderer's
   * `"freed"` state ends the loop before the next frame.
   */
  animate(frame: (dt: number, time: number) => void, options: AnimateOptions<this> = {}): FrameLoop {
    assertEngineLive(this.raw);
    checkOptions("animate", options, { renderer: true });
    const { renderer } = options;
    const loop = new FrameLoop(
      (dt, time) => {
        this.update(dt);
        frame(dt, time);
        // The callback may have ended everything.
        if (loop.running && !this.lifetime.disposed && renderer?.state !== "freed") renderer?.render(this);
      },
      () => !this.lifetime.disposed && renderer?.state !== "freed",
      () => {
        this.loops.delete(loop);
        untrackRendererLoop(renderer, loop);
      },
    );
    this.loops.add(loop);
    trackRendererLoop(renderer, loop);
    return loop;
  }

  /** Raycasts at NDC `(x, y)` in `[-1, 1]`, y up, and returns the nearest hit, or `null`. */
  pick(ndcX: number, ndcY: number): PickResult | null {
    const hit = this.raw.pick_ndc(ndcX, ndcY);
    if (hit.length === 0) return null;
    return {
      nodeId: hit[0],
      distance: hit[1],
      position: vec3(hit, 2),
      uv: [hit[5], hit[6]],
      triangle: hit[7],
    };
  }

  /**
   * Like {@link pick}, at pixels from the top left: of the picture, or in CSS pixels of the
   * element that shows it, such as `event.offsetX` and `event.offsetY`.
   */
  pickAt(x: number, y: number, element?: HTMLElement): PickResult | null {
    const width = element ? element.clientWidth : this.width;
    const height = element ? element.clientHeight : this.height;
    if (width === 0 || height === 0) return null;
    return this.pick((x / width) * 2 - 1, 1 - (y / height) * 2);
  }

  /**
   * One nearest geometric triangle per retained draw, including occluded
   * draws and distinct attachments of the same node. Ordered by ray distance,
   * then original draw ordinal. The explicit integer limit 1..4096 counts
   * every retained draw, not just hits, and excess rejects rather than
   * truncating. Visible active layers, current pose and off-camera retained
   * geometry participate. Ignores alpha, sidedness and custom displacement.
   * Does not render or advance frame history; results and tuples are owned.
   */
  pickDrawHits(ray: Readonly<WorldRay>, maxDraws: number): DrawPickResult[] {
    assertEngineLive(this.raw);
    if (!Number.isInteger(maxDraws) || maxDraws < 1 || maxDraws > 4096) {
      throw new TypeError("draw hit limit must be an integer from 1 to 4096");
    }
    checkOptions("world ray", ray, WORLD_RAY_KEYS);
    const vector = (name: string, value: Vec3Tuple): Float32Array => {
      if (typeof value !== "object" || value === null || value.length !== 3) {
        throw new TypeError(`${name} must contain three finite numbers`);
      }
      const packed = new Float32Array(3);
      for (let i = 0; i < 3; i += 1) {
        const component = value[i];
        if (typeof component !== "number" || !Number.isFinite(component) ||
            !Number.isFinite(Math.fround(component))) {
          throw new TypeError(`${name}[${i}] must be a finite Float32 number`);
        }
        packed[i] = component;
      }
      return packed;
    };
    // Read each declared field and component once; ignore user iterators.
    const origin = vector("origin", ray.origin), direction = vector("direction", ray.direction);
    assertEngineLive(this.raw);
    const packet = this.raw.pick_draw_hits(origin, direction, maxDraws);
    const invalid = () => new Error("invalid ordered draw hit packet");
    if (!(packet instanceof Float64Array) || packet.length % 9 !== 0 ||
        packet.length / 9 > maxDraws) throw invalid();
    const result: DrawPickResult[] = [];
    const seen = new Set<number>();
    const index = (n: number) => Number.isSafeInteger(n) && n >= 0 && n <= 0xffffffff;
    for (let i = 0; i < packet.length; i += 9) {
      const fields: number[] = [];
      for (let j = 0; j < 9; j += 1) {
        const value = packet[i + j];
        if (!Number.isFinite(value)) throw invalid();
        fields.push(value);
      }
      const [nodeId, draw, distance, x, y, z, u, v, triangle] = fields;
      const prev = result[result.length - 1];
      if (!index(nodeId) || !index(draw) || !index(triangle) ||
          draw >= maxDraws || seen.has(draw) || distance < 0 ||
          (prev && (prev.distance > distance ||
            (prev.distance === distance && prev.draw >= draw)))) throw invalid();
      seen.add(draw);
      result.push({ nodeId, draw, distance, position: [x, y, z], uv: [u, v], triangle });
    }
    return result;
  }

  /**
   * Like {@link pickDrawHits}, with original indexed vertex order and
   * barycentric weights on the current posed triangle. The explicit
   * 1..4096 limit counts all retained draws, not hits. Results and every
   * tuple are owned; no framebuffer, material alpha, custom displacement
   * or every-triangle coverage is computed.
   */
  pickDrawSurfaceHits(ray: Readonly<WorldRay>, maxDraws: number): DrawSurfacePickResult[] {
    assertEngineLive(this.raw);
    if (!Number.isInteger(maxDraws) || maxDraws < 1 || maxDraws > 4096) {
      throw new TypeError("draw surface limit must be an integer from 1 to 4096");
    }
    if (typeof ray !== "object" || ray === null) throw new TypeError("world ray must be an object");
    checkOptions("world ray", ray, WORLD_RAY_KEYS);
    assertEngineLive(this.raw);
    const vector = (name: string, value: Vec3Tuple): Float32Array => {
      if (typeof value !== "object" || value === null) {
        throw new TypeError(`${name} must contain three finite numbers`);
      }
      const length = value.length;
      assertEngineLive(this.raw);
      if (length !== 3) throw new TypeError(`${name} must contain three finite numbers`);
      const packed = new Float32Array(3);
      for (let i = 0; i < 3; i += 1) {
        const component = value[i];
        assertEngineLive(this.raw);
        if (typeof component !== "number" || !Number.isFinite(component) ||
            !Number.isFinite(Math.fround(component))) {
          throw new TypeError(`${name}[${i}] must be a finite Float32 number`);
        }
        packed[i] = component;
      }
      return packed;
    };
    // Snapshot each field once, without caller iteration. Reentrant
    // disposal stops the query before any subsequent caller field access.
    const originValue = ray.origin;
    assertEngineLive(this.raw);
    const origin = vector("origin", originValue);
    const directionValue = ray.direction;
    assertEngineLive(this.raw);
    const direction = vector("direction", directionValue);
    const rawPacket = this.raw.pick_draw_surface_hits(origin, direction, maxDraws);
    assertEngineLive(this.raw);
    const packet = localTypedView(rawPacket, "Float64Array");
    const invalid = () => new Error("invalid ordered draw surface hit packet");
    if (!packet || !arrayBufferBytes(packet.buffer) || packet.length % 15 !== 0 ||
        packet.length / 15 > maxDraws) throw invalid();
    const result: DrawSurfacePickResult[] = [];
    const seen = new Set<number>();
    const index = (n: number) => Number.isSafeInteger(n) && n >= 0 && n <= 0xffffffff;
    for (let i = 0; i < packet.length; i += 15) {
      const fields: number[] = [];
      for (let j = 0; j < 15; j += 1) {
        const value = packet[i + j];
        if (!Number.isFinite(value)) throw invalid();
        fields.push(value);
      }
      const [nodeId, draw, distance, x, y, z, u, v, triangle, a, b, c, wa, wb, wc] = fields;
      const prev = result[result.length - 1];
      if (!index(nodeId) || !index(draw) || !index(triangle) ||
          !index(a) || !index(b) || !index(c) ||
          draw >= maxDraws || seen.has(draw) || distance < 0 ||
          [wa, wb, wc].some(w => w < 0 || w > 1) ||
          Math.abs(wa + wb + wc - 1) > 2 ** -22 ||
          (prev && (prev.distance > distance ||
            (prev.distance === distance && prev.draw >= draw)))) throw invalid();
      seen.add(draw);
      result.push({ nodeId, draw, distance, position: [x, y, z], uv: [u, v], triangle,
        vertices: [a, b, c], barycentric: [wa, wb, wc] });
    }
    return result;
  }

  /**
   * One-off geometric closest-pair query of retained unstyled indexed lines
   * and points at an inclusive world-unit radius on a closed forward ray.
   * Accepts an arbitrary ray or a camera.ray() result. Returns original
   * source indices/UV, not a pixel/sample, triangle or swept-radius entry.
   * Respects retained visible draws and active layers, without camera culling,
   * alpha/occlusion, custom displacement, styled geometry, particles or splats.
   * Does not render or advance frame history. Returned arrays are owned.
   */
  pickRawRay(ray: Readonly<WorldRay>, options: Readonly<RawRayPickOptions>): RawRayPickResult | null {
    assertEngineLive(this.raw);
    checkOptions("world ray", ray, WORLD_RAY_KEYS);
    const scalar = (name: string, value: number): number => {
      if (typeof value !== "number" || !Number.isFinite(value) ||
          !Number.isFinite(Math.fround(value))) {
        throw new TypeError(`\`${name}\` must be a finite Float32 number`);
      }
      return value;
    };
    const vector = (name: string, value: Vec3Tuple): Float32Array => {
      if (typeof value !== "object" || value === null || value.length !== 3) {
        throw new TypeError(`\`${name}\` must contain three finite numbers`);
      }
      const packed = new Float32Array(3);
      for (let i = 0; i < 3; i += 1) packed[i] = scalar(`${name}[${i}]`, value[i]);
      return packed;
    };
    // Snapshot each checked scalar/component before reading another caller
    // field; never consult its iterator or reread a declared getter.
    const origin = vector("origin", ray.origin), direction = vector("direction", ray.direction);
    checkOptions("raw ray pick", options, RAW_RAY_PICK_KEYS);
    const radius = scalar("radius", options.radius);
    const near = scalar("near", options.near);
    const far = scalar("far", options.far);
    if (radius < 0 || near < 0 || far < near) {
      throw new TypeError("raw ray requires a nonnegative radius and closed forward interval");
    }
    assertEngineLive(this.raw);
    const hit = this.raw.pick_raw_ray(origin, direction, radius, near, far);
    const invalid = () => new Error("invalid raw ray hit packet");
    if (!(hit instanceof Float64Array)) throw invalid();
    if (hit.length === 0) return null;
    if (hit.length !== 14) throw invalid();
    const fields: number[] = [];
    for (let i = 0; i < 14; i += 1) {
      const value = hit[i];
      if (!Number.isFinite(value)) throw invalid();
      fields.push(value);
    }
    const [nodeId, draw, tag, ordinal, first, second, fraction,
      rayDistance, separation, x, y, z, u, v] = fields;
    const index = (value: number) => Number.isSafeInteger(value) && value >= 0 && value <= 0xffffffff;
    if (![nodeId, draw, ordinal, first, second].every(index) ||
        rayDistance < Math.fround(near) || rayDistance > Math.fround(far) ||
        separation < 0 || separation > Math.fround(radius)) throw invalid();
    const common = { nodeId, draw, position: [x, y, z] as Vec3Tuple,
      uv: [u, v] as const, rayDistance, separation };
    if (tag === 0 && second === 0 && fraction === 0) {
      return { ...common, primitive: { kind: "point", occurrence: ordinal, vertex: first } };
    }
    if (tag === 1 && fraction >= 0 && fraction <= 1) {
      return { ...common, primitive: { kind: "line", segment: ordinal,
        vertices: [first, second], fraction } };
    }
    throw invalid();
  }

  /**
   * One-off geometric selection of an unstyled indexed point at an integer
   * physical viewport pixel, top-left origin. Coordinates must be unsigned
   * 32-bit integers; outside a valid viewport returns null. No CSS scaling.
   * Uses the active camera, current pose and visible active layers. Nearest
   * unjittered depth wins, then original draw and index-occurrence order.
   * Returns the owned source point and UV, not a pixel center or framebuffer
   * owner. Ignores triangles, styled primitives, alpha, custom displacement,
   * particles and splats. Does not render or advance frame history.
   */
  pickRawPointPixel(x: number, y: number): RawPointPixelPickResult | null {
    assertEngineLive(this.raw);
    const index = (n: number) => Number.isSafeInteger(n) && n >= 0 && n <= 0xffffffff;
    if (!index(x) || !index(y)) {
      throw new TypeError("raw point pixel coordinates must be unsigned 32-bit integers");
    }
    const hit = localTypedView(this.raw.pick_raw_point_pixel(x, y), "Float64Array");
    const invalid = () => new Error("invalid raw point pixel hit packet");
    if (!hit) throw invalid();
    if (hit.length === 0) return null;
    if (hit.length !== 10) throw invalid();
    const fields: number[] = [];
    for (let i = 0; i < 10; i += 1) {
      const value = hit[i];
      if (!Number.isFinite(value)) throw invalid();
      fields.push(value);
    }
    const [nodeId, draw, occurrence, vertex, depth, wx, wy, wz, u, v] = fields;
    if (![nodeId, draw, occurrence, vertex].every(index) || depth < 0 || depth >= 1) {
      throw invalid();
    }
    return { nodeId, draw, occurrence, vertex, depth, position: [wx, wy, wz], uv: [u, v] };
  }

  /**
   * Geometric selection of the pixel containing (x, y), from the top left of the
   * picture. With an element, positions are its CSS content-box pixel offsets.
   * The extent uses client dimensions minus resolved CSS padding (client-size
   * rounding applies). Coordinates are floored after scaling to physical pixels. Outside returns
   * null; nonfinite coordinates throw. Queries are limited to 16 Mi pixels.
   *
   * Selects triangles (including skins and morphs), styled wide/dashed lines
   * and sprites, at pixel centers. Tests geometric coverage, not alpha,
   * transparency compositing or custom shader displacement. Unstyled
   * lines/points, particles, splats and debug lines are not selected.
   * Unlike `pickAt()`, returns a primitive and normalized depth, not a ray hit.
   */
  pickPixel(x: number, y: number, element?: HTMLElement): PixelPickResult | null {
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new TypeError("pickPixel coordinates must be finite numbers");
    }
    const [width, height] = [this.width, this.height];
    const [sourceWidth, sourceHeight] = element
      ? contentBoxSize(element) : [width, height];
    if (!Number.isFinite(sourceWidth) || !Number.isFinite(sourceHeight) ||
        sourceWidth <= 0 || sourceHeight <= 0 || width === 0 || height === 0 ||
        x < 0 || y < 0 || x >= sourceWidth || y >= sourceHeight) return null;
    // Clamp only the rounding error at the final in-bounds fraction; input
    // exactly at the right or bottom edge was rejected above.
    const px = Math.min(width - 1, Math.floor(element ? x / sourceWidth * width : x));
    const py = Math.min(height - 1, Math.floor(element ? y / sourceHeight * height : y));
    const hit = this.raw.pick_pixel(px, py);
    if (hit.length === 0) return null;
    const primitive = hit[1] === 0
      ? { kind: "triangle" as const, index: hit[2] }
      : { kind: "flatTriangle" as const, index: hit[2] };
    return { nodeId: hit[0], primitive, depth: hit[3],
      position: vec3(hit, 4), uv: [hit[7], hit[8]] };
  }

  /**
   * Exports the current scene state as deterministic canonical JSON (`tria::serialize`).
   * Attached lights are saved at their resolved world pose without drawing;
   * the node attachments themselves are not serialized. Runtime draw-layer masks
   * are also omitted; reopening restores all bits active on the stage and its draws.
   */
  exportSceneJson(): string {
    return this.raw.export_scene_json();
  }

  /**
   * Returns an owned binary glTF 2.0 snapshot of the visible authoring scene.
   * Mesh attachments are filtered by the active draw-layer mask; their authored
   * nodes can remain even when the attachments are excluded.
   * Includes supported mesh/material streams, embedded RGBA images, current morph weights,
   * live skin bindings, world-resolved punctual lights and optionally the perspective camera.
   * It neither draws nor changes the scene. Opt in to retained imported ordinary glTF
   * clips with animations:true on the asset-capable entry; playback/mixer state, hidden
   * nodes, runtime physics, particles/splats, shadows, environment, post effects and
   * renderer-specific features are not exported. Unsupported compressed textures,
   * shared instanced morph clips or unrepresentable glTF values throw.
   */
  exportGlb(options: GlbExportOptions = {}): Uint8Array {
    assertEngineLive(this.raw);
    checkOptions("GLB export", options, { camera: true, animations: true } satisfies Keys<GlbExportOptions>);
    const { camera = true, animations = false } = options;
    if (typeof camera !== "boolean") throw new TypeError("`camera` must be a boolean");
    if (typeof animations !== "boolean") throw new TypeError("`animations` must be a boolean");
    assertEngineLive(this.raw);
    return animations ? this.raw.export_scene_glb_with_animations(camera) : this.raw.export_scene_glb(camera);
  }

  /**
   * Returns an owned GLB of the visible static triangle branch, preserving
   * placement with transform-only ancestors. Draw-layer filtering applies.
   * Rejects unsupported active draws or exceeded native work limits; does not
   * render or mutate the source. Required maxBytes (0..64 MiB) caps the complete
   * result, not all intermediate writer allocations.
   */
  exportGlbBranch(nodeId: NodeId, maxBytes: number): Uint8Array {
    assertEngineLive(this.raw);
    if (!Number.isSafeInteger(nodeId) || nodeId < 0 || nodeId > 0xffffffff) {
      throw new RangeError("`nodeId` must be an unsigned 32-bit integer");
    }
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0 || maxBytes > 64 * 1024 * 1024) {
      throw new RangeError("`maxBytes` must be a whole number of bytes from 0 to 64 MiB");
    }
    const raw = this.raw.export_scene_glb_branch(nodeId, maxBytes);
    assertEngineLive(this.raw);
    const view = localTypedView(raw, "Uint8Array");
    if (!view || !isOrdinaryArrayBuffer(view.buffer) || view.byteLength === 0 ||
        view.byteLength > maxBytes) {
      throw new Error("invalid bounded branch GLB result");
    }
    return new Uint8Array(view);
  }

  /**
   * Replaces the scene and camera with a canonical `tria::serialize` JSON document.
   * Ids of earlier nodes, geometries, textures, materials, lights and shaders are no longer
   * valid. Runtime-only particle emitters and splat clouds are discarded too. An unsuccessful
   * import keeps the previous scene and effects. `scene.ids()` and `scene.find()` give the new
   * ids. Returns the number of nodes.
   */
  importSceneJson(json: string): number {
    const count = this.raw.import_scene_json(json);
    // A custom-up or vertical imported camera cannot continue a Y-up orbit.
    // The native import stops it; release the accompanying DOM listeners too.
    if (!this.raw.camera_controls_active()) this.camera.endOrbit();
    return count;
  }

  /** Encodes the latest CPU render at the current size into a PNG byte buffer. */
  exportPng(): Uint8Array {
    return this.raw.export_png();
  }

  /** Returns live engine telemetry metrics. */
  telemetry(): EngineTelemetry {
    return JSON.parse(this.raw.telemetry_json()) as EngineTelemetry;
  }

  /** Ends controls and loops of this engine and frees its memory. */
  dispose(): void {
    if (this.lifetime.disposed) return;
    this.lifetime.disposed = true;
    for (const loop of [...this.loops]) loop.stop();
    this.camera.endOrbit();
    this.raw.free();
  }
}
