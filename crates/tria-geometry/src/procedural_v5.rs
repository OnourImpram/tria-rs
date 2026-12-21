//! Terrain heightmap meshing, 2D polygon extrusion, and Surface Nets SDF isosurface extraction.

use std::collections::BTreeMap;

use tria_math::Vec3;

use crate::{MeshData, MeshError, Vertex};

/// Generates a deterministic fractal Brownian motion (fBm) heightmap grid of size `width x depth`.
#[must_use]
pub fn fbm_heightmap(
    width: u32,
    depth: u32,
    frequency: f32,
    amplitude: f32,
    octaves: u32,
) -> Vec<f32> {
    let w = width.max(2);
    let d = depth.max(2);
    let mut out = Vec::with_capacity((w as usize) * (d as usize));

    let hash2 = |ix: i32, iz: i32| -> f32 {
        let n = (ix.wrapping_mul(374_761_393) ^ iz.wrapping_mul(668_265_263)) as u32;
        let m = n.wrapping_mul(1_274_126_177);
        ((m ^ (m >> 16)) & 0xFFFF) as f32 / 65535.0
    };

    let value_noise = |x: f32, z: f32| -> f32 {
        let ix = x.floor() as i32;
        let iz = z.floor() as i32;
        let fx = x - ix as f32;
        let fz = z - iz as f32;
        let ux = fx * fx * (3.0 - 2.0 * fx);
        let uz = fz * fz * (3.0 - 2.0 * fz);
        let a = hash2(ix, iz);
        let b = hash2(ix + 1, iz);
        let c = hash2(ix, iz + 1);
        let d0 = hash2(ix + 1, iz + 1);
        let ab = a + (b - a) * ux;
        let cd = c + (d0 - c) * ux;
        ab + (cd - ab) * uz
    };

    for z in 0..d {
        for x in 0..w {
            let mut sum = 0.0_f32;
            let mut amp = amplitude;
            let mut freq = frequency;
            for _ in 0..octaves.clamp(1, 8) {
                sum += (value_noise(x as f32 * freq, z as f32 * freq) * 2.0 - 1.0) * amp;
                freq *= 2.0;
                amp *= 0.5;
            }
            out.push(sum);
        }
    }
    out
}

/// Builds a terrain mesh from a row-major `width x depth` heightmap with world footprint `(size_x, size_z)`.
pub fn terrain_from_heightmap(
    heights: &[f32],
    width: u32,
    depth: u32,
    size_x: f32,
    size_z: f32,
) -> Result<MeshData, MeshError> {
    if width < 2
        || depth < 2
        || heights.len() != (width as usize) * (depth as usize)
        || !size_x.is_finite()
        || !size_z.is_finite()
        || size_x <= 0.0
        || size_z <= 0.0
    {
        return Err(MeshError::InvalidPrimitive);
    }

    let mut vertices = Vec::with_capacity(heights.len());
    let dx = size_x / (width - 1) as f32;
    let dz = size_z / (depth - 1) as f32;

    for z in 0..depth {
        for x in 0..width {
            let h = heights[(z * width + x) as usize];
            if !h.is_finite() {
                return Err(MeshError::NonFiniteVertex);
            }
            let hl = heights[(z * width + x.saturating_sub(1)) as usize];
            let hr = heights[(z * width + (x + 1).min(width - 1)) as usize];
            let hd = heights[(z.saturating_sub(1) * width + x) as usize];
            let hu = heights[((z + 1).min(depth - 1) * width + x) as usize];
            let normal = Vec3::new((hl - hr) / (2.0 * dx), 1.0, (hd - hu) / (2.0 * dz))
                .try_normalize()
                .unwrap_or(Vec3::Y);
            let px = (x as f32 / (width - 1) as f32 - 0.5) * size_x;
            let pz = (z as f32 / (depth - 1) as f32 - 0.5) * size_z;
            vertices.push(Vertex {
                position: Vec3::new(px, h, pz),
                normal,
                uv: [x as f32 / (width - 1) as f32, z as f32 / (depth - 1) as f32],
            });
        }
    }

    let mut indices = Vec::with_capacity(((width - 1) * (depth - 1) * 6) as usize);
    for z in 0..(depth - 1) {
        for x in 0..(width - 1) {
            let a = z * width + x;
            let b = a + 1;
            let c = (z + 1) * width + x;
            let d = c + 1;
            indices.extend_from_slice(&[a, c, b, b, c, d]);
        }
    }

    MeshData::from_vertices(vertices, indices)
}

