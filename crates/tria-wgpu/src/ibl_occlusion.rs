//! Explicit native static authored HDR indirect IBL occlusion; no portable
//! material, packed shader ABI, source texture or direct-light changes.
use std::{
    collections::{HashMap, HashSet},
    ops::Range,
    sync::Arc,
};

use tria_geometry::Topology;
use tria_render::{
    ColorSpace, Draw, EnvironmentMap, Fog, Frame, ShadingModel, TextureFilter, ToneMapMode,
};
use wgpu::{Device, Limits, TextureFormat, TextureFormatFeatureFlags, TextureUsages};

use crate::{
    GpuEnvironmentLightingYawError, GpuError, baked_lightmap,
    cache::GpuVertex,
    clearcoat_factors, lighting_yaw, opacity_map,
    pipeline::{DEPTH_FORMAT, DRAW_ID_ATTRS, GPU_VERTEX_ATTRS, HDR_FORMAT, Pipelines},
    scene::{OpaqueFaceCull, Prepared},
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Denial of explicit native indirect IBL occlusion, or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuIblOcclusionError {
    /// Nonempty requests require native Full tier.
    UnsupportedTier,
    /// Unsupported device, samples or static orthographic frame profile.
    UnsupportedProfile,
    /// Absent, procedural, malformed or nonfinite authored HDR source.
    InvalidSource,
    /// Authored HDR source, coefficient, intensity or prefilter range exceeded.
    SourceRange,
    /// Request, unique decoded AO payload or target pixel limit exceeded.
    ResourceBudget,
    /// Original draw absent, filtered or empty.
    InvalidDraw(usize),
    /// Duplicate request for the original authored draw.
    DuplicateDraw(usize),
    /// Draw outside the supported static opaque surface profile.
    UnsupportedSurface(usize),
    /// Missing selected AO map or unsupported decoded texture.
    UnsupportedSource(usize),
    /// Chart or transform outside the bounded represented domain.
    InvalidTransform(usize),
    /// Ordinary frame, target, resource or backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuIblOcclusionError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native IBL occlusion requires the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native IBL occlusion profile"),
            Self::InvalidSource => f.write_str("native IBL occlusion requires valid authored HDR"),
            Self::SourceRange => f.write_str("native IBL occlusion HDR source range exceeded"),
            Self::ResourceBudget => f.write_str("native IBL occlusion resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered IBL occlusion draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate IBL occlusion draw {i}"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported IBL occlusion surface {i}"),
            Self::UnsupportedSource(i) => {
                write!(f, "unsupported IBL occlusion texture for draw {i}")
            }
            Self::InvalidTransform(i) => write!(f, "invalid IBL occlusion transform for draw {i}"),
            Self::Gpu(e) => write!(f, "native IBL occlusion: {e}"),
        }
    }
}

impl std::error::Error for GpuIblOcclusionError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuIblOcclusionError {
    fn from(error: GpuError) -> Self {
        Self::Gpu(error)
    }
}

