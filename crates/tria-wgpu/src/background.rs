//! Private raw 2D panorama source and HDR scene-background draw. No changes
//! to the ordinary mesh, material, IBL, or post-process shader interfaces.
use tria_render::{
    BackgroundAdmission, BackgroundSourceInfo, EnvironmentBackground,
    EnvironmentBackgroundFallback, Frame, background_admission,
};
use wgpu::{Device, Queue, TextureFormat, TextureUsages};

use crate::{
    GpuScreenRefractionStatus,
    gpu::extent,
    ibl::f32_to_f16,
    pipeline::{
        DEPTH_FORMAT, HDR_FORMAT, create_uniform, sampler_entry, tex2d_entry, uniform_entry,
    },
    shader_compose::RenderTier,
};

/// Why an explicitly requested GPU background retained the authored clear.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuEnvironmentBackgroundFallback {
    /// Shared source, camera, post, or radiance guard.
    Profile(EnvironmentBackgroundFallback),
    /// Initial implementation requires Full tier.
    UnsupportedTier,
    /// Effective sample count is neither one nor four.
    UnsupportedSamples,
    /// Required filterable HDR16 format usages are unavailable.
    UnsupportedFormat,
    /// Source dimensions or pipeline bindings exceed enabled device limits.
    UnsupportedLimits,
    /// Bounded temporary source staging reservation failed.
    SourceBudget,
}

/// GPU result of the independent visible background request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuEnvironmentBackgroundStatus {
    /// The HDR scene background was submitted without an observed backend fault.
    Applied {
        /// Logical source texture bytes, not physical device memory.
        texture_bytes: usize,
    },
    /// The authored solid clear was retained.
    LegacyFallback(GpuEnvironmentBackgroundFallback),
}

/// Failure in a strict native visible panorama yaw request.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuEnvironmentBackgroundYawError {
    /// The authored yaw was not a finite radian angle in [-PI, PI].
    InvalidYaw,
    /// The existing native background profile could not be admitted.
    Background(GpuEnvironmentBackgroundFallback),
    /// A target, frame or graphics backend error.
    Gpu(crate::GpuError),
}

#[cfg(not(target_arch = "wasm32"))]
impl std::fmt::Display for GpuEnvironmentBackgroundYawError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidYaw => f.write_str("invalid visible HDR panorama yaw"),
            Self::Background(reason) => write!(f, "unsupported visible HDR panorama: {reason:?}"),
            Self::Gpu(error) => std::fmt::Display::fmt(error, f),
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl std::error::Error for GpuEnvironmentBackgroundYawError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(error) => Some(error),
            _ => None,
        }
    }
}

/// Outcomes for each explicitly requested GPU profile option.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct GpuNativeRenderProfileStatus {
    /// Absent if no background was requested.
    pub environment_background: Option<GpuEnvironmentBackgroundStatus>,
    /// Absent if no screen refraction was requested.
    pub screen_refraction: Option<GpuScreenRefractionStatus>,
}

use GpuEnvironmentBackgroundFallback as Fallback;
use GpuEnvironmentBackgroundStatus as Status;

pub(crate) struct Capabilities<'a> {
    pub adapter: &'a wgpu::Adapter,
    pub device: &'a Device,
    pub tier: RenderTier,
    pub samples: u32,
    pub hdr: TextureFormat,
}

