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

// Native strict trust is distinct from the legacy FNV source cache. A
// source tuple identifies immutable decoded texels, not queued GPU writes.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct HdrSourceKey {
    width: u32,
    height: u32,
    revision: u64,
}

#[cfg(not(target_arch = "wasm32"))]
impl HdrSourceKey {
    fn from_map(map: &EnvironmentMap) -> Option<Self> {
        let EnvironmentMap::EquirectangularHdr {
            width,
            height,
            data,
        } = map
        else {
            return None;
        };
        Some(Self {
            width: *width,
            height: *height,
            revision: data.revision(),
        })
    }
}

#[cfg(not(target_arch = "wasm32"))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum CubeTrust {
    Legacy,
    Trusted(HdrSourceKey),
    PendingStrict { key: HdrSourceKey, hash: u64 },
    PendingOrdinary { hash: u64 },
    Uncertain,
}

#[cfg(not(target_arch = "wasm32"))]
impl CubeTrust {
    // A pending write at the beginning of a different frame was never
    // certified by its originating submission.
    fn begin_frame(&mut self) {
        if matches!(
            self,
            Self::PendingStrict { .. } | Self::PendingOrdinary { .. }
        ) {
            *self = Self::Uncertain;
        }
    }
    fn invalidate(&mut self) {
        if *self != Self::Legacy {
            *self = Self::Uncertain;
        }
    }
    fn force_ordinary(self, requested: Option<HdrSourceKey>) -> bool {
        match self {
            Self::Legacy => false,
            Self::Trusted(key) => requested != Some(key),
            Self::PendingStrict { .. } | Self::PendingOrdinary { .. } | Self::Uncertain => true,
        }
    }
    fn commit(&mut self, legacy_hash: &mut u64) {
        match *self {
            Self::PendingStrict { key, hash } => {
                *legacy_hash = hash;
                *self = Self::Trusted(key);
            }
            Self::PendingOrdinary { hash } => {
                *legacy_hash = hash;
                *self = Self::Legacy;
            }
            _ => {}
        }
    }
}

// Per-invocation private data. No public uniform layout or persistent yaw.
// The native source fields are not present in the Web build.
pub(crate) struct LightingYawPlan {
    params: (u32, f32, f32),
    #[cfg(not(target_arch = "wasm32"))]
    key: HdrSourceKey,
    #[cfg(not(target_arch = "wasm32"))]
    cube: Option<EnvironmentCube>,
}

