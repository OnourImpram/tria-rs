//! Multi-pass GPU renderer ownership, `RenderGraph` transient scheduling, submission, and diagnostics.
use std::{
    fmt,
    sync::{Arc, Mutex},
};

use tria_geometry::Topology;
#[cfg(not(target_arch = "wasm32"))]
use tria_render::PerspectiveTransparencySortStatus;
use tria_render::{
    CompiledGraph, Frame, FrameError, NativeRenderProfile, RenderGraphError,
    ScreenRefractionSettings,
};
use wgpu::{Device, Queue, TextureFormat};

#[cfg(not(target_arch = "wasm32"))]
use crate::additive_blend::GpuAdditiveBlendError;
#[cfg(not(target_arch = "wasm32"))]
use crate::anisotropy_maps::{self, GpuAnisotropyMapsError, GpuDrawAnisotropyMap};
#[cfg(not(target_arch = "wasm32"))]
use crate::background::GpuEnvironmentBackgroundYawError;
#[cfg(not(target_arch = "wasm32"))]
use crate::clearcoat_factors::{self, GpuClearcoatFactorsError, GpuDrawClearcoatFactors};
#[cfg(not(target_arch = "wasm32"))]
use crate::depth_capture::{self, GpuDepthCapture, GpuDepthCaptureError};
#[cfg(not(target_arch = "wasm32"))]
use crate::depth_only::GpuDepthOnlyError;
#[cfg(not(target_arch = "wasm32"))]
use crate::diffuse_roughness::{self, GpuDiffuseRoughnessError, GpuDrawDiffuseRoughness};
#[cfg(not(target_arch = "wasm32"))]
use crate::display_capture::{GpuDisplayCapture, GpuDisplayMap};
#[cfg(not(target_arch = "wasm32"))]
use crate::display_viewport::{self, GpuDisplayViewportError};
#[cfg(not(target_arch = "wasm32"))]
use crate::flat_shading::{self, GpuDrawFlatShading, GpuFlatShadingError};
#[cfg(not(target_arch = "wasm32"))]
use crate::ibl_occlusion::{self, GpuIblOcclusionError};
#[cfg(not(target_arch = "wasm32"))]
use crate::lighting_yaw::{self, GpuEnvironmentLightingYawError};
#[cfg(not(target_arch = "wasm32"))]
use crate::opacity_map::{GpuDrawOpacityMask, GpuOpacityMaskError};
#[cfg(not(target_arch = "wasm32"))]
use crate::screen_refraction::GpuScreenRefractionAbsorptionError;
#[cfg(not(target_arch = "wasm32"))]
use crate::sheen_maps::{self, GpuDrawSheenMaps, GpuSheenMapsError};
#[cfg(not(target_arch = "wasm32"))]
use crate::specular_maps::{self, GpuDrawSpecularMaps, GpuSpecularMapsError};
#[cfg(not(target_arch = "wasm32"))]
use crate::vertex_displacement::{self, GpuDisplacementMapError, GpuDrawDisplacementMap};
#[cfg(not(target_arch = "wasm32"))]
use crate::view_depth_fog::{self, GpuDrawViewDepthFog, GpuViewDepthFogError};
#[cfg(not(target_arch = "wasm32"))]
use crate::world_clip::{self, GpuDrawClipVolume, GpuWorldClipVolumeError};

use crate::{
    additive_blend,
    background::{self, GpuEnvironmentBackgroundStatus, GpuNativeRenderProfileStatus},
    baked_lightmap::{self, GpuBakedLightmap, GpuBakedLightmapStatus},
    cache::{Cache, CustomPipelineState, FrameDataStore},
    depth_only,
    display_capture::{self, GpuDisplayCaptureError},
    effects::{EffectInputs, EffectKey, Effects},
    gpu_types_v4::PostUniformV4,
    gpu_types_v6::{FROXEL_GRID_X, FROXEL_GRID_Y, FROXEL_GRID_Z},
    ibl::{IblGpu, LightingYawPlan},
    opacity_map,
    pipeline::{DEPTH_FORMAT, HDR_FORMAT, Pipelines},
    post_groups::PostBindGroups,
    scene::{CustomInstance, OpaqueFaceCull, ParticleInstanceGpu, Prepared},
    screen_refraction::{self, GpuScreenRefractionStatus},
    shader_compose::RenderTier,
    transient::{FrameGraphPlan, GraphKey, PersistentPingPong, TextureClassDesc, TransientPool},
};

#[path = "static_opaque_bundle.rs"]
mod static_opaque_bundle;

/// Device, pipeline and shadow choices fixed when a renderer is created.
#[derive(Clone, Copy, Debug)]
pub struct Options {
    /// Request a fallback adapter, for example Mesa lavapipe in a CI environment.
    pub force_fallback_adapter: bool,
    /// Color and depth sample count. Supported values are 1 and 4.
    pub sample_count: u32,
    /// Side in texels of a shadow map that covers the whole scene, for frames without
    /// [`Frame::csm`] (default 0, no such map). Positive sizes below 16 use 16 texels.
    ///
    /// Shadows of the sun belong to the scene: set `csm` on the stage or the frame, which the
    /// CPU renderer reads too. This option adds a shadow that only the GPU draws, so a frame
    /// without `csm` no longer looks the same on both.
    pub shadow_size: u32,
    /// Force the WebGL2 / GLES 3.00 downlevel shader and data-texture tier even on full
    /// WebGPU/Vulkan/DX12/Metal adapters. Enables deterministic Tier0-vs-Tier1 parity testing.
    pub force_tier1: bool,
}

impl Options {
    // The physical shadow array already has a 16-texel minimum. Normalize
    // once when a renderer consumes options, so all legacy caster-fit and
    // local-shadow math uses the same actual resolution. Zero remains off.
    fn with_effective_shadow_size(mut self) -> Self {
        if self.shadow_size != 0 {
            self.shadow_size = self.shadow_size.max(16);
        }
        self
    }
}

impl Default for Options {
    fn default() -> Self {
        Self {
            force_fallback_adapter: false,
            sample_count: 1,
            shadow_size: 0,
            force_tier1: false,
        }
    }
}

/// Per-frame work submitted to the device. Upload counts exclude uniforms,
/// instance data and built-in fallback textures.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Stats {
    /// Nonempty source draws.
    pub instances: u32,
    /// Triangles submitted in the color pass, before clipping.
    pub triangles: u64,
    /// Color draws after instancing (indexed or raw MASK segments).
    pub color_draws: u32,
    /// Indexed draws in the CSM shadow pass across active cascades, including
    /// casters outside the camera.
    pub shadow_draws: u32,
    /// Mesh uploads this frame, including lazily expanded raw MASK lines.
    pub mesh_uploads: u32,
    /// Texture uploads this frame.
    pub texture_uploads: u32,
    /// Live cached meshes at submission.
    pub resident_meshes: usize,
    /// Live cached textures at submission.
    pub resident_textures: usize,
}

/// Failures detected during setup, validation, presentation or native readback.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuError {
    /// No adapter satisfies the requested surface and fallback constraints.
    AdapterUnavailable,
    /// The adapter could not open a device.
    Device(wgpu::RequestDeviceError),
    /// The native window or browser canvas rejected surface creation.
    CreateSurface(wgpu::CreateSurfaceError),
    /// The surface did not expose a compatible format.
    UnsupportedSurface,
    /// Surface acquisition failed after any recovery attempt.
    Acquire(wgpu::SurfaceError),
    /// Requested sample count is unsupported.
    SampleCount(u32),
    /// Texture dimensions are zero or exceed the device limit.
    Size {
        /// Requested width.
        width: u32,
        /// Requested height.
        height: u32,
        /// Maximum width and height per axis.
        max: u32,
    },
    /// Vertex, index, instance, readback or whole storage binding exceeds the device limit.
    BufferTooLarge {
        /// Required bytes.
        size: u64,
        /// Device limit in bytes.
        max: u64,
    },
    /// An external texture did not match this renderer.
    InvalidTarget,
    /// Invalid portable frame data.
    Frame(FrameError),
    /// Invalid authored explicit baked diffuse irradiance binding.
    BakedLightmap(tria_render::CpuBakedLightmapError),
    /// Invalid or unsupported native display capture request.
    DisplayCapture(GpuDisplayCaptureError),
    /// A frame cannot be mapped to GPU resources.
    InvalidFrame(&'static str),
    /// Render scheduling failed.
    Graph(RenderGraphError),
    /// A graphics API validation, memory or internal error was observed.
    Backend(String),
    /// A lost device requires a new renderer.
    DeviceLost(String),
    /// Native buffer mapping or allocation failed.
    Readback(String),
}

impl fmt::Display for GpuError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::AdapterUnavailable => f.write_str("no compatible WebGPU adapter"),
            Self::Device(error) => write!(f, "device request failed: {error}"),
            Self::CreateSurface(error) => write!(f, "surface creation failed: {error}"),
            Self::UnsupportedSurface => f.write_str("no compatible presentation format"),
            Self::Acquire(error) => write!(f, "frame acquisition failed: {error}"),
            Self::SampleCount(count) => write!(f, "unsupported sample count {count}"),
            Self::Size { width, height, max } => {
                write!(f, "invalid {width}×{height} texture (limit {max} per axis)")
            }
            Self::BufferTooLarge { size, max } => {
                write!(f, "buffer needs {size} bytes (limit {max})")
            }
            Self::InvalidTarget => f.write_str("incompatible color target"),
            Self::Frame(error) => error.fmt(f),
            Self::BakedLightmap(error) => error.fmt(f),
            Self::DisplayCapture(error) => error.fmt(f),
            Self::InvalidFrame(reason) => write!(f, "invalid GPU frame: {reason}"),
            Self::Graph(error) => write!(f, "invalid GPU schedule: {error:?}"),
            Self::Backend(error) => write!(f, "graphics backend error: {error}"),
            Self::DeviceLost(reason) => write!(f, "graphics device lost: {reason}"),
            Self::Readback(error) => write!(f, "GPU readback failed: {error}"),
        }
    }
}

impl std::error::Error for GpuError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Device(e) => Some(e),
            Self::CreateSurface(e) => Some(e),
            Self::Acquire(e) => Some(e),
            Self::Frame(e) => Some(e),
            Self::BakedLightmap(e) => Some(e),
            Self::DisplayCapture(e) => Some(e),
            _ => None,
        }
    }
}

#[derive(Default)]
struct Faults {
    lost: Option<String>,
    backend: Option<String>,
    // A late uncaptured callback may belong to a previous submission.
    // Keep the temporal safety notification even if public diagnostics
    // consume the one-shot backend error before the next frame.
    temporal_backend_fault: bool,
}

impl Faults {
    fn check_device_loss(&self) -> Result<(), GpuError> {
        if let Some(message) = &self.lost {
            return Err(GpuError::DeviceLost(message.clone()));
        }
        Ok(())
    }

    fn take_error(&mut self) -> Result<(), GpuError> {
        self.check_device_loss()?;
        if let Some(message) = self.backend.take() {
            return Err(GpuError::Backend(message));
        }
        Ok(())
    }
}

/// Empty shadow depth layers are cleared to 1, with no submitted caster
/// able to modify them. Keep the authored validation and all light values,
/// but use the existing unshadowed path instead of allocating/clearing maps.
fn omit_empty_shadow_maps(data: &mut Prepared) {
    // The same visible opaque/caster-only streams as the native shadow pass.
    if !data.caster_batches.is_empty()
        || data
            .batches
            .iter()
            .take_while(|batch| !batch.transparent)
            .any(|batch| batch.key.casts)
    {
        return;
    }
    data.cascade_count = 0;
    data.local_shadow_count = 0;
    data.csm.bias_params[3] = 0.0;
    // Only points and spots encode a local shadow index in spot_angles.z.
    // Rect lights use these components for their half-axis and must not change.
    for light in data
        .lights
        .iter_mut()
        .take(data.globals.light_counts[0] as usize)
    {
        light.spot_angles[2] = 0.0;
    }
}

// R54 test-only actual encoder call trace, never a release-path counter.
#[cfg(all(test, not(target_arch = "wasm32")))]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct R54BundleTrace {
    direct: u32,
    created: u32,
    recorded: u32,
    executed: u32,
    serial: u64,
}

/// Reusable multi-pass WebGPU renderer with `RenderGraph` physical transient texture aliasing,
/// 4-cascade CSM, Clustered Forward+, Unified Physical PBR + IBL + GPU Skinning/Morphs,
/// live `tria-shader` pipeline cache, 3D Gaussian Splatting, Particles, and HDR Post-Processing.
pub struct Renderer {
    device: Device,
    queue: Queue,
    adapter: wgpu::AdapterInfo,
    tier: RenderTier,
    hdr_format: TextureFormat,
    effective_samples: u32,
    supports_first_instance: bool,
    format: TextureFormat,
    options: Options,
    pipelines: Pipelines,
    cache: Cache,
    ibl: IblGpu,
    // Fallback 1x1x4 depth array when shadows are disabled
    _dummy_shadow_tex: wgpu::Texture,
    dummy_shadow_view: wgpu::TextureView,
    // Active RenderGraph transient attachment pool (recreated on resolution / pass config change)
    pool: Option<TransientPool>,
    post_groups: PostBindGroups,
    default_plan: FrameGraphPlan,
    // Persistent cross-frame temporal ping-pong histories (Tier 0 TAA & 3D Volumetric Froxels)
    taa_history: Option<PersistentPingPong>,
    froxel_history: Option<PersistentPingPong>,
    effects: Option<Effects>,
    // Cached dynamic bind groups rebuilt when storage buffers or transient pool recreate
    csm_global_group: Option<wgpu::BindGroup>,
    pbr_global_group: Option<wgpu::BindGroup>,
    pbr_draw_group: Option<wgpu::BindGroup>,
    static_unlit_draw_group: Option<wgpu::BindGroup>,
    static_opaque_bundle: static_opaque_bundle::State,
    screen_refraction_pipeline: Option<screen_refraction::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    screen_absorption_pipeline: Option<screen_refraction::Pipeline>,
    background_pipeline: Option<background::Pipeline>,
    baked_lightmap_pipeline: Option<baked_lightmap::Pipeline>,
    opacity_mask_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    clearcoat_factors_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    anisotropy_maps_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    sheen_maps_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    specular_maps_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    diffuse_roughness_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    view_depth_fog_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    world_clip_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    displacement_pipeline: Option<baked_lightmap::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    ibl_occlusion_pipeline: Option<ibl_occlusion::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    flat_shading_pipeline: Option<flat_shading::Pipeline>,
    depth_only_pipeline: Option<depth_only::Pipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    additive_blend_pipeline: Option<wgpu::RenderPipeline>,
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) display_lut_pipeline: Option<crate::display_lut::Pipeline>,
    // Unique per native renderer, not a device/cache address or reused ID.
    #[cfg(not(target_arch = "wasm32"))]
    display_capture_owner: Arc<()>,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r56_background_trace: (u32, u32),
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r55_trace: (u32, u32),
    faults: Arc<Mutex<Faults>>,
    // Native test-only observer/selector: never part of the public SDK or
    // production renderer state. The baseline has no specialized pipeline.
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r44_force_general_unlit: bool,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r44_unlit_draws: u32,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r45_force_general_post: bool,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r45_plain_post_draws: u32,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r46_force_r44_vertex: bool,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r46_static_unlit_draws: u32,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r48_force_all_optional_uniforms: bool,
    // Record bytes immediately after each actual queue write, only tests.
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r48_optional_uniform_writes: Vec<(u8, Vec<u8>)>,
    // Test-only observed native render-pass begins.
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r51_shadow_passes: u32,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r54_force_direct: bool,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r54_trace: R54BundleTrace,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r54_bundle_generation: u64,
    // Retain the platform roots for the complete graphics-device lifetime.
    _adapter: wgpu::Adapter,
    _instance: wgpu::Instance,
}

pub(crate) async fn request_adapter(
    instance: &wgpu::Instance,
    surface: Option<&wgpu::Surface<'_>>,
    options: Options,
) -> Result<wgpu::Adapter, GpuError> {
    if !matches!(options.sample_count, 1 | 4) {
        return Err(GpuError::SampleCount(options.sample_count));
    }
    instance
        .request_adapter(&wgpu::RequestAdapterOptions {
            power_preference: wgpu::PowerPreference::HighPerformance,
            force_fallback_adapter: options.force_fallback_adapter,
            compatible_surface: surface,
        })
        .await
        .ok_or(GpuError::AdapterUnavailable)
}

impl Renderer {
    /// Open a device for sRGB RGBA8 offscreen rendering, without a window.
    pub async fn headless(options: Options) -> Result<Self, GpuError> {
        Self::headless_with_format(options, TextureFormat::Rgba8UnormSrgb).await
    }

    /// Open a renderer targeting 8-bit RGBA or BGRA, with or without an sRGB
    /// format suffix. Plain unorm output receives an explicit sRGB transfer.
    pub async fn headless_with_format(
        options: Options,
        format: TextureFormat,
    ) -> Result<Self, GpuError> {
        if !matches!(
            format.remove_srgb_suffix(),
            TextureFormat::Rgba8Unorm | TextureFormat::Bgra8Unorm
        ) {
            return Err(GpuError::InvalidTarget);
        }
        let instance = wgpu::Instance::new(&wgpu::InstanceDescriptor::from_env_or_default());
        let adapter = request_adapter(&instance, None, options).await?;
        Self::from_adapter(instance, adapter, format, options).await
    }

