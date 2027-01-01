//! A portable 3D toolkit. The authoring scene is decoupled from each immutable frame.
//!
//! ```
//! use tria::prelude::*;
//! let mut stage = Stage::default();
//! let id = stage.scene.add_root(Node::new("copper")).unwrap();
//! let mesh = stage.meshes.insert(MeshData::uv_sphere(1., 32, 16).unwrap());
//! let mat = stage.materials.insert(Material {base_color: [0.8, 0.3, 0.09, 1.],
//!     metallic: 0.75, ..Default::default()});
//! stage.attach(id, mesh, mat).unwrap();
//! let eye = Vec3::Z * 4.;
//! let camera = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 1., 1., 0.1, 100.).unwrap();
//! let (view, projection) = (camera.view_matrix().unwrap(), camera.projection_matrix().unwrap());
//! let frame = stage.extract_with_camera(view, projection, eye, true).unwrap();
//! let mut surface = SoftwareFramebuffer::new(128, 128).unwrap();
//! surface.render(&frame).unwrap();
//! assert!(surface.depth()[64 * 128 + 64] < 1.);
//! ```
pub use tria_animation as animation;
#[cfg(feature = "assets")]
pub use tria_assets as assets;
#[cfg(feature = "audio")]
pub use tria_audio as audio;
pub use tria_camera as camera;
#[cfg(feature = "extras")]
pub use tria_extras as extras;
pub use tria_geometry as geometry;
#[cfg(feature = "lod")]
pub use tria_lod as lod;
pub use tria_math as math;
#[cfg(feature = "particles")]
pub use tria_particles as particles;
#[cfg(feature = "physics")]
pub use tria_physics as physics;
pub use tria_render as render;
pub use tria_scene as scene;
#[cfg(feature = "shader")]
pub use tria_shader as shader;
#[cfg(feature = "shadows")]
pub use tria_shadows as shadows;
#[cfg(feature = "splats")]
pub use tria_splats as splats;
#[cfg(feature = "text")]
pub use tria_text as text;

pub mod app;
pub mod export;
pub mod inspect;
mod json;
pub mod mcp;
pub mod serialize;

#[cfg(feature = "assets")]
mod import;
#[cfg(feature = "assets")]
mod imported_camera;
#[cfg(feature = "assets")]
mod motion;
#[cfg(feature = "assets")]
pub use import::{ImportError, Imported};
#[cfg(feature = "assets")]
pub use imported_camera::ImportedCamera;
#[cfg(feature = "assets")]
pub use motion::Motion;

