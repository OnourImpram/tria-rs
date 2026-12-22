//! Split-sum IBL resources: 128x128 GGX BRDF integration LUT and 6-face GGX
//! importance-sampled prefiltered `texture_cube<f32>` mip pyramid generated from
//! `EnvironmentMap::ProceduralSky` or `EnvironmentMap::EquirectangularHdr`.
use std::f32::consts::{PI, TAU};

use tria_render::{EnvironmentMap, IblData};
use wgpu::{Device, Queue, Texture, TextureFormat, TextureUsages, TextureView};

const BRDF_LUT_SIZE: u32 = 128;
const ENV_CUBE_SIZE: u32 = 64;
/// Number of mip levels in the prefiltered specular cubemap (`64 -> 32 -> 16 -> 8 -> 4`).
pub(crate) const ENV_MIP_COUNT: u32 = 5;

/// Converts an `f32` to IEEE-754 binary16 (half-float) bits without external dependencies.
fn f32_to_f16(value: f32) -> u16 {
    let bits = value.to_bits();
    let sign = ((bits >> 16) & 0x8000) as u16;
    let exp = ((bits >> 23) & 0xff) as i32;
    let frac = bits & 0x007f_ffff;
    if exp == 255 {
        return sign | 0x7c00 | if frac != 0 { 0x0200 } else { 0 };
    }
    let half_exp = exp - 127 + 15;
    if half_exp >= 31 {
        return sign | 0x7c00;
    }
    if half_exp <= 0 {
        if half_exp < -10 {
            return sign;
        }
        let mant = (frac | 0x0080_0000) >> (1 - half_exp);
        return sign | ((mant + 0x0000_1000) >> 13) as u16;
    }
    let rounded = frac + 0x0000_1000;
    if (rounded & 0x0080_0000) != 0 {
        sign | (((half_exp + 1) as u16) << 10)
    } else {
        sign | ((half_exp as u16) << 10) | ((rounded >> 13) as u16)
    }
}

fn radical_inverse_vdc(mut bits: u32) -> f32 {
    bits = bits.rotate_right(16);
    bits = ((bits & 0x5555_5555) << 1) | ((bits & 0xAAAA_AAAA) >> 1);
    bits = ((bits & 0x3333_3333) << 2) | ((bits & 0xCCCC_CCCC) >> 2);
    bits = ((bits & 0x0F0F_0F0F) << 4) | ((bits & 0xF0F0_F0F0) >> 4);
    bits = ((bits & 0x00FF_00FF) << 8) | ((bits & 0xFF00_FF00) >> 8);
    (bits as f32) * 2.328_306_4e-10
}

