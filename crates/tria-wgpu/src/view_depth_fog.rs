//! Explicit native positive view-depth fog on bounded static Full draws.
//! All ordinary shader sources, packed material/vertex rows and post paths stay intact.
use std::collections::HashMap;

use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Fog, Frame, ShadingModel, ToneMapMode};
use wgpu::{Adapter, Device, Limits};

use crate::{
    GpuError, baked_lightmap, clearcoat_factors, lighting_yaw, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Standalone selected native fog, replacing the legacy radial fog only for
/// the original draw. Colors are finite linear RGB; the blend is continuous sRGB.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum GpuViewDepthFogProfile {
    /// Smoothstep from no fog at near to full fog at far.
    Smoothstep {
        /// Finite linear RGB in [0, 1].
        color: [f32; 3],
        /// Finite nonnegative positive-view-depth starting distance.
        near: f32,
        /// Finite ending distance, greater than near with represented headroom.
        far: f32,
    },
    /// Exponential-squared positive view-depth fog.
    Exp2 {
        /// Finite linear RGB in [0, 1].
        color: [f32; 3],
        /// Finite density in [0, 16]; either signed zero disables fog.
        density: f32,
    },
}

/// One explicit binding to an original frame draw before filtering and batching.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GpuDrawViewDepthFog {
    /// Original ordinal in Frame::draws.
    pub draw_index: usize,
    /// Fog formula replacing the legacy radial fog for this draw only.
    pub profile: GpuViewDepthFogProfile,
}

/// Rejected explicit native fog or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuViewDepthFogError {
    /// Nonempty requests require the native Full tier.
    UnsupportedTier,
    /// Negotiated target, device, samples or frame profile is unsupported.
    UnsupportedProfile,
    /// Request, geometry occurrence or output-pixel budget exceeded.
    ResourceBudget,
    /// Original draw absent, filtered or empty.
    InvalidDraw(usize),
    /// More than one request targets the same original draw.
    DuplicateDraw(usize),
    /// Fog color outside finite unit linear RGB.
    InvalidColor(usize),
    /// Smoothstep endpoints outside the represented supported range.
    InvalidRange(usize),
    /// Exponential-squared density outside the finite supported range.
    InvalidDensity(usize),
    /// Draw or represented surface outside the bounded static profile.
    UnsupportedSurface(usize),
    /// Original vertex cannot be certified at positive interior view depth.
    InvalidDepth {
        /// Original draw ordinal.
        draw_index: usize,
        /// Original mesh vertex index, including unreferenced vertices.
        vertex_index: usize,
    },
    /// Ordinary frame, target, resource or observed backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuViewDepthFogError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native view-depth fog requires the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native view-depth fog profile"),
            Self::ResourceBudget => f.write_str("native view-depth fog resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered view-depth fog draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate view-depth fog for draw {i}"),
            Self::InvalidColor(i) => write!(f, "invalid view-depth fog color for draw {i}"),
            Self::InvalidRange(i) => write!(f, "invalid view-depth fog range for draw {i}"),
            Self::InvalidDensity(i) => write!(f, "invalid view-depth fog density for draw {i}"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported view-depth fog surface {i}"),
            Self::InvalidDepth {
                draw_index,
                vertex_index,
            } => write!(
                f,
                "invalid view-depth fog depth for draw {draw_index}, vertex {vertex_index}"
            ),
            Self::Gpu(e) => write!(f, "native view-depth fog: {e}"),
        }
    }
}