/// Common types for applications. Format-specific APIs remain under `tria::assets`.
pub mod prelude {
    #[cfg(feature = "shader")]
    pub use crate::app::custom_shader_source;
    pub use crate::app::{
        AppConfig, AppError, BuiltScene, GameLoop, InputState, LoopRunner, SceneBuilder,
    };
    #[cfg(feature = "lod")]
    pub use crate::lod::{InstancedBatch, LodGroup, LodLevel, Octree};
    #[cfg(feature = "particles")]
    pub use crate::particles::{EmitterShape, ForceField, ParticleSystem};
    #[cfg(feature = "physics")]
    pub use crate::physics::{PhysicsWorld, RigidBody};
    pub use crate::serialize::{
        SceneDocument, SerializeError, SerializedCamera, SerializedMatcap, SerializedMaterial,
        SerializedNode, SerializedShading, SerializedSun, SerializedTexture,
    };
    #[cfg(feature = "shader")]
    pub use crate::shader::{
        CompiledShader, PbrSurfaceOutput, ShaderError, ShaderGraph, ShaderNode, ShaderNodeId,
    };
    #[cfg(feature = "shadows")]
    pub use crate::shadows::{CsmConfig, ShadowMap};
    #[cfg(feature = "splats")]
    pub use crate::splats::{GaussianSplat, SplatCloud};
    #[cfg(feature = "text")]
    pub use crate::text::{TextError, TextOptions, extrude_text};
    #[cfg(feature = "assets")]
    pub use crate::{Imported, ImportedCamera, Motion};
    pub use crate::{
        animation::{Clip, Mixer, Playback, Skin, Track},
        camera::{
            ArcballControls, CameraRig, CameraShake, CameraView, CubeCamera, CubeFace, FlyControls,
            OrbitControls, OrthographicCamera, PanMode, PerspectiveCamera, PointerControls,
            StereoCamera, StereoEye, TrackballControls,
        },
        geometry::{Aabb, MeshData, MorphTarget, Ray, Solid, Topology, Vertex},
        math::{Color, Euler, EulerOrder, Mat3, Mat4, Quat, Vec2, Vec3, Vec4},
        render::{
            AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuAdditiveBlendError,
            CpuAnisotropyMapError, CpuAnisotropyMapUv, CpuBakedLightmap, CpuBakedLightmapError,
            CpuBakedLightmapUv, CpuBumpMapError, CpuBumpMapUv, CpuClassicDirectError,
            CpuClassicDirectProfile, CpuClearcoatMap, CpuClearcoatMapError, CpuClearcoatMapSlot,
            CpuClearcoatMapUv, CpuClearcoatNormalMapError, CpuClearcoatNormalMapUv, CpuClipKeep,
            CpuDepthOffsetError, CpuDepthOnlyError, CpuDiffuseRoughnessError,
            CpuDiffuseRoughnessMap, CpuDiffuseRoughnessMapUv, CpuDisplacementMapError,
            CpuDisplacementMapUv, CpuDrawAnisotropyMap, CpuDrawBumpMap,
            CpuDrawClassicDirectLighting, CpuDrawClearcoatMaps, CpuDrawClearcoatNormalMap,
            CpuDrawClipPlane, CpuDrawClipVolume, CpuDrawDepthOffset, CpuDrawDiffuseRoughness,
            CpuDrawDisplacementMap, CpuDrawIridescenceMaps, CpuDrawObjectNormalMap,
            CpuDrawOpacityMask, CpuDrawSheenMaps, CpuDrawSpecularMaps, CpuDrawToonGradient,
            CpuDrawViewDepthFog, CpuEnvironmentYaw, CpuEnvironmentYawError, CpuFlatShadingError,
            CpuIblOcclusionError, CpuIridescenceMap, CpuIridescenceMapError, CpuIridescenceMapSlot,
            CpuIridescenceMapUv, CpuIridescenceThicknessMap, CpuObjectNormalMapError,
            CpuObjectNormalMapUv, CpuOpacityMaskError, CpuOpacityMaskUv, CpuSheenMap,
            CpuSheenMapError, CpuSheenMapSlot, CpuSheenMapUv, CpuSpecularMap, CpuSpecularMapError,
            CpuSpecularMapSlot, CpuSpecularMapUv, CpuToonGradientError, CpuViewDepthFogError,
            CpuViewDepthFogProfile, CpuWorldClipError, CpuWorldClipPlane, CpuWorldClipVolumeError,
            CpuYawBackground, CsmSettings, CustomShaderSource, DebugLineBatch, DebugLineVertex,
            DirectionalLight, DisplayColorLut, DisplayColorLutError, Draw, DrawSurfacePick, Effect,
            EffectChain, EnvironmentBackground, EnvironmentBackgroundFallback,
            EnvironmentBackgroundStatus, EnvironmentMap, Fog, Frame, FrameError, FramePixelPicker,
            IblData, LightShadow, LightingRig, LineStyle, Material, NativeRenderProfile,
            NativeRenderProfileStatus, NodeShadows, ParticleBatch, ParticleInstance,
            ParticlePixelPick, Pick, PickPrimitive, PixelPick, PointLight, PointStyle,
            PostProcessConfig, RawPointPixelPick, RawRayPick, RawRayPickSettings, RawRayPrimitive,
            RectAreaLight, SCREEN_REFRACTION_MAX_SNAPSHOT_BYTES, ScreenRefractionAbsorptionError,
            ScreenRefractionFallback, ScreenRefractionSettings, ScreenRefractionStatus,
            ShaderHandle, ShadingModel, SizeUnit, SkinPalette, SoftwareFramebuffer, SplatBatch,
            SplatRecord, SpotLight, Stage, Sun, Texture, TextureFilter, ToneMapMode, render_batch,
        },
        scene::{Node, NodeId, Scene, Transform},
    };
}

/// Compiles and runs the Rust blocks of the guide for coding agents.
#[cfg(doctest)]
#[doc = include_str!("../../../AGENTS.md")]
struct AgentsGuide;
