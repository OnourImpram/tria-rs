//! Resource-aware render planning and deterministic CPU reference rasterization.
mod graph;
mod software;
mod world;
pub use graph::{
    AccessMode, CompiledGraph, Lifetime, PassId, RenderGraph, RenderGraphError, RenderPass,
    ResourceId,
};
pub use software::{RasterVertex, SoftwareFramebuffer};

pub use world::{RenderNode, RenderWorld, WorldExtractError};

mod bands;
mod compare;
mod culling;
mod error;
mod flat;
mod frame;
mod ibl;
mod ibl_occlusion;
pub use ibl_occlusion::CpuIblOcclusionError;
mod vertex_displacement;
pub use vertex_displacement::{
    CpuDisplacementMapError, CpuDisplacementMapUv, CpuDrawDisplacementMap,
};
mod png;
mod shared;
mod store;
pub use compare::ImageDiff;
pub use error::{FieldIssue, FrameError, SubtreeCloneError};
pub use flat::{FlatVertex, LineStyle, PointStyle, SizeUnit};
mod flat_shading;
pub use flat_shading::CpuFlatShadingError;
mod frustum_culling;
pub use frustum_culling::CpuFrustumCullReport;
mod local_light_lists;
pub use local_light_lists::CpuLocalLightCullReport;
mod scanline_spans;
pub use scanline_spans::CpuScanlineSpanReport;
mod punctual_lighting;
pub use frame::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CsmSettings, CustomShaderSource,
    DebugLineBatch, DebugLineVertex, Draw, DrawSurfacePick, EnvironmentMap, Frame, FramePicker,
    IblData, Material, NodeBinding, NodeShadows, ParticleBatch, ParticleInstance,
    ParticlePixelPick, PerspectiveTransparencySortFallback, PerspectiveTransparencySortStatus,
    Pick, PickPrimitive, PixelPick, PostProcessConfig, RawPointPixelPick, ShaderHandle,
    ShadingModel, SkinPalette, SplatBatch, SplatRecord, Stage, Sun, Texture, TextureFilter,
};
pub use ibl::{EnvironmentCube, split_sum_table};
pub use png::encode_png;
pub use punctual_lighting::{CpuPunctualLight, CpuPunctualLightingError};
pub use shared::SharedBuffer;
pub use store::{Handle, Store};
mod effects;
mod post;
mod raster;
mod raw_ray;
pub use raster::FramePixelPicker;
pub use raw_ray::{RawRayPick, RawRayPickSettings, RawRayPrimitive};
mod world_clip;
pub use world_clip::{
    CpuClipKeep, CpuDrawClipPlane, CpuDrawClipVolume, CpuWorldClipError, CpuWorldClipPlane,
    CpuWorldClipVolumeError,
};
mod baked_lightmap;
#[doc(hidden)]
pub use baked_lightmap::validate_baked_lightmaps;
pub use baked_lightmap::{CpuBakedLightmap, CpuBakedLightmapError, CpuBakedLightmapUv};
mod depth_only;
pub use depth_only::CpuDepthOnlyError;
mod depth_offset;
pub use depth_offset::{CpuDepthOffsetError, CpuDrawDepthOffset};
mod additive_blend;
pub use additive_blend::CpuAdditiveBlendError;
mod opacity_mask;
pub use opacity_mask::{CpuDrawOpacityMask, CpuOpacityMaskError, CpuOpacityMaskUv};
mod bump_map;
pub use bump_map::{CpuBumpMapError, CpuBumpMapUv, CpuDrawBumpMap};
mod object_normal_map;
pub use object_normal_map::{
    CpuDrawObjectNormalMap, CpuObjectNormalMapError, CpuObjectNormalMapUv,
};
mod toon_gradient;
pub use toon_gradient::{CpuDrawToonGradient, CpuToonGradientError};
mod classic_direct;
pub use classic_direct::{
    CpuClassicDirectError, CpuClassicDirectProfile, CpuDrawClassicDirectLighting,
};
mod view_depth_fog;
pub use view_depth_fog::{CpuDrawViewDepthFog, CpuViewDepthFogError, CpuViewDepthFogProfile};
mod clearcoat_map;
pub use clearcoat_map::{
    CpuClearcoatMap, CpuClearcoatMapError, CpuClearcoatMapSlot, CpuClearcoatMapUv,
    CpuDrawClearcoatMaps,
};
mod clearcoat_normal_map;
pub use clearcoat_normal_map::{
    CpuClearcoatNormalMapError, CpuClearcoatNormalMapUv, CpuDrawClearcoatNormalMap,
};
mod anisotropy_map;
pub use anisotropy_map::{CpuAnisotropyMapError, CpuAnisotropyMapUv, CpuDrawAnisotropyMap};
mod sheen_map;
pub use sheen_map::{
    CpuDrawSheenMaps, CpuSheenMap, CpuSheenMapError, CpuSheenMapSlot, CpuSheenMapUv,
};
mod specular_map;
pub use specular_map::{
    CpuDrawSpecularMaps, CpuSpecularMap, CpuSpecularMapError, CpuSpecularMapSlot, CpuSpecularMapUv,
};
mod iridescence_map;
pub use iridescence_map::{
    CpuDrawIridescenceMaps, CpuIridescenceMap, CpuIridescenceMapError, CpuIridescenceMapSlot,
    CpuIridescenceMapUv, CpuIridescenceThicknessMap,
};
mod diffuse_roughness;
pub use diffuse_roughness::{
    CpuDiffuseRoughnessError, CpuDiffuseRoughnessMap, CpuDiffuseRoughnessMapUv,
    CpuDrawDiffuseRoughness,
};
mod background;
#[doc(hidden)]
pub use background::{BackgroundAdmission, BackgroundSourceInfo, background_admission};
pub use background::{
    ENVIRONMENT_BACKGROUND_MAX_TEXTURE_BYTES, EnvironmentBackground, EnvironmentBackgroundFallback,
    EnvironmentBackgroundStatus, NativeRenderProfile, NativeRenderProfileStatus,
};
mod environment_yaw;
pub use environment_yaw::{CpuEnvironmentYaw, CpuEnvironmentYawError, CpuYawBackground};
mod refraction;
pub use refraction::{
    SCREEN_REFRACTION_MAX_SNAPSHOT_BYTES, ScreenRefractionAbsorptionError,
    ScreenRefractionFallback, ScreenRefractionSettings, ScreenRefractionStatus,
};
#[doc(hidden)]
pub use refraction::{ScreenRefractionAdmission, screen_refraction_admission};
mod surface;
pub use effects::{Effect, EffectChain};
mod display_lut;
pub use display_lut::{DisplayColorLut, DisplayColorLutError};

mod batch;
pub use batch::render_batch;

mod local_lights;
mod local_shadows;
pub use local_lights::{LightShadow, LightShadowView, RectAreaLight, ShadowedLight};

mod lighting;
pub use lighting::{
    AlphaMode, DirectionalLight, EnvironmentLighting, Fog, HemisphereLight, LightingRig,
    PbrSurface, PointLight, PostProcessV4, SpotLight, TextureTransform, ToneMapMode,
    shade_pbr_surface,
};

mod clustered;
pub use clustered::{
    ClusterGrid, PhysicalMaterialV5, evaluate_eon_diffuse, evaluate_physical_brdf,
};
