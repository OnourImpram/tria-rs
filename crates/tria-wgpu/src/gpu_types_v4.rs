//! 16-byte std140/WGSL-aligned GPU uniform structures and v0.4 shader sources.

use bytemuck::{Pod, Zeroable};

/// WGSL source for the v0.4 multi-light PBR + Clearcoat + Fog pipeline.
pub const PBR_V4_WGSL: &str = include_str!("../shaders/pbr_v4.wgsl");

/// WGSL source for the v0.4 ACES/AgX post-processing pipeline.
pub const POST_V4_WGSL: &str = include_str!("../shaders/post_v4.wgsl");

/// WGSL source for the v0.4 instanced billboard particle pipeline.
pub const PARTICLES_V4_WGSL: &str = include_str!("../shaders/particles_v4.wgsl");

/// 16-byte aligned camera + fog uniform matching `pbr_v4.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct CameraUniformV4 {
    /// Column-major view-projection matrix.
    pub view_proj: [[f32; 4]; 4],
    /// World-space camera position.
    pub camera_pos: [f32; 3],
    /// Elapsed scene time in seconds.
    pub time: f32,
    /// Linear fog RGB color.
    pub fog_color: [f32; 3],
    /// Exponential-squared fog density.
    pub fog_density: f32,
}

/// 16-byte aligned PBR + Clearcoat material uniform matching `pbr_v4.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct MaterialUniformV4 {
    /// Linear RGBA base color.
    pub base_color: [f32; 4],
    /// Linear RGB emissive radiance.
    pub emissive: [f32; 3],
    /// Metallic factor in `[0, 1]`.
    pub metallic: f32,
    /// Perceptual roughness in `[0.04, 1]`.
    pub roughness: f32,
    /// Clearcoat factor in `[0, 1]`.
    pub clearcoat: f32,
    /// Clearcoat roughness in `[0.04, 1]`.
    pub clearcoat_roughness: f32,
    /// Explicit padding to 16-byte boundary.
    pub _pad0: f32,
}

/// 16-byte aligned punctual/directional light entry matching `pbr_v4.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct GpuLightV4 {
    /// Position (point/spot) or direction (directional) in `xyz`, light kind in `w`.
    pub position_or_dir: [f32; 4],
    /// Linear RGB color in `xyz`, intensity in `w`.
    pub color_intensity: [f32; 4],
    /// Spotlight direction in `xyz`, range in `w`.
    pub spot_dir_range: [f32; 4],
    /// `cos(inner_angle)` in `x`, `cos(outer_angle)` in `y`.
    pub spot_angles: [f32; 4],
}

/// 16-byte aligned post-process uniform matching `post_v4.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct PostUniformV4 {
    /// Exposure multiplier.
    pub exposure: f32,
    /// Vignette strength.
    pub vignette: f32,
    /// Chromatic aberration strength.
    pub chromatic_aberration: f32,
    /// `0 = ACES`, `1 = AgX`, `2 = Reinhard`.
    pub tone_map_mode: u32,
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
    fn uniform_structs_satisfy_wgsl_alignment() {
        assert_eq!(size_of::<CameraUniformV4>(), 96);
        assert_eq!(size_of::<MaterialUniformV4>(), 48);
        assert_eq!(size_of::<GpuLightV4>(), 64);
        assert_eq!(size_of::<PostUniformV4>(), 16);
    }

    #[test]
    fn all_v4_wgpu_shaders_pass_naga_validation() {
        validate_wgsl("pbr_v4.wgsl", PBR_V4_WGSL);
        validate_wgsl("post_v4.wgsl", POST_V4_WGSL);
        validate_wgsl("particles_v4.wgsl", PARTICLES_V4_WGSL);
    }

    #[test]
    fn all_tria_shader_presets_pass_naga_validation() {
        for (name, (graph, out)) in [
            ("hologram", tria_shader::presets::hologram()),
            ("marble", tria_shader::presets::marble()),
            ("toon", tria_shader::presets::toon()),
            ("water", tria_shader::presets::water()),
        ] {
            let compiled = graph.compile_wgsl(out).expect("shader preset compile");
            validate_wgsl(name, &compiled.wgsl);
        }
    }
}
