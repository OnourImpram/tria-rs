//! Explicit, bounded single-sample HDR smooth-glass route; ordinary resources
//! and pipelines do not contain the additional snapshot bindings.
use std::sync::Arc;

use tria_geometry::Topology;
use tria_render::{
    Frame, ScreenRefractionFallback, ScreenRefractionSettings, ScreenRefractionStatus,
    screen_refraction_admission,
};
use wgpu::{
    Adapter, BindGroup, BindGroupLayout, Buffer, Device, Limits, TextureFormat, TextureUsages,
    TextureView,
};

use crate::{
    cache::{Cache, GpuVertex},
    pipeline::{
        DEPTH_FORMAT, DRAW_ID_ATTRS, GPU_VERTEX_ATTRS, HDR_FORMAT, Pipelines, create_uniform,
        sampler_entry, tex2d_entry,
    },
    scene::Prepared,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Why an explicit GPU screen-transmission request used the exact existing renderer.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuScreenRefractionFallback {
    /// The common CPU/GPU profile did not admit the authored frame.
    Profile(ScreenRefractionFallback),
    /// Initial implementation requires the full WebGPU tier.
    UnsupportedTier,
    /// Initial implementation requires the effective single-sample path.
    UnsupportedSamples,
    /// Required HDR/depth format usages are not available.
    UnsupportedFormat,
    /// The enabled device binding limits cannot support the opt-in pipeline.
    UnsupportedLimits,
    /// The actual prepared draw stream could not prove the sole optical batch.
    PreparedScene,
}

/// Outcome of an explicit GPU screen-transmission request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuScreenRefractionStatus {
    /// The opaque snapshot route was submitted. Individual guarded exit samples
    /// may still use straight-through color or the existing optical shading.
    Applied {
        /// Logical additional color/depth snapshot bytes (not driver memory).
        snapshot_bytes: usize,
    },
    /// No submitted optical draw required a snapshot.
    NoOpticalDraw,
    /// The previous optical approximation was retained. An independent
    /// explicitly requested background may still be applied.
    LegacyFallback(GpuScreenRefractionFallback),
}
use GpuScreenRefractionFallback as Fallback;
use GpuScreenRefractionStatus as Status;

/// Invalid explicit native smooth-screen absorption settings or ordinary GPU failure.
///
/// All medium options are checked even for a neutral or legacy-fallback frame.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuScreenRefractionAbsorptionError {
    /// A linear attenuation color component is not finite in [0, 1].
    InvalidAttenuationColor,
    /// Attenuation distance is not positive finite or positive infinity.
    InvalidAttenuationDistance,
    /// World-space traveled ray length is negative or nonfinite.
    InvalidRayLength,
    /// Ordinary frame, target, allocation or graphics backend failure.
    Gpu(crate::GpuError),
}

#[cfg(not(target_arch = "wasm32"))]
impl std::fmt::Display for GpuScreenRefractionAbsorptionError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidAttenuationColor => {
                f.write_str("screen absorption color requires finite linear RGB in [0, 1]")
            }
            Self::InvalidAttenuationDistance => {
                f.write_str("screen absorption distance requires positive finite or positive infinity")
            }
            Self::InvalidRayLength => {
                f.write_str("screen absorption requires a finite nonnegative world-space ray length")
            }
            Self::Gpu(error) => std::fmt::Display::fmt(error, f),
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl std::error::Error for GpuScreenRefractionAbsorptionError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(error) => Some(error),
            _ => None,
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl From<crate::GpuError> for GpuScreenRefractionAbsorptionError {
    fn from(error: crate::GpuError) -> Self {
        Self::Gpu(error)
    }
}

// Validate before any frame resource work. Use the represented inputs in f64
// so even the ratio of MAX and the smallest positive f32 stays finite. Keep
// exact zero/one cases and both signed zeros out of powf.
#[cfg(not(target_arch = "wasm32"))]
pub(crate) fn absorption_factors(
    settings: ScreenRefractionSettings,
    color: [f32; 3],
    distance: f32,
) -> Result<[f32; 3], GpuScreenRefractionAbsorptionError> {
    use GpuScreenRefractionAbsorptionError as Error;
    if !color.into_iter().all(|c| (0.0..=1.0).contains(&c)) {
        return Err(Error::InvalidAttenuationColor);
    }
    if distance.is_nan() || distance <= 0.0 {
        return Err(Error::InvalidAttenuationDistance);
    }
    let length = settings.ray_length;
    if !length.is_finite() || length < 0.0 {
        return Err(Error::InvalidRayLength);
    }
    if length == 0.0 || distance == f32::INFINITY {
        return Ok([1.0; 3]);
    }
    let ratio = f64::from(length) / f64::from(distance);
    Ok(color.map(|c| {
        if c == 0.0 {
            0.0
        } else if c == 1.0 {
            1.0
        } else {
            f64::from(c).powf(ratio) as f32
        }
    }))
}

