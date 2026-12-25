//! Clustered Forward+ 3D froxel light culling and advanced PBR BRDF extensions
//! (EON Energy-Preserving Oren-Nayar rough diffuse, Sheen, Iridescence, Transmission).

use std::f32::consts::PI;

use tria_math::{Mat4, Vec3};

use crate::{PointLight, SpotLight};

/// 3D froxel grid subdividing the camera frustum into `(tiles_x, tiles_y, slices_z)` clusters
/// for Clustered Forward+ light assignment.
#[derive(Clone, Debug)]
pub struct ClusterGrid {
    /// Horizontal tile count.
    pub tiles_x: u32,
    /// Vertical tile count.
    pub tiles_y: u32,
    /// Logarithmic depth slice count.
    pub slices_z: u32,
    /// Near plane distance.
    pub near: f32,
    /// Far plane distance.
    pub far: f32,
    /// Assigned point-light indices per cluster (`index = (z * tiles_y + y) * tiles_x + x`).
    clusters: Vec<Vec<u32>>,
}

impl ClusterGrid {
    /// Creates an empty cluster grid.
    #[must_use]
    pub fn new(tiles_x: u32, tiles_y: u32, slices_z: u32, near: f32, far: f32) -> Self {
        let tx = tiles_x.max(1);
        let ty = tiles_y.max(1);
        let sz = slices_z.max(1);
        let total = (tx as usize) * (ty as usize) * (sz as usize);
        Self {
            tiles_x: tx,
            tiles_y: ty,
            slices_z: sz,
            near: near.max(1e-3),
            far: far.max(near + 1.0),
            clusters: vec![Vec::new(); total],
        }
    }

    /// Total number of 3D froxels in the grid.
    #[must_use]
    pub fn cluster_count(&self) -> usize {
        self.clusters.len()
    }

    /// Computes the logarithmic depth slice index for a positive view-space depth.
    #[must_use]
    pub fn depth_slice(&self, view_depth: f32) -> u32 {
        let d = view_depth.clamp(self.near, self.far);
        let log_ratio = (self.far / self.near).ln().max(1e-5);
        let frac = (d / self.near).ln() / log_ratio;
        ((frac * self.slices_z as f32).floor() as u32).min(self.slices_z - 1)
    }

    /// Assigns `lights` to every intersecting 3D froxel given `view` and `proj` matrices.
    pub fn assign_point_lights(&mut self, view: Mat4, proj: Mat4, lights: &[PointLight]) {
        self.assign_lights(view, proj, lights, &[]);
    }

    /// Assigns both point lights (`0..points.len()`) and spot lights
    /// (`points.len()..points.len() + spots.len()`) to every intersecting 3D froxel.
    pub fn assign_lights(
        &mut self,
        view: Mat4,
        proj: Mat4,
        points: &[PointLight],
        spots: &[SpotLight],
    ) {
        for c in &mut self.clusters {
            c.clear();
        }
        let vp = proj.mul_mat4(view);
        let focal_x = proj.elements[0].abs().max(0.5);
        let focal_y = proj.elements[5].abs().max(0.5);

        let mut assign_sphere = |li: u32, pos: Vec3, range: f32| {
            if !range.is_finite() || range <= 0.0 {
                return;
            }
            let Some(vpos) = view.transform_point(pos) else {
                return;
            };
            let depth = -vpos.z;
            let z_min = (depth - range).max(self.near);
            let z_max = (depth + range).min(self.far);
            if z_max < self.near || z_min > self.far {
                return;
            }
            let s0 = self.depth_slice(z_min);
            let s1 = self.depth_slice(z_max);

            // When the camera sits inside the light's bounding sphere (depth <= range),
            // conservatively cover the whole screen so near lights never clip out.
            let (x0, x1, y0, y1) = if depth <= range + self.near {
                (0, self.tiles_x - 1, 0, self.tiles_y - 1)
            } else {
                let ndc = vp.transform_point(pos).unwrap_or(Vec3::ZERO);
                let rx_ndc = ((range * focal_x) / (depth - range).max(self.near)).min(2.0);
                let ry_ndc = ((range * focal_y) / (depth - range).max(self.near)).min(2.0);
                if ndc.x + rx_ndc < -1.0
                    || ndc.x - rx_ndc > 1.0
                    || ndc.y + ry_ndc < -1.0
                    || ndc.y - ry_ndc > 1.0
                {
                    return;
                }
                let x0 = (((ndc.x - rx_ndc) * 0.5 + 0.5) * self.tiles_x as f32)
                    .floor()
                    .clamp(0.0, (self.tiles_x - 1) as f32) as u32;
                let x1 = (((ndc.x + rx_ndc) * 0.5 + 0.5) * self.tiles_x as f32)
                    .floor()
                    .clamp(0.0, (self.tiles_x - 1) as f32) as u32;
                let y0 = ((0.5 - (ndc.y + ry_ndc) * 0.5) * self.tiles_y as f32)
                    .floor()
                    .clamp(0.0, (self.tiles_y - 1) as f32) as u32;
                let y1 = ((0.5 - (ndc.y - ry_ndc) * 0.5) * self.tiles_y as f32)
                    .floor()
                    .clamp(0.0, (self.tiles_y - 1) as f32) as u32;
                (x0, x1, y0, y1)
            };

            for z in s0..=s1 {
                for y in y0..=y1 {
                    for x in x0..=x1 {
                        let idx = ((z * self.tiles_y + y) * self.tiles_x + x) as usize;
                        self.clusters[idx].push(li);
                    }
                }
            }
        };

        for (i, light) in points.iter().enumerate() {
            assign_sphere(i as u32, light.position, light.range);
        }
        let base = points.len();
        for (i, spot) in spots.iter().enumerate() {
            assign_sphere((base + i) as u32, spot.position, spot.range);
        }
    }

