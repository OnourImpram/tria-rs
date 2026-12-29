//! Native explicit linear RG/B anisotropy maps on admitted static Full draws.
//! Ordinary material rows, tangent fallback and direct BRDF remain unchanged.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria_geometry::Topology;
use tria_math::Mat4;
use tria_render::{
    ColorSpace, CpuAnisotropyMapUv, CpuOpacityMaskUv, Draw, Frame, ShadingModel, Texture,
    TextureFilter, TextureTransform,
};
use wgpu::Device;

use crate::{
    GpuError, baked_lightmap, clearcoat_factors, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Borrowed decoded linear nearest level-zero anisotropy data for an original draw.
#[derive(Clone, Copy, Debug)]
pub struct GpuDrawAnisotropyMap<'a> {
    /// Original ordinal before visibility filtering and grouping.
    pub draw_index: usize,
    /// Immutable source Arc; RG direction, B strength, A ignored.
    pub source: &'a Arc<Texture>,
    /// Explicit primary or complementary chart, independent of source view metadata.
    pub uv: CpuAnisotropyMapUv,
    /// Independent bounded transform with the source wrap modes.
    pub transform: TextureTransform,
}

/// Rejected explicit native anisotropy map, or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuAnisotropyMapsError {
    /// Nonempty requests require the native Full tier.
    UnsupportedTier,
    /// Negotiated device, format, samples or frame profile is unsupported.
    UnsupportedProfile,
    /// Request, unique source or target pixel budget exceeded.
    ResourceBudget,
    /// Original draw absent or filtered out of the ordinary color stream.
    InvalidDraw(usize),
    /// More than one request for the same original draw.
    DuplicateDraw(usize),
    /// Draw or represented model is outside the admitted static profile.
    UnsupportedSurface(usize),
    /// Missing, uncertain, mixed-handed or degenerate authored tangent basis.
    InvalidTangentBasis(usize),
    /// Selected complementary sampling chart is absent.
    MissingSecondaryUv(usize),
    /// Source is not a decoded linear nearest single-level texture.
    UnsupportedSource(usize),
    /// Nonfinite or out-of-domain chart transform or coordinates.
    InvalidTransform(usize),
    /// Ordinary frame, target, allocation or backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuAnisotropyMapsError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native anisotropy maps require the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native anisotropy map profile"),
            Self::ResourceBudget => f.write_str("native anisotropy map resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered anisotropy map draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate anisotropy map for draw {i}"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported anisotropy map surface {i}"),
            Self::InvalidTangentBasis(i) => {
                write!(f, "invalid authored anisotropy basis for draw {i}")
            }
            Self::MissingSecondaryUv(i) => {
                write!(f, "anisotropy map draw {i} has no complementary UV")
            }
            Self::UnsupportedSource(i) => write!(f, "unsupported anisotropy texture for draw {i}"),
            Self::InvalidTransform(i) => write!(f, "invalid anisotropy map transform for draw {i}"),
            Self::Gpu(e) => write!(f, "native anisotropy maps: {e}"),
        }
    }
}