impl std::error::Error for GpuViewDepthFogError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuViewDepthFogError {
    fn from(e: GpuError) -> Self {
        Self::Gpu(e)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_VERTICES: usize = 1_048_576;
const MAX_INDICES: usize = 3_145_728;
const MAX_COORD: f64 = 65_536.0;
const MAX_WORLD: f64 = 32_768.0;
const MAX_BASIS: f32 = 1024.0;
const F32_MARGIN: f64 = 64.0 * f32::EPSILON as f64;
const ERROR_FLOOR: f64 = 1.0 / (1_u64 << 40) as f64;

fn limits_eligible(l: &Limits) -> bool {
    // Five ordinary material pairs and one private 32-byte uniform.
    l.max_bind_groups >= 4
        && l.max_bindings_per_bind_group >= 11
        && l.max_sampled_textures_per_shader_stage >= 8
        && l.max_samplers_per_shader_stage >= 7
        && l.max_uniform_buffers_per_shader_stage >= 4
        && l.max_storage_buffers_per_shader_stage >= 4
        && l.max_uniform_buffer_binding_size >= 32
        && l.max_buffer_size >= 32
}

pub(crate) fn supported_gpu(adapter: &Adapter, device: &Device, samples: u32) -> bool {
    limits_eligible(&device.limits()) && lighting_yaw::supported_gpu(adapter, device, samples)
}

fn unit_color(rgb: [f32; 3]) -> bool {
    rgb.into_iter().all(|v| (0.0..=1.0).contains(&v))
}

fn valid_range(near: f32, far: f32) -> bool {
    let n = f64::from(near);
    let f = f64::from(far);
    n >= 0.0 && f <= MAX_COORD && f - n > (F32_MARGIN * (n + f)).max(1.0 / 1_048_576.0)
}

fn valid_density(density: f32) -> bool {
    (0.0..=16.0).contains(&density)
}

fn valid_global_fog(fog: Fog) -> bool {
    match fog {
        Fog::None => true,
        Fog::Linear { color, near, far } => unit_color(color) && valid_range(near, far),
        Fog::Exp { color, density } | Fog::Exp2 { color, density } => {
            unit_color(color) && valid_density(density)
        }
    }
}

fn bounded(v: f32) -> bool {
    f64::from(v).abs() <= MAX_WORLD
}

fn bounded_vec(v: Vec3) -> bool {
    [v.x, v.y, v.z].into_iter().all(bounded)
}

fn bounded_matrix(m: Mat4) -> bool {
    m.elements.into_iter().all(bounded)
}

fn bounded_basis(m: Mat4) -> bool {
    bounded_matrix(m)
        && [0, 1, 2, 4, 5, 6, 8, 9, 10]
            .into_iter()
            .all(|i| m.elements[i].abs() <= MAX_BASIS)
}

fn positive_model(m: Mat4) -> bool {
    if !m.is_affine() || !bounded_basis(m) {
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

pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    if !(lighting_yaw::canonical_camera(frame)
        && bounded_matrix(frame.view)
        && bounded_matrix(frame.unjittered_projection_matrix())
        && bounded_matrix(frame.view_projection)
        && bounded_vec(frame.eye)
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
        && frame.lights.directionals.len() <= 4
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
        && valid_global_fog(frame.lights.fog))
    {
        return false;
    }
    // Bound the sum actually illuminating the ordinary direct GGX lobe,
    // rather than just bounding each authored light individually.
    let mut sum = [0.0_f64; 3];
    for light in &frame.lights.directionals {
        if light.direction.try_normalize().is_none() {
            return false;
        }
        for (s, r) in sum.iter_mut().zip(light.radiance()) {
            if !(0.0..=64.0).contains(&r) {
                return false;
            }
            *s += f64::from(r);
        }
    }
    sum.into_iter().all(|v| v <= 64.0)
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && positive_model(draw.model)
        && bounded_basis(draw.normal)
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Unlit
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
        && m.clearcoat == 0.0
        && m.iridescence == 0.0
        && (1.0..=4.0).contains(&m.ior)
        && (m.is_unlit() || (0.25..=1.0).contains(&m.roughness))
        && unit_color(m.specular_color)
        && m.emissive
            .map(|v| v * m.emissive_strength)
            .into_iter()
            .all(|v| (0.0..=64.0).contains(&v))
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
        && draw.mesh.colors().is_none_or(|colors| {
            colors
                .iter()
                .all(|c| c[3] == 1.0 && c[..3].iter().all(|v| (0.0..=1.0).contains(v)))
        })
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
        && draw
            .mesh
            .secondary_sampling_uv()
            .is_none_or(|uv| clearcoat_factors::uv_max(uv.iter().copied()).is_some())
}

// Conservative widened witness of the same column-major represented
// operations as the static vertex shader. Propagate the previous component
// error as well as the scale of each local f32 multiply/add.
fn widened(m: Mat4, v: [f64; 4], e: [f64; 4]) -> ([f64; 4], [f64; 4]) {
    let m = m.elements.map(f64::from);
    let mut out = [0.0; 4];
    let mut err = [0.0; 4];
    for i in 0..4 {
        let mut magnitude = 0.0;
        for j in 0..4 {
            let a = m[4 * j + i];
            let term = a * v[j];
            out[i] += term;
            magnitude += term.abs();
            err[i] += a.abs() * e[j];
        }
        err[i] += F32_MARGIN * (magnitude + err[i]) + ERROR_FLOOR;
    }
    (out, err)
}

fn bounded_witness(v: [f64; 4], e: [f64; 4], bound: f64) -> bool {
    v.into_iter()
        .zip(e)
        .all(|(x, er)| x.is_finite() && er.is_finite() && x.abs() + er <= bound)
}

fn vertex_position(
    frame: &Frame,
    draw: &Draw,
    position: Vec3,
    draw_index: usize,
    vertex_index: usize,
) -> Result<(), GpuViewDepthFogError> {
    use GpuViewDepthFogError as E;
    if !bounded_vec(position) {
        return Err(E::UnsupportedSurface(draw_index));
    }
    let p = [position.x, position.y, position.z, 1.0];
    let (world, world_err) = widened(draw.model, p.map(f64::from), [0.0; 4]);
    let w32 = draw.model.transform_vec4(p);
    if !bounded_witness(world, world_err, MAX_WORLD)
        || !w32.into_iter().all(bounded)
        || w32[3] != 1.0
    {
        return Err(E::UnsupportedSurface(draw_index));
    }
    let (view, view_err) = widened(frame.view, world, world_err);
    let (clip, clip_err) = widened(frame.view_projection, world, world_err);
    let v32 = frame.view.transform_vec4(w32);
    let c32 = frame.view_projection.transform_vec4(w32);
    let depth = -view[2];
    let d32 = -v32[2];
    let invalid = E::InvalidDepth {
        draw_index,
        vertex_index,
    };
    if !bounded_witness(view, view_err, MAX_COORD)
        || !bounded_witness(clip, clip_err, MAX_COORD)
        || !(depth > view_err[2] + 1.0e-6 && depth + view_err[2] <= MAX_COORD)
        || !(clip[3] > clip_err[3] + 1.0e-6
            && clip[2] > clip_err[2]
            && clip[2] + clip_err[2] < clip[3] - clip_err[3])
        || !v32
            .into_iter()
            .chain(c32)
            .all(|v| f64::from(v).abs() <= MAX_COORD)
        || !(d32 > 1.0e-6
            && f64::from(d32) <= MAX_COORD
            && c32[3] > 1.0e-6
            && c32[2] > 0.0
            && c32[2] < c32[3])
    {
        return Err(invalid);
    }
    Ok(())
}

type Axis = ([f64; 3], f64, f64);

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn normal_axis(draw: &Draw, n: Vec3) -> Option<Axis> {
    if !bounded_vec(n) {
        return None;
    }
    let (v, e) = widened(
        draw.normal,
        [f64::from(n.x), f64::from(n.y), f64::from(n.z), 0.0],
        [0.0; 4],
    );
    if !bounded_witness(v, e, MAX_WORLD) || !bounded_vec(draw.normal.transform_vector(n)) {
        return None;
    }
    let value = [v[0], v[1], v[2]];
    let length = dot(value, value).sqrt();
    let error = e[0] + e[1] + e[2];
    (length > error + 4.0e-6 && draw.normal.transform_vector(n).length_squared() > 1.0e-12)
        .then_some((value, length, error))
}

fn common_normal(a: [Axis; 3]) -> bool {
    let mut sum = [0.0; 3];
    for (v, len, _) in a {
        for (s, x) in sum.iter_mut().zip(v) {
            *s += x / len;
        }
    }
    let length = dot(sum, sum).sqrt();
    if !length.is_finite() || length <= 0.0 {
        return false;
    }
    let witness = sum.map(|x| x / length);
    a.into_iter().all(|(v, len, e)| {
        let p = dot(v, witness);
        p > e + 4.0e-6 && p > e + len / 8.0
    })
}

fn validate_geometry(
    frame: &Frame,
    draw: &Draw,
    draw_index: usize,
) -> Result<(), GpuViewDepthFogError> {
    use GpuViewDepthFogError as E;
    let vertices = draw.mesh.vertices();
    let lit = !draw.material.is_unlit();
    for (vertex_index, v) in vertices.iter().enumerate() {
        if !bounded_vec(v.normal)
            || !bounded_vec(draw.normal.transform_vector(v.normal))
            || (lit && normal_axis(draw, v.normal).is_none())
        {
            return Err(E::UnsupportedSurface(draw_index));
        }
        if let Some(tangents) = draw.mesh.tangents() {
            let t = tangents[vertex_index];
            if !t.into_iter().all(bounded)
                || !bounded_vec(draw.model.transform_vector(Vec3::new(t[0], t[1], t[2])))
            {
                return Err(E::UnsupportedSurface(draw_index));
            }
        }
        vertex_position(frame, draw, v.position, draw_index, vertex_index)?;
    }
    if lit {
        for tri in draw.mesh.indices().as_chunks::<3>().0 {
            let [Some(a), Some(b), Some(c)] =
                tri.map(|i| normal_axis(draw, vertices[i as usize].normal))
            else {
                return Err(E::UnsupportedSurface(draw_index));
            };
            // Perspective-correct weights are positive on the covered
            // triangle; the shared positive projection certifies no
            // supported interpolation can cancel into the geometric fallback.
            if !common_normal([a, b, c]) {
                return Err(E::UnsupportedSurface(draw_index));
            }
        }
    }
    Ok(())
}

fn validate_profile(q: GpuDrawViewDepthFog) -> Result<(), GpuViewDepthFogError> {
    use GpuViewDepthFogError as E;
    let i = q.draw_index;
    match q.profile {
        GpuViewDepthFogProfile::Smoothstep { color, near, far } => {
            if !unit_color(color) {
                return Err(E::InvalidColor(i));
            }
            if !valid_range(near, far) {
                return Err(E::InvalidRange(i));
            }
        }
        GpuViewDepthFogProfile::Exp2 { color, density } => {
            if !unit_color(color) {
                return Err(E::InvalidColor(i));
            }
            if !valid_density(density) {
                return Err(E::InvalidDensity(i));
            }
        }
    }
    Ok(())
}

pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawViewDepthFog],
) -> Result<opacity_map::RecordMap<'a>, GpuViewDepthFogError> {
    use GpuViewDepthFogError as E;
    if requests.len() > MAX_REQUESTS {
        return Err(E::ResourceBudget);
    }
    let mut by_draw = HashMap::with_capacity(requests.len());
    for (i, &q) in requests.iter().enumerate() {
        let draw = frame
            .draws
            .get(q.draw_index)
            .filter(|d| {
                d.layer_mask & frame.layer_mask != 0
                    && !d.mesh.indices().is_empty()
                    && !d.material.fully_masked()
            })
            .ok_or(E::InvalidDraw(q.draw_index))?;
        if by_draw.insert(draw as *const Draw as usize, i).is_some() {
            return Err(E::DuplicateDraw(q.draw_index));
        }
        validate_profile(q)?;
    }
    // Every original frame occurrence is counted before the geometry pass;
    // this also bounds the validation of unbound and hidden ordinary draws.
    let mut vertices = 0_usize;
    let mut indices = 0_usize;
    for d in &frame.draws {
        vertices = vertices
            .checked_add(d.mesh.vertices().len())
            .ok_or(E::ResourceBudget)?;
        indices = indices
            .checked_add(d.mesh.indices().len())
            .ok_or(E::ResourceBudget)?;
        if vertices > MAX_VERTICES || indices > MAX_INDICES {
            return Err(E::ResourceBudget);
        }
    }
    for (i, draw) in frame.draws.iter().enumerate() {
        if !supported_draw(draw) {
            return Err(E::UnsupportedSurface(i));
        }
        validate_geometry(frame, draw, i)?;
    }
    Ok(opacity_map::RecordMap::for_view_depth_fog(
        requests.to_vec(),
        by_draw,
    ))
}

