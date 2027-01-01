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
  | "icosahedron"
  | "tetrahedron"
  | "octahedron"
  | "dodecahedron"
  | "disc"
  | "ring"
  | "rounded_box"
  | "torus_knot"
  | "point";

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
  /** Position of the camera. */
  eye: Vec3Tuple;
  /** Point that it looks at. */
  target: Vec3Tuple;
  /** World-up direction; nonzero and not parallel to the view. Default: as before, +Y initially. */
  up?: Vec3Tuple;
  /** Vertical field of view in radians. Default: as before, 0.9 at first. */
  fovY?: number;
  /** Nothing nearer is drawn. Default: as before, 0.1 at first. */
  near?: number;
  /** Nothing farther is drawn. Default: as before, 250 at first. */
  far?: number;
}

/** Explicit symmetric orthographic camera setup. All fields are required. */
export interface OrthographicCameraOptions {
  /** Position of the camera. */
  eye: Vec3Tuple;
  /** Point that it looks at; must differ from the eye. */
  target: Vec3Tuple;
  /** Nonzero world-up direction, not parallel to the view. */
  up: Vec3Tuple;
  /** Positive horizontal half-extent in view-space units. */
  xMag: number;
  /** Positive vertical half-extent in view-space units. */
  yMag: number;
  /** Nonnegative near clipping distance. */
  near: number;
  /** Far clipping distance, strictly farther than near. */
  far: number;
}

/** Explicit fixed-eye orthographic view-space bounds. All fields are required. */
export interface OrthographicBoundsOptions {
  /** Position of the camera. */
  eye: Vec3Tuple;
  /** Look-at point; must differ from the eye. */
  target: Vec3Tuple;
  /** Authored nonzero world-up direction, not parallel to the view. */
  up: Vec3Tuple;
  /** Left view-space coordinate, strictly smaller than right. */
  left: number;
  /** Right view-space coordinate, strictly larger than left. */
  right: number;
  /** Bottom view-space coordinate, strictly smaller than top. */
  bottom: number;
  /** Top view-space coordinate, strictly larger than bottom. */
  top: number;
  /** Nonnegative near clipping distance. */
  near: number;
  /** Far clipping distance, strictly farther than near. */
  far: number;
}

/** Column-major 4x4 matrix. */
export type Mat4 = Float32Array;

/** Numbers of a mesh stream. A typed array of the right kind is not converted. */
export type NumberList = Float32Array | Uint32Array | Uint16Array | readonly number[];

/** A node of the scene, returned by {@link Scene}. Ids are never used again after a removal. */
export type NodeId = number;
/** A newly authored unskinned subtree and its original-to-copy ID mapping. */
export interface SubtreeCopy {
  /** Fresh node ID of the copied root. */
  readonly root: NodeId;
  /** Original-to-copy pairs in original depth-first order, independent of engine state. */
  readonly mapping: ReadonlyMap<NodeId, NodeId>;
}
/** A live rigid body in this engine, as returned by `engine.physics.add…`. */
export type BodyId = number;
/** Hit returned by the physics world, independent of rendering and visibility. */
export interface PhysicsRaycastHit {
  /** A live physics body, not a scene node. */
  bodyId: BodyId;
  /** World-space distance from the origin in length units, regardless of direction magnitude. */
  distance: number;
  /** World-space position of intersection (the origin for zero-distance overlaps). */
  point: Vec3Tuple;
  /** Unit world-space normal; cast from outside the collider for a surface intersection. */
  normal: Vec3Tuple;
}

/** A live constraint between two rigid bodies in this engine. */
export type JointId = number;
/** A mesh, returned by {@link Geometries}. */
export type GeometryId = number;
/** A material, returned by {@link Materials}. */
export type MaterialId = number;
/** An image, returned by {@link Textures}. */
export type TextureId = number;
/** A directional, point, spot or rect light, returned by {@link Lights}. */
export type LightId = number;

/** How indices form shapes: 3 for a triangle, 2 for a line, 1 for a point. */
export type Topology = "triangles" | "lines" | "points";

/** A mesh in flat lists. */
export interface GeometryOptions {
  /** `x, y, z` of each vertex. */
  positions: NumberList;
  /** Vertices of each shape, counted from 0. Default `0, 1, 2, ...`. Triangles turn counter-clockwise. */
  indices?: NumberList;
  /** `x, y, z` of each vertex. Computed for triangles when left out, smooth where they share vertices. */
  normals?: NumberList;
  /** `u, v` of each vertex, from the top left of the image. */
  uvs?: NumberList;
  /** Second `u, v` of each vertex, which built-in materials do not read. */
  uvs1?: NumberList;
  /** Linear `r, g, b` or `r, g, b, a` of each vertex, multiplied with the material's color. */
  colors?: NumberList;
  /** `x, y, z` and the side, 1 or -1, of each vertex, for normal maps and anisotropy. */
  tangents?: NumberList;
  /** Default `"triangles"`. */
  topology?: Topology;
}

/** Deliberately bounded Web text profile for caller-owned standalone simple TrueType glyf. */
export interface TextGeometryOptions {
  /** Em size in world units, from 0.01 through 100 (default 1). */
  size?: number;
  /** Planar zero, or 0.00001 through size (default 0.2). */
  depth?: number;
  /** Reserved; only zero is supported (no bevel). */
  bevelSize?: number;
  /** Reserved; only zero is supported (no bevel). */
  bevelSegments?: number;
  /** Complete represented mesh payload limit in bytes, 1 through 16 MiB. */
  maxBytes?: number;
}

/** Independent snapshot of a geometry's stored local position and index streams. */
export interface GeometryMeshSnapshot {
  /** Flat xyz values in vertex order; a mutable, caller-owned copy. */
  readonly positions: Float32Array;
  /** Explicit indices in their original stored order; a mutable, caller-owned copy. */
  readonly indices: Uint32Array;
  /** How the indices form shapes. */
  readonly topology: Topology;
}

/** Owned snapshot of the represented stored attributes of an ordinary static local geometry. */
export interface GeometryAttributeSnapshot extends GeometryMeshSnapshot {
  /** Flat xyz stored normals in vertex order, including zero or authored non-unit values. */
  readonly normals: Float32Array;
  /** Flat primary sampling UVs (not necessarily authored UV0 on an imported geometry). */
  readonly uvs: Float32Array;
  /** Flat stored secondary UV1, or null if absent. */
  readonly uvs1: Float32Array | null;
  /** Flat complementary authored UV0 retained when imported primary sampling uses UV1, or null. */
  readonly sourceUv0: Float32Array | null;
  /** Flat stored linear RGBA vertex colors, or null if absent. */
  readonly colors: Float32Array | null;
  /** Flat stored tangent xyz and handedness, or null if absent. */
  readonly tangents: Float32Array | null;
}

