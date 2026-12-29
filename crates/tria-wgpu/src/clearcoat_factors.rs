//! Explicit native packed clearcoat RG factors. Only the frame-local chart
//! bindings and a private Full fragment entry differ from ordinary draws.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria_geometry::Topology;
use tria_render::{
    ColorSpace, CpuClearcoatMapUv, CpuOpacityMaskUv, Draw, Fog, Frame, Material, ShadingModel,
    Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use wgpu::{Adapter, Device, TextureFormat, TextureFormatFeatureFlags, TextureUsages};

use crate::{
    GpuError, baked_lightmap, lighting_yaw, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// One decoded linear RGBA8 source multiplying the original authored
/// clearcoat amount (red) and roughness (green) of a native static draw.
#[derive(Clone, Copy, Debug)]
pub struct GpuDrawClearcoatFactors<'a> {
    /// Original ordinal in `Frame::draws`, before grouping or filtering.
    pub draw_index: usize,
    /// Borrowed immutable single-level nearest linear texture Arc.
    pub source: &'a Arc<Texture>,
    /// Explicit primary or complementary chart, independent of the source view.
    pub uv: CpuClearcoatMapUv,
    /// Independent finite bounded UV transform; source wrap modes are retained.
    pub transform: TextureTransform,
}

/// Rejected explicit packed clearcoat route, or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuClearcoatFactorsError {
    /// Nonempty requests require the native Full GPU tier.
    UnsupportedTier,
    /// The negotiated formats, samples, device limits or frame profile are unsupported.
    UnsupportedProfile,
    /// The explicit request, unique source or target pixel budget was exceeded.
    ResourceBudget,
    /// Requested original draw is absent or filtered out of the ordinary color stream.
    InvalidDraw(usize),
    /// The same original draw received more than one binding.
    DuplicateDraw(usize),
    /// Requested complementary sampling chart is absent.
    MissingSecondaryUv(usize),
    /// Source is not an admitted decoded nearest linear single-level texture.
    UnsupportedSource(usize),
    /// An original draw is not an admitted static ordinary triangle surface.
    UnsupportedSurface(usize),
    /// Nonfinite or out-of-bound chart arithmetic.
    InvalidTransform(usize),
    /// Ordinary frame, target, allocation or backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuClearcoatFactorsError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native clearcoat factors require the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native clearcoat factor profile"),
            Self::ResourceBudget => f.write_str("native clearcoat factor resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered clearcoat factor draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate clearcoat factors for draw {i}"),
            Self::MissingSecondaryUv(i) => {
                write!(f, "clearcoat factor draw {i} has no complementary UV")
            }
            Self::UnsupportedSource(i) => {
                write!(f, "unsupported clearcoat factor texture for draw {i}")
            }
            Self::UnsupportedSurface(i) => {
                write!(f, "unsupported clearcoat factor surface for draw {i}")
            }
            Self::InvalidTransform(i) => {
                write!(f, "invalid clearcoat factor transform for draw {i}")
            }
            Self::Gpu(e) => write!(f, "native clearcoat factor rendering: {e}"),
        }
    }
}