impl LightingYawPlan {
    pub(crate) fn write_uniform(&self, uniform: &mut crate::gpu_types_v5::IblUniformV5) {
        let (mode, cos, sin) = self.params;
        if mode != 0 {
            uniform.flags[3] = mode;
            uniform.sh[0][3] = cos;
            uniform.sh[1][3] = sin;
        }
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
    #[cfg(not(target_arch = "wasm32"))]
    yaw_trust: CubeTrust,
    #[cfg(not(target_arch = "wasm32"))]
    yaw_validated_source: Option<HdrSourceKey>,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) r85_uploads: Vec<(u32, u32, usize)>,
    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) r85_abort_after_upload: bool,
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
        // Red scales the reflectance, green is added.
        let table = split_sum_table(BRDF_LUT_SIZE as usize);
        queue.write_texture(
            brdf_tex.as_image_copy(),
            &encode(
                table.into_iter().map(|[s, b]| [s, b, 0.0, 1.0]),
                hdr_filterable,
            ),
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(BRDF_LUT_SIZE * if hdr_filterable { 8 } else { 4 }),
                rows_per_image: Some(BRDF_LUT_SIZE),
            },
            brdf_tex.size(),
        );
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

        let mut ibl = Self {
            _brdf_tex: brdf_tex,
            brdf_view,
            _env_tex: env_tex,
            env_view,
            sampler,
            hdr_filterable,
            last_env_hash: 0,
            #[cfg(not(target_arch = "wasm32"))]
            yaw_trust: CubeTrust::Legacy,
            #[cfg(not(target_arch = "wasm32"))]
            yaw_validated_source: None,
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r85_uploads: Vec::new(),
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r85_abort_after_upload: false,
        };
        let default_ibl = IblData::procedural_studio(1.0);
        ibl.update(queue, Some(&default_ibl));
        ibl
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn check_yaw_source(
        &self,
        ibl: &IblData,
    ) -> Result<HdrSourceKey, crate::GpuEnvironmentLightingYawError> {
        use crate::GpuEnvironmentLightingYawError as E;
        let EnvironmentMap::EquirectangularHdr {
            width,
            height,
            data,
        } = &ibl.map
        else {
            return Err(E::InvalidSource);
        };
        let pixels = u64::from(*width) * u64::from(*height);
        if pixels == 0
            || pixels > 16 * 1024 * 1024
            || pixels * 3 != data.len() as u64
            || !ibl.intensity.is_finite()
            || ibl.intensity < 0.0
            || !ibl.sh9.intensity.is_finite()
            || ibl.sh9.intensity < 0.0
        {
            return Err(E::InvalidSource);
        }
        let mut sums = [0.0_f64; 3];
        for band in ibl.sh9.sh_coefficients {
            for (sum, value) in sums.iter_mut().zip(band) {
                if !value.is_finite() {
                    return Err(E::InvalidSource);
                }
                *sum += f64::from(value).abs();
            }
        }
        let key = HdrSourceKey {
            width: *width,
            height: *height,
            revision: data.revision(),
        };
        let mut range_exceeded = ibl.intensity > 4.0 || sums.into_iter().any(|v| v > 1024.0);
        // SharedBuffer::validate_once is the ordinary generic finite check
        // and cannot certify this stricter range. Cache only our own exact
        // immutable revision + shape after an admitted scan.
        if self.yaw_validated_source != Some(key) {
            for &value in data.iter() {
                if !value.is_finite() || value < 0.0 {
                    return Err(E::InvalidSource);
                }
                range_exceeded |= value > 256.0;
            }
        }
        if range_exceeded {
            return Err(E::SourceRange);
        }
        Ok(key)
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn prepare_yaw(
        &mut self,
        ibl: &IblData,
        key: HdrSourceKey,
        params: (u32, f32, f32),
    ) -> Result<LightingYawPlan, crate::GpuEnvironmentLightingYawError> {
        use crate::GpuEnvironmentLightingYawError as E;
        // No queue writes or trust publication during preflight. The strict
        // cap is in addition to the normal source validation.
        if !self.hdr_filterable || HdrSourceKey::from_map(&ibl.map) != Some(key) {
            return Err(E::InvalidSource);
        }
        let cube = if self.yaw_trust == CubeTrust::Trusted(key) {
            None
        } else {
            let cube = EnvironmentCube::new(&ibl.map);
            // Inspect every generated texel before enqueuing any of the
            // five levels, including represented binary16 finiteness.
            for level in 0..EnvironmentCube::LEVELS {
                for texel in cube.level(level) {
                    if texel
                        .iter()
                        .any(|&v| !(0.0..=65504.0).contains(&v) || f32_to_f16(v) & 0x7c00 == 0x7c00)
                    {
                        return Err(E::SourceRange);
                    }
                }
            }
            Some(cube)
        };
        self.yaw_validated_source = Some(key);
        Ok(LightingYawPlan { params, key, cube })
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn update_yaw(
        &mut self,
        queue: &Queue,
        ibl: &IblData,
        plan: &LightingYawPlan,
    ) -> Result<(), crate::GpuError> {
        if HdrSourceKey::from_map(&ibl.map) != Some(plan.key) {
            return Err(crate::GpuError::InvalidFrame(
                "IBL yaw source plan mismatch",
            ));
        }
        if let Some(cube) = &plan.cube {
            self.yaw_trust = CubeTrust::PendingStrict {
                key: plan.key,
                hash: hash_env(&ibl.map),
            };
            self.upload_cube(queue, cube);
        } else if self.yaw_trust != CubeTrust::Trusted(plan.key) {
            return Err(crate::GpuError::InvalidFrame(
                "IBL yaw trusted plan mismatch",
            ));
        }
        Ok(())
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn begin_yaw_frame(&mut self) {
        self.yaw_trust.begin_frame();
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_yaw_trust(&mut self) {
        self.yaw_trust.invalidate();
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn pending_ordinary_recovery(&self) -> bool {
        matches!(self.yaw_trust, CubeTrust::PendingOrdinary { .. })
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_yaw_upload(&mut self) {
        self.yaw_trust.commit(&mut self.last_env_hash);
    }

    pub fn update(&mut self, queue: &Queue, env: Option<&IblData>) {
        let Some(ibl) = env else {
            return;
        };
        let hash = hash_env(&ibl.map);
        #[cfg(not(target_arch = "wasm32"))]
        let force_refresh = self
            .yaw_trust
            .force_ordinary(HdrSourceKey::from_map(&ibl.map));
        #[cfg(target_arch = "wasm32")]
        let force_refresh = false;
        if hash == self.last_env_hash && !force_refresh {
            return;
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.yaw_trust != CubeTrust::Legacy {
            // An ordinary real upload replaces the tracked strict source.
            // If its originating frame aborts, this write is not reusable.
            self.yaw_trust = CubeTrust::PendingOrdinary { hash };
        } else {
            self.last_env_hash = hash;
        }
        #[cfg(target_arch = "wasm32")]
        {
            self.last_env_hash = hash;
        }

        let cube = EnvironmentCube::new(&ibl.map);
        self.upload_cube(queue, &cube);
    }

    fn upload_cube(&mut self, queue: &Queue, cube: &EnvironmentCube) {
        for mip in 0..ENV_MIP_COUNT {
            let size = EnvironmentCube::size(mip as usize) as u32;
            let texels = cube.level(mip as usize).iter().copied();
            let encoded = encode(texels, self.hdr_filterable);
            queue.write_texture(
                wgpu::TexelCopyTextureInfo {
                    texture: &self._env_tex,
                    mip_level: mip,
                    origin: wgpu::Origin3d::ZERO,
                    aspect: wgpu::TextureAspect::All,
                },
                &encoded,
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
            #[cfg(all(test, not(target_arch = "wasm32")))]
            self.r85_uploads.push((mip, size, encoded.len()));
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

// Pure state transition witness; actual queue uploads and target behavior
// are independently exercised by the frozen R85 native ignored fixtures.
#[cfg(all(test, not(target_arch = "wasm32")))]
#[test]
fn r85_strict_ibl_trust_requires_originating_completed_write() {
    let a = HdrSourceKey {
        width: 32,
        height: 16,
        revision: 1,
    };
    let b = HdrSourceKey {
        width: 16,
        height: 32,
        revision: 1,
    };
    let mut trust = CubeTrust::Legacy;
    let mut hash = 7;
    trust.invalidate();
    assert_eq!(trust, CubeTrust::Legacy);
    assert!(!trust.force_ordinary(Some(a)));
    trust = CubeTrust::PendingStrict { key: a, hash: 11 };
    trust.begin_frame();
    assert_eq!(trust, CubeTrust::Uncertain);
    trust.commit(&mut hash);
    assert_eq!(hash, 7);
    assert!(trust.force_ordinary(Some(a)));
    trust = CubeTrust::PendingStrict { key: a, hash: 11 };
    trust.commit(&mut hash);
    assert_eq!((trust, hash), (CubeTrust::Trusted(a), 11));
    assert!(!trust.force_ordinary(Some(a)));
    assert!(trust.force_ordinary(Some(b)));
    assert!(trust.force_ordinary(None));
    trust.invalidate();
    assert_eq!(trust, CubeTrust::Uncertain);
    trust = CubeTrust::PendingOrdinary { hash: 13 };
    trust.begin_frame();
    assert_eq!(trust, CubeTrust::Uncertain);
    assert_eq!(hash, 11);
    trust = CubeTrust::PendingOrdinary { hash: 13 };
    trust.commit(&mut hash);
    assert_eq!((trust, hash), (CubeTrust::Legacy, 13));
}