/** Bounded, independent snapshot of an interval of stored index items. */
export interface GeometryIndexRange {
  /** How the complete authored index list groups its items into shapes. */
  readonly topology: Topology;
  /** Total number of stored vertices, whether referenced by this range or not. */
  readonly vertexCount: number;
  /** Number of stored index items in the complete geometry. */
  readonly totalIndexCount: number;
  /** Zero-based offset of the first selected index item. */
  readonly firstIndex: number;
  /** Selected explicit indices in stored order; a mutable, caller-owned copy. */
  readonly indices: Uint32Array;
}

/** One represented stored static local vertex stream for a bounded owned range read. */
export type GeometryVertexAttribute =
  "positions" | "normals" | "uvs" | "uvs1" | "sourceUv0" | "colors" | "tangents";

/** Owned closest point on one stored static indexed triangle surface. */
export interface GeometryClosestSurfacePoint {
  /** Triangle ordinal in the original stored index buffer. */
  readonly triangle: number;
  /** Euclidean distance in the supplied query's local or explicit world units. */
  readonly distance: number;
  /** Closest position in those same units; caller-owned independent tuple. */
  readonly position: Vec3Tuple;
  /** Three original stored vertex indices in occurrence order, not rewound. */
  readonly vertices: readonly [number, number, number];
  /** Barycentric weights in that original vertex order; caller-owned independent tuple. */
  readonly barycentric: Vec3Tuple;
}

/** Size of a geometry. */
export interface GeometryInfo {
  /** Number of vertices. */
  vertices: number;
  /** Number of indices, 3 for a triangle, 2 for a line, 1 for a point. */
  indices: number;
  /** Box around the mesh in its own space, `null` for one without vertices. */
  bounds: Bounds | null;
}

/** An axis-aligned box. */
export interface Bounds {
  /** Smallest x, y and z. */
  min: Vec3Tuple;
  /** Largest x, y and z. */
  max: Vec3Tuple;
  /** Middle. */
  center: Vec3Tuple;
  /** Length along x, y and z. */
  size: Vec3Tuple;
}

/** How a texture is sampled. */
export interface TextureOptions {
  /**
   * `"srgb"` for colors, `"linear"` for numbers: normal, metallic-roughness and occlusion
   * maps. Default `"srgb"`.
   */
  colorSpace?: "srgb" | "linear";
  /** What is left and right of the image. Default `"repeat"`. */
  wrapU?: "repeat" | "mirror" | "clamp";
  /** What is above and below the image. Default `"repeat"`. */
  wrapV?: "repeat" | "mirror" | "clamp";
  /**
   * Default `"linear"`: bilinear on the CPU, mipmapped on the GPU.
   * `"nearest"` samples the closest texel at mip level zero on both.
   */
  filter?: "linear" | "nearest";
}

/** Optional edits to the wrapping/filter of an existing texture; omission keeps the current value. */
export type TextureSamplingOptions = Pick<TextureOptions, "wrapU" | "wrapV" | "filter">;

/** Opt-in transport bounds for standalone textures.load(). */
export interface TextureTransportOptions {
  /** Cancels before upload; late results of non-abortable bitmap decoding are closed and ignored. */
  signal?: AbortSignal;
  /** Actual fetched source bytes before image decoding, 0–64 MiB. Default 64 MiB when opting in. */
  maxSourceBytes?: number;
}

/** Pixels in memory. `ImageData` fits. */
export interface PixelSource {
  /** Pixels in a row. */
  width: number;
  /** Number of rows. */
  height: number;
  /** Red, green, blue and alpha of each pixel, top row first, not premultiplied. */
  data: Uint8Array | Uint8ClampedArray;
}

/**
 * Independent snapshot of a decoded texture's original, stored level-zero
 * pixels and sampler/color settings. Not filtered or read back from the GPU.
 */
export interface TexturePixelSnapshot extends Readonly<Required<TextureOptions>> {
  /** Stored pixel width. */
  readonly width: number;
  /** Stored pixel height. */
  readonly height: number;
  /** Mutable caller-owned RGBA8 bytes, top row first. */
  readonly data: Uint8Array;
  /** An explicitly authored level-zero linear GPU sampler, distinct from the ordinary linear policy. */
  readonly linearLevelZero: boolean;
}

/**
 * Independent top-first decoded level-zero rectangle and its stored texture
 * metadata. Data is tightly packed, unpremultiplied RGBA8, not GPU readback.
 */
export interface TexturePixelRegion extends Readonly<Required<TextureOptions>> {
  /** Stored texture width and height, not the rectangle dimensions. */
  readonly textureWidth: number;
  /** Stored level-zero texture height in texels, not the rectangle height. */
  readonly textureHeight: number;
  /** Zero-based top-left rectangle coordinates in the stored image. */
  readonly x: number;
  /** Zero-based top-left row of the rectangle in the stored image. */
  readonly y: number;
  /** Positive rectangle width and height. */
  readonly width: number;
  /** Positive rectangle height in texels. */
  readonly height: number;
  /** Mutable caller-owned RGBA8 bytes in consecutive selected rows. */
  readonly data: Uint8Array;
  /** An explicitly authored level-zero linear GPU sampler, distinct from the ordinary linear policy. */
  readonly linearLevelZero: boolean;
}

/**
 * Independent constant-size snapshot of the current stored texture metadata.
 * It does not contain texels or describe a GPU allocation or device support.
 */
export interface TextureMetadata extends Readonly<Required<TextureOptions>> {
  /** Stored level-zero width in texels. */
  readonly width: number;
  /** Stored level-zero height in texels. */
  readonly height: number;
  /** An explicitly authored level-zero linear GPU sampler, distinct from ordinary linear sampling. */
  readonly linearLevelZero: boolean;
  /** Number of stored mip levels, including level zero; not GPU-generated levels. */
  readonly storedMipLevels: number;
  /** Full theoretical chain count for the stored dimensions, including level zero. */
  readonly maxMipLevels: number;
  /** Stored decoded or block-compressed byte family, independent of the color-space tag. */
  readonly storageFormat: "rgba8" | "bc7-rgba" | "etc2-rgba8" | "astc-4x4-rgba";
  /** Exact common decoded alpha byte (0–255), or null for varying or unknown/compressed alpha. */
  readonly constantAlphaByte: number | null;
}

/** An authored material texture slot, in material-use snapshot order. */
export type TextureMaterialSlot =
  | "texture"
  | "normalTexture"
  | "metallicRoughnessTexture"
  | "occlusionTexture"
  | "emissiveTexture"
  | "matcapTexture";