    /// Packs cluster cell descriptors (`[offset, count]`) and flat light-index list for GPU upload.
    #[must_use]
    pub fn pack_gpu_clusters(&self) -> (Vec<[u32; 2]>, Vec<u32>) {
        let mut cells = Vec::with_capacity(self.clusters.len());
        let total_indices: usize = self.clusters.iter().map(Vec::len).sum();
        let mut indices = Vec::with_capacity(total_indices.max(1));
        for cluster in &self.clusters {
            let offset = indices.len() as u32;
            let count = cluster.len() as u32;
            cells.push([offset, count]);
            indices.extend_from_slice(cluster);
        }
        if indices.is_empty() {
            indices.push(0);
        }
        (cells, indices)
    }

    /// Returns the slice of light indices assigned to cluster `(x, y, z)`.
    #[must_use]
    pub fn lights_in_cluster(&self, x: u32, y: u32, z: u32) -> &[u32] {
        if x >= self.tiles_x || y >= self.tiles_y || z >= self.slices_z {
            return &[];
        }
        let idx = ((z * self.tiles_y + y) * self.tiles_x + x) as usize;
        &self.clusters[idx]
    }
}

/// Extended physically based material parameters matching & surpassing Three.js `MeshPhysicalMaterial`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PhysicalMaterialV5 {
    /// Linear RGB base albedo.
    pub base_color: [f32; 3],
    /// Metallic factor in `[0, 1]`.
    pub metallic: f32,
    /// Perceptual roughness in `[0.04, 1]`.
    pub roughness: f32,
    /// Index of refraction (0 for legacy specular-glossiness, otherwise >= 1, default 1.5).
    pub ior: f32,
    /// Fabric sheen intensity in `[0, 1]`.
    pub sheen: f32,
    /// Fabric sheen tint RGB.
    pub sheen_color: [f32; 3],
    /// Sheen roughness in `[0.04, 1]`.
    pub sheen_roughness: f32,
    /// Thin-film iridescence strength in `[0, 1]`.
    pub iridescence: f32,
    /// Thin-film thickness in nanometers (e.g. `380.0`).
    pub iridescence_thickness_nm: f32,
    /// Optical transmission factor in `[0, 1]`.
    pub transmission: f32,
}

impl Default for PhysicalMaterialV5 {
    fn default() -> Self {
        Self {
            base_color: [0.8, 0.45, 0.2],
            metallic: 0.0,
            roughness: 0.4,
            ior: 1.5,
            sheen: 0.0,
            sheen_color: [1.0, 1.0, 1.0],
            sheen_roughness: 0.5,
            iridescence: 0.0,
            iridescence_thickness_nm: 380.0,
            transmission: 0.0,
        }
    }
}

/// Energy-Preserving Oren-Nayar (EON, Portsmouth et al. 2024) rough diffuse BRDF factor.
///
/// Reduces energy loss on rough matte surfaces (clay, plaster, fabric) compared to Lambertian.
#[must_use]
pub fn evaluate_eon_diffuse(
    albedo: [f32; 3],
    roughness: f32,
    n: Vec3,
    l: Vec3,
    v: Vec3,
) -> [f32; 3] {
    let n_dot_l = n.dot(l).max(0.0);
    let n_dot_v = n.dot(v).max(1e-4);
    let r = roughness.clamp(0.0, 1.0);
    let l_dot_v = l.dot(v);
    let s = l_dot_v - n_dot_l * n_dot_v;
    let t = if s > 0.0 {
        n_dot_l.max(n_dot_v).max(1e-4)
    } else {
        1.0
    };
    let af = 1.0 / (1.0 + (0.5 - 2.0 / (3.0 * PI)) * r);
    let single_scatter = af * (1.0 + r * (s / t)) / PI;
    // Multi-scatter energy compensation lobe
    let multi_scatter = (1.0 - af) * 0.35 / PI;
    [
        albedo[0] * (single_scatter + albedo[0] * multi_scatter),
        albedo[1] * (single_scatter + albedo[1] * multi_scatter),
        albedo[2] * (single_scatter + albedo[2] * multi_scatter),
    ]
}