impl From<GpuEnvironmentLightingYawError> for GpuIblOcclusionError {
    fn from(error: GpuEnvironmentLightingYawError) -> Self {
        use GpuEnvironmentLightingYawError as E;
        match error {
            E::InvalidSource => Self::InvalidSource,
            E::SourceRange => Self::SourceRange,
            E::UnsupportedTier => Self::UnsupportedTier,
            E::InvalidYaw | E::UnsupportedFrame => Self::UnsupportedProfile,
            E::Gpu(error) => Self::Gpu(error),
        }
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_HDR_PIXELS: u64 = 1024 * 1024;

fn limits_eligible(limits: &Limits) -> bool {
    // The existing Full PBR layout is used literally; no additional binding,
    // uniform, storage buffer, texture, or sampler is introduced.
    limits.max_bind_groups >= 4
        && limits.max_bindings_per_bind_group >= 11
        && limits.max_sampled_textures_per_shader_stage >= 8
        && limits.max_samplers_per_shader_stage >= 7
        && limits.max_uniform_buffers_per_shader_stage >= 3
        && limits.max_storage_buffers_per_shader_stage >= 4
        && limits.max_uniform_buffer_binding_size >= 32
        && limits.max_buffer_size >= 32
}

pub(crate) fn supported_gpu(adapter: &wgpu::Adapter, device: &Device, samples: u32) -> bool {
    let format = TextureFormat::Rgba8Unorm;
    limits_eligible(&device.limits())
        && lighting_yaw::supported_gpu(adapter, device, samples)
        && [
            adapter.get_texture_format_features(format),
            format.guaranteed_format_features(device.features()),
        ]
        .into_iter()
        .all(|f| {
            f.allowed_usages
                .contains(TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST)
                && f.flags.contains(TextureFormatFeatureFlags::FILTERABLE)
        })
}

pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    lighting_yaw::canonical_camera(frame)
        && frame.orthographic_mesh_view_direction().is_some()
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
        && p.outline_width == 0.0
        && frame.clear[3] == 1.0
        && frame.ambient == [0.0; 3]
        && frame.sun.color == [0.0; 3]
        && frame.lights.sun.is_none()
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && matches!(frame.lights.fog, Fog::None)
        && frame.lights.directionals.len() <= 4
        && frame.lights.directionals.iter().all(|light| {
            light.direction.try_normalize().is_some()
                && light
                    .radiance()
                    .into_iter()
                    .all(|v| (0.0..=64.0).contains(&v))
        })
        && frame.lights.points.is_empty()
        && frame.lights.spots.is_empty()
        && frame.lights.rects.is_empty()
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
}

pub(crate) fn check_hdr_budget(
    frame: &Frame,
) -> Result<&tria_render::IblData, GpuIblOcclusionError> {
    use GpuIblOcclusionError as E;
    let source = frame.environment.as_ref().ok_or(E::InvalidSource)?;
    let EnvironmentMap::EquirectangularHdr { width, height, .. } = &source.map else {
        return Err(E::InvalidSource);
    };
    if u64::from(*width) * u64::from(*height) > MAX_HDR_PIXELS {
        return Err(E::SourceRange);
    }
    Ok(source)
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    let det = crate::scene::upper3_det(draw.model);
    draw.mesh.topology() == Topology::TriangleList
        && draw.model.is_affine()
        && det.is_finite()
        && det > 0.0
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Physical | ShadingModel::Unlit
        )
        && m.base_color[3] == 1.0
        && m.base_color[..3].iter().all(|v| (0.0..=1.0).contains(v))
        && m.alpha_cutoff.is_none()
        && !m.blend
        && !m.transparent()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && (m.unlit || m.shading_model == ShadingModel::Unlit || m.ior >= 1.0)
        && m.emissive
            .iter()
            .all(|&v| f64::from(v) * f64::from(m.emissive_strength) <= 64.0)
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && !draw.selected
        && !draw.shadows.cast
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw.mesh.colors().is_none()
}

fn charts_bounded(draw: &Draw) -> bool {
    let m = &draw.material;
    let Some(primary) = clearcoat_factors::primary_uv_max(draw) else {
        return false;
    };
    // Ordinary dummy samples also evaluate their represented coordinates.
    if ![
        m.base_color_uv,
        m.normal_uv,
        m.metallic_roughness_uv,
        m.emissive_uv,
    ]
    .into_iter()
    .all(|t| clearcoat_factors::bounded_transform(t, primary))
    {
        return false;
    }
    let chart = if m
        .occlusion_texture
        .as_ref()
        .is_some_and(|t| t.uses_secondary_uv())
    {
        draw.mesh
            .secondary_sampling_uv()
            .and_then(|uv| clearcoat_factors::uv_max(uv.iter().copied()))
    } else {
        Some(primary)
    };
    chart.is_some_and(|max| clearcoat_factors::bounded_transform(m.occlusion_uv, max))
}

