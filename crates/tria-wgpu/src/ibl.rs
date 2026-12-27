//! Split-sum IBL textures: the BRDF table and the blurred environment that `tria-render`
//! computes for both renderers.
use tria_render::{EnvironmentCube, EnvironmentMap, IblData, split_sum_table};
use wgpu::{Device, Queue, Texture, TextureFormat, TextureUsages, TextureView};

const BRDF_LUT_SIZE: u32 = 128;
/// Number of mip levels in the prefiltered specular cubemap (`64 -> 32 -> 16 -> 8 -> 4`).
pub(crate) const ENV_MIP_COUNT: u32 = EnvironmentCube::LEVELS as u32;

/// Converts an `f32` to IEEE-754 binary16 (half-float) bits without external dependencies.
pub(crate) fn f32_to_f16(value: f32) -> u16 {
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

/// Texels in the bytes of the texture format.
fn encode(texels: impl Iterator<Item = [f32; 4]>, hdr: bool) -> Vec<u8> {
    let rgba = texels.flatten();
    if hdr {
        rgba.flat_map(|v| f32_to_f16(v).to_le_bytes()).collect()
    } else {
        rgba.map(|v| (v.clamp(0.0, 1.0) * 255.0 + 0.5) as u8)
            .collect()
    }
}

/// GPU split-sum IBL texture assets (BRDF LUT + 6-face GGX prefiltered specular cubemap).
pub(crate) struct IblGpu {
    brdf_tex: Texture,
    pub brdf_view: TextureView,
    env_tex: Texture,
    pub env_view: TextureView,
    pub sampler: wgpu::Sampler,
    hdr_filterable: bool,
    last_env_hash: Option<u64>,
}

impl IblGpu {
    pub fn new(device: &Device, hdr_filterable: bool) -> Self {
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
        let brdf_view = brdf_tex.create_view(&Default::default());

        let env_tex = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria GGX prefiltered HDR specular cubemap"),
            size: wgpu::Extent3d {
                width: EnvironmentCube::size(0) as u32,
                height: EnvironmentCube::size(0) as u32,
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

        // Both are filled by the first frame with an environment. No other reads them.
        Self {
            brdf_tex,
            brdf_view,
            env_tex,
            env_view,
            sampler,
            hdr_filterable,
            last_env_hash: None,
        }
    }

    fn fill_brdf_table(&self, queue: &Queue) {
        // Red scales the reflectance, green is added.
        let table = split_sum_table(BRDF_LUT_SIZE as usize);
        queue.write_texture(
            self.brdf_tex.as_image_copy(),
            &encode(
                table.into_iter().map(|[s, b]| [s, b, 0.0, 1.0]),
                self.hdr_filterable,
            ),
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(BRDF_LUT_SIZE * if self.hdr_filterable { 8 } else { 4 }),
                rows_per_image: Some(BRDF_LUT_SIZE),
            },
            self.brdf_tex.size(),
        );
    }

    /// Fills both again before the next frame that reads them. After a fault nobody knows what of
    /// the last writes arrived.
    pub fn forget(&mut self) {
        self.last_env_hash = None;
    }

    /// As if the writes had failed.
    #[cfg(test)]
    pub fn blank(&self, queue: &Queue) {
        let texel = if self.hdr_filterable { 8 } else { 4 };
        for (texture, levels) in [(&self.brdf_tex, 1), (&self.env_tex, ENV_MIP_COUNT)] {
            for level in 0..levels {
                let mut size = texture.size();
                size.width >>= level;
                size.height >>= level;
                let bytes = size.width * size.height * size.depth_or_array_layers * texel;
                let mut target = texture.as_image_copy();
                target.mip_level = level;
                let layout = wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(size.width * texel),
                    rows_per_image: Some(size.height),
                };
                queue.write_texture(target, &vec![0; bytes as usize], layout, size);
            }
        }
    }

    pub fn update(&mut self, queue: &Queue, env: Option<&IblData>) {
        let Some(ibl) = env else {
            return;
        };
        let hash = hash_env(&ibl.map);
        if self.last_env_hash == Some(hash) {
            return;
        }
        if self.last_env_hash.is_none() {
            self.fill_brdf_table(queue);
        }
        self.last_env_hash = Some(hash);

        let cube = EnvironmentCube::new(&ibl.map);
        for mip in 0..ENV_MIP_COUNT {
            let size = EnvironmentCube::size(mip as usize) as u32;
            let texels = cube.level(mip as usize).iter().copied();
            queue.write_texture(
                wgpu::TexelCopyTextureInfo {
                    texture: &self.env_tex,
                    mip_level: mip,
                    origin: wgpu::Origin3d::ZERO,
                    aspect: wgpu::TextureAspect::All,
                },
                &encode(texels, self.hdr_filterable),
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(size * if self.hdr_filterable { 8 } else { 4 }),
                    rows_per_image: Some(size),
                },
                wgpu::Extent3d {
                    width: size,
                    height: size,
                    depth_or_array_layers: 6,
                },
            );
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
            // The revision changes with every edit, so two maps that agree on some
            // texels can no longer be mistaken for each other.
            mix(&data.revision().to_le_bytes());
        }
    }
    h
}