impl std::error::Error for GpuAnisotropyMapsError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuAnisotropyMapsError {
    fn from(value: GpuError) -> Self {
        Self::Gpu(value)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_BASIS_COMPONENT: f32 = 1024.0;
const MAX_AUTHORED_TURN: f32 = 4096.0;
const F32_MARGIN: f64 = 64.0 * f32::EPSILON as f64;
const ERROR_FLOOR: f64 = 1.0 / (1_u64 << 40) as f64;

fn upper_bounded(m: Mat4) -> bool {
    [0, 1, 2, 4, 5, 6, 8, 9, 10]
        .into_iter()
        .all(|i| m.elements[i].abs() <= MAX_BASIS_COMPONENT)
}

// Positive widened determinant alone cannot certify the shader's represented
// determinant sign. Bound the relative uncertainty of the six signed triples
// and also require the existing f32 witness to have the same positive sign.
fn positive_model(m: Mat4) -> bool {
    if !m.is_affine() || !upper_bounded(m) {
        return false;
    }
    let legacy = crate::scene::upper3_det(m);
    if !legacy.is_finite() || legacy <= 0.0 {
        return false;
    }
    let e = m.elements.map(f64::from);
    let terms = [
        e[0] * e[5] * e[10],
        e[4] * e[9] * e[2],
        e[8] * e[1] * e[6],
        -e[8] * e[5] * e[2],
        -e[4] * e[1] * e[10],
        -e[0] * e[9] * e[6],
    ];
    let d: f64 = terms.iter().sum();
    let a: f64 = terms.iter().map(|x| x.abs()).sum();
    d > F32_MARGIN * a + 1.0 / (1_u64 << 30) as f64
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && positive_model(draw.model)
        && upper_bounded(draw.normal)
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
        && m.anisotropy_rotation.abs() <= MAX_AUTHORED_TURN
        && m.sheen_color == [0.0; 3]
        && m.clearcoat == 0.0
        && m.iridescence == 0.0
        && m.emissive == [0.0; 3]
        && (m.unlit || m.shading_model == ShadingModel::Unlit || m.ior >= 1.0)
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
        && clearcoat_factors::primary_uv_max(draw).is_some_and(|max| {
            [
                m.base_color_uv,
                m.normal_uv,
                m.metallic_roughness_uv,
                m.occlusion_uv,
                m.emissive_uv,
            ]
            .into_iter()
            .all(|t| clearcoat_factors::bounded_transform(t, max))
        })
}

type V3 = [f64; 3];

#[derive(Clone, Copy)]
struct RepresentedAxis {
    value: V3,
    length: f64,
    error: f64,
}

fn dot(a: V3, b: V3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross(a: V3, b: V3) -> V3 {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn unit(a: V3) -> Option<V3> {
    let length = dot(a, a).sqrt();
    (length.is_finite() && length > 0.0).then(|| a.map(|x| x / length))
}

// The same upper 3x3 column-major products as the static vertex shader,
// evaluated wider with the absolute scale retained. Track a conservative
// envelope for represented f32 arithmetic rather than just normalized axes.
fn world_axis(matrix: Mat4, a: [f32; 3]) -> Option<RepresentedAxis> {
    if !upper_bounded(matrix) || !a.into_iter().all(|x| x.abs() <= MAX_BASIS_COMPONENT) {
        return None;
    }
    let a = a.map(f64::from);
    let m = matrix.elements.map(f64::from);
    let mut value = [0.0; 3];
    let mut magnitude = 0.0;
    for (i, out) in value.iter_mut().enumerate() {
        let terms = [m[i] * a[0], m[i + 4] * a[1], m[i + 8] * a[2]];
        *out = terms.iter().sum();
        magnitude += terms.iter().map(|x| x.abs()).sum::<f64>();
    }
    let length = dot(value, value).sqrt();
    let error = F32_MARGIN * magnitude + ERROR_FLOOR;
    (length.is_finite() && length > error).then_some(RepresentedAxis {
        value,
        length,
        error,
    })
}

fn common_axis(axes: &[RepresentedAxis; 3], minimum: f64) -> bool {
    let mut sum = [0.0; 3];
    for a in axes {
        for (s, v) in sum.iter_mut().zip(a.value) {
            *s += v / a.length;
        }
    }
    let Some(witness) = unit(sum) else {
        return false;
    };
    axes.iter().all(|a| {
        let projection = dot(a.value, witness);
        projection > minimum + a.error && projection > a.length / 8.0 + a.error
    })
}

// Each by-vertex normal and tangent may interpolate with positive weights.
// Requiring all nine cross products to have angular separation and a common
// positive binormal projection rejects cancellation even between different
// vertices. The f64 witness and conservative error bounds are deliberately
// narrower than accepting a geometrically nonzero but numerically uncertain
// basis. The private fragment still checks its represented result.
fn well_conditioned_triangle(normal: [RepresentedAxis; 3], tangent: [RepresentedAxis; 3]) -> bool {
    if !common_axis(&normal, 4.0e-6) || !common_axis(&tangent, 0.75) {
        return false;
    }
    let mut pairs = [([0.0; 3], 0.0, 0.0); 9];
    let mut witness_sum = [0.0; 3];
    for (pair, (n, t)) in pairs.iter_mut().zip(
        normal
            .iter()
            .flat_map(|n| tangent.iter().map(move |t| (n, t))),
    ) {
        let c = cross(n.value, t.value);
        let length = dot(c, c).sqrt();
        let scale = n.length * t.length;
        let error = n.error * t.length
            + t.error * n.length
            + n.error * t.error
            + F32_MARGIN * scale
            + ERROR_FLOOR;
        if !length.is_finite() || length <= scale / 64.0 + error {
            return false;
        }
        for (s, v) in witness_sum.iter_mut().zip(c) {
            *s += v / length;
        }
        *pair = (c, length, error);
    }
    let Some(witness) = unit(witness_sum) else {
        return false;
    };
    pairs
        .iter()
        .all(|(c, length, error)| dot(*c, witness) > *length / 64.0 + *error)
}

fn supports_selected_basis(draw: &Draw) -> bool {
    let Some(tangents) = draw.mesh.tangents() else {
        return false;
    };
    let vertices = draw.mesh.vertices();
    let (triangles, remainder) = draw.mesh.indices().as_chunks::<3>();
    if triangles.is_empty() || !remainder.is_empty() {
        return false;
    }
    triangles.iter().all(|tri| {
        let indices = (*tri).map(|i| i as usize);
        let [i, j, k] = indices;
        let hand = tangents[i][3];
        if (hand != 1.0 && hand != -1.0) || tangents[j][3] != hand || tangents[k][3] != hand {
            return false;
        }
        let axes_n = indices.map(|index| {
            let n = vertices[index].normal;
            world_axis(draw.normal, [n.x, n.y, n.z])
        });
        let axes_t = indices.map(|index| {
            let [x, y, z, _] = tangents[index];
            world_axis(draw.model, [x, y, z])
        });
        match (axes_n, axes_t) {
            ([Some(n0), Some(n1), Some(n2)], [Some(t0), Some(t1), Some(t2)]) => {
                well_conditioned_triangle([n0, n1, n2], [t0, t1, t2])
            }
            _ => false,
        }
    })
}

/// Complete portable preflight before any renderer resource allocation.
/// Explicit zero strength still validates the proposed chart and basis.
pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawAnisotropyMap<'a>],
    device: &Device,
) -> Result<opacity_map::RecordMap<'a>, GpuAnisotropyMapsError> {
    use GpuAnisotropyMapsError as E;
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
        let max = match request.uv {
            CpuAnisotropyMapUv::Primary => clearcoat_factors::primary_uv_max(draw),
            CpuAnisotropyMapUv::Complementary => clearcoat_factors::uv_max(
                draw.mesh
                    .secondary_sampling_uv()
                    .ok_or(E::MissingSecondaryUv(index))?
                    .iter()
                    .copied(),
            ),
        };
        if !max.is_some_and(|max| clearcoat_factors::bounded_transform(request.transform, max)) {
            return Err(E::InvalidTransform(index));
        }
        if !supports_selected_basis(draw) {
            return Err(E::InvalidTangentBasis(index));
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
                CpuAnisotropyMapUv::Primary => CpuOpacityMaskUv::Primary,
                CpuAnisotropyMapUv::Complementary => CpuOpacityMaskUv::Complementary,
            },
            transform: request.transform,
        });
    }
    Ok(opacity_map::RecordMap::for_anisotropy(charts, by_draw))
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let entry = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    let mat = fetch_material(p.mat_index);";
    let stretch = r#"    let stretch = mat.anisotropy.x;
    if (stretch > 0.0) {
        let axes = surface_tangents(n, p.world_tangent, p.static_source_tangent, dp1, dp2, duv1, duv2, false);
        let turn = mat.anisotropy.yz;
        aniso_along = safe_unit(safe_unit(axes[0]) * turn.x + safe_unit(axes[1]) * turn.y);
        aniso_across = cross(n, aniso_along);
        let alpha = roughness * roughness;
        aniso_alpha = vec2<f32>(mix(alpha, 1.0, stretch * stretch), alpha);
        let bent = cross(cross(aniso_across, v), aniso_across);
        mirror_n = safe_unit(mix(bent, n, pow(1.0 - stretch * (1.0 - roughness), 4.0)));
    }"#;
    assert_eq!(
        source.matches(entry).count(),
        1,
        "anisotropy map entry seam"
    );
    assert_eq!(
        source.matches(stretch).count(),
        1,
        "anisotropy map lobe seam"
    );
    source = source.replacen(
        entry,
        "fn fs_anisotropy_maps(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    let mat = fetch_material(p.mat_index);",
        1,
    );
    source = source.replacen(
        stretch,
        "    mirror_n = independent_anisotropy_setup(p.uv, p.world_normal, p.world_tangent, mat.anisotropy.xyz, n, v, roughness);",
        1,
    );
    source.push_str(include_str!("../shaders/anisotropy_maps.wgsl"));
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
        "fs_anisotropy_maps",
        [
            "Tria independent anisotropy map texture",
            "Tria native anisotropy map layout",
            "Tria native anisotropy map shader",
            "Tria opaque independent anisotropy map",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use wgpu::Limits;

    #[test]
    fn r95_anisotropy_shader_private_binding_scope() {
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
                .filter(|ep| ep.name == "fs_anisotropy_maps")
                .count(),
            1
        );
        for (i, ep) in module.entry_points.iter().enumerate() {
            for &(h, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[h].is_empty(),
                    ep.name == "fs_anisotropy_maps"
                );
            }
        }
        assert!(source.contains("2.0 * round(texel.rg * 255.0)"));
        assert!(source.contains("let stretch = authored.x * texel.b;"));
        assert!(source.contains("aniso_alpha = vec2<f32>(0.0);"));
        assert!(source.contains("mix(alpha, 1.0, stretch * stretch)"));
        assert!(source.contains("f * anisotropic_lobe(nl, nv, nh, l, v, h)"));
    }

    #[test]
    fn r95_anisotropy_admission_basis_and_limits() {
        let axis = |n| world_axis(Mat4::IDENTITY, n).unwrap();
        let n = [
            axis([0.0, 0.0, 1.0]),
            axis([0.0, 0.0, 2.0]),
            axis([0.0, 0.0, 1.25]),
        ];
        let t = [
            axis([1.0, 0.0, 0.0]),
            axis([1.25, 0.0, 0.0]),
            axis([1.5, 0.0, 0.0]),
        ];
        assert!(well_conditioned_triangle(n, t));
        assert!(!well_conditioned_triangle(
            [axis([0.0, 0.0, 1.0 / 16_777_216.0]), n[1], n[2]],
            t,
        ));
        assert!(!well_conditioned_triangle(
            n,
            [axis([0.25, 0.0, 0.0]), t[1], t[2]]
        ));
        assert!(!well_conditioned_triangle(
            n,
            [axis([0.0, 0.0, 1.0]), t[1], t[2]]
        ));
        assert!(!well_conditioned_triangle(
            n,
            [axis([-1.0, 0.0, 0.0]), t[1], t[2]]
        ));
        assert!(!well_conditioned_triangle(
            [axis([0.0, 0.0, -1.0]), n[1], n[2]],
            t
        ));
        assert!(positive_model(Mat4::IDENTITY));
        let positive = Mat4::from_cols([
            0.0, 2.0, 0.0, 0.0, -0.5, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
        ]);
        assert!(positive_model(positive));
        let uncertain = Mat4::from_cols([
            1.0,
            1.0,
            0.0,
            0.0,
            1.0,
            1.0 + 1.0 / 1_048_576.0,
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
        ]);
        assert!(crate::scene::upper3_det(uncertain) > 0.0);
        assert!(!positive_model(uncertain));
        assert!(world_axis(Mat4::IDENTITY, [0.0; 3]).is_none());
        assert!(world_axis(Mat4::IDENTITY, [f32::MAX, 0.0, 0.0]).is_none());
        let max = clearcoat_factors::uv_max([[0.5, 0.5], [-2.0, 1.0]].into_iter()).unwrap();
        assert!(clearcoat_factors::bounded_transform(
            TextureTransform::default(),
            max
        ));
        assert!(!clearcoat_factors::bounded_transform(
            TextureTransform {
                scale: [f32::MAX, 1.0],
                ..Default::default()
            },
            max,
        ));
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
    }
}
