//! v0.5/v1.0 GPU uniform/storage structures and live WGSL sources for 4-Cascade CSM,
//! 3D Gaussian Splatting, Unified Clustered Physical PBR, and Line/Point/Custom primitives.

use bytemuck::{Pod, Zeroable};

/// 4-cascade depth-only CSM WGSL source (with GPU morphs, skinning, and alpha cutout).
pub const CSM_SHADOW_V5_WGSL: &str = include_str!("../shaders/csm_shadow_v5.wgsl");

/// 3D Gaussian Splatting EWA instanced quad WGSL source.
pub const GAUSSIAN_SPLAT_V5_WGSL: &str = include_str!("../shaders/gaussian_splat_v5.wgsl");

/// Unified Clustered Forward+ Physical PBR + EON + Clearcoat + Sheen + Iridescence + IBL WGSL source.
pub const CLUSTERED_PBR_V5_WGSL: &str = concat!(
    include_str!("../shaders/clustered_pbr_v5.wgsl"),
    include_str!("../shaders/local_lights_v5.wgsl")
);

/// Shadow views of point and spot lights in one frame: 4 spots and 2 points with 6 faces.
pub const LOCAL_SHADOW_VIEWS: usize = 16;

/// LineList, PointList, DebugLineBatch, and built-in Custom Shader vertex stage WGSL source.
pub const PRIMITIVES_V5_WGSL: &str = include_str!("../shaders/primitives.wgsl");

/// Wide lines, sized points and sprites.
pub const FLAT_WGSL: &str = include_str!("../shaders/flat.wgsl");

/// 16-byte aligned 4-cascade CSM uniform shared by `csm_shadow_v5.wgsl` and `clustered_pbr_v5.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct CsmUniformV5 {
    /// Four light view-projection matrices (WebGPU `[0, 1]` Z).
    pub light_vp: [[[f32; 4]; 4]; 4],
    /// View-space far split depths for cascades 0..3. For a single caster-fit
    /// map with no camera slice, the first entry is negative.
    pub split_depths: [f32; 4],
    /// `[depth_bias, normal_bias, rcp_resolution, cascade_count as f32]`.
    pub bias_params: [f32; 4],
    /// World-space texel size per cascade `0..3` for normal-offset bias scaling.
    pub texel_sizes: [f32; 4],
    /// View-projection matrices of point and spot light shadows.
    pub local_vp: [[[f32; 4]; 4]; LOCAL_SHADOW_VIEWS],
    /// Per view `[texel size at distance 1, bias, 0.0, 0.0]`.
    pub local_info: [[f32; 4]; LOCAL_SHADOW_VIEWS],
    /// `[rcp_resolution, first array layer, first copy among the draw records, 0.0]`.
    pub local_params: [f32; 4],
    /// `[normal, constant]` of the planes that cut the meshes. Zeros cut nothing.
    pub clip_planes: [[f32; 4]; tria_render::Frame::MAX_CLIP_PLANES],
    /// Linear color of a cut through a solid, and `1.0`, or `2.0` for the color of its material.
    /// Zeros show nothing there.
    pub clip_cap: [f32; 4],
    /// `[1.0 if the planes cut shadows, 0.0, 0.0, 0.0]`.
    pub clip_shadows: [f32; 4],
}

