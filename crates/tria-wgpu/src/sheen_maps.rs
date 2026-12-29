//! Native explicit two-slot fabric sheen maps. The ordinary material
//! rows and ordinary shader source remain unchanged.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria_geometry::Topology;
use tria_render::{
    ColorSpace, CpuSheenMapSlot, CpuSheenMapUv, Draw, Frame, ShadingModel, Texture, TextureFilter,
    TextureTransform,
};
use wgpu::{Adapter, Device, Limits, TextureFormat, TextureFormatFeatureFlags, TextureUsages};

use crate::{
    GpuError, baked_lightmap, clearcoat_factors, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// One independent decoded nearest level-zero sheen source.
/// The source wrap modes are honored; its PBR UV-view metadata is ignored.
#[derive(Clone, Copy, Debug)]
pub struct GpuSheenMap<'a> {
    /// Borrowed immutable texture Arc.
    pub source: &'a Arc<Texture>,
    /// Explicit primary or complementary mesh sampling chart.
    pub uv: CpuSheenMapUv,
    /// Independent bounded transform of the selected chart.
    pub transform: TextureTransform,
}

/// Optional independent fabric sheen roughness and tint for an original draw.
#[derive(Clone, Copy, Debug)]
pub struct GpuDrawSheenMaps<'a> {
    /// Original ordinal in `Frame::draws`, before grouping or filtering.
    pub draw_index: usize,
    /// Multiply authored sheen roughness by linear alpha before the existing floor.
    pub roughness: Option<GpuSheenMap<'a>>,
    /// Multiply authored sheen tint by decoded RGB (linear or sRGB).
    pub color: Option<GpuSheenMap<'a>>,
}

/// Rejected native sheen-map request, or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuSheenMapsError {
    /// Nonempty requests require the native Full tier.
    UnsupportedTier,
    /// Negotiated device, format, samples or frame profile is unsupported.
    UnsupportedProfile,
    /// Request, unique logical source or output pixel budget exceeded.
    ResourceBudget,
    /// Original draw absent or filtered out of the color stream.
    InvalidDraw(usize),
    /// Repeated binding for one original draw.
    DuplicateDraw(usize),
    /// Neither optional map was supplied.
    MissingMaps(usize),
    /// An original draw is outside the supported ordinary static opaque route.
    UnsupportedSurface(usize),
    /// Selected logical slot lacks its complementary sampling chart.
    MissingSecondaryUv(usize, CpuSheenMapSlot),
    /// Slot is not an admitted decoded nearest single-level source.
    UnsupportedSource(usize, CpuSheenMapSlot),
    /// Slot coordinate domain or transform is nonfinite or out of bounds.
    InvalidTransform(usize, CpuSheenMapSlot),
    /// Ordinary frame, target, allocation or backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuSheenMapsError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native sheen maps require the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native sheen map profile"),
            Self::ResourceBudget => f.write_str("native sheen map resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered sheen map draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate sheen maps for draw {i}"),
            Self::MissingMaps(i) => write!(f, "sheen map draw {i} has no maps"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported sheen map surface {i}"),
            Self::MissingSecondaryUv(i, slot) => {
                write!(f, "sheen map draw {i} {slot:?} has no complementary UV")
            }
            Self::UnsupportedSource(i, slot) => {
                write!(f, "unsupported sheen map texture for draw {i} {slot:?}")
            }
            Self::InvalidTransform(i, slot) => {
                write!(f, "invalid sheen map transform for draw {i} {slot:?}")
            }
            Self::Gpu(e) => write!(f, "native sheen maps: {e}"),
        }
    }
}

