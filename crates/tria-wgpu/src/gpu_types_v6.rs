//! Wave B.3 Tier 0 advanced pass uniform structures and live WGSL source for
//! Hi-Z Depth Pyramid, Screen-Space Reflections (SSR), 3D Volumetric Froxel Fog,
//! and Temporal Anti-Aliasing (TAA).

use bytemuck::{Pod, Zeroable};

/// WGSL source for Tier 0 Hi-Z Depth Pyramid, SSR, Volumetric Froxel Fog, and TAA passes.
pub const ADVANCED_V6_WGSL: &str = include_str!("../shaders/advanced_v6.wgsl");

/// Froxel 3D volume grid dimensions (16:9 aspect-aligned X/Y columns, 24 exponential Z slices).
pub const FROXEL_GRID_X: u32 = 32;
/// Froxel 3D volume height.
pub const FROXEL_GRID_Y: u32 = 18;
/// Froxel 3D volume depth slices.
pub const FROXEL_GRID_Z: u32 = 24;

/// 16-byte aligned uniform block shared by all Wave B.3 Tier 0 advanced passes (`448` bytes).
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct AdvancedPassUniformV6 {
    /// Inverse of the current frame's unjittered view-projection matrix.
    pub inv_view_proj: [[f32; 4]; 4],
    /// Previous frame's unjittered view-projection matrix for temporal reprojection.
    pub prev_view_proj: [[f32; 4]; 4],
    /// Current frame's unjittered projection matrix.
    pub projection: [[f32; 4]; 4],
    /// Inverse of the current frame's unjittered projection matrix.
    pub inv_projection: [[f32; 4]; 4],
    /// Current frame's world-to-view camera matrix.
    pub view: [[f32; 4]; 4],
    /// `xyz` = camera world position, `w` = near clip distance.
    pub camera_pos_near: [f32; 4],
    /// `xyz` = unit vector toward primary sun, `w` = far clip distance.
    pub sun_dir_far: [f32; 4],
    /// `rgb` = primary sun radiance, `w` = volumetric scattering density.
    pub sun_color_density: [f32; 4],
    /// `rgb` = atmospheric fog scatter tint, `w` = Henyey-Greenstein phase anisotropy `g`.
    pub fog_color_aniso: [f32; 4],
    /// `[width, height, 1.0 / width, 1.0 / height]`.
    pub screen_params: [f32; 4],
    /// `[taa_blend, ssr_intensity, ssr_max_distance, ssr_parallel_view]` (canonical orthographic SSR flag).
    pub pass_params: [f32; 4],
    /// `[froxel_x, froxel_y, froxel_z, hiz_mip_count]`.
    pub froxel_dims: [u32; 4],
    /// `[taa_history_valid, froxel_history_valid, froxel_parallel_view, 0]`.
    pub history_flags: [u32; 4],
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::mem::size_of;

    #[test]
    fn v6_uniform_struct_satisfies_wgsl_alignment_and_shader_validates() {
        assert_eq!(size_of::<AdvancedPassUniformV6>(), 448);
        let module = naga::front::wgsl::parse_str(ADVANCED_V6_WGSL).unwrap_or_else(|e| {
            panic!(
                "WGSL parse failed for advanced_v6.wgsl: {}",
                e.emit_to_string(ADVANCED_V6_WGSL)
            )
        });
        let mut validator = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        );
        validator
            .validate(&module)
            .unwrap_or_else(|e| panic!("naga validation failed for advanced_v6.wgsl: {e:?}"));
    }
}
