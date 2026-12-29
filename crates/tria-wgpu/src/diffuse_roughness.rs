//! Native explicit direct diffuse roughness; independent of ordinary GGX,
//! material packing and portable shader source.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria_render::{
    ColorSpace, CpuDiffuseRoughnessMapUv, Draw, Frame, ShadingModel, Texture, TextureFilter,
    TextureTransform,
};
use wgpu::Device;

use crate::{
    GpuError, baked_lightmap, clearcoat_factors, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Borrowed linear nearest level-zero red multiplier for direct diffuse roughness.
#[derive(Clone, Copy, Debug)]
pub struct GpuDiffuseRoughnessMap<'a> {
    /// Immutable decoded texture Arc. G, B and A do not affect this factor.
    pub source: &'a Arc<Texture>,
    /// Explicit original primary or complementary mesh sampling chart.
    pub uv: CpuDiffuseRoughnessMapUv,
    /// Independent bounded transform; source wrap modes are honored.
    pub transform: TextureTransform,
}

/// Explicit independent diffuse roughness for an original authored draw.
#[derive(Clone, Copy, Debug)]
pub struct GpuDrawDiffuseRoughness<'a> {
    /// Original ordinal before filtering or grouping.
    pub draw_index: usize,
    /// Represented scalar in [0, 1], independent of GGX roughness.
    pub roughness: f32,
    /// Optional linear red multiplier. An absent map is exactly neutral.
    pub map: Option<GpuDiffuseRoughnessMap<'a>>,
}

/// Rejected explicit native direct diffuse roughness, or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuDiffuseRoughnessError {
    /// Nonempty requests require the native Full tier.
    UnsupportedTier,
    /// Negotiated formats, samples, device limits or frame profile unsupported.
    UnsupportedProfile,
    /// Request, unique source or target pixel budget exceeded.
    ResourceBudget,
    /// Requested original draw is absent or filtered out of the color stream.
    InvalidDraw(usize),
    /// More than one request for the same original draw.
    DuplicateDraw(usize),
    /// The represented diffuse scalar is nonfinite or outside [0, 1].
    InvalidRoughness(usize),
    /// Authored draw is outside the supported static opaque profile.
    UnsupportedSurface(usize),
    /// Requested complementary sampling chart is absent.
    MissingSecondaryUv(usize),
    /// Source is not a decoded linear nearest single-level texture.
    UnsupportedSource(usize),
    /// Nonfinite or out-of-domain map transform or selected chart.
    InvalidTransform(usize),
    /// Ordinary frame, target, allocation or backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuDiffuseRoughnessError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native diffuse roughness requires the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native diffuse roughness profile"),
            Self::ResourceBudget => {
                f.write_str("native diffuse roughness resource budget exceeded")
            }
            Self::InvalidDraw(i) => write!(f, "absent or filtered diffuse roughness draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate diffuse roughness for draw {i}"),
            Self::InvalidRoughness(i) => write!(f, "invalid diffuse roughness for draw {i}"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported diffuse roughness surface {i}"),
            Self::MissingSecondaryUv(i) => {
                write!(f, "diffuse roughness draw {i} has no complementary UV")
            }
            Self::UnsupportedSource(i) => {
                write!(f, "unsupported diffuse roughness texture for draw {i}")
            }
            Self::InvalidTransform(i) => {
                write!(f, "invalid diffuse roughness transform for draw {i}")
            }
            Self::Gpu(e) => write!(f, "native diffuse roughness: {e}"),
        }
    }
}