impl std::error::Error for GpuSheenMapsError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuSheenMapsError {
    fn from(e: GpuError) -> Self {
        Self::Gpu(e)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;

fn limits_eligible(limits: &Limits) -> bool {
    limits.max_bind_groups >= 4
        && limits.max_bindings_per_bind_group >= 15
        && limits.max_sampled_textures_per_shader_stage >= 10
        && limits.max_samplers_per_shader_stage >= 9
        && limits.max_uniform_buffers_per_shader_stage >= 4
        && limits.max_storage_buffers_per_shader_stage >= 4
        && limits.max_uniform_buffer_binding_size >= 64
        && limits.max_buffer_size >= 64
}

pub(crate) fn supported_gpu(adapter: &Adapter, device: &Device) -> bool {
    limits_eligible(&device.limits())
        && [TextureFormat::Rgba8Unorm, TextureFormat::Rgba8UnormSrgb]
            .into_iter()
            .all(|format| {
                [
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
            })
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    let det = crate::scene::upper3_det(draw.model);
    // The old clearcoat and specular profiles deliberately disable sheen.
    // This separate profile admits authored sheen without changing theirs.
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
            // The ordinary shader samples even untextured dummy slots.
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

fn admit_map(
    draw: &Draw,
    index: usize,
    slot: CpuSheenMapSlot,
    map: GpuSheenMap<'_>,
    device: &Device,
    sources: &mut HashSet<usize>,
    bytes: &mut u64,
) -> Result<(), GpuSheenMapsError> {
    use GpuSheenMapsError as E;
    let texture = map.source;
    if (slot == CpuSheenMapSlot::Roughness && texture.color_space() != ColorSpace::Linear)
        || texture.filter() != TextureFilter::Nearest
        || texture.mip_levels() != 1
        || texture.compressed_data().is_some()
        || texture.cpu_mip_sampling()
        || texture.cpu_nearest_mip_sampling()
    {
        return Err(E::UnsupportedSource(index, slot));
    }
    let max = match map.uv {
        CpuSheenMapUv::Primary => clearcoat_factors::primary_uv_max(draw),
        CpuSheenMapUv::Complementary => clearcoat_factors::uv_max(
            draw.mesh
                .secondary_sampling_uv()
                .ok_or(E::MissingSecondaryUv(index, slot))?
                .iter()
                .copied(),
        ),
    };
    if !max.is_some_and(|max| clearcoat_factors::bounded_transform(map.transform, max)) {
        return Err(E::InvalidTransform(index, slot));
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

/// Validate all authored surfaces and both optional slots before any upload.
pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawSheenMaps<'a>],
    device: &Device,
) -> Result<opacity_map::RecordMap<'a>, GpuSheenMapsError> {
    use GpuSheenMapsError as E;
    if requests.len() > MAX_REQUESTS {
        return Err(E::ResourceBudget);
    }
    if let Some((index, _)) = frame
        .draws
        .iter()
        .enumerate()
        .find(|(_, draw)| !supported_draw(draw))
    {
        // Include hidden and unbound authored draws in the exact profile.
        return Err(E::UnsupportedSurface(index));
    }
    let mut by_draw = HashMap::with_capacity(requests.len());
    let mut sources = HashSet::with_capacity(requests.len() * 2);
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
        if request.roughness.is_none() && request.color.is_none() {
            return Err(E::MissingMaps(index));
        }
        if draw.material.unlit
            || !matches!(
                draw.material.shading_model,
                ShadingModel::Standard | ShadingModel::Physical
            )
        {
            return Err(E::UnsupportedSurface(index));
        }
        if let Some(map) = request.roughness {
            admit_map(
                draw,
                index,
                CpuSheenMapSlot::Roughness,
                map,
                device,
                &mut sources,
                &mut bytes,
            )?;
        }
        if let Some(map) = request.color {
            admit_map(
                draw,
                index,
                CpuSheenMapSlot::Color,
                map,
                device,
                &mut sources,
                &mut bytes,
            )?;
        }
    }
    Ok(opacity_map::RecordMap::for_sheen(
        requests.to_vec(),
        by_draw,
    ))
}

fn map_uniform(map: Option<GpuSheenMap<'_>>) -> [f32; 8] {
    let Some(map) = map else {
        return [0.0; 8];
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
        1.0,
        if map.uv == CpuSheenMapUv::Complementary {
            1.0
        } else {
            0.0
        },
    ]
}

pub(crate) fn uniform(request: GpuDrawSheenMaps<'_>) -> [f32; 16] {
    let mut words = [0.0; 16];
    words[..8].copy_from_slice(&map_uniform(request.roughness));
    words[8..].copy_from_slice(&map_uniform(request.color));
    words
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let seam = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    let mat = fetch_material(p.mat_index);";
    assert_eq!(
        source.matches(seam).count(),
        1,
        "sheen map shader seam changed"
    );
    source = source.replacen(
        seam,
        "fn fs_sheen_maps(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {\n    var mat = fetch_material(p.mat_index);\n    let mapped_sheen_tint = mat.sheen_color_rough.xyz * independent_sheen_color(p.uv);\n    mat.sheen_color_rough = vec4<f32>(mapped_sheen_tint, mat.sheen_color_rough.w * independent_sheen_roughness(p.uv));\n    if (!any(mapped_sheen_tint > vec3<f32>(0.0))) {\n        mat.flags = vec4<u32>(mat.flags.x & ~8u, mat.flags.yzw);\n    }",
        1,
    );
    source.push_str(include_str!("../shaders/sheen_maps.wgsl"));
    source
}

pub(crate) fn pipeline(
    device: &Device,
    pipe: &Pipelines,
    samples: u32,
) -> baked_lightmap::Pipeline {
    baked_lightmap::Pipeline::new_dual_variant(
        device,
        pipe,
        samples,
        compose(),
        "fs_sheen_maps",
        [
            "Tria independent sheen textures",
            "Tria native sheen map pipeline layout",
            "Tria native sheen map shader",
            "Tria opaque independent sheen maps",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r94_sheen_shader_private_binding_scope() {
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
        assert_eq!(ids, [10, 11, 12, 13, 14]);
        assert_eq!(
            module
                .entry_points
                .iter()
                .filter(|e| e.name == "fs_sheen_maps")
                .count(),
            1
        );
        for (i, ep) in module.entry_points.iter().enumerate() {
            for &(h, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[h].is_empty(),
                    ep.name == "fs_sheen_maps"
                );
            }
        }
        assert!(
            source
                .contains("textureSampleLevel(t_sheen_roughness, s_sheen_roughness, coord, 0.0).a")
        );
        assert!(
            source.contains("textureSampleLevel(t_sheen_color, s_sheen_color, coord, 0.0).rgb")
        );
        assert!(source.contains("mat.sheen_color_rough.w * independent_sheen_roughness(p.uv)"));
        assert!(source.contains("mat.sheen_color_rough.xyz * independent_sheen_color(p.uv)"));
        assert!(source.contains("mat.flags.x & ~8u"));
        for context in [
            "let sheen_inv_r = 1.0 / clamp(mat.sheen_color_rough.w, 0.04, 1.0);",
            "let inverse_r = 1.0 / clamp(mat.sheen_color_rough.w, 0.04, 1.0);",
        ] {
            assert_eq!(source.matches(context).count(), 1);
        }
        assert_eq!(
            source
                .matches("clamp(mat.sheen_color_rough.w, 0.04, 1.0)")
                .count(),
            2
        );
    }

    #[test]
    fn r94_sheen_admission_limits_and_uv() {
        assert!(limits_eligible(&Limits::default()));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 14,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_samplers_per_shader_stage: 8,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_sampled_textures_per_shader_stage: 9,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_uniform_buffer_binding_size: 63,
            ..Limits::default()
        }));
        let max = clearcoat_factors::uv_max([[0.0, 0.0], [2.0, -4.0]].into_iter()).unwrap();
        let good = TextureTransform {
            offset: [0.5, -0.25],
            scale: [-2.0, 0.5],
            rotation: 0.75,
        };
        assert!(clearcoat_factors::bounded_transform(good, max));
        assert!(!clearcoat_factors::bounded_transform(
            TextureTransform {
                scale: [f32::MAX, 1.0],
                ..good
            },
            max
        ));
        assert!(!clearcoat_factors::bounded_transform(
            TextureTransform {
                rotation: f32::NAN,
                ..good
            },
            max
        ));
        assert!(clearcoat_factors::uv_max([[f32::MAX, 0.0]].into_iter()).is_none());
        assert_eq!(
            uniform(GpuDrawSheenMaps {
                draw_index: 0,
                roughness: None,
                color: None
            }),
            [0.0; 16]
        );
        let source = Arc::new(
            Texture::new(1, 1, vec![0, 64, 128, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        );
        let map = GpuSheenMap {
            source: &source,
            uv: CpuSheenMapUv::Complementary,
            transform: good,
        };
        let words = uniform(GpuDrawSheenMaps {
            draw_index: 9,
            roughness: Some(map),
            color: None,
        });
        assert_eq!(&words[..8], &map_uniform(Some(map)));
        assert_eq!(&words[8..], &[0.0; 8]);
        assert_eq!(&words[6..8], &[1.0, 1.0]);
    }
}
