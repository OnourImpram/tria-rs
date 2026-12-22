//! Split-sum IBL resources: 128x128 GGX BRDF integration LUT and prefiltered equirectangular
//! mip pyramid generated from `EnvironmentMap::ProceduralSky` or `EnvironmentMap::EquirectangularHdr`.
use std::f32::consts::{PI, TAU};

use tria_render::{EnvironmentMap, IblData};
use wgpu::{Device, Queue, Texture, TextureFormat, TextureUsages, TextureView};

const BRDF_LUT_SIZE: u32 = 128;
const ENV_BASE_W: u32 = 128;
const ENV_BASE_H: u32 = 64;
pub(crate) const ENV_MIP_COUNT: u32 = 6; // 128x64 -> 64x32 -> 32x16 -> 16x8 -> 8x4 -> 4x2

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

/// GPU split-sum IBL texture assets (BRDF LUT + prefiltered equirectangular mip pyramid).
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
            label: Some("Tria prefiltered HDR environment"),
            size: wgpu::Extent3d {
                width: ENV_BASE_W,
                height: ENV_BASE_H,
                depth_or_array_layers: 1,
            },
            mip_level_count: ENV_MIP_COUNT,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format,
            usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
            view_formats: &[],
        });
        let env_view = env_tex.create_view(&Default::default());
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria IBL sampler"),
            address_mode_u: wgpu::AddressMode::Repeat,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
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

        // Build base equirectangular linear RGB float buffer (ENV_BASE_W x ENV_BASE_H)
        let mut cur_w = ENV_BASE_W as usize;
        let mut cur_h = ENV_BASE_H as usize;
        let mut cur = vec![[0.0_f32; 3]; cur_w * cur_h];
        for y in 0..cur_h {
            let theta = ((y as f32 + 0.5) / cur_h as f32) * PI;
            let sin_t = theta.sin();
            let cos_t = theta.cos();
            for x in 0..cur_w {
                let phi = ((x as f32 + 0.5) / cur_w as f32) * TAU;
                let dir = [sin_t * phi.cos(), cos_t, sin_t * phi.sin()];
                cur[y * cur_w + x] = sample_source(
                    &ibl.map,
                    dir,
                    (x as f32 + 0.5) / cur_w as f32,
                    (y as f32 + 0.5) / cur_h as f32,
                );
            }
        }

        // Upload mip pyramid (successive box + angular prefilter blur for higher roughness mips)
        for mip in 0..ENV_MIP_COUNT {
            if self.hdr_filterable {
                let mut half = Vec::with_capacity(cur_w * cur_h * 4);
                for rgb in &cur {
                    half.push(f32_to_f16(rgb[0]));
                    half.push(f32_to_f16(rgb[1]));
                    half.push(f32_to_f16(rgb[2]));
                    half.push(f32_to_f16(1.0));
                }
                queue.write_texture(
                    wgpu::TexelCopyTextureInfo {
                        texture: &self._env_tex,
                        mip_level: mip,
                        origin: wgpu::Origin3d::ZERO,
                        aspect: wgpu::TextureAspect::All,
                    },
                    bytemuck::cast_slice(&half),
                    wgpu::TexelCopyBufferLayout {
                        offset: 0,
                        bytes_per_row: Some((cur_w as u32) * 8),
                        rows_per_image: Some(cur_h as u32),
                    },
                    wgpu::Extent3d {
                        width: cur_w as u32,
                        height: cur_h as u32,
                        depth_or_array_layers: 1,
                    },
                );
            } else {
                let mut ldr = Vec::with_capacity(cur_w * cur_h * 4);
                for rgb in &cur {
                    ldr.push((rgb[0].clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                    ldr.push((rgb[1].clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                    ldr.push((rgb[2].clamp(0.0, 1.0) * 255.0 + 0.5) as u8);
                    ldr.push(255);
                }
                queue.write_texture(
                    wgpu::TexelCopyTextureInfo {
                        texture: &self._env_tex,
                        mip_level: mip,
                        origin: wgpu::Origin3d::ZERO,
                        aspect: wgpu::TextureAspect::All,
                    },
                    &ldr,
                    wgpu::TexelCopyBufferLayout {
                        offset: 0,
                        bytes_per_row: Some((cur_w as u32) * 4),
                        rows_per_image: Some(cur_h as u32),
                    },
                    wgpu::Extent3d {
                        width: cur_w as u32,
                        height: cur_h as u32,
                        depth_or_array_layers: 1,
                    },
                );
            }
            if mip + 1 < ENV_MIP_COUNT {
                let next_w = (cur_w / 2).max(1);
                let next_h = (cur_h / 2).max(1);
                let mut next = vec![[0.0_f32; 3]; next_w * next_h];
                for y in 0..next_h {
                    let y0 = (y * 2).min(cur_h - 1);
                    let y1 = (y * 2 + 1).min(cur_h - 1);
                    for x in 0..next_w {
                        let x0 = (x * 2) % cur_w;
                        let x1 = (x * 2 + 1) % cur_w;
                        let xm = (x0 + cur_w - 1) % cur_w;
                        let xp = (x1 + 1) % cur_w;
                        let mut sum = [0.0_f32; 3];
                        for sy in [y0, y1] {
                            for (sx, weight) in [(xm, 0.125), (x0, 0.375), (x1, 0.375), (xp, 0.125)]
                            {
                                let p = cur[sy * cur_w + sx];
                                sum[0] += p[0] * weight * 0.5;
                                sum[1] += p[1] * weight * 0.5;
                                sum[2] += p[2] * weight * 0.5;
                            }
                        }
                        next[y * next_w + x] = sum;
                    }
                }
                cur_w = next_w;
                cur_h = next_h;
                cur = next;
            }
        }
    }
}

fn sample_source(map: &EnvironmentMap, dir: [f32; 3], u: f32, v: f32) -> [f32; 3] {
    match map {
        EnvironmentMap::ProceduralSky {
            zenith,
            horizon,
            ground,
        } => {
            let y = dir[1];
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
            let x = ((u * *width as f32).floor() as u32).min(width.saturating_sub(1)) as usize;
            let y = ((v * *height as f32).floor() as u32).min(height.saturating_sub(1)) as usize;
            let off = 3 * (y * (*width as usize) + x);
            if off + 2 < data.len() {
                [data[off], data[off + 1], data[off + 2]]
            } else {
                [0.0; 3]
            }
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