/** An independent observation of one registered material's use of a texture view. */
export interface TextureMaterialUse {
  /** Live registered material ID. */
  readonly materialId: MaterialId;
  /** Authored slots referencing this exact texture view, in fixed order. */
  readonly slots: readonly TextureMaterialSlot[];
}

/**
 * An image that a browser can draw, or pixels.
 * A caller-owned VideoFrame is read at its displayed size and is not closed by Tria.
 */
export type ImageSource =
  | PixelSource
  | ImageBitmap
  | HTMLImageElement
  | HTMLCanvasElement
  | OffscreenCanvas
  | HTMLVideoElement
  | VideoFrame;

/** Moves, turns and scales the UVs before an image is read. */
export interface UvTransform {
  /** Default `[0, 0]`. */
  offset?: readonly [number, number];
  /** Default `[1, 1]`. */
  scale?: readonly [number, number];
  /** Radians, counter-clockwise. Default 0. */
  rotation?: number;
}

/**
 * How light meets a surface.
 *
 * - `"standard"`: metallic-roughness. `"physical"`: the same with energy-preserving rough diffuse.
 * - `"unlit"`: the base color, without lights and tone mapping.
 * - `{ toon: 3 }`: light in 1 to 255 flat bands.
 * - `"matcap"`: light painted into `matcapTexture`.
 * - `"normal"`, `"depth"`: shows the normal or the depth as a color.
 * - `{ shader }`: a shader of `engine.shaderGraph`.
 */
export type ShadingModel =
  | "standard"
  | "physical"
  | "unlit"
  | "matcap"
  | "normal"
  | "depth"
  | ToonModel
  | ShaderModel;

/** Light in flat bands, as in a cartoon. */
export interface ToonModel {
  /** Bright levels above black, 1 to 255. */
  readonly toon: number;
}

/** A shader in place of the built-in ones. */
export interface ShaderModel {
  /** Id from `engine.shaderGraph.compilePreset()`. */
  readonly shader: number;
}

/** How bright light is brought into the range of the screen. */
export type ToneMap = "reinhard" | "aces" | "agx" | "cineon" | "neutral" | "linear";

/** Image effects. Everything is off at first. */
export interface PostProcessOptions {
  /** Default `"reinhard"`. */
  toneMap?: ToneMap;
  /** Brightness multiplier, above 0, default 1. */
  exposure?: number;
  /** Glow around bright pixels. */
  bloomEnabled?: boolean;
  /** Brightness where the glow starts, default 1. */
  bloomThreshold?: number;
  /** Default 0.25. */
  bloomIntensity?: number;
  /** Ambient occlusion in creases. */
  ssaoEnabled?: boolean;
  /** In world units, default 0.5. */
  ssaoRadius?: number;
  /** Default 0.025. */
  ssaoBias?: number;
  /** Default 1. */
  ssaoIntensity?: number;
  /** Depth of field. */
  dofEnabled?: boolean;
  /** Distance of the sharp plane along the view in world units, default 10. */
  dofFocusDistance?: number;
  /** Blur radius of a point far away, as a share of the image height. Default 0.02. */
  dofAperture?: number;
  /** Largest blur radius, 0 to 0.1 of the image height, default 0.03. */
  dofMaxBlur?: number;
  /** Blur along the movement of the camera. */
  motionBlurEnabled?: boolean;
  /** Share of the frame time that the shutter is open, 0 to 1, default 0.5. */
  motionBlurShutter?: number;
  /** Outline of selected nodes in pixels, 0 to 16, default 2. See `scene.setSelected()`. */
  outlineWidth?: number;
  /** Default orange. */
  outlineColor?: RgbTuple | RgbaTuple;
  /** Color of outlined parts behind other objects, opacity 0 for none. Default pale blue. */
  outlineHiddenColor?: RgbTuple | RgbaTuple;
  /** 0 to 1, default 0. */
  filmGrain?: number;
  /** Corner darkening, 0 to 1, default 0. */
  vignette?: number;
  /** Color fringes towards the edges, default 0. */
  chromaticAberration?: number;
  /** Edge smoothing. */
  fxaaEnabled?: boolean;
  /** Temporal edge smoothing, WebGPU only. */
  taaEnabled?: boolean;
  /** Share of the frames before, default 0.85. */
  taaBlend?: number;
  /** Screen-space reflections, WebGPU only. */
  ssrEnabled?: boolean;
  /** Default 0.55. */
  ssrIntensity?: number;
  /** Longest reflected ray in world units, default 16. */
  ssrMaxDistance?: number;
  /** Light shafts in fog, WebGPU only. */
  volumetricFogEnabled?: boolean;
  /** Default 0.04. */
  volumetricFogDensity?: number;
  /** Forward scattering, -0.95 to 0.95, default 0.55. */
  volumetricFogAnisotropy?: number;
}

/** What a width or size counts: pixels at any distance, or world units, which look smaller far away. */
export type SizeUnit = "pixels" | "world";

/** Width and dashes of a mesh of lines. */
export interface LineStyle {
  /** Above 0, default 1. The scale of the node does not change it. */
  width?: number;
  /** Unit of `width`, default `"pixels"`. */
  units?: SizeUnit;
  /** Length of a dash in world units, default 0 for a solid line. */
  dash?: number;
  /** Length of the gap after each dash in world units, default 0. */
  gap?: number;
  /** World units by which the pattern has moved on, default 0. Change it to let the dashes walk. */
  dashOffset?: number;
}

/** Size and placement of a sprite, or of every point of a mesh of points. */
export interface PointStyle {
  /** Width and height, or one number for both. Above 0, default `[1, 1]`. World sizes follow the scale of the node. */
  size?: number | readonly [number, number];
  /** Unit of `size`, default `"world"`. */
  units?: SizeUnit;
  /** Counter-clockwise turn on the screen in radians, default 0. */
  rotation?: number;
  /** Place in the image that lies on the point, default `[0.5, 0.5]`. `[0.5, 1]` is the middle of the lower edge. */
  anchor?: readonly [number, number];
}