pub(crate) struct Capabilities<'a> {
    pub adapter: &'a Adapter,
    pub device: &'a Device,
    pub tier: RenderTier,
    pub samples: u32,
    pub hdr: TextureFormat,
}

#[derive(Clone, Copy)]
pub(crate) struct Active {
    pub batch_index: usize,
    pub ray_length: f32,
    pub bytes: usize,
}

fn limits_eligible(limits: &Limits) -> bool {
    limits.max_bind_groups >= 4
        && limits.max_bindings_per_bind_group >= 13
        && limits.max_sampled_textures_per_shader_stage >= 10
        && limits.max_samplers_per_shader_stage >= 7
        && limits.max_uniform_buffers_per_shader_stage >= 4
        && limits.max_storage_buffers_per_shader_stage >= 4
}

fn formats_eligible(caps: &Capabilities<'_>) -> bool {
    let required = TextureUsages::COPY_SRC
        | TextureUsages::COPY_DST
        | TextureUsages::TEXTURE_BINDING
        | TextureUsages::RENDER_ATTACHMENT;
    caps.hdr == HDR_FORMAT
        && [HDR_FORMAT, DEPTH_FORMAT].into_iter().all(|format| {
            caps.adapter
                .get_texture_format_features(format)
                .allowed_usages
                .contains(required)
                && format
                    .guaranteed_format_features(caps.device.features())
                    .allowed_usages
                    .contains(required)
        })
}

pub(crate) fn admit(
    frame: &Frame,
    data: &Prepared,
    size: [usize; 2],
    settings: ScreenRefractionSettings,
    caps: Capabilities<'_>,
) -> Result<Active, Status> {
    let profile = screen_refraction_admission(frame, size, settings).map_err(|s| match s {
        ScreenRefractionStatus::NoOpticalDraw => Status::NoOpticalDraw,
        ScreenRefractionStatus::LegacyFallback(reason) => {
            Status::LegacyFallback(Fallback::Profile(reason))
        }
        ScreenRefractionStatus::Applied { .. } => unreachable!("allocation-free admission"),
    })?;
    let fallback = |reason| Status::LegacyFallback(reason);
    if caps.tier != RenderTier::WebGpuFull {
        return Err(fallback(Fallback::UnsupportedTier));
    }
    if caps.samples != 1 {
        return Err(fallback(Fallback::UnsupportedSamples));
    }
    if !formats_eligible(&caps) {
        return Err(fallback(Fallback::UnsupportedFormat));
    }
    if !limits_eligible(&caps.device.limits()) {
        return Err(fallback(Fallback::UnsupportedLimits));
    }
    let mut glass = data
        .batches
        .iter()
        .enumerate()
        .filter(|(_, b)| b.transparent);
    let Some((batch_index, batch)) = glass.next() else {
        return Err(fallback(Fallback::PreparedScene));
    };
    // Confirm the exact final instance and stream before splitting the scene pass.
    let source = &frame.draws[profile.draw_index];
    let record = data.draw_records.get(batch.range.start as usize);
    let material = record.and_then(|r| data.materials.get(r.meta[0] as usize));
    if glass.next().is_some()
        || batch.flat
        || batch.key.topology != Topology::TriangleList
        || batch.range.end.checked_sub(batch.range.start) != Some(1)
        || batch.key.mesh != Arc::as_ptr(&source.mesh) as usize
        || batch.key.double_sided
        || batch.key.textures != [0; 5]
        || !record.is_some_and(|r| r.meta[2] == 0 && r.morph_meta[0] == 0)
        || !material.is_some_and(|m| m.emissive_cutoff[3] == -2. && m.clearcoat_ior_trans[3] > 0.)
        || data.custom_draws.iter().any(|d| d.transparent)
        || !data.selected_batches.is_empty()
        || !data.splat_instances.is_empty()
        || !data.particle_batches.is_empty()
        || !data.debug_line_batches.is_empty()
    {
        return Err(fallback(Fallback::PreparedScene));
    }
    let bytes = profile
        .pixel_count
        .checked_mul(12)
        .ok_or_else(|| fallback(Fallback::Profile(ScreenRefractionFallback::SnapshotBudget)))?;
    Ok(Active {
        batch_index,
        ray_length: settings.ray_length,
        bytes,
    })
}