/// Extrudes a convex or star-shaped 2D polygon in the XZ plane vertically by `depth`.
pub fn extrude_polygon(contour: &[[f32; 2]], depth: f32) -> Result<MeshData, MeshError> {
    if contour.len() < 3
        || !depth.is_finite()
        || depth <= 0.0
        || contour
            .iter()
            .any(|p| !p[0].is_finite() || !p[1].is_finite())
    {
        return Err(MeshError::InvalidPrimitive);
    }

    let n = contour.len();
    let half_d = depth * 0.5;
    let mut cx = 0.0_f32;
    let mut cz = 0.0_f32;
    for p in contour {
        cx += p[0];
        cz += p[1];
    }
    cx /= n as f32;
    cz /= n as f32;

    let mut vertices = Vec::with_capacity(n * 6 + 2);
    let mut indices = Vec::with_capacity(n * 12);

    // Top cap
    let top_center = vertices.len() as u32;
    vertices.push(Vertex {
        position: Vec3::new(cx, half_d, cz),
        normal: Vec3::Y,
        uv: [0.5, 0.5],
    });
    let top_ring = vertices.len() as u32;
    for &[x, z] in contour {
        vertices.push(Vertex {
            position: Vec3::new(x, half_d, z),
            normal: Vec3::Y,
            uv: [x, z],
        });
    }
    for i in 0..n as u32 {
        let next = (i + 1) % n as u32;
        indices.extend_from_slice(&[top_center, top_ring + next, top_ring + i]);
    }

    // Bottom cap
    let bot_center = vertices.len() as u32;
    vertices.push(Vertex {
        position: Vec3::new(cx, -half_d, cz),
        normal: -Vec3::Y,
        uv: [0.5, 0.5],
    });
    let bot_ring = vertices.len() as u32;
    for &[x, z] in contour {
        vertices.push(Vertex {
            position: Vec3::new(x, -half_d, z),
            normal: -Vec3::Y,
            uv: [x, z],
        });
    }
    for i in 0..n as u32 {
        let next = (i + 1) % n as u32;
        indices.extend_from_slice(&[bot_center, bot_ring + i, bot_ring + next]);
    }

    // Side walls
    for i in 0..n {
        let next = (i + 1) % n;
        let [x0, z0] = contour[i];
        let [x1, z1] = contour[next];
        let edge = Vec3::new(x1 - x0, 0.0, z1 - z0);
        let normal = edge.cross(Vec3::Y).try_normalize().unwrap_or(Vec3::X);
        let base = vertices.len() as u32;
        vertices.push(Vertex {
            position: Vec3::new(x0, -half_d, z0),
            normal,
            uv: [0.0, 1.0],
        });
        vertices.push(Vertex {
            position: Vec3::new(x1, -half_d, z1),
            normal,
            uv: [1.0, 1.0],
        });
        vertices.push(Vertex {
            position: Vec3::new(x1, half_d, z1),
            normal,
            uv: [1.0, 0.0],
        });
        vertices.push(Vertex {
            position: Vec3::new(x0, half_d, z0),
            normal,
            uv: [0.0, 0.0],
        });
        indices.extend_from_slice(&[base, base + 1, base + 2, base, base + 2, base + 3]);
    }

    MeshData::from_vertices(vertices, indices)
}

