#![doc = include_str!("../README.md")]

mod background;
mod baked_lightmap;
mod cache;
mod draw_upload;
mod effects;
mod gpu;
mod ibl;
mod material_groups;
mod pipeline;
mod post_groups;
mod presenter;
mod scene;
mod screen_refraction;
mod shader_compose;
mod transient;

#[cfg(feature = "demo")]
pub mod demo;

#[cfg(all(target_arch = "wasm32", feature = "demo"))]
mod web;

pub use background::{
    GpuEnvironmentBackgroundFallback, GpuEnvironmentBackgroundStatus, GpuNativeRenderProfileStatus,
};
#[cfg(not(target_arch = "wasm32"))]
pub use baked_lightmap::{GpuBakedLightmap, GpuBakedLightmapFallback, GpuBakedLightmapStatus};
pub use gpu::{GpuError, Options, Renderer, Stats};
pub use screen_refraction::{GpuScreenRefractionFallback, GpuScreenRefractionStatus};
#[cfg(not(target_arch = "wasm32"))]
mod readback;
pub use presenter::Presenter;
#[cfg(not(target_arch = "wasm32"))]
pub use readback::RenderedImage;
pub use shader_compose::{RenderTier, compose_csm_wgsl, compose_pbr_wgsl, compose_post_wgsl};
pub use wgpu;

pub mod gpu_types_v4;
pub mod gpu_types_v5;
pub mod gpu_types_v6;