/** Every setting of a material. Colors are linear, see {@link rgb}. */
export interface MaterialOptions {
  /** Color and opacity, 0 to 1. Three numbers mean opaque. Default `[1, 1, 1, 1]`. */
  baseColor?: RgbTuple | RgbaTuple;
  /** 0 to 1, default 0. */
  metallic?: number;
  /** 0 is a mirror, 1 is chalk. Default 0.55. */
  roughness?: number;
  /** Light that the surface gives off, default black. */
  emissive?: RgbTuple;
  /** Multiplies `emissive`, default 1. */
  emissiveStrength?: number;
  /** Same as the shading model `"unlit"`, default false. */
  unlit?: boolean;
  /** Color image, multiplied with `baseColor`. */
  texture?: TextureId | null;
  /** Cuts out pixels with less opacity than this, 0 to 1. Default `null`, off. */
  alphaCutoff?: number | null;
  /** Mix with what is behind, even at full opacity. Below that it happens anyway. Default false. */
  blend?: boolean;
  /** Tangent-space normal map, linear. */
  normalTexture?: TextureId | null;
  /** Finite signed normal map XY scale, default 1. Negative reverses XY; zero disables. */
  normalScale?: number;
  /** Roughness in green and metallic in blue, linear, as in glTF. */
  metallicRoughnessTexture?: TextureId | null;
  /** Ambient occlusion in red, linear. */
  occlusionTexture?: TextureId | null;
  /** 0 to 1, default 1. */
  occlusionStrength?: number;
  /** Color image, multiplied with `emissive`. */
  emissiveTexture?: TextureId | null;
  /** UVs of `texture`. */
  baseColorUv?: UvTransform;
  /** UVs of `normalTexture`. */
  normalUv?: UvTransform;
  /** UVs of `metallicRoughnessTexture`. */
  metallicRoughnessUv?: UvTransform;
  /** UVs of `occlusionTexture`. */
  occlusionUv?: UvTransform;
  /** UVs of `emissiveTexture`. */
  emissiveUv?: UvTransform;
  /** Coat of varnish, 0 to 1, default 0. */
  clearcoat?: number;
  /** 0 to 1, default 0. */
  clearcoatRoughness?: number;
  /** Shine of cloth, default black, off. */
  sheenColor?: RgbTuple;
  /** 0 to 1, default 0. */
  sheenRoughness?: number;
  /** Colors of a thin film, 0 to 1, default 0. */
  iridescence?: number;
  /** Refraction of the film, 1 or more, default 1.3. */
  iridescenceIor?: number;
  /** Thickness of the film in nanometers, default 400. */
  iridescenceThickness?: number;
  /** Refraction of the material: 0 for legacy specular-glossiness, otherwise 1 or more, default 1.5. */
  ior?: number;
  /** Strength of the reflection of non-metals, 0 to 1, default 1. */
  specular?: number;
  /** Tint of that reflection seen head-on, default white. */
  specularColor?: RgbTuple;
  /** Stretches highlights as on brushed metal, 0 to 1, default 0. */
  anisotropy?: number;
  /** Direction of the stretch, radians from the tangent, default 0. */
  anisotropyRotation?: number;
  /** Lets light through as glass does, 0 to 1, default 0. */
  transmission?: number;
  /** Picture of a lit ball for the shading model `"matcap"`. */
  matcapTexture?: TextureId | null;
  /** Draw back faces, default false. */
  doubleSided?: boolean;
  /** Default `"standard"`, or `"physical"` for a new material with clearcoat or iridescence. */
  shadingModel?: ShadingModel;
  /**
   * Width and dashes when a mesh of lines has the material, such as one of `geometries.edges()`.
   * These lines ignore lights, fog and shadows. Default `null`, one pixel wide.
   */
  line?: LineStyle | null;
  /**
   * Turns the primitive `"point"` into a sprite, and gives the points of a mesh a size. Each one
   * shows `texture`, faces the camera and ignores lights, fog and shadows. Default `null`, one pixel.
   */
  point?: PointStyle | null;
}

/** A material as the engine holds it, with every setting. */
export type MaterialValues = {
  readonly [K in keyof MaterialOptions]-?: K extends `${string}Uv`
    ? Readonly<Required<UvTransform>>
    : K extends "baseColor"
      ? RgbaTuple
      : K extends "line"
        ? Readonly<Required<LineStyle>> | null
        : K extends "point"
          ? Readonly<Required<PointStyle> & Record<"size", readonly [number, number]>> | null
          : Exclude<MaterialOptions[K], undefined>;
};

/** A light that shines from the same direction everywhere, next to the sun. It casts no shadow. */
export interface DirectionalLightOptions {
  /** From surfaces towards the light, as for `setSun()`. Must not be zero. */
  direction: Vec3Tuple;
  /** Linear color, default white. */
  color?: RgbTuple;
  /** Multiplies `color`, default 1. */
  intensity?: number;
  /**
   * Follow this node, along its -Z axis. Overrides direction. The light goes with it.
   * To detach in an update, use null; the current world direction stays unless supplied.
   */
  node?: NodeId | null;
}

/** Settings of a shadow. */
export interface LightShadowOptions {
  /** Nothing nearer to the light casts a shadow, so a lamp does not block itself. Default 0.1. */
  near?: number;
  /** Raise it when a surface shades itself in stripes. World units, default 0. */
  bias?: number;
}

/** What point and spot lights share. */
interface LocalLightOptions {
  /** Position in the world. */
  position: Vec3Tuple;
  /** Linear color. */
  color: RgbTuple;
  /** Brightness at one unit of distance. */
  intensity: number;
  /** The light ends at this distance, above 0. */
  range: number;
  /** Cast shadows. At most 2 point and 4 spot lights can. Default false. */
  castShadow?: boolean | LightShadowOptions;
  /**
   * Follow this node, along its -Z axis. Overrides position and direction. The light goes with it.
   * To detach in an update, use null; the current world pose stays except for supplied fields.
   */
  node?: NodeId | null;
}

/** Point light configuration. */
export interface PointLightOptions extends LocalLightOptions {}

/** Spot light configuration. */
export interface SpotLightOptions extends LocalLightOptions {
  /** Direction in which it shines. */
  direction: Vec3Tuple;
  /** Half-angle of full light in radians. */
  innerAngle: number;
  /** Half-angle where the light ends, at least `innerAngle` and at most PI. */
  outerAngle: number;
}

/** A glowing rectangle, like a window. It shines along its -Z axis and casts no shadow. */
export interface RectLightOptions {
  /** Center in the world. */
  position: Vec3Tuple;
  /** Default: no rotation, so it shines along -Z. */
  rotation?: QuatTuple;
  /** Linear color, default white. */
  color?: RgbTuple;
  /** Brightness of the surface, so a larger one gives more light. Default 1. */
  intensity?: number;
  /** Default 1. */
  width?: number;
  /** Default 1. */
  height?: number;
  /**
   * Follow this node. Overrides position and rotation. The light goes with it.
   * To detach in an update, use null; the current world pose stays except for supplied fields.
   */
  node?: NodeId | null;
}

/**
 * Current world-resolved values of a regular light. These are copied snapshots,
 * not attachment, shadow ownership or special sun settings. A node with a
 * collapsed basis retains the last pose under the existing native rules.
 */