// Replace uniquely pinned semantic seams in a separate shader module. The
// ordinary Full/Tier1 composed code is not changed or recompiled by this route.
fn replace_once(source: String, old: &str, new: &str) -> String {
    assert_eq!(
        source.matches(old).count(),
        1,
        "screen refraction shader seam changed"
    );
    source.replacen(old, new, 1)
}

fn compose() -> String {
    let mut src = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    src = replace_once(
        src,
        "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)",
        "fn fs_screen_refraction(p: VertexOut, @builtin(front_facing) front_facing: bool)",
    );
    src = replace_once(
        src,
        "    let nv = max(dot(n, v), 0.0001);\n\n    // Normal that mirrors",
        "    let nv = max(dot(n, v), 0.0001);\n    let scene_sample = screen_behind(p.clip_pos.xyz, p.world_pos, n, v, ior);\n    let screen_valid = scene_sample.a == 1.0;\n\n    // Normal that mirrors",
    );
    src = replace_once(
        src,
        "        if (transmission > 0.0) {\n            let refr = refract(-v, n, 1.0 / ior);",
        "        if (transmission > 0.0 && !screen_valid) {\n            let refr = refract(-v, n, 1.0 / ior);",
    );
    for value in [
        "u_globals.ambient.rgb * albedo * ao",
        "hemi * albedo * (1.0 - metallic * 0.5) * ao",
        "irr * albedo * (1.0 - metallic * 0.5) * ao",
    ] {
        let old = format!("linear = linear + {value};");
        let new = format!(
            "if (screen_valid) {{\n                linear = linear + ({value}) * (1.0 - transmission);\n            }} else {{\n                linear = linear + {value};\n            }}"
        );
        src = replace_once(src, &old, &new);
    }
    src = replace_once(
        src,
        "    // Atmospheric fog\n    linear = apply_fog(linear, cam_dist);",
        "    if (screen_valid) {\n        let grazing = pow(1.0 - min(nv, 1.0), 5.0);\n        let f = clamp(f0 + (vec3<f32>(f90) - f0) * grazing, vec3<f32>(0.0), vec3<f32>(1.0));\n        linear = linear + scene_sample.rgb * albedo * transmission * (vec3<f32>(1.0) - f);\n    }\n\n    // Atmospheric fog\n    linear = apply_fog(linear, cam_dist);",
    );
    src = replace_once(
        src,
        "    return vec4<f32>(linear, out_alpha);",
        "    return vec4<f32>(linear, select(out_alpha, 1.0, screen_valid));",
    );
    src.push_str(include_str!("../shaders/screen_refraction.wgsl"));
    src
}

// Reuse the exact admitted R55 shader and layout in a distinct native
// variant. The uniform's former padding carries precomputed linear RGB
// factors only here; the old shader never reads it.
#[cfg(not(target_arch = "wasm32"))]
fn compose_absorption() -> String {
    replace_once(
        compose(),
        "scene_sample.rgb * albedo * transmission * (vec3<f32>(1.0) - f)",
        "(scene_sample.rgb * u_screen_refraction.yzw) * albedo * transmission * (vec3<f32>(1.0) - f)",
    )
}