pub(crate) fn admit<'a>(
    frame: &Frame,
    request: EnvironmentBackground<'a>,
    caps: Capabilities<'_>,
    previous: Option<BackgroundSourceInfo>,
) -> Result<BackgroundAdmission<'a>, Status> {
    let fallback = Status::LegacyFallback;
    if caps.tier != RenderTier::WebGpuFull {
        return Err(fallback(Fallback::UnsupportedTier));
    }
    if !matches!(caps.samples, 1 | 4) {
        return Err(fallback(Fallback::UnsupportedSamples));
    }
    let usage = TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING;
    let formats = [
        caps.adapter.get_texture_format_features(HDR_FORMAT),
        HDR_FORMAT.guaranteed_format_features(caps.device.features()),
    ];
    if caps.hdr != HDR_FORMAT
        || formats.into_iter().any(|f| {
            !f.allowed_usages.contains(usage)
                || !f
                    .flags
                    .contains(wgpu::TextureFormatFeatureFlags::FILTERABLE)
        })
    {
        return Err(fallback(Fallback::UnsupportedFormat));
    }
    // The private backdrop is drawn in the existing scene pass, not a
    // separate resolved image. Require the same legal multisampled HDR
    // attachment, resolve and depth capabilities before source allocation.
    if caps.samples == 4
        && [
            (
                HDR_FORMAT,
                wgpu::TextureFormatFeatureFlags::MULTISAMPLE_X4
                    | wgpu::TextureFormatFeatureFlags::MULTISAMPLE_RESOLVE,
            ),
            (
                DEPTH_FORMAT,
                wgpu::TextureFormatFeatureFlags::MULTISAMPLE_X4,
            ),
        ]
        .into_iter()
        .any(|(format, flags)| {
            [
                caps.adapter.get_texture_format_features(format),
                format.guaranteed_format_features(caps.device.features()),
            ]
            .into_iter()
            .any(|f| {
                !f.allowed_usages.contains(TextureUsages::RENDER_ATTACHMENT)
                    || !f.flags.contains(flags)
            })
        })
    {
        return Err(fallback(Fallback::UnsupportedFormat));
    }
    let info = background_admission(frame, request, previous)
        .map_err(|reason| fallback(Fallback::Profile(reason)))?;
    let limits = caps.device.limits();
    if info
        .source_info()
        .size()
        .into_iter()
        .any(|d| d > limits.max_texture_dimension_2d)
        || limits.max_bind_groups < 1
        || limits.max_bindings_per_bind_group < 3
        || limits.max_sampled_textures_per_shader_stage < 1
        || limits.max_samplers_per_shader_stage < 1
        || limits.max_uniform_buffers_per_shader_stage < 1
        || limits.max_uniform_buffer_binding_size < 64
    {
        return Err(fallback(Fallback::UnsupportedLimits));
    }
    Ok(info)
}

struct Source {
    info: BackgroundSourceInfo,
    _texture: wgpu::Texture,
    group: wgpu::BindGroup,
}

pub(crate) struct Pipeline {
    pipeline: wgpu::RenderPipeline,
    layout: wgpu::BindGroupLayout,
    sampler: wgpu::Sampler,
    uniform: wgpu::Buffer,
    source: Source,
}

impl Pipeline {
    pub fn info(&self) -> BackgroundSourceInfo {
        self.source.info
    }

    // Only build a new source upload for a distinct immutable revision/shape.
    // No render pipeline or source texture is allocated before the bounded
    // staging reservation is known to succeed.
    pub fn prepare(
        slot: &mut Option<Self>,
        device: &Device,
        queue: &Queue,
        active: BackgroundAdmission<'_>,
        samples: u32,
        size: [u32; 2],
        yaw_turns: f32,
    ) -> Result<bool, Status> {
        let info = active.source_info();
        let upload = slot.as_ref().is_none_or(|s| s.info() != info);
        if upload {
            let mut bytes = Vec::new();
            bytes
                .try_reserve_exact(info.texture_bytes())
                .map_err(|_| Status::LegacyFallback(Fallback::SourceBudget))?;
            for [r, g, b] in active.source_rgb().as_chunks::<3>().0 {
                for value in [*r, *g, *b, 1.] {
                    bytes.extend_from_slice(&f32_to_f16(value).to_le_bytes());
                }
            }
            debug_assert_eq!(bytes.len(), info.texture_bytes());
            if let Some(state) = slot {
                state.source = Self::new_source(
                    device,
                    queue,
                    info,
                    &bytes,
                    &state.layout,
                    &state.uniform,
                    &state.sampler,
                );
            } else {
                *slot = Some(Self::new(device, queue, info, &bytes, samples));
            }
        }
        let state = slot.as_ref().expect("admitted background pipeline");
        // The unused fourth component belongs only to this private backdrop
        // uniform. Camera, IBL, source revision and binding layout stay intact.
        let mut uniform = active.uniform(size[0] as usize, size[1] as usize);
        uniform[3][3] = yaw_turns;
        queue.write_buffer(&state.uniform, 0, bytemuck::bytes_of(&uniform));
        Ok(upload)
    }