pub(crate) fn uniform(q: GpuDrawViewDepthFog) -> [f32; 8] {
    match q.profile {
        GpuViewDepthFogProfile::Smoothstep {
            color: [r, g, b],
            near,
            far,
        } => [r, g, b, 1.0, near, far, 0.0, 0.0],
        GpuViewDepthFogProfile::Exp2 {
            color: [r, g, b],
            density,
        } => [r, g, b, 2.0, 0.0, 0.0, density, 0.0],
    }
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let entry = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)";
    let unlit = "return vec4<f32>(base.rgb, final_alpha);";
    let atmospheric = "linear = apply_fog(linear, cam_dist);";
    for seam in [entry, unlit, atmospheric] {
        assert_eq!(
            source.matches(seam).count(),
            1,
            "view-depth fog shader seam changed"
        );
    }
    source = source.replacen(
        entry,
        "fn fs_view_depth_fog(p: VertexOut, @builtin(front_facing) front_facing: bool)",
        1,
    );
    source = source.replacen(
        unlit,
        "return vec4<f32>(independent_view_depth_fog(base.rgb, p.view_depth), final_alpha);",
        1,
    );
    source = source.replacen(
        atmospheric,
        "linear = independent_view_depth_fog(linear, p.view_depth);",
        1,
    );
    source.push_str(include_str!("../shaders/view_depth_fog.wgsl"));
    source
}

