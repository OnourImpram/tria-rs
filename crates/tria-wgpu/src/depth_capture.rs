//! Explicit native completed opaque depth capture; no portable texture or readback.
use tria_geometry::Topology;
use tria_render::{Draw, Fog, Frame, ShadingModel, ToneMapMode};
use wgpu::TextureUsages as Usages;

use crate::{
    GpuError, lighting_yaw,
    pipeline::{DEPTH_FORMAT, HDR_FORMAT},
};

const MAX_CAPTURE_PIXELS: u64 = 16_777_216;
const MAX_MIN4_CAPTURE_PIXELS: u64 = 4_194_304;

/// A completed immutable native single-sample Depth32Float capture.
///
/// The sampled view reports normalized hardware depth in [0, 1], not linear
/// camera distance. Clear pixels hold 1. The creating device owns the output;
/// subsequent renderer frames, transient reuse, resize and cache clearing
/// cannot overwrite it. No attachment, storage binding, host pixels or
/// writable texture handle is exposed. A cloned view retains its resource on
/// the same device even after this handle is dropped.
#[derive(Debug)]
pub struct GpuDepthCapture {
    texture: wgpu::Texture,
    view: wgpu::TextureView,
}

impl GpuDepthCapture {
    pub(crate) fn new(device: &wgpu::Device, width: u32, height: u32) -> Self {
        let texture = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria immutable native opaque depth capture"),
            size: wgpu::Extent3d {
                width,
                height,
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: DEPTH_FORMAT,
            usage: Usages::COPY_DST | Usages::TEXTURE_BINDING,
            view_formats: &[],
        });
        let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
        Self { texture, view }
    }

    pub(crate) const fn texture(&self) -> &wgpu::Texture {
        &self.texture
    }

    /// The same-device sampled depth view (for example, texture_depth_2d).
    #[must_use]
    pub const fn view(&self) -> &wgpu::TextureView {
        &self.view
    }

    /// Width in pixels of the captured frame.
    #[must_use]
    pub fn width(&self) -> u32 {
        self.texture.width()
    }

    /// Height in pixels of the captured frame.
    #[must_use]
    pub fn height(&self) -> u32 {
        self.texture.height()
    }
}

/// Typed denial of an explicit native opaque depth capture.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuDepthCaptureError {
    /// Target is not a single-layer, single-mip, single-sample 2D color attachment.
    InvalidTarget,
    /// Only the native Full tier supports this initial route.
    UnsupportedTier,
    /// Only single-sample scene depth is supported, without depth resolve.
    UnsupportedSamples,
    /// The explicit minimum depth resolve requires exactly four scene samples.
    UnsupportedResolveSamples,
    /// Required native color/depth formats or depth usages are unavailable.
    UnsupportedFormat,
    /// Camera, authored draw or frame flags are outside the admitted opaque route.
    UnsupportedFrame,
    /// The route-specific capture pixel bound was exceeded.
    CaptureBudget,
    /// Ordinary frame, extent, graph or graphics backend failure.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuDepthCaptureError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidTarget => f.write_str("incompatible opaque depth capture color target"),
            Self::UnsupportedTier => f.write_str("opaque depth capture requires native Full tier"),
            Self::UnsupportedSamples => {
                f.write_str("opaque depth capture requires single-sample depth")
            }
            Self::UnsupportedResolveSamples => {
                f.write_str("minimum sample depth capture requires four scene samples")
            }
            Self::UnsupportedFormat => {
                f.write_str("unsupported opaque depth capture format or usage")
            }
            Self::UnsupportedFrame => f.write_str("unsupported opaque depth capture frame"),
            Self::CaptureBudget => f.write_str("opaque depth capture exceeds its pixel budget"),
            Self::Gpu(e) => std::fmt::Display::fmt(e, f),
        }
    }
}

impl std::error::Error for GpuDepthCaptureError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuDepthCaptureError {
    fn from(error: GpuError) -> Self {
        Self::Gpu(error)
    }
}

pub(crate) fn within_budget(width: u32, height: u32) -> bool {
    u64::from(width) * u64::from(height) <= MAX_CAPTURE_PIXELS
}

pub(crate) fn supported_gpu(adapter: &wgpu::Adapter, device: &wgpu::Device) -> bool {
    let usages =
        Usages::RENDER_ATTACHMENT | Usages::COPY_SRC | Usages::COPY_DST | Usages::TEXTURE_BINDING;
    adapter
        .get_texture_format_features(DEPTH_FORMAT)
        .allowed_usages
        .contains(usages)
        && DEPTH_FORMAT
            .guaranteed_format_features(device.features())
            .allowed_usages
            .contains(usages)
}

pub(crate) fn within_min4_budget(width: u32, height: u32) -> bool {
    u64::from(width) * u64::from(height) <= MAX_MIN4_CAPTURE_PIXELS
}

pub(crate) fn supported_min4_gpu(adapter: &wgpu::Adapter, device: &wgpu::Device) -> bool {
    use wgpu::TextureFormatFeatureFlags as Flags;

    supported_gpu(adapter, device)
        && [
            (DEPTH_FORMAT, Flags::MULTISAMPLE_X4),
            (
                HDR_FORMAT,
                Flags::MULTISAMPLE_X4 | Flags::MULTISAMPLE_RESOLVE,
            ),
        ]
        .into_iter()
        .all(|(format, flags)| {
            [
                adapter.get_texture_format_features(format),
                format.guaranteed_format_features(device.features()),
            ]
            .into_iter()
            .all(|f| {
                f.allowed_usages.contains(Usages::RENDER_ATTACHMENT) && f.flags.contains(flags)
            })
        })
}

pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    // Reuse the exact represented rigid camera recognition of the native
    // explicit lighting route. No combined-only, jitter or custom projection.
    lighting_yaw::canonical_camera(frame)
        && p.tone_map == ToneMapMode::Linear
        && p.exposure == 1.0
        && !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && !p.fxaa_enabled
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && p.film_grain == 0.0
        && frame.clear[3] == 1.0
        && frame.environment.is_none()
        && frame.lights.environment.is_none()
        && matches!(frame.lights.fog, Fog::None)
        && !frame.has_outline()
        && frame.csm.is_none()
        && frame.shadow_casters.is_empty()
        && frame.caster_bounds.is_none()
        && frame.lights.spot_shadows.is_empty()
        && frame.lights.point_shadows.is_empty()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.custom_shaders.is_empty()
        && frame.skin_palettes.is_empty()
        // Admit every original authored draw, including hidden/empty draws.
        && frame.draws.iter().all(supported_draw)
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && draw.model.is_affine()
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && m.is_unlit()
        && m.base_color[3] == 1.0
        && !m.blend
        && !m.transparent()
        && m.alpha_cutoff.is_none()
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && m.line.is_none()
        && m.point.is_none()
        && !draw.selected
        && !draw.shadows.cast
        && !draw.shadows.receive
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw
            .mesh
            .colors()
            .is_none_or(|colors| colors.iter().all(|c| c[3] == 1.0))
}

// Native explicit route only. The independently owned published capture
// remains COPY_DST | TEXTURE_BINDING, not a writable render attachment.
const MIN4_SHADER: &str = r#"
@group(0) @binding(0) var source_depth: texture_depth_multisampled_2d;

@vertex
fn vs_min_depth(@builtin(vertex_index) i: u32) -> @builtin(position) vec4<f32> {
    let points = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -1.0), vec2<f32>(3.0, -1.0), vec2<f32>(-1.0, 3.0));
    return vec4<f32>(points[i], 0.0, 1.0);
}

@fragment
fn fs_min_depth(@builtin(position) p: vec4<f32>) -> @builtin(frag_depth) f32 {
    // The private single-sample attachment has the same pixel extent.
    let at = vec2<i32>(p.xy);
    let d0 = textureLoad(source_depth, at, 0);
    let d1 = textureLoad(source_depth, at, 1);
    let d2 = textureLoad(source_depth, at, 2);
    let d3 = textureLoad(source_depth, at, 3);
    return min(min(d0, d1), min(d2, d3));
}
"#;

/// Encode the explicit Full4 depth-only resolve and copy into a sampled-only
/// owned output. The private scratch is never published or pooled.
pub(crate) fn encode_min4(
    device: &wgpu::Device,
    encoder: &mut wgpu::CommandEncoder,
    source: &wgpu::TextureView,
    capture: &GpuDepthCapture,
) {
    let size = wgpu::Extent3d {
        width: capture.width(),
        height: capture.height(),
        depth_or_array_layers: 1,
    };
    let scratch = device.create_texture(&wgpu::TextureDescriptor {
        label: Some("Tria private minimum sample depth resolve"),
        size,
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: DEPTH_FORMAT,
        usage: Usages::RENDER_ATTACHMENT | Usages::COPY_SRC,
        view_formats: &[],
    });
    let view = scratch.create_view(&wgpu::TextureViewDescriptor::default());
    let module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("Tria minimum four depth samples"),
        source: wgpu::ShaderSource::Wgsl(MIN4_SHADER.into()),
    });
    let depth_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
        label: Some("Tria multisampled depth resolve layout"),
        entries: &[wgpu::BindGroupLayoutEntry {
            binding: 0,
            visibility: wgpu::ShaderStages::FRAGMENT,
            ty: wgpu::BindingType::Texture {
                sample_type: wgpu::TextureSampleType::Depth,
                view_dimension: wgpu::TextureViewDimension::D2,
                multisampled: true,
            },
            count: None,
        }],
    });
    let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("Tria minimum four depth samples source"),
        layout: &depth_layout,
        entries: &[wgpu::BindGroupEntry {
            binding: 0,
            resource: wgpu::BindingResource::TextureView(source),
        }],
    });
    let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
        label: Some("Tria minimum depth resolve pipeline layout"),
        bind_group_layouts: &[&depth_layout],
        push_constant_ranges: &[],
    });
    let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: Some("Tria minimum depth resolve"),
        layout: Some(&layout),
        vertex: wgpu::VertexState {
            module: &module,
            entry_point: Some("vs_min_depth"),
            compilation_options: Default::default(),
            buffers: &[],
        },
        primitive: Default::default(),
        depth_stencil: Some(wgpu::DepthStencilState {
            format: DEPTH_FORMAT,
            depth_write_enabled: true,
            depth_compare: wgpu::CompareFunction::Always,
            stencil: Default::default(),
            bias: Default::default(),
        }),
        multisample: Default::default(),
        fragment: Some(wgpu::FragmentState {
            module: &module,
            entry_point: Some("fs_min_depth"),
            compilation_options: Default::default(),
            targets: &[],
        }),
        multiview: None,
        cache: None,
    });
    {
        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
            label: Some("Tria private Full4 minimum depth pass"),
            color_attachments: &[],
            depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                view: &view,
                depth_ops: Some(wgpu::Operations {
                    load: wgpu::LoadOp::Clear(1.0),
                    store: wgpu::StoreOp::Store,
                }),
                stencil_ops: None,
            }),
            ..Default::default()
        });
        pass.set_pipeline(&pipeline);
        pass.set_bind_group(0, &group, &[]);
        pass.draw(0..3, 0..1);
    }
    encoder.copy_texture_to_texture(
        scratch.as_image_copy(),
        capture.texture().as_image_copy(),
        size,
    );
}
