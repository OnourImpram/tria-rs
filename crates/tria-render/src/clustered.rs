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

type ScreenTiles = (u32, u32, u32, u32);

/// Standard RH perspective shape, including off-axis X/Y terms. A custom
/// projection or non-affine view retains the historical assignment policy.
fn canonical_perspective(view: Mat4, proj: Mat4) -> bool {
    let p = proj.elements;
    let v = view.elements;
    proj.is_finite()
        && view.is_finite()
        && p[0] > 0.0
        && p[5] > 0.0
        && p[10] < -1.0
        && p[14] < 0.0
        && p[11] == -1.0
        && [1, 2, 3, 4, 6, 7, 12, 13, 15]
            .into_iter()
            .all(|i| p[i] == 0.0)
        && v[3] == 0.0
        && v[7] == 0.0
        && v[11] == 0.0
        && v[15] == 1.0
}

fn dot64(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

/// A clip row over a world-space sphere: center, radius-scaled coefficients,
/// and a conservative evaluation allowance for represented f32 inputs.
fn sphere_clip_row(
    vp: Mat4,
    row: usize,
    pos: [f64; 3],
    range: f64,
) -> Option<(f64, [f64; 3], f64)> {
    let a = std::array::from_fn(|i| f64::from(vp.elements[row + 4 * i]));
    let offset = f64::from(vp.elements[row + 12]);
    let scaled = a.map(|x| x * range);
    let magnitude = offset.abs()
        + (0..3)
            .map(|i| a[i].abs() * (pos[i].abs() + range))
            .sum::<f64>();
    // Avoid deriving a tight bound where f32 products/sums could overflow.
    if !magnitude.is_finite() || magnitude > f64::from(f32::MAX) {
        return None;
    }
    let error = 64.0 * f64::from(f32::EPSILON) * magnitude + 32.0 * f64::from(f32::MIN_POSITIVE);
    Some((dot64(a, pos) + offset, scaled, error))
}

/// Tangent extrema of (A + a·u)/(B + b·u), |u| <= 1, in f64. The
/// actual represented VP rows account for off-axis and rotated cameras
/// without assuming that depth and the numerator vary independently.
fn sphere_ndc_bounds(vp: Mat4, pos: Vec3, radius: f32) -> Option<[[f64; 2]; 2]> {
    let center = [pos.x, pos.y, pos.z].map(f64::from);
    let r = f64::from(radius);
    let (b0, b, b_error) = sphere_clip_row(vp, 3, center, r)?;
    let b_extent = dot64(b, b).sqrt();
    let w_min = b0 - b_extent - b_error;
    if !w_min.is_finite() || w_min <= 0.0 {
        return None;
    }
    // Normalize by center W to avoid large intermediate powers of W.
    let q = b.map(|x| x / b0);
    let k = 1.0 - dot64(q, q);
    if !k.is_finite() || k <= 0.0 {
        return None;
    }
    let mut bounds = [[0.0; 2]; 2];
    for (row, interval) in bounds.iter_mut().enumerate() {
        let (a0, a, a_error) = sphere_clip_row(vp, row, center, r)?;
        let t0 = a0 / b0;
        let v = std::array::from_fn(|i| a[i] / b0 - t0 * q[i]);
        // Writing t = t0 + y gives
        // y^2 = |v - y*q|^2 at a tangent ray to the sphere.
        let vq = dot64(v, q);
        let discriminant = vq * vq + k * dot64(v, v);
        let root = discriminant.sqrt();
        let lower = t0 + (-vq - root) / k;
        let upper = t0 + (-vq + root) / k;
        let extent = lower.abs().max(upper.abs());
        // W and the numerator are evaluated using f32 in the renderer.
        // Perturbing their ratio by row errors can move a tangent outwards;
        // also reserve rounding allowance for the viewport/tile conversion.
        let pad =
            (a_error + extent * b_error) / w_min + 64.0 * f64::from(f32::EPSILON) * (1.0 + extent);
        *interval = [lower - pad, upper + pad];
        if !interval[0].is_finite() || !interval[1].is_finite() || interval[0] > interval[1] {
            return None;
        }
    }
    Some(bounds)
}

fn ndc_tiles(bounds: [[f64; 2]; 2], tiles_x: u32, tiles_y: u32) -> Option<ScreenTiles> {
    let [[xmin, xmax], [ymin, ymax]] = bounds;
    if xmax < -1.0 || xmin > 1.0 || ymax < -1.0 || ymin > 1.0 {
        return None;
    }
    let tile = |unit: f64, count: u32| {
        (unit * f64::from(count))
            .floor()
            .clamp(0.0, f64::from(count - 1)) as u32
    };
    Some((
        tile(xmin * 0.5 + 0.5, tiles_x),
        tile(xmax * 0.5 + 0.5, tiles_x),
        tile(0.5 - ymax * 0.5, tiles_y),
        tile(0.5 - ymin * 0.5, tiles_y),
    ))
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
        let perspective = canonical_perspective(view, proj);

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
                // Keep every historical cell, including any conservative
                // overdraw from the old focal floor and f32 tile rounding.
                let legacy = (|| {
                    if ndc.x + rx_ndc < -1.0
                        || ndc.x - rx_ndc > 1.0
                        || ndc.y + ry_ndc < -1.0
                        || ndc.y - ry_ndc > 1.0
                    {
                        return None;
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
                    Some((x0, x1, y0, y1))
                })();
                let tangent = if perspective {
                    match sphere_ndc_bounds(vp, pos, range) {
                        Some(bounds) => ndc_tiles(bounds, self.tiles_x, self.tiles_y),
                        // Unsafe or nonrepresentable tangent calculation:
                        // retain XY instead of dropping a potentially visible light.
                        None => Some((0, self.tiles_x - 1, 0, self.tiles_y - 1)),
                    }
                } else {
                    None
                };
                match (legacy, tangent) {
                    (Some(a), Some(b)) => (a.0.min(b.0), a.1.max(b.1), a.2.min(b.2), a.3.max(b.3)),
                    (Some(bounds), None) | (None, Some(bounds)) => bounds,
                    (None, None) => return,
                }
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
    fn perspective_sphere_tangents_cover_rotated_asymmetric_view() {
        let view = Mat4::look_at_rh(
            Vec3::new(3.0, 1.0, 2.0),
            Vec3::new(-1.0, 0.5, -4.0),
            Vec3::Y,
        )
        .unwrap();
        let mut proj = Mat4::perspective_rh_zo(1.2, 1.6, 0.1, 30.0).unwrap();
        proj.elements[8] = 0.23;
        proj.elements[9] = -0.17;
        assert!(canonical_perspective(view, proj));
        let inv_view = view.inverse().unwrap();
        let vp = proj.mul_mat4(view);
        let mut checked = 0;
        for view_center in [
            Vec3::new(2.8, 1.3, -4.0),
            Vec3::new(-2.8, -1.3, -4.0),
            Vec3::new(0.0, 0.0, -2.0),
        ] {
            let center = inv_view.transform_point(view_center).unwrap();
            let radius = 1.0;
            let bounds = sphere_ndc_bounds(vp, center, radius).unwrap();
            let point = PointLight {
                position: center,
                range: radius,
                color: [1.0; 3],
                intensity: 1.0,
            };
            let spot = SpotLight {
                position: center,
                range: radius,
                color: [1.0; 3],
                intensity: 1.0,
                direction: Vec3::Z,
                inner_angle: 0.3,
                outer_angle: 0.5,
            };
            let mut grid = ClusterGrid::new(16, 9, 16, 0.1, 30.0);
            grid.assign_lights(view, proj, &[point], &[spot]);
            // Independent lattice of sphere points, away from f32 range
            // equality. Exercise both NDC axes and all projected corners.
            for x in -4..=4 {
                for y in -4..=4 {
                    for z in -4..=4 {
                        let offset = Vec3::new(x as f32, y as f32, z as f32) * 0.24;
                        if offset.length() >= radius {
                            continue;
                        }
                        let p = center + offset;
                        let ndc = vp.transform_point(p).unwrap();
                        assert!((bounds[0][0]..=bounds[0][1]).contains(&f64::from(ndc.x)));
                        assert!((bounds[1][0]..=bounds[1][1]).contains(&f64::from(ndc.y)));
                        if ndc.x.abs() >= 1.0 || ndc.y.abs() >= 1.0 {
                            continue;
                        }
                        let depth = -view.transform_point(p).unwrap().z;
                        let tx = ((ndc.x * 0.5 + 0.5) * 16.0).floor() as u32;
                        let ty = ((0.5 - ndc.y * 0.5) * 9.0).floor() as u32;
                        assert_eq!(
                            grid.lights_in_cluster(tx, ty, grid.depth_slice(depth)),
                            &[0, 1]
                        );
                        checked += 1;
                    }
                }
            }
        }
        assert!(checked > 300);
    }

    #[test]
    fn perspective_sphere_tangents_recover_previously_offscreen_light_center() {
        let proj = Mat4::perspective_rh_zo(PI * 0.5, 16.0 / 9.0, 0.1, 10.0).unwrap();
        let fx = proj.elements[0];
        let center = Vec3::new(1.26 * 4.0 / fx, 0.0, -4.0);
        let range = 1.0;
        let old_min = 1.26 - range * fx / (4.0 - range);
        assert!(old_min > 1.0);
        // The closest point on a visible ray is strictly inside the sphere.
        let slope = 0.985 / fx;
        let depth = (slope * center.x + 4.0) / (1.0 + slope * slope);
        let receiver = Vec3::new(slope * depth, 0.0, -depth);
        assert!((center - receiver).length() < range - 0.01);
        let light = PointLight {
            position: center,
            range,
            color: [1.0; 3],
            intensity: 1.0,
        };
        let mut grid = ClusterGrid::new(16, 9, 16, 0.1, 10.0);
        grid.assign_point_lights(Mat4::IDENTITY, proj, &[light]);
        assert_eq!(grid.lights_in_cluster(15, 4, grid.depth_slice(depth)), &[0]);
        assert!(
            grid.lights_in_cluster(0, 4, grid.depth_slice(depth))
                .is_empty()
        );
    }

    #[test]
    fn perspective_sphere_tangents_preserve_legacy_and_uncertain_coverage() {
        let proj = Mat4::perspective_rh_zo(PI * 0.5, 1.0, 0.1, 10.0).unwrap();
        let light = |position, range| PointLight {
            position,
            range,
            color: [1.0; 3],
            intensity: 1.0,
        };
        let mut grid = ClusterGrid::new(16, 16, 16, 0.1, 10.0);
        // On-axis, the old center +/- depth-only rectangle is wider than
        // the exact tangent. Every old cell must remain, not just true overlap.
        let centered = light(Vec3::new(0.0, 0.0, -4.0), 1.0);
        grid.assign_point_lights(Mat4::IDENTITY, proj, &[centered]);
        for z in grid.depth_slice(3.0)..=grid.depth_slice(5.0) {
            for y in 5..=10 {
                for x in 5..=10 {
                    assert_eq!(grid.lights_in_cluster(x, y, z), &[0]);
                }
            }
        }
        // An explicitly noncanonical projection stays on the legacy path.
        let mut custom = proj;
        custom.elements[4] = 0.125;
        assert!(!canonical_perspective(Mat4::IDENTITY, custom));
        grid.assign_point_lights(Mat4::IDENTITY, custom, &[centered]);
        let z = grid.depth_slice(4.0);
        for y in 0..16 {
            for x in 0..16 {
                assert_eq!(
                    grid.lights_in_cluster(x, y, z).contains(&0),
                    (5..=10).contains(&x) && (5..=10).contains(&y),
                );
            }
        }
        // Near crossing covers all tiles, behind/far keep previous Z rejection.
        grid.assign_point_lights(
            Mat4::IDENTITY,
            proj,
            &[
                light(Vec3::new(0.0, 0.0, -1.0), 1.0),
                light(Vec3::new(0.0, 0.0, 3.0), 1.0),
                light(Vec3::new(0.0, 0.0, -20.0), 1.0),
            ],
        );
        for y in 0..16 {
            for x in 0..16 {
                assert_eq!(grid.lights_in_cluster(x, y, grid.depth_slice(1.0)), &[0]);
            }
        }
        assert!(grid.clusters.iter().flatten().all(|&i| i == 0));
        // Wide represented coefficients can make even finite inputs unsafe
        // for f32 row arithmetic. Fall back to full XY, not an invalid bound.
        let mut extreme = proj;
        extreme.elements[0] = f32::MAX;
        let center = Vec3::new(2.0, 0.0, -4.0);
        assert!(canonical_perspective(Mat4::IDENTITY, extreme));
        assert!(sphere_ndc_bounds(extreme, center, 1.0).is_none());
        grid.assign_point_lights(Mat4::IDENTITY, extreme, &[light(center, 1.0)]);
        for y in 0..16 {
            for x in 0..16 {
                assert_eq!(grid.lights_in_cluster(x, y, grid.depth_slice(4.0)), &[0]);
            }
        }
        // The W sphere extent can cross zero, or row cancellation can make
        // its minimum numerically uncertain. Neither yields a tight interval.
        assert!(sphere_ndc_bounds(proj, Vec3::new(0.0, 0.0, -1.0), 1.0).is_none());
        let translated = Mat4::from_translation(Vec3::new(0.0, 0.0, 100_000_000.0));
        assert!(
            sphere_ndc_bounds(
                proj.mul_mat4(translated),
                Vec3::new(0.0, 0.0, -100_000_008.0),
                1.0,
            )
            .is_none()
        );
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