export type LightValues =
  | Readonly<{
    /** Directional light. */
    kind: "directional";
  } & Required<Omit<DirectionalLightOptions, "node">>>
  | Readonly<{
    /** Point light. */
    kind: "point";
  } & Required<Omit<PointLightOptions, "node" | "castShadow">>>
  | Readonly<{
    /** Spot light. */
    kind: "spot";
  } & Required<Omit<SpotLightOptions, "node" | "castShadow">>>
  | Readonly<{
    /** Rectangular area light. */
    kind: "rect";
  } & Required<Omit<RectLightOptions, "node">>>;

/**
 * Owned authored binding of one regular light. This excludes the special sun
 * and does not evaluate any node's world pose or shadow camera.
 */
export type LightBinding = Readonly<{
  /** SDK ID of the followed node, or null for an unattached light. */
  node: NodeId | null;
  /** Stored point/spot shadow settings before renderer adjustment, or null. */
  shadow: Readonly<{
    /** Authored positive near plane before renderer adjustment. */
    near: number;
    /** Authored nonnegative depth bias (including signed zero). */
    bias: number;
  }> | null;
}>;

/** Packed equirectangular linear RGB HDR image, top row toward +Y. */
export interface HdrEnvironmentPixels {
  /** Positive width, at most 4096. */
  width: number;
  /** Positive height, at most 4096; at most 4 Mi pixels together. */
  height: number;
  /** Exactly width * height * 3 finite, nonnegative linear values, at most 65504. */
  data: Float32Array;
}

/** Image-based lighting settings for adopting an HDR environment. */
export interface HdrEnvironmentOptions {
  /** Finite nonnegative global intensity multiplier. Default 1. */
  intensity?: number;
}

/** Light from sky and ground. Image based lighting replaces it. */
export interface HemisphereLightOptions {
  /** Linear color from above. */
  skyColor: RgbTuple;
  /** Linear color from below. */
  groundColor: RgbTuple;
  /** Default 1. */
  intensity?: number;
}

/** Cascaded shadow maps of the sun. */
export interface SunShadowOptions {
  /** 1 to 4 maps, near to far. Default 4. */
  cascades?: number;
  /** Texels on a side of each map, 16 or more. Shadows of other lights use it too. Default 1024. */
  resolution?: number;
  /** No sun shadows beyond this distance from the camera. Default 120. */
  maxDistance?: number;
  /** 0 for cascades of equal depth, 1 for more detail near the camera. Default 0.65. */
  lambda?: number;
  /** Raise it against stripes on lit surfaces. Default 0.0015. */
  depthBias?: number;
  /** The same along the normal. Default 0.02. */
  normalBias?: number;
}

/** Rotation order of Euler angles, as in three.js. */
export type EulerOrder = "XYZ" | "YXZ" | "ZXY" | "ZYX" | "YZX" | "XZY";

/** Place of a new node. */
export interface NodeOptions {
  /** Node above it. Default: none, at the top of the scene. */
  parent?: NodeId | null;
  /** Default `[0, 0, 0]`. */
  position?: Vec3Tuple;
  /** Quaternion, default no rotation. */
  rotation?: QuatTuple;
  /** Angles in radians in the order XYZ, in place of `rotation`. */
  euler?: Vec3Tuple;
  /** One number for all axes, or three. Default 1. */
  scale?: number | Vec3Tuple;
  /** Default true. */
  visible?: boolean;
}

/** Part of a node in shadows. */
export interface NodeShadowOptions {
  /** Darken other things, default true. */
  cast?: boolean;
  /** Get darkened by other things, default true. */
  receive?: boolean;
}

/** Local transform of a node. */
export interface NodeTransform {
  /** Position. */
  position: Vec3Tuple;
  /** Quaternion. */
  rotation: QuatTuple;
  /** Size along each axis. */
  scale: Vec3Tuple;
}

/**
 * Owned selected authored local transforms, in the order requested.
 * Each record is compatible with Scene.updateTransformsBatch().
 */
export interface NodeTransformBatch {
  /** Copied ordered node IDs, including repeated IDs. */
  readonly ids: Uint32Array;
  /** Ten authored float32 values per ID: position xyz, rotation xyzw, scale xyz. */
  readonly transforms: Float32Array;
}

/**
 * Current copied node values. IDs belong to the engine and resource kind;
 * the returned arrays/matrix do not borrow its scene.
 */
export interface NodeValues {
  /** This node's ID. */
  readonly id: NodeId;
  /** Node name, which need not be unique. */
  readonly name: string;
  /** Parent ID, or null for a root. */
  readonly parent: NodeId | null;
  /** Direct children in scene order. */
  readonly children: readonly NodeId[];
  /** Local position, rotation and scale. */
  readonly transform: Readonly<NodeTransform>;
  /** Copied column-major node-to-world matrix. */
  readonly worldMatrix: Mat4;
  /** This node's own visibility switch. */
  readonly visible: boolean;
  /** This node and all its ancestors have their visibility switches on; not camera or material visibility. */
  readonly visibleInHierarchy: boolean;
  /** Native cast and receive shadow switches. */
  readonly shadows: Readonly<Required<NodeShadowOptions>>;
  /** Geometry IDs, one for each part of the mesh; empty for a group. */
  readonly geometries: readonly GeometryId[];
  /** Material IDs, one for each part of the mesh; empty for a group. */
  readonly materials: readonly MaterialId[];
}

/** One owned authored draw attachment. Fields are independent of render visibility. */
export interface NodePartBinding {
  /** Original zero-based index in the node's authored draw-attachment order. */
  readonly partIndex: number;
  /** Current registered geometry ID for this attachment. */
  readonly geometryId: GeometryId;
  /** Current registered material ID for this attachment. */
  readonly materialId: MaterialId;
  /** Authored unsigned 32-bit draw-layer mask, including zero or the high bit. */
  readonly layerMask: number;
}

/** One owned reverse attachment to a registered geometry or material. */
export interface NodeResourceUse {
  /** Current registered node ID. */
  readonly nodeId: NodeId;
  /** The zero-based index in that node's authored attachment order. */
  readonly partIndex: number;
  /** Authored unsigned 32-bit draw-layer mask, including zero or the high bit. */
  readonly layerMask: number;
}

/** Owned authored visibility record, independent of rendered visibility. */
export interface NodeVisibility {
  /** Current node ID. */
  readonly id: NodeId;
  /** Actual parent ID (possibly outside the selected subtree), or null for a root. */
  readonly parent: NodeId | null;
  /** This node's own visibility switch. */
  readonly visible: boolean;
  /** This node and every authored ancestor are switched on. */
  readonly visibleInHierarchy: boolean;
}

