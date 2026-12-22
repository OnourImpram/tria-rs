//! 16-byte std140/WGSL-aligned GPU uniform structures and v0.4/v1.0 post/particle shader sources.

use bytemuck::{Pod, Zeroable};

/// WGSL source for the HDR post-processing pipeline (SSAO, Bloom mip pyramid,
/// Exposure, ACES/AgX/Reinhard/Linear tone mapping, Vignette, Chromatic Aberration, FXAA).
pub const POST_V4_WGSL: &str = include_str!("../shaders/post_v4.wgsl");

/// WGSL source for the GPU instanced billboard particle pipeline (additive & alpha blend).
pub const PARTICLES_V4_WGSL: &str = include_str!("../shaders/particles_v4.wgsl");

/// 16-byte aligned punctual/directional light entry uploaded to the Clustered Forward+ light buffer.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct GpuLightV4 {
    /// Position (point/spot) or direction (directional) in `xyz`, light kind in `w` (`0=directional`,
    /// `1=point`, `2=spot`, `3=rect`). For a rect the last two fields hold the half axes X and Y.
    pub position_or_dir: [f32; 4],
    /// Linear RGB color in `xyz`, intensity in `w`.
    pub color_intensity: [f32; 4],
    /// Spotlight direction in `xyz`, range in `w`.
    pub spot_dir_range: [f32; 4],
    /// `cos(inner_angle)` in `x`, `cos(outer_angle)` in `y`, first shadow view plus one in
    /// `z` (`0` without a shadow), reserved `w`.
    pub spot_angles: [f32; 4],
}

/// 16-byte aligned post-processing uniform matching `post_v4.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct PostUniformV4 {
    /// Linear exposure multiplier.
    pub exposure: f32,
    /// Radial vignette strength in `[0, 1]`.
    pub vignette: f32,
    /// Radial chromatic aberration strength in `[0, 1]`.
    pub chromatic_aberration: f32,
    /// `0 = ACES`, `1 = AgX`, `2 = Reinhard`, `3 = Linear/Passthrough`, `4 = Cineon`,
    /// `5 = Neutral`.
    pub tone_map_mode: u32,
    /// Bloom luminance extraction threshold.
    pub bloom_threshold: f32,
    /// Additive bloom composite strength.
    pub bloom_intensity: f32,
    /// Reciprocal source texture width (`1.0 / w`).
    pub texel_x: f32,
    /// Reciprocal source texture height (`1.0 / h`).
    pub texel_y: f32,
    /// Bitflags: bit 0 = encode linear->sRGB, bit 1 = apply bloom, bit 2 = apply SSAO, bit 3 = bloom threshold pass,
    /// bit 4 = draw outlines.
    pub flags: u32,
    /// Selects the pattern of the film grain.
    pub grain_seed: u32,
    /// Film grain strength in `[0, 1]`.
    pub film_grain: f32,
    /// Explicit padding to 16-byte boundary.
    pub _pad0: u32,
    /// Linear RGBA of the outline of visible parts.
    pub outline_color: [f32; 4],
    /// Linear RGBA of the outline of hidden parts.
    pub outline_hidden_color: [f32; 4],
}

/// 16-byte aligned SSAO uniform matching `post_v4.wgsl` SSAO entry points.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct SsaoUniformV4 {
    /// World to clip space.
    pub view_proj: [[f32; 4]; 4],
    /// Clip to world space.
    pub inv_view_proj: [[f32; 4]; 4],
    /// `[radius, bias, intensity, pixels per world unit at clip w = 1]`.
    pub params: [f32; 4],
    /// `[src_width, src_height, inv_width, inv_height]`.
    pub resolution: [f32; 4],
}

/// 16-byte aligned particle camera uniform matching `particles_v4.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct ParticleCameraV4 {
    /// Column-major view-projection matrix.
    pub view_proj: [[f32; 4]; 4],
    /// World-space camera right basis vector.
    pub camera_right: [f32; 3],
    /// `1` when sampling custom sprite texture, `0` for procedural radial falloff.
    pub has_texture: u32,
    /// World-space camera up basis vector.
    pub camera_up: [f32; 3],
    /// Explicit padding to 16-byte boundary.
    pub _pad0: u32,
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
        assert_eq!(size_of::<GpuLightV4>(), 64);
        assert_eq!(size_of::<PostUniformV4>(), 80);
        assert_eq!(size_of::<SsaoUniformV4>(), 160);
        assert_eq!(size_of::<ParticleCameraV4>(), 96);
    }

    #[test]
    fn all_v4_wgpu_shaders_pass_naga_validation() {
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
            ("dissolve", tria_shader::presets::dissolve()),
            (
                "iridescent_plasma",
                tria_shader::presets::iridescent_plasma(),
            ),
        ] {
            let compiled = graph.compile_wgsl(out).expect("shader preset compile");
            validate_wgsl(name, &compiled.wgsl);
        }
        let (graph, out, disp) = tria_shader::presets::displaced_waves();
        let compiled = graph
            .compile_wgsl_with_displacement(out, disp)
            .expect("displaced_waves compile");
        validate_wgsl("displaced_waves", &compiled.wgsl);
    }
}