impl std::error::Error for GpuClearcoatFactorsError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuClearcoatFactorsError {
    fn from(value: GpuError) -> Self {
        Self::Gpu(value)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_TARGET_PIXELS: u64 = 4 * 1024 * 1024;

pub(crate) fn within_target_budget(width: u32, height: u32) -> bool {
    u64::from(width) * u64::from(height) <= MAX_TARGET_PIXELS
}

pub(crate) fn supported_gpu(adapter: &Adapter, device: &Device) -> bool {
    let format = TextureFormat::Rgba8Unorm;
    baked_lightmap::limits_eligible(&device.limits())
        && [
            adapter.get_texture_format_features(format),
            format.guaranteed_format_features(device.features()),
        ]
        .into_iter()
        .all(|features| {
            features
                .allowed_usages
                .contains(TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST)
                && features
                    .flags
                    .contains(TextureFormatFeatureFlags::FILTERABLE)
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
        && frame.environment.is_none()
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

pub(crate) fn supported_draw(draw: &Draw) -> bool {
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
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && m.emissive == [0.0; 3]
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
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
        && primary_uv_max(draw).is_some_and(|max| ordinary_charts_bounded(m, max))
}

// Reserve headroom against represented interpolation and f32 multiply/add,
// including ordinary dummy-texture samples made without authored textures.
const MAX_CHART: f64 = 32768.0;

pub(crate) fn uv_max(uvs: impl Iterator<Item = [f32; 2]>) -> Option<[f64; 2]> {
    let mut max = [0.0_f64; 2];
    for uv in uvs {
        for (a, b) in max.iter_mut().zip(uv) {
            if !b.is_finite() || f64::from(b).abs() > MAX_CHART {
                return None;
            }
            *a = a.max(f64::from(b).abs());
        }
    }
    Some(max)
}

pub(crate) fn primary_uv_max(draw: &Draw) -> Option<[f64; 2]> {
    uv_max(draw.mesh.vertices().iter().map(|v| v.uv))
}

pub(crate) fn bounded_transform(t: TextureTransform, max: [f64; 2]) -> bool {
    let within = |v: f32| f64::from(v).abs() <= MAX_CHART;
    if !within(t.rotation) || !t.scale.into_iter().chain(t.offset).all(within) {
        return false;
    }
    let scale = t.scale.map(|v| f64::from(v).abs());
    let offset = t.offset.map(|v| f64::from(v).abs());
    max[0] * scale[0] + max[1] * scale[1] + offset[0].max(offset[1]) <= MAX_CHART
}

fn ordinary_charts_bounded(material: &Material, max: [f64; 2]) -> bool {
    // The ordinary Full fragment entry evaluates these five primary-domain
    // transforms and samples the default textures even with no authored maps.
    [
        material.base_color_uv,
        material.normal_uv,
        material.metallic_roughness_uv,
        material.occlusion_uv,
        material.emissive_uv,
    ]
    .into_iter()
    .all(|t| bounded_transform(t, max))
}

fn bounded_uv(request: GpuDrawClearcoatFactors<'_>, draw: &Draw) -> bool {
    // All original primary domains and ordinary transforms have already
    // been admitted. The selected independent chart has its own bound.
    let max = match request.uv {
        CpuClearcoatMapUv::Primary => primary_uv_max(draw),
        CpuClearcoatMapUv::Complementary => draw
            .mesh
            .secondary_sampling_uv()
            .and_then(|uvs| uv_max(uvs.iter().copied())),
    };
    max.is_some_and(|max| bounded_transform(request.transform, max))
}

/// Admit all original authored draws and requests before allocating or
/// writing any renderer resource. Only the existing private record/chart
/// linkage is shared with opacity masks; material coverage is not shared.
pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawClearcoatFactors<'a>],
    device: &Device,
) -> Result<opacity_map::RecordMap<'a>, GpuClearcoatFactorsError> {
    use GpuClearcoatFactorsError as E;
    if requests.len() > MAX_REQUESTS {
        return Err(E::ResourceBudget);
    }
    // Check hidden and unbound original draws too. An unbound ordinary unlit
    // occluder is permitted; only authored Standard/Physical may be bound.
    if let Some((index, _)) = frame
        .draws
        .iter()
        .enumerate()
        .find(|(_, d)| !supported_draw(d))
    {
        return Err(E::UnsupportedSurface(index));
    }
    let mut by_draw = HashMap::with_capacity(requests.len());
    let mut charts = Vec::with_capacity(requests.len());
    let mut sources = HashSet::with_capacity(requests.len());
    let mut bytes = 0_u64;
    for (i, request) in requests.iter().enumerate() {
        let index = request.draw_index;
        let draw = frame
            .draws
            .get(index)
            .filter(|d| d.layer_mask & frame.layer_mask != 0 && !d.mesh.indices().is_empty())
            .ok_or(E::InvalidDraw(index))?;
        if by_draw.insert(draw as *const Draw as usize, i).is_some() {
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
        let texture = request.source;
        if texture.color_space() != ColorSpace::Linear
            || texture.filter() != TextureFilter::Nearest
            || texture.mip_levels() != 1
            || texture.compressed_data().is_some()
            || texture.cpu_mip_sampling()
            || texture.cpu_nearest_mip_sampling()
        {
            return Err(E::UnsupportedSource(index));
        }
        if request.uv == CpuClearcoatMapUv::Complementary
            && draw.mesh.secondary_sampling_uv().is_none()
        {
            return Err(E::MissingSecondaryUv(index));
        }
        if !bounded_uv(*request, draw) {
            return Err(E::InvalidTransform(index));
        }
        crate::gpu::check_extent(device, texture.width(), texture.height())?;
        if sources.insert(Arc::as_ptr(texture) as usize) {
            bytes = u64::from(texture.width())
                .checked_mul(u64::from(texture.height()))
                .and_then(|n| n.checked_mul(4))
                .and_then(|n| bytes.checked_add(n))
                .ok_or(E::ResourceBudget)?;
            if bytes > MAX_SOURCE_BYTES {
                return Err(E::ResourceBudget);
            }
        }
        charts.push(opacity_map::GpuDrawOpacityMask {
            draw_index: index,
            source: texture,
            uv: match request.uv {
                CpuClearcoatMapUv::Primary => CpuOpacityMaskUv::Primary,
                CpuClearcoatMapUv::Complementary => CpuOpacityMaskUv::Complementary,
            },
            transform: request.transform,
        });
    }
    Ok(opacity_map::RecordMap::for_clearcoat(charts, by_draw))
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    // Match the complete unique entry seam, not the same material fetch in
    // the CSM or ordinary unlit fragment functions.
    let seam = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    let mat = fetch_material(p.mat_index);";
    assert_eq!(
        source.matches(seam).count(),
        1,
        "clearcoat factor shader seam changed"
    );
    source = source.replacen(
        seam,
        "fn fs_clearcoat_factors(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    var mat = fetch_material(p.mat_index);\n    let factors = independent_clearcoat_factors(p.uv);\n    mat.clearcoat_ior_trans = vec4<f32>(mat.clearcoat_ior_trans.xy * factors, mat.clearcoat_ior_trans.zw);",
        1,
    );
    source.push_str(include_str!("../shaders/clearcoat_factors.wgsl"));
    source
}

pub(crate) fn pipeline(
    device: &Device,
    pipe: &Pipelines,
    samples: u32,
) -> baked_lightmap::Pipeline {
    baked_lightmap::Pipeline::new_variant(
        device,
        pipe,
        samples,
        compose(),
        "fs_clearcoat_factors",
        [
            "Tria independent clearcoat factor textures",
            "Tria native clearcoat factor pipeline layout",
            "Tria native clearcoat factor shader",
            "Tria opaque independent clearcoat factors",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r89_clearcoat_admission_bounds() {
        let max = uv_max([[0.0, 0.0], [2.0, -4.0]].into_iter()).unwrap();
        let bounded = TextureTransform {
            offset: [0.5, -0.25],
            scale: [-2.0, 0.5],
            rotation: 0.75,
        };
        let positive = Material {
            base_color_uv: bounded,
            normal_uv: bounded,
            metallic_roughness_uv: bounded,
            occlusion_uv: bounded,
            emissive_uv: bounded,
            ..Default::default()
        };
        assert!(ordinary_charts_bounded(&positive, max));
        for slot in 0..5 {
            let mut material = positive.clone();
            let t = match slot {
                0 => &mut material.base_color_uv,
                1 => &mut material.normal_uv,
                2 => &mut material.metallic_roughness_uv,
                3 => &mut material.occlusion_uv,
                _ => &mut material.emissive_uv,
            };
            t.scale[0] = f32::MAX;
            assert!(!ordinary_charts_bounded(&material, max));
        }
        assert!(uv_max([[f32::MAX, 0.0]].into_iter()).is_none());
        assert!(uv_max([[0.0, f32::NAN]].into_iter()).is_none());
        // Each operand is finite and individually bounded, but the total
        // represented chart extent is not. The bound is on the arithmetic.
        assert!(!bounded_transform(
            TextureTransform {
                scale: [MAX_CHART as f32, 1.0],
                ..Default::default()
            },
            max,
        ));
        assert!(bounded_transform(TextureTransform::default(), max));
    }

    #[test]
    fn r89_clearcoat_shader_private_binding_scope() {
        let source = compose();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let info = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        )
        .validate(&module)
        .unwrap();
        let private: Vec<_> = module
            .global_variables
            .iter()
            .filter_map(|(h, v)| {
                let b = v.binding.as_ref()?;
                (b.group == 2 && b.binding >= 10).then_some((h, b.binding))
            })
            .collect();
        let mut ids: Vec<_> = private.iter().map(|(_, id)| *id).collect();
        ids.sort_unstable();
        assert_eq!(ids, [10, 11, 12]);
        assert_eq!(
            module
                .entry_points
                .iter()
                .filter(|e| e.name == "fs_clearcoat_factors")
                .count(),
            1
        );
        for (i, ep) in module.entry_points.iter().enumerate() {
            for &(h, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[h].is_empty(),
                    ep.name == "fs_clearcoat_factors"
                );
            }
        }
        assert!(source.contains("mat.clearcoat_ior_trans.xy * factors"));
        assert!(source.contains("clamp(mat.clearcoat_ior_trans.y, 0.045, 1.0)"));
        assert!(source.contains(
            "textureSampleLevel(t_clearcoat_factors, s_clearcoat_factors, coord, 0.0).rg"
        ));
    }
}