    fn new_source(
        device: &Device,
        queue: &Queue,
        info: BackgroundSourceInfo,
        bytes: &[u8],
        layout: &wgpu::BindGroupLayout,
        uniform: &wgpu::Buffer,
        sampler: &wgpu::Sampler,
    ) -> Source {
        let [w, h] = info.size();
        let texture = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria raw HDR background panorama"),
            size: extent(w, h),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: HDR_FORMAT,
            usage: TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING,
            view_formats: &[],
        });
        queue.write_texture(
            texture.as_image_copy(),
            bytes,
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(w * 8),
                rows_per_image: Some(h),
            },
            texture.size(),
        );
        let view = texture.create_view(&Default::default());
        let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria HDR background resources"),
            layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: uniform.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::TextureView(&view),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: wgpu::BindingResource::Sampler(sampler),
                },
            ],
        });
        Source {
            info,
            _texture: texture,
            group,
        }
    }

    // Effective samples are immutable within a Renderer. The cached source
    // remains a single-sample texture in either admitted scene mode.
    fn new(
        device: &Device,
        queue: &Queue,
        info: BackgroundSourceInfo,
        bytes: &[u8],
        samples: u32,
    ) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria HDR background layout"),
            entries: &[
                uniform_entry(0, f, 64, false),
                tex2d_entry(1, f),
                sampler_entry(2, f),
            ],
        });
        let pipe_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria HDR background pipeline layout"),
            bind_group_layouts: &[&layout],
            push_constant_ranges: &[],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria literal HDR background shader"),
            source: wgpu::ShaderSource::Wgsl(
                include_str!("../shaders/environment_background.wgsl").into(),
            ),
        });
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Tria independent HDR background"),
            layout: Some(&pipe_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_environment_background"),
                compilation_options: Default::default(),
                buffers: &[],
            },
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: Some(wgpu::DepthStencilState {
                format: DEPTH_FORMAT,
                depth_write_enabled: false,
                depth_compare: wgpu::CompareFunction::Always,
                stencil: Default::default(),
                bias: Default::default(),
            }),
            multisample: wgpu::MultisampleState {
                count: samples,
                ..Default::default()
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some("fs_environment_background"),
                compilation_options: Default::default(),
                targets: &[Some(wgpu::ColorTargetState {
                    format: HDR_FORMAT,
                    blend: None,
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            multiview: None,
            cache: None,
        });
        let uniform = create_uniform(device, "Tria HDR background direction and intensity", 64);
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria HDR background longitude wrap / latitude clamp"),
            address_mode_u: wgpu::AddressMode::Repeat,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        let source = Self::new_source(device, queue, info, bytes, &layout, &uniform, &sampler);
        Self {
            pipeline,
            layout,
            sampler,
            uniform,
            source,
        }
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) fn r58_handles(&self) -> (&wgpu::RenderPipeline, &wgpu::Texture) {
        (&self.pipeline, &self.source._texture)
    }

    pub fn draw(&self, pass: &mut wgpu::RenderPass<'_>) {
        pass.set_pipeline(&self.pipeline);
        pass.set_bind_group(0, &self.source.group, &[]);
        pass.draw(0..3, 0..1);
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn r56_background_private_wgsl_validates() {
        let module =
            naga::front::wgsl::parse_str(include_str!("../shaders/environment_background.wgsl"))
                .unwrap();
        assert_eq!(module.entry_points.len(), 2);
        naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        )
        .validate(&module)
        .unwrap();
    }
}