/// Evaluates [`PhysicalMaterialV5`] (EON rough diffuse + dielectric IOR Fresnel + Sheen + Iridescence).
#[must_use]
pub fn evaluate_physical_brdf(
    mat: &PhysicalMaterialV5,
    n: Vec3,
    l: Vec3,
    v: Vec3,
    light_rgb: [f32; 3],
) -> [f32; 3] {
    let n = n.try_normalize().unwrap_or(Vec3::Y);
    let l = l.try_normalize().unwrap_or(Vec3::Y);
    let v = v.try_normalize().unwrap_or(Vec3::Z);
    let n_dot_l = n.dot(l).max(0.0);
    if n_dot_l <= 0.0 {
        return [0.0, 0.0, 0.0];
    }
    let h = (l + v).try_normalize().unwrap_or(n);
    let n_dot_h = n.dot(h).max(0.0);
    let v_dot_h = v.dot(h).max(0.0);
    let n_dot_v = n.dot(v).max(1e-4);

    let ior = crate::surface::effective_ior(mat.ior);
    let f0_dielectric = ((ior - 1.0) / (ior + 1.0)).powi(2);
    let m = mat.metallic.clamp(0.0, 1.0);
    let f0 = [
        f0_dielectric * (1.0 - m) + mat.base_color[0] * m,
        f0_dielectric * (1.0 - m) + mat.base_color[1] * m,
        f0_dielectric * (1.0 - m) + mat.base_color[2] * m,
    ];

    let eon = evaluate_eon_diffuse(mat.base_color, mat.roughness, n, l, v);

    let a = mat.roughness.clamp(0.04, 1.0).powi(2);
    let a2 = a * a;
    let denom = n_dot_h * n_dot_h * (a2 - 1.0) + 1.0;
    let d = a2 / (PI * denom * denom).max(1e-5);
    let f_pow = (1.0 - v_dot_h).powi(5);

    // Charlie sheen distribution for velvety grazing highlights
    let sheen_inv_r = 1.0 / mat.sheen_roughness.clamp(0.04, 1.0);
    let sin2h = (1.0 - n_dot_h * n_dot_h).max(1e-4);
    let d_sheen = (2.0 + sheen_inv_r) * sin2h.powf(sheen_inv_r * 0.5) / (2.0 * PI);

    // Thin-film spectral phase shift approximation for iridescence
    let opd = 2.0 * ior * mat.iridescence_thickness_nm * v_dot_h;
    let irid_rgb = [
        0.5 + 0.5 * (opd * 0.0098).cos(),
        0.5 + 0.5 * (opd * 0.0114).cos(),
        0.5 + 0.5 * (opd * 0.0135).cos(),
    ];

    let mut out = [0.0_f32; 3];
    for c in 0..3 {
        let mut f = f0[c] + (1.0 - f0[c]) * f_pow;
        f = f * (1.0 - mat.iridescence.clamp(0.0, 1.0))
            + irid_rgb[c] * mat.iridescence.clamp(0.0, 1.0);
        let spec = (d * f) / (4.0 * n_dot_v * n_dot_l).max(1e-4);
        let diff = eon[c] * (1.0 - m) * (1.0 - mat.transmission.clamp(0.0, 1.0));
        let sheen = mat.sheen.clamp(0.0, 1.0) * mat.sheen_color[c] * d_sheen * 0.25;
        out[c] = (diff + spec + sheen) * light_rgb[c] * n_dot_l;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cluster_grid_assigns_only_overlapping_froxels() {
        let mut grid = ClusterGrid::new(8, 6, 8, 0.1, 100.0);
        let view = Mat4::look_at_rh(Vec3::new(0.0, 0.0, 5.0), Vec3::ZERO, Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
        let lights = vec![PointLight {
            position: Vec3::new(0.0, 0.0, 0.0),
            color: [1.0, 0.8, 0.5],
            intensity: 5.0,
            range: 2.0,
        }];
        grid.assign_point_lights(view, proj, &lights);
        let center_slice = grid.depth_slice(5.0);
        assert!(grid.lights_in_cluster(4, 3, center_slice).contains(&0));
        assert!(grid.lights_in_cluster(0, 0, 0).is_empty());
    }

    #[test]
    fn eon_and_physical_brdf_return_finite_positive_energy() {
        let mat = PhysicalMaterialV5 {
            roughness: 0.85,
            sheen: 0.6,
            iridescence: 0.4,
            ..Default::default()
        };
        let rgb = evaluate_physical_brdf(
            &mat,
            Vec3::Y,
            Vec3::new(0.4, 0.9, 0.2),
            Vec3::new(-0.3, 0.8, 0.5),
            [2.0, 1.9, 1.8],
        );
        assert!(rgb.iter().all(|c| c.is_finite() && *c > 0.0));
    }
}