/** One owned authored hierarchy record, independent of posed or rendered state. */
export interface NodeHierarchyRow {
  /** Current registered node ID. */
  readonly id: NodeId;
  /** Actual parent ID, including an outside parent of the selected root. */
  readonly parent: NodeId | null;
  /** Direct children in authored order, among the returned rows. */
  readonly children: readonly NodeId[];
  /** The authored node name; empty and duplicate names are valid. */
  readonly name: string;
  /** Owned authored local position, quaternion and scale. */
  readonly transform: Readonly<NodeTransform>;
  /** Owned column-major authored forward world matrix. */
  readonly worldMatrix: Mat4;
  /** This node's own visibility switch. */
  readonly visible: boolean;
  /** This node and every authored ancestor are switched on. */
  readonly visibleInHierarchy: boolean;
}

/** Choices for exporting the current visible authoring scene as a GLB snapshot. */
export interface GlbExportOptions {
  /** Include the engine's active perspective camera. Default true. */
  camera?: boolean;
  /** Include retained imported ordinary glTF clips (asset-capable entry only). Default false. */
  animations?: boolean;
}

/** Place and choices of a loaded model. The node options go to its root. */
export interface ModelOptions extends NodeOptions {
  /** Name of the root node. Default `"model"`, or the file name after `load()`. */
  name?: string;
  /**
   * Authored glTF material variant by zero-based source ordinal. Unmapped
   * primitives retain their core material; undefined selects no variant.
   * Choosing another variant requires a new import.
   */
  materialVariant?: number;
  /**
   * Explicitly authored glTF scene by zero-based source ordinal, with core
   * materials. Omission uses the original default/first/implicit behavior.
   * Cannot be combined with materialVariant; a document without authored
   * scenes has no explicit ordinal. Selection occurs only on import.
   */
  sceneOrdinal?: number;
  /**
   * Add the file's lights. Its first directional light becomes the sun; removing
   * it restores the previous live sun. An explicit setSun or clearSun overrides
   * imported suns. Default true.
   */
  lights?: boolean;
}

/** Placement of a caller-owned static OBJ model. No glTF lights or variants. */
export interface ObjModelOptions extends NodeOptions {
  /** Name of the root node. Default `"model"`. */
  name?: string;
}

/** Bytes of a file. */
export type FileData = ArrayBuffer | Uint8Array;

/** Copied metadata from an explicitly loaded standalone gzip SPZ v3 cloud. */
export interface SpzV3Metadata {
  /** Number of Gaussian splats in the successfully decoded cloud. */
  readonly count: number;
  /** Version of the admitted standalone SPZ file, always 3. */
  readonly version: 3;
  /** Original source flag only; does not select an antialiasing renderer mode. */
  readonly antialiased: boolean;
}

/**
 * Finds the files that a `.gltf` names. `null` omits bytes; required resources fail in the native importer.
 * Admitted bytes are copied before dependency progress is reported. Keep the returned byte range
 * unchanged until that dependency is reported complete (or the load settles without progress).
 * The completed dependency's scratch storage may then be reused.
 */
export type FileResolver = (uri: string) => FileData | null | Promise<FileData | null>;

/** Actual transport bytes and completed unique external dependencies, before native adoption. */
export interface AssetTransferProgress {
  /** Transfer phase; import is the last notification before synchronous native adoption. */
  phase: "source" | "dependencies" | "import";
  /** Actual admitted source bytes read, or UTF-8 bytes for supplied JSON text. */
  sourceBytes: number;
  /** Cumulative admitted bytes read or returned across unique external dependencies. */
  dependencyBytes: number;
  /** Completed unique dependency resolutions, including null results from custom resolvers. */
  resourcesCompleted: number;
  /** Total unique external dependencies after native manifest discovery, otherwise zero. */
  resourcesTotal: number;
  /** Literal dependency URI, when reporting work on one resource. */
  uri?: string;
}

/** Optional transport bounds for models.load() and models.loadGltf(). */
export interface AssetTransportOptions {
  /** Abort the async transfer before native adoption. A custom resolver owns its own I/O. */
  signal?: AbortSignal;
  /** Synchronous pre-adoption notification. Throwing aborts the operation. */
  onProgress?: (progress: AssetTransferProgress) => void;
  /** Actual source bytes (UTF-8 for JSON text), 0–64 MiB. Default 64 MiB. */
  maxSourceBytes?: number;
  /** Actual returned/read external bytes in aggregate, 0–128 MiB. Default 128 MiB. */
  maxDependencyBytes?: number;
  /** Actual bytes per unique external resource, 0–128 MiB. Default dependency budget. */
  maxResourceBytes?: number;
  /** Unique literal external dependency count, 0–500,000. Default 500,000. */
  maxResources?: number;
  /** Maximum concurrent external resource reads/resolver calls, 1–32. Default 4. */
  concurrency?: number;
}

/** Authored glTF perspective metadata, not the active engine camera. */
export interface AuthoredPerspectiveCamera {
  /** Projection discriminator. */
  readonly kind: "perspective";
  /** Authored vertical field of view in radians. */
  readonly yfov: number;
  /** Authored positive near clipping distance. */
  readonly znear: number;
  /** Authored fixed aspect ratio, or null when absent. */
  readonly aspectRatio: number | null;
  /** Authored far clipping distance, or null for an infinite projection. */
  readonly zfar: number | null;
}

/** Authored glTF orthographic metadata, including signed half-extents. */
export interface AuthoredOrthographicCamera {
  /** Projection discriminator. */
  readonly kind: "orthographic";
  /** Authored signed horizontal half-extent. */
  readonly xmag: number;
  /** Authored signed vertical half-extent. */
  readonly ymag: number;
  /** Authored nonnegative near clipping distance (signed zero is retained). */
  readonly znear: number;
  /** Authored far clipping distance. */
  readonly zfar: number;
}

/** One camera definition in the original glTF camera array. */
export interface AuthoredCameraDefinition {
  /** Zero-based source camera ordinal. */
  readonly index: number;
  /** Authored name or null when absent; empty and duplicate names are retained. */
  readonly name: string | null;
  /** Projection metadata, without synthesized defaults. */
  readonly projection: AuthoredPerspectiveCamera | AuthoredOrthographicCamera;
}

/** One camera reference in the original glTF source node array. */
export interface AuthoredCameraBinding {
  /** Zero-based source node ordinal (not an engine ID). */
  readonly sourceNode: number;
  /** Zero-based authored camera definition ordinal. */
  readonly cameraIndex: number;
  /** Live associated engine node ID, or null if excluded or retired. */
  readonly nodeId: NodeId | null;
}

/** Owned ordered camera definitions and surviving source associations. */
export interface AuthoredCameraSnapshot {
  /** All retained definitions, including unused and shared cameras. */
  readonly definitions: readonly AuthoredCameraDefinition[];
  /** Original source references in source-node order. */
  readonly bindings: readonly AuthoredCameraBinding[];
}