impl std::error::Error for GpuDiffuseRoughnessError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuDiffuseRoughnessError {
    fn from(e: GpuError) -> Self {
        Self::Gpu(e)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;

fn valid_roughness(r: f32) -> bool {
    (0.0..=1.0).contains(&r)
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    clearcoat_factors::supported_draw(draw)
        && m.clearcoat == 0.0
        && (m.unlit || m.shading_model == ShadingModel::Unlit || m.ior >= 1.0)
}

fn admit_map(
    draw: &Draw,
    index: usize,
    map: GpuDiffuseRoughnessMap<'_>,
    device: &Device,
    sources: &mut HashSet<usize>,
    bytes: &mut u64,
) -> Result<(), GpuDiffuseRoughnessError> {
    use GpuDiffuseRoughnessError as E;
    let texture = map.source;
    if texture.color_space() != ColorSpace::Linear
        || texture.filter() != TextureFilter::Nearest
        || texture.mip_levels() != 1
        || texture.compressed_data().is_some()
        || texture.cpu_mip_sampling()
        || texture.cpu_nearest_mip_sampling()
    {
        return Err(E::UnsupportedSource(index));
    }
    let max = match map.uv {
        CpuDiffuseRoughnessMapUv::Primary => clearcoat_factors::primary_uv_max(draw),
        CpuDiffuseRoughnessMapUv::Complementary => clearcoat_factors::uv_max(
            draw.mesh
                .secondary_sampling_uv()
                .ok_or(E::MissingSecondaryUv(index))?
                .iter()
                .copied(),
        ),
    };
    if !max.is_some_and(|max| clearcoat_factors::bounded_transform(map.transform, max)) {
        return Err(E::InvalidTransform(index));
    }
    crate::gpu::check_extent(device, texture.width(), texture.height())?;
    if sources.insert(Arc::as_ptr(texture) as usize) {
        *bytes = u64::from(texture.width())
            .checked_mul(u64::from(texture.height()))
            .and_then(|n| n.checked_mul(4))
            .and_then(|n| bytes.checked_add(n))
            .ok_or(E::ResourceBudget)?;
        if *bytes > MAX_SOURCE_BYTES {
            return Err(E::ResourceBudget);
        }
    }
    Ok(())
}

/// Validate all authored surfaces and every request before GPU allocation or
/// upload. Never bypass a supplied map because the scalar is zero.
pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawDiffuseRoughness<'a>],
    device: &Device,
) -> Result<opacity_map::RecordMap<'a>, GpuDiffuseRoughnessError> {
    use GpuDiffuseRoughnessError as E;
    if requests.len() > MAX_REQUESTS {
        return Err(E::ResourceBudget);
    }
    // Include unbound and hidden authored draws. Unbound Standard and unlit
    // draws remain ordinary; only selected Physical draws use the new lobe.
    if let Some((index, _)) = frame
        .draws
        .iter()
        .enumerate()
        .find(|(_, draw)| !supported_draw(draw))
    {
        return Err(E::UnsupportedSurface(index));
    }
    let mut by_draw = HashMap::with_capacity(requests.len());
    let mut sources = HashSet::with_capacity(requests.len());
    let mut bytes = 0;
    for (request_index, request) in requests.iter().enumerate() {
        let index = request.draw_index;
        let draw = frame
            .draws
            .get(index)
            .filter(|d| d.layer_mask & frame.layer_mask != 0 && !d.mesh.indices().is_empty())
            .ok_or(E::InvalidDraw(index))?;
        if by_draw
            .insert(draw as *const Draw as usize, request_index)
            .is_some()
        {
            return Err(E::DuplicateDraw(index));
        }
        if !valid_roughness(request.roughness) {
            return Err(E::InvalidRoughness(index));
        }
        if draw.material.unlit || draw.material.shading_model != ShadingModel::Physical {
            return Err(E::UnsupportedSurface(index));
        }
        if let Some(map) = request.map {
            admit_map(draw, index, map, device, &mut sources, &mut bytes)?;
        }
    }
    Ok(opacity_map::RecordMap::for_diffuse_roughness(
        requests.to_vec(),
        by_draw,
    ))
}