/// Extracts an implicit signed-distance-field (`sdf(p) <= 0` inside) isosurface mesh
/// inside `[min_bound, max_bound]` using Surface Nets at `resolution` cells per axis.
pub fn surface_nets_sdf<F>(
    sdf: F,
    min_bound: Vec3,
    max_bound: Vec3,
    resolution: u32,
) -> Result<MeshData, MeshError>
where
    F: Fn(Vec3) -> f32,
{
    let res = resolution.clamp(4, 48);
    let extent = max_bound - min_bound;
    if extent.x <= 0.0 || extent.y <= 0.0 || extent.z <= 0.0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let step = Vec3::new(
        extent.x / res as f32,
        extent.y / res as f32,
        extent.z / res as f32,
    );
    let n = (res + 1) as usize;
    let idx3 = |x: usize, y: usize, z: usize| (z * n + y) * n + x;

    let mut field = vec![0.0_f32; n * n * n];
    for z in 0..n {
        for y in 0..n {
            for x in 0..n {
                let p = Vec3::new(
                    min_bound.x + x as f32 * step.x,
                    min_bound.y + y as f32 * step.y,
                    min_bound.z + z as f32 * step.z,
                );
                field[idx3(x, y, z)] = sdf(p);
            }
        }
    }

    let mut cell_vertex: BTreeMap<(usize, usize, usize), u32> = BTreeMap::new();
    let mut vertices = Vec::new();
    let eps = step.x.min(step.y).min(step.z) * 0.5;

    for z in 0..res as usize {
        for y in 0..res as usize {
            for x in 0..res as usize {
                let mut neg = 0u32;
                let mut pos = 0u32;
                for dz in 0..=1 {
                    for dy in 0..=1 {
                        for dx in 0..=1 {
                            if field[idx3(x + dx, y + dy, z + dz)] <= 0.0 {
                                neg += 1;
                            } else {
                                pos += 1;
                            }
                        }
                    }
                }
                if neg == 0 || pos == 0 {
                    continue;
                }
                let center = Vec3::new(
                    min_bound.x + (x as f32 + 0.5) * step.x,
                    min_bound.y + (y as f32 + 0.5) * step.y,
                    min_bound.z + (z as f32 + 0.5) * step.z,
                );
                let gx =
                    sdf(center + Vec3::new(eps, 0.0, 0.0)) - sdf(center - Vec3::new(eps, 0.0, 0.0));
                let gy =
                    sdf(center + Vec3::new(0.0, eps, 0.0)) - sdf(center - Vec3::new(0.0, eps, 0.0));
                let gz =
                    sdf(center + Vec3::new(0.0, 0.0, eps)) - sdf(center - Vec3::new(0.0, 0.0, eps));
                let normal = Vec3::new(gx, gy, gz).try_normalize().unwrap_or(Vec3::Y);

                let v_idx = vertices.len() as u32;
                cell_vertex.insert((x, y, z), v_idx);
                vertices.push(Vertex {
                    position: center,
                    normal,
                    uv: [x as f32 / res as f32, y as f32 / res as f32],
                });
            }
        }
    }

    let mut indices = Vec::new();
    let mut emit_quad = |a: u32, b: u32, c: u32, d: u32, flip: bool| {
        if flip {
            indices.extend_from_slice(&[a, c, b, a, d, c]);
        } else {
            indices.extend_from_slice(&[a, b, c, a, c, d]);
        }
    };

    // Emit quads across sign-changing interior grid edges
    for z in 1..res as usize {
        for y in 1..res as usize {
            for x in 1..res as usize {
                let s0 = field[idx3(x, y, z)] <= 0.0;
                // X-edge -> quad in YZ
                let sx = field[idx3(x + 1, y, z)] <= 0.0;
                if s0 != sx {
                    if let (Some(&a), Some(&b), Some(&c), Some(&d)) = (
                        cell_vertex.get(&(x, y - 1, z - 1)),
                        cell_vertex.get(&(x, y, z - 1)),
                        cell_vertex.get(&(x, y, z)),
                        cell_vertex.get(&(x, y - 1, z)),
                    ) {
                        emit_quad(a, b, c, d, sx);
                    }
                }
                // Y-edge -> quad in XZ
                let sy = field[idx3(x, y + 1, z)] <= 0.0;
                if s0 != sy {
                    if let (Some(&a), Some(&b), Some(&c), Some(&d)) = (
                        cell_vertex.get(&(x - 1, y, z - 1)),
                        cell_vertex.get(&(x - 1, y, z)),
                        cell_vertex.get(&(x, y, z)),
                        cell_vertex.get(&(x, y, z - 1)),
                    ) {
                        emit_quad(a, b, c, d, sy);
                    }
                }
                // Z-edge -> quad in XY
                let sz = field[idx3(x, y, z + 1)] <= 0.0;
                if s0 != sz {
                    if let (Some(&a), Some(&b), Some(&c), Some(&d)) = (
                        cell_vertex.get(&(x - 1, y - 1, z)),
                        cell_vertex.get(&(x, y - 1, z)),
                        cell_vertex.get(&(x, y, z)),
                        cell_vertex.get(&(x - 1, y, z)),
                    ) {
                        emit_quad(a, b, c, d, sz);
                    }
                }
            }
        }
    }

    if indices.is_empty() {
        return Err(MeshError::InvalidPrimitive);
    }
    MeshData::from_vertices(vertices, indices)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn terrain_extrusion_and_sdf_isosurface_generate_valid_meshes() {
        let hm = fbm_heightmap(16, 16, 0.15, 1.2, 4);
        let terrain = terrain_from_heightmap(&hm, 16, 16, 10.0, 10.0).unwrap();
        assert_eq!(terrain.triangle_count(), 15 * 15 * 2);

        let hex = [
            [1.0, 0.0],
            [0.5, 0.866],
            [-0.5, 0.866],
            [-1.0, 0.0],
            [-0.5, -0.866],
            [0.5, -0.866],
        ];
        let prism = extrude_polygon(&hex, 1.5).unwrap();
        assert_eq!(prism.triangle_count(), 24);

        let sphere_mesh = surface_nets_sdf(
            |p| p.length() - 1.0,
            Vec3::new(-1.5, -1.5, -1.5),
            Vec3::new(1.5, 1.5, 1.5),
            12,
        )
        .unwrap();
        assert!(sphere_mesh.triangle_count() > 80);
    }
}