pub(crate) struct Pipeline {
    pub pipeline: wgpu::RenderPipeline,
    layout: BindGroupLayout,
    pub uniform: Buffer,
}
impl Pipeline {
    pub fn new(device: &Device, pipe: &Pipelines) -> Self {
        Self::from_source(device, pipe, compose())
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub fn new_absorption(device: &Device, pipe: &Pipelines) -> Self {
        Self::from_source(device, pipe, compose_absorption())
    }

    fn from_source(device: &Device, pipe: &Pipelines, source: String) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let mut entries = Vec::with_capacity(13);
        for slot in 0..5 {
            entries.push(tex2d_entry(slot * 2, f));
            entries.push(sampler_entry(slot * 2 + 1, f));
        }
        let texture = |binding, sample_type| wgpu::BindGroupLayoutEntry {
            binding,
            visibility: f,
            ty: wgpu::BindingType::Texture {
                sample_type,
                view_dimension: wgpu::TextureViewDimension::D2,
                multisampled: false,
            },
            count: None,
        };
        entries.push(texture(
            10,
            wgpu::TextureSampleType::Float { filterable: false },
        ));
        entries.push(texture(11, wgpu::TextureSampleType::Depth));
        entries.push(wgpu::BindGroupLayoutEntry {
            binding: 12,
            visibility: f,
            ty: wgpu::BindingType::Buffer {
                ty: wgpu::BufferBindingType::Uniform,
                has_dynamic_offset: false,
                min_binding_size: wgpu::BufferSize::new(16),
            },
            count: None,
        });
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria screen glass textures"),
            entries: &entries,
        });
        let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria screen glass pipeline layout"),
            bind_group_layouts: &[
                &pipe.pbr_global_layout,
                &pipe.pbr_draw_layout,
                &layout,
                &pipe.morph_layout,
            ],
            push_constant_ranges: &[],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria screen glass shader"),
            source: wgpu::ShaderSource::Wgsl(source.into()),
        });
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Tria screen glass cull"),
            layout: Some(&pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_main"),
                compilation_options: Default::default(),
                buffers: &[
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<GpuVertex>() as u64,
                        step_mode: wgpu::VertexStepMode::Vertex,
                        attributes: &GPU_VERTEX_ATTRS,
                    },
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<u32>() as u64,
                        step_mode: wgpu::VertexStepMode::Instance,
                        attributes: &DRAW_ID_ATTRS,
                    },
                ],
            },
            primitive: wgpu::PrimitiveState {
                topology: wgpu::PrimitiveTopology::TriangleList,
                front_face: wgpu::FrontFace::Ccw,
                cull_mode: Some(wgpu::Face::Back),
                ..Default::default()
            },
            depth_stencil: Some(wgpu::DepthStencilState {
                format: DEPTH_FORMAT,
                depth_write_enabled: false,
                depth_compare: wgpu::CompareFunction::Less,
                stencil: Default::default(),
                bias: Default::default(),
            }),
            multisample: wgpu::MultisampleState::default(),
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some("fs_screen_refraction"),
                compilation_options: Default::default(),
                targets: &[Some(wgpu::ColorTargetState {
                    format: HDR_FORMAT,
                    blend: Some(wgpu::BlendState::ALPHA_BLENDING),
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            multiview: None,
            cache: None,
        });
        Self {
            pipeline,
            layout,
            uniform: create_uniform(device, "Tria screen glass ray length", 16),
        }
    }

    // Frame-local group: never retained in material cache or render bundles.
    pub fn bind_group(
        &self,
        device: &Device,
        cache: &Cache,
        color: &TextureView,
        depth: &TextureView,
    ) -> BindGroup {
        let mut entries = Vec::with_capacity(13);
        for slot in 0..5 {
            let (view, sampler) = cache.tex_view_and_sampler(0, slot == 1);
            entries.push(wgpu::BindGroupEntry {
                binding: slot * 2,
                resource: wgpu::BindingResource::TextureView(view),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: slot * 2 + 1,
                resource: wgpu::BindingResource::Sampler(sampler),
            });
        }
        entries.extend([
            wgpu::BindGroupEntry {
                binding: 10,
                resource: wgpu::BindingResource::TextureView(color),
            },
            wgpu::BindGroupEntry {
                binding: 11,
                resource: wgpu::BindingResource::TextureView(depth),
            },
            wgpu::BindGroupEntry {
                binding: 12,
                resource: self.uniform.as_entire_binding(),
            },
        ]);
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame-local screen glass"),
            layout: &self.layout,
            entries: &entries,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn screen_refraction_shader_and_limits() {
        let source = compose();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let info = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        )
        .validate(&module)
        .unwrap();
        let new_bindings: Vec<_> = module
            .global_variables
            .iter()
            .filter_map(|(handle, global)| {
                let binding = global.binding.as_ref()?;
                (binding.group == 2 && binding.binding >= 10).then_some((handle, binding.binding))
            })
            .collect();
        let mut bindings: Vec<_> = new_bindings.iter().map(|(_, binding)| *binding).collect();
        bindings.sort_unstable();
        assert_eq!(bindings, [10, 11, 12]);
        for (i, entry) in module.entry_points.iter().enumerate() {
            for &(handle, _) in &new_bindings {
                assert_eq!(
                    !info.get_entry_point(i)[handle].is_empty(),
                    entry.name == "fs_screen_refraction"
                );
            }
        }
        assert_eq!(
            module
                .entry_points
                .iter()
                .filter(|e| e.name == "fs_screen_refraction")
                .count(),
            1
        );
        assert!(module.entry_points.iter().all(|e| e.name != "fs_main"));
        assert!(!compose_pbr_wgsl(RenderTier::WebGpuFull).contains("t_screen_opaque_color"));
        assert!(!compose_pbr_wgsl(RenderTier::WebGl2Downlevel).contains("t_screen_opaque_color"));
        let limits = Limits::default();
        assert!(limits_eligible(&limits));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 12,
            ..limits.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_sampled_textures_per_shader_stage: 9,
            ..limits.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_uniform_buffers_per_shader_stage: 3,
            ..limits.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_bind_groups: 3,
            ..limits.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_samplers_per_shader_stage: 6,
            ..limits.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_storage_buffers_per_shader_stage: 3,
            ..limits
        }));
    }
}
