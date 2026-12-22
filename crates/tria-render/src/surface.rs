//! Reflectance and stylized shading terms of a surface. `clustered_pbr_v5.wgsl` in `tria-wgpu`
//! holds the same formulas, so change both.

/// Head-on reflectance of the dielectric part of a surface: `KHR_materials_specular` on top
/// of `KHR_materials_ior`.
pub(crate) fn dielectric_f0(ior: f32, specular: f32, color: [f32; 3]) -> [f32; 3] {
    let f0 = ((ior - 1.0) / (ior + 1.0)).powi(2);
    color.map(|c| (f0 * c).min(1.0) * specular)
}

/// Reflectance at a grazing angle: `specular` for a dielectric, one for a metal.
pub(crate) fn grazing_reflectance(specular: f32, metallic: f32) -> f32 {
    1.0 - (1.0 - metallic) * (1.0 - specular)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn close(a: [f32; 3], b: [f32; 3]) {
        for (x, y) in a.iter().zip(b) {
            assert!((x - y).abs() < 1e-5, "{a:?} is not {b:?}");
        }
    }

    #[test]
    fn specular_scales_and_tints_only_the_dielectric_reflection() {
        // ((1.5 - 1) / (1.5 + 1))^2 = 0.04 and ((3 - 1) / (3 + 1))^2 = 0.25.
        close(dielectric_f0(1.5, 1.0, [1.0; 3]), [0.04; 3]);
        close(dielectric_f0(1.5, 0.5, [1.0, 0.5, 0.0]), [0.02, 0.01, 0.0]);
        // The tinted reflectance is limited to one before the strength applies.
        close(dielectric_f0(3.0, 0.5, [8.0, 2.0, 1.0]), [0.5, 0.25, 0.125]);

        assert_eq!(grazing_reflectance(1.0, 0.3), 1.0);
        assert_eq!(grazing_reflectance(0.25, 1.0), 1.0);
        assert!((grazing_reflectance(0.25, 0.0) - 0.25).abs() < 1e-6);
        assert!((grazing_reflectance(0.0, 0.5) - 0.5).abs() < 1e-6);
    }
}