pub(crate) fn pipeline(
    device: &Device,
    pipe: &Pipelines,
    samples: u32,
) -> baked_lightmap::Pipeline {
    baked_lightmap::Pipeline::new_uniform_variant(
        device,
        pipe,
        samples,
        compose(),
        "fs_view_depth_fog",
        [
            "Tria private view-depth fog material",
            "Tria native view-depth fog layout",
            "Tria native view-depth fog shader",
            "Tria opaque view-depth fog",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r96_view_depth_fog_shader_private_binding_scope() {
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
        assert_eq!(private.len(), 1);
        assert_eq!(private[0].1, 10);
        for (i, ep) in module.entry_points.iter().enumerate() {
            assert_eq!(
                !info.get_entry_point(i)[private[0].0].is_empty(),
                ep.name == "fs_view_depth_fog"
            );
        }
        assert_eq!(source.matches("independent_view_depth_fog(").count(), 3);
        assert!(source.contains("out.view_depth = max(-view_pos.z, 0.0);"));
        assert!(source.contains(
            "return vec4<f32>(independent_view_depth_fog(base.rgb, p.view_depth), final_alpha);"
        ));
        assert!(source.contains("linear = independent_view_depth_fog(linear, p.view_depth);"));
    }

    #[test]
    fn r96_view_depth_fog_admission_limits_and_profiles() {
        let needed = Limits {
            max_bind_groups: 4,
            max_bindings_per_bind_group: 11,
            max_sampled_textures_per_shader_stage: 8,
            max_samplers_per_shader_stage: 7,
            max_uniform_buffers_per_shader_stage: 4,
            max_storage_buffers_per_shader_stage: 4,
            max_uniform_buffer_binding_size: 32,
            max_buffer_size: 32,
            ..Limits::downlevel_defaults()
        };
        assert!(limits_eligible(&needed));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 10,
            ..needed.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_uniform_buffer_binding_size: 31,
            ..needed
        }));
        assert!(valid_range(0.0, 3.0));
        assert!(!valid_range(1.0, f32::from_bits(1.0_f32.to_bits() + 1)));
        assert!(!valid_range(0.0, f32::INFINITY));
        assert!(valid_density(-0.0) && valid_density(16.0));
        assert!(!valid_density(f32::NAN) && !valid_density(17.0));
        let q = GpuDrawViewDepthFog {
            draw_index: 3,
            profile: GpuViewDepthFogProfile::Exp2 {
                color: [0.25, 0.5, 0.75],
                density: -0.0,
            },
        };
        assert_eq!(uniform(q)[6].to_bits(), (-0.0_f32).to_bits());
        assert!(validate_profile(q).is_ok());
        assert!(positive_model(Mat4::IDENTITY));
        assert!(!positive_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0))));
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
        assert!(!positive_model(uncertain));
        let n = ([0.0, 0.0, 1.0], 1.0, 1.0e-6);
        let opposite = ([0.0, 0.0, -1.0], 1.0, 1.0e-6);
        assert!(common_normal([n, n, n]));
        assert!(!common_normal([n, opposite, n]));
    }
}