/// Validate every authored draw and unique authored AO source before GPU
/// resource allocation. Empty requests are handled by the public delegate.
pub(crate) fn admit(
    frame: &Frame,
    requests: &[usize],
    device: &Device,
) -> Result<opacity_map::RecordMap<'static>, GpuIblOcclusionError> {
    use GpuIblOcclusionError as E;
    if requests.len() > MAX_REQUESTS {
        return Err(E::ResourceBudget);
    }
    if let Some((index, _)) = frame
        .draws
        .iter()
        .enumerate()
        .find(|(_, d)| !supported_draw(d))
    {
        return Err(E::UnsupportedSurface(index));
    }

    let mut by_draw = HashMap::with_capacity(requests.len());
    for (request, &index) in requests.iter().enumerate() {
        let draw = frame
            .draws
            .get(index)
            .filter(|d| d.layer_mask & frame.layer_mask != 0 && !d.mesh.indices().is_empty())
            .ok_or(E::InvalidDraw(index))?;
        if by_draw
            .insert(draw as *const Draw as usize, request)
            .is_some()
        {
            return Err(E::DuplicateDraw(index));
        }
        if draw.material.unlit
            || !matches!(
                draw.material.shading_model,
                ShadingModel::Standard | ShadingModel::Physical
            )
        {
            return Err(E::UnsupportedSurface(index));
        }
        if draw.material.occlusion_texture.is_none() {
            return Err(E::UnsupportedSource(index));
        }
    }
    // The bounded static profile includes hidden/unbound authored draws as
    // well, not just the selected records. Count each immutable Arc once.
    let mut unique = HashSet::new();
    let mut bytes = 0_u64;
    for (index, draw) in frame.draws.iter().enumerate() {
        if !charts_bounded(draw) {
            return Err(E::InvalidTransform(index));
        }
        if let Some(t) = &draw.material.occlusion_texture {
            if t.color_space() != ColorSpace::Linear
                || t.filter() != TextureFilter::Nearest
                || t.mip_levels() != 1
                || t.compressed_data().is_some()
                || t.cpu_mip_sampling()
                || t.cpu_nearest_mip_sampling()
            {
                return Err(E::UnsupportedSource(index));
            }
            crate::gpu::check_extent(device, t.width(), t.height())?;
            if unique.insert(Arc::as_ptr(t) as usize) {
                bytes = u64::from(t.width())
                    .checked_mul(u64::from(t.height()))
                    .and_then(|n| n.checked_mul(4))
                    .and_then(|n| bytes.checked_add(n))
                    .ok_or(E::ResourceBudget)?;
                if bytes > MAX_SOURCE_BYTES {
                    return Err(E::ResourceBudget);
                }
            }
        }
    }
    Ok(opacity_map::RecordMap::for_ibl_occlusion(
        requests.to_vec(),
        by_draw,
    ))
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let entry = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)";
    let sample = "var tex_ao = textureSample(t_occlusion, s_occlusion, uv_ao);";
    let indirect =
        "        linear = linear + (kd * irr * albedo + spec_ibl + cc_ibl + trans_ibl) * ao;";
    for seam in [entry, sample, indirect] {
        assert_eq!(
            source.matches(seam).count(),
            1,
            "IBL occlusion shader seam changed"
        );
    }
    source = source.replacen(
        entry,
        "fn fs_ibl_occlusion(p: VertexOut, @builtin(front_facing) front_facing: bool)",
        1,
    );
    // Existing material texture, sampler/wrap, AO intensity and selected
    // primary/complementary coordinate. No second texture or private binding.
    source = source.replacen(
        sample,
        "var tex_ao = textureSampleLevel(t_occlusion, s_occlusion, uv_ao, 0.0);",
        1,
    );
    source = source.replacen(indirect,
        "        if (ao == 0.0 || ao == 1.0) {\n            linear = linear + (kd * irr * albedo + spec_ibl + cc_ibl + trans_ibl) * ao;\n        } else {\n            let visibility_d = ibl_multi_bounce(ao, albedo * (1.0 - metallic));\n            let visibility_s = ibl_multi_bounce(ibl_spec_visibility(saturate(dot(n, v)), ao, roughness), f0);\n            linear = linear + (kd * irr * albedo * visibility_d + spec_ibl * visibility_s);\n        }",
        1);
    source.push_str(include_str!("../shaders/ibl_occlusion.wgsl"));
    source
}

/// The selected runs share the original material binding and coalesce only
/// contiguous selected packed records. No frame-local texture bind group.
pub(crate) struct Selection(Vec<(u32, usize)>);

impl Selection {
    pub(crate) fn new(indices: impl Iterator<Item = u32>) -> Self {
        Self(indices.map(|i| (i, 0)).collect())
    }

    pub(crate) fn runs(&self, range: Range<u32>) -> Option<baked_lightmap::DrawRuns> {
        baked_lightmap::runs(&self.0, range)
    }

    pub(crate) fn extra_color_draws(&self, data: &Prepared) -> Result<u32, GpuError> {
        data.batches
            .iter()
            .take_while(|b| !b.transparent)
            .flat_map(|b| b.color_runs())
            .filter_map(|(range, _)| self.runs(range))
            .try_fold(0_u32, |total, runs| {
                let additional = u32::try_from(runs.len() - 1).map_err(|_| {
                    GpuError::InvalidFrame("IBL occlusion color draw count overflow")
                })?;
                total.checked_add(additional).ok_or(GpuError::InvalidFrame(
                    "IBL occlusion color draw count overflow",
                ))
            })
    }
}

/// The ordinary Full pipeline layout, vertex, depth, sample count, texture
/// bindings and render target; only a separate selected fragment entry.
pub(crate) struct Pipeline([wgpu::RenderPipeline; 3]);