fn dot3(a: [f32; 3], b: [f32; 3]) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross3(a: [f32; 3], b: [f32; 3]) -> [f32; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn normalize3(v: [f32; 3]) -> [f32; 3] {
    let len = dot3(v, v).sqrt();
    if len > 1e-20 {
        [v[0] / len, v[1] / len, v[2] / len]
    } else {
        [0.0, 1.0, 0.0]
    }
}

/// Maps cubemap face index (`0=+X, 1=-X, 2=+Y, 3=-Y, 4=+Z, 5=-Z`) and normalized face
/// coordinates `s, t in [-1, 1]` (`t = -1` top row, `t = +1` bottom row) to a unit 3D direction
/// following the WebGPU / Vulkan / OpenGL ES cubemap face convention.
pub(crate) fn cube_face_direction(face: u32, s: f32, t: f32) -> [f32; 3] {
    let raw = match face {
        0 => [1.0, -t, -s],  // +X
        1 => [-1.0, -t, s],  // -X
        2 => [s, 1.0, t],    // +Y
        3 => [s, -1.0, -t],  // -Y
        4 => [s, -t, 1.0],   // +Z
        _ => [-s, -t, -1.0], // -Z
    };
    normalize3(raw)
}

fn integrate_brdf(n_dot_v: f32, roughness: f32) -> (f32, f32) {
    let vx = (1.0 - n_dot_v * n_dot_v).max(0.0).sqrt();
    let vz = n_dot_v;
    let a = roughness * roughness;
    let k = (roughness * roughness) * 0.5;
    let g_schlick = |nd: f32| nd / (nd * (1.0 - k) + k).max(1e-5);

    const SAMPLES: u32 = 64;
    let mut scale = 0.0_f32;
    let mut bias = 0.0_f32;
    for i in 0..SAMPLES {
        let xi_x = i as f32 / SAMPLES as f32;
        let xi_y = radical_inverse_vdc(i);
        let phi = TAU * xi_x;
        let cos_theta = ((1.0 - xi_y) / (1.0 + (a * a - 1.0) * xi_y))
            .max(0.0)
            .sqrt();
        let sin_theta = (1.0 - cos_theta * cos_theta).max(0.0).sqrt();
        let hx = phi.cos() * sin_theta;
        let hz = cos_theta;

        let v_dot_h = (vx * hx + vz * hz).max(0.0);
        let lz = (2.0 * v_dot_h * hz - vz).max(0.0);
        let n_dot_l = lz;
        let n_dot_h = hz.max(0.0);
        if n_dot_l > 0.0 {
            let g = g_schlick(n_dot_v) * g_schlick(n_dot_l);
            let g_vis = (g * v_dot_h) / (n_dot_h * n_dot_v).max(1e-5);
            let fc = (1.0 - v_dot_h).powi(5);
            scale += (1.0 - fc) * g_vis;
            bias += fc * g_vis;
        }
    }
    (scale / SAMPLES as f32, bias / SAMPLES as f32)
}

/// Evaluates the split-sum GGX importance-sampled prefiltered environment radiance
/// for reflection direction `n` at perceptual `roughness` in `[0, 1]`.
pub(crate) fn prefilter_env_ggx(
    map: &EnvironmentMap,
    n: [f32; 3],
    roughness: f32,
    sample_count: u32,
) -> [f32; 3] {
    if roughness <= 1e-4 || sample_count <= 1 {
        return sample_source_dir(map, n);
    }
    let up = if n[1].abs() < 0.999 {
        [0.0, 1.0, 0.0]
    } else {
        [1.0, 0.0, 0.0]
    };
    let tangent = normalize3(cross3(up, n));
    let bitangent = cross3(n, tangent);
    let a = roughness * roughness;
    let a2 = a * a;

    let mut acc = [0.0_f32; 3];
    let mut weight_sum = 0.0_f32;
    let inv_n = 1.0 / sample_count as f32;
    for i in 0..sample_count {
        let xi_x = (i as f32 + 0.5) * inv_n;
        let xi_y = radical_inverse_vdc(i);
        let phi = TAU * xi_x;
        let cos_theta = ((1.0 - xi_y) / (1.0 + (a2 - 1.0) * xi_y)).max(0.0).sqrt();
        let sin_theta = (1.0 - cos_theta * cos_theta).max(0.0).sqrt();
        let hx = phi.cos() * sin_theta;
        let hy = phi.sin() * sin_theta;
        let hz = cos_theta;

        let h = normalize3([
            tangent[0] * hx + bitangent[0] * hy + n[0] * hz,
            tangent[1] * hx + bitangent[1] * hy + n[1] * hz,
            tangent[2] * hx + bitangent[2] * hy + n[2] * hz,
        ]);
        let v_dot_h = dot3(n, h);
        let l = normalize3([
            2.0 * v_dot_h * h[0] - n[0],
            2.0 * v_dot_h * h[1] - n[1],
            2.0 * v_dot_h * h[2] - n[2],
        ]);
        let n_dot_l = dot3(n, l);
        if n_dot_l > 0.0 {
            let sample = sample_source_dir(map, l);
            acc[0] += sample[0] * n_dot_l;
            acc[1] += sample[1] * n_dot_l;
            acc[2] += sample[2] * n_dot_l;
            weight_sum += n_dot_l;
        }
    }
    if weight_sum > 1e-6 {
        let inv_w = 1.0 / weight_sum;
        [acc[0] * inv_w, acc[1] * inv_w, acc[2] * inv_w]
    } else {
        sample_source_dir(map, n)
    }
}

/// GPU split-sum IBL texture assets (BRDF LUT + 6-face GGX prefiltered specular cubemap).
pub(crate) struct IblGpu {
    pub _brdf_tex: Texture,
    pub brdf_view: TextureView,
    pub _env_tex: Texture,
    pub env_view: TextureView,
    pub sampler: wgpu::Sampler,
    hdr_filterable: bool,
    last_env_hash: u64,
}

impl IblGpu {
    pub fn new(device: &Device, queue: &Queue, hdr_filterable: bool) -> Self {
        let format = if hdr_filterable {
            TextureFormat::Rgba16Float
        } else {
            TextureFormat::Rgba8Unorm
        };
        let brdf_tex = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria GGX BRDF LUT"),
            size: wgpu::Extent3d {
                width: BRDF_LUT_SIZE,
                height: BRDF_LUT_SIZE,
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format,
            usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
            view_formats: &[],
        });
        if hdr_filterable {
            // Generate 128x128 GGX split-sum BRDF LUT (Rgba16Float: R=scale, G=bias)
            let mut lut_half = Vec::with_capacity((BRDF_LUT_SIZE * BRDF_LUT_SIZE * 4) as usize);
            for y in 0..BRDF_LUT_SIZE {
                let roughness = ((y as f32 + 0.5) / BRDF_LUT_SIZE as f32).clamp(0.02, 1.0);
                for x in 0..BRDF_LUT_SIZE {
                    let n_dot_v = ((x as f32 + 0.5) / BRDF_LUT_SIZE as f32).clamp(0.01, 1.0);
                    let (s, b) = integrate_brdf(n_dot_v, roughness);
                    lut_half.push(f32_to_f16(s));
                    lut_half.push(f32_to_f16(b));
                    lut_half.push(0);
                    lut_half.push(f32_to_f16(1.0));
                }
            }
            queue.write_texture(
                brdf_tex.as_image_copy(),
                bytemuck::cast_slice(&lut_half),
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(BRDF_LUT_SIZE * 8),
                    rows_per_image: Some(BRDF_LUT_SIZE),
                },
                brdf_tex.size(),
            );
        } else {
            let mut lut_u8 = Vec::with_capacity((BRDF_LUT_SIZE * BRDF_LUT_SIZE * 4) as usize);
            for y in 0..BRDF_LUT_SIZE {
                let roughness = ((y as f32 + 0.5) / BRDF_LUT_SIZE as f32).clamp(0.02, 1.0);
                for x in 0..BRDF_LUT_SIZE {
                    let n_dot_v = ((x as f32 + 0.5) / BRDF_LUT_SIZE as f32).clamp(0.01, 1.0);
                    let (s, b) = integrate_brdf(n_dot_v, roughness);
                    lut_u8.push((s.clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                    lut_u8.push((b.clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                    lut_u8.push(0);
                    lut_u8.push(255);
                }
            }
            queue.write_texture(
                brdf_tex.as_image_copy(),
                &lut_u8,
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(BRDF_LUT_SIZE * 4),
                    rows_per_image: Some(BRDF_LUT_SIZE),
                },
                brdf_tex.size(),
            );
        }
        let brdf_view = brdf_tex.create_view(&Default::default());

        let env_tex = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria GGX prefiltered HDR specular cubemap"),
            size: wgpu::Extent3d {
                width: ENV_CUBE_SIZE,
                height: ENV_CUBE_SIZE,
                depth_or_array_layers: 6,
            },
            mip_level_count: ENV_MIP_COUNT,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format,
            usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
            view_formats: &[],
        });
        let env_view = env_tex.create_view(&wgpu::TextureViewDescriptor {
            label: Some("Tria GGX specular cubemap view"),
            dimension: Some(wgpu::TextureViewDimension::Cube),
            base_array_layer: 0,
            array_layer_count: Some(6),
            ..Default::default()
        });
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria IBL sampler"),
            address_mode_u: wgpu::AddressMode::ClampToEdge,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
            address_mode_w: wgpu::AddressMode::ClampToEdge,
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            mipmap_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });

        let mut ibl = Self {
            _brdf_tex: brdf_tex,
            brdf_view,
            _env_tex: env_tex,
            env_view,
            sampler,
            hdr_filterable,
            last_env_hash: 0,
        };
        let default_ibl = IblData::procedural_studio(1.0);
        ibl.update(queue, Some(&default_ibl));
        ibl
    }

    pub fn update(&mut self, queue: &Queue, env: Option<&IblData>) {
        let Some(ibl) = env else {
            return;
        };
        let hash = hash_env(&ibl.map);
        if hash == self.last_env_hash {
            return;
        }
        self.last_env_hash = hash;

        // Per-mip GGX importance sample budgets (mip 0 is sharp mirror, higher mips are smaller).
        const MIP_SAMPLES: [u32; ENV_MIP_COUNT as usize] = [1, 32, 48, 64, 64];

        for mip in 0..ENV_MIP_COUNT {
            let size = (ENV_CUBE_SIZE >> mip).max(1);
            let roughness = mip as f32 / (ENV_MIP_COUNT - 1) as f32;
            let samples = MIP_SAMPLES[mip as usize];
            let texels = (size * size) as usize;

            for face in 0..6u32 {
                if self.hdr_filterable {
                    let mut half = Vec::with_capacity(texels * 4);
                    for y in 0..size {
                        let t = ((y as f32 + 0.5) / size as f32) * 2.0 - 1.0;
                        for x in 0..size {
                            let s = ((x as f32 + 0.5) / size as f32) * 2.0 - 1.0;
                            let dir = cube_face_direction(face, s, t);
                            let rgb = prefilter_env_ggx(&ibl.map, dir, roughness, samples);
                            half.push(f32_to_f16(rgb[0]));
                            half.push(f32_to_f16(rgb[1]));
                            half.push(f32_to_f16(rgb[2]));
                            half.push(f32_to_f16(1.0));
                        }
                    }
                    queue.write_texture(
                        wgpu::TexelCopyTextureInfo {
                            texture: &self._env_tex,
                            mip_level: mip,
                            origin: wgpu::Origin3d {
                                x: 0,
                                y: 0,
                                z: face,
                            },
                            aspect: wgpu::TextureAspect::All,
                        },
                        bytemuck::cast_slice(&half),
                        wgpu::TexelCopyBufferLayout {
                            offset: 0,
                            bytes_per_row: Some(size * 8),
                            rows_per_image: Some(size),
                        },
                        wgpu::Extent3d {
                            width: size,
                            height: size,
                            depth_or_array_layers: 1,
                        },
                    );
                } else {
                    let mut ldr = Vec::with_capacity(texels * 4);
                    for y in 0..size {
                        let t = ((y as f32 + 0.5) / size as f32) * 2.0 - 1.0;
                        for x in 0..size {
                            let s = ((x as f32 + 0.5) / size as f32) * 2.0 - 1.0;
                            let dir = cube_face_direction(face, s, t);
                            let rgb = prefilter_env_ggx(&ibl.map, dir, roughness, samples);
                            ldr.push((rgb[0].clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                            ldr.push((rgb[1].clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                            ldr.push((rgb[2].clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                            ldr.push(255);
                        }
                    }
                    queue.write_texture(
                        wgpu::TexelCopyTextureInfo {
                            texture: &self._env_tex,
                            mip_level: mip,
                            origin: wgpu::Origin3d {
                                x: 0,
                                y: 0,
                                z: face,
                            },
                            aspect: wgpu::TextureAspect::All,
                        },
                        &ldr,
                        wgpu::TexelCopyBufferLayout {
                            offset: 0,
                            bytes_per_row: Some(size * 4),
                            rows_per_image: Some(size),
                        },
                        wgpu::Extent3d {
                            width: size,
                            height: size,
                            depth_or_array_layers: 1,
                        },
                    );
                }
            }
        }
    }
}

fn sample_source_dir(map: &EnvironmentMap, dir: [f32; 3]) -> [f32; 3] {
    match map {
        EnvironmentMap::ProceduralSky {
            zenith,
            horizon,
            ground,
        } => {
            let y = dir[1].clamp(-1.0, 1.0);
            if y >= 0.0 {
                let t = y.powf(0.6);
                std::array::from_fn(|k| horizon[k] * (1.0 - t) + zenith[k] * t)
            } else {
                let t = (-y).powf(0.6);
                std::array::from_fn(|k| horizon[k] * (1.0 - t) + ground[k] * t)
            }
        }
        EnvironmentMap::EquirectangularHdr {
            width,
            height,
            data,
        } => {
            if *width == 0 || *height == 0 {
                return [0.0; 3];
            }
            let u = (dir[2].atan2(dir[0]) / TAU).rem_euclid(1.0);
            let v = (dir[1].clamp(-1.0, 1.0).acos() / PI).clamp(0.0, 1.0);
            let w = *width as usize;
            let h = *height as usize;
            let fx = u * w as f32 - 0.5;
            let fy = v * h as f32 - 0.5;
            let x0 = fx.floor() as isize;
            let y0 = fy.floor() as isize;
            let tx = fx - x0 as f32;
            let ty = fy - y0 as f32;
            let ix0 = x0.rem_euclid(w as isize) as usize;
            let ix1 = (x0 + 1).rem_euclid(w as isize) as usize;
            let iy0 = y0.clamp(0, h as isize - 1) as usize;
            let iy1 = (y0 + 1).clamp(0, h as isize - 1) as usize;
            let fetch = |x: usize, y: usize| -> [f32; 3] {
                let off = 3 * (y * w + x);
                if off + 2 < data.len() {
                    [data[off], data[off + 1], data[off + 2]]
                } else {
                    [0.0; 3]
                }
            };
            let c00 = fetch(ix0, iy0);
            let c10 = fetch(ix1, iy0);
            let c01 = fetch(ix0, iy1);
            let c11 = fetch(ix1, iy1);
            std::array::from_fn(|k| {
                let top = c00[k] * (1.0 - tx) + c10[k] * tx;
                let bot = c01[k] * (1.0 - tx) + c11[k] * tx;
                top * (1.0 - ty) + bot * ty
            })
        }
    }
}

fn hash_env(map: &EnvironmentMap) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    let mut mix = |bytes: &[u8]| {
        for &b in bytes {
            h ^= u64::from(b);
            h = h.wrapping_mul(0x0100_0000_01b3);
        }
    };
    match map {
        EnvironmentMap::ProceduralSky {
            zenith,
            horizon,
            ground,
        } => {
            mix(&[1]);
            for arr in [zenith, horizon, ground] {
                for &v in arr {
                    mix(&v.to_bits().to_le_bytes());
                }
            }
        }
        EnvironmentMap::EquirectangularHdr {
            width,
            height,
            data,
        } => {
            mix(&[2]);
            mix(&width.to_le_bytes());
            mix(&height.to_le_bytes());
            mix(&(data.len() as u64).to_le_bytes());
            // Sample stride across HDR buffer for fast deterministic cache invalidation
            let step = (data.len() / 64).max(1);
            for v in data.iter().step_by(step) {
                mix(&v.to_bits().to_le_bytes());
            }
        }
    }
    h
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cube_face_edges_are_seamless_across_all_twelve_shared_borders() {
        type FaceUv = (u32, f32, f32);
        let edges: [(FaceUv, FaceUv); 12] = [
            ((0, 1.0, 0.25), (5, -1.0, 0.25)),   // +X right <-> -Z left
            ((0, -1.0, -0.35), (4, 1.0, -0.35)), // +X left  <-> +Z right
            ((0, 0.4, -1.0), (2, 1.0, -0.4)),    // +X top   <-> +Y right
            ((0, 0.4, 1.0), (3, 1.0, 0.4)),      // +X bot   <-> -Y right
            ((1, 1.0, -0.2), (4, -1.0, -0.2)),   // -X right <-> +Z left
            ((1, -1.0, 0.6), (5, 1.0, 0.6)),     // -X left  <-> -Z right
            ((1, -0.3, -1.0), (2, -1.0, -0.3)),  // -X top   <-> +Y left
            ((1, -0.3, 1.0), (3, -1.0, 0.3)),    // -X bot   <-> -Y left
            ((4, 0.5, -1.0), (2, 0.5, 1.0)),     // +Z top   <-> +Y bottom
            ((4, 0.5, 1.0), (3, 0.5, -1.0)),     // +Z bot   <-> -Y top
            ((5, 0.5, -1.0), (2, -0.5, -1.0)),   // -Z top   <-> +Y top
            ((5, 0.5, 1.0), (3, -0.5, 1.0)),     // -Z bot   <-> -Y bottom
        ];
        for ((f0, s0, t0), (f1, s1, t1)) in edges {
            let a = cube_face_direction(f0, s0, t0);
            let b = cube_face_direction(f1, s1, t1);
            let d = dot3(a, b);
            assert!(
                d > 0.9999,
                "cubemap seam mismatch face {f0}({s0},{t0})={a:?} vs face {f1}({s1},{t1})={b:?} (dot={d})"
            );
        }
    }

    #[test]
    fn ggx_prefilter_preserves_constant_radiance_and_matches_high_sample_reference() {
        let constant = EnvironmentMap::ProceduralSky {
            zenith: [1.5, 0.75, 0.25],
            horizon: [1.5, 0.75, 0.25],
            ground: [1.5, 0.75, 0.25],
        };
        for face in 0..6u32 {
            let dir = cube_face_direction(face, 0.2, -0.3);
            for mip in 0..ENV_MIP_COUNT {
                let rough = mip as f32 / (ENV_MIP_COUNT - 1) as f32;
                let c = prefilter_env_ggx(&constant, dir, rough, 64);
                for (got, exp) in c.iter().zip([1.5, 0.75, 0.25]) {
                    assert!(
                        (got - exp).abs() < 1e-4,
                        "constant energy drift face={face} mip={mip}: got={got}, exp={exp}"
                    );
                }
            }
        }

        // Compare production 64-sample GGX prefilter against 2048-sample analytical MC reference
        let sky = EnvironmentMap::ProceduralSky {
            zenith: [0.35, 0.65, 1.4],
            horizon: [1.1, 0.85, 0.6],
            ground: [0.12, 0.10, 0.09],
        };
        let test_dir = normalize3([0.3, 0.8, -0.5]);
        let fast = prefilter_env_ggx(&sky, test_dir, 0.5, 64);
        let reference = prefilter_env_ggx(&sky, test_dir, 0.5, 2048);
        for (a, b) in fast.iter().zip(reference.iter()) {
            assert!(
                (a - b).abs() < 0.02,
                "GGX prefilter diverged from 2048-sample reference: fast={fast:?} vs ref={reference:?}"
            );
        }

        // Roughness blur monotonically narrows zenith-to-ground contrast
        let zenith_sharp = prefilter_env_ggx(&sky, [0.0, 1.0, 0.0], 0.0, 1)[2];
        let ground_sharp = prefilter_env_ggx(&sky, [0.0, -1.0, 0.0], 0.0, 1)[2];
        let zenith_rough = prefilter_env_ggx(&sky, [0.0, 1.0, 0.0], 1.0, 64)[2];
        let ground_rough = prefilter_env_ggx(&sky, [0.0, -1.0, 0.0], 1.0, 64)[2];
        assert!(
            (zenith_rough - ground_rough).abs() < (zenith_sharp - ground_sharp).abs(),
            "roughness=1.0 must attenuate zenith/ground contrast"
        );
    }
}
