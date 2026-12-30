#![doc = include_str!("../README.md")]

mod additive_blend;
#[cfg(not(target_arch = "wasm32"))]
mod anisotropy_maps;
mod background;
mod baked_lightmap;
mod cache;
#[cfg(not(target_arch = "wasm32"))]
mod clearcoat_factors;
#[cfg(not(target_arch = "wasm32"))]
mod depth_capture;
mod depth_only;
#[cfg(not(target_arch = "wasm32"))]
mod diffuse_roughness;
mod display_capture;
#[cfg(not(target_arch = "wasm32"))]
mod display_lut;
#[cfg(not(target_arch = "wasm32"))]
mod display_viewport;
mod draw_upload;
mod effects;
#[cfg(not(target_arch = "wasm32"))]
mod flat_shading;
mod gpu;
mod ibl;
#[cfg(not(target_arch = "wasm32"))]
mod ibl_occlusion;
#[cfg(not(target_arch = "wasm32"))]
mod lighting_yaw;
mod material_groups;
mod opacity_map;
mod pipeline;
mod post_groups;
mod presenter;
mod scene;
mod screen_refraction;
mod shader_compose;
#[cfg(not(target_arch = "wasm32"))]
mod sheen_maps;
#[cfg(not(target_arch = "wasm32"))]
mod specular_maps;
mod transient;
#[cfg(not(target_arch = "wasm32"))]
mod vertex_displacement;
#[cfg(not(target_arch = "wasm32"))]
mod view_depth_fog;
#[cfg(not(target_arch = "wasm32"))]
mod world_clip;

#[cfg(feature = "demo")]
pub mod demo;

#[cfg(all(target_arch = "wasm32", feature = "demo"))]
mod web;

#[cfg(not(target_arch = "wasm32"))]
pub use additive_blend::GpuAdditiveBlendError;
#[cfg(not(target_arch = "wasm32"))]
pub use anisotropy_maps::{GpuAnisotropyMapsError, GpuDrawAnisotropyMap};
#[cfg(not(target_arch = "wasm32"))]
pub use background::GpuEnvironmentBackgroundYawError;
pub use background::{
    GpuEnvironmentBackgroundFallback, GpuEnvironmentBackgroundStatus, GpuNativeRenderProfileStatus,
};
#[cfg(not(target_arch = "wasm32"))]
pub use baked_lightmap::{GpuBakedLightmap, GpuBakedLightmapFallback, GpuBakedLightmapStatus};
#[cfg(not(target_arch = "wasm32"))]
pub use clearcoat_factors::{GpuClearcoatFactorsError, GpuDrawClearcoatFactors};
#[cfg(not(target_arch = "wasm32"))]
pub use depth_capture::{GpuDepthCapture, GpuDepthCaptureError};
#[cfg(not(target_arch = "wasm32"))]
pub use depth_only::GpuDepthOnlyError;
#[cfg(not(target_arch = "wasm32"))]
pub use diffuse_roughness::{
    GpuDiffuseRoughnessError, GpuDiffuseRoughnessMap, GpuDrawDiffuseRoughness,
};
pub use display_capture::GpuDisplayCaptureError;
#[cfg(not(target_arch = "wasm32"))]
pub use display_capture::{GpuDisplayCapture, GpuDisplayMap};
#[cfg(not(target_arch = "wasm32"))]
pub use flat_shading::{GpuDrawFlatShading, GpuFlatShadingError};
pub use gpu::{GpuError, Options, Renderer, Stats};
#[cfg(not(target_arch = "wasm32"))]
pub use ibl_occlusion::GpuIblOcclusionError;
#[cfg(not(target_arch = "wasm32"))]
pub use lighting_yaw::GpuEnvironmentLightingYawError;
#[cfg(not(target_arch = "wasm32"))]
pub use opacity_map::{GpuDrawOpacityMask, GpuOpacityMaskError};
#[cfg(not(target_arch = "wasm32"))]
pub use screen_refraction::GpuScreenRefractionAbsorptionError;
pub use screen_refraction::{GpuScreenRefractionFallback, GpuScreenRefractionStatus};
#[cfg(not(target_arch = "wasm32"))]
mod readback;
#[cfg(not(target_arch = "wasm32"))]
pub use display_lut::GpuDisplayColorLutError;
#[cfg(not(target_arch = "wasm32"))]
pub use display_viewport::GpuDisplayViewportError;
pub use presenter::Presenter;
#[cfg(not(target_arch = "wasm32"))]
pub use readback::RenderedImage;
pub use shader_compose::{RenderTier, compose_csm_wgsl, compose_pbr_wgsl, compose_post_wgsl};
#[cfg(not(target_arch = "wasm32"))]
pub use sheen_maps::{GpuDrawSheenMaps, GpuSheenMap, GpuSheenMapsError};
#[cfg(not(target_arch = "wasm32"))]
pub use specular_maps::{GpuDrawSpecularMaps, GpuSpecularMap, GpuSpecularMapsError};
#[cfg(not(target_arch = "wasm32"))]
pub use vertex_displacement::{
    GpuDisplacementMapError, GpuDisplacementMapUv, GpuDrawDisplacementMap,
};
#[cfg(not(target_arch = "wasm32"))]
pub use view_depth_fog::{GpuDrawViewDepthFog, GpuViewDepthFogError, GpuViewDepthFogProfile};
pub use wgpu;
#[cfg(not(target_arch = "wasm32"))]
pub use world_clip::{GpuClipKeep, GpuDrawClipVolume, GpuWorldClipPlane, GpuWorldClipVolumeError};

pub mod gpu_types_v4;
pub mod gpu_types_v5;
pub mod gpu_types_v6;