/// 32-byte immutable chart payload. Mode 0 is scalar only, 1 or 2 selects
/// the original primary or complementary chart. Both signed zeros survive.
pub(crate) fn uniform(request: GpuDrawDiffuseRoughness<'_>) -> [f32; 8] {
    let Some(map) = request.map else {
        return [0.0, 0.0, 1.0, 1.0, 0.0, 1.0, request.roughness, 0.0];
    };
    let t = map.transform;
    let (sin, cos) = t.rotation.sin_cos();
    [
        t.offset[0],
        t.offset[1],
        t.scale[0],
        t.scale[1],
        sin,
        cos,
        request.roughness,
        if map.uv == CpuDiffuseRoughnessMapUv::Complementary {
            2.0
        } else {
            1.0
        },
    ]
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let entry = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    let mat = fetch_material(p.mat_index);";
    let diffuse = "    let use_eon = (mat.flags.x & 2u) != 0u;\n    var diff: vec3<f32>;\n    if (use_eon) {\n        diff = eon_diffuse(albedo, roughness, n, l, v) * (1.0 - metallic) * (1.0 - transmission);\n    } else {\n        diff = (vec3<f32>(1.0) - f) * (1.0 - metallic) * (1.0 - transmission) * albedo / PI;\n    }";
    assert_eq!(
        source.matches(entry).count(),
        1,
        "diffuse roughness entry seam changed"
    );
    assert_eq!(
        source.matches(diffuse).count(),
        1,
        "direct diffuse lobe seam changed"
    );
    source = source.replacen(
        entry,
        "fn fs_diffuse_roughness(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    let mat = fetch_material(p.mat_index);\n    independent_diffuse_value = independent_diffuse_roughness(p.uv);",
        1,
    );
    // Private selected lobe uses original per-light F. Existing GGX and
    // all other shader code, including ordinary source, remain separate.
    source = source.replacen(
        diffuse,
        "    let diff = independent_direct_eon(albedo, independent_diffuse_value, n, l, v) * (1.0 - metallic) * (1.0 - transmission) * (vec3<f32>(1.0) - f);",
        1,
    );
    source.push_str(include_str!("../shaders/diffuse_roughness.wgsl"));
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
        "fs_diffuse_roughness",
        [
            "Tria independent diffuse roughness texture",
            "Tria native diffuse roughness pipeline layout",
            "Tria native diffuse roughness shader",
            "Tria opaque independent diffuse roughness",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use wgpu::Limits;

    #[test]
    fn r92_diffuse_roughness_private_binding_scalar_limits() {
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
                .filter(|ep| ep.name == "fs_diffuse_roughness")
                .count(),
            1
        );
        for (i, ep) in module.entry_points.iter().enumerate() {
            for &(h, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[h].is_empty(),
                    ep.name == "fs_diffuse_roughness"
                );
            }
        }
        assert!(source.contains(
            "textureSampleLevel(t_diffuse_roughness, s_diffuse_roughness, coord, 0.0).r"
        ));
        assert!(source.contains("let a2 = roughness * roughness * roughness * roughness;"));
        assert!(source.contains("independent_direct_eon(albedo, independent_diffuse_value"));
        assert!(baked_lightmap::limits_eligible(&Limits::default()));
        assert!(!baked_lightmap::limits_eligible(&Limits {
            max_bindings_per_bind_group: 12,
            ..Limits::default()
        }));
        assert!(!baked_lightmap::limits_eligible(&Limits {
            max_sampled_textures_per_shader_stage: 8,
            ..Limits::default()
        }));
        assert!(!baked_lightmap::limits_eligible(&Limits {
            max_uniform_buffer_binding_size: 31,
            ..Limits::default()
        }));
        for r in [0.0, -0.0, f32::from_bits(1), 2.0e-7, 1.0] {
            assert!(valid_roughness(r));
            let u = uniform(GpuDrawDiffuseRoughness {
                draw_index: 0,
                roughness: r,
                map: None,
            });
            assert_eq!(u[6].to_bits(), r.to_bits());
            assert_eq!(u[7], 0.0);
        }
        for r in [-0.125, f32::NAN, f32::INFINITY, 1.125] {
            assert!(!valid_roughness(r));
        }
    }
}