    pub(crate) async fn from_adapter(
        instance: wgpu::Instance,
        adapter: wgpu::Adapter,
        format: TextureFormat,
        options: Options,
    ) -> Result<Self, GpuError> {
        let options = options.with_effective_shadow_size();
        let adapter_info = adapter.get_info();
        let adapter_limits = adapter.limits();
        let downlevel = adapter.get_downlevel_capabilities();
        let tier = if options.force_tier1
            || adapter_info.backend == wgpu::Backend::Gl
            || adapter_limits.max_storage_buffers_per_shader_stage < 4
        {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        };

        let hdr16_features = adapter.get_texture_format_features(HDR_FORMAT);
        let hdr_filterable = hdr16_features
            .flags
            .contains(wgpu::TextureFormatFeatureFlags::FILTERABLE);
        let hdr_render_blend = hdr16_features.allowed_usages.contains(
            wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::TEXTURE_BINDING,
        ) && hdr16_features.flags.contains(
            wgpu::TextureFormatFeatureFlags::BLENDABLE
                | wgpu::TextureFormatFeatureFlags::FILTERABLE,
        );
        let hdr_format = if hdr_render_blend {
            HDR_FORMAT
        } else {
            TextureFormat::Rgba8Unorm
        };

        let effective_samples = if tier == RenderTier::WebGl2Downlevel {
            1
        } else {
            options.sample_count
        };

        let default_plan = FrameGraphPlan::build(GraphKey {
            width: 64,
            height: 64,
            sample_count: effective_samples,
            hdr_format,
            screen_refraction: false,
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: false,
            shadow_res: options.shadow_size.max(16),
            shadows_enabled: options.shadow_size > 0,
            shadow_layers: 4,
            ssao_enabled: false,
            ssr_enabled: false,
            volumetric_fog_enabled: false,
            taa_enabled: false,
            bloom_enabled: false,
            fxaa_enabled: false,
            effects: EffectKey::default(),
        })
        .map_err(GpuError::Graph)?;

        if effective_samples > 1 {
            for target in [hdr_format, DEPTH_FORMAT] {
                if !adapter
                    .get_texture_format_features(target)
                    .flags
                    .sample_count_supported(effective_samples)
                {
                    return Err(GpuError::SampleCount(effective_samples));
                }
            }
        }
        let limits = match tier {
            RenderTier::WebGpuFull => wgpu::Limits::default().using_resolution(adapter_limits),
            RenderTier::WebGl2Downlevel => adapter_limits,
        };
        // Native regression fixtures can request deliberately constrained device limits.
        #[cfg(all(test, not(target_arch = "wasm32")))]
        let limits = constrained_limit_tests::constrain(limits);
        let anisotropy_clamp = if downlevel
            .flags
            .contains(wgpu::DownlevelFlags::ANISOTROPIC_FILTERING)
        {
            8
        } else {
            1
        };
        let supports_first_instance = tier == RenderTier::WebGpuFull
            && downlevel.flags.contains(wgpu::DownlevelFlags::BASE_VERTEX);

        let optional_compression = wgpu::Features::TEXTURE_COMPRESSION_BC
            | wgpu::Features::TEXTURE_COMPRESSION_ETC2
            | wgpu::Features::TEXTURE_COMPRESSION_ASTC;
        let required_features = adapter.features() & optional_compression;

        let (device, queue) = adapter
            .request_device(
                &wgpu::DeviceDescriptor {
                    label: Some("Tria device"),
                    required_features,
                    required_limits: limits,
                    ..Default::default()
                },
                None,
            )
            .await
            .map_err(GpuError::Device)?;
        if options.shadow_size > 0 {
            check_extent(&device, options.shadow_size, options.shadow_size)?;
        }
        let faults = Arc::new(Mutex::new(Faults::default()));
        let backend = Arc::downgrade(&faults);
        device.on_uncaptured_error(Box::new(move |e| {
            if let Some(backend) = backend.upgrade()
                && let Ok(mut f) = backend.lock()
            {
                f.backend.get_or_insert_with(|| e.to_string());
                f.temporal_backend_fault = true;
            }
        }));
        #[cfg(not(target_arch = "wasm32"))]
        {
            let lost = faults.clone();
            device.set_device_lost_callback(move |reason, details| {
                if let Ok(mut f) = lost.lock() {
                    f.lost = Some(format!("{reason:?} {details}"));
                }
            });
        }
        device.push_error_scope(wgpu::ErrorFilter::Validation);
        let pipelines =
            Pipelines::new(&device, &queue, format, hdr_format, effective_samples, tier);
        let cache = Cache::new(&device, &queue, &pipelines, anisotropy_clamp)?;
        let ibl = IblGpu::new(&device, &queue, hdr_filterable);
        let dummy_shadow_tex = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria dummy 4-layer shadow depth"),
            size: wgpu::Extent3d {
                width: 1,
                height: 1,
                depth_or_array_layers: 4,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: DEPTH_FORMAT,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::TEXTURE_BINDING,
            view_formats: &[],
        });
        let dummy_shadow_view = dummy_shadow_tex.create_view(&wgpu::TextureViewDescriptor {
            dimension: Some(wgpu::TextureViewDimension::D2Array),
            base_array_layer: 0,
            array_layer_count: Some(4),
            ..Default::default()
        });
        if let Some(e) = device.pop_error_scope().await {
            return Err(GpuError::Backend(e.to_string()));
        }
        let renderer = Self {
            device,
            queue,
            adapter: adapter_info,
            tier,
            hdr_format,
            effective_samples,
            supports_first_instance,
            _adapter: adapter,
            _instance: instance,
            format,
            options,
            pipelines,
            cache,
            ibl,
            _dummy_shadow_tex: dummy_shadow_tex,
            dummy_shadow_view,
            pool: None,
            post_groups: PostBindGroups::default(),
            default_plan,
            taa_history: None,
            froxel_history: None,
            effects: None,
            csm_global_group: None,
            pbr_global_group: None,
            pbr_draw_group: None,
            static_unlit_draw_group: None,
            static_opaque_bundle: static_opaque_bundle::State::default(),
            screen_refraction_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            screen_absorption_pipeline: None,
            background_pipeline: None,
            baked_lightmap_pipeline: None,
            opacity_mask_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            clearcoat_factors_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            anisotropy_maps_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            sheen_maps_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            specular_maps_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            diffuse_roughness_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            view_depth_fog_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            world_clip_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            displacement_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            ibl_occlusion_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            flat_shading_pipeline: None,
            depth_only_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            additive_blend_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            display_lut_pipeline: None,
            #[cfg(not(target_arch = "wasm32"))]
            display_capture_owner: Arc::new(()),
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r56_background_trace: (0, 0),
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r55_trace: (0, 0),
            faults,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r44_force_general_unlit: false,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r44_unlit_draws: 0,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r45_force_general_post: false,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r45_plain_post_draws: 0,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r46_force_r44_vertex: false,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r46_static_unlit_draws: 0,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r48_force_all_optional_uniforms: false,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r48_optional_uniform_writes: Vec::new(),
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r51_shadow_passes: 0,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r54_force_direct: false,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r54_trace: R54BundleTrace::default(),
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r54_bundle_generation: 0,
        };
        renderer.check_errors()?;
        Ok(renderer)
    }

    #[cfg(target_arch = "wasm32")]
    pub(crate) fn watch_canvas(&self, context: &web_sys::js_sys::Object) -> Result<(), GpuError> {
        use wasm_bindgen::{JsCast, JsValue};
        use web_sys::js_sys::{Function, Reflect};
        let lost = Reflect::get(context, &JsValue::from_str("getConfiguration"))
            .ok()
            .and_then(|method| method.dyn_into::<Function>().ok())
            .and_then(|method| method.call0(context).ok())
            .and_then(|config| webgpu_loss_promise(&config))
            .ok_or_else(|| {
                GpuError::Backend("could not observe configured WebGPU device loss".to_owned())
            })?;
        self.watch_webgpu_loss(lost);
        Ok(())
    }

    #[cfg(target_arch = "wasm32")]
    pub(crate) fn watch_webgpu_loss(&self, lost: web_sys::js_sys::Promise) {
        use wasm_bindgen::JsValue;
        use wasm_bindgen_futures::{JsFuture, spawn_local};
        use web_sys::js_sys::Reflect;
        let state = Arc::downgrade(&self.faults);
        spawn_local(async move {
            if let Ok(info) = JsFuture::from(lost).await
                && let Some(state) = state.upgrade()
                && let Ok(mut state) = state.lock()
            {
                let message = Reflect::get(&info, &JsValue::from_str("message"))
                    .ok()
                    .and_then(|message| message.as_string())
                    .filter(|message| !message.is_empty())
                    .unwrap_or_else(|| "browser WebGPU device unavailable".to_owned());
                state.lost = Some(message);
            }
        });
    }

    /// Device for creating textures or combining this renderer with other GPU code.
    pub fn device(&self) -> &Device {
        &self.device
    }

    /// Submission queue shared with application code.
    pub fn queue(&self) -> &Queue {
        &self.queue
    }

    /// Adapter identifying information, when exposed by the platform.
    pub fn adapter_info(&self) -> &wgpu::AdapterInfo {
        &self.adapter
    }

    /// Color view format used to create the pipelines.
    pub fn format(&self) -> TextureFormat {
        self.format
    }

    /// Active shader and data-transport capability tier (`WebGpuFull` or `WebGl2Downlevel`).
    #[must_use]
    pub fn tier(&self) -> RenderTier {
        self.tier
    }

    /// Negotiated scene render-target format (`Rgba16Float` HDR or `Rgba8Unorm` fallback).
    #[must_use]
    pub fn hdr_format(&self) -> TextureFormat {
        self.hdr_format
    }

    /// Effective MSAA sample count negotiated for the active adapter and tier.
    #[must_use]
    pub fn sample_count(&self) -> u32 {
        self.effective_samples
    }

    /// Human-readable backend and tier label for HUD telemetry and diagnostics.
    #[must_use]
    pub fn backend_label(&self) -> String {
        match (self.adapter.backend, self.tier) {
            (wgpu::Backend::BrowserWebGpu, RenderTier::WebGpuFull) => {
                if self.effective_samples > 1 {
                    format!("WebGPU · {}× MSAA", self.effective_samples)
                } else {
                    "WebGPU · 1×".to_owned()
                }
            }
            (wgpu::Backend::Gl, _) => {
                if self.hdr_format == HDR_FORMAT {
                    "WebGL2 · GLES HDR".to_owned()
                } else {
                    "WebGL2 · GLES".to_owned()
                }
            }
            (backend, RenderTier::WebGl2Downlevel) => format!("{backend:?} · Tier1"),
            (backend, RenderTier::WebGpuFull) => {
                if self.effective_samples > 1 {
                    format!("{backend:?} · {}× MSAA", self.effective_samples)
                } else {
                    format!("{backend:?} · 1×")
                }
            }
        }
    }

    /// Compiled `RenderGraph` for the most recently executed frame (or initial default).
    pub fn plan(&self) -> &CompiledGraph {
        self.pool
            .as_ref()
            .map_or(&self.default_plan.compiled, |p| &p.plan.compiled)
    }

    /// Returns `(logical_transient_resources, physical_aliased_gpu_slots)` from the active
    /// `RenderGraph` transient pool, proving real lifetime-based VRAM aliasing.
    #[must_use]
    pub fn transient_aliasing_stats(&self) -> (usize, usize) {
        let plan = self.pool.as_ref().map_or(&self.default_plan, |p| &p.plan);
        (plan.logical_transients, plan.compiled.scratch_slots())
    }

    /// Number of compiled live custom `tria-shader` render pipelines currently cached.
    #[must_use]
    pub fn custom_pipeline_count(&self) -> usize {
        self.cache.cached_custom_pipeline_count()
    }

    /// Invalidate persistent temporal history buffers (TAA and volumetric froxels),
    /// e.g. on camera teleport or scene switch.
    pub fn invalidate_temporal_history(&mut self) {
        if let Some(h) = &mut self.taa_history {
            h.invalidate();
        }
        if let Some(h) = &mut self.froxel_history {
            h.invalidate();
        }
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    fn r54_cache_state(&self) -> (usize, bool) {
        self.static_opaque_bundle.state()
    }

    /// Release all cached mesh, texture, custom pipeline, and transient attachment resources.
    pub fn clear_cache(&mut self) {
        self.static_opaque_bundle = static_opaque_bundle::State::default();
        self.screen_refraction_pipeline = None;
        self.background_pipeline = None;
        self.baked_lightmap_pipeline = None;
        self.opacity_mask_pipeline = None;
        self.depth_only_pipeline = None;
        #[cfg(not(target_arch = "wasm32"))]
        {
            self.additive_blend_pipeline = None;
            self.clearcoat_factors_pipeline = None;
            self.anisotropy_maps_pipeline = None;
            self.specular_maps_pipeline = None;
            self.sheen_maps_pipeline = None;
            self.diffuse_roughness_pipeline = None;
            self.view_depth_fog_pipeline = None;
            self.world_clip_pipeline = None;
            self.ibl_occlusion_pipeline = None;
            self.displacement_pipeline = None;
            self.flat_shading_pipeline = None;
            self.screen_absorption_pipeline = None;
            self.display_lut_pipeline = None;
        }
        self.cache.clear();
        self.post_groups.clear();
        self.pool = None;
        self.taa_history = None;
        self.froxel_history = None;
        self.invalidate_frame_bind_groups();
    }

    fn invalidate_frame_bind_groups(&mut self) {
        self.static_opaque_bundle = static_opaque_bundle::State::default();
        self.csm_global_group = None;
        self.pbr_global_group = None;
        self.pbr_draw_group = None;
        self.static_unlit_draw_group = None;
    }

    /// Report an already observed sticky device loss without consuming a one-shot
    /// backend diagnostic or its temporal safety marker. This does not poll the
    /// device or certify that a later frame will succeed.
    pub fn check_device_loss(&self) -> Result<(), GpuError> {
        self.faults
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .check_device_loss()
    }

    /// Report the first asynchronous error observed so far. A lost device remains lost.
    pub fn check_errors(&self) -> Result<(), GpuError> {
        self.faults
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .take_error()
    }

    /// At a mutable frame boundary only, invalidate untrustworthy temporal
    /// history after real backend faults, even if their diagnostic was already
    /// consumed. Portable frame validation errors never set this marker.
    fn check_frame_errors(&mut self) -> Result<bool, GpuError> {
        let (backend_fault, result) = {
            let mut faults = self
                .faults
                .lock()
                .unwrap_or_else(|poisoned| poisoned.into_inner());
            (
                std::mem::take(&mut faults.temporal_backend_fault),
                faults.take_error(),
            )
        };
        let trustworthy = !backend_fault && result.is_ok();
        if !trustworthy {
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_draw_record_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_material_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_skin_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_morph_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_custom_instance_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_particle_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_splat_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_cluster_index_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.cache.invalidate_cluster_cell_upload();
            #[cfg(not(target_arch = "wasm32"))]
            self.ibl.invalidate_yaw_trust();
            self.invalidate_temporal_history();
            self.static_opaque_bundle = static_opaque_bundle::State::default();
            // A fault can also invalidate a newly created lazy optical pipeline
            // or active optical/depth export allocation. Release only the opt-in
            // pool, together with groups retaining its invalid resources.
            self.screen_refraction_pipeline = None;
            self.background_pipeline = None;
            self.baked_lightmap_pipeline = None;
            self.opacity_mask_pipeline = None;
            self.depth_only_pipeline = None;
            #[cfg(not(target_arch = "wasm32"))]
            {
                self.additive_blend_pipeline = None;
                self.clearcoat_factors_pipeline = None;
                self.anisotropy_maps_pipeline = None;
                self.specular_maps_pipeline = None;
                self.sheen_maps_pipeline = None;
                self.diffuse_roughness_pipeline = None;
                self.view_depth_fog_pipeline = None;
                self.world_clip_pipeline = None;
                self.ibl_occlusion_pipeline = None;
                self.displacement_pipeline = None;
                self.flat_shading_pipeline = None;
                self.screen_absorption_pipeline = None;
            }
            if self.pool.as_ref().is_some_and(|p| {
                #[cfg(not(target_arch = "wasm32"))]
                {
                    p.plan.key.screen_refraction || p.plan.key.depth_capture
                }
                #[cfg(target_arch = "wasm32")]
                {
                    p.plan.key.screen_refraction
                }
            }) {
                self.post_groups.clear();
                self.invalidate_frame_bind_groups();
                self.pool = None;
            }
        }
        result.map(|()| trustworthy)
    }

    /// Submit a frame into a caller-owned 2D color texture from this device.
    pub fn render(&mut self, frame: &Frame, target: &wgpu::Texture) -> Result<Stats, GpuError> {
        self.render_inner(frame, target, NativeRenderProfile::default())
            .map(|(stats, _)| stats)
    }

    /// Submit the explicit smooth screen-space dielectric profile. The
    /// ordinary renderer is used unchanged for unsupported frames or GPU
    /// modes. This does not alter the negotiated sample count or switch devices.
    /// Applied means the selected snapshot route submitted without an observed
    /// backend fault, not completion or guaranteed visible refracted fragments.
    pub fn render_with_screen_refraction(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        settings: ScreenRefractionSettings,
    ) -> Result<(Stats, GpuScreenRefractionStatus), GpuError> {
        self.render_inner(
            frame,
            target,
            NativeRenderProfile {
                screen_refraction: Some(settings),
                ..Default::default()
            },
        )
        .map(|(stats, status)| {
            (
                stats,
                status
                    .screen_refraction
                    .expect("explicit screen refraction request"),
            )
        })
    }

    /// Submit explicit colored absorption of the selected smooth screen-transmitted
    /// light on native admitted Full1 HDR. The existing bounded opaque snapshot,
    /// guarded exit sample and one glass draw are reused. Linear attenuation
    /// color is in [0, 1]; distance must be positive finite or +infinity.
    /// The represented nonnegative ray length is the traveled world distance.
    ///
    /// Zero length, +infinity, and exactly neutral represented factors retain the
    /// literal existing optical shader. Valid unsupported profiles report the
    /// existing no-optical or legacy fallback, without changing device or samples.
    /// Direct/IBL reflection, diffuse, emissive, alpha and depth keep the existing
    /// equations. This is not a general volume or multilayer transmission model.
    ///
    /// Portable denials precede target writes. Observed backend errors,
    /// including an already consumed diagnostic, never certify completion.
    /// An error observed after submission is not a rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_screen_refraction_absorption(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        settings: ScreenRefractionSettings,
        attenuation_color: [f32; 3],
        attenuation_distance: f32,
    ) -> Result<(Stats, GpuScreenRefractionStatus), GpuScreenRefractionAbsorptionError> {
        let factors = screen_refraction::absorption_factors(
            settings,
            attenuation_color,
            attenuation_distance,
        )?;
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(GpuError::InvalidTarget.into());
        }
        let (width, height) = (target.width(), target.height());
        check_extent(&self.device, width, height)?;
        frame.validate().map_err(GpuError::Frame)?;
        let _ = self.device.poll(wgpu::Maintain::Wait);
        if !self.check_frame_errors()? {
            return Err(GpuError::Backend(
                "unreliable screen absorption frame boundary".to_owned(),
            )
            .into());
        }
        let view = target.create_view(&wgpu::TextureViewDescriptor {
            mip_level_count: Some(1),
            ..Default::default()
        });
        let (stats, status, _) = self.draw_view_inner(
            frame,
            &view,
            width,
            height,
            true,
            NativeRenderProfile {
                screen_refraction: Some(settings),
                ..Default::default()
            },
            &[],
            None,
            None,
            None,
            None,
            false,
            None,
            None,
            None,
            None,
            Some(factors),
        )?;
        Ok((
            stats,
            status
                .screen_refraction
                .expect("explicit screen absorption request"),
        ))
    }

    /// Submit explicit native rendering options independently. A supplied
    /// background is distinct from IBL and never alters the requested device
    /// mode, authored scene, or depth/pick geometry. Individual unsupported
    /// options report typed legacy fallback without suppressing another.
    pub fn render_with_profile(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        profile: NativeRenderProfile<'_>,
    ) -> Result<(Stats, GpuNativeRenderProfileStatus), GpuError> {
        self.render_inner(frame, target, profile)
    }

    /// Draw the explicitly supplied visible HDR panorama with an independent
    /// world-Y yaw, in radians in [-PI, PI], on the supported native Full1/Full4
    /// background profile. This does not rotate authored IBL or direct lights.
    ///
    /// Both signed zeros preserve the ordinary backdrop lookup. The source
    /// texture is not resampled or reuploaded for a yaw-only change.
    /// Portable target/profile/angle denials leave the target untouched.
    /// An observed backend failure after submission is not a rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_environment_background_yaw(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        request: tria_render::EnvironmentBackground<'_>,
        yaw: f32,
    ) -> Result<Stats, GpuEnvironmentBackgroundYawError> {
        use GpuEnvironmentBackgroundYawError as E;
        use std::f32::consts::{PI, TAU};
        #[cfg(test)]
        {
            self.r56_background_trace = (0, 0);
        }
        if !(-PI..=PI).contains(&yaw) {
            return Err(E::InvalidYaw);
        }
        let turns = if yaw == 0.0 { 0.0 } else { yaw / TAU };
        let (stats, status, _) = self
            .render_inner_options(
                frame,
                target,
                NativeRenderProfile {
                    environment_background: Some(request),
                    screen_refraction: None,
                },
                &[],
                None,
                None,
                None,
                None,
                Some(turns),
                None,
                None,
            )
            .map_err(E::Gpu)?;
        match status.environment_background {
            Some(GpuEnvironmentBackgroundStatus::Applied { .. }) => Ok(stats),
            Some(GpuEnvironmentBackgroundStatus::LegacyFallback(reason)) => {
                Err(E::Background(reason))
            }
            None => Err(E::Gpu(GpuError::InvalidFrame(
                "missing explicit HDR background status",
            ))),
        }
    }

    /// Render into a caller-owned same-device sRGBA8 target with independent
    /// authored linear HDR IBL world-Y yaw in radians in [-PI, PI], on native
    /// Full1/Full4 of the admitted static
    /// opaque profile. The visible clear, camera, direct lights and authored
    /// source are not changed. Both signed zeros retain literal old lookup.
    ///
    /// Portable denials precede caller-target writes. Observed backend errors,
    /// including a consumed diagnostic, never certify strict completion.
    /// An error observed after submission is not a rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_environment_lighting_yaw(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        yaw: f32,
    ) -> Result<Stats, GpuEnvironmentLightingYawError> {
        use GpuEnvironmentLightingYawError as E;
        let params = lighting_yaw::yaw_parameters(yaw)?;
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        if self.format != TextureFormat::Rgba8UnormSrgb
            || self.hdr_format != HDR_FORMAT
            || !lighting_yaw::supported_gpu(&self._adapter, &self.device, self.effective_samples)
        {
            return Err(E::UnsupportedFrame);
        }
        let source = frame.environment.as_ref().ok_or(E::InvalidSource)?;
        let key = self.ibl.check_yaw_source(source)?;
        frame.validate().map_err(GpuError::Frame)?;
        if !lighting_yaw::supported_frame(frame) {
            return Err(E::UnsupportedFrame);
        }
        check_extent(&self.device, target.width(), target.height())?;
        let plan = self.ibl.prepare_yaw(source, key, params)?;
        self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            None,
            None,
            None,
            Some(plan),
        )
        .map(|(stats, _, _)| stats)
        .map_err(E::Gpu)
    }

    /// Submit explicitly bound native baked diffuse irradiance on the Full HDR
    /// route, or report why the exact ordinary renderer was retained. Authored
    /// binding and extent errors precede target writes. No material or frame
    /// mutation, and no background/screen-refraction profile composition.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_baked_lightmaps(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuBakedLightmap<'_>],
    ) -> Result<(Stats, GpuBakedLightmapStatus), GpuError> {
        self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            requests,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .map(|(stats, _, status)| (stats, status))
    }

    /// Submit the explicitly requested bounded perspective transparency
    /// draw-center depth order, without mutating the caller's frame. An
    /// unsupported request keeps the ordinary renderer and reports why.
    /// This native entry does not compose other explicit rendering profiles.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_perspective_transparency_depth(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
    ) -> Result<(Stats, PerspectiveTransparencySortStatus), GpuError> {
        let (view_z, status) = frame.perspective_transparency_sort_admission();
        self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            view_z,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .map(|(stats, _, _)| (stats, status))
    }

    /// Complete a bounded ordinary frame into a new immutable native
    /// one-level sRGBA8 GPU attachment, without a host readback or portable
    /// texture upload of the captured image.
    /// Only the creating Full1 renderer can later sample the capture.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn capture_display(
        &mut self,
        frame: &Frame,
        width: u32,
        height: u32,
    ) -> Result<GpuDisplayCapture, GpuError> {
        check_extent(&self.device, width, height)?;
        let plan = self.admit_display_maps(frame, &[])?;
        if !self.check_frame_errors()? {
            return Err(GpuError::Backend(
                "unreliable display capture frame boundary".to_owned(),
            ));
        }
        let target = self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria immutable native display capture"),
            size: extent(width, height),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: TextureFormat::Rgba8UnormSrgb,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::TEXTURE_BINDING,
            view_formats: &[],
        });
        let capture = GpuDisplayCapture::new(target, self.display_capture_owner.clone());
        self.draw_view_inner(
            frame,
            capture.view(),
            width,
            height,
            true,
            NativeRenderProfile::default(),
            &[],
            None,
            Some(plan),
            None,
            None,
            false,
            None,
            None,
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
        )?;
        Ok(capture)
    }

    /// Render an admitted native Full1 ordinary static opaque unlit scene
    /// into the caller's same-device sRGBA8 target and retain its completed
    /// single-sampled opaque depth in a dedicated GPU-owned Depth32Float
    /// texture. Depth values use WebGPU normalized [0, 1] clip depth, clear
    /// 1 and strict Less testing; they are not linear eye distances.
    ///
    /// The output exposes only a sampled view and is independent of transient
    /// pool reuse, resizing and cache clearing. This route encodes one GPU
    /// depth copy, without host mapping or an extra scene draw. Each capture
    /// is bounded to 16,777,216 pixels (64 MiB logical depth payload).
    /// Caller-held captures have no aggregate renderer budget.
    ///
    /// Portable denials precede caller-target writes. A foreign-device target
    /// or backend error may be reported by wgpu; an error after submission
    /// does not imply target rollback. A successful capture is not a promise
    /// of survival across device loss.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_depth_capture(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
    ) -> Result<(Stats, GpuDepthCapture), GpuDepthCaptureError> {
        use GpuDepthCaptureError as E;
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.effective_samples != 1 {
            return Err(E::UnsupportedSamples);
        }
        let width = target.width();
        let height = target.height();
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::InvalidTarget);
        }
        check_extent(&self.device, width, height)?;
        if !depth_capture::within_budget(width, height) {
            return Err(E::CaptureBudget);
        }
        if self.format != TextureFormat::Rgba8UnormSrgb
            || self.hdr_format != HDR_FORMAT
            || !depth_capture::supported_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedFormat);
        }
        frame.validate().map_err(GpuError::Frame)?;
        if self.options.shadow_size != 0 || !depth_capture::supported_frame(frame) {
            return Err(E::UnsupportedFrame);
        }

        let view = target.create_view(&wgpu::TextureViewDescriptor {
            mip_level_count: Some(1),
            ..Default::default()
        });
        let mut capture = None;
        let (stats, _, _) = self.draw_view_inner(
            frame,
            &view,
            width,
            height,
            true,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            None,
            false,
            None,
            None,
            None,
            Some(&mut capture),
            #[cfg(not(target_arch = "wasm32"))]
            None,
        )?;
        Ok((
            stats,
            capture.ok_or(GpuError::InvalidFrame(
                "missing completed opaque depth capture",
            ))?,
        ))
    }

    /// Resolve the minimum of the four actual opaque hardware depth samples
    /// into an independently owned sampled depth view, on native Full4.
    ///
    /// Both color and depth follow ordinary opaque depth testing with the
    /// same admitted static untextured effective-unlit frame as the Full1
    /// capture. Uncovered samples have depth 1; this reports the nearest
    /// covered normalized hardware depth (not linear eye distance).
    /// An entirely uncovered pixel reports 1. The single-sample sRGBA8
    /// caller color target follows ordinary Full4 color rendering.
    ///
    /// Uses a private single-sample depth-only fullscreen resolve attachment
    /// and copies into the immutable sampled output, never exposing a
    /// writable texture. Bounds each request to 4,194,304 pixels (32 MiB
    /// logical extra depth payload across the two single-sample surfaces),
    /// without host mapping. Caller-held captures have no aggregate budget.
    ///
    /// Portable denials precede caller-target writes. A foreign-device target
    /// or backend error may be reported by wgpu. Errors after submission do
    /// not imply target rollback, and device-loss survival is not promised.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_min_sample_depth_capture(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
    ) -> Result<(Stats, GpuDepthCapture), GpuDepthCaptureError> {
        use GpuDepthCaptureError as E;
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.effective_samples != 4 {
            return Err(E::UnsupportedResolveSamples);
        }
        let width = target.width();
        let height = target.height();
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::InvalidTarget);
        }
        check_extent(&self.device, width, height)?;
        if !depth_capture::within_min4_budget(width, height) {
            return Err(E::CaptureBudget);
        }
        if self.format != TextureFormat::Rgba8UnormSrgb
            || self.hdr_format != HDR_FORMAT
            || !depth_capture::supported_min4_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedFormat);
        }
        frame.validate().map_err(GpuError::Frame)?;
        if self.options.shadow_size != 0 || !depth_capture::supported_frame(frame) {
            return Err(E::UnsupportedFrame);
        }

        let view = target.create_view(&wgpu::TextureViewDescriptor {
            mip_level_count: Some(1),
            ..Default::default()
        });
        let mut capture = None;
        let (stats, _, _) = self.draw_view_inner(
            frame,
            &view,
            width,
            height,
            true,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            None,
            false,
            None,
            None,
            None,
            Some(&mut capture),
            #[cfg(not(target_arch = "wasm32"))]
            None,
        )?;
        Ok((
            stats,
            capture.ok_or(GpuError::InvalidFrame(
                "missing completed minimum sample depth capture",
            ))?,
        ))
    }

    /// Complete an ordinary native frame at the local pixel extent and
    /// replace only the contained rectangle of a caller-owned sRGBA8 color
    /// texture from this device. The origin is top-left in destination
    /// pixels; the caller authors the camera for the local extent.
    ///
    /// Each call has independent clear/depth and supported local effects.
    /// No target writes occur before the scratch render completes without
    /// an observed backend fault. The subsequent GPU-only copy replaces
    /// color, including alpha; it does not share depth or blend old color.
    /// After copy submission a device/backend error is not a rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_display_viewport(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        origin: [u32; 2],
        size: [u32; 2],
    ) -> Result<Stats, GpuDisplayViewportError> {
        display_viewport::admit(
            self.format,
            self.device.limits().max_texture_dimension_2d,
            target,
            origin,
            size,
            frame,
        )?;
        self.check_viewport_boundary()?;
        let [width, height] = size;
        let local_extent = extent(width, height);
        let scratch = self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria native display viewport scratch"),
            size: local_extent,
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: TextureFormat::Rgba8UnormSrgb,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        let view = scratch.create_view(&wgpu::TextureViewDescriptor::default());
        // The ordinary prepared scene, pipelines, and graph render the local
        // image. Unlike the capture route this has no display-map plan.
        let (stats, _, _) = self.draw_view_inner(
            frame,
            &view,
            width,
            height,
            false,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            None,
            true,
            None,
            None,
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
        )?;
        let mut encoder = self
            .device
            .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("Tria native display viewport copy"),
            });
        let mut destination = target.as_image_copy();
        destination.origin = wgpu::Origin3d {
            x: origin[0],
            y: origin[1],
            z: 0,
        };
        encoder.copy_texture_to_texture(scratch.as_image_copy(), destination, local_extent);
        let command = encoder.finish();
        // Check again before any command can touch the destination. A
        // consumed one-shot diagnostic alone cannot certify this boundary.
        self.check_viewport_boundary()?;
        self.queue.submit([command]);
        let _ = self.device.poll(wgpu::Maintain::Wait);
        self.check_viewport_boundary()?;
        Ok(stats)
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn check_viewport_boundary(&mut self) -> Result<(), GpuError> {
        if !self.check_frame_errors()? {
            return Err(GpuError::Backend(
                "unreliable display viewport boundary".to_owned(),
            ));
        }
        Ok(())
    }

    /// Sample immutable captures as nearest/clamped base color on explicitly
    /// bound original static unlit triangle draws on the native Full1 route.
    /// Validate every request before target writes. Unbound draws use their
    /// ordinary material, and no portable texture or material is mutated.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_display_maps(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        maps: &[GpuDisplayMap<'_>],
    ) -> Result<Stats, GpuError> {
        let plan = self.admit_display_maps(frame, maps)?;
        self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            Some(plan),
            None,
            None,
            None,
            None,
            None,
        )
        .map(|(stats, _, _)| stats)
    }

    /// Render a native explicit independent decoded green MASK on eligible
    /// static ordinary opaque draws. Empty requests use the exact ordinary
    /// renderer. All authored binding and target denials precede submission.
    /// Nonempty requests require the supported Full1/Full4 profile.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_opacity_masks(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawOpacityMask<'_>],
    ) -> Result<Stats, GpuOpacityMaskError> {
        use GpuOpacityMaskError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || !baked_lightmap::limits_eligible(&self.device.limits())
            || frame.post_process.taa_enabled
            || frame.post_process.motion_blur_enabled
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        check_extent(&self.device, target.width(), target.height())?;
        let plan = opacity_map::RecordMap::admit(frame, requests, &self.device)?;
        self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        )
        .map(|(stats, _, _)| stats)
        .map_err(E::Gpu)
    }

    /// Render explicit native packed clearcoat factors on eligible original
    /// static Standard/Physical draws. Linear nearest red multiplies authored
    /// clearcoat amount and green multiplies roughness before the existing
    /// roughness floor. Empty requests delegate to ordinary rendering.
    ///
    /// Nonempty requests require Full1/Full4, a conventional unjittered
    /// orthographic direct-light frame, and an sRGBA8 target. Request and
    /// resource budgets, portable denials and prepared membership are checked
    /// before caller target submission. The strict native completion boundary
    /// reports observed backend errors; it does not roll back a submitted frame.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_clearcoat_factors(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawClearcoatFactors<'_>],
    ) -> Result<Stats, GpuClearcoatFactorsError> {
        use GpuClearcoatFactorsError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !clearcoat_factors::supported_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        if !clearcoat_factors::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = clearcoat_factors::admit(frame, requests, &self.device)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            // A strict route failure can have staged cache uploads even when
            // no caller target was submitted. Do not re-use tentative source
            // textures or private pipeline state after that failed attempt.
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render explicit native specular intensity and color maps on original
    /// static Standard/Physical draws. Linear nearest alpha multiplies
    /// authored strength, while independently decoded nearest RGB multiplies
    /// tint before the existing dielectric Fresnel clamp. Empty requests
    /// delegate to ordinary rendering.
    ///
    /// Nonempty requests require Full1/Full4, a conventional unjittered
    /// orthographic direct-light frame, no competing lobes and an sRGBA8
    /// target. The two slots share a 16 MiB unique logical source budget;
    /// up to 256 original draws and 4,194,304 target pixels are admitted.
    /// Portable denials are pre-submission. The strict native completion
    /// boundary reports observed backend errors; it does not roll back a
    /// submitted frame or claim physical memory usage.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_specular_maps(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawSpecularMaps<'_>],
    ) -> Result<Stats, GpuSpecularMapsError> {
        use GpuSpecularMapsError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !specular_maps::supported_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        if !clearcoat_factors::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = specular_maps::admit(frame, requests, &self.device)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            // Discard tentative private pipeline/source cache state even if
            // a failure occurred after resource staging but before submission.
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render explicit native fabric sheen roughness and color maps on original
    /// static Standard/Physical draws. Linear nearest alpha multiplies authored
    /// sheen roughness before its existing floor; independently decoded nearest
    /// RGB multiplies authored sheen tint. Other direct lobes and unbound
    /// ordinary draws remain unchanged. Empty requests delegate to ordinary rendering.
    ///
    /// Nonempty requests require Full1/Full4, a conventional unjittered
    /// orthographic direct-light frame, no competing lobes and an sRGBA8
    /// target. The two slots share a 16 MiB unique logical source budget;
    /// up to 256 original draws and 4,194,304 target pixels are admitted.
    /// Portable denials precede submission. The strict native completion
    /// boundary reports observed backend errors; it does not roll back a
    /// submitted frame or claim physical memory usage.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_sheen_maps(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawSheenMaps<'_>],
    ) -> Result<Stats, GpuSheenMapsError> {
        use GpuSheenMapsError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !sheen_maps::supported_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        if !clearcoat_factors::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = sheen_maps::admit(frame, requests, &self.device)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            // Discard tentative private pipeline/source cache state even if
            // a failure occurred after resource staging but before submission.
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render explicit native anisotropy maps on selected original static draws.
    /// The linear RG8 lattice rotates the authored tangent-space direction,
    /// B multiplies the authored strength, and alpha is ignored. Unbound
    /// ordinary draws and the existing direct BRDF remain unchanged.
    /// Empty requests delegate to ordinary rendering, including Tier1.
    ///
    /// Nonempty requests require Full1/Full4, a supported direct-light
    /// orthographic profile, a validated authored tangent basis and a
    /// single-layer single-mip sRGBA8 target. Limits are 256 requests,
    /// 16 MiB of unique logical source RGBA8 and 4,194,304 output pixels.
    /// Portable denials precede submission; a native completion check
    /// reports observed backend failures without promising frame rollback
    /// or physical memory measurements.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_anisotropy_maps(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawAnisotropyMap<'_>],
    ) -> Result<Stats, GpuAnisotropyMapsError> {
        use GpuAnisotropyMapsError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !clearcoat_factors::supported_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        if !clearcoat_factors::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = anisotropy_maps::admit(frame, requests, &self.device)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            // Discard tentative private pipeline/source cache state even if
            // a failure occurred after resource staging but before submission.
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render explicit positive view-depth fog on selected original static
    /// opaque Unlit/Standard triangle draws. The bounded Smoothstep or Exp2
    /// profile replaces legacy radial fog on the selected draw; unbound draws
    /// retain ordinary shading. RGB mixes continuously in sRGB without
    /// preclamping HDR, then returns to the existing linear intermediate.
    /// Empty requests delegate to ordinary rendering.
    ///
    /// Nonempty requests require native Full1/Full4, coherent unjittered
    /// orthographic/perspective view and Linear unit-exposure bounded direct
    /// lighting, single-layer/mip/sample renderable sRGBA8 target. Limits:
    /// 256 requests, 1,048,576 original frame vertex occurrences, 3,145,728
    /// index occurrences and 4,194,304 output pixels. No new source texture.
    /// Portable denials precede caller-target submission; an observed native
    /// backend failure is not rollback of an already submitted frame.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_view_depth_fog(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawViewDepthFog],
    ) -> Result<Stats, GpuViewDepthFogError> {
        use GpuViewDepthFogError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !view_depth_fog::supported_gpu(&self._adapter, &self.device, self.effective_samples)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(GpuError::Frame)?;
        if !view_depth_fog::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = view_depth_fog::admit(frame, requests)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render selected original static indexed Standard/Normal draws with
    /// geometric per-face normals. The ordinary mesh, texture, depth, cull,
    /// material lighting and unbound draws remain unchanged. Empty requests
    /// delegate to ordinary rendering, including Tier1.
    ///
    /// Nonempty requests require native Full1/Full4 and a bounded coherent
    /// unjittered orthographic direct-light profile, and a single-sample,
    /// single-layer/mip, renderable sRGBA8 target. Caps: 256 requests,
    /// 1,048,576 original draws and vertex occurrences, 3,145,728 index occurrences,
    /// 16 MiB unique decoded opaque nearest base sources, target axes 2048.
    /// Portable denials precede target submission; observed backend failures
    /// after submission do not imply rollback of an already submitted frame.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_flat_shading(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawFlatShading],
    ) -> Result<Stats, GpuFlatShadingError> {
        use GpuFlatShadingError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !flat_shading::supported_gpu(&self._adapter, &self.device, self.effective_samples)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(GpuError::Frame)?;
        if !flat_shading::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !flat_shading::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = flat_shading::admit(
            frame,
            requests,
            &self.device,
            target.width(),
            target.height(),
        )?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Keep the intersection or union of one to six represented world-space
    /// half-spaces on each selected original static Unlit/Standard draw.
    /// The boundary (including signed zero) is inside. Fragments are tested
    /// at perspective-correct centers, including Full4, not per-sample AA.
    /// Discarded fragments write neither color nor depth; no geometry is
    /// rewritten and no caps or clipped shadows are produced. Empty requests
    /// delegate to ordinary rendering, including Tier1.
    ///
    /// Nonempty requests require native Full1/Full4, bounded coherent
    /// unjittered orthographic/perspective direct-light frames with all
    /// original vertices strictly interior at positive W. Target: single
    /// sample, layer and mip renderable sRGBA8, axes at most 2048. Caps:
    /// 256 requests, 1,048,576 draws and vertex occurrences, 3,145,728
    /// index occurrences, 16 MiB unique logical decoded opaque nearest
    /// base sources. Portable denials precede target submission; observed
    /// backend errors after submission do not imply rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_world_clip_volumes(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawClipVolume<'_>],
    ) -> Result<Stats, GpuWorldClipVolumeError> {
        use GpuWorldClipVolumeError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !world_clip::supported_gpu(&self._adapter, &self.device, self.effective_samples)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(GpuError::Frame)?;
        if !world_clip::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !world_clip::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = world_clip::admit(
            frame,
            requests,
            &self.device,
            target.width(),
            target.height(),
        )?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Displace explicitly selected original indexed static draws in the
    /// native Full vertex shader, along the normalized authored local normal.
    /// Independent decoded linear nearest level-zero red times signed scale
    /// plus signed bias changes positions only; material/UV/normal/tangent
    /// streams, original mesh Arc and unbound pipelines remain unchanged.
    /// Empty requests delegate to ordinary rendering, including Tier1.
    ///
    /// Nonempty requests require Full1/Full4, a coherent unjittered
    /// orthographic static opaque direct-light frame and single-sample,
    /// single-layer/mip renderable sRGBA8 target. A conservative preflight
    /// certifies every original vertex and possible red displacement strictly
    /// inside the positive-W clip volume, without CPU height sampling.
    /// Limits are 256 requests, 1,048,576 vertex occurrences, 3,145,728
    /// index occurrences, 16 MiB unique decoded source Arc bytes and target
    /// axes <=2048. Portable denials precede target submission; observed
    /// backend failures after submission do not imply rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_displacement_maps(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawDisplacementMap<'_>],
    ) -> Result<Stats, GpuDisplacementMapError> {
        use GpuDisplacementMapError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !vertex_displacement::supported_gpu(
                &self._adapter,
                &self.device,
                self.effective_samples,
            )
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(GpuError::Frame)?;
        if !vertex_displacement::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !vertex_displacement::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = vertex_displacement::admit(frame, requests, &self.device)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render explicit independent direct diffuse roughness on selected
    /// original static Physical draws. A represented scalar in [0, 1] may
    /// multiply the borrowed linear nearest level-zero red channel.
    /// GGX reflection roughness and unbound ordinary draws are unchanged.
    /// Empty requests delegate to ordinary rendering.
    ///
    /// Nonempty requests require Full1/Full4 and a bounded conventional
    /// unjittered orthographic direct-light frame without competing lobes.
    /// The target must be single-layer, single-level renderable sRGBA8.
    /// Limits are 256 requests, 16 MiB of unique logical source RGBA8 and
    /// 4,194,304 target pixels, not a physical memory claim. Portable
    /// denials precede target submission; strict native completion reports
    /// observed backend errors, not rollback of a submitted frame.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_diffuse_roughness(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[GpuDrawDiffuseRoughness<'_>],
    ) -> Result<Stats, GpuDiffuseRoughnessError> {
        use GpuDiffuseRoughnessError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !clearcoat_factors::supported_gpu(&self._adapter, &self.device)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        if !clearcoat_factors::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = diffuse_roughness::admit(frame, requests, &self.device)?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            None,
        );
        if result.is_err() {
            // Discard tentative private pipeline/source cache state even if
            // a failure occurred after resource staging but before submission.
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Apply separate diffuse multi-bounce and angular specular IBL
    /// visibility to selected original static opaque Standard/Physical draws.
    /// The existing authored linear nearest level-zero AO map, red channel,
    /// strength, chart and wrap are retained; direct light, emissive, GGX,
    /// unbound draws and ordinary rendering remain unchanged.
    ///
    /// Nonempty requests require native Full1/Full4 on the admitted
    /// conventional unjittered orthographic authored HDR profile. The
    /// single-layer, single-level sRGBA8 target, 256 requests, 16 MiB unique
    /// authored AO logical RGBA8, 4,194,304 target pixels and 1,048,576 HDR
    /// source pixels are bounded, not physical memory measurements.
    /// Empty requests delegate. Portable denials precede caller-target
    /// submission; strict completion checks observed backend errors without
    /// promising rollback or unobserved device-loss detection.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_ibl_occlusion(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[usize],
    ) -> Result<Stats, GpuIblOcclusionError> {
        use GpuIblOcclusionError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || self.options.shadow_size != 0
            || !ibl_occlusion::supported_gpu(&self._adapter, &self.device, self.effective_samples)
        {
            return Err(E::UnsupportedProfile);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(GpuError::Frame)?;
        if !ibl_occlusion::supported_frame(frame) {
            return Err(E::UnsupportedProfile);
        }
        check_extent(&self.device, target.width(), target.height())?;
        if !clearcoat_factors::within_target_budget(target.width(), target.height()) {
            return Err(E::ResourceBudget);
        }
        let plan = ibl_occlusion::admit(frame, requests, &self.device)?;
        let source = ibl_occlusion::check_hdr_budget(frame)?;
        let key = self.ibl.check_yaw_source(source)?;
        // Exact zero-yaw source trust reuses the existing bounded immutable
        // radiance representation, keeping ordinary SH and cubemap lookup.
        let lighting = self.ibl.prepare_yaw(source, key, (0, 0.0, 0.0))?;
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            Some(plan),
            None,
            None,
            None,
            Some(lighting),
        );
        if result.is_err() {
            self.ibl.invalidate_yaw_trust();
            self.clear_cache();
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render selected original static unlit draws without writing any HDR
    /// color or alpha. Accepted samples still use ordinary strict nearer
    /// depth testing and depth writes in existing packed opaque order.
    /// Empty requests delegate to ordinary rendering. Portable denials are
    /// pre-submission; backend failure after submission is not a rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_depth_only_draws(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[usize],
    ) -> Result<Stats, GpuDepthOnlyError> {
        use GpuDepthOnlyError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || (self.tier == RenderTier::WebGl2Downlevel && self.effective_samples != 1)
            || !depth_only::supported_frame(frame)
        {
            return Err(E::UnsupportedFrame);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        check_extent(&self.device, target.width(), target.height())?;
        let mut plan = depth_only::RecordMap::admit(frame, requests)?;
        if plan.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        let result = self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            Some(&mut plan),
            None,
            None,
            None,
        );
        if let Some(draw_index) = plan.rejected_draw() {
            return Err(E::UnsupportedDraw { draw_index });
        }
        result.map(|(stats, _, _)| stats).map_err(E::Gpu)
    }

    /// Render explicitly selected original static untextured unlit blended
    /// triangles on the native Full1/Full4 HDR route. Ordinary stable
    /// transparent order and strict read-only depth testing are preserved.
    /// Selected fragments add straight RGB times coverage and add alpha;
    /// other draws use ordinary blending. Empty requests delegate to render.
    /// Portable denials precede target writes; an observed backend failure
    /// after submission does not imply rollback.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn render_with_additive_blended_draws(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        requests: &[usize],
    ) -> Result<Stats, GpuAdditiveBlendError> {
        use GpuAdditiveBlendError as E;
        if requests.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        if self.tier != RenderTier::WebGpuFull {
            return Err(E::UnsupportedTier);
        }
        if self.hdr_format != HDR_FORMAT
            || self.format != TextureFormat::Rgba8UnormSrgb
            || !matches!(self.effective_samples, 1 | 4)
            || !additive_blend::supported_frame(frame)
        {
            return Err(E::UnsupportedFrame);
        }
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || target.mip_level_count() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(E::Gpu(GpuError::InvalidTarget));
        }
        frame.validate().map_err(|e| E::Gpu(GpuError::Frame(e)))?;
        check_extent(&self.device, target.width(), target.height())?;
        let mut plan = additive_blend::RecordMap::admit(frame, requests)?;
        if plan.is_empty() {
            return self.render(frame, target).map_err(E::Gpu);
        }
        self.render_inner_options(
            frame,
            target,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            None,
            None,
            Some(&mut plan),
            None,
        )
        .map(|(stats, _, _)| stats)
        .map_err(E::Gpu)
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn admit_display_maps<'a>(
        &self,
        frame: &Frame,
        maps: &[GpuDisplayMap<'a>],
    ) -> Result<display_capture::RecordMap<'a>, GpuError> {
        if self.tier != RenderTier::WebGpuFull
            || self.effective_samples != 1
            || self.format != TextureFormat::Rgba8UnormSrgb
            || self.hdr_format != HDR_FORMAT
            || self.options.shadow_size != 0
        {
            return Err(GpuError::DisplayCapture(
                GpuDisplayCaptureError::UnsupportedProfile,
            ));
        }
        frame.validate().map_err(GpuError::Frame)?;
        display_capture::RecordMap::admit(frame, maps, &self.display_capture_owner)
            .map_err(GpuError::DisplayCapture)
    }

    fn render_inner(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        profile: NativeRenderProfile<'_>,
    ) -> Result<(Stats, GpuNativeRenderProfileStatus), GpuError> {
        self.render_inner_options(
            frame,
            target,
            profile,
            &[],
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .map(|(stats, status, _)| (stats, status))
    }

    #[allow(clippy::too_many_arguments)]
    fn render_inner_options(
        &mut self,
        frame: &Frame,
        target: &wgpu::Texture,
        profile: NativeRenderProfile<'_>,
        baked_requests: &[GpuBakedLightmap<'_>],
        perspective_view_z: Option<[f32; 4]>,
        display_plan: Option<display_capture::RecordMap<'_>>,
        opacity_plan: Option<opacity_map::RecordMap<'_>>,
        depth_only_plan: Option<&mut depth_only::RecordMap>,
        background_yaw: Option<f32>,
        additive_plan: Option<&mut additive_blend::RecordMap>,
        lighting_yaw: Option<LightingYawPlan>,
    ) -> Result<(Stats, GpuNativeRenderProfileStatus, GpuBakedLightmapStatus), GpuError> {
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(GpuError::InvalidTarget);
        }
        let view = target.create_view(&wgpu::TextureViewDescriptor {
            mip_level_count: Some(1),
            ..Default::default()
        });
        self.draw_view_inner(
            frame,
            &view,
            target.width(),
            target.height(),
            true,
            profile,
            baked_requests,
            perspective_view_z,
            display_plan,
            opacity_plan,
            depth_only_plan,
            false,
            background_yaw,
            additive_plan,
            lighting_yaw,
            #[cfg(not(target_arch = "wasm32"))]
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
        )
    }

    pub(crate) fn draw_view(
        &mut self,
        frame: &Frame,
        target: &wgpu::TextureView,
        width: u32,
        height: u32,
        reuse_previous_history: bool,
    ) -> Result<Stats, GpuError> {
        self.draw_view_inner(
            frame,
            target,
            width,
            height,
            reuse_previous_history,
            NativeRenderProfile::default(),
            &[],
            None,
            None,
            None,
            None,
            false,
            None,
            None,
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
            #[cfg(not(target_arch = "wasm32"))]
            None,
        )
        .map(|(stats, _, _)| stats)
    }

    #[allow(clippy::too_many_arguments)]
    fn draw_view_inner(
        &mut self,
        frame: &Frame,
        target: &wgpu::TextureView,
        width: u32,
        height: u32,
        reuse_previous_history: bool,
        profile: NativeRenderProfile<'_>,
        baked_requests: &[GpuBakedLightmap<'_>],
        perspective_view_z: Option<[f32; 4]>,
        mut display_plan: Option<display_capture::RecordMap<'_>>,
        mut opacity_plan: Option<opacity_map::RecordMap<'_>>,
        mut depth_only_plan: Option<&mut depth_only::RecordMap>,
        strict_viewport: bool,
        background_yaw: Option<f32>,
        mut additive_plan: Option<&mut additive_blend::RecordMap>,
        lighting_yaw: Option<LightingYawPlan>,
        #[cfg(not(target_arch = "wasm32"))] depth_capture_out: Option<&mut Option<GpuDepthCapture>>,
        #[cfg(not(target_arch = "wasm32"))] screen_absorption: Option<[f32; 3]>,
    ) -> Result<(Stats, GpuNativeRenderProfileStatus, GpuBakedLightmapStatus), GpuError> {
        #[cfg(not(target_arch = "wasm32"))]
        let strict_screen_absorption = screen_absorption.is_some();
        #[cfg(target_arch = "wasm32")]
        let strict_screen_absorption = false;
        #[cfg(not(target_arch = "wasm32"))]
        let screen_medium = screen_absorption.filter(|factors| *factors != [1.0; 3]);
        let strict_display = display_plan.is_some();
        let strict_opacity = opacity_plan.is_some();
        #[cfg(not(target_arch = "wasm32"))]
        let strict_clearcoat = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_clearcoat);
        #[cfg(target_arch = "wasm32")]
        let strict_clearcoat = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_anisotropy = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_anisotropy);
        #[cfg(target_arch = "wasm32")]
        let strict_anisotropy = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_sheen = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_sheen);
        #[cfg(target_arch = "wasm32")]
        let strict_sheen = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_specular = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_specular);
        #[cfg(target_arch = "wasm32")]
        let strict_specular = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_diffuse = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_diffuse_roughness);
        #[cfg(target_arch = "wasm32")]
        let strict_diffuse = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_view_depth_fog = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_view_depth_fog);
        #[cfg(target_arch = "wasm32")]
        let strict_view_depth_fog = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_world_clip = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_world_clip);
        #[cfg(target_arch = "wasm32")]
        let strict_world_clip = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_displacement = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_displacement);
        #[cfg(target_arch = "wasm32")]
        let strict_displacement = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_flat_shading = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_flat_shading);
        #[cfg(target_arch = "wasm32")]
        let strict_flat_shading = false;
        #[cfg(not(target_arch = "wasm32"))]
        let strict_ibl_occlusion = opacity_plan
            .as_ref()
            .is_some_and(opacity_map::RecordMap::is_ibl_occlusion);
        #[cfg(target_arch = "wasm32")]
        let strict_ibl_occlusion = false;
        let strict_depth_only = depth_only_plan.is_some();
        let strict_background = background_yaw.is_some();
        let strict_additive = additive_plan.is_some();
        let strict_lighting_yaw = lighting_yaw.is_some();
        #[cfg(not(target_arch = "wasm32"))]
        let strict_depth_capture = depth_capture_out.is_some();
        #[cfg(target_arch = "wasm32")]
        let strict_depth_capture = false;
        #[cfg(not(target_arch = "wasm32"))]
        self.ibl.begin_yaw_frame();
        #[cfg(not(target_arch = "wasm32"))]
        if strict_clearcoat
            || strict_anisotropy
            || strict_specular
            || strict_sheen
            || strict_diffuse
            || strict_view_depth_fog
            || strict_flat_shading
            || strict_world_clip
            || strict_displacement
            || strict_screen_absorption
            || strict_ibl_occlusion
        {
            let _ = self.device.poll(wgpu::Maintain::Wait);
        }
        let trustworthy = self.check_frame_errors()?;
        if strict_screen_absorption && !trustworthy {
            return Err(GpuError::Backend(
                "unreliable screen absorption frame boundary".to_owned(),
            ));
        }
        if strict_depth_capture && !trustworthy {
            return Err(GpuError::Backend(
                "unreliable opaque depth capture frame boundary".to_owned(),
            ));
        }
        if strict_lighting_yaw && !trustworthy {
            return Err(GpuError::Backend(
                if strict_ibl_occlusion {
                    "unreliable HDR IBL occlusion frame boundary"
                } else {
                    "unreliable HDR IBL yaw frame boundary"
                }
                .to_owned(),
            ));
        }
        if strict_additive && !trustworthy {
            return Err(GpuError::Backend(
                "unreliable additive blend frame boundary".to_owned(),
            ));
        }
        if strict_background && !trustworthy {
            return Err(GpuError::Backend(
                "unreliable HDR background yaw frame boundary".to_owned(),
            ));
        }
        if strict_depth_only && !trustworthy {
            return Err(GpuError::Backend(
                "unreliable depth-only frame boundary".to_owned(),
            ));
        }
        if strict_opacity && !trustworthy {
            return Err(GpuError::Backend(
                if strict_displacement {
                    "unreliable displacement frame boundary"
                } else if strict_world_clip {
                    "unreliable world clip frame boundary"
                } else if strict_flat_shading {
                    "unreliable flat shading frame boundary"
                } else if strict_view_depth_fog {
                    "unreliable view-depth fog frame boundary"
                } else if strict_diffuse {
                    "unreliable diffuse roughness frame boundary"
                } else if strict_specular {
                    "unreliable specular map frame boundary"
                } else if strict_sheen {
                    "unreliable sheen map frame boundary"
                } else if strict_anisotropy {
                    "unreliable anisotropy map frame boundary"
                } else if strict_clearcoat {
                    "unreliable clearcoat factor frame boundary"
                } else {
                    "unreliable opacity mask frame boundary"
                }
                .to_owned(),
            ));
        }
        if (strict_display || strict_viewport) && !trustworthy {
            return Err(GpuError::Backend(
                if strict_viewport {
                    "unreliable display viewport frame boundary"
                } else {
                    "unreliable display capture frame boundary"
                }
                .to_owned(),
            ));
        }
        #[cfg(all(test, not(target_arch = "wasm32")))]
        {
            self.r44_unlit_draws = 0;
            self.r45_plain_post_draws = 0;
            self.r46_static_unlit_draws = 0;
            self.r48_optional_uniform_writes.clear();
            self.r51_shadow_passes = 0;
            self.r54_trace = R54BundleTrace::default();
            self.r55_trace = (0, 0);
            self.r56_background_trace = (0, 0);
        }
        check_extent(&self.device, width, height)?;

        let full_tier = self.tier == RenderTier::WebGpuFull;
        let hdr_is_ldr = self.hdr_format == TextureFormat::Rgba8Unorm;
        let (mut baked_plan, mut baked_status) = baked_lightmap::admit(
            frame,
            baked_requests,
            &self.device,
            self.tier,
            self.effective_samples,
            self.hdr_format,
        )?;
        let mut data = if let Some(map) = additive_plan.as_deref_mut() {
            Prepared::new_with_additive_blend(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
                map,
            )?
        } else if let Some(map) = depth_only_plan.as_deref_mut() {
            Prepared::new_with_depth_only(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
                map,
            )?
        } else if let Some(map) = &mut opacity_plan {
            Prepared::new_with_opacity_masks(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
                map,
            )?
        } else if let Some(map) = &mut display_plan {
            Prepared::new_with_display_maps(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
                map,
            )?
        } else if let Some(map) = &mut baked_plan {
            Prepared::new_with_baked(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
                Some(map),
            )?
        } else if let Some(view_z) = perspective_view_z {
            Prepared::new_with_perspective_transparency_depth(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
                view_z,
            )?
        } else {
            Prepared::new(
                frame,
                self.options.shadow_size,
                width,
                height,
                self.format.is_srgb(),
                full_tier,
                hdr_is_ldr,
            )?
        };
        if let Some(map) = &additive_plan {
            map.verify(&data)?;
        }
        if let Some(map) = depth_only_plan.as_deref_mut() {
            map.verify(&data)?;
            let extra = u32::try_from(map.extra_color_draws(&data))
                .map_err(|_| GpuError::InvalidFrame("depth-only color draw count overflow"))?;
            data.stats.color_draws =
                data.stats
                    .color_draws
                    .checked_add(extra)
                    .ok_or(GpuError::InvalidFrame(
                        "depth-only color draw count overflow",
                    ))?;
        }
        if let Some(map) = &display_plan {
            map.verify().map_err(GpuError::DisplayCapture)?;
        }
        if opacity_plan.as_ref().is_some_and(|map| !map.complete()) {
            return Err(GpuError::InvalidFrame(if strict_displacement {
                "displacement prepared record mismatch"
            } else if strict_world_clip {
                "world clip prepared record mismatch"
            } else if strict_flat_shading {
                "flat shading prepared record mismatch"
            } else if strict_view_depth_fog {
                "view-depth fog prepared record mismatch"
            } else if strict_ibl_occlusion {
                "IBL occlusion prepared record mismatch"
            } else if strict_diffuse {
                "diffuse roughness prepared record mismatch"
            } else if strict_specular {
                "specular map prepared record mismatch"
            } else if strict_sheen {
                "sheen map prepared record mismatch"
            } else if strict_anisotropy {
                "anisotropy map prepared record mismatch"
            } else if strict_clearcoat {
                "clearcoat factor prepared record mismatch"
            } else {
                "opacity mask prepared record mismatch"
            }));
        }
        if baked_plan.as_ref().is_some_and(|map| !map.complete()) {
            baked_plan = None;
            baked_status = GpuBakedLightmapStatus::LegacyFallback(
                baked_lightmap::GpuBakedLightmapFallback::PreparedScene,
            );
        }
        if data.shadow_layers() > 0 {
            // Preserve the authored shadow extent admission even when no
            // submitted caster can write a depth value in this frame.
            check_extent(&self.device, data.shadow_res, data.shadow_res)?;
            omit_empty_shadow_maps(&mut data);
        }

        // The common profile and exact prepared draw stream must both agree
        // before active graph allocation or a split pass can occur.
        let (screen, screen_status) = if let Some(settings) = profile.screen_refraction {
            match screen_refraction::admit(
                frame,
                &data,
                [width as usize, height as usize],
                settings,
                screen_refraction::Capabilities {
                    adapter: &self._adapter,
                    device: &self.device,
                    tier: self.tier,
                    samples: self.effective_samples,
                    hdr: self.hdr_format,
                },
            ) {
                Ok(active) => (
                    Some(active),
                    Some(GpuScreenRefractionStatus::Applied {
                        snapshot_bytes: active.bytes,
                    }),
                ),
                Err(status) => (None, Some(status)),
            }
        } else {
            (None, None)
        };

        // A visual background has no IBL or graph attachment dependencies.
        // Check its complete profile before any private allocation.
        let (background, mut background_status) = match profile.environment_background {
            Some(request) => match background::admit(
                frame,
                request,
                background::Capabilities {
                    adapter: &self._adapter,
                    device: &self.device,
                    tier: self.tier,
                    samples: self.effective_samples,
                    hdr: self.hdr_format,
                },
                self.background_pipeline
                    .as_ref()
                    .map(background::Pipeline::info),
            ) {
                Ok(active) => (Some(active), None),
                Err(status) => (None, Some(status)),
            },
            None => (None, None),
        };
        if strict_background
            && let Some(GpuEnvironmentBackgroundStatus::LegacyFallback(_)) = background_status
        {
            // Only the strict native yaw wrapper calls this branch. It turns
            // the private no-submit status into its typed error, never Stats.
            return Ok((
                Stats::default(),
                GpuNativeRenderProfileStatus {
                    environment_background: background_status,
                    screen_refraction: screen_status,
                },
                baked_status,
            ));
        }
        if background.is_none() {
            self.background_pipeline = None;
        }

        // Update prefiltered IBL environment map when changed
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(plan) = &lighting_yaw {
            let source = frame
                .environment
                .as_ref()
                .ok_or(GpuError::InvalidFrame("missing IBL yaw source"))?;
            self.ibl.update_yaw(&self.queue, source, plan)?;
        } else {
            self.ibl.update(&self.queue, frame.environment.as_ref());
        }
        #[cfg(target_arch = "wasm32")]
        self.ibl.update(&self.queue, frame.environment.as_ref());
        if let Some(plan) = &lighting_yaw {
            plan.write_uniform(&mut data.ibl);
        }
        #[cfg(all(test, not(target_arch = "wasm32")))]
        if std::mem::take(&mut self.ibl.r85_abort_after_upload) {
            return Err(GpuError::InvalidFrame(r85_ibl_yaw_support::ABORT));
        }

        // Retired geometry must not stay alive solely via an old bundle while
        // the cache allocates replacement mesh buffers. The original prune
        // still runs once, before any upload.
        if self.cache.prune_retired_meshes() {
            self.static_opaque_bundle = static_opaque_bundle::State::default();
        }

        // Upload meshes, PBR mipmapped textures, storage buffers, and custom shader pipelines
        let uploaded =
            self.cache
                .update(&self.device, &self.queue, &self.pipelines, frame, &mut data);
        // A failed update can already have replaced some frame-data buffers or
        // views before a later upload reports a typed error. Discard old groups
        // on error, and on successful reallocation *before* a later fallible
        // graph operation, so the next valid frame never binds stale resources.
        if !matches!(&uploaded, Ok(false)) {
            self.invalidate_frame_bind_groups();
        }
        uploaded?;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r101_skin_upload_tests::after_cache_update(self)?;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r102_particle_upload_tests::after_cache_update(self)?;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r103_splat_upload_tests::after_cache_update(self)?;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r105_morph_upload_tests::after_cache_update(self)?;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r106_custom_instance_tests::after_cache_update(self)?;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r107_cluster_cell_upload_tests::after_cache_update(self)?;
        #[cfg(not(target_arch = "wasm32"))]
        if strict_additive && self.additive_blend_pipeline.is_none() {
            self.additive_blend_pipeline =
                Some(additive_blend::pipeline(&self.device, &self.pipelines));
        }
        if strict_depth_only && self.depth_only_pipeline.is_none() {
            self.depth_only_pipeline =
                Some(depth_only::Pipeline::new(&self.device, &self.pipelines));
        }
        let baked_bindings = if let Some(map) = &baked_plan {
            let pipeline = self.baked_lightmap_pipeline.get_or_insert_with(|| {
                baked_lightmap::Pipeline::new(&self.device, &self.pipelines, self.effective_samples)
            });
            let bindings = baked_lightmap::FrameBindings::new(
                &self.device,
                &self.queue,
                pipeline,
                &mut self.cache,
                map,
                &mut data.stats,
            )?;
            let extra_color_draws = bindings.extra_color_draws(&data);
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(extra_color_draws)
                .ok_or(GpuError::InvalidFrame(
                    "baked lightmap color draw count overflow",
                ))?;
            Some(bindings)
        } else {
            None
        };

        #[cfg(not(target_arch = "wasm32"))]
        let ibl_selection = if strict_ibl_occlusion {
            let selection = opacity_plan
                .as_ref()
                .ok_or(GpuError::InvalidFrame("missing IBL occlusion record plan"))?
                .ibl_selection();
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(selection.extra_color_draws(&data)?)
                .ok_or(GpuError::InvalidFrame(
                    "IBL occlusion color draw count overflow",
                ))?;
            self.ibl_occlusion_pipeline
                .get_or_insert_with(|| ibl_occlusion::Pipeline::new(&self.device, &self.pipelines));
            Some(selection)
        } else {
            None
        };
        #[cfg(not(target_arch = "wasm32"))]
        let flat_selection = if strict_flat_shading {
            let selection = opacity_plan
                .as_ref()
                .ok_or(GpuError::InvalidFrame("missing flat shading record plan"))?
                .flat_selection();
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(selection.extra_color_draws(&data)?)
                .ok_or(GpuError::InvalidFrame(
                    "flat shading color draw count overflow",
                ))?;
            self.flat_shading_pipeline
                .get_or_insert_with(|| flat_shading::Pipeline::new(&self.device, &self.pipelines));
            Some(selection)
        } else {
            None
        };
        #[cfg(not(target_arch = "wasm32"))]
        let opacity_for_charts = opacity_plan.as_ref().filter(|_| {
            !strict_ibl_occlusion
                && !strict_view_depth_fog
                && !strict_flat_shading
                && !strict_world_clip
                && !strict_displacement
        });
        #[cfg(target_arch = "wasm32")]
        let opacity_for_charts = opacity_plan.as_ref();
        let opacity_bindings = if let Some(map) = opacity_for_charts {
            #[cfg(not(target_arch = "wasm32"))]
            let pipeline = if strict_diffuse {
                self.diffuse_roughness_pipeline.get_or_insert_with(|| {
                    diffuse_roughness::pipeline(
                        &self.device,
                        &self.pipelines,
                        self.effective_samples,
                    )
                })
            } else if strict_specular {
                self.specular_maps_pipeline.get_or_insert_with(|| {
                    specular_maps::pipeline(&self.device, &self.pipelines, self.effective_samples)
                })
            } else if strict_sheen {
                self.sheen_maps_pipeline.get_or_insert_with(|| {
                    sheen_maps::pipeline(&self.device, &self.pipelines, self.effective_samples)
                })
            } else if strict_anisotropy {
                self.anisotropy_maps_pipeline.get_or_insert_with(|| {
                    anisotropy_maps::pipeline(&self.device, &self.pipelines, self.effective_samples)
                })
            } else if strict_clearcoat {
                self.clearcoat_factors_pipeline.get_or_insert_with(|| {
                    clearcoat_factors::pipeline(
                        &self.device,
                        &self.pipelines,
                        self.effective_samples,
                    )
                })
            } else {
                self.opacity_mask_pipeline.get_or_insert_with(|| {
                    opacity_map::pipeline(&self.device, &self.pipelines, self.effective_samples)
                })
            };
            #[cfg(target_arch = "wasm32")]
            let pipeline = self.opacity_mask_pipeline.get_or_insert_with(|| {
                opacity_map::pipeline(&self.device, &self.pipelines, self.effective_samples)
            });
            #[cfg(not(target_arch = "wasm32"))]
            let bindings = if strict_diffuse {
                map.diffuse_roughness_bindings(
                    &self.device,
                    &self.queue,
                    pipeline,
                    &mut self.cache,
                    &mut data.stats,
                )
            } else if strict_specular {
                map.specular_bindings(
                    &self.device,
                    &self.queue,
                    pipeline,
                    &mut self.cache,
                    &mut data.stats,
                )
            } else if strict_sheen {
                map.sheen_bindings(
                    &self.device,
                    &self.queue,
                    pipeline,
                    &mut self.cache,
                    &mut data.stats,
                )
            } else {
                map.bindings(
                    &self.device,
                    &self.queue,
                    pipeline,
                    &mut self.cache,
                    &mut data.stats,
                )
            }?;
            #[cfg(target_arch = "wasm32")]
            let bindings = map.bindings(
                &self.device,
                &self.queue,
                pipeline,
                &mut self.cache,
                &mut data.stats,
            )?;
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(bindings.extra_color_draws(&data))
                .ok_or(GpuError::InvalidFrame(if strict_diffuse {
                    "diffuse roughness color draw count overflow"
                } else if strict_specular {
                    "specular map color draw count overflow"
                } else if strict_sheen {
                    "sheen map color draw count overflow"
                } else if strict_anisotropy {
                    "anisotropy map color draw count overflow"
                } else if strict_clearcoat {
                    "clearcoat factor color draw count overflow"
                } else {
                    "opacity mask color draw count overflow"
                }))?;
            Some(bindings)
        } else {
            None
        };

        #[cfg(not(target_arch = "wasm32"))]
        let fog_bindings = if strict_view_depth_fog {
            let map = opacity_plan
                .as_ref()
                .ok_or(GpuError::InvalidFrame("missing view-depth fog record plan"))?;
            let pipeline = self.view_depth_fog_pipeline.get_or_insert_with(|| {
                view_depth_fog::pipeline(&self.device, &self.pipelines, self.effective_samples)
            });
            let bindings = map.view_depth_fog_bindings(&self.device, pipeline, &self.cache)?;
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(bindings.extra_color_draws(&data))
                .ok_or(GpuError::InvalidFrame(
                    "view-depth fog color draw count overflow",
                ))?;
            Some(bindings)
        } else {
            None
        };

        #[cfg(not(target_arch = "wasm32"))]
        let clip_bindings = if strict_world_clip {
            let map = opacity_plan
                .as_ref()
                .ok_or(GpuError::InvalidFrame("missing world clip record plan"))?;
            let pipeline = self.world_clip_pipeline.get_or_insert_with(|| {
                world_clip::pipeline(&self.device, &self.pipelines, self.effective_samples)
            });
            let bindings = map.world_clip_bindings(&self.device, pipeline, &self.cache)?;
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(bindings.extra_color_draws(&data))
                .ok_or(GpuError::InvalidFrame(
                    "world clip color draw count overflow",
                ))?;
            Some(bindings)
        } else {
            None
        };

        #[cfg(not(target_arch = "wasm32"))]
        let displacement_bindings = if strict_displacement {
            let map = opacity_plan
                .as_ref()
                .ok_or(GpuError::InvalidFrame("missing displacement record plan"))?;
            let pipeline = self.displacement_pipeline.get_or_insert_with(|| {
                vertex_displacement::pipeline(&self.device, &self.pipelines, self.effective_samples)
            });
            let bindings = map.displacement_bindings(
                &self.device,
                &self.queue,
                pipeline,
                &mut self.cache,
                &mut data.stats,
            )?;
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(bindings.extra_color_draws(&data))
                .ok_or(GpuError::InvalidFrame(
                    "displacement color draw count overflow",
                ))?;
            Some(bindings)
        } else {
            None
        };

        let display_bindings = display_plan.as_ref().filter(|m| !m.is_empty()).map(|map| {
            display_capture::FrameBindings::new(&self.device, &self.pipelines, &self.cache, map)
        });
        if let Some(bindings) = &display_bindings {
            data.stats.color_draws = data
                .stats
                .color_draws
                .checked_add(bindings.extra_color_draws(&data))
                .ok_or(GpuError::InvalidFrame(
                    "display map color draw count overflow",
                ))?;
        }

        // Write per-frame uniform buffers
        self.queue.write_buffer(
            &self.pipelines.globals_buf,
            0,
            bytemuck::bytes_of(&data.globals),
        );
        self.queue
            .write_buffer(&self.pipelines.csm_buf, 0, bytemuck::bytes_of(&data.csm));
        self.queue
            .write_buffer(&self.pipelines.ibl_buf, 0, bytemuck::bytes_of(&data.ibl));
        // Pass-private uniforms have no consumer until their prepared draw
        // stream or graph pass is active. Always refresh current values on
        // every active frame; no cross-frame value cache is needed.
        #[cfg(all(test, not(target_arch = "wasm32")))]
        let force_optional_uniforms = self.r48_force_all_optional_uniforms;
        #[cfg(not(all(test, not(target_arch = "wasm32"))))]
        let force_optional_uniforms = false;
        let mut plain_particles = false;
        let mut textured_particles = false;
        for batch in &data.particle_batches {
            if batch.texture_key == 0 {
                plain_particles = true;
            } else {
                textured_particles = true;
            }
            if plain_particles && textured_particles {
                break;
            }
        }
        // Prepared::new already validated the authored post-process settings.
        // Use the very same flag to construct the graph key below.
        let ssao_enabled = frame.post_process.ssao_enabled;
        if force_optional_uniforms
            || !data.custom_draws.is_empty()
            || !data.debug_line_batches.is_empty()
        {
            self.queue.write_buffer(
                &self.pipelines.custom_frame_buf,
                0,
                bytemuck::bytes_of(&data.custom_frame),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            self.r48_optional_uniform_writes
                .push((0, bytemuck::bytes_of(&data.custom_frame).to_vec()));
        }
        if force_optional_uniforms || !data.splat_instances.is_empty() {
            self.queue.write_buffer(
                &self.pipelines.splat_vp_buf,
                0,
                bytemuck::bytes_of(&data.splat_viewport),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            self.r48_optional_uniform_writes
                .push((1, bytemuck::bytes_of(&data.splat_viewport).to_vec()));
        }
        if force_optional_uniforms || plain_particles {
            self.queue.write_buffer(
                &self.pipelines.particle_cam_plain_buf,
                0,
                bytemuck::bytes_of(&data.particle_camera_plain),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            self.r48_optional_uniform_writes
                .push((2, bytemuck::bytes_of(&data.particle_camera_plain).to_vec()));
        }
        if force_optional_uniforms || textured_particles {
            self.queue.write_buffer(
                &self.pipelines.particle_cam_tex_buf,
                0,
                bytemuck::bytes_of(&data.particle_camera_textured),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            self.r48_optional_uniform_writes.push((
                3,
                bytemuck::bytes_of(&data.particle_camera_textured).to_vec(),
            ));
        }
        if force_optional_uniforms || ssao_enabled {
            self.queue.write_buffer(
                &self.pipelines.ssao_buf,
                0,
                bytemuck::bytes_of(&data.ssao_uniform),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            self.r48_optional_uniform_writes
                .push((4, bytemuck::bytes_of(&data.ssao_uniform).to_vec()));
        }

        // Rebuild physical RenderGraph transient pool if dimensions or enabled passes changed
        let allow_advanced = self.pipelines.advanced.is_some();
        let ssr_enabled = allow_advanced && frame.post_process.ssr_enabled;
        let volumetric_fog_enabled = allow_advanced && frame.post_process.volumetric_fog_enabled;
        let taa_enabled = allow_advanced && frame.post_process.taa_enabled;

        let effects = EffectKey {
            lens: frame.post_process.dof_enabled,
            motion: frame.post_process.motion_blur_enabled,
            outline: !data.selected_batches.is_empty(),
        };
        if effects != EffectKey::default() {
            let pipelines = &self.pipelines;
            self.effects
                .get_or_insert_with(|| Effects::new(&self.device, pipelines))
                .prepare(
                    &self.device,
                    &self.queue,
                    pipelines,
                    effects,
                    frame,
                    width,
                    height,
                );
        }

        let graph_key = GraphKey {
            width,
            height,
            sample_count: self.effective_samples,
            hdr_format: self.hdr_format,
            screen_refraction: screen.is_some(),
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: strict_depth_capture,
            shadow_res: data.shadow_res.max(16),
            shadows_enabled: data.shadow_layers() > 0,
            shadow_layers: data.shadow_layers(),
            ssao_enabled,
            ssr_enabled,
            volumetric_fog_enabled,
            taa_enabled,
            bloom_enabled: !hdr_is_ldr && frame.post_process.bloom_enabled,
            fxaa_enabled: frame.post_process.fxaa_enabled,
            effects,
        };
        let mut pool_rebuilt = false;
        if self.pool.as_ref().is_none_or(|p| p.plan.key != graph_key) {
            self.static_opaque_bundle = static_opaque_bundle::State::default();
            // Cached groups keep GPU resource handles live; release the old graph's
            // groups before replacing its transient resources.
            self.post_groups.clear();
            self.pool = Some(TransientPool::new(&self.device, graph_key).map_err(GpuError::Graph)?);
            pool_rebuilt = true;
        }
        if pool_rebuilt || self.csm_global_group.is_none() {
            self.rebuild_frame_bind_groups();
        }

        // Maintain persistent cross-frame ping-pong histories outside TransientPool
        if taa_enabled {
            let taa_desc = TextureClassDesc::d2(width, height, self.hdr_format, 1, 1, true);
            if self
                .taa_history
                .as_ref()
                .is_none_or(|h| h.desc() != taa_desc)
            {
                // The post composite may read a history view. Its two stable ping-pong
                // identities are reusable, but a new allocation invalidates old keys.
                self.post_groups.clear();
                self.taa_history = Some(PersistentPingPong::new(
                    &self.device,
                    "Tria TAA history",
                    taa_desc,
                ));
            }
        } else if let Some(h) = &mut self.taa_history {
            h.invalidate();
        }

        if volumetric_fog_enabled {
            let froxel_desc = TextureClassDesc {
                width: FROXEL_GRID_X,
                height: FROXEL_GRID_Y,
                format: HDR_FORMAT,
                sample_count: 1,
                array_layers: FROXEL_GRID_Z,
                mip_level_count: 1,
                dimension: wgpu::TextureDimension::D3,
                usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::STORAGE_BINDING,
            };
            if self
                .froxel_history
                .as_ref()
                .is_none_or(|h| h.desc() != froxel_desc)
            {
                self.froxel_history = Some(PersistentPingPong::new(
                    &self.device,
                    "Tria Froxel 3D history",
                    froxel_desc,
                ));
            }
        } else if let Some(h) = &mut self.froxel_history {
            h.invalidate();
        }

        if let Some(adv) = &self.pipelines.advanced {
            let pool_ref = self.pool.as_ref().unwrap();
            data.advanced_uniform.froxel_dims = [
                FROXEL_GRID_X,
                FROXEL_GRID_Y,
                FROXEL_GRID_Z,
                pool_ref.plan.hiz_mip_count,
            ];
            let taa_valid = self.taa_history.as_ref().is_some_and(|h| h.is_valid());
            let froxel_valid = self.froxel_history.as_ref().is_some_and(|h| h.is_valid());
            // Mask only this draw's read eligibility. The ping-pong resources
            // and valid read indices survive a rejected portable frame; the
            // existing successful-submit swap commits new history.
            let history = temporal_history_flags(reuse_previous_history, taa_valid, froxel_valid);
            // Update temporal validity only; retain the independently prepared
            // canonical orthographic froxel flag in slot z.
            data.advanced_uniform.history_flags[..2].copy_from_slice(&history[..2]);
            self.queue.write_buffer(
                &adv.uniform_buf,
                0,
                bytemuck::bytes_of(&data.advanced_uniform),
            );
        }

        if let Some(active) = screen {
            #[cfg(not(target_arch = "wasm32"))]
            let (optical, parameters) = if let Some([r, g, b]) = screen_medium {
                (
                    self.screen_absorption_pipeline.get_or_insert_with(|| {
                        screen_refraction::Pipeline::new_absorption(&self.device, &self.pipelines)
                    }),
                    [active.ray_length, r, g, b],
                )
            } else {
                (
                    self.screen_refraction_pipeline.get_or_insert_with(|| {
                        screen_refraction::Pipeline::new(&self.device, &self.pipelines)
                    }),
                    [active.ray_length, 0.0_f32, 0.0, 0.0],
                )
            };
            #[cfg(target_arch = "wasm32")]
            let (optical, parameters) = (
                self.screen_refraction_pipeline.get_or_insert_with(|| {
                    screen_refraction::Pipeline::new(&self.device, &self.pipelines)
                }),
                [active.ray_length, 0.0_f32, 0.0, 0.0],
            );
            self.queue
                .write_buffer(&optical.uniform, 0, bytemuck::bytes_of(&parameters));
        }
        let background_active = if let Some(active) = background {
            match background::Pipeline::prepare(
                &mut self.background_pipeline,
                &self.device,
                &self.queue,
                active,
                self.effective_samples,
                [width, height],
                background_yaw.unwrap_or(0.0),
            ) {
                Ok(_uploaded) => {
                    background_status = Some(GpuEnvironmentBackgroundStatus::Applied {
                        texture_bytes: active.source_info().texture_bytes(),
                    });
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    {
                        self.r56_background_trace.0 += u32::from(_uploaded);
                    }
                    true
                }
                Err(status) => {
                    if strict_background {
                        // The bounded source staging reservation failed before
                        // any target submission. Preserve the typed denial.
                        return Ok((
                            Stats::default(),
                            GpuNativeRenderProfileStatus {
                                environment_background: Some(status),
                                screen_refraction: screen_status,
                            },
                            baked_status,
                        ));
                    }
                    self.background_pipeline = None;
                    background_status = Some(status);
                    false
                }
            }
        } else {
            false
        };
        let pipe = &self.pipelines;
        let pool = self.pool.as_ref().unwrap();
        let plan = &pool.plan;
        let csm_global_group = self.csm_global_group.as_ref().unwrap();
        let pbr_global_group = self.pbr_global_group.as_ref().unwrap();
        let pbr_draw_group = self.pbr_draw_group.as_ref().unwrap();
        let static_unlit_draw_group = self.static_unlit_draw_group.as_ref().unwrap();

        // Only a matching, previously submitted pure scene stream can reuse
        // native commands. Hold tentative cache state locally until submit and
        // backend checks succeed; an error drops it without a stale admission.
        // An active sky requires its HDR scene pass and cannot use the
        // exclusive ordinary render bundle (nor a direct-output route).
        let bundle_eligible = !background_active
            && baked_bindings.is_none()
            && opacity_bindings.is_none()
            && !strict_ibl_occlusion
            && !strict_view_depth_fog
            && !strict_flat_shading
            && !strict_world_clip
            && !strict_displacement
            && display_bindings.is_none()
            && !strict_depth_only
            && !strict_additive
            && static_opaque_bundle::eligible(
                frame,
                &data,
                graph_key,
                self.tier,
                self.supports_first_instance,
            );
        #[cfg(all(test, not(target_arch = "wasm32")))]
        let bundle_eligible = bundle_eligible
            && !self.r54_force_direct
            && !self.r44_force_general_unlit
            && !self.r46_force_r44_vertex;
        let previous_bundle = std::mem::take(&mut self.static_opaque_bundle);
        let next_bundle = if bundle_eligible {
            previous_bundle.next(
                &self.device,
                static_opaque_bundle::Input {
                    cache: &self.cache,
                    pipelines: pipe,
                    batches: &data.batches,
                    globals: pbr_global_group,
                    draws: static_unlit_draw_group,
                    graph: graph_key,
                },
                #[cfg(all(test, not(target_arch = "wasm32")))]
                &mut self.r54_trace,
            )
        } else {
            drop(previous_bundle);
            static_opaque_bundle::State::default()
        };

        // Populate dynamic post-process uniform ring (up to 16 slots @ 256B stride)
        let mut post_ring = vec![0u8; 256 * 16];
        let mut post_slot_cursor = 0usize;
        let mut push_post_uniform = |u: PostUniformV4| -> u32 {
            let slot = post_slot_cursor;
            post_slot_cursor += 1;
            let bytes = bytemuck::bytes_of(&u);
            post_ring[slot * 256..slot * 256 + bytes.len()].copy_from_slice(bytes);
            (slot * 256) as u32
        };

        let ssao_blur_offset = if plan.pass_ssao_blur.is_some() {
            let half_w = (width / 2).max(1);
            let half_h = (height / 2).max(1);
            Some(push_post_uniform(PostUniformV4 {
                texel_x: 1.0 / half_w as f32,
                texel_y: 1.0 / half_h as f32,
                ..data.post_uniform
            }))
        } else {
            None
        };

        let mut bloom_down_offsets = Vec::with_capacity(plan.pass_bloom_down.len());
        let mut bloom_up_offsets = Vec::with_capacity(plan.pass_bloom_up.len());
        if !plan.pass_bloom_down.is_empty() {
            let mut src_w = width;
            let mut src_h = height;
            for level in 0..plan.pass_bloom_down.len() {
                let flags = if level == 0 { 8 } else { 0 };
                bloom_down_offsets.push(push_post_uniform(PostUniformV4 {
                    texel_x: 1.0 / src_w.max(1) as f32,
                    texel_y: 1.0 / src_h.max(1) as f32,
                    flags,
                    ..data.post_uniform
                }));
                src_w = (src_w / 2).max(1);
                src_h = (src_h / 2).max(1);
            }
            for level in (0..plan.res_bloom_mips.len() - 1).rev() {
                let src_slot = pool.slot(plan.res_bloom_mips[level + 1]);
                bloom_up_offsets.push(push_post_uniform(PostUniformV4 {
                    texel_x: 1.0 / src_slot.desc.width.max(1) as f32,
                    texel_y: 1.0 / src_slot.desc.height.max(1) as f32,
                    flags: 0,
                    ..data.post_uniform
                }));
            }
        }
        let main_post_offset = push_post_uniform(data.post_uniform);
        let fxaa_offset = if plan.pass_fxaa.is_some() {
            Some(push_post_uniform(PostUniformV4 {
                texel_x: 1.0 / width.max(1) as f32,
                texel_y: 1.0 / height.max(1) as f32,
                flags: u32::from(!self.format.is_srgb()),
                ..data.post_uniform
            }))
        } else {
            None
        };
        self.queue
            .write_buffer(&pipe.post_buf, 0, &post_ring[..post_slot_cursor * 256]);

        let outline_view = plan
            .effects
            .outline_view()
            .map_or(&self.cache.black_view, |r| pool.view(r));
        let make_post_bg = |groups: &mut PostBindGroups,
                            color: &wgpu::TextureView,
                            bloom: &wgpu::TextureView,
                            ao: &wgpu::TextureView,
                            outline: Option<&wgpu::TextureView>| {
            groups.post(
                &self.device,
                pipe,
                [color, bloom, ao, outline.unwrap_or(&self.cache.black_view)],
            )
        };
        // The image before and after the lens and motion effects
        let scene_view = if plan.pass_taa.is_some() {
            self.taa_history.as_ref().unwrap().write_view()
        } else {
            let hdr_res = plan
                .res_vol_color
                .or(plan.res_ssr_color)
                .unwrap_or(plan.res_hdr_color);
            pool.view(hdr_res)
        };
        let effect_view = plan.effects.color().map_or(scene_view, |r| pool.view(r));

        // Only the explicit admitted route owns a new sampled destination.
        // Do not publish it until the entire frame has completed reliably.
        #[cfg(not(target_arch = "wasm32"))]
        let pending_depth_capture =
            strict_depth_capture.then(|| GpuDepthCapture::new(&self.device, width, height));

        let mut encoder = self
            .device
            .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("Tria multi-pass frame encoder"),
            });

        // Execute every pass strictly in `CompiledGraph` topological dependency order!
        for &pass_id in plan.compiled.order() {
            if let Some(effect) = plan.effects.pass(pass_id) {
                if let Some(effects) = &self.effects {
                    effects.run(
                        effect,
                        &mut encoder,
                        &EffectInputs {
                            device: &self.device,
                            pipe,
                            cache: &self.cache,
                            pool,
                            scene: scene_view,
                            globals: pbr_global_group,
                            draws: pbr_draw_group,
                            selected: &data.selected_batches,
                            first_instance: self.supports_first_instance,
                        },
                    );
                }
                continue;
            }
            // --- Pass 1: 4-Cascade CSM Shadow Depth ---
            if Some(pass_id) == plan.pass_csm {
                if let Some(shadow_res) = plan.res_shadow_array {
                    for c in 0..data.shadow_layers() as usize {
                        let layer_view = pool.layer_view(shadow_res, c);
                        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                            label: Some("Tria Pass 1: CSM shadow cascade"),
                            color_attachments: &[],
                            depth_stencil_attachment: Some(
                                wgpu::RenderPassDepthStencilAttachment {
                                    view: layer_view,
                                    depth_ops: Some(wgpu::Operations {
                                        load: wgpu::LoadOp::Clear(1.0),
                                        store: wgpu::StoreOp::Store,
                                    }),
                                    stencil_ops: None,
                                },
                            ),
                            timestamp_writes: None,
                            occlusion_query_set: None,
                        });
                        #[cfg(all(test, not(target_arch = "wasm32")))]
                        {
                            self.r51_shadow_passes += 1;
                        }
                        pass.set_pipeline(&pipe.csm_depth);
                        pass.set_bind_group(
                            0,
                            csm_global_group,
                            &[data.shadow_slot(c as u32) * 256],
                        );
                        if self.supports_first_instance {
                            pass.set_vertex_buffer(1, self.cache.draw_ids.slice(..));
                        }
                        // Opaque batches come first in the visible list.
                        let opaque = data.batches.iter().take_while(|b| !b.transparent);
                        let opaque = opaque.filter(|b| b.key.casts);
                        #[cfg(not(target_arch = "wasm32"))]
                        let mut shadow_skips = data
                            .point_shadow_skip_masks
                            .as_ref()
                            .filter(|_| c < 6)
                            .map(|masks| masks.iter());
                        for batch in opaque.chain(&data.caster_batches) {
                            #[cfg(not(target_arch = "wasm32"))]
                            if shadow_skips
                                .as_mut()
                                .and_then(|masks| masks.next())
                                .is_some_and(|mask| *mask & (1_u8 << c) != 0)
                            {
                                continue;
                            }
                            let mesh = self.cache.mesh(batch.key.mesh);
                            let tex_bg = self.cache.single_tex_group(batch.key.textures[0]);
                            pass.set_bind_group(1, &mesh.morph_group, &[]);
                            pass.set_bind_group(2, tex_bg, &[]);
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            if self.supports_first_instance {
                                pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
                            } else {
                                let off = u64::from(batch.range.start) * 4;
                                pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                pass.draw_indexed(
                                    0..mesh.count,
                                    0,
                                    0..(batch.range.end - batch.range.start),
                                );
                            }
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r81_point_shadow_face_tests::submitted(
                                c as u32,
                                &batch.range,
                                mesh.count,
                                self.supports_first_instance,
                            );
                        }
                    }
                }
                continue;
            }

            // --- Passes 2-6: Scene HDR (Clustered PBR + Lines/Points + Custom Shaders + Splats + Particles + DebugLines) ---
            if pass_id == plan.pass_scene {
                let hdr_view = pool.view(plan.res_hdr_color);
                let msaa_view = plan.res_hdr_msaa.map(|r| pool.view(r));
                let depth_view = pool.view(plan.res_depth);
                let keep_depth = plan.key.screen_refraction
                    || plan.pass_ssao.is_some()
                    || plan.pass_hiz.is_some()
                    || plan.pass_velocity.is_some()
                    || plan.key.effects.read_depth();
                #[cfg(not(target_arch = "wasm32"))]
                let keep_depth = keep_depth || plan.pass_depth_capture.is_some();

                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Passes 2-6: Scene HDR"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: msaa_view.unwrap_or(hdr_view),
                        resolve_target: msaa_view.map(|_| hdr_view),
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(clear_color(frame.clear)),
                            store: if msaa_view.is_some() {
                                wgpu::StoreOp::Discard
                            } else {
                                wgpu::StoreOp::Store
                            },
                        },
                    })],
                    depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                        view: depth_view,
                        depth_ops: Some(wgpu::Operations {
                            load: wgpu::LoadOp::Clear(1.0),
                            store: if keep_depth {
                                wgpu::StoreOp::Store
                            } else {
                                wgpu::StoreOp::Discard
                            },
                        }),
                        stencil_ops: None,
                    }),
                    timestamp_writes: None,
                    occlusion_query_set: None,
                });

                // The exclusive static opaque lane has no later scene draws
                // depending on pass state (execute_bundles clears that state).
                // Subsequent graph passes, including post, remain independent.
                if let Some(bundle) = next_bundle.bundle() {
                    pass.execute_bundles([bundle]);
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    {
                        self.r54_bundle_generation += u64::from(self.r54_trace.created);
                        self.r54_trace.executed += 1;
                        self.r54_trace.serial = self.r54_bundle_generation;
                        self.r44_unlit_draws += data.batches.len() as u32;
                        self.r46_static_unlit_draws += data.batches.len() as u32;
                    }
                    continue;
                }

                // Draw before all ordinary geometry, so the R55 immutable
                // snapshot also includes the valid visible backdrop.
                if background_active {
                    self.background_pipeline.as_ref().unwrap().draw(&mut pass);
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    {
                        self.r56_background_trace.1 += 1;
                    }
                }

                // 3a. Opaque PBR Triangle draws
                pass.set_bind_group(0, pbr_global_group, &[]);
                pass.set_bind_group(1, pbr_draw_group, &[]);
                if self.supports_first_instance {
                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(..));
                }
                #[derive(Clone, Copy, PartialEq, Eq)]
                enum OpaqueLane {
                    General,
                    UntexturedUnlit,
                    StaticUnlit,
                }
                let chart_bindings = baked_bindings
                    .as_ref()
                    .zip(self.baked_lightmap_pipeline.as_ref())
                    .or_else(|| {
                        opacity_bindings
                            .as_ref()
                            .zip(self.opacity_mask_pipeline.as_ref())
                    });
                // Distinct private chart variants share contiguous record
                // linkage, but never each other's pipeline.
                #[cfg(not(target_arch = "wasm32"))]
                let chart_bindings = if strict_diffuse {
                    opacity_bindings
                        .as_ref()
                        .zip(self.diffuse_roughness_pipeline.as_ref())
                } else if strict_specular {
                    opacity_bindings
                        .as_ref()
                        .zip(self.specular_maps_pipeline.as_ref())
                } else if strict_sheen {
                    opacity_bindings
                        .as_ref()
                        .zip(self.sheen_maps_pipeline.as_ref())
                } else if strict_anisotropy {
                    opacity_bindings
                        .as_ref()
                        .zip(self.anisotropy_maps_pipeline.as_ref())
                } else if strict_clearcoat {
                    opacity_bindings
                        .as_ref()
                        .zip(self.clearcoat_factors_pipeline.as_ref())
                } else {
                    chart_bindings
                };
                #[cfg(not(target_arch = "wasm32"))]
                let section_or_displacement = clip_bindings
                    .as_ref()
                    .zip(self.world_clip_pipeline.as_ref())
                    .or_else(|| {
                        displacement_bindings
                            .as_ref()
                            .zip(self.displacement_pipeline.as_ref())
                    });
                let mut cur_pbr_state: Option<(OpaqueLane, OpaqueFaceCull)> = None;
                let mut static_group_bound = false;
                for batch in &data.batches {
                    if batch.transparent {
                        break;
                    }
                    let specialized = batch.untextured_unlit_opaque;
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    let specialized = specialized && !self.r44_force_general_unlit;
                    let static_unlit = specialized && batch.static_unlit_opaque;
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    let static_unlit = static_unlit && !self.r46_force_r44_vertex;
                    let lane = if static_unlit {
                        OpaqueLane::StaticUnlit
                    } else if specialized {
                        OpaqueLane::UntexturedUnlit
                    } else {
                        OpaqueLane::General
                    };
                    // Preserve the old group and packed record order, but
                    // draw each contiguous color-cull run with its own winding.
                    for (range, cull) in batch.color_runs() {
                        if let Some(runs) = depth_only_plan
                            .as_ref()
                            .and_then(|map| map.runs(range.clone()))
                        {
                            debug_assert!(static_unlit);
                            let mesh = self.cache.mesh(batch.key.mesh);
                            let depth_pipeline = self.depth_only_pipeline.as_ref().unwrap();
                            let ordinary_pipeline = match cull {
                                OpaqueFaceCull::Ccw => &pipe.static_unlit_opaque_cull,
                                OpaqueFaceCull::Cw => &pipe.static_unlit_opaque_reflected_cull,
                                OpaqueFaceCull::Both => &pipe.static_unlit_opaque_double,
                            };
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            for (span, depth_only) in runs {
                                pass.set_pipeline(if depth_only {
                                    depth_pipeline.pipeline(cull)
                                } else {
                                    ordinary_pipeline
                                });
                                pass.set_bind_group(1, static_unlit_draw_group, &[]);
                                if self.supports_first_instance {
                                    pass.draw_indexed(0..mesh.count, 0, span);
                                } else {
                                    let off = u64::from(span.start) * 4;
                                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                    pass.draw_indexed(0..mesh.count, 0, 0..(span.end - span.start));
                                }
                                #[cfg(all(test, not(target_arch = "wasm32")))]
                                {
                                    self.r44_unlit_draws += 1;
                                    self.r46_static_unlit_draws += 1;
                                    self.r54_trace.direct += 1;
                                }
                            }
                            // Restore the ordinary lane/pipeline on the next
                            // span. The current group 1 is the static layout.
                            cur_pbr_state = None;
                            static_group_bound = true;
                            continue;
                        }
                        // IBL occlusion selects only original packed
                        // records, using the exact ordinary material group.
                        #[cfg(not(target_arch = "wasm32"))]
                        if let Some(runs) = ibl_selection
                            .as_ref()
                            .and_then(|selection| selection.runs(range.clone()))
                        {
                            debug_assert!(matches!(lane, OpaqueLane::General));
                            let mesh = self.cache.mesh(batch.key.mesh);
                            let variant = self.ibl_occlusion_pipeline.as_ref().unwrap();
                            let ordinary = match cull {
                                OpaqueFaceCull::Ccw => &pipe.pbr_opaque_cull,
                                OpaqueFaceCull::Cw => &pipe.pbr_opaque_reflected_cull,
                                OpaqueFaceCull::Both => &pipe.pbr_opaque_double,
                            };
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            for (span, selected) in runs {
                                pass.set_pipeline(if selected.is_some() {
                                    variant.pipeline(cull)
                                } else {
                                    ordinary
                                });
                                pass.set_bind_group(1, pbr_draw_group, &[]);
                                pass.set_bind_group(
                                    2,
                                    self.cache.material_group(batch.key.textures),
                                    &[],
                                );
                                pass.set_bind_group(3, &mesh.morph_group, &[]);
                                if self.supports_first_instance {
                                    pass.draw_indexed(0..mesh.count, 0, span);
                                } else {
                                    let off = u64::from(span.start) * 4;
                                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                    pass.draw_indexed(0..mesh.count, 0, 0..(span.end - span.start));
                                }
                                #[cfg(all(test, not(target_arch = "wasm32")))]
                                {
                                    self.r54_trace.direct += 1;
                                }
                            }
                            cur_pbr_state = None;
                            static_group_bound = false;
                            continue;
                        }
                        // Flat shading selects only original packed
                        // records, using the exact ordinary material group.
                        #[cfg(not(target_arch = "wasm32"))]
                        if let Some(runs) = flat_selection
                            .as_ref()
                            .and_then(|selection| selection.runs(range.clone()))
                        {
                            debug_assert!(matches!(lane, OpaqueLane::General));
                            let mesh = self.cache.mesh(batch.key.mesh);
                            let variant = self.flat_shading_pipeline.as_ref().unwrap();
                            let ordinary = match cull {
                                OpaqueFaceCull::Ccw => &pipe.pbr_opaque_cull,
                                OpaqueFaceCull::Cw => &pipe.pbr_opaque_reflected_cull,
                                OpaqueFaceCull::Both => &pipe.pbr_opaque_double,
                            };
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            for (span, selected) in runs {
                                pass.set_pipeline(if selected.is_some() {
                                    variant.pipeline(cull)
                                } else {
                                    ordinary
                                });
                                pass.set_bind_group(1, pbr_draw_group, &[]);
                                pass.set_bind_group(
                                    2,
                                    self.cache.material_group(batch.key.textures),
                                    &[],
                                );
                                pass.set_bind_group(3, &mesh.morph_group, &[]);
                                if self.supports_first_instance {
                                    pass.draw_indexed(0..mesh.count, 0, span);
                                } else {
                                    let off = u64::from(span.start) * 4;
                                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                    pass.draw_indexed(0..mesh.count, 0, 0..(span.end - span.start));
                                }
                                #[cfg(all(test, not(target_arch = "wasm32")))]
                                {
                                    self.r54_trace.direct += 1;
                                }
                            }
                            cur_pbr_state = None;
                            static_group_bound = false;
                            continue;
                        }
                        // The separate baked, opacity and clearcoat profiles
                        // use the General opaque lane. They cannot compose.
                        // Split only active contiguous spans, preserving
                        // winding, group order and the ordinary packed rows.
                        if let Some((bindings, pipeline)) = chart_bindings
                            && let Some(runs) = bindings.runs(range.clone())
                        {
                            debug_assert!(matches!(lane, OpaqueLane::General));
                            let mesh = self.cache.mesh(batch.key.mesh);
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            for (span, group) in runs {
                                let (selected, material) = match group {
                                    Some(group) => (pipeline.pipeline(cull), bindings.group(group)),
                                    None => (
                                        match cull {
                                            OpaqueFaceCull::Ccw => &pipe.pbr_opaque_cull,
                                            OpaqueFaceCull::Cw => &pipe.pbr_opaque_reflected_cull,
                                            OpaqueFaceCull::Both => &pipe.pbr_opaque_double,
                                        },
                                        self.cache.material_group(batch.key.textures),
                                    ),
                                };
                                pass.set_pipeline(selected);
                                pass.set_bind_group(1, pbr_draw_group, &[]);
                                pass.set_bind_group(2, material, &[]);
                                pass.set_bind_group(3, &mesh.morph_group, &[]);
                                if self.supports_first_instance {
                                    pass.draw_indexed(0..mesh.count, 0, span);
                                } else {
                                    let off = u64::from(span.start) * 4;
                                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                    pass.draw_indexed(0..mesh.count, 0, 0..(span.end - span.start));
                                }
                                #[cfg(all(test, not(target_arch = "wasm32")))]
                                {
                                    self.r54_trace.direct += 1;
                                }
                            }
                            // The next ordinary run must restore its exact
                            // general or static pipeline and material layout.
                            cur_pbr_state = None;
                            static_group_bound = false;
                            continue;
                        }
                        // Selected fog uses the private General entry alone.
                        // Preserve the *ordinary* static/untextured/General lane for
                        // every unbound span, even within this same packed batch.
                        #[cfg(not(target_arch = "wasm32"))]
                        if let Some(bindings) = &fog_bindings
                            && let Some(runs) = bindings.runs(range.clone())
                        {
                            let variant = self.view_depth_fog_pipeline.as_ref().unwrap();
                            let mesh = self.cache.mesh(batch.key.mesh);
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            for (span, group) in runs {
                                let selected = group.is_some();
                                let ordinary_lane =
                                    if selected { OpaqueLane::General } else { lane };
                                let static_span = ordinary_lane == OpaqueLane::StaticUnlit;
                                let ordinary_pipeline = match (ordinary_lane, cull) {
                                    (OpaqueLane::General, OpaqueFaceCull::Ccw) => {
                                        &pipe.pbr_opaque_cull
                                    }
                                    (OpaqueLane::General, OpaqueFaceCull::Cw) => {
                                        &pipe.pbr_opaque_reflected_cull
                                    }
                                    (OpaqueLane::General, OpaqueFaceCull::Both) => {
                                        &pipe.pbr_opaque_double
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Ccw) => {
                                        &pipe.untextured_unlit_opaque_cull
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Cw) => {
                                        &pipe.untextured_unlit_opaque_reflected_cull
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Both) => {
                                        &pipe.untextured_unlit_opaque_double
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Ccw) => {
                                        &pipe.static_unlit_opaque_cull
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Cw) => {
                                        &pipe.static_unlit_opaque_reflected_cull
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Both) => {
                                        &pipe.static_unlit_opaque_double
                                    }
                                };
                                pass.set_pipeline(if selected {
                                    variant.pipeline(cull)
                                } else {
                                    ordinary_pipeline
                                });
                                pass.set_bind_group(
                                    1,
                                    if static_span {
                                        static_unlit_draw_group
                                    } else {
                                        pbr_draw_group
                                    },
                                    &[],
                                );
                                static_group_bound = static_span;
                                if !static_span {
                                    let material = group.map_or_else(
                                        || self.cache.material_group(batch.key.textures),
                                        |g| bindings.group(g),
                                    );
                                    pass.set_bind_group(2, material, &[]);
                                    pass.set_bind_group(3, &mesh.morph_group, &[]);
                                }
                                if self.supports_first_instance {
                                    pass.draw_indexed(0..mesh.count, 0, span);
                                } else {
                                    let off = u64::from(span.start) * 4;
                                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                    pass.draw_indexed(0..mesh.count, 0, 0..(span.end - span.start));
                                }
                                #[cfg(all(test, not(target_arch = "wasm32")))]
                                {
                                    self.r44_unlit_draws += u32::from(specialized && !selected);
                                    self.r46_static_unlit_draws += u32::from(static_span);
                                    self.r54_trace.direct += 1;
                                }
                            }
                            cur_pbr_state = None;
                            continue;
                        }
                        // World clip and displacement each have independent
                        // private General pipelines and immutable packed bindings.
                        // Unbound spans retain the ordinary static/untextured/General lane.
                        #[cfg(not(target_arch = "wasm32"))]
                        if let Some((bindings, variant)) = section_or_displacement
                            && let Some(runs) = bindings.runs(range.clone())
                        {
                            let mesh = self.cache.mesh(batch.key.mesh);
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            for (span, group) in runs {
                                let selected = group.is_some();
                                let ordinary_lane =
                                    if selected { OpaqueLane::General } else { lane };
                                let static_span = ordinary_lane == OpaqueLane::StaticUnlit;
                                let ordinary_pipeline = match (ordinary_lane, cull) {
                                    (OpaqueLane::General, OpaqueFaceCull::Ccw) => {
                                        &pipe.pbr_opaque_cull
                                    }
                                    (OpaqueLane::General, OpaqueFaceCull::Cw) => {
                                        &pipe.pbr_opaque_reflected_cull
                                    }
                                    (OpaqueLane::General, OpaqueFaceCull::Both) => {
                                        &pipe.pbr_opaque_double
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Ccw) => {
                                        &pipe.untextured_unlit_opaque_cull
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Cw) => {
                                        &pipe.untextured_unlit_opaque_reflected_cull
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Both) => {
                                        &pipe.untextured_unlit_opaque_double
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Ccw) => {
                                        &pipe.static_unlit_opaque_cull
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Cw) => {
                                        &pipe.static_unlit_opaque_reflected_cull
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Both) => {
                                        &pipe.static_unlit_opaque_double
                                    }
                                };
                                pass.set_pipeline(if selected {
                                    variant.pipeline(cull)
                                } else {
                                    ordinary_pipeline
                                });
                                pass.set_bind_group(
                                    1,
                                    if static_span {
                                        static_unlit_draw_group
                                    } else {
                                        pbr_draw_group
                                    },
                                    &[],
                                );
                                static_group_bound = static_span;
                                if !static_span {
                                    let material = group.map_or_else(
                                        || self.cache.material_group(batch.key.textures),
                                        |g| bindings.group(g),
                                    );
                                    pass.set_bind_group(2, material, &[]);
                                    pass.set_bind_group(3, &mesh.morph_group, &[]);
                                }
                                if self.supports_first_instance {
                                    pass.draw_indexed(0..mesh.count, 0, span);
                                } else {
                                    let off = u64::from(span.start) * 4;
                                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                    pass.draw_indexed(0..mesh.count, 0, 0..(span.end - span.start));
                                }
                                #[cfg(all(test, not(target_arch = "wasm32")))]
                                {
                                    self.r44_unlit_draws += u32::from(specialized && !selected);
                                    self.r46_static_unlit_draws += u32::from(static_span);
                                    self.r54_trace.direct += 1;
                                }
                            }
                            cur_pbr_state = None;
                            continue;
                        }
                        // An active capture changes only its original packed color span.
                        // Ordinary spans, including neighbors in the same batch,
                        // still use the exact authored material and specialized lane.
                        let display_runs = display_bindings
                            .as_ref()
                            .and_then(|bindings| bindings.runs(range.clone()));
                        let ordinary_range = display_runs.is_none().then_some((range, None));
                        for (range, display_group) in
                            display_runs.into_iter().flatten().chain(ordinary_range)
                        {
                            let static_unlit = static_unlit && display_group.is_none();
                            let lane = if display_group.is_some() {
                                OpaqueLane::General
                            } else {
                                lane
                            };
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            {
                                self.r44_unlit_draws +=
                                    u32::from(specialized && display_group.is_none());
                                self.r46_static_unlit_draws += u32::from(static_unlit);
                            }
                            let state = (lane, cull);
                            if cur_pbr_state != Some(state) {
                                pass.set_pipeline(match state {
                                    (OpaqueLane::General, OpaqueFaceCull::Ccw) => {
                                        &pipe.pbr_opaque_cull
                                    }
                                    (OpaqueLane::General, OpaqueFaceCull::Cw) => {
                                        &pipe.pbr_opaque_reflected_cull
                                    }
                                    (OpaqueLane::General, OpaqueFaceCull::Both) => {
                                        &pipe.pbr_opaque_double
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Ccw) => {
                                        &pipe.untextured_unlit_opaque_cull
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Cw) => {
                                        &pipe.untextured_unlit_opaque_reflected_cull
                                    }
                                    (OpaqueLane::UntexturedUnlit, OpaqueFaceCull::Both) => {
                                        &pipe.untextured_unlit_opaque_double
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Ccw) => {
                                        &pipe.static_unlit_opaque_cull
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Cw) => {
                                        &pipe.static_unlit_opaque_reflected_cull
                                    }
                                    (OpaqueLane::StaticUnlit, OpaqueFaceCull::Both) => {
                                        &pipe.static_unlit_opaque_double
                                    }
                                });
                                cur_pbr_state = Some(state);
                            }
                            if static_group_bound != static_unlit {
                                pass.set_bind_group(
                                    1,
                                    if static_unlit {
                                        static_unlit_draw_group
                                    } else {
                                        pbr_draw_group
                                    },
                                    &[],
                                );
                                static_group_bound = static_unlit;
                            }
                            let mesh = self.cache.mesh(batch.key.mesh);
                            if !static_unlit {
                                let mat_bg = display_group.map_or_else(
                                    || self.cache.material_group(batch.key.textures),
                                    |group| display_bindings.as_ref().unwrap().group(group),
                                );
                                pass.set_bind_group(2, mat_bg, &[]);
                                pass.set_bind_group(3, &mesh.morph_group, &[]);
                            }
                            pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                            pass.set_index_buffer(
                                mesh.indices.slice(..),
                                wgpu::IndexFormat::Uint32,
                            );
                            if self.supports_first_instance {
                                pass.draw_indexed(0..mesh.count, 0, range.clone());
                            } else {
                                let off = u64::from(range.start) * 4;
                                pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                pass.draw_indexed(0..mesh.count, 0, 0..(range.end - range.start));
                            }
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            {
                                self.r54_trace.direct += 1;
                            }
                        }
                    }
                }

                // 3b. LineList & PointList mesh draws
                if !data.line_batches.is_empty() {
                    pass.set_pipeline(&pipe.pbr_lines);
                    // The raw opaque paths previously relied on the PBR
                    // group bound before the triangle loop. Restore it if
                    // the last triangle had the independent static layout.
                    if static_group_bound {
                        pass.set_bind_group(1, pbr_draw_group, &[]);
                        static_group_bound = false;
                    }
                    for batch in &data.line_batches {
                        let mesh = self.cache.mesh(batch.key.mesh);
                        let mat_bg = self.cache.material_group(batch.key.textures);
                        pass.set_bind_group(2, mat_bg, &[]);
                        pass.set_bind_group(3, &mesh.morph_group, &[]);
                        if batch.uses_raw_mask_lines(&data.draw_records) {
                            let expanded = mesh.raw_mask_lines.as_ref().ok_or(
                                GpuError::InvalidFrame("raw MASK line buffer not prepared"),
                            )?;
                            pass.set_vertex_buffer(0, expanded.slice(..));
                            if self.supports_first_instance {
                                pass.draw(0..mesh.count, batch.range.clone());
                            } else {
                                let off = u64::from(batch.range.start) * 4;
                                pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                                pass.draw(0..mesh.count, 0..(batch.range.end - batch.range.start));
                            }
                            continue;
                        }
                        pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                        pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                        if self.supports_first_instance {
                            pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
                        } else {
                            let off = u64::from(batch.range.start) * 4;
                            pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                            pass.draw_indexed(
                                0..mesh.count,
                                0,
                                0..(batch.range.end - batch.range.start),
                            );
                        }
                    }
                }
                if !data.point_batches.is_empty() {
                    pass.set_pipeline(&pipe.pbr_points);
                    if static_group_bound {
                        pass.set_bind_group(1, pbr_draw_group, &[]);
                    }
                    for batch in &data.point_batches {
                        let mesh = self.cache.mesh(batch.key.mesh);
                        let mat_bg = self.cache.material_group(batch.key.textures);
                        pass.set_bind_group(2, mat_bg, &[]);
                        pass.set_bind_group(3, &mesh.morph_group, &[]);
                        pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                        pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                        if self.supports_first_instance {
                            pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
                        } else {
                            let off = u64::from(batch.range.start) * 4;
                            pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                            pass.draw_indexed(
                                0..mesh.count,
                                0,
                                0..(batch.range.end - batch.range.start),
                            );
                        }
                    }
                }

                // 3b. Wide lines, sized points and sprites
                if !data.flat_batches.is_empty() {
                    pass.set_pipeline(&pipe.flat_opaque);
                    pass.set_vertex_buffer(0, self.cache.flat_vertices.slice(..));
                    for batch in &data.flat_batches {
                        let texture = self.cache.single_tex_group(batch.key.textures[0]);
                        pass.set_bind_group(0, texture, &[]);
                        pass.draw(batch.range.clone(), 0..1);
                    }
                }

                // 4a. Opaque Custom `tria-shader` draws
                if data.custom_draws.iter().any(|d| !d.transparent) {
                    pass.set_bind_group(0, &pipe.custom_frame_group, &[]);
                    if self.supports_first_instance {
                        pass.set_vertex_buffer(1, self.cache.custom_instances.slice(..));
                    }
                    for item in data.custom_draws.iter().filter(|d| !d.transparent) {
                        let cpipe = self.cache.custom_pipeline(
                            &item.shader.wgsl,
                            CustomPipelineState {
                                transparent: false,
                                double_sided: item.double_sided,
                                sample_count: pipe.samples,
                                format: pipe.hdr_format,
                            },
                        );
                        let mesh = self.cache.mesh(item.mesh_key);
                        let pbg = self.cache.custom_tex_group(item.base_tex_key);
                        pass.set_pipeline(cpipe);
                        let params_offset = item.params_index * 256;
                        pass.set_bind_group(1, pbg, &[params_offset]);
                        pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                        pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                        if self.supports_first_instance {
                            pass.draw_indexed(
                                0..mesh.count,
                                0,
                                item.instance_index..item.instance_index + 1,
                            );
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r106_custom_instance_tests::record_draw(
                                item.transparent,
                                item.instance_index,
                                item.instance_index,
                                0,
                                mesh.count,
                            );
                        } else {
                            let off =
                                u64::from(item.instance_index) * size_of::<CustomInstance>() as u64;
                            pass.set_vertex_buffer(1, self.cache.custom_instances.slice(off..));
                            pass.draw_indexed(0..mesh.count, 0, 0..1);
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r106_custom_instance_tests::record_draw(
                                item.transparent,
                                item.instance_index,
                                0,
                                off,
                                mesh.count,
                            );
                        }
                        #[cfg(all(test, not(target_arch = "wasm32")))]
                        r104_custom_uniform_tests::record_draw(
                            item.transparent,
                            item.instance_index,
                            params_offset,
                            mesh.count,
                        );
                    }
                }

                // The admitted sole transparent draw is encoded in the new
                // LOAD pass, after capturing the complete ordinary opaque pass.
                if screen.is_some() {
                    continue;
                }
                // 3c. Transparent standard draws (sorted back-to-front)
                if data.batches.iter().any(|b| b.transparent) {
                    if self.supports_first_instance {
                        pass.set_vertex_buffer(1, self.cache.draw_ids.slice(..));
                    }
                    let mut cur_t_pipeline: Option<(Topology, bool)> = None;
                    for batch in data.batches.iter().filter(|b| b.transparent) {
                        if batch.flat {
                            let texture = self.cache.single_tex_group(batch.key.textures[0]);
                            pass.set_pipeline(&pipe.flat_transparent);
                            pass.set_bind_group(0, texture, &[]);
                            pass.set_vertex_buffer(0, self.cache.flat_vertices.slice(..));
                            pass.draw(batch.range.clone(), 0..1);
                            cur_t_pipeline = None;
                            continue;
                        }
                        if cur_t_pipeline.is_none() {
                            pass.set_bind_group(0, pbr_global_group, &[]);
                            pass.set_bind_group(1, pbr_draw_group, &[]);
                        }
                        let state = (
                            batch.key.topology,
                            batch.key.topology != Topology::TriangleList || batch.key.double_sided,
                        );
                        #[cfg(not(target_arch = "wasm32"))]
                        let additive_pipeline = additive_plan.as_ref().and_then(|map| {
                            map.contains(batch.range.start)
                                .then(|| self.additive_blend_pipeline.as_ref().unwrap())
                        });
                        #[cfg(target_arch = "wasm32")]
                        let additive_pipeline: Option<
                            &wgpu::RenderPipeline,
                        > = None;
                        if let Some(pipeline) = additive_pipeline {
                            // The verified selected record is one ordinary
                            // transparent triangle batch. Reset the ordinary
                            // pipeline cache so the next unbound record restores it.
                            pass.set_pipeline(pipeline);
                            cur_t_pipeline = None;
                        } else if cur_t_pipeline != Some(state) {
                            pass.set_pipeline(match state {
                                (Topology::TriangleList, false) => &pipe.pbr_transparent_cull,
                                (Topology::TriangleList, true) => &pipe.pbr_transparent_double,
                                (Topology::LineList, _) => &pipe.pbr_lines_transparent,
                                (Topology::PointList, _) => &pipe.pbr_points_transparent,
                            });
                            cur_t_pipeline = Some(state);
                        }
                        let mesh = self.cache.mesh(batch.key.mesh);
                        let mat_bg = self.cache.material_group(batch.key.textures);
                        pass.set_bind_group(2, mat_bg, &[]);
                        pass.set_bind_group(3, &mesh.morph_group, &[]);
                        pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                        pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                        if self.supports_first_instance {
                            pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
                        } else {
                            let off = u64::from(batch.range.start) * 4;
                            pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                            pass.draw_indexed(
                                0..mesh.count,
                                0,
                                0..(batch.range.end - batch.range.start),
                            );
                        }
                    }
                }

                // 4b. Transparent Custom `tria-shader` draws
                if data.custom_draws.iter().any(|d| d.transparent) {
                    pass.set_bind_group(0, &pipe.custom_frame_group, &[]);
                    if self.supports_first_instance {
                        pass.set_vertex_buffer(1, self.cache.custom_instances.slice(..));
                    }
                    for item in data.custom_draws.iter().filter(|d| d.transparent) {
                        let cpipe = self.cache.custom_pipeline(
                            &item.shader.wgsl,
                            CustomPipelineState {
                                transparent: true,
                                double_sided: item.double_sided,
                                sample_count: pipe.samples,
                                format: pipe.hdr_format,
                            },
                        );
                        let mesh = self.cache.mesh(item.mesh_key);
                        let pbg = self.cache.custom_tex_group(item.base_tex_key);
                        pass.set_pipeline(cpipe);
                        let params_offset = item.params_index * 256;
                        pass.set_bind_group(1, pbg, &[params_offset]);
                        pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                        pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                        if self.supports_first_instance {
                            pass.draw_indexed(
                                0..mesh.count,
                                0,
                                item.instance_index..item.instance_index + 1,
                            );
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r106_custom_instance_tests::record_draw(
                                item.transparent,
                                item.instance_index,
                                item.instance_index,
                                0,
                                mesh.count,
                            );
                        } else {
                            let off =
                                u64::from(item.instance_index) * size_of::<CustomInstance>() as u64;
                            pass.set_vertex_buffer(1, self.cache.custom_instances.slice(off..));
                            pass.draw_indexed(0..mesh.count, 0, 0..1);
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r106_custom_instance_tests::record_draw(
                                item.transparent,
                                item.instance_index,
                                0,
                                off,
                                mesh.count,
                            );
                        }
                        #[cfg(all(test, not(target_arch = "wasm32")))]
                        r104_custom_uniform_tests::record_draw(
                            item.transparent,
                            item.instance_index,
                            params_offset,
                            mesh.count,
                        );
                    }
                }

                // 5. GPU 3D Gaussian Splatting (depth-tested against opaque geometry)
                if !data.splat_instances.is_empty() {
                    pass.set_pipeline(&pipe.splats);
                    pass.set_bind_group(0, &pipe.splat_vp_group, &[]);
                    pass.set_vertex_buffer(0, self.cache.quad_vertices.slice(..));
                    pass.set_vertex_buffer(1, self.cache.splat_instances.slice(..));
                    pass.set_index_buffer(
                        self.cache.quad_indices.slice(..),
                        wgpu::IndexFormat::Uint16,
                    );
                    pass.draw_indexed(0..6, 0, 0..data.splat_instances.len() as u32);
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    r103_splat_upload_tests::record_draw(
                        0..6,
                        0..data.splat_instances.len() as u32,
                    );
                }

                // 6. GPU Instanced Billboard Particles (additive & alpha)
                if !data.particle_batches.is_empty() {
                    pass.set_vertex_buffer(0, self.cache.quad_vertices.slice(..));
                    if self.supports_first_instance {
                        pass.set_vertex_buffer(1, self.cache.particle_instances.slice(..));
                    }
                    pass.set_index_buffer(
                        self.cache.quad_indices.slice(..),
                        wgpu::IndexFormat::Uint16,
                    );
                    for pb in &data.particle_batches {
                        pass.set_pipeline(if pb.additive {
                            &pipe.particles_additive
                        } else {
                            &pipe.particles_alpha
                        });
                        pass.set_bind_group(
                            0,
                            if pb.texture_key != 0 {
                                &pipe.particle_cam_tex_group
                            } else {
                                &pipe.particle_cam_plain_group
                            },
                            &[],
                        );
                        pass.set_bind_group(1, self.cache.single_tex_group(pb.texture_key), &[]);
                        if self.supports_first_instance {
                            pass.draw_indexed(0..6, 0, pb.range.clone());
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r102_particle_upload_tests::record_draw(
                                pb.range.clone(),
                                0,
                                pb.range.clone(),
                                pb.additive,
                                pb.texture_key != 0,
                                true,
                            );
                        } else {
                            let off =
                                u64::from(pb.range.start) * size_of::<ParticleInstanceGpu>() as u64;
                            pass.set_vertex_buffer(1, self.cache.particle_instances.slice(off..));
                            pass.draw_indexed(0..6, 0, 0..(pb.range.end - pb.range.start));
                            #[cfg(all(test, not(target_arch = "wasm32")))]
                            r102_particle_upload_tests::record_draw(
                                pb.range.clone(),
                                off,
                                0..(pb.range.end - pb.range.start),
                                pb.additive,
                                pb.texture_key != 0,
                                false,
                            );
                        }
                    }
                }

                // 6b. World-space Debug Wireframe Lines
                if !data.debug_line_batches.is_empty() {
                    pass.set_bind_group(0, &pipe.custom_frame_group, &[]);
                    pass.set_vertex_buffer(0, self.cache.debug_lines.slice(..));
                    for db in &data.debug_line_batches {
                        pass.set_pipeline(if db.depth_test {
                            &pipe.debug_lines_depth
                        } else {
                            &pipe.debug_lines_overlay
                        });
                        pass.draw(db.range.clone(), 0..1);
                    }
                }
                continue;
            }

            #[cfg(not(target_arch = "wasm32"))]
            if Some(pass_id) == plan.pass_depth_capture {
                let capture = pending_depth_capture
                    .as_ref()
                    .ok_or(GpuError::InvalidFrame(
                        "missing opaque depth capture destination",
                    ))?;
                if plan.key.sample_count == 4 {
                    depth_capture::encode_min4(
                        &self.device,
                        &mut encoder,
                        pool.view(plan.res_depth),
                        capture,
                    );
                } else {
                    encoder.copy_texture_to_texture(
                        pool.slot(plan.res_depth)._texture.as_image_copy(),
                        capture.texture().as_image_copy(),
                        extent(width, height),
                    );
                }
                continue;
            }
            if Some(pass_id) == plan.pass_screen_snapshot {
                for (src, dst) in [
                    (plan.res_hdr_color, plan.res_screen_color.unwrap()),
                    (plan.res_depth, plan.res_screen_depth.unwrap()),
                ] {
                    encoder.copy_texture_to_texture(
                        pool.slot(src)._texture.as_image_copy(),
                        pool.slot(dst)._texture.as_image_copy(),
                        extent(width, height),
                    );
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    {
                        self.r55_trace.0 += 1;
                    }
                }
                continue;
            }
            if Some(pass_id) == plan.pass_screen_glass {
                let active = screen.expect("active screen glass");
                #[cfg(not(target_arch = "wasm32"))]
                let optical = if screen_medium.is_some() {
                    self.screen_absorption_pipeline.as_ref().unwrap()
                } else {
                    self.screen_refraction_pipeline.as_ref().unwrap()
                };
                #[cfg(target_arch = "wasm32")]
                let optical = self.screen_refraction_pipeline.as_ref().unwrap();
                let batch = &data.batches[active.batch_index];
                let mesh = self.cache.mesh(batch.key.mesh);
                let material = optical.bind_group(
                    &self.device,
                    &self.cache,
                    pool.view(plan.res_screen_color.unwrap()),
                    pool.view(plan.res_screen_depth.unwrap()),
                );
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria screen glass LOAD"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: pool.view(plan.res_hdr_color),
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Load,
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                        view: pool.view(plan.res_depth),
                        depth_ops: Some(wgpu::Operations {
                            load: wgpu::LoadOp::Load,
                            store: wgpu::StoreOp::Store,
                        }),
                        stencil_ops: None,
                    }),
                    timestamp_writes: None,
                    occlusion_query_set: None,
                });
                pass.set_pipeline(&optical.pipeline);
                pass.set_bind_group(0, pbr_global_group, &[]);
                pass.set_bind_group(1, pbr_draw_group, &[]);
                pass.set_bind_group(2, &material, &[]);
                pass.set_bind_group(3, &mesh.morph_group, &[]);
                pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                if self.supports_first_instance {
                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(..));
                    pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
                } else {
                    let off = u64::from(batch.range.start) * 4;
                    pass.set_vertex_buffer(1, self.cache.draw_ids.slice(off..));
                    pass.draw_indexed(0..mesh.count, 0, 0..1);
                }
                #[cfg(all(test, not(target_arch = "wasm32")))]
                {
                    self.r55_trace.1 += 1;
                }
                continue;
            }

            // --- Pass 6.5a: Multi-mip R32Float Hi-Z Depth Pyramid (Tier 0) ---
            if Some(pass_id) == plan.pass_hiz {
                if let (Some(adv), Some(hiz_res)) = (&pipe.advanced, plan.res_hiz_depth) {
                    let depth_view = pool.view(plan.res_depth);
                    let is_msaa = self.effective_samples > 1;
                    let (copy_layout, copy_pipe, depth_binding) = if is_msaa {
                        (&adv.depth_4x_layout, &adv.hiz_copy_4x, 1)
                    } else {
                        (&adv.depth_1x_layout, &adv.hiz_copy_1x, 0)
                    };
                    let copy_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                        label: Some("Tria Hi-Z depth copy bg"),
                        layout: copy_layout,
                        entries: &[wgpu::BindGroupEntry {
                            binding: depth_binding,
                            resource: wgpu::BindingResource::TextureView(depth_view),
                        }],
                    });
                    {
                        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                            label: Some("Tria Pass 6.5a: Hi-Z mip 0"),
                            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                                view: pool.mip_view(hiz_res, 0),
                                resolve_target: None,
                                ops: wgpu::Operations {
                                    load: wgpu::LoadOp::Clear(wgpu::Color::WHITE),
                                    store: wgpu::StoreOp::Store,
                                },
                            })],
                            ..Default::default()
                        });
                        pass.set_pipeline(copy_pipe);
                        pass.set_bind_group(0, &adv.common_group, &[]);
                        pass.set_bind_group(1, &copy_bg, &[]);
                        pass.draw(0..3, 0..1);
                    }
                    for mip in 1..plan.hiz_mip_count {
                        let down_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                            label: Some("Tria Hi-Z downsample bg"),
                            layout: &adv.hiz_down_layout,
                            entries: &[wgpu::BindGroupEntry {
                                binding: 2,
                                resource: wgpu::BindingResource::TextureView(
                                    pool.mip_view(hiz_res, mip - 1),
                                ),
                            }],
                        });
                        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                            label: Some("Tria Pass 6.5a: Hi-Z downsample"),
                            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                                view: pool.mip_view(hiz_res, mip),
                                resolve_target: None,
                                ops: wgpu::Operations {
                                    load: wgpu::LoadOp::Clear(wgpu::Color::WHITE),
                                    store: wgpu::StoreOp::Store,
                                },
                            })],
                            ..Default::default()
                        });
                        pass.set_pipeline(&adv.hiz_downsample);
                        pass.set_bind_group(0, &adv.common_group, &[]);
                        pass.set_bind_group(1, &down_bg, &[]);
                        pass.draw(0..3, 0..1);
                    }
                }
                continue;
            }

            // --- Pass 6.5b: Hi-Z Screen-Space Reflections (Tier 0) ---
            if Some(pass_id) == plan.pass_ssr {
                if let (Some(adv), Some(hiz_res), Some(ssr_res)) =
                    (&pipe.advanced, plan.res_hiz_depth, plan.res_ssr_color)
                {
                    let ssr_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                        label: Some("Tria SSR inputs bg"),
                        layout: &adv.ssr_layout,
                        entries: &[
                            wgpu::BindGroupEntry {
                                binding: 2,
                                resource: wgpu::BindingResource::TextureView(pool.view(hiz_res)),
                            },
                            wgpu::BindGroupEntry {
                                binding: 3,
                                resource: wgpu::BindingResource::TextureView(
                                    pool.view(plan.res_hdr_color),
                                ),
                            },
                        ],
                    });
                    let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                        label: Some("Tria Pass 6.5b: Hi-Z SSR"),
                        color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                            view: pool.view(ssr_res),
                            resolve_target: None,
                            ops: wgpu::Operations {
                                load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                                store: wgpu::StoreOp::Store,
                            },
                        })],
                        ..Default::default()
                    });
                    pass.set_pipeline(&adv.ssr);
                    pass.set_bind_group(0, &adv.common_group, &[]);
                    pass.set_bind_group(1, &ssr_bg, &[]);
                    pass.draw(0..3, 0..1);
                }
                continue;
            }

            // --- Pass 6.5c (1/2): 3D Volumetric Froxel Compute Scattering (Tier 0) ---
            if Some(pass_id) == plan.pass_froxel_compute {
                if let (Some(adv), Some(froxel_hist)) = (&pipe.advanced, &self.froxel_history) {
                    let comp_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                        label: Some("Tria Froxel compute bg"),
                        layout: &adv.froxel_compute_layout,
                        entries: &[
                            wgpu::BindGroupEntry {
                                binding: 6,
                                resource: wgpu::BindingResource::TextureView(
                                    froxel_hist.read_view(),
                                ),
                            },
                            wgpu::BindGroupEntry {
                                binding: 7,
                                resource: wgpu::BindingResource::TextureView(
                                    froxel_hist.write_view(),
                                ),
                            },
                        ],
                    });
                    let mut cpass = encoder.begin_compute_pass(&wgpu::ComputePassDescriptor {
                        label: Some("Tria Pass 6.5c: Volumetric Froxel Scatter"),
                        timestamp_writes: None,
                    });
                    cpass.set_pipeline(&adv.froxel_scatter);
                    cpass.set_bind_group(0, &adv.common_group, &[]);
                    cpass.set_bind_group(1, &comp_bg, &[]);
                    cpass.dispatch_workgroups(
                        FROXEL_GRID_X.div_ceil(4),
                        FROXEL_GRID_Y.div_ceil(4),
                        1,
                    );
                }
                continue;
            }

            // --- Pass 6.5c (2/2): 3D Volumetric Froxel Composite (Tier 0) ---
            if Some(pass_id) == plan.pass_froxel_apply {
                if let (Some(adv), Some(hiz_res), Some(vol_res), Some(froxel_hist)) = (
                    &pipe.advanced,
                    plan.res_hiz_depth,
                    plan.res_vol_color,
                    &self.froxel_history,
                ) {
                    let src_hdr = plan.res_ssr_color.unwrap_or(plan.res_hdr_color);
                    let apply_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                        label: Some("Tria Froxel apply bg"),
                        layout: &adv.froxel_apply_layout,
                        entries: &[
                            wgpu::BindGroupEntry {
                                binding: 2,
                                resource: wgpu::BindingResource::TextureView(pool.view(hiz_res)),
                            },
                            wgpu::BindGroupEntry {
                                binding: 3,
                                resource: wgpu::BindingResource::TextureView(pool.view(src_hdr)),
                            },
                            wgpu::BindGroupEntry {
                                binding: 6,
                                resource: wgpu::BindingResource::TextureView(
                                    froxel_hist.write_view(),
                                ),
                            },
                        ],
                    });
                    let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                        label: Some("Tria Pass 6.5c: Volumetric Froxel Apply"),
                        color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                            view: pool.view(vol_res),
                            resolve_target: None,
                            ops: wgpu::Operations {
                                load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                                store: wgpu::StoreOp::Store,
                            },
                        })],
                        ..Default::default()
                    });
                    pass.set_pipeline(&adv.froxel_apply);
                    pass.set_bind_group(0, &adv.common_group, &[]);
                    pass.set_bind_group(1, &apply_bg, &[]);
                    pass.draw(0..3, 0..1);
                }
                continue;
            }

            // --- Pass 6.5d (1/2): Rg16Float Motion Velocity Pass (Tier 0) ---
            if Some(pass_id) == plan.pass_velocity {
                if let (Some(adv), Some(vel_res)) = (&pipe.advanced, plan.res_velocity) {
                    let depth_view = pool.view(plan.res_depth);
                    let is_msaa = self.effective_samples > 1;
                    let (vel_layout, vel_pipe, depth_binding) = if is_msaa {
                        (&adv.depth_4x_layout, &adv.velocity_4x, 1)
                    } else {
                        (&adv.depth_1x_layout, &adv.velocity_1x, 0)
                    };
                    let vel_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                        label: Some("Tria Velocity depth bg"),
                        layout: vel_layout,
                        entries: &[wgpu::BindGroupEntry {
                            binding: depth_binding,
                            resource: wgpu::BindingResource::TextureView(depth_view),
                        }],
                    });
                    let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                        label: Some("Tria Pass 6.5d: Velocity"),
                        color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                            view: pool.view(vel_res),
                            resolve_target: None,
                            ops: wgpu::Operations {
                                load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                                store: wgpu::StoreOp::Store,
                            },
                        })],
                        ..Default::default()
                    });
                    pass.set_pipeline(vel_pipe);
                    pass.set_bind_group(0, &adv.common_group, &[]);
                    pass.set_bind_group(1, &vel_bg, &[]);
                    pass.draw(0..3, 0..1);
                }
                continue;
            }

            // --- Pass 6.5d (2/2): Temporal Anti-Aliasing Resolve (Tier 0) ---
            if Some(pass_id) == plan.pass_taa {
                if let (Some(adv), Some(vel_res), Some(taa_hist)) =
                    (&pipe.advanced, plan.res_velocity, &self.taa_history)
                {
                    let src_hdr = plan
                        .res_vol_color
                        .or(plan.res_ssr_color)
                        .unwrap_or(plan.res_hdr_color);
                    let taa_bg = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                        label: Some("Tria TAA resolve bg"),
                        layout: &adv.taa_layout,
                        entries: &[
                            wgpu::BindGroupEntry {
                                binding: 3,
                                resource: wgpu::BindingResource::TextureView(pool.view(src_hdr)),
                            },
                            wgpu::BindGroupEntry {
                                binding: 4,
                                resource: wgpu::BindingResource::TextureView(taa_hist.read_view()),
                            },
                            wgpu::BindGroupEntry {
                                binding: 5,
                                resource: wgpu::BindingResource::TextureView(pool.view(vel_res)),
                            },
                        ],
                    });
                    let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                        label: Some("Tria Pass 6.5d: TAA Resolve"),
                        color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                            view: taa_hist.write_view(),
                            resolve_target: None,
                            ops: wgpu::Operations {
                                load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                                store: wgpu::StoreOp::Store,
                            },
                        })],
                        ..Default::default()
                    });
                    pass.set_pipeline(&adv.taa_resolve);
                    pass.set_bind_group(0, &adv.common_group, &[]);
                    pass.set_bind_group(1, &taa_bg, &[]);
                    pass.draw(0..3, 0..1);
                }
                continue;
            }

            // --- Pass 7a: Screen-Space Depth SSAO ---
            if Some(pass_id) == plan.pass_ssao {
                let raw_view = pool.view(plan.res_ssao_raw.unwrap());
                let depth_view = pool.view(plan.res_depth);
                let dummy_post_bg = make_post_bg(
                    &mut self.post_groups,
                    self.cache.white_view(),
                    &self.cache.black_view,
                    self.cache.white_view(),
                    None,
                );
                let msaa = pipe.ssao_4x_layout.as_ref().zip(pipe.ssao_4x.as_ref());
                let msaa = msaa.filter(|_| self.effective_samples > 1);
                let is_msaa = msaa.is_some();
                let (ssao_layout, ssao_pipe) =
                    msaa.unwrap_or((&pipe.ssao_1x_layout, &pipe.ssao_1x));
                let ssao_bg = self.post_groups.ssao(
                    &self.device,
                    ssao_layout,
                    &pipe.ssao_buf,
                    depth_view,
                    if is_msaa { 2 } else { 1 },
                );
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Pass 7a: SSAO"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: raw_view,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::WHITE),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(ssao_pipe);
                pass.set_bind_group(0, &dummy_post_bg, &[main_post_offset]);
                pass.set_bind_group(1, &ssao_bg, &[]);
                pass.draw(0..3, 0..1);
                continue;
            }

            if Some(pass_id) == plan.pass_ssao_blur {
                let raw_view = pool.view(plan.res_ssao_raw.unwrap());
                let blur_view = pool.view(plan.res_ssao_blur.unwrap());
                let bg = make_post_bg(
                    &mut self.post_groups,
                    raw_view,
                    &self.cache.black_view,
                    self.cache.white_view(),
                    None,
                );
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Pass 7a: SSAO blur"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: blur_view,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::WHITE),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(&pipe.ssao_blur);
                pass.set_bind_group(0, &bg, &[ssao_blur_offset.unwrap()]);
                pass.draw(0..3, 0..1);
                continue;
            }

            // --- Pass 7b: Bloom Downsample Mip Pyramid ---
            if let Some(level) = plan.pass_bloom_down.iter().position(|&p| p == pass_id) {
                let src_view = if level == 0 {
                    effect_view
                } else {
                    pool.view(plan.res_bloom_mips[level - 1])
                };
                let dst_view = pool.view(plan.res_bloom_mips[level]);
                let bg = make_post_bg(
                    &mut self.post_groups,
                    src_view,
                    &self.cache.black_view,
                    self.cache.white_view(),
                    None,
                );
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Pass 7b: Bloom downsample"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: dst_view,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(&pipe.bloom_down);
                pass.set_bind_group(0, &bg, &[bloom_down_offsets[level]]);
                pass.draw(0..3, 0..1);
                continue;
            }

            // --- Pass 7b: Bloom Tent Upsample Mip Pyramid (additive into destination mip) ---
            if let Some(up_idx) = plan.pass_bloom_up.iter().position(|&p| p == pass_id) {
                let dst_level = (plan.res_bloom_mips.len() - 2) - up_idx;
                let src_view = pool.view(plan.res_bloom_mips[dst_level + 1]);
                let dst_view = pool.view(plan.res_bloom_mips[dst_level]);
                let bg = make_post_bg(
                    &mut self.post_groups,
                    src_view,
                    &self.cache.black_view,
                    self.cache.white_view(),
                    None,
                );
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Pass 7b: Bloom upsample"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: dst_view,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Load,
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(&pipe.bloom_up);
                pass.set_bind_group(0, &bg, &[bloom_up_offsets[up_idx]]);
                pass.draw(0..3, 0..1);
                continue;
            }

            // --- Pass 7c: HDR Post Composite (Exposure + ACES/AgX/Reinhard/Linear + CA + Vignette) ---
            if pass_id == plan.pass_post {
                let bloom_view = plan
                    .res_bloom_mips
                    .first()
                    .map_or(&self.cache.black_view, |&r| pool.view(r));
                let ao_view = plan
                    .res_ssao_blur
                    .filter(|_| !plan.key.effects.lens)
                    .map_or(self.cache.white_view(), |r| pool.view(r));
                let bg = make_post_bg(
                    &mut self.post_groups,
                    effect_view,
                    bloom_view,
                    ao_view,
                    Some(outline_view),
                );
                let pp = &frame.post_process;
                let u = &data.post_uniform;
                let plain = u.tone_map_mode == 3
                    && u.exposure == 1.0
                    && u.chromatic_aberration == 0.0
                    && u.vignette == 0.0
                    && u.film_grain == 0.0
                    && u.flags == u32::from(!self.format.is_srgb())
                    && !pp.bloom_enabled
                    && !pp.ssao_enabled
                    && !pp.fxaa_enabled
                    && !pp.taa_enabled
                    && !pp.ssr_enabled
                    && !pp.volumetric_fog_enabled
                    && !pp.dof_enabled
                    && !pp.motion_blur_enabled
                    && !plan.key.shadows_enabled
                    && !plan.key.bloom_enabled
                    && !plan.key.ssao_enabled
                    && !plan.key.fxaa_enabled
                    && !plan.key.taa_enabled
                    && !plan.key.ssr_enabled
                    && !plan.key.volumetric_fog_enabled
                    && plan.key.effects == EffectKey::default()
                    && plan.res_ldr_pre_fxaa.is_none();
                #[cfg(all(test, not(target_arch = "wasm32")))]
                let plain = plain && !self.r45_force_general_post;
                #[cfg(all(test, not(target_arch = "wasm32")))]
                {
                    self.r45_plain_post_draws += u32::from(plain);
                }
                let (dst_view, pipeline) = if let Some(ldr_res) = plan.res_ldr_pre_fxaa {
                    (pool.view(ldr_res), &pipe.post_to_hdr)
                } else if plain {
                    (target, &pipe.plain_post_to_target)
                } else {
                    (target, &pipe.post_to_target)
                };
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Pass 7c: HDR Post Composite"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: dst_view,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(pipeline);
                pass.set_bind_group(0, &bg, &[main_post_offset]);
                pass.draw(0..3, 0..1);
                continue;
            }

            // --- Pass 7d: FXAA -> Final Presentation Target ---
            if Some(pass_id) == plan.pass_fxaa {
                let ldr_view = pool.view(plan.res_ldr_pre_fxaa.unwrap());
                let bg = make_post_bg(
                    &mut self.post_groups,
                    ldr_view,
                    &self.cache.black_view,
                    self.cache.white_view(),
                    None,
                );
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria Pass 7d: FXAA"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: target,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(&pipe.fxaa_to_target);
                pass.set_bind_group(0, &bg, &[fxaa_offset.unwrap()]);
                pass.draw(0..3, 0..1);
            }
        }

        #[cfg(not(target_arch = "wasm32"))]
        let ibl_recovery_pending = self.ibl.pending_ordinary_recovery();
        #[cfg(target_arch = "wasm32")]
        let ibl_recovery_pending = false;
        if strict_depth_capture
            || strict_additive
            || strict_lighting_yaw
            || strict_clearcoat
            || strict_anisotropy
            || strict_specular
            || strict_sheen
            || strict_diffuse
            || strict_view_depth_fog
            || strict_flat_shading
            || strict_world_clip
            || strict_displacement
            || strict_screen_absorption
            || ibl_recovery_pending
        {
            let command = encoder.finish();
            #[cfg(not(target_arch = "wasm32"))]
            if strict_clearcoat
                || strict_anisotropy
                || strict_specular
                || strict_sheen
                || strict_diffuse
                || strict_view_depth_fog
                || strict_flat_shading
                || strict_world_clip
                || strict_displacement
                || strict_screen_absorption
                || strict_ibl_occlusion
            {
                let _ = self.device.poll(wgpu::Maintain::Wait);
            }
            if !self.check_frame_errors()? {
                return Err(GpuError::Backend(
                    if strict_depth_capture {
                        "unreliable opaque depth capture pre-submission boundary"
                    } else if strict_additive {
                        "unreliable additive blend pre-submission boundary"
                    } else if strict_displacement {
                        "unreliable displacement pre-submission boundary"
                    } else if strict_world_clip {
                        "unreliable world clip pre-submission boundary"
                    } else if strict_flat_shading {
                        "unreliable flat shading pre-submission boundary"
                    } else if strict_view_depth_fog {
                        "unreliable view-depth fog pre-submission boundary"
                    } else if strict_diffuse {
                        "unreliable diffuse roughness pre-submission boundary"
                    } else if strict_specular {
                        "unreliable specular map pre-submission boundary"
                    } else if strict_sheen {
                        "unreliable sheen map pre-submission boundary"
                    } else if strict_screen_absorption {
                        "unreliable screen absorption pre-submission boundary"
                    } else if strict_anisotropy {
                        "unreliable anisotropy map pre-submission boundary"
                    } else if strict_clearcoat {
                        "unreliable clearcoat factor pre-submission boundary"
                    } else if strict_ibl_occlusion {
                        "unreliable HDR IBL occlusion pre-submission boundary"
                    } else {
                        "unreliable HDR IBL pre-submission boundary"
                    }
                    .to_owned(),
                ));
            }
            self.queue.submit([command]);
        } else {
            self.queue.submit([encoder.finish()]);
        }
        // Native strict requests have a completion contract, not just an
        // observed submission. Poll before the final
        // sticky/one-shot check.
        #[cfg(not(target_arch = "wasm32"))]
        if strict_display
            || strict_depth_capture
            || strict_viewport
            || strict_opacity
            || strict_depth_only
            || strict_background
            || strict_additive
            || strict_lighting_yaw
            || strict_screen_absorption
            || ibl_recovery_pending
        {
            let _ = self.device.poll(wgpu::Maintain::Wait);
        }
        // A rejected command buffer did not produce reliable writes to the
        // history targets. Never advance their read indices or mark them
        // valid unless no backend error is observed. Later callbacks retain
        // their invalidation marker for the next frame boundary.
        if self.check_frame_errors()? {
            #[cfg(not(target_arch = "wasm32"))]
            {
                self.cache.commit_draw_record_upload();
                self.cache.commit_material_upload();
                self.cache.commit_skin_upload();
                self.cache.commit_morph_upload();
                self.cache.commit_custom_instance_upload();
                self.cache.commit_particle_upload();
                self.cache.commit_splat_upload();
                self.cache.commit_cluster_index_upload();
                self.cache.commit_cluster_cell_upload();
                self.ibl.commit_yaw_upload();
            }
            self.static_opaque_bundle = next_bundle;
            self.cache
                .retain_submitted_custom_pipelines(&self.pipelines, &data);
        } else if strict_screen_absorption {
            return Err(GpuError::Backend(
                "unreliable screen absorption submission".to_owned(),
            ));
        } else if strict_depth_capture {
            return Err(GpuError::Backend(
                "unreliable opaque depth capture submission".to_owned(),
            ));
        } else if strict_lighting_yaw || ibl_recovery_pending {
            return Err(GpuError::Backend(
                if strict_ibl_occlusion {
                    "unreliable HDR IBL occlusion submission"
                } else {
                    "unreliable HDR IBL submission"
                }
                .to_owned(),
            ));
        } else if strict_display || strict_viewport {
            return Err(GpuError::Backend(
                if strict_viewport {
                    "unreliable display viewport scratch submission"
                } else {
                    "unreliable display capture submission"
                }
                .to_owned(),
            ));
        } else if screen.is_some() {
            // An already-consumed asynchronous backend error still invalidates
            // the trustworthiness of this submission. Never report Applied.
            return Err(GpuError::Backend(
                "unreliable screen-refraction submission".to_owned(),
            ));
        } else if baked_bindings.is_some() {
            return Err(GpuError::Backend(
                "unreliable baked-lightmap submission".to_owned(),
            ));
        } else if strict_opacity {
            return Err(GpuError::Backend(
                if strict_displacement {
                    "unreliable displacement submission"
                } else if strict_world_clip {
                    "unreliable world clip submission"
                } else if strict_flat_shading {
                    "unreliable flat shading submission"
                } else if strict_view_depth_fog {
                    "unreliable view-depth fog submission"
                } else if strict_diffuse {
                    "unreliable diffuse roughness submission"
                } else if strict_specular {
                    "unreliable specular map submission"
                } else if strict_sheen {
                    "unreliable sheen map submission"
                } else if strict_anisotropy {
                    "unreliable anisotropy map submission"
                } else if strict_clearcoat {
                    "unreliable clearcoat factor submission"
                } else {
                    "unreliable opacity mask submission"
                }
                .to_owned(),
            ));
        } else if strict_additive {
            return Err(GpuError::Backend(
                "unreliable additive blend submission".to_owned(),
            ));
        } else if strict_depth_only {
            return Err(GpuError::Backend(
                "unreliable depth-only submission".to_owned(),
            ));
        } else if background_active {
            // The same observed asynchronous fault that invalidated the
            // optional resources must not certify the profile as Applied.
            return Err(GpuError::Backend(
                "unreliable HDR background submission".to_owned(),
            ));
        } else if perspective_view_z.is_some() {
            return Err(GpuError::Backend(
                "unreliable perspective transparency submission".to_owned(),
            ));
        }
        if volumetric_fog_enabled && let Some(h) = &mut self.froxel_history {
            h.swap();
            h.mark_valid();
        }
        if taa_enabled && let Some(h) = &mut self.taa_history {
            h.swap();
            h.mark_valid();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(out) = depth_capture_out {
            *out = pending_depth_capture;
        }
        Ok((
            data.stats,
            GpuNativeRenderProfileStatus {
                environment_background: background_status,
                screen_refraction: screen_status,
            },
            baked_status,
        ))
    }

    fn rebuild_frame_bind_groups(&mut self) {
        let pipe = &self.pipelines;
        let shadow_view = self
            .pool
            .as_ref()
            .and_then(|p| p.plan.res_shadow_array.map(|r| p.view(r)))
            .unwrap_or(&self.dummy_shadow_view);

        let (
            r_draw_records,
            r_materials,
            r_skin_matrices,
            r_morph_weights,
            r_lights,
            r_cluster_cells,
            r_cluster_indices,
        ) = match &self.cache.frame_data {
            FrameDataStore::StorageBuffers(s) => (
                s.draw_records.as_entire_binding(),
                s.materials.as_entire_binding(),
                s.skin_matrices.as_entire_binding(),
                s.morph_weights.as_entire_binding(),
                s.lights.as_entire_binding(),
                s.cluster_cells.as_entire_binding(),
                s.cluster_indices.as_entire_binding(),
            ),
            FrameDataStore::DataTextures(t) => (
                wgpu::BindingResource::TextureView(&t.draw_records.view),
                wgpu::BindingResource::TextureView(&t.materials.view),
                wgpu::BindingResource::TextureView(&t.skin_matrices.view),
                wgpu::BindingResource::TextureView(&t.morph_weights.view),
                wgpu::BindingResource::TextureView(&t.lights.view),
                wgpu::BindingResource::TextureView(&t.cluster_cells.view),
                wgpu::BindingResource::TextureView(&t.cluster_indices.view),
            ),
        };

        self.csm_global_group = Some(self.device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria CSM global group"),
            layout: &pipe.csm_global_layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: pipe.csm_buf.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::Buffer(wgpu::BufferBinding {
                        buffer: &pipe.cascade_select_buf,
                        offset: 0,
                        size: wgpu::BufferSize::new(16),
                    }),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: r_draw_records.clone(),
                },
                wgpu::BindGroupEntry {
                    binding: 3,
                    resource: r_materials.clone(),
                },
                wgpu::BindGroupEntry {
                    binding: 4,
                    resource: r_skin_matrices.clone(),
                },
                wgpu::BindGroupEntry {
                    binding: 5,
                    resource: r_morph_weights.clone(),
                },
            ],
        }));

        self.pbr_global_group = Some(self.device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria PBR global group"),
            layout: &pipe.pbr_global_layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: pipe.globals_buf.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: pipe.csm_buf.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: wgpu::BindingResource::TextureView(shadow_view),
                },
                wgpu::BindGroupEntry {
                    binding: 3,
                    resource: wgpu::BindingResource::Sampler(&pipe.shadow_compare_sampler),
                },
                wgpu::BindGroupEntry {
                    binding: 4,
                    resource: pipe.ibl_buf.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 5,
                    resource: wgpu::BindingResource::TextureView(&self.ibl.env_view),
                },
                wgpu::BindGroupEntry {
                    binding: 6,
                    resource: wgpu::BindingResource::TextureView(&self.ibl.brdf_view),
                },
                wgpu::BindGroupEntry {
                    binding: 7,
                    resource: wgpu::BindingResource::Sampler(&self.ibl.sampler),
                },
                wgpu::BindGroupEntry {
                    binding: 8,
                    resource: r_lights,
                },
                wgpu::BindGroupEntry {
                    binding: 9,
                    resource: r_cluster_cells,
                },
                wgpu::BindGroupEntry {
                    binding: 10,
                    resource: r_cluster_indices,
                },
            ],
        }));

        self.static_unlit_draw_group =
            Some(self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: Some("Tria static unlit draw+material group"),
                layout: &pipe.static_unlit_draw_layout,
                entries: &[
                    wgpu::BindGroupEntry {
                        binding: 0,
                        resource: r_draw_records.clone(),
                    },
                    wgpu::BindGroupEntry {
                        binding: 1,
                        resource: r_materials.clone(),
                    },
                ],
            }));
        self.pbr_draw_group = Some(self.device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria PBR draw group"),
            layout: &pipe.pbr_draw_layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: r_draw_records,
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: r_materials,
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: r_skin_matrices,
                },
                wgpu::BindGroupEntry {
                    binding: 3,
                    resource: r_morph_weights,
                },
            ],
        }));
    }
}