/** An animation of a model. */
export interface ClipInfo {
  /** Name in the file, possibly empty. */
  name: string;
  /** Length in seconds. */
  duration: number;
}

/** A read-only owned snapshot of one retained model animation action. */
export interface ModelAnimationAction {
  /** Original clip ordinal in the loaded file. */
  readonly clipIndex: number;
  /** Mapped playback clock in seconds; pingpong keeps a two-duration phase. */
  readonly time: number;
  /** Current folded/clamped clip sample time in seconds (represented Float32). */
  readonly sampleTime: number;
  /** Original native clip duration in seconds, independent of the cached clips array. */
  readonly duration: number;
  /** Stored playback speed; negative values run backward and zero pauses. */
  readonly speed: number;
  /** Loop policy of this retained action. */
  readonly loop: "once" | "repeat" | "pingpong";
  /** Stored fade weight in [0, 1], not a normalized effective layer influence. */
  readonly weight: number;
  /** Target fade weight: 1 for the incoming action, 0 for an outgoing action. */
  readonly targetWeight: 0 | 1;
  /** Whether this action's clock or weight still moves according to the mixer. */
  readonly moving: boolean;
  /** Whether this is the primary action exposed by the existing playback getters. */
  readonly primary: boolean;
}

/** How a clip plays. */
export interface PlayOptions {
  /** After the end: start over, stay there, or go back and forth. Default `"repeat"`. */
  loop?: "repeat" | "once" | "pingpong";
  /** 1 as authored, 2 twice as fast, negative backwards, 0 stands still. Default 1. */
  speed?: number;
  /** Finite starting clock in seconds, clamped or wrapped according to loop. Default 0. */
  time?: number;
  /** Seconds in which this clip replaces the one that plays. Default 0. */
  fade?: number;
}

/** The perspective camera as it is now; use `camera.getUp()` for its world-up vector. */
export type CameraState = Readonly<Required<Omit<CameraOptions, "up">>>;

/** An owned snapshot of the active symmetric orthographic camera. */
export type OrthographicCameraState = Readonly<OrthographicCameraOptions>;

/** Owned exact authored bounds of the active orthographic camera, symmetric or asymmetric. */
export type OrthographicBoundsState = Readonly<OrthographicBoundsOptions>;

/** Contained, nonempty, top-left-origin physical engine pixel rectangle. */
export interface CameraViewRegion {
  /** Nonnegative integer horizontal offset from the left of the engine viewport. */
  readonly x: number;
  /** Nonnegative integer vertical offset from the top of the engine viewport. */
  readonly y: number;
  /** Positive integer width in physical pixels. */
  readonly width: number;
  /** Positive integer height in physical pixels. */
  readonly height: number;
}

/** Owned, separate column-major Float32 matrices of one unjittered camera view. */
export interface CameraViewMatrices {
  /** World-to-view matrix of the active camera, unchanged by cropping. */
  readonly view: Mat4;
  /** View-to-clip projection with right-handed WebGPU depth in [0, 1]. */
  readonly projection: Mat4;
  /** Projection multiplied by view, for transforming world points to clip coordinates. */
  readonly viewProjection: Mat4;
}

/** World-space ray through the active camera, independent of scene geometry. */
export interface CameraRay {
  /** Origin on the camera's near clipping plane (not its eye). */
  origin: Vec3Tuple;
  /** Unit world-space direction through the view. */
  direction: Vec3Tuple;
}

/** A world point in the picture. */
export interface ScreenPoint {
  /** Pixels from the left. */
  x: number;
  /** Pixels from the top. */
  y: number;
  /** 0 at the near plane, 1 at the far plane. */
  depth: number;
  /** Whether it is inside the picture. Something in front may still cover it. */
  visible: boolean;
}

/** Mouse, pen and touch control of the camera. */
export interface OrbitOptions {
  /** Seconds until about two thirds of a movement is done, 0 for no inertia. Default 0.08. */
  smoothing?: number;
  /** Turns per second while nobody touches the view. Default 0. */
  autoRotate?: number;
  /** `"screen"` slides in the image plane, `"ground"` over the ground as on a map. Default `"screen"`. */
  pan?: "screen" | "ground" | false;
  /** Zoom with the wheel or two fingers, towards the pointer. Default true. */
  zoom?: boolean;
  /** Turn by dragging. Default true. */
  rotate?: boolean;
  /** Smallest distance to the target. Default 0.001. */
  minDistance?: number;
  /** Largest distance to the target. Default: no limit. */
  maxDistance?: number;
  /** Lowest elevation in radians. 0 keeps the camera above the target. Default: straight below the target. */
  minElevation?: number;
  /** Highest elevation in radians. Default: straight above the target. */
  maxElevation?: number;
}

/** What {@link EngineBase.animate} needs besides the callback. */
export interface AnimateOptions<Engine> {
  /**
   * Drawn after each callback, a `GpuRenderer` for example. Freeing a `GpuRenderer`
   * immediately ends its loops. A custom renderer's `"freed"` state is polled before
   * the next frame. Without a renderer the callback draws.
   */
  renderer?: FrameRenderer<Engine>;
}

/** Something that draws an engine. */
export interface FrameRenderer<Engine> {
  /** Draws the scene with its camera. */
  render(engine: Engine): unknown;
  /** `"freed"` ends the loop before the next frame. SDK GPU renderers stop immediately. */
  readonly state?: string;
}

/** Raycast pick hit returned by `TriaEngine.pick()`. */
export interface PickResult {
  /** The node that was hit. */
  nodeId: NodeId;
  /** Distance from the camera's near plane in world units. */
  distance: number;
  /** World position of the hit. */
  position: Vec3Tuple;
  /** Texture coordinates there. */
  uv: readonly [number, number];
  /** Number of the triangle in its mesh. */
  triangle: number;
}

/** One nearest geometric triangle on a retained draw of `TriaEngine.pickDrawHits()`. */
export interface DrawPickResult {
  /** Live scene node. Multiple retained attachments can have this same ID. */
  nodeId: NodeId;
  /** Snapshot-local retained draw ordinal, not a persistent resource ID. */
  draw: number;
  /** Nonnegative distance in world units from the supplied ray origin. */
  distance: number;
  /** Owned world position on the current posed source geometry. */
  position: Vec3Tuple;
  /** Owned interpolated source UV before material transforms. */
  uv: readonly [number, number];
  /** Original local triangle ordinal in this draw's mesh. */
  triangle: number;
}