/// 16-byte aligned physical material storage record matching `clustered_pbr_v5.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct PhysicalMaterialUniformV5 {
    /// Linear RGBA base color tint.
    pub base_color: [f32; 4],
    /// `xyz` = `emissive * emissive_strength`, `w` = cutoff (>= 0), alpha coverage (-1), or optical-only (-2).
    pub emissive_cutoff: [f32; 4],
    /// `[metallic, roughness, normal_scale, occlusion_strength]`.
    pub pbr_params: [f32; 4],
    /// `[clearcoat, clearcoat_roughness, effective_ior, transmission]` (legacy authored zero mapped to large finite IOR).
    pub clearcoat_ior_trans: [f32; 4],
    /// `xyz` = `sheen_color`, `w` = `sheen_roughness`.
    pub sheen_color_rough: [f32; 4],
    /// `[iridescence, iridescence_ior, iridescence_thickness, specular]`.
    pub iridescence_params: [f32; 4],
    /// `x`: bit0=unlit, bit1=physical_eon, bit2=has_normal_map, bit3=has_sheen, bit4=double_sided,
    /// bit5=matcap, bit6=normal view, bit7=depth view, bit8=has_matcap_texture (in the emissive
    /// slot), bit9=receives no shadows, bit10=occlusion uses the complementary
    /// UV stream, bit11=emissive uses it, bit12=metallic-roughness uses it,
    /// bit13=normal uses it (sampling and the derivative tangent frame),
    /// bit14=private proved ordinary color varying-nearest MASK alpha order,
    /// bit15=private proved ordinary color authored rear tangent orientation.
    /// `y`: bands of toon shading, 0 for every other model.
    /// `z`: exact constant decoded texture alpha proof for an explicit MASK (0/1).
    /// `w`: raw color MASK mode, 0=off, 1=constant line, 2=exact line segment bounds,
    /// 3=exact singleton point value. Other records leave it zero.
    pub flags: [u32; 4],
    /// Base color UV transform `[offset_x, offset_y, scale_x, scale_y]`.
    pub uv_base: [f32; 4],
    /// Normal map UV transform `[offset_x, offset_y, scale_x, scale_y]`.
    pub uv_normal: [f32; 4],
    /// Metallic-roughness UV transform `[offset_x, offset_y, scale_x, scale_y]`.
    pub uv_mr: [f32; 4],
    /// Occlusion UV transform `[offset_x, offset_y, scale_x, scale_y]`.
    pub uv_ao: [f32; 4],
    /// Emissive UV transform `[offset_x, offset_y, scale_x, scale_y]`.
    pub uv_emissive: [f32; 4],
    /// UV rotations in radians `[base, normal, mr, ao]`.
    pub uv_rot0: [f32; 4],
    /// `x` = emissive UV rotation in radians, `yzw` = `specular_color`.
    pub uv_rot1: [f32; 4],
    /// `[anisotropy, cos(anisotropy_rotation), sin(anisotropy_rotation), exact_mask_texture_alpha]`.
    /// The last lane is used only when `flags.z` proves uniform decoded alpha.
    pub anisotropy: [f32; 4],
}

/// Per-draw GPU transform, material index, and skin/morph offset record (`160` bytes).
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct DrawRecordV5 {
    /// Object-to-world matrix.
    pub model: [[f32; 4]; 4],
    /// Inverse-transpose normal matrix.
    pub normal: [[f32; 4]; 4],
    /// `[material_index, skin_offset, skin_count, morph_weight_offset]`.
    pub meta: [u32; 4],
    /// `[morph_target_count, vertex_count, constant_mask_vertex_alpha, raw_mask_line_bounds]`.
    /// Both flags are 0 or 1 (exact in integer storage and Tier1 numeric f32
    /// data textures). Marked raw line vertices encode original vertex ID
    /// halves and segment alpha extrema in otherwise unused UV streams.
    pub morph_meta: [u32; 4],
}

/// Global frame, camera, sun, fog, and Clustered Forward+ parameters (`272` bytes).
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct GlobalsV5 {
    /// WebGPU projection times view matrix.
    pub view_proj: [[f32; 4]; 4],
    /// World-to-view camera matrix.
    pub view: [[f32; 4]; 4],
    /// `xyz` = camera eye, `w` = elapsed time in seconds.
    pub eye_time: [f32; 4],
    /// `xyz` = unit vector toward primary sun, `w` = `1.0` if sun active else `0.0`.
    pub sun_dir: [f32; 4],
    /// `rgb` = primary sun radiance, `w` = `1.0` for inline Reinhard (neutral default) else `0.0`.
    pub sun_color: [f32; 4],
    /// `rgb` = flat ambient radiance, `w` = `1.0` if `Frame::environment` IBL active else `0.0`.
    pub ambient: [f32; 4],
    /// `rgb` = fog linear color, `w` = fog mode (`0=none, 1=linear, 2=exp, 3=exp2`).
    pub fog_color: [f32; 4],
    /// `[fog_near, fog_far, fog_density, max_env_mip]`.
    pub fog_params: [f32; 4],
    /// `[tiles_x, tiles_y, slices_z, cluster_mode]`.
    /// Mode 0 = all lights, 1 = clustered (legacy unjittered screen query),
    /// 2 = clustered stable world query with three clip rows appended to the
    /// cell data (X, Y, W, as six bitcast vec2 words for storage or three raw
    /// float texels after the packed cell texels for Tier 1).
    /// Modes 0/1 retain the existing fixed uniform and cell layout.
    pub cluster_params: [u32; 4],
    /// `[cluster_near, cluster_far, viewport_w, viewport_h]`.
    pub cluster_depth: [f32; 4],
    /// `[total_dynamic_lights, rect_lights, directional_lights, orthographic_mesh_view]`.
    /// The last word is a private validated parallel-view flag (0/1), not a light count.
    pub light_counts: [u32; 4],
}

