//! v0.5.0 GPU uniform types and WGSL sources for Cascaded Shadow Maps,
//! 3D Gaussian Splatting, and EON Physical PBR.

use bytemuck::{Pod, Zeroable};

/// 4-cascade PCF Cascaded Shadow Map WGSL source.
pub const CSM_SHADOW_V5_WGSL: &str = include_str!("../shaders/csm_shadow_v5.wgsl");

/// 3D Gaussian Splatting EWA quad WGSL source.
pub const GAUSSIAN_SPLAT_V5_WGSL: &str = include_str!("../shaders/gaussian_splat_v5.wgsl");

/// EON Rough Diffuse + Sheen + Iridescence Physical PBR WGSL source.
pub const CLUSTERED_PBR_V5_WGSL: &str = include_str!("../shaders/clustered_pbr_v5.wgsl");

/// 16-byte aligned 4-cascade CSM uniform matching `csm_shadow_v5.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct CsmUniformV5 {
    /// Four light view-projection matrices.
    pub light_vp: [[[f32; 4]; 4]; 4],
    /// View-space far split depths for cascades 0..3.
    pub split_depths: [f32; 4],
    /// `[depth_bias, normal_bias, texel_size, 0.0]`.
    pub bias_params: [f32; 4],
}

/// 16-byte aligned physical material uniform matching `clustered_pbr_v5.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct PhysicalMaterialUniformV5 {
    /// Linear RGBA base color.
    pub base_color: [f32; 4],
    /// Linear RGB sheen color.
    pub sheen_color: [f32; 3],
    /// Sheen strength.
    pub sheen: f32,
    /// Metallic factor.
    pub metallic: f32,
    /// Perceptual roughness.
    pub roughness: f32,
    /// Index of refraction.
    pub ior: f32,
    /// Thin-film iridescence strength.
    pub iridescence: f32,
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
        assert_eq!(size_of::<CsmUniformV5>(), 288);
        assert_eq!(size_of::<PhysicalMaterialUniformV5>(), 48);
    }

    #[test]
    fn all_v5_wgpu_shaders_pass_naga_validation() {
        validate_wgsl("csm_shadow_v5.wgsl", CSM_SHADOW_V5_WGSL);
        validate_wgsl("gaussian_splat_v5.wgsl", GAUSSIAN_SPLAT_V5_WGSL);
        validate_wgsl("clustered_pbr_v5.wgsl", CLUSTERED_PBR_V5_WGSL);
    }
}