/** A draw hit with original indexed vertices and current posed-triangle weights. */
export interface DrawSurfacePickResult extends DrawPickResult {
  /** Owned triplet of original stored vertex indices in triangle index-buffer order. */
  vertices: readonly [number, number, number];
  /** Owned barycentric weights on the current posed triangle in the same index order. */
  barycentric: readonly [number, number, number];
}

/** A triangle of the source mesh. */
export interface TrianglePixelPrimitive {
  /** Source mesh triangle. */
  kind: "triangle";
  /** Original local triangle ordinal. */
  index: number;
}

/** A triangle expanded for a styled line or sprite in this viewport. */
export interface FlatPixelPrimitive {
  /** Viewport-expanded geometry. */
  kind: "flatTriangle";
  /** Snapshot-local ordinal, not an index into the source line or point mesh. */
  index: number;
}

/** Geometry selected by `TriaEngine.pickPixel()`. */
export type PixelPickPrimitive = TrianglePixelPrimitive | FlatPixelPrimitive;

/** Nearest geometrically covered pixel. Alpha and shading are not tested. */
export interface PixelPickResult {
  /** Live scene node that covers the pixel. */
  nodeId: NodeId;
  /** Selected source or viewport-expanded triangle. */
  primitive: PixelPickPrimitive;
  /** World position on the raster geometry, possibly off the source line or point. */
  position: Vec3Tuple;
  /** Unjittered WebGPU depth in [0, 1), smaller is nearer. Not a world distance. */
  depth: number;
  /** Perspective-correct UV; transformed texture coordinates for flat geometry. */
  uv: readonly [number, number];
}

/** Owned geometric raw indexed point hit from `TriaEngine.pickRawPointPixel()`. */
export interface RawPointPixelPickResult {
  /** Live scene node containing the point. */
  nodeId: NodeId;
  /** Snapshot-local retained draw ordinal, not a persistent resource ID. */
  draw: number;
  /** Original occurrence ordinal in the source index stream. */
  occurrence: number;
  /** Original stored vertex index at that occurrence. */
  vertex: number;
  /** Unjittered WebGPU depth in [0, 1), not a world-space distance. */
  depth: number;
  /** Owned current posed world position of the point itself. */
  position: Vec3Tuple;
  /** Owned original vertex UV before material transforms. */
  uv: readonly [number, number];
}

/** Arbitrary finite world-space ray for `pickRawRay()`, `pickDrawHits()` and `pickDrawSurfaceHits()`. */
export interface WorldRay {
  /** World origin; a camera ray starts on its near plane instead of the eye. */
  origin: Vec3Tuple;
  /** Finite nonzero direction; the native query normalizes it. */
  direction: Vec3Tuple;
}

/** Explicit finite world-unit closest-pair query bounds. */
export interface RawRayPickOptions {
  /** Inclusive maximum nonnegative separation from a source primitive. */
  radius: number;
  /** Inclusive nonnegative forward distance from the supplied ray origin. */
  near: number;
  /** Inclusive finite forward distance, at least near. */
  far: number;
}

/** One original indexed point occurrence, including repeated vertex indices. */
export interface RawRayPointPrimitive {
  /** Point occurrence tag. */
  kind: "point";
  /** Zero-based occurrence in the original index stream. */
  occurrence: number;
  /** Original vertex index. */
  vertex: number;
}

/** One original indexed line segment in its authored endpoint order. */
export interface RawRayLinePrimitive {
  /** Line segment tag. */
  kind: "line";
  /** Zero-based pair ordinal in the original index stream. */
  segment: number;
  /** The two original vertex indices in authored order. */
  vertices: readonly [number, number];
  /** Closed fraction along the segment from the first endpoint to the second. */
  fraction: number;
}

/** Owned closest-pair hit on a retained unstyled indexed line or point. */
export interface RawRayPickResult {
  /** Live source scene node. */
  nodeId: NodeId;
  /** Original retained draw ordinal in this query's extracted snapshot. */
  draw: number;
  /** Original source primitive and index identity. */
  primitive: RawRayPointPrimitive | RawRayLinePrimitive;
  /** Posed world position on the source primitive, not the ray. */
  position: Vec3Tuple;
  /** Original source UV before material transforms. */
  uv: readonly [number, number];
  /** Distance from the supplied ray origin to the closest bounded ray point. */
  rayDistance: number;
  /** World-space separation between the closest source and ray points. */
  separation: number;
}

/** Structured telemetry snapshot returned by `TriaEngine.telemetry()`. */
export interface EngineTelemetry {
  /** Version of the engine. */
  version: string;
  /** Frames drawn so far. */
  frame_count: number;
  /** Width of the picture in pixels. */
  width: number;
  /** Height of the picture in pixels. */
  height: number;
  /** Nodes in the scene, groups included. */
  nodes: number;
  /** Meshes inside the view in the last frame. */
  draws: number;
  /** Triangles of those meshes. */
  triangles: number;
  /** Bodies in the simulation. */
  physics_bodies: number;
  /** Live particles of all emitters. */
  active_particles: number;
  /** Loaded splats. */
  splats: number;
  /** Compiled shaders. */
  shaders: number;
}

/** Graphics API of a `GpuRenderer`. */
export type GpuBackend = "webgpu" | "webgl2";

/** Life cycle of a `GpuRenderer`. */
export type GpuRendererState = "ready" | "lost" | "restoring" | "freed";

/** Choices fixed when a `GpuRenderer` is created. */
export interface GpuRendererOptions {
  /** `"auto"` tries WebGPU first and then WebGL2. The others force one. Default `"auto"`. */
  backend?: "auto" | GpuBackend;
  /** Samples per pixel on WebGPU. WebGL2 always draws with 1. Default 4. */
  samples?: 1 | 4;
  /**
   * Side of a shadow map over the whole scene that only the GPU draws, for scenes without
   * `enableCsm()`. Default 0, no such map: `enableCsm()` gives the same shadows as `render()`.
   * Positive sizes below 16 use 16 texels, matching the physical GPU map.
   */
  shadowMapSize?: number;
  /** Bring a lost device back without being asked. Default true. */
  autoRestore?: boolean;
  /** The GPU device or context is gone. Called once per loss. */
  onLost?: (error: Error) => void;
  /** The renderer draws again after a loss. */
  onRestored?: () => void;
}

/** Work of one frame, returned by `GpuRenderer.render()`. */
export interface GpuStats {
  /** Meshes drawn. */
  instances: number;
  /** Triangles before clipping. */
  triangles: number;
  /** Draw calls. Equal meshes with one material share one. */
  drawCalls: number;
  /** Draw calls of all shadow maps. */
  shadowDrawCalls: number;
  /** Meshes in GPU memory. */
  residentMeshes: number;
  /** Textures in GPU memory. */
  residentTextures: number;
}