impl Pipeline {
    pub(crate) fn new(device: &Device, pipe: &Pipelines) -> Self {
        let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria native IBL occlusion layout"),
            bind_group_layouts: &[
                &pipe.pbr_global_layout,
                &pipe.pbr_draw_layout,
                &pipe.material_layout,
                &pipe.morph_layout,
            ],
            push_constant_ranges: &[],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria native IBL occlusion shader"),
            source: wgpu::ShaderSource::Wgsl(compose().into()),
        });
        let vertex_buffers = [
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
        ];
        let pipelines = [
            OpaqueFaceCull::Ccw,
            OpaqueFaceCull::Cw,
            OpaqueFaceCull::Both,
        ]
        .map(|cull| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("Tria native opaque IBL occlusion"),
                layout: Some(&layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_main"),
                    compilation_options: Default::default(),
                    buffers: &vertex_buffers,
                },
                primitive: wgpu::PrimitiveState {
                    topology: wgpu::PrimitiveTopology::TriangleList,
                    front_face: if cull == OpaqueFaceCull::Cw {
                        wgpu::FrontFace::Cw
                    } else {
                        wgpu::FrontFace::Ccw
                    },
                    cull_mode: (cull != OpaqueFaceCull::Both).then_some(wgpu::Face::Back),
                    ..Default::default()
                },
                depth_stencil: Some(wgpu::DepthStencilState {
                    format: DEPTH_FORMAT,
                    depth_write_enabled: true,
                    depth_compare: wgpu::CompareFunction::Less,
                    stencil: Default::default(),
                    bias: Default::default(),
                }),
                multisample: wgpu::MultisampleState {
                    count: pipe.samples,
                    ..Default::default()
                },
                fragment: Some(wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some("fs_ibl_occlusion"),
                    compilation_options: Default::default(),
                    targets: &[Some(wgpu::ColorTargetState {
                        format: HDR_FORMAT,
                        blend: None,
                        write_mask: wgpu::ColorWrites::ALL,
                    })],
                }),
                multiview: None,
                cache: None,
            })
        });
        Self(pipelines)
    }

    pub(crate) fn pipeline(&self, cull: OpaqueFaceCull) -> &wgpu::RenderPipeline {
        &self.0[match cull {
            OpaqueFaceCull::Ccw => 0,
            OpaqueFaceCull::Cw => 1,
            OpaqueFaceCull::Both => 2,
        }]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r93_ibl_occlusion_private_binding_endpoints_selection() {
        let ordinary = compose_pbr_wgsl(RenderTier::WebGpuFull);
        let source = compose();
        let old_module = naga::front::wgsl::parse_str(&ordinary).unwrap();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let validate = |m| {
            naga::valid::Validator::new(
                naga::valid::ValidationFlags::all(),
                naga::valid::Capabilities::all(),
            )
            .validate(m)
            .unwrap()
        };
        let old_info = validate(&old_module);
        let info = validate(&module);
        let binding_sets = |m: &naga::Module, i: &naga::valid::ModuleInfo, name: &str| {
            let index = m
                .entry_points
                .iter()
                .position(|ep| ep.name == name)
                .unwrap();
            m.global_variables
                .iter()
                .filter_map(|(handle, v)| {
                    let b = v.binding.as_ref()?;
                    (!i.get_entry_point(index)[handle].is_empty()).then_some((b.group, b.binding))
                })
                .collect::<HashSet<_>>()
        };
        assert_eq!(
            binding_sets(&old_module, &old_info, "fs_main"),
            binding_sets(&module, &info, "fs_ibl_occlusion")
        );
        assert_eq!(
            binding_sets(&old_module, &old_info, "vs_main"),
            binding_sets(&module, &info, "vs_main")
        );
        assert_eq!(
            module.global_variables.len(),
            old_module.global_variables.len()
        );
        assert_eq!(
            source
                .matches(
                    "linear = linear + (kd * irr * albedo + spec_ibl + cc_ibl + trans_ibl) * ao;"
                )
                .count(),
            1
        );
        assert!(source.contains("if (ao == 0.0 || ao == 1.0)"));
        assert!(source.contains("ibl_spec_visibility(saturate(dot(n, v)), ao, roughness), f0"));
        assert!(source.contains("ibl_multi_bounce(ao, albedo * (1.0 - metallic))"));
        assert!(source.contains("textureSampleLevel(t_occlusion, s_occlusion, uv_ao, 0.0)"));
        assert!(source.contains(
            "linear = linear + (kd * irr * albedo * visibility_d + spec_ibl * visibility_s);"
        ));
        assert!(source.contains("if (a == 0.0 || a == 1.0)"));
        assert!(limits_eligible(&Limits::default()));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 10,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_samplers_per_shader_stage: 6,
            ..Limits::default()
        }));
        let selected = Selection::new([1, 3, 4].into_iter());
        assert_eq!(
            selected.runs(0..6).unwrap(),
            vec![
                (0..1, None),
                (1..2, Some(0)),
                (2..3, None),
                (3..5, Some(0)),
                (5..6, None),
            ]
        );
        assert_eq!(selected.runs(3..5).unwrap(), vec![(3..5, Some(0))]);
        assert!(selected.runs(5..8).is_none());
    }
}