/// Image-Based Lighting 9-band SH irradiance and hemisphere uniform (`192` bytes).
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct IblUniformV5 {
    /// Nine RGB Spherical Harmonics coefficients (padded to `vec4`).
    pub sh: [[f32; 4]; 9],
    /// `rgb` = hemisphere sky color, `w` = hemisphere intensity (`0.0` when inactive).
    pub hemi_sky: [f32; 4],
    /// `rgb` = hemisphere ground color, `w` = IBL intensity multiplier.
    pub hemi_ground: [f32; 4],
    /// `[use_ibl, use_hemi, use_extra_sh, 0]`.
    pub flags: [u32; 4],
}

/// 3D Gaussian Splatting viewport uniform matching `gaussian_splat_v5.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct SplatViewportV5 {
    /// Viewport dimensions in pixels.
    pub resolution: [f32; 2],
    /// Padding to 16 bytes.
    pub _pad0: [f32; 2],
}

/// Locked custom shader `@group(0) @binding(0)` frame uniform matching `tria-shader` (`112` bytes).
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct CustomFrameUniformV5 {
    /// Column-major view-projection matrix.
    pub view_proj: [[f32; 4]; 4],
    /// Camera world position.
    pub camera_pos: [f32; 3],
    /// Elapsed scene time in seconds.
    pub time: f32,
    /// Light propagation direction (from sun toward surface; `-sun_dir` points toward sun).
    pub sun_dir: [f32; 3],
    /// Explicit padding.
    pub _pad0: f32,
    /// Linear RGB sun radiance.
    pub sun_color: [f32; 3],
    /// Explicit padding.
    pub _pad1: f32,
}

/// Locked custom shader `@group(1) @binding(0)` parameter block (`64` bytes).
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct CustomParamsUniformV5 {
    /// Sixteen scalar `f32` uniform parameters packed as four `vec4<f32>`.
    pub params: [[f32; 4]; 4],
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::mem::size_of;

    fn validate_wgsl(name: &str, src: &str) {
        let module = naga::front::wgsl::parse_str(src)
            .unwrap_or_else(|e| panic!("WGSL parse failed for {name}: {}", e.emit_to_string(src)));
        let mut validator = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        );
        validator
            .validate(&module)
            .unwrap_or_else(|e| panic!("naga validation failed for {name}: {e:?}"));
    }

    #[test]
    fn v5_uniform_structs_satisfy_wgsl_alignment() {
        assert_eq!(size_of::<CsmUniformV5>(), 1728);
        assert_eq!(size_of::<PhysicalMaterialUniformV5>(), 240);
        assert_eq!(size_of::<DrawRecordV5>(), 160);
        assert_eq!(size_of::<GlobalsV5>(), 272);
        assert_eq!(size_of::<IblUniformV5>(), 192);
        assert_eq!(size_of::<SplatViewportV5>(), 16);
        assert_eq!(size_of::<CustomFrameUniformV5>(), 112);
        assert_eq!(size_of::<CustomParamsUniformV5>(), 64);
    }

    #[test]
    fn all_v5_wgpu_shaders_pass_naga_validation() {
        validate_wgsl("csm_shadow_v5.wgsl", CSM_SHADOW_V5_WGSL);
        validate_wgsl("gaussian_splat_v5.wgsl", GAUSSIAN_SPLAT_V5_WGSL);
        validate_wgsl("clustered_pbr_v5.wgsl", CLUSTERED_PBR_V5_WGSL);
        validate_wgsl("primitives.wgsl", PRIMITIVES_V5_WGSL);
        validate_wgsl("flat.wgsl", FLAT_WGSL);
    }
}