/// The actual native device's loss promise from its canvas configuration.
#[cfg(target_arch = "wasm32")]
pub(crate) fn webgpu_loss_promise(
    config: &wasm_bindgen::JsValue,
) -> Option<web_sys::js_sys::Promise> {
    use wasm_bindgen::{JsCast, JsValue};
    use web_sys::js_sys::{Promise, Reflect};
    Reflect::get(config, &JsValue::from_str("device"))
        .ok()
        .and_then(|device| Reflect::get(&device, &JsValue::from_str("lost")).ok())
        .and_then(|promise| promise.dyn_into::<Promise>().ok())
}

pub(crate) fn extent(width: u32, height: u32) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}

pub(crate) fn check_extent(device: &Device, width: u32, height: u32) -> Result<(), GpuError> {
    let max = device.limits().max_texture_dimension_2d;
    if width == 0 || height == 0 || width > max || height > max {
        return Err(GpuError::Size { width, height, max });
    }
    Ok(())
}

fn clear_color([r, g, b, a]: [f32; 4]) -> wgpu::Color {
    wgpu::Color {
        r: r.into(),
        g: g.into(),
        b: b.into(),
        a: a.into(),
    }
}

// A prior scene's temporal textures are not valid input to a different
// engine, even when their physical descriptors and enabled effects match.
fn temporal_history_flags(reuse_previous: bool, taa_valid: bool, froxel_valid: bool) -> [u32; 4] {
    [
        u32::from(reuse_previous && taa_valid),
        u32::from(reuse_previous && froxel_valid),
        0,
        0,
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn temporal_owner_mask_respects_each_effect_validity() {
        for taa in [false, true] {
            for froxel in [false, true] {
                assert_eq!(temporal_history_flags(false, taa, froxel), [0, 0, 0, 0]);
                assert_eq!(
                    temporal_history_flags(true, taa, froxel),
                    [u32::from(taa), u32::from(froxel), 0, 0]
                );
            }
        }
    }

    #[test]
    fn known_device_loss_preflight_preserves_one_shot_fault_and_temporal_marker() {
        let mut faults = Faults {
            lost: None,
            backend: Some("previous backend fault".into()),
            temporal_backend_fault: true,
        };
        // A loss-only admission check must not take a pending diagnostic.
        assert!(faults.check_device_loss().is_ok());
        assert_eq!(faults.backend.as_deref(), Some("previous backend fault"));
        assert!(faults.temporal_backend_fault);
        assert!(matches!(
            faults.take_error(),
            Err(GpuError::Backend(message)) if message == "previous backend fault"
        ));
        assert!(faults.take_error().is_ok());
        assert!(faults.temporal_backend_fault);

        faults.backend = Some("pending backend diagnostic".into());
        faults.lost = Some("known device loss".into());
        // A known loss stays sticky and takes precedence, without consuming
        // either the pending backend diagnostic or the temporal safety marker.
        for _ in 0..2 {
            assert!(matches!(
                faults.check_device_loss(),
                Err(GpuError::DeviceLost(message)) if message == "known device loss"
            ));
            assert!(matches!(
                faults.take_error(),
                Err(GpuError::DeviceLost(message)) if message == "known device loss"
            ));
        }
        assert_eq!(
            faults.backend.as_deref(),
            Some("pending backend diagnostic")
        );
        assert!(faults.temporal_backend_fault);
    }

    #[test]
    fn legacy_shadow_size_uses_physical_minimum_for_prepared_texel_math() {
        use tria_geometry::MeshData;
        use tria_math::{Mat4, Vec3};
        use tria_render::{CsmSettings, Draw, LightShadow, Material, SpotLight};
        use tria_scene::{Node, Scene};

        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
        let mut scene = Scene::new();
        frame.draws.push(
            Draw::new(
                scene.add_root(Node::new("legacy shadow fixture")).unwrap(),
                Arc::new(MeshData::plane(1.0, 1.0).unwrap()),
                Arc::new(Material::default()),
                Mat4::from_translation(Vec3::Z * 0.4),
            )
            .unwrap(),
        );
        let prepare = |frame: &Frame, requested| {
            let options = Options {
                shadow_size: requested,
                ..Default::default()
            }
            .with_effective_shadow_size();
            let prepared =
                Prepared::new(frame, options.shadow_size, 64, 64, true, true, false).unwrap();
            (options, prepared)
        };
        for (requested, expected) in [
            (0, 0),
            (1, 16),
            (8, 16),
            (15, 16),
            (16, 16),
            (32, 32),
            (u32::MAX, u32::MAX),
        ] {
            assert_eq!(
                Options {
                    shadow_size: requested,
                    ..Default::default()
                }
                .with_effective_shadow_size()
                .shadow_size,
                expected
            );
        }
        let (off, no_shadow) = prepare(&frame, 0);
        assert_eq!(off.shadow_size, 0);
        assert_eq!(no_shadow.shadow_layers(), 0);
        let (_, small) = prepare(&frame, 8);
        let (_, minimum) = prepare(&frame, 16);
        let (_, larger) = prepare(&frame, 32);
        assert_eq!(small.shadow_layers(), 1);
        assert_eq!(small.shadow_res, 16);
        assert_eq!(minimum.shadow_res, 16);
        assert_eq!(larger.shadow_res, 32);
        assert_eq!(small.csm.bias_params[2], 1.0 / 16.0);
        assert_eq!(larger.csm.bias_params[2], 1.0 / 32.0);
        assert_eq!(
            bytemuck::bytes_of(&small.csm),
            bytemuck::bytes_of(&minimum.csm)
        );
        assert_eq!(small.csm.texel_sizes[0], larger.csm.texel_sizes[0] * 2.0);

        // Explicit CSM remains the scene's own setting, independent of legacy
        // options (including the zero/off legacy switch).
        frame.csm = Some(CsmSettings {
            resolution: 64,
            ..Default::default()
        });
        let (_, a) = prepare(&frame, 8);
        let (_, b) = prepare(&frame, 0);
        assert_eq!(a.shadow_res, 64);
        assert_eq!(a.csm.bias_params[2], 1.0 / 64.0);
        assert_eq!(bytemuck::bytes_of(&a.csm), bytemuck::bytes_of(&b.csm));

        // Spot and point light views share the same physical array resolution.
        // Zero legacy size retains the existing local-only 1024 default.
        frame.csm = None;
        frame.lights.spots.push(SpotLight {
            position: Vec3::new(0.0, 5.0, 0.0),
            direction: -Vec3::Y,
            color: [1.0; 3],
            intensity: 1.0,
            range: 10.0,
            inner_angle: 0.3,
            outer_angle: 0.5,
        });
        frame.lights.spot_shadows.push(LightShadow::default());
        let (_, a) = prepare(&frame, 8);
        let (_, b) = prepare(&frame, 16);
        let (_, c) = prepare(&frame, 32);
        let (_, local_only) = prepare(&frame, 0);
        assert_eq!(a.local_shadow_count, 1);
        assert_eq!(a.shadow_layers(), 2);
        assert_eq!(a.csm.local_params[0], 1.0 / 16.0);
        assert_eq!(c.csm.local_params[0], 1.0 / 32.0);
        assert_eq!(bytemuck::bytes_of(&a.csm), bytemuck::bytes_of(&b.csm));
        assert_eq!(local_only.cascade_count, 0);
        assert_eq!(local_only.shadow_res, 1024);
        assert_eq!(local_only.csm.local_params[0], 1.0 / 1024.0);
    }

    #[test]
    fn schedule_reflects_enabled_passes_and_aliases_transients() {
        let minimal = FrameGraphPlan::build(GraphKey {
            width: 128,
            height: 128,
            sample_count: 1,
            hdr_format: HDR_FORMAT,
            screen_refraction: false,
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: false,
            shadow_res: 256,
            shadows_enabled: false,
            shadow_layers: 0,
            ssao_enabled: false,
            ssr_enabled: false,
            volumetric_fog_enabled: false,
            taa_enabled: false,
            bloom_enabled: false,
            fxaa_enabled: false,
            effects: EffectKey::default(),
        })
        .unwrap();
        assert_eq!(
            minimal.compiled.ordered_names().collect::<Vec<_>>(),
            vec!["scene_hdr", "post_composite"]
        );

        let full = FrameGraphPlan::build(GraphKey {
            width: 256,
            height: 256,
            sample_count: 4,
            hdr_format: HDR_FORMAT,
            screen_refraction: false,
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: false,
            shadow_res: 512,
            shadows_enabled: true,
            shadow_layers: 4,
            ssao_enabled: true,
            ssr_enabled: true,
            volumetric_fog_enabled: true,
            taa_enabled: true,
            bloom_enabled: true,
            fxaa_enabled: true,
            effects: EffectKey {
                lens: true,
                motion: true,
                outline: true,
            },
        })
        .unwrap();
        let names: Vec<_> = full.compiled.ordered_names().collect();
        assert_eq!(names.first().copied(), Some("csm_shadow"));
        assert_eq!(names.last().copied(), Some("fxaa"));
        assert!(names.contains(&"hiz_pyramid"));
        assert!(names.contains(&"ssr"));
        assert!(names.contains(&"froxel_scatter"));
        assert!(names.contains(&"froxel_apply"));
        assert!(names.contains(&"velocity"));
        assert!(names.contains(&"taa_resolve"));
        assert!(full.compiled.scratch_slots() < full.logical_transients);
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
mod post_residency_tests {
    use super::*;
    use tria_geometry::MeshData;
    use tria_math::{Mat4, Vec3};
    use tria_render::{Draw, Material, PostProcessConfig};
    use tria_scene::{Node, Scene};

    #[test]
    #[ignore = "requires actual full HDR WebGPU adapter"]
    fn temporal_owner_mask_preserves_history_on_portable_rejection() {
        const W: u32 = 80;
        const H: u32 = 64;
        let mut gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
        assert_eq!(gpu.tier(), RenderTier::WebGpuFull);
        assert!(gpu.pipelines.advanced.is_some());
        let eye = Vec3::Z * 3.0;
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.8, W as f32 / H as f32, 0.1, 20.0).unwrap();
        let mut frame = Frame::new_with_camera(view, projection, eye);
        frame.clear = [0.03, 0.08, 0.16, 1.0];
        frame.post_process = PostProcessConfig {
            taa_enabled: true,
            volumetric_fog_enabled: true,
            ..Default::default()
        };
        let target = gpu.device().create_texture(&wgpu::TextureDescriptor {
            label: Some("Temporal owner mask test target"),
            size: extent(W, H),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: gpu.format(),
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
            view_formats: &[],
        });
        let target_view = target.create_view(&wgpu::TextureViewDescriptor::default());
        gpu.draw_view(&frame, &target_view, W, H, true).unwrap();
        let _ = gpu.device().poll(wgpu::Maintain::Wait);
        gpu.check_errors().unwrap();
        let taa = gpu.taa_history.as_ref().unwrap();
        let froxel = gpu.froxel_history.as_ref().unwrap();
        assert!(taa.is_valid() && froxel.is_valid());
        let old_views = (taa.read_view().clone(), froxel.read_view().clone());

        let mut invalid = frame.clone();
        invalid.eye.x = f32::NAN;
        assert!(matches!(
            gpu.draw_view(&invalid, &target_view, W, H, false),
            Err(GpuError::Frame(_))
        ));
        let taa = gpu.taa_history.as_ref().unwrap();
        let froxel = gpu.froxel_history.as_ref().unwrap();
        assert!(taa.is_valid() && froxel.is_valid());
        assert_eq!(taa.read_view(), &old_views.0);
        assert_eq!(froxel.read_view(), &old_views.1);

        gpu.draw_view(&frame, &target_view, W, H, false).unwrap();
        let _ = gpu.device().poll(wgpu::Maintain::Wait);
        gpu.check_errors().unwrap();
        let taa = gpu.taa_history.as_ref().unwrap();
        let froxel = gpu.froxel_history.as_ref().unwrap();
        assert!(taa.is_valid() && froxel.is_valid());
        assert_ne!(taa.read_view(), &old_views.0);
        assert_ne!(froxel.read_view(), &old_views.1);
        println!(
            "temporal owner mask: portable rejection retained valid TAA/froxel read views; successful masked submission advanced both"
        );
    }

    #[test]
    #[ignore = "requires actual full HDR WebGPU adapter"]
    fn rejected_backend_frame_does_not_advance_temporal_history() {
        use tria_render::{CustomShaderSource, ShadingModel, Stage};
        const W: u32 = 80;
        const H: u32 = 64;
        let renderer = || {
            let gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
            assert_eq!(gpu.tier(), RenderTier::WebGpuFull);
            assert!(
                gpu.pipelines.advanced.is_some(),
                "actual HDR advanced passes required"
            );
            gpu
        };
        let eye = Vec3::Z * 3.0;
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.8, W as f32 / H as f32, 0.1, 20.0).unwrap();
        let mut good = Frame::new_with_camera(view, projection, eye);
        good.clear = [0.03, 0.08, 0.16, 1.0];
        good.post_process = PostProcessConfig {
            taa_enabled: true,
            taa_blend: 0.85,
            volumetric_fog_enabled: true,
            volumetric_fog_density: 0.12,
            ..Default::default()
        };
        let node = Scene::new()
            .add_root(Node::new("ordinary temporal panel"))
            .unwrap();
        good.draws.push(
            Draw::new(
                node,
                Arc::new(MeshData::plane(1.3, 1.3).unwrap()),
                Arc::new(Material {
                    base_color: [1.0, 0.2, 0.1, 1.0],
                    unlit: true,
                    double_sided: true,
                    ..Default::default()
                }),
                Mat4::IDENTITY,
            )
            .unwrap(),
        );
        let mut reference = renderer();
        let expected = reference.render_to_rgba(&good, W, H).unwrap();
        let center = ((H / 2 * W + W / 2) * 4) as usize;
        assert_ne!(&expected.rgba[center..center + 4], &expected.rgba[..4]);
        let mut no_temporal_effects = good.clone();
        no_temporal_effects.post_process = PostProcessConfig::default();
        assert_ne!(
            reference
                .render_to_rgba(&no_temporal_effects, W, H)
                .unwrap()
                .rgba,
            expected.rgba,
            "real fog pass must affect the picture"
        );
        reference.check_errors().unwrap();

        // Portable validation accepts a nonempty custom source, while GPU
        // validation rejects malformed WGSL. This exercises a real backend
        // error after preparing the frame, not artificially set fault flags.
        let mut stage = Stage::default();
        let bad_source = CustomShaderSource::new("deliberately invalid WGSL", "not valid WGSL");
        let handle = stage.register_shader(bad_source.clone());
        let mut rejected = good.clone();
        rejected.custom_shaders.insert(handle, Arc::new(bad_source));
        rejected.draws[0].material = Arc::new(Material {
            shading_model: ShadingModel::CustomShader(handle),
            unlit: false,
            ..good.draws[0].material.as_ref().clone()
        });
        rejected.validate().unwrap();
        let different_pixels = |a: &[u8], b: &[u8]| {
            assert_eq!(a.len(), b.len());
            a.as_chunks::<4>()
                .0
                .iter()
                .zip(b.as_chunks::<4>().0)
                .filter(|(a, b)| a != b)
                .count()
        };
        let mut observations = Vec::new();
        for warm in [false, true] {
            let mut gpu = renderer();
            println!("actual adapter {:?}, warm {warm}", gpu.adapter_info());
            let previous_views = if warm {
                assert_eq!(gpu.render_to_rgba(&good, W, H).unwrap().rgba, expected.rgba);
                let taa = gpu.taa_history.as_ref().unwrap();
                let froxel = gpu.froxel_history.as_ref().unwrap();
                assert!(taa.is_valid() && froxel.is_valid());
                let views = (taa.read_view().clone(), froxel.read_view().clone());
                // A rejected portable frame never reaches submission and
                // must not advance or discard still-valid temporal history.
                let mut invalid_portable = good.clone();
                invalid_portable.eye.x = f32::NAN;
                assert!(matches!(
                    gpu.render_to_rgba(&invalid_portable, W, H),
                    Err(GpuError::Frame(_))
                ));
                let taa = gpu.taa_history.as_ref().unwrap();
                let froxel = gpu.froxel_history.as_ref().unwrap();
                assert!(taa.is_valid() && froxel.is_valid());
                assert_eq!(taa.read_view(), &views.0);
                assert_eq!(froxel.read_view(), &views.1);
                Some(views)
            } else {
                assert!(gpu.taa_history.is_none() && gpu.froxel_history.is_none());
                None
            };
            let failure = gpu.render_to_rgba(&rejected, W, H).unwrap_err();
            assert!(
                matches!(failure, GpuError::Backend(_)),
                "actual backend error expected, got {failure:?}"
            );
            println!("warm {warm}: actual rejected frame: {failure:?}");
            let taa = gpu.taa_history.as_ref();
            let froxel = gpu.froxel_history.as_ref();
            let taa_valid = taa.is_some_and(PersistentPingPong::is_valid);
            let froxel_valid = froxel.is_some_and(PersistentPingPong::is_valid);
            let untouched_views = previous_views.as_ref().is_none_or(|views| {
                taa.is_some_and(|h| h.read_view() == &views.0)
                    && froxel.is_some_and(|h| h.read_view() == &views.1)
            });
            let _ = gpu.device().poll(wgpu::Maintain::Wait);
            gpu.check_errors().unwrap();
            let resumed = gpu.render_to_rgba(&good, W, H).unwrap();
            let resumed_difference = different_pixels(&resumed.rgba, &expected.rgba);
            // Existing explicit invalidation is the causal positive control:
            // if the rejected submission corrupted history, resetting only
            // its validity must restore the fresh complete image.
            gpu.invalidate_temporal_history();
            let reset = gpu.render_to_rgba(&good, W, H).unwrap();
            let reset_difference = different_pixels(&reset.rgba, &expected.rgba);
            assert_eq!(reset_difference, 0);
            gpu.check_errors().unwrap();
            println!(
                "warm {warm}: after backend rejection valid TAA/froxel {taa_valid}/{froxel_valid}, previous read views unchanged {untouched_views}; next valid differs {resumed_difference} pixels, explicit invalidate differs {reset_difference}; center actual {:?}, fresh {:?}",
                &resumed.rgba[center..center + 4],
                &expected.rgba[center..center + 4]
            );
            observations.push((taa_valid, froxel_valid, untouched_views, resumed_difference));
        }
        // Collect both cold and warm outcomes before the red/green assertion.
        assert_eq!(observations, vec![(false, false, true, 0); 2]);
    }

    #[test]
    #[ignore = "requires actual full HDR WebGPU adapter"]
    fn consumed_backend_diagnostic_still_invalidates_temporal_history() {
        const W: u32 = 80;
        const H: u32 = 64;
        let renderer = || {
            let gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
            assert_eq!(gpu.tier(), RenderTier::WebGpuFull);
            assert!(gpu.pipelines.advanced.is_some());
            gpu
        };
        let eye = Vec3::Z * 3.0;
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.8, W as f32 / H as f32, 0.1, 20.0).unwrap();
        let mut current = Frame::new_with_camera(view, projection, eye);
        current.clear = [0.03, 0.08, 0.16, 1.0];
        current.post_process = PostProcessConfig {
            taa_enabled: true,
            volumetric_fog_enabled: true,
            volumetric_fog_density: 0.12,
            ..Default::default()
        };
        let node = Scene::new()
            .add_root(Node::new("temporal diagnostic panel"))
            .unwrap();
        current.draws.push(
            Draw::new(
                node,
                Arc::new(MeshData::plane(1.3, 1.3).unwrap()),
                Arc::new(Material {
                    base_color: [1.0, 0.2, 0.1, 1.0],
                    unlit: true,
                    ..Default::default()
                }),
                Mat4::IDENTITY,
            )
            .unwrap(),
        );
        let mut seed = current.clone();
        seed.post_process.volumetric_fog_density = 0.55;
        let mut control = renderer();
        let fresh = control.render_to_rgba(&current, W, H).unwrap();
        control.invalidate_temporal_history();
        let seeded = control.render_to_rgba(&seed, W, H).unwrap();
        let warm = control.render_to_rgba(&current, W, H).unwrap();
        assert_ne!(
            warm.rgba, fresh.rgba,
            "normal successful histories must actually influence the next frame"
        );
        let diff = |a: &[u8], b: &[u8]| {
            a.as_chunks::<4>()
                .0
                .iter()
                .zip(b.as_chunks::<4>().0)
                .filter(|(a, b)| a != b)
                .count()
        };
        let mut gpu = renderer();
        assert_eq!(gpu.render_to_rgba(&seed, W, H).unwrap().rgba, seeded.rgba);
        // An actual uncaptured validation callback may arrive outside a
        // render call, and native users can consume it via check_errors().
        // Do not fake the callback or assume when a browser delivers it.
        let _invalid = gpu
            .device()
            .create_shader_module(wgpu::ShaderModuleDescriptor {
                label: Some("delayed-diagnostic control"),
                source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
            });
        let _ = gpu.device().poll(wgpu::Maintain::Wait);
        let error = gpu.check_errors().unwrap_err();
        assert!(matches!(error, GpuError::Backend(_)));
        assert!(
            gpu.check_errors().is_ok(),
            "diagnostic remains consumable exactly once"
        );
        let recovered = gpu.render_to_rgba(&current, W, H).unwrap();
        let actual_difference = diff(&recovered.rgba, &fresh.rgba);
        println!(
            "actual real backend callback drained by public diagnostic, adapter {:?}; uninterrupted warm control differs {} pixels from fresh, next valid after consumed fault differs {actual_difference} pixels",
            gpu.adapter_info(),
            diff(&warm.rgba, &fresh.rgba)
        );
        gpu.invalidate_temporal_history();
        assert_eq!(gpu.render_to_rgba(&current, W, H).unwrap().rgba, fresh.rgba);
        gpu.check_errors().unwrap();
        assert_eq!(
            actual_difference, 0,
            "a fault notification must not lose its temporal safety effect when the message is consumed"
        );
    }

    #[test]
    #[ignore = "requires WebGPU adapter"]
    fn post_handles_reuse_graph_and_both_ping_pong_views_then_retire() {
        let mut scene = Scene::new();
        let node = scene.add_root(Node::new("panel")).unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
        frame.draws.push(
            Draw::new(
                node,
                Arc::new(MeshData::plane(1.3, 1.3).unwrap()),
                Arc::new(Material {
                    base_color: [1.0, 0.2, 0.1, 1.0],
                    unlit: true,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * 0.4),
            )
            .unwrap(),
        );
        for (sample_count, force_tier1) in [(1, false), (4, false), (1, true)] {
            let mut gpu = pollster::block_on(Renderer::headless(Options {
                sample_count,
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            frame.post_process = PostProcessConfig::default();
            let initial = gpu.render_to_rgba(&frame, 128, 128).unwrap();
            let plain = gpu.post_groups.handles();
            assert_eq!(plain.0.len(), 1);
            assert!(plain.1.is_empty());
            let second = gpu.render_to_rgba(&frame, 128, 128).unwrap();
            assert_eq!(second.rgba, initial.rgba);
            assert_eq!(gpu.post_groups.handles(), plain);

            frame.post_process = PostProcessConfig::cinematic();
            let cinematic = gpu.render_to_rgba(&frame, 128, 128).unwrap();
            let graph = gpu.post_groups.handles();
            assert!(graph.0.len() > plain.0.len());
            assert_eq!(graph.1.len(), 1);
            assert!(graph.0.is_disjoint(&plain.0));
            for _ in 0..3 {
                let warm = gpu.render_to_rgba(&frame, 128, 128).unwrap();
                assert_eq!(warm.rgba, cinematic.rgba);
                assert_eq!(gpu.post_groups.handles(), graph);
            }

            gpu.render_to_rgba(&frame, 160, 96).unwrap();
            let resized = gpu.post_groups.handles();
            assert!(resized.0.is_disjoint(&graph.0));
            assert!(resized.1.is_disjoint(&graph.1));
            gpu.render_to_rgba(&frame, 160, 96).unwrap();
            assert_eq!(gpu.post_groups.handles(), resized);

            gpu.clear_cache();
            assert_eq!(gpu.post_groups.handles(), Default::default());
            let new = gpu.render_to_rgba(&frame, 128, 128).unwrap();
            assert_eq!(new.rgba, cinematic.rgba);
            let rebuilt = gpu.post_groups.handles();
            assert!(rebuilt.0.is_disjoint(&graph.0));
            assert!(rebuilt.0.is_disjoint(&resized.0));

            if gpu.tier() == RenderTier::WebGpuFull {
                // A TAA-only graph's final composite alternates exactly two history
                // input views, not new per-frame textures or dynamic uniform offsets.
                frame.post_process = PostProcessConfig {
                    taa_enabled: true,
                    ..Default::default()
                };
                let first = gpu.render_to_rgba(&frame, 128, 128).unwrap();
                assert_eq!(gpu.post_groups.handles().0.len(), 1);
                gpu.render_to_rgba(&frame, 128, 128).unwrap();
                let pair = gpu.post_groups.handles();
                assert_eq!(pair.0.len(), 2);
                assert!(pair.1.is_empty());
                for _ in 0..4 {
                    gpu.render_to_rgba(&frame, 128, 128).unwrap();
                    assert_eq!(gpu.post_groups.handles(), pair);
                }
                gpu.invalidate_temporal_history();
                assert_eq!(
                    gpu.render_to_rgba(&frame, 128, 128).unwrap().rgba,
                    first.rgba
                );
                assert_eq!(gpu.post_groups.handles(), pair);
                gpu.render_to_rgba(&frame, 160, 96).unwrap();
                let fresh = gpu.post_groups.handles();
                assert_eq!(fresh.0.len(), 1);
                assert!(fresh.0.is_disjoint(&pair.0));
                gpu.render_to_rgba(&frame, 160, 96).unwrap();
                assert_eq!(gpu.post_groups.handles().0.len(), 2);
            }

            frame.post_process = PostProcessConfig::default();
            assert_eq!(
                gpu.render_to_rgba(&frame, 128, 128).unwrap().rgba,
                initial.rgba
            );
            assert_eq!(gpu.post_groups.handles().0.len(), 1);
            assert!(gpu.post_groups.handles().1.is_empty());
            gpu.clear_cache();
            assert_eq!(gpu.post_groups.handles(), Default::default());
        }
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
mod constrained_limit_tests {
    use super::*;
    use std::cell::Cell;
    use tria_geometry::MeshData;
    use tria_math::{Mat4, Vec3};
    use tria_render::{DebugLineBatch, Draw, Material};
    use tria_scene::{Node, Scene};

    const STORAGE_LIMIT: u32 = 49_152;
    const BUFFER_LIMIT: u64 = 131_072;
    thread_local! {
        static TEST_LIMITS: Cell<Option<(u32, u64)>> = const { Cell::new(None) };
        static TEST_STORAGE_STAGE_LIMIT: Cell<Option<u32>> = const { Cell::new(None) };
    }

    pub(super) fn constrain(mut limits: wgpu::Limits) -> wgpu::Limits {
        TEST_LIMITS.with(|test| {
            if let Some((storage, buffer)) = test.get() {
                limits.max_storage_buffer_binding_size = storage;
                limits.max_buffer_size = buffer;
            }
        });
        TEST_STORAGE_STAGE_LIMIT.with(|test| {
            if let Some(limit) = test.get() {
                limits.max_storage_buffers_per_shader_stage = limit;
            }
        });
        limits
    }

    pub(super) fn with_storage_stage_limit<T>(limit: u32, run: impl FnOnce() -> T) -> T {
        struct Restore(Option<u32>);
        impl Drop for Restore {
            fn drop(&mut self) {
                TEST_STORAGE_STAGE_LIMIT.with(|test| test.set(self.0));
            }
        }
        let old = TEST_STORAGE_STAGE_LIMIT.with(|test| test.replace(Some(limit)));
        let _restore = Restore(old);
        run()
    }

    fn renderer(force_tier1: bool) -> Renderer {
        TEST_LIMITS.with(|test| test.set(Some((STORAGE_LIMIT, BUFFER_LIMIT))));
        let result = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            ..Default::default()
        }));
        TEST_LIMITS.with(|test| test.set(None));
        let gpu = result.unwrap();
        let limits = gpu.device().limits();
        assert_eq!(limits.max_storage_buffer_binding_size, STORAGE_LIMIT);
        assert_eq!(limits.max_buffer_size, BUFFER_LIMIT);
        println!(
            "actual device tier {:?}, adapter {:?}, storage_limit {}, buffer_limit {}",
            gpu.tier(),
            gpu.adapter,
            limits.max_storage_buffer_binding_size,
            limits.max_buffer_size
        );
        gpu
    }

    fn frame(count: usize) -> Frame {
        let mesh = Arc::new(MeshData::plane(0.18, 0.18).unwrap());
        let material = Arc::new(Material {
            base_color: [1.0, 0.2, 0.1, 1.0],
            unlit: true,
            ..Default::default()
        });
        let mut scene = Scene::new();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        for i in 0..count {
            let node = scene.add_root(Node::new("limit fixture")).unwrap();
            frame.draws.push(
                Draw::new(
                    node,
                    mesh.clone(),
                    material.clone(),
                    Mat4::from_translation(Vec3::new(
                        (i % 5) as f32 * 0.32 - 0.64,
                        (i / 5 % 4) as f32 * 0.40 - 0.60,
                        0.4,
                    )),
                )
                .unwrap(),
            );
        }
        frame
    }

    fn draw_buffer_size(gpu: &Renderer) -> Option<u64> {
        match &gpu.cache.frame_data {
            FrameDataStore::StorageBuffers(s) => Some(s.draw_records.size()),
            FrameDataStore::DataTextures(_) => None,
        }
    }

    fn covered(image: &crate::RenderedImage) -> usize {
        image
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| p[0] > 0 || p[1] > 0 || p[2] > 0)
            .count()
    }

    // A green peer provides an ordinary, actually visible positive control.
    // The frame also has selection and a real caster-fit shadow pass, so the
    // fully-masked cases below cannot silently change either pass's content.
    fn masked_upload_base() -> Frame {
        let mut scene = Scene::new();
        let node = scene.add_root(Node::new("visible green peer")).unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        frame.layer_mask = 1;
        frame.csm = Some(tria_render::CsmSettings {
            cascade_count: 1,
            resolution: 64,
            ..Default::default()
        });
        frame.post_process.outline_width = 2.0;
        frame.draws.push(
            Draw::new(
                node,
                Arc::new(MeshData::plane(1.2, 1.2).unwrap()),
                Arc::new(Material {
                    unlit: true,
                    texture: Some(Arc::new(
                        tria_render::Texture::new(1, 1, vec![0, 255, 0, 255]).unwrap(),
                    )),
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * 0.7),
            )
            .unwrap(),
        );
        frame
    }

    fn masked_upload_draw(mesh: Arc<MeshData>) -> Draw {
        let node = Scene::new()
            .add_root(Node::new("hidden red resource"))
            .unwrap();
        Draw::new(
            node,
            mesh,
            Arc::new(Material {
                unlit: true,
                alpha_cutoff: Some(2.0),
                texture: Some(Arc::new(
                    tria_render::Texture::new(1, 1, vec![255, 0, 0, 255]).unwrap(),
                )),
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::Z * 0.2),
        )
        .unwrap()
        .with_selected(true)
        .with_layer_mask(1)
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn fully_masked_resources_are_not_uploaded_until_revealed() {
        let mut observations = Vec::new();
        for force_tier1 in [false, true] {
            let mut gpu = renderer(force_tier1);
            let base = masked_upload_base();
            let first = gpu.render_to_rgba(&base, 64, 64).unwrap();
            assert!(first.rgba.as_chunks::<4>().0.contains(&[0, 255, 0, 255]));
            assert!(first.stats.shadow_draws > 0);
            assert_eq!(
                (first.stats.mesh_uploads, first.stats.texture_uploads),
                (1, 1)
            );

            let hidden = masked_upload_draw(Arc::new(MeshData::plane(0.8, 0.8).unwrap()));
            let mut shared_hidden = base.draws[0].clone().with_selected(true);
            shared_hidden.material = Arc::new(Material {
                alpha_cutoff: Some(2.0),
                ..shared_hidden.material.as_ref().clone()
            });
            // Masked draw appears before a visible draw using exactly the
            // same mesh and texture. A resource-wide visibility skip would
            // incorrectly remove the visible green peer.
            let mut masked = base.clone();
            masked.draws.insert(0, shared_hidden.clone());
            masked.draws.push(hidden.clone());
            masked.shadow_casters.push(shared_hidden);
            masked.shadow_casters.push(hidden.clone());
            masked.validate().unwrap();
            let hidden_image = gpu.render_to_rgba(&masked, 64, 64).unwrap();
            assert_eq!(hidden_image.rgba, first.rgba);
            assert_eq!(hidden_image.stats.instances, first.stats.instances);
            assert_eq!(hidden_image.stats.triangles, first.stats.triangles);
            assert_eq!(hidden_image.stats.color_draws, first.stats.color_draws);
            assert_eq!(hidden_image.stats.shadow_draws, first.stats.shadow_draws);
            let masked_stats = (
                hidden_image.stats.mesh_uploads,
                hidden_image.stats.texture_uploads,
                hidden_image.stats.resident_meshes,
                hidden_image.stats.resident_textures,
            );

            // Revealing an independent asset must upload it at that moment,
            // preserve the original peer, and actually render red. Equality
            // at cutoff 1.0 is intentional (the alpha is exactly one).
            let mut revealed = base.clone();
            let mut red = hidden;
            red.material = Arc::new(Material {
                alpha_cutoff: Some(1.0),
                ..red.material.as_ref().clone()
            });
            revealed.draws.push(red);
            let visible = gpu.render_to_rgba(&revealed, 64, 64).unwrap();
            assert!(visible.rgba.as_chunks::<4>().0.contains(&[255, 0, 0, 255]));
            assert!(visible.rgba.as_chunks::<4>().0.contains(&[0, 255, 0, 255]));
            assert_ne!(visible.rgba, first.rgba);
            let reveal_uploads = (visible.stats.mesh_uploads, visible.stats.texture_uploads);
            let repeat = gpu.render_to_rgba(&revealed, 64, 64).unwrap();
            assert_eq!(repeat.rgba, visible.rgba);
            assert_eq!(
                (repeat.stats.mesh_uploads, repeat.stats.texture_uploads),
                (0, 0)
            );
            gpu.clear_cache();
            assert_eq!(
                gpu.render_to_rgba(&revealed, 64, 64).unwrap().rgba,
                visible.rgba
            );

            // Re-masking a resident resource does not require premature
            // eviction of its still-live source. Cold cache must instead
            // upload only the green peer, including when it is also masked
            // on another draw sharing both exact resources.
            let rehiding = gpu.render_to_rgba(&masked, 64, 64).unwrap();
            assert_eq!(rehiding.rgba, first.rgba);
            assert_eq!(
                (rehiding.stats.mesh_uploads, rehiding.stats.texture_uploads),
                (0, 0)
            );
            gpu.clear_cache();
            let cold = gpu.render_to_rgba(&masked, 64, 64).unwrap();
            assert_eq!(cold.rgba, first.rgba);
            let cold_stats = (
                cold.stats.mesh_uploads,
                cold.stats.texture_uploads,
                cold.stats.resident_meshes,
                cold.stats.resident_textures,
            );
            // Reveal once more, then release every owner of the independent
            // resources. Retiring dead Weak keys must still work without a
            // cache clear; hiding alone must not retire a still-live resource.
            let revived = gpu.render_to_rgba(&revealed, 64, 64).unwrap();
            assert_eq!(revived.rgba, visible.rgba);
            assert_eq!(
                (
                    revived.stats.resident_meshes,
                    revived.stats.resident_textures
                ),
                (2, 2)
            );
            drop(masked);
            let still_owned = gpu.render_to_rgba(&base, 64, 64).unwrap();
            assert_eq!(
                (
                    still_owned.stats.resident_meshes,
                    still_owned.stats.resident_textures
                ),
                (2, 2)
            );
            assert_eq!(still_owned.rgba, first.rgba);
            drop(revealed);
            let retired = gpu.render_to_rgba(&base, 64, 64).unwrap();
            assert_eq!(
                (
                    retired.stats.resident_meshes,
                    retired.stats.resident_textures
                ),
                (1, 1)
            );
            assert_eq!(
                (retired.stats.mesh_uploads, retired.stats.texture_uploads),
                (0, 0)
            );
            assert_eq!(retired.rgba, first.rgba);
            gpu.check_errors().unwrap();
            println!(
                "tier {:?}: masked uploads/resident {masked_stats:?}, reveal uploads {reveal_uploads:?}, cleared masked uploads/resident {cold_stats:?}; exact peer/reveal and live-owner/Weak retirement controls",
                gpu.tier()
            );
            observations.push((masked_stats, reveal_uploads, cold_stats));
        }
        // Check after both tiers so the original broken implementation yields
        // complete evidence rather than stopping after the first failure.
        assert_eq!(observations, vec![((0, 0, 1, 1), (1, 1), (1, 1, 1, 1)); 2]);
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn fully_masked_custom_shader_resources_remain_uncompiled_until_revealed() {
        use tria_render::{CustomShaderSource, ShadingModel, Stage};
        let mut observations = Vec::new();
        for force_tier1 in [false, true] {
            let mut gpu = renderer(force_tier1);
            let base = masked_upload_base();
            let baseline = gpu.render_to_rgba(&base, 64, 64).unwrap();
            assert!(baseline.rgba.as_chunks::<4>().0.contains(&[0, 255, 0, 255]));
            let mut stage = Stage::default();
            let valid_shader = CustomShaderSource::new(
                "red custom texture",
                r#"
@group(1) @binding(1) var image: texture_2d<f32>;
@group(1) @binding(2) var samp: sampler;
@fragment fn fs_main() -> @location(0) vec4<f32> {
    return textureSampleLevel(image, samp, vec2<f32>(0.5), 0.0);
}
"#,
            );
            let shader = stage.register_shader(valid_shader.clone());
            let mut hidden = masked_upload_draw(Arc::new(MeshData::plane(0.8, 0.8).unwrap()));
            hidden.material = Arc::new(Material {
                unlit: false,
                shading_model: ShadingModel::CustomShader(shader),
                ..hidden.material.as_ref().clone()
            });
            let mut masked = base.clone();
            // Existing portable validation checks nonempty source, not WGSL
            // compilation. A never-submitted custom draw must not ask the
            // GPU to compile a deliberately malformed nonempty shader.
            masked.custom_shaders.insert(
                shader,
                Arc::new(CustomShaderSource::new("never compiled", "not valid WGSL")),
            );
            masked.draws.push(hidden.clone());
            masked.shadow_casters.push(hidden.clone());
            masked.validate().unwrap();
            let invisible = gpu.render_to_rgba(&masked, 64, 64).unwrap();
            assert_eq!(invisible.rgba, baseline.rgba);
            assert_eq!(invisible.stats.color_draws, baseline.stats.color_draws);
            assert_eq!(invisible.stats.shadow_draws, baseline.stats.shadow_draws);
            assert_eq!(gpu.custom_pipeline_count(), 0);
            let hidden_uploads = (
                invisible.stats.mesh_uploads,
                invisible.stats.texture_uploads,
            );
            // Masking is not a waiver of portable frame validation. Missing
            // shader identity or an empty source is still a typed frame error.
            let mut missing = masked.clone();
            missing.custom_shaders.clear();
            assert!(matches!(
                gpu.render_to_rgba(&missing, 64, 64),
                Err(GpuError::Frame(FrameError::StaleResource(_)))
            ));
            missing
                .custom_shaders
                .insert(shader, Arc::new(CustomShaderSource::new("empty", "")));
            assert!(matches!(
                gpu.render_to_rgba(&missing, 64, 64),
                Err(GpuError::Frame(FrameError::InvalidMaterial(_)))
            ));
            drop(missing);
            // Replace malformed source with a valid shader before revealing.
            // The real custom pipeline must bind and sample the exact red
            // texture, including when its resources were previously hidden.
            let mut revealed = base.clone();
            revealed
                .custom_shaders
                .insert(shader, Arc::new(valid_shader));
            let mut red = hidden.with_selected(false);
            red.material = Arc::new(Material {
                alpha_cutoff: Some(1.0),
                ..red.material.as_ref().clone()
            });
            revealed.draws.push(red);
            let visible = gpu.render_to_rgba(&revealed, 64, 64).unwrap();
            assert!(visible.rgba.as_chunks::<4>().0.contains(&[255, 0, 0, 255]));
            assert!(visible.rgba.as_chunks::<4>().0.contains(&[0, 255, 0, 255]));
            assert_eq!(gpu.custom_pipeline_count(), 1);
            let reveal_uploads = (visible.stats.mesh_uploads, visible.stats.texture_uploads);
            gpu.clear_cache();
            assert_eq!(
                gpu.render_to_rgba(&revealed, 64, 64).unwrap().rgba,
                visible.rgba
            );
            assert_eq!(
                gpu.render_to_rgba(&masked, 64, 64).unwrap().rgba,
                baseline.rgba
            );
            assert_eq!(gpu.custom_pipeline_count(), 1); // still-live valid compiled program
            gpu.clear_cache();
            let cold = gpu.render_to_rgba(&masked, 64, 64).unwrap();
            assert_eq!(cold.rgba, baseline.rgba);
            assert_eq!(gpu.custom_pipeline_count(), 0);
            let cold_uploads = (cold.stats.mesh_uploads, cold.stats.texture_uploads);
            gpu.check_errors().unwrap();
            println!(
                "tier {:?}: masked custom uploads {hidden_uploads:?}, reveal {reveal_uploads:?}, cold masked {cold_uploads:?}; no hidden shader compilation, typed invalid frame controls and exact real sampled color",
                gpu.tier()
            );
            observations.push((hidden_uploads, reveal_uploads, cold_uploads));
        }
        assert_eq!(observations, vec![((0, 0), (1, 1), (1, 1)); 2]);
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn fully_masked_oversized_mesh_does_not_reject_visible_frame() {
        let mut failures = Vec::new();
        for force_tier1 in [false, true] {
            let mut gpu = renderer(force_tier1);
            let base = masked_upload_base();
            let baseline = gpu.render_to_rgba(&base, 64, 64).unwrap();
            assert!(baseline.rgba.as_chunks::<4>().0.contains(&[0, 255, 0, 255]));
            assert!(baseline.stats.shadow_draws > 0);
            let mesh = Arc::new(MeshData::uv_sphere(0.25, 64, 32).unwrap());
            let bytes = mesh.vertices().len() as u64 * size_of::<crate::cache::GpuVertex>() as u64;
            assert!(bytes > BUFFER_LIMIT);
            // More than the deliberately constrained max-buffer limit, but
            // only a small normal portable mesh, not a giant allocation.
            assert_eq!(bytes, 205_920);
            let hidden = masked_upload_draw(mesh);
            for (visible, caster) in [(true, false), (false, true), (true, true)] {
                let make = |draw: Draw| {
                    let mut frame = base.clone();
                    if visible {
                        frame.draws.push(draw.clone());
                    }
                    if caster {
                        frame.shadow_casters.push(draw);
                    }
                    frame.validate().unwrap();
                    frame
                };
                let outside_layer = make(hidden.clone().with_layer_mask(2));
                assert_eq!(
                    gpu.render_to_rgba(&outside_layer, 64, 64).unwrap().rgba,
                    baseline.rgba
                );
                let included_masked = make(hidden.clone());
                match gpu.render_to_rgba(&included_masked, 64, 64) {
                    Ok(image) => {
                        assert_eq!(image.rgba, baseline.rgba);
                        assert_eq!(image.stats.instances, baseline.stats.instances);
                        assert_eq!(image.stats.shadow_draws, baseline.stats.shadow_draws);
                        assert_eq!(
                            (image.stats.mesh_uploads, image.stats.texture_uploads),
                            (0, 0)
                        );
                        println!(
                            "tier {:?}: oversized masked visible={visible} caster={caster}, exact green peer without upload",
                            gpu.tier()
                        );
                    }
                    Err(error) => {
                        println!(
                            "tier {:?}: oversized masked visible={visible} caster={caster}, rejected: {error:?}",
                            gpu.tier()
                        );
                        failures.push(format!(
                            "{:?} visible={visible} caster={caster}: {error}",
                            gpu.tier()
                        ));
                    }
                }
            }
            // The exact same now-visible source is deliberately too large for
            // this device. Mask-aware skipping must not weaken the typed limit.
            let mut revealed = base.clone();
            let mut draw = hidden;
            draw.material = Arc::new(Material {
                alpha_cutoff: Some(1.0),
                ..draw.material.as_ref().clone()
            });
            revealed.draws.push(draw);
            revealed.validate().unwrap();
            let error = gpu.render_to_rgba(&revealed, 64, 64).unwrap_err();
            assert!(
                matches!(error, GpuError::BufferTooLarge {size, max: BUFFER_LIMIT} if size == bytes)
            );
            println!(
                "tier {:?}: revealed {bytes}B correctly rejected; limit {BUFFER_LIMIT}",
                gpu.tier()
            );
            let recovery = gpu.render_to_rgba(&base, 64, 64).unwrap();
            assert_eq!(recovery.rgba, baseline.rgba);
            gpu.check_errors().unwrap();
        }
        assert!(
            failures.is_empty(),
            "fully masked resources must not abort valid frames: {failures:?}"
        );
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn whole_storage_growth_respects_actual_limit_and_recovers() {
        let mut gpu = renderer(false);
        let small = frame(1);
        let fits = frame(250);
        let too_large = frame(400);
        let warm = gpu.render_to_rgba(&small, 64, 64).unwrap();
        assert!(covered(&warm) > 0);
        assert_eq!(gpu.r46_static_unlit_draws, 1);
        let warm_static = gpu.static_unlit_draw_group.as_ref().unwrap().clone();
        assert_eq!(draw_buffer_size(&gpu), Some(1024));
        let mut reference = pollster::block_on(Renderer::headless(Options::default())).unwrap();

        // 40,000 payload bytes are valid at the actual 49,152-byte limit,
        // although the old next power of two (65,536) was not bindable.
        let good = gpu.render_to_rgba(&fits, 64, 64).unwrap();
        assert_eq!(draw_buffer_size(&gpu), Some(u64::from(STORAGE_LIMIT)));
        assert_eq!(good.stats.instances, 250);
        assert_eq!(gpu.r46_static_unlit_draws, 1);
        let keep_static = gpu.static_unlit_draw_group.as_ref().unwrap().clone();
        assert_ne!(
            keep_static, warm_static,
            "growth must rebind static resources"
        );
        assert_eq!(
            good.rgba,
            reference.render_to_rgba(&fits, 64, 64).unwrap().rgba
        );
        println!(
            "valid 40,000B payload, capped allocation {:?}, coverage {}, exact fresh reference",
            draw_buffer_size(&gpu),
            covered(&good)
        );
        let keep = gpu.pbr_draw_group.as_ref().unwrap().clone();
        assert_eq!(gpu.render_to_rgba(&fits, 64, 64).unwrap().rgba, good.rgba);
        assert_eq!(
            gpu.pbr_draw_group.as_ref(),
            Some(&keep),
            "steady success reuses frame groups"
        );
        assert_eq!(gpu.static_unlit_draw_group.as_ref(), Some(&keep_static));

        let error = gpu.render_to_rgba(&too_large, 64, 64).unwrap_err();
        assert!(matches!(
            error,
            GpuError::BufferTooLarge {
                size: 64_000,
                max: 49_152
            }
        ));
        println!(
            "above binding limit: {error:?}; allocation {:?}",
            draw_buffer_size(&gpu)
        );
        assert_eq!(draw_buffer_size(&gpu), Some(u64::from(STORAGE_LIMIT)));
        assert!(gpu.pbr_draw_group.is_none());
        assert!(gpu.static_unlit_draw_group.is_none());
        assert_eq!(gpu.render_to_rgba(&fits, 64, 64).unwrap().rgba, good.rgba);
        assert_eq!(gpu.r46_static_unlit_draws, 1);
        let rebound_static = gpu.static_unlit_draw_group.as_ref().unwrap().clone();
        assert_ne!(rebound_static, keep_static);
        assert_eq!(gpu.render_to_rgba(&small, 64, 64).unwrap().rgba, warm.rgba);
        assert_eq!(gpu.static_unlit_draw_group.as_ref(), Some(&rebound_static));
        gpu.check_errors().unwrap();
        println!("same-device valid 250 and 1-draw recovery exact without clear_cache");

        // The downlevel table is a data texture, not a storage buffer. Do not
        // apply the storage binding cap to its valid 64,000-byte draw stream.
        let mut downlevel = renderer(true);
        let image = downlevel.render_to_rgba(&too_large, 64, 64).unwrap();
        assert_eq!(image.stats.instances, 400);
        assert_eq!(downlevel.r46_static_unlit_draws, 1);
        assert!(downlevel.static_unlit_draw_group.is_some());
        assert_eq!(
            image.rgba,
            reference.render_to_rgba(&too_large, 64, 64).unwrap().rgba
        );
        println!(
            "forced downlevel valid 400 draws, exact reference coverage {}",
            covered(&image)
        );
        println!(
            "R46_STATIC_LIFETIME storage_growth=true reject_cleared=true recovered_new=true steady_reused=true downlevel400=true"
        );
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn whole_morph_binding_rejects_only_oversized_payload_and_recovers() {
        use tria_geometry::MorphTarget;
        let mut gpu = renderer(false);
        let small = frame(1);
        let morph_frame = |targets| {
            let mut frame = small.clone();
            let mesh = MeshData::plane(0.18, 0.18).unwrap();
            let vertices = mesh.vertices().len();
            assert_eq!(vertices, 4);
            frame.draws[0].mesh = Arc::new(
                mesh.with_morph_targets(vec![
                    MorphTarget {
                        position_deltas: vec![[0.0, 0.0, 0.0]; vertices],
                        ..Default::default()
                    };
                    targets
                ])
                .unwrap(),
            );
            frame.draws[0].morph_weights = vec![0.0];
            frame
        };
        let warm = gpu.render_to_rgba(&small, 64, 64).unwrap();
        let boundary = morph_frame(256); // 4 * 256 * 48 = 49,152 bytes
        let fits = gpu.render_to_rgba(&boundary, 64, 64).unwrap();
        assert_eq!(fits.rgba, warm.rgba);
        let too_large = morph_frame(257);
        let error = gpu.render_to_rgba(&too_large, 64, 64).unwrap_err();
        assert!(matches!(
            error,
            GpuError::BufferTooLarge {
                size: 49_344,
                max: 49_152
            }
        ));
        println!("morph boundary 49,152B exact; oversized 49,344B typed error: {error:?}");
        assert_eq!(
            gpu.render_to_rgba(&boundary, 64, 64).unwrap().rgba,
            fits.rgba
        );
        assert_eq!(gpu.render_to_rgba(&small, 64, 64).unwrap().rgba, warm.rgba);
        gpu.check_errors().unwrap();
        println!("same-device valid morph and ordinary draw recovery exact without clear_cache");
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn rejected_late_upload_rebinds_next_valid_frame_on_both_tiers() {
        for force_tier1 in [false, true] {
            let mut gpu = renderer(force_tier1);
            let valid = frame(20);
            let mut initial = valid.clone();
            initial.draws.truncate(1);
            let first = gpu.render_to_rgba(&initial, 64, 64).unwrap();
            let old_group = gpu.pbr_draw_group.as_ref().unwrap().clone();
            assert_eq!(gpu.r46_static_unlit_draws, 1);
            let old_static_group = gpu.static_unlit_draw_group.as_ref().unwrap().clone();
            let old_capacity = draw_buffer_size(&gpu);
            let mut rejected = valid.clone();
            let mut debug = DebugLineBatch::default();
            for _ in 0..2400 {
                debug.push_line(Vec3::ZERO, Vec3::X, [1.0; 4]);
            }
            rejected.debug_lines.push(debug);
            let result = gpu.render_to_rgba(&rejected, 64, 64);
            println!(
                "tier {:?}, warm capacity {:?}, new capacity {:?}, late error {:?}",
                gpu.tier(),
                old_capacity,
                draw_buffer_size(&gpu),
                result.as_ref().err()
            );
            assert!(matches!(
                &result,
                Err(GpuError::BufferTooLarge {
                    size: 134_400,
                    max: BUFFER_LIMIT
                })
            ));
            assert!(gpu.csm_global_group.is_none());
            assert!(gpu.pbr_global_group.is_none());
            assert!(gpu.pbr_draw_group.is_none());
            assert!(gpu.static_unlit_draw_group.is_none());
            let actual = gpu.render_to_rgba(&valid, 64, 64).unwrap();
            let group_reused = gpu.pbr_draw_group.as_ref() == Some(&old_group);
            assert_eq!(gpu.r46_static_unlit_draws, 1);
            let new_static_group = gpu.static_unlit_draw_group.as_ref().unwrap().clone();
            assert_ne!(new_static_group, old_static_group);
            let mut reference = renderer(force_tier1);
            let expected = reference.render_to_rgba(&valid, 64, 64).unwrap();
            println!(
                "tier {:?} successful valid follow draw stats {:?}, old binding reused {group_reused}, warm coverage {}, follow coverage {}, reference coverage {}",
                gpu.tier(),
                actual.stats,
                covered(&first),
                covered(&actual),
                covered(&expected)
            );
            assert!(!group_reused);
            assert_eq!(
                actual.rgba, expected.rgba,
                "next valid frame must already be correct"
            );
            assert_eq!(actual.stats.instances, expected.stats.instances);
            assert!(covered(&actual) > covered(&first));
            let keep = gpu.pbr_draw_group.as_ref().unwrap().clone();
            let steady = gpu.render_to_rgba(&valid, 64, 64).unwrap();
            assert_eq!(steady.rgba, expected.rgba);
            assert_eq!(
                gpu.static_unlit_draw_group.as_ref(),
                Some(&new_static_group)
            );
            assert_eq!(
                gpu.pbr_draw_group.as_ref(),
                Some(&keep),
                "steady success keeps rebuilt group"
            );
            gpu.check_errors().unwrap();
            println!(
                "R46_STATIC_LIFETIME tier={:?} late_reject_cleared=true recovered_new=true steady_reused=true",
                gpu.tier()
            );
            println!(
                "tier {:?}, same-device automatic rebind coverage {} matches fresh reference, warm group reused on next frame",
                gpu.tier(),
                covered(&steady)
            );
        }
    }

    // R31: bounded raw MASK lifecycle witnesses. These inspect actual wgpu
    // Buffer::size() values, not driver RSS or physical-memory residency.
    const R31_RAW_CACHE_MODES: [(bool, u32, RenderTier); 3] = [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ];
    const R31_RAW_CACHE_SIZE: u32 = 65;
    const R31_RAW_VERTEX_BYTES: u64 = 96;

    fn r31_raw_cache_renderer(
        force_tier1: bool,
        samples: u32,
        tier: RenderTier,
        limited: bool,
    ) -> Renderer {
        TEST_LIMITS.with(|test| test.set(limited.then_some((STORAGE_LIMIT, BUFFER_LIMIT))));
        let result = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }));
        TEST_LIMITS.with(|test| test.set(None));
        let gpu = result.unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if limited {
            assert_eq!(gpu.device().limits().max_buffer_size, BUFFER_LIMIT);
        }
        eprintln!(
            "R31_RAW_CACHE_ADAPTER {tier:?} samples={samples} limited={limited} {:?}",
            gpu.adapter_info()
        );
        gpu
    }

    fn r31_raw_line(y: f32, rgb: [f32; 3], index_count: usize) -> MeshData {
        use tria_geometry::Vertex;

        assert!(index_count > 0 && index_count.is_multiple_of(2));
        let mut indices = Vec::with_capacity(index_count);
        for _ in 0..index_count / 2 {
            indices.extend([0, 1]);
        }
        MeshData::from_lines(
            vec![
                Vertex {
                    position: Vec3::new(-0.6, y, 0.3),
                    normal: Vec3::Z,
                    uv: [0.0, 0.0],
                },
                Vertex {
                    position: Vec3::new(0.6, y, 0.3),
                    normal: Vec3::Z,
                    uv: [1.0, 0.0],
                },
            ],
            indices,
        )
        .unwrap()
        .with_colors(vec![
            [rgb[0], rgb[1], rgb[2], 0.2],
            [rgb[0], rgb[1], rgb[2], 0.8],
        ])
        .unwrap()
    }

    fn r31_raw_material(mask: bool) -> Material {
        Material {
            unlit: true,
            base_color: [1.0; 4],
            alpha_cutoff: mask.then_some(0.0),
            double_sided: true,
            ..Default::default()
        }
    }

    fn r31_stage_snapshot(stage: &tria_render::Stage) -> Frame {
        let mut frame = stage.extract(Mat4::IDENTITY, Vec3::Z * 3.0, false).unwrap();
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        frame.lights.sun = None;
        frame
    }

    fn r31_single_line_frame(index_count: usize, mask: bool) -> Frame {
        let mut stage = tria_render::Stage::default();
        let node = stage.scene.add_root(Node::new("raw index budget")).unwrap();
        let mesh = stage
            .meshes
            .insert(r31_raw_line(0.0, [1.0, 0.2, 0.1], index_count));
        let material = stage.materials.insert(r31_raw_material(mask));
        stage.attach(node, mesh, material).unwrap();
        r31_stage_snapshot(&stage)
    }

    fn r31_render(gpu: &mut Renderer, frame: &Frame) -> crate::RenderedImage {
        gpu.render_to_rgba(frame, R31_RAW_CACHE_SIZE, R31_RAW_CACHE_SIZE)
            .unwrap()
    }

    fn r31_raw_buffer_sizes(gpu: &Renderer, key: usize) -> (u64, u64, Option<u64>) {
        let mesh = gpu.cache.mesh(key);
        (
            mesh.vertices.size(),
            mesh.indices.size(),
            mesh.raw_mask_lines.as_ref().map(wgpu::Buffer::size),
        )
    }

    #[test]
    #[ignore = "requires a real adapter"]
    fn raw_mask_stage_churn_respects_snapshot_ownership_and_exact_color() {
        for (force_tier1, samples, tier) in R31_RAW_CACHE_MODES {
            let mut gpu = r31_raw_cache_renderer(force_tier1, samples, tier, false);
            let mut stage = tria_render::Stage::default();
            let mask = stage.materials.insert(r31_raw_material(true));
            let opaque = stage.materials.insert(r31_raw_material(false));
            let anchor = stage.scene.add_root(Node::new("stable anchor")).unwrap();
            let anchor_mesh = stage.meshes.insert(r31_raw_line(-0.65, [0.0, 1.0, 0.2], 2));
            stage.attach(anchor, anchor_mesh, mask).unwrap();
            let anchor_key = Arc::as_ptr(stage.meshes.get(anchor_mesh).unwrap()) as usize;
            let anchor_frame = r31_stage_snapshot(&stage);
            let anchor_image = r31_render(&mut gpu, &anchor_frame);
            assert_eq!(anchor_image.stats.mesh_uploads, 2);
            assert_eq!(anchor_image.stats.resident_meshes, 1);
            assert_eq!(r31_raw_buffer_sizes(&gpu, anchor_key), (192, 8, Some(192)));
            assert!(
                anchor_image
                    .rgba
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .any(|p| p[1] > 0)
            );

            let mut previous = Vec::with_capacity(12);
            for cycle in 0_usize..12 {
                let level = (cycle as f32 + 1.0) / 16.0;
                let rgb = if cycle.is_multiple_of(2) {
                    [1.0, level, 0.0]
                } else {
                    [0.0, level, 1.0]
                };
                let mesh = stage.meshes.insert(r31_raw_line(0.05, rgb, 2));
                let key = Arc::as_ptr(stage.meshes.get(mesh).unwrap()) as usize;
                let weak = Arc::downgrade(stage.meshes.get(mesh).unwrap());
                let first = stage.scene.add_root(Node::new("streamed A")).unwrap();
                let mut second_node = Node::new("streamed B");
                second_node
                    .transform_mut()
                    .set_translation(Vec3::new(0.0, 0.45, 0.0));
                let second = stage.scene.add_root(second_node).unwrap();
                for node in [first, second] {
                    stage.attach(node, mesh, opaque).unwrap();
                }
                let ordinary = r31_stage_snapshot(&stage);
                assert_eq!(ordinary.draws.len(), 3);
                let reference = r31_render(&mut gpu, &ordinary);
                assert_eq!(reference.stats.mesh_uploads, 1);
                assert_eq!(reference.stats.resident_meshes, 2);
                assert_eq!(r31_raw_buffer_sizes(&gpu, key), (192, 8, None));
                assert_ne!(reference.rgba, anchor_image.rgba);
                assert!(
                    previous.iter().all(|last| last != &reference.rgba),
                    "fresh source must differ from every earlier image"
                );
                // Both disjoint transient lines are really drawn, rather
                // than comparing two accidentally missing instances.
                let stride = R31_RAW_CACHE_SIZE as usize * 4;
                for (start, end) in [(12, 22), (27, 37)] {
                    assert!(
                        reference.rgba[start * stride..end * stride]
                            .as_chunks::<4>()
                            .0
                            .iter()
                            .any(|pixel| pixel[0] > 0 || pixel[2] > 0)
                    );
                }
                drop(ordinary);

                for node in [first, second] {
                    stage.detach(node);
                    stage.attach(node, mesh, mask).unwrap();
                }
                // This frame remains an intentional owner after both scene
                // nodes and the original Store handle have been removed.
                let held = r31_stage_snapshot(&stage);
                assert_eq!(held.draws.len(), 3);
                let revealed = r31_render(&mut gpu, &held);
                assert_eq!(revealed.rgba, reference.rgba);
                assert_eq!(revealed.stats.mesh_uploads, 1);
                assert_eq!(revealed.stats.resident_meshes, 2);
                assert_eq!(r31_raw_buffer_sizes(&gpu, key), (192, 8, Some(192)));
                let repeat = r31_render(&mut gpu, &held);
                assert_eq!(repeat.rgba, reference.rgba);
                assert_eq!(repeat.stats.mesh_uploads, 0);

                for node in [first, second] {
                    stage.set_node_layer_mask(node, 0);
                }
                let hidden = r31_stage_snapshot(&stage);
                assert_eq!(hidden.draws.len(), 1);
                let hidden_image = r31_render(&mut gpu, &hidden);
                assert_eq!(hidden_image.rgba, anchor_image.rgba);
                assert_eq!(hidden_image.stats.mesh_uploads, 0);
                assert_eq!(hidden_image.stats.resident_meshes, 2);
                assert_eq!(r31_raw_buffer_sizes(&gpu, key), (192, 8, Some(192)));
                drop(hidden);

                for node in [first, second] {
                    let _ = stage.scene.remove_subtree(node).unwrap();
                }
                stage.prune();
                drop(stage.meshes.remove(mesh).unwrap());
                assert!(stage.meshes.get(mesh).is_none());
                assert!(weak.strong_count() > 0, "held Frame still owns old mesh");
                let retained = r31_render(&mut gpu, &held);
                assert_eq!(retained.rgba, reference.rgba);
                assert_eq!(retained.stats.mesh_uploads, 0);
                assert_eq!(retained.stats.resident_meshes, 2);

                let only_anchor = r31_stage_snapshot(&stage);
                assert_eq!(only_anchor.draws.len(), 1);
                let owned = r31_render(&mut gpu, &only_anchor);
                assert_eq!(owned.rgba, anchor_image.rgba);
                assert_eq!(owned.stats.resident_meshes, 2);
                drop(held);
                assert_eq!(weak.strong_count(), 0);
                let retired = r31_render(&mut gpu, &only_anchor);
                assert_eq!(retired.rgba, anchor_image.rgba);
                assert_eq!(retired.stats.resident_meshes, 1);
                assert_eq!(retired.stats.mesh_uploads, 0);
                assert_eq!(r31_raw_buffer_sizes(&gpu, anchor_key), (192, 8, Some(192)));
                drop(weak);
                previous.push(reference.rgba);
                gpu.check_errors().unwrap();
                eprintln!(
                    "R31_RAW_CHURN {tier:?} samples={samples} cycle={cycle} base=1 alternate=1 reuse=0 held=2 retired=1 bytes=192 exact_rgba=true"
                );
            }

            // Explicit clear with an otherwise-live anchor forces exactly
            // the original and alternate uploads, not one per former owner.
            gpu.clear_cache();
            let cold = r31_render(&mut gpu, &anchor_frame);
            assert_eq!(cold.rgba, anchor_image.rgba);
            assert_eq!(cold.stats.mesh_uploads, 2);
            assert_eq!(cold.stats.resident_meshes, 1);
            let warm = r31_render(&mut gpu, &anchor_frame);
            assert_eq!(warm.rgba, anchor_image.rgba);
            assert_eq!(warm.stats.mesh_uploads, 0);
            drop(anchor_frame);
            drop(stage);
            let empty = r31_render(&mut gpu, &Frame::new(Mat4::IDENTITY, Vec3::Z));
            assert_eq!(empty.stats.resident_meshes, 0);
            assert_eq!(empty.stats.mesh_uploads, 0);
            gpu.check_errors().unwrap();
        }
    }

    #[test]
    #[ignore = "requires a real adapter"]
    fn raw_mask_index_occurrence_bytes_and_constrained_recovery() {
        const OCCURRENCES: usize = 32_768;
        for (force_tier1, samples, tier) in R31_RAW_CACHE_MODES {
            assert_eq!(std::mem::size_of::<crate::cache::GpuVertex>(), 96);
            let mut gpu = r31_raw_cache_renderer(force_tier1, samples, tier, false);
            let control = r31_single_line_frame(2, false);
            let expected = r31_render(&mut gpu, &control);
            assert!(expected.rgba.as_chunks::<4>().0.iter().any(|p| p[0] > 0));

            // All segments are coincident and at equal depth. Repeating a
            // validated pair does not change its opaque color or coverage.
            let expanded = r31_single_line_frame(OCCURRENCES, true);
            let key = Arc::as_ptr(&expanded.draws[0].mesh) as usize;
            let count = OCCURRENCES as u64;
            let bytes = count * R31_RAW_VERTEX_BYTES;
            assert!(bytes <= gpu.device().limits().max_buffer_size);
            let actual = r31_render(&mut gpu, &expanded);
            assert_eq!(actual.rgba, expected.rgba);
            assert_eq!(actual.stats.mesh_uploads, 2);
            assert_eq!(actual.stats.resident_meshes, 2);
            assert_eq!(
                r31_raw_buffer_sizes(&gpu, key),
                (192, count * 4, Some(bytes))
            );
            drop(control);
            let repeat = r31_render(&mut gpu, &expanded);
            assert_eq!(repeat.rgba, expected.rgba);
            assert_eq!(repeat.stats.mesh_uploads, 0);
            assert_eq!(repeat.stats.resident_meshes, 1);
            drop(expanded);
            let empty = r31_render(&mut gpu, &Frame::new(Mat4::IDENTITY, Vec3::Z));
            assert_eq!(empty.stats.resident_meshes, 0);
            gpu.check_errors().unwrap();
            eprintln!(
                "R31_RAW_BYTES {tier:?} samples={samples} occurrences={count} alternate_bytes={bytes} uploads=2 reuse=0 retired=0 exact_rgba=true"
            );
            drop(gpu);

            // Exercise the actual per-device guard at a deliberately small
            // limit. Compute the last even count fitting max_buffer_size
            // analytically; reject the next pair before alternate allocation.
            // Original vertices/indices fit easily, Opaque remains valid.
            let mut limited = r31_raw_cache_renderer(force_tier1, samples, tier, true);
            let control = r31_single_line_frame(2, false);
            let expected = r31_render(&mut limited, &control);
            let max = limited.device().limits().max_buffer_size;
            let fit = (max / R31_RAW_VERTEX_BYTES / 2) * 2;
            let rejected_count = fit + 2;
            let rejected_bytes = rejected_count * R31_RAW_VERTEX_BYTES;
            assert!(fit * R31_RAW_VERTEX_BYTES <= max && rejected_bytes > max);
            assert!(rejected_count < u64::from(u32::MAX));
            let rejected = r31_single_line_frame(rejected_count as usize, true);
            let rejected_key = Arc::as_ptr(&rejected.draws[0].mesh) as usize;
            let error = limited.render_to_rgba(&rejected, R31_RAW_CACHE_SIZE, R31_RAW_CACHE_SIZE);
            assert!(matches!(
                error,
                Err(GpuError::BufferTooLarge { size, max: limit })
                    if size == rejected_bytes && limit == max
            ));
            assert_eq!(
                r31_raw_buffer_sizes(&limited, rejected_key),
                (192, rejected_count * 4, None)
            );

            // Reuse the rejected mesh as ordinary LineList on the same
            // device after the error. There must be no stale alternate state
            // or poisoned cache, and its already-uploaded base remains valid.
            let mut ordinary = rejected.clone();
            ordinary.draws[0].material = Arc::new(r31_raw_material(false));
            let recovered = r31_render(&mut limited, &ordinary);
            assert_eq!(recovered.rgba, expected.rgba);
            assert_eq!(recovered.stats.mesh_uploads, 0);
            assert_eq!(r31_raw_buffer_sizes(&limited, rejected_key).2, None);
            drop(ordinary);
            drop(rejected);

            let exact_fit = r31_single_line_frame(fit as usize, true);
            let exact_key = Arc::as_ptr(&exact_fit.draws[0].mesh) as usize;
            let valid = r31_render(&mut limited, &exact_fit);
            assert_eq!(valid.rgba, expected.rgba);
            assert_eq!(valid.stats.mesh_uploads, 2);
            assert_eq!(valid.stats.resident_meshes, 2);
            assert_eq!(
                r31_raw_buffer_sizes(&limited, exact_key),
                (192, fit * 4, Some(fit * R31_RAW_VERTEX_BYTES))
            );
            let warm = r31_render(&mut limited, &exact_fit);
            assert_eq!(warm.rgba, expected.rgba);
            assert_eq!(warm.stats.mesh_uploads, 0);
            drop(exact_fit);
            drop(control);
            let empty = r31_render(&mut limited, &Frame::new(Mat4::IDENTITY, Vec3::Z));
            assert_eq!(empty.stats.resident_meshes, 0);
            limited.check_errors().unwrap();
            eprintln!(
                "R31_RAW_LIMIT {tier:?} samples={samples} max={max} fit={fit} fit_bytes={} rejected={rejected_count} rejected_bytes={rejected_bytes} recovery_uploads=0 exact_rgba=true",
                fit * R31_RAW_VERTEX_BYTES
            );
        }
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
mod r42_hiz_tests {
    use super::*;

    struct Case {
        name: &'static str,
        width: u32,
        height: u32,
        markers: &'static [(u32, u32, f32)],
    }

    const CASES: &[Case] = &[
        Case {
            name: "even-control",
            width: 96,
            height: 72,
            markers: &[
                (0, 0, 0.625),
                (1, 0, 0.375),
                (50, 36, 0.375),
                (51, 37, 0.625),
                (95, 71, 0.25),
            ],
        },
        Case {
            name: "odd-clear-control",
            width: 97,
            height: 73,
            markers: &[],
        },
        Case {
            name: "odd-x-interior",
            width: 97,
            height: 72,
            markers: &[(4, 4, 0.625), (50, 36, 0.375)],
        },
        Case {
            name: "odd-y-interior",
            width: 96,
            height: 73,
            markers: &[(4, 4, 0.625), (48, 38, 0.375)],
        },
        Case {
            name: "odd-xy-terminal",
            width: 97,
            height: 73,
            markers: &[(4, 4, 0.625), (96, 72, 0.25)],
        },
        Case {
            name: "tiny-three",
            width: 3,
            height: 3,
            markers: &[(0, 0, 0.625), (2, 2, 0.375)],
        },
        Case {
            name: "thin-vertical",
            width: 1,
            height: 7,
            markers: &[(0, 4, 0.625), (0, 6, 0.25)],
        },
        Case {
            name: "thin-horizontal",
            width: 7,
            height: 1,
            markers: &[(4, 0, 0.625), (6, 0, 0.25)],
        },
        Case {
            name: "even-then-odd",
            width: 98,
            height: 74,
            markers: &[(4, 4, 0.625), (52, 40, 0.375), (97, 73, 0.25)],
        },
    ];

    fn index(x: u32, y: u32, width: u32) -> usize {
        (y * width + x) as usize
    }

    // Independent rational interval-overlap predicate, not the implementation
    // rounding formula. Each source texel and normalized destination bin are
    // half-open intervals. Strict positive overlap contributes to the minimum.
    fn overlaps(src: u32, src_n: u32, dst: u32, dst_n: u32) -> bool {
        src * dst_n < (dst + 1) * src_n && (src + 1) * dst_n > dst * src_n
    }

    fn normalized_min(source: &[f32], width: u32, height: u32) -> Vec<f32> {
        let out_w = (width / 2).max(1);
        let out_h = (height / 2).max(1);
        let mut out = vec![1.0_f32; (out_w * out_h) as usize];
        for y in 0..out_h {
            for x in 0..out_w {
                let mut min_depth = 1.0_f32;
                for sy in 0..height {
                    if !overlaps(sy, height, y, out_h) {
                        continue;
                    }
                    for sx in 0..width {
                        if overlaps(sx, width, x, out_w) {
                            min_depth = min_depth.min(source[index(sx, sy, width)]);
                        }
                    }
                }
                out[index(x, y, out_w)] = min_depth;
            }
        }
        out
    }

    #[test]
    fn normalized_footprints_cover_every_fine_center() {
        // The integer rational form avoids a floating-point oracle for bins.
        // For each fine-center lookup, its selected normalized coarse bin must
        // include that source cell, and no bin needs more than three cells.
        for n in 1_u32..=256 {
            let coarse = (n / 2).max(1);
            for p in 0..n {
                let bin = ((2 * p + 1) * coarse) / (2 * n);
                assert!(overlaps(p, n, bin, coarse));
            }
            for bin in 0..coarse {
                let width = (0..n).filter(|&p| overlaps(p, n, bin, coarse)).count();
                assert!((1..=3).contains(&width));
                if n > 1 && n.is_multiple_of(2) {
                    assert_eq!(width, 2);
                }
            }
        }
    }

    fn readback(
        gpu: &Renderer,
        buffer: &wgpu::Buffer,
        width: u32,
        height: u32,
        stride: u32,
    ) -> (Vec<u8>, Vec<f32>) {
        let slice = buffer.slice(..);
        let (sender, receiver) = std::sync::mpsc::sync_channel(1);
        slice.map_async(wgpu::MapMode::Read, move |result| {
            let _ = sender.send(result);
        });
        let _ = gpu.device().poll(wgpu::Maintain::Wait);
        gpu.check_errors().unwrap();
        receiver.try_recv().unwrap().unwrap();
        let mut raw = Vec::with_capacity((width * height * 4) as usize);
        {
            let mapped = slice.get_mapped_range();
            assert_eq!(mapped.len(), (stride * height) as usize);
            for row in mapped.chunks_exact(stride as usize) {
                raw.extend_from_slice(&row[..(width * 4) as usize]);
            }
        }
        buffer.unmap();
        assert_eq!(raw.len(), (width * height * 4) as usize);
        let values = raw
            .as_chunks::<4>()
            .0
            .iter()
            .map(|&b| f32::from_le_bytes(b))
            .collect();
        (raw, values)
    }

    #[test]
    #[ignore = "requires an actual full HDR Vulkan adapter for product Hi-Z readback"]
    fn actual_product_hiz_normalized_conservative_mips() {
        let gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.tier(), RenderTier::WebGpuFull);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        assert_eq!(gpu.sample_count(), 1);
        let adv = gpu
            .pipelines
            .advanced
            .as_ref()
            .expect("actual product Hi-Z pipeline");
        let info = gpu.adapter_info();
        assert!(!info.name.contains(['\t', '\r', '\n']));
        assert!(!info.driver_info.contains(['\t', '\r', '\n']));
        println!(
            "R42_HIZ_ADAPTER\t{:?}\t{:?}\t{:?}\t{:?}\t{}\t{}\t{}",
            info.backend,
            info.device_type,
            gpu.tier(),
            gpu.hdr_format(),
            gpu.sample_count(),
            info.name,
            info.driver_info
        );
        let evidence = std::env::var_os("TRIA_R42_HIZ_EVIDENCE_DIR").map(std::path::PathBuf::from);
        if let Some(path) = &evidence {
            std::fs::create_dir(path).expect("fresh optional Hi-Z evidence directory");
        }
        let mut total_mips = 0_usize;
        let mut total_mismatches = 0_usize;
        for case in CASES {
            let (w, h) = (case.width, case.height);
            let levels = (w.max(h).ilog2() + 1).min(4);
            let mut source = vec![1.0_f32; (w * h) as usize];
            for &(x, y, depth) in case.markers {
                source[index(x, y, w)] = depth;
            }
            let upload: Vec<u8> = source.iter().flat_map(|v| v.to_le_bytes()).collect();
            // The test owns this mipped attachment solely to add an explicit
            // readback usage. Do not change the live transient attachment pool.
            let texture = gpu.device().create_texture(&wgpu::TextureDescriptor {
                label: Some("R42 test-owned Hi-Z attachment"),
                size: extent(w, h),
                mip_level_count: levels,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu::TextureFormat::R32Float,
                usage: wgpu::TextureUsages::COPY_DST
                    | wgpu::TextureUsages::COPY_SRC
                    | wgpu::TextureUsages::TEXTURE_BINDING
                    | wgpu::TextureUsages::RENDER_ATTACHMENT,
                view_formats: &[],
            });
            gpu.queue().write_texture(
                wgpu::TexelCopyTextureInfo {
                    texture: &texture,
                    mip_level: 0,
                    origin: wgpu::Origin3d::ZERO,
                    aspect: wgpu::TextureAspect::All,
                },
                &upload,
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(w * 4),
                    rows_per_image: Some(h),
                },
                extent(w, h),
            );
            let views: Vec<_> = (0..levels)
                .map(|mip| {
                    texture.create_view(&wgpu::TextureViewDescriptor {
                        base_mip_level: mip,
                        mip_level_count: Some(1),
                        ..Default::default()
                    })
                })
                .collect();
            let mut encoder =
                gpu.device()
                    .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                        label: Some("R42 actual Hi-Z product passes and readback"),
                    });
            // Use the actual already compiled product pipeline and the same
            // previous-mip view, layout, clear, group and draw convention as
            // Renderer::draw_view. No substitute shader or GPU computation.
            for mip in 1..levels as usize {
                let bg = gpu.device().create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("R42 product Hi-Z downsample input"),
                    layout: &adv.hiz_down_layout,
                    entries: &[wgpu::BindGroupEntry {
                        binding: 2,
                        resource: wgpu::BindingResource::TextureView(&views[mip - 1]),
                    }],
                });
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("R42 actual product Hi-Z downsample"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: &views[mip],
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::WHITE),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(&adv.hiz_downsample);
                pass.set_bind_group(0, &adv.common_group, &[]);
                pass.set_bind_group(1, &bg, &[]);
                pass.draw(0..3, 0..1);
            }
            let mut reads = Vec::new();
            for mip in 0..levels {
                let mw = (w >> mip).max(1);
                let mh = (h >> mip).max(1);
                let stride = (mw * 4).next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
                let buffer = gpu.device().create_buffer(&wgpu::BufferDescriptor {
                    label: Some("R42 Hi-Z exact staging"),
                    size: u64::from(stride) * u64::from(mh),
                    usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
                    mapped_at_creation: false,
                });
                encoder.copy_texture_to_buffer(
                    wgpu::TexelCopyTextureInfo {
                        texture: &texture,
                        mip_level: mip,
                        origin: wgpu::Origin3d::ZERO,
                        aspect: wgpu::TextureAspect::All,
                    },
                    wgpu::TexelCopyBufferInfo {
                        buffer: &buffer,
                        layout: wgpu::TexelCopyBufferLayout {
                            offset: 0,
                            bytes_per_row: Some(stride),
                            rows_per_image: Some(mh),
                        },
                    },
                    extent(mw, mh),
                );
                reads.push((mip, mw, mh, stride, buffer));
            }
            gpu.queue().submit([encoder.finish()]);
            let _ = gpu.device().poll(wgpu::Maintain::Wait);
            gpu.check_errors().unwrap();
            let mut expected = source;
            let (mut prev_w, mut prev_h) = (w, h);
            for (mip, mw, mh, stride, buffer) in reads {
                if mip > 0 {
                    expected = normalized_min(&expected, prev_w, prev_h);
                }
                let (raw, values) = readback(&gpu, &buffer, mw, mh, stride);
                assert_eq!(values.len(), expected.len());
                // The authored values are finite and binary-exact R32Float.
                assert!(
                    values
                        .iter()
                        .all(|v| v.is_finite() && (0.0..=1.0).contains(v))
                );
                let bad = values
                    .iter()
                    .zip(&expected)
                    .filter(|(a, b)| a.to_bits() != b.to_bits())
                    .count();
                if let Some(path) = &evidence {
                    std::fs::write(path.join(format!("{}-mip{mip}.f32le", case.name)), raw)
                        .unwrap();
                }
                total_mips += 1;
                total_mismatches += bad;
                println!(
                    "R42_HIZ_MIP\t{}\t{mip}\t{mw}\t{mh}\t{}\t{bad}",
                    case.name,
                    values.len()
                );
                prev_w = mw;
                prev_h = mh;
            }
            gpu.check_errors().unwrap();
        }
        println!(
            "R42_HIZ_FINISHED\t{}\t{total_mips}\t{total_mismatches}",
            CASES.len()
        );
        assert_eq!(
            total_mismatches, 0,
            "R42_HIZ_NONCONSERVATIVE normalized footprint omitted or misaddressed depth"
        );
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r44_unlit_tests.rs"]
mod r44_unlit_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r45_post_tests.rs"]
mod r45_post_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r46_static_unlit_tests.rs"]
mod r46_static_unlit_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r48_uniform_tests.rs"]
mod r48_uniform_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r51_empty_shadow_tests.rs"]
mod r51_empty_shadow_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r81_point_shadow_face_tests.rs"]
mod r81_point_shadow_face_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r54_static_bundle_tests.rs"]
mod r54_static_bundle_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r59_custom_pipeline_retention_tests.rs"]
mod r59_custom_pipeline_retention_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r68_shadow_only_map_tests.rs"]
mod r68_shadow_only_map_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r70_baked_level_zero_residency_tests.rs"]
mod r70_baked_level_zero_residency_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r71_shared_texture_view_tests.rs"]
mod r71_shared_texture_view_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r79_material_upload_tests.rs"]
mod r79_material_upload_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r83_background_yaw_tests.rs"]
mod r83_background_yaw_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r85_ibl_yaw_support.rs"]
mod r85_ibl_yaw_support;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r85_ibl_yaw_legacy.rs"]
mod r85_ibl_yaw_legacy;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r85_ibl_yaw_desired.rs"]
mod r85_ibl_yaw_desired;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r86_ordinary_depth_graph_tests.rs"]
mod r86_ordinary_depth_graph_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r87_cluster_index_upload_tests.rs"]
mod r87_cluster_index_upload_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r88_ordinary_full4_depth_graph_tests.rs"]
mod r88_ordinary_full4_depth_graph_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r101_skin_upload_tests.rs"]
mod r101_skin_upload_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r102_particle_upload_tests.rs"]
mod r102_particle_upload_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r103_splat_upload_tests.rs"]
mod r103_splat_upload_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r104_custom_uniform_tests.rs"]
pub(crate) mod r104_custom_uniform_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r105_morph_upload_tests.rs"]
pub(crate) mod r105_morph_upload_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r106_custom_instance_tests.rs"]
pub(crate) mod r106_custom_instance_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r107_cluster_cell_upload_tests.rs"]
pub(crate) mod r107_cluster_cell_upload_tests;
