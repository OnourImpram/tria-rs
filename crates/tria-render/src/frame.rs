//! Compile a mutable scene and typed resources into owned draw records.
use crate::error::{Span, check};
use crate::{
    ClipCaps, ClipPlane, EnvironmentLighting, FieldIssue, FrameError, Handle, LightingRig,
    SharedBuffer, Store, SubtreeCloneError, TextureTransform, ToneMapMode, WorldExtractError,
    world_clip::{self, KeptRay},
};
use std::{
    collections::{HashMap, HashSet},
    ops::Range,
    sync::{Arc, Mutex, PoisonError},
};
use tria_geometry::{Aabb, BoundsBvh, MeshBvh, MeshData, MeshHit, Ray, Topology};
use tria_math::{Mat4, Vec3};
use tria_scene::{NodeId, NodeMap, Scene, SceneError, SceneRevision, WorldNode};

use crate::culling::{
    CasterVolume, ViewVolume, WorldBounds, fitted_slack, posed_bounds,
    transparency_bounds_reuse_culling, transparency_pose_bounds,
};
use crate::flat::{self, LineStyle, PointStyle, SizeUnit};
use crate::instances::{InstanceBatch, InstanceSet, tinted};
use crate::raster::extract_perspective;
use crate::splat_cloud::SplatCloudBatch;
use crate::still::{self, Still};

/// UV edge handling per texture axis. Filtering addresses each texel separately.
#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
pub enum AddressMode {
    /// Wrap at integral coordinates.
    #[default]
    Repeat,
    /// Reflect alternating tiles at their boundary.
    MirrorRepeat,
    /// Extend the closest edge texel.
    ClampToEdge,
}
impl AddressMode {
    fn wrapped(self, t: f32) -> f32 {
        match self {
            Self::Repeat => t.rem_euclid(1.),
            Self::MirrorRepeat => 1. - (t.rem_euclid(2.) - 1.).abs(),
            Self::ClampToEdge => t.clamp(0., 1.),
        }
    }
    fn coord(self, t: f32, n: u32) -> f32 {
        self.wrapped(t) * n as f32 - 0.5
    }
    fn nearest(self, t: f32, n: u32) -> usize {
        // Keep a negative fractional coordinate negative until its integer texel
        // has been selected. rem_euclid(1.0) can round -epsilon up to 1.0,
        // which modulo-addresses the *first* texel instead of the last.
        let n = i64::from(n);
        let t = f64::from(t);
        (match self {
            Self::Repeat => ((t.fract() * n as f64).floor() as i64).rem_euclid(n),
            Self::MirrorRepeat => {
                let v = t.abs() % 2.0;
                let v = if v > 1.0 { 2.0 - v } else { v };
                ((v * n as f64).floor() as i64).clamp(0, n - 1)
            }
            Self::ClampToEdge => ((t.clamp(0., 1.) * n as f64).floor() as i64).clamp(0, n - 1),
        }) as usize
    }
    fn index(self, i: i32, n: u32) -> usize {
        (match self {
            Self::Repeat => i.rem_euclid(n as i32),
            _ => i.clamp(0, n as i32 - 1),
        }) as usize
    }
}

/// Sampling policy used by all material slots that refer to a texture.
#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
pub enum TextureFilter {
    /// Bilinear CPU sampling by default; opt-in CPU mip sampling is available.
    /// The GPU uses its existing linear, mipmapped sampler.
    #[default]
    Linear,
    /// Exact closest texel. Both backends default to mip level zero (intentional
    /// pixel-art behavior); native CPU triangle surfaces may explicitly opt into
    /// nearest-mip minification. The GPU does not use anisotropic filtering
    /// for this mode and retains level-zero sampling.
    Nearest,
}

/// Color encoding of texel RGB channels stored in a [`Texture`].
#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
pub enum ColorSpace {
    /// sRGB-encoded RGB with linear alpha (base color and emissive textures).
    #[default]
    Srgb,
    /// Linear RGB and linear alpha (normal, metallic-roughness, and occlusion textures).
    Linear,
}

/// Block-compressed GPU texture format carried directly without RGBA8 CPU expansion.
#[derive(Clone, Copy, Debug, Hash, PartialEq, Eq)]
pub enum CompressedFormat {
    /// 4x4 block-compressed BC7 linear RGBA (`16` bytes per block).
    Bc7RgbaUnorm,
    /// 4x4 block-compressed BC7 sRGB RGBA (`16` bytes per block).
    Bc7RgbaUnormSrgb,
    /// 4x4 block-compressed ETC2 linear RGBA8 (`16` bytes per block).
    Etc2Rgba8Unorm,
    /// 4x4 block-compressed ETC2 sRGB RGBA8 (`16` bytes per block).
    Etc2Rgba8UnormSrgb,
    /// 4x4 block-compressed ASTC linear RGBA (`16` bytes per block).
    Astc4x4RgbaUnorm,
    /// 4x4 block-compressed ASTC sRGB RGBA (`16` bytes per block).
    Astc4x4RgbaUnormSrgb,
}

impl CompressedFormat {
    /// Returns `true` for sRGB-encoded compressed formats.
    #[must_use]
    pub const fn is_srgb(self) -> bool {
        matches!(
            self,
            Self::Bc7RgbaUnormSrgb | Self::Etc2Rgba8UnormSrgb | Self::Astc4x4RgbaUnormSrgb
        )
    }

    // All currently supported compressed encodings have a layout-compatible
    // linear/sRGB pair. Exhaustive matching makes any future unpaired format
    // require an explicit policy rather than silently lying about its encoding.
    fn reinterpret_color_space(self, color_space: ColorSpace) -> Self {
        match (self, color_space) {
            (Self::Bc7RgbaUnorm | Self::Bc7RgbaUnormSrgb, ColorSpace::Linear) => Self::Bc7RgbaUnorm,
            (Self::Bc7RgbaUnorm | Self::Bc7RgbaUnormSrgb, ColorSpace::Srgb) => {
                Self::Bc7RgbaUnormSrgb
            }
            (Self::Etc2Rgba8Unorm | Self::Etc2Rgba8UnormSrgb, ColorSpace::Linear) => {
                Self::Etc2Rgba8Unorm
            }
            (Self::Etc2Rgba8Unorm | Self::Etc2Rgba8UnormSrgb, ColorSpace::Srgb) => {
                Self::Etc2Rgba8UnormSrgb
            }
            (Self::Astc4x4RgbaUnorm | Self::Astc4x4RgbaUnormSrgb, ColorSpace::Linear) => {
                Self::Astc4x4RgbaUnorm
            }
            (Self::Astc4x4RgbaUnorm | Self::Astc4x4RgbaUnormSrgb, ColorSpace::Srgb) => {
                Self::Astc4x4RgbaUnormSrgb
            }
        }
    }

    /// Block width and height in texels (`(4, 4)` for all supported formats).
    #[must_use]
    pub const fn block_dimensions(self) -> (u32, u32) {
        (4, 4)
    }

    /// Bytes per compressed block (`16` bytes for BC7, ETC2 RGBA8, and ASTC 4x4).
    #[must_use]
    pub const fn block_bytes(self) -> u32 {
        16
    }

    /// Expected compressed byte length for a mip level of size `(width, height)`.
    #[must_use]
    pub fn expected_bytes(self, width: u32, height: u32) -> Option<usize> {
        if width == 0 || height == 0 {
            return None;
        }
        let (bw, bh) = self.block_dimensions();
        let bx = usize::try_from(width.div_ceil(bw)).ok()?;
        let by = usize::try_from(height.div_ceil(bh)).ok()?;
        bx.checked_mul(by)?.checked_mul(self.block_bytes() as usize)
    }
}

/// One mip level of a GPU block-compressed texture.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CompressedMip {
    /// Mip level width in texels (`>= 1`).
    pub width: u32,
    /// Mip level height in texels (`>= 1`).
    pub height: u32,
    /// Tightly packed compressed block bytes (`ceil(width/4) * ceil(height/4) * 16`).
    pub data: Vec<u8>,
}

/// Tightly packed, top-left origin 8-bit RGBA or GPU block-compressed texture with
/// configurable [`ColorSpace`], [`TextureFilter`] and optional mipmap pyramid.
/// Cloned RGBA textures share immutable level-zero texels; sampling metadata
/// and derived mip pyramids remain independent. This does not imply shared
/// native GPU allocations or shared compressed payloads.
#[derive(Debug, Clone)]
pub struct Texture {
    width: u32,
    height: u32,
    // Level-zero texels are immutable. Cloned views can change sampling and
    // encoding metadata without allocating another copy of the base image.
    rgba: Arc<Vec<u8>>,
    // Exact alpha byte if every decoded source texel agrees. Generated
    // mips preserve it; GPU-compressed payloads never claim this proof.
    constant_alpha: Option<u8>,
    modes: [AddressMode; 2],
    color_space: ColorSpace,
    filter: TextureFilter,
    // Explicit glTF LINEAR/LINEAR view, distinct from ordinary mipmapped
    // linear GPU sampling. CPU level-zero is the default in both cases.
    linear_level_zero: bool,
    // Explicit CPU surface minification policy; default and direct coordinate
    // sampling remain level zero, independent of whether mips are stored.
    cpu_mip_sampling: bool,
    // Separate nearest-mip CPU surface opt-in; not a GPU sampler mode.
    cpu_nearest_mip_sampling: bool,
    // Sampling-view metadata, relative to the mesh's primary stream.
    // Only the built-in normal, metallic-roughness, occlusion and emissive
    // PBR slots consult this bit.
    secondary_uv: bool,
    mipmaps: Vec<(u32, u32, Vec<u8>)>,
    compressed: Option<(CompressedFormat, Vec<CompressedMip>)>,
}
impl Texture {
    /// Validates layout and a maximum of 64 Mi pixels. Defaults to [`ColorSpace::Srgb`]
    /// and [`TextureFilter::Linear`].
    pub fn new(width: u32, height: u32, rgba: Vec<u8>) -> Result<Self, FrameError> {
        let count = u64::from(width) * u64::from(height);
        if count == 0 || count > 64 * 1024 * 1024 || count * 4 != rgba.len() as u64 {
            return Err(FrameError::InvalidTexture);
        }
        let alpha = rgba[3];
        // Many at a time, as a compiler can compare several at once in a loop without an exit.
        let alike = |some: &[u8]| {
            let pixels = some.as_chunks::<4>().0;
            pixels.iter().fold(0, |other, p| other | (p[3] ^ alpha)) == 0
        };
        let constant_alpha = rgba.chunks(4096).all(alike).then_some(alpha);
        Ok(Self {
            width,
            height,
            rgba: Arc::new(rgba),
            constant_alpha,
            modes: [AddressMode::Repeat; 2],
            color_space: ColorSpace::Srgb,
            filter: TextureFilter::Linear,
            linear_level_zero: false,
            cpu_mip_sampling: false,
            cpu_nearest_mip_sampling: false,
            secondary_uv: false,
            mipmaps: Vec::new(),
            compressed: None,
        })
    }

    /// Creates a GPU-compressed texture carrying pre-encoded block-compressed mip levels
    /// directly to GPU upload without CPU RGBA8 expansion.
    ///
    /// Level-0 dimensions must be non-zero multiples of the 4x4 block size (`<= 64 Mi` pixels).
    /// Partial and full mip chains are accepted, but their logical dimensions
    /// must halve with floor rounding and stop no later than the unique 1x1
    /// level. Each mip's byte length must match [`CompressedFormat::expected_bytes`]
    /// even for sub-block logical dimensions. Device-specific size and format
    /// support limits are checked by the GPU renderer.
    pub fn from_compressed(
        width: u32,
        height: u32,
        format: CompressedFormat,
        mips: Vec<CompressedMip>,
    ) -> Result<Self, FrameError> {
        let count = u64::from(width) * u64::from(height);
        let (bw, bh) = format.block_dimensions();
        if count == 0
            || count > 64 * 1024 * 1024
            || !width.is_multiple_of(bw)
            || !height.is_multiple_of(bh)
            || mips.is_empty()
            || mips.len() > full_mip_levels(width, height) as usize
        {
            return Err(FrameError::InvalidTexture);
        }
        let mut expected_w = width;
        let mut expected_h = height;
        for mip in &mips {
            if mip.width != expected_w || mip.height != expected_h {
                return Err(FrameError::InvalidTexture);
            }
            let expected = format
                .expected_bytes(mip.width, mip.height)
                .ok_or(FrameError::InvalidTexture)?;
            if mip.data.len() != expected {
                return Err(FrameError::InvalidTexture);
            }
            expected_w = (expected_w / 2).max(1);
            expected_h = (expected_h / 2).max(1);
        }
        Ok(Self {
            width,
            height,
            rgba: Arc::new(vec![255, 255, 255, 255]),
            constant_alpha: None,
            modes: [AddressMode::Repeat; 2],
            color_space: if format.is_srgb() {
                ColorSpace::Srgb
            } else {
                ColorSpace::Linear
            },
            filter: TextureFilter::Linear,
            linear_level_zero: false,
            cpu_mip_sampling: false,
            cpu_nearest_mip_sampling: false,
            secondary_uv: false,
            mipmaps: Vec::new(),
            compressed: Some((format, mips)),
        })
    }

    /// Returns the GPU block-compressed format and mip chain when constructed via
    /// [`Self::from_compressed`].
    #[must_use]
    pub fn compressed_data(&self) -> Option<(CompressedFormat, &[CompressedMip])> {
        self.compressed.as_ref().map(|(f, m)| (*f, m.as_slice()))
    }
    /// Configure independent horizontal and vertical wrapping.
    pub fn with_address_modes(mut self, u: AddressMode, v: AddressMode) -> Self {
        self.modes = [u, v];
        self
    }
    /// Return horizontal and vertical wrapping.
    pub fn address_modes(&self) -> [AddressMode; 2] {
        self.modes
    }
    /// Select the sampling filter without changing texel data, wrapping or encoding.
    ///
    /// Texture sharing is unchanged: all slots sharing this texture see the same filter.
    /// For distinct filters, clone the texture and use a separate shared resource.
    /// A clone shares immutable RGBA base data without sharing filter changes.
    /// The Rust and TypeScript APIs expose this option. Scene-file schema and
    /// wrapping-only asset loading use the default filter; filter-aware glTF
    /// imports also preserve explicit NEAREST/NEAREST and LINEAR/LINEAR
    /// level-zero pairs. An explicit filter change selects the ordinary policy.
    /// GLB export writes the chosen sampler.
    /// GPU-only compressed textures remain undecoded on CPU.
    #[must_use]
    pub fn with_filter(mut self, filter: TextureFilter) -> Self {
        self.filter = filter;
        self.linear_level_zero = false;
        self
    }
    /// Return the sampling filter.
    pub const fn filter(&self) -> TextureFilter {
        self.filter
    }
    /// Preserve an explicitly authored level-zero bilinear GPU sampler.
    /// Internal glTF sampling-view metadata; the CPU-only mip opt-in remains
    /// independent and direct coordinate sampling is unchanged.
    #[doc(hidden)]
    #[must_use]
    pub fn with_linear_level_zero(mut self, enabled: bool) -> Self {
        self.linear_level_zero = enabled && self.filter == TextureFilter::Linear;
        self
    }
    /// Whether this view uses explicit level-zero bilinear GPU sampling.
    #[doc(hidden)]
    #[must_use]
    pub const fn linear_level_zero(&self) -> bool {
        self.linear_level_zero
    }
    /// Select the complementary mesh UV stream for normal, metallic-roughness,
    /// occlusion or emissive PBR sampling. Internal asset-view metadata;
    /// direct coordinate sampling, other slots, color space, wrapping and
    /// texel storage are unchanged.
    #[doc(hidden)]
    #[must_use]
    pub fn with_secondary_uv(mut self, secondary: bool) -> Self {
        self.secondary_uv = secondary;
        self
    }
    /// Whether this view selects the complementary UV stream for those slots.
    #[doc(hidden)]
    #[must_use]
    pub const fn uses_secondary_uv(&self) -> bool {
        self.secondary_uv
    }
    /// Configure the RGB channel [`ColorSpace`] (`Srgb` vs `Linear`).
    ///
    /// This reinterprets existing texel values. On compressed textures it
    /// selects the layout-compatible sRGB or linear GPU format without
    /// changing, decoding, copying, or transcoding the compressed mip bytes.
    /// Derived uncompressed mipmaps are regenerated in the selected color space.
    pub fn with_color_space(mut self, color_space: ColorSpace) -> Self {
        if self.color_space != color_space {
            self.color_space = color_space;
            if let Some((format, _)) = &mut self.compressed {
                *format = format.reinterpret_color_space(color_space);
            } else if !self.mipmaps.is_empty() {
                self.generate_mipmaps();
            }
        }
        self
    }
    /// Return the RGB channel [`ColorSpace`].
    pub const fn color_space(&self) -> ColorSpace {
        self.color_space
    }
    /// Width in texels (mip level 0).
    pub fn width(&self) -> u32 {
        self.width
    }
    /// Height in texels (mip level 0).
    pub fn height(&self) -> u32 {
        self.height
    }
    /// Original level-0 RGBA bytes.
    pub fn rgba(&self) -> &[u8] {
        &self.rgba
    }
    /// The exact shared alpha byte when every decoded RGBA texel is uniform in
    /// alpha, independently of RGB. This proof also holds for generated mip
    /// levels and cloned sampling views. Returns `None` for varying alpha or
    /// GPU block-compressed payloads (whose CPU RGBA placeholder is not proof).
    #[must_use]
    pub const fn constant_alpha_byte(&self) -> Option<u8> {
        self.constant_alpha
    }
    /// Number of stored mip levels (`1` when [`Self::generate_mipmaps`] has not been called).
    pub fn mip_levels(&self) -> u32 {
        if let Some((_, mips)) = &self.compressed {
            mips.len() as u32
        } else {
            1 + self.mipmaps.len() as u32
        }
    }
    /// Full theoretical mip chain count `floor(log2(max(width, height))) + 1`.
    pub fn max_mip_levels(&self) -> u32 {
        full_mip_levels(self.width, self.height)
    }
    /// Returns `(width, height, rgba_bytes)` for a stored mip level (`0` is base).
    pub fn mip_level_data(&self, level: u32) -> Option<(u32, u32, &[u8])> {
        if level == 0 {
            Some((self.width, self.height, &self.rgba))
        } else {
            self.mipmaps
                .get((level - 1) as usize)
                .map(|(w, h, data)| (*w, *h, data.as_slice()))
        }
    }
    /// Generates a full area-box-filtered mipmap pyramid down to `1x1`.
    ///
    /// Each level uses floor-halved dimensions. Odd source dimensions use
    /// proportional footprints so no edge row or column disappears. RGB is
    /// averaged in linear light respecting [`ColorSpace`]; alpha is averaged
    /// independently, as for the base texture's straight RGBA convention.
    pub fn generate_mipmaps(&mut self) {
        if self.compressed.is_some() {
            return;
        }
        let mut levels = Vec::new();
        self.derive_mip_levels(|width, height, data| levels.push((width, height, data.to_vec())));
        self.mipmaps = levels;
    }
    /// Hands each level of the pyramid of [`Self::generate_mipmaps`] below the base to `visit`,
    /// as width, height and RGBA bytes, without storing it. Only the level before it is kept.
    pub fn derive_mip_levels(&self, mut visit: impl FnMut(u32, u32, &[u8])) {
        if self.compressed.is_some() {
            return;
        }
        let [mut width, mut height] = [self.width, self.height];
        let mut above = std::borrow::Cow::Borrowed(self.rgba.as_slice());
        while width > 1 || height > 1 {
            let next = [(width / 2).max(1), (height / 2).max(1)];
            let odd = |side: u32| side > 1 && !side.is_multiple_of(2);
            let data = if odd(width) || odd(height) {
                let mut data = vec![0u8; next[0] as usize * next[1] as usize * 4];
                area_mip(
                    [width, height],
                    next,
                    &above,
                    &mut data,
                    self.color_space,
                    linear_lut(),
                    self.constant_alpha,
                );
                data
            } else {
                crate::mip_box::halve(
                    [width, height],
                    &above,
                    self.color_space,
                    self.constant_alpha,
                )
            };
            visit(next[0], next[1], &data);
            above = data.into();
            [width, height] = next;
        }
    }
    /// Builder convenience that populates the full mipmap chain.
    /// This does not change the default CPU level-zero sampling policy.
    pub fn with_mipmaps(mut self) -> Self {
        self.generate_mipmaps();
        self
    }
    /// Opt in to trilinear CPU sampling on built-in UV-mapped triangle
    /// surfaces. Enabling generates the decoded mip chain if it is absent;
    /// disabling keeps the stored mip data for GPU or explicit LOD samples.
    ///
    /// Only linear-filtered decoded textures can use this path. It never
    /// activates the separate nearest-mip policy. Compressed placeholders,
    /// direct [Self::sample], styled primitives, billboards, matcaps and the
    /// alpha-masked base-color slot retain their existing level-zero behavior.
    /// The GPU sampling policy is unchanged.
    #[must_use]
    pub fn with_cpu_mip_sampling(mut self, enabled: bool) -> Self {
        if enabled && self.compressed.is_none() && self.mipmaps.is_empty() {
            self.generate_mipmaps();
        }
        self.cpu_mip_sampling = enabled;
        self
    }
    /// Whether this sampling view has opted in and can use decoded CPU mips.
    #[must_use]
    pub fn cpu_mip_sampling(&self) -> bool {
        self.cpu_mip_sampling
            && self.filter == TextureFilter::Linear
            && !self.mipmaps.is_empty()
            && self.compressed.is_none()
    }
    /// Explicit nearest-mip minification on eligible native CPU triangle
    /// surfaces. Select [TextureFilter::Nearest] before enabling this policy
    /// to generate the decoded mip chain if it is absent. Disabling retains
    /// the stored levels. A linear filter or GPU-compressed placeholder does
    /// not generate levels through this builder and cannot activate this policy.
    ///
    /// At finite minifying footprints, choose the nearest stored mip level
    /// (half-level ties round upward), then the closest texel within it.
    /// Direct [Self::sample] and [Self::sample_lod] for nearest views still
    /// use level zero. The GPU sampler, asset import/export, unstyled or
    /// styled non-triangle surfaces and alpha-masked base remain unchanged.
    #[must_use]
    pub fn with_cpu_nearest_mip_sampling(mut self, enabled: bool) -> Self {
        if enabled
            && self.filter == TextureFilter::Nearest
            && self.compressed.is_none()
            && self.mipmaps.is_empty()
        {
            self.generate_mipmaps();
        }
        self.cpu_nearest_mip_sampling = enabled;
        self
    }
    /// Whether the view explicitly opted in and can use decoded nearest CPU mips.
    #[must_use]
    pub fn cpu_nearest_mip_sampling(&self) -> bool {
        self.cpu_nearest_mip_sampling
            && self.filter == TextureFilter::Nearest
            && !self.mipmaps.is_empty()
            && self.compressed.is_none()
    }
    /// Samples level 0 with the configured filter. Decoding and any interpolation are linear.
    pub fn sample(&self, uv: [f32; 2]) -> [f32; 4] {
        if self.compressed.is_some() {
            return [1.0, 1.0, 1.0, 1.0];
        }
        if self.filter == TextureFilter::Nearest {
            return self.sample_nearest(uv, self.width, self.height, &self.rgba);
        }
        self.sample_bilinear(uv, self.width, self.height, &self.rgba)
    }

    /// Coverage-only green sample for the admitted decoded linear opacity source.
    /// Keep ordinary RGB and alpha sampling unchanged. The new coverage path
    /// uses the same level-zero addressing and tap order, preserving a common
    /// positive-weight green byte exactly just as ordinary alpha coverage does.
    pub(crate) fn sample_opacity_green(&self, uv: [f32; 2]) -> f32 {
        debug_assert!(self.compressed.is_none() && self.color_space == ColorSpace::Linear);
        debug_assert!(uv.iter().all(|v| v.is_finite()));
        if self.filter == TextureFilter::Nearest {
            let x = self.modes[0].nearest(uv[0], self.width);
            let y = self.modes[1].nearest(uv[1], self.height);
            return f32::from(self.rgba[4 * (y * self.width as usize + x) + 1]) / 255.0;
        }
        let x = self.modes[0].coord(uv[0], self.width);
        let y = self.modes[1].coord(uv[1], self.height);
        let fx = x - x.floor();
        let fy = y - y.floor();
        let mut out = 0.0;
        let mut min_green = u8::MAX;
        let mut max_green = u8::MIN;
        for (dx, wx) in [(0, 1. - fx), (1, fx)] {
            for (dy, wy) in [(0, 1. - fy), (1, fy)] {
                let u = self.modes[0].index(x.floor() as i32 + dx, self.width);
                let v = self.modes[1].index(y.floor() as i32 + dy, self.height);
                let green = self.rgba[4 * (v * self.width as usize + u) + 1];
                let weight = wx * wy;
                if weight > 0.0 {
                    min_green = min_green.min(green);
                    max_green = max_green.max(green);
                }
                out += weight * (f32::from(green) / 255.0);
            }
        }
        if min_green == max_green {
            f32::from(min_green) / 255.0
        } else {
            out.clamp(0.0, 1.0)
        }
    }

    // Keep the original level-zero closest-texel arithmetic and color decode;
    // selected decoded mips supply only their own dimensions and texel storage.
    fn sample_nearest(&self, uv: [f32; 2], width: u32, height: u32, rgba: &[u8]) -> [f32; 4] {
        let x = self.modes[0].nearest(uv[0], width);
        let y = self.modes[1].nearest(uv[1], height);
        let offset = 4 * (y * width as usize + x);
        let lut = linear_lut();
        std::array::from_fn(|k| {
            let value = rgba[offset + k];
            if k == 3 || self.color_space == ColorSpace::Linear {
                value as f32 / 255.0
            } else {
                lut[value as usize]
            }
        })
    }

    // Internal surface policy only: unlike public sample_lod, this explicitly
    // selects a decoded nearest mip. Round in the represented f64 LOD domain
    // before narrowing so a value below a half-integer cannot round up early.
    pub(crate) fn sample_cpu_nearest_mip(&self, uv: [f32; 2], lod: f64) -> [f32; 4] {
        if !self.cpu_nearest_mip_sampling() || !lod.is_finite() || lod <= 0.0 {
            return self.sample(uv);
        }
        let level = lod.round().min(self.mipmaps.len() as f64) as u32;
        if level == 0 {
            return self.sample(uv);
        }
        let (width, height, rgba) = self
            .mip_level_data(level)
            .expect("clamped decoded nearest mip level exists");
        self.sample_nearest(uv, width, height, rgba)
    }
    /// Samples a fractional mip level using bilinear taps at the adjacent
    /// stored levels, interpolated in linear light (and linear alpha).
    /// Zero, negative or nonfinite LOD, nearest, compressed and textures
    /// without stored mips use the existing level-zero sample. Positive
    /// finite LOD is clamped to the last stored level. This explicit query
    /// does not require opting in to automatic surface minification and does
    /// not activate the separate nearest-mip surface policy.
    #[must_use]
    pub fn sample_lod(&self, uv: [f32; 2], lod: f32) -> [f32; 4] {
        if self.filter == TextureFilter::Nearest
            || self.compressed.is_some()
            || self.mipmaps.is_empty()
            || !lod.is_finite()
            || lod <= 0.0
        {
            return self.sample(uv);
        }
        let lod = lod.min(self.mipmaps.len() as f32);
        let lower = lod.floor() as u32;
        let fraction = lod - lower as f32;
        let at = |level| {
            let (width, height, rgba) = self
                .mip_level_data(level)
                .expect("clamped decoded mip level exists");
            self.sample_bilinear(uv, width, height, rgba)
        };
        let a = at(lower);
        if fraction == 0.0 {
            return a;
        }
        let b = at(lower + 1);
        std::array::from_fn(|k| a[k] + (b[k] - a[k]) * fraction)
    }

    // The same level-zero bilinear arithmetic is used unchanged for mips.
    fn sample_bilinear(&self, uv: [f32; 2], width: u32, height: u32, rgba: &[u8]) -> [f32; 4] {
        let x = self.modes[0].coord(uv[0], width);
        let y = self.modes[1].coord(uv[1], height);
        let mut out = [0.; 4];
        let fx = x - x.floor();
        let fy = y - y.floor();
        let lut = linear_lut();
        let mut min_alpha = u8::MAX;
        let mut max_alpha = u8::MIN;
        for (dx, wx) in [(0, 1. - fx), (1, fx)] {
            for (dy, wy) in [(0, 1. - fy), (1, fy)] {
                let u = self.modes[0].index(x.floor() as i32 + dx, width);
                let v = self.modes[1].index(y.floor() as i32 + dy, height);
                let offset = 4 * (v * width as usize + u);
                let weight = wx * wy;
                if weight > 0.0 {
                    let alpha = rgba[offset + 3];
                    min_alpha = min_alpha.min(alpha);
                    max_alpha = max_alpha.max(alpha);
                }
                for (k, c) in out.iter_mut().enumerate() {
                    let value = rgba[offset + k];
                    *c += weight
                        * if k == 3 || self.color_space == ColorSpace::Linear {
                            value as f32 / 255.
                        } else {
                            lut[value as usize]
                        }
                }
            }
        }
        // Four rounded products may not add up to precisely their common
        // alpha. A zero-weight texel cannot affect that common value.
        // Varying alpha and all RGB channels retain the original calculation.
        if min_alpha == max_alpha {
            out[3] = f32::from(min_alpha) / 255.;
        }
        out
    }
}
fn full_mip_levels(width: u32, height: u32) -> u32 {
    32 - width.max(height).leading_zeros()
}

/// At most three source texels overlap a floor-halved destination cell.
/// Compute endpoints in integer units of 1/destination_size to avoid losing
/// the last texel (or precision on large single-row textures).
pub(crate) fn mip_footprint(index: u32, source: u32, destination: u32) -> [(usize, f32); 3] {
    let source = u64::from(source);
    let destination = u64::from(destination);
    let a = u64::from(index) * source;
    let b = a + source;
    let first = a / destination;
    std::array::from_fn(|i| {
        let texel = first + i as u64;
        let overlap = b
            .min((texel + 1) * destination)
            .saturating_sub(a.max(texel * destination));
        (
            texel.min(source - 1) as usize,
            overlap as f32 / source as f32,
        )
    })
}

/// The odd-size branch uses each source texel in proportion to the overlap of
/// its unit square with the destination cell. Reuse one bounded row of
/// footprints across output rows; very wide textures or allocation failure
/// compute them on demand. The even-size fast path retains its 2x2 arithmetic.
fn area_mip(
    [prev_w, prev_h]: [u32; 2],
    [next_w, next_h]: [u32; 2],
    prev: &[u8],
    next: &mut [u8],
    color_space: ColorSpace,
    lut: &[f32; 256],
    constant_alpha: Option<u8>,
) {
    // At most 192 KiB on a 64-bit target, independent of texture height.
    // A very wide image (or failed reservation) uses the exact same bounded
    // three-tap calculation on demand, rather than allocating a huge table.
    const CACHED_COLUMNS: usize = 4096;
    let mut columns = Vec::new();
    if (next_w as usize) <= CACHED_COLUMNS
        && next_h > 1
        && columns.try_reserve_exact(next_w as usize).is_ok()
    {
        columns.extend((0..next_w).map(|x| mip_footprint(x, prev_w, next_w)));
    }
    for y in 0..next_h {
        let ys = mip_footprint(y, prev_h, next_h);
        for x in 0..next_w {
            let xs = columns
                .get(x as usize)
                .copied()
                .unwrap_or_else(|| mip_footprint(x, prev_w, next_w));
            let mut sum = [0.0_f32; 4];
            for (sy, wy) in ys {
                if wy == 0.0 {
                    continue;
                }
                for (sx, wx) in xs {
                    if wx == 0.0 {
                        continue;
                    }
                    let weight = wx * wy;
                    let off = 4 * (sy * prev_w as usize + sx);
                    for k in 0..3 {
                        let v = prev[off + k];
                        sum[k] += weight
                            * match color_space {
                                ColorSpace::Srgb => lut[v as usize],
                                ColorSpace::Linear => v as f32 / 255.0,
                            };
                    }
                    sum[3] += weight * (prev[off + 3] as f32 / 255.0);
                }
            }
            let dst = 4 * (y as usize * next_w as usize + x as usize);
            for k in 0..3 {
                next[dst + k] = match color_space {
                    ColorSpace::Srgb => srgb_encode(sum[k]),
                    ColorSpace::Linear => (sum[k].clamp(0.0, 1.0) * 255.0).round() as u8,
                };
            }
            next[dst + 3] =
                constant_alpha.unwrap_or_else(|| (sum[3].clamp(0.0, 1.0) * 255.0).round() as u8);
        }
    }
}

pub(crate) fn linear_lut() -> &'static [f32; 256] {
    static LUT: std::sync::OnceLock<[f32; 256]> = std::sync::OnceLock::new();
    LUT.get_or_init(|| {
        std::array::from_fn(|i| {
            let s = i as f32 / 255.;
            if s <= 0.04045 {
                s / 12.92
            } else {
                ((s + 0.055) / 1.055).powf(2.4)
            }
        })
    })
}
pub(crate) fn srgb_encode(c: f32) -> u8 {
    let v = if c <= 0.003_130_8 {
        12.92 * c
    } else {
        1.055 * c.powf(1.0 / 2.4) - 0.055
    };
    (v.clamp(0.0, 1.0) * 255.0).round() as u8
}

/// Deterministic 64-bit FNV-1a fingerprint for shader source metadata.
fn fnv1a_64(bytes: &[u8]) -> u64 {
    let mut hash: u64 = 0xcbf2_9ce4_8422_2325;
    for &b in bytes {
        hash ^= u64::from(b);
        hash = hash.wrapping_mul(0x0100_0000_01b3);
    }
    hash
}

/// Registered compiled WGSL shader module (for example from `tria-shader`) with uniform params.
#[derive(Clone, Debug, PartialEq)]
pub struct CustomShaderSource {
    /// Complete WGSL source text conforming to the Tria custom shader ABI (`@group(0)` + `@group(1)`).
    pub wgsl: String,
    /// Human-readable pipeline/debug label.
    pub label: String,
    /// FNV-1a fingerprint of the initial `wgsl` bytes, retained for compatibility.
    /// This caller-editable metadata is not pipeline identity: the renderer uses
    /// exact WGSL text, so a stale or colliding hash cannot alias another shader.
    pub hash: u64,
    /// Sixteen scalar `f32` uniform parameters (`array<vec4<f32>, 4>` in `@group(1)`).
    pub uniform_params: [f32; 16],
}

impl CustomShaderSource {
    /// Creates a [`CustomShaderSource`] with a deterministic FNV-1a hash and zeroed uniform params.
    #[must_use]
    pub fn new(label: impl Into<String>, wgsl: impl Into<String>) -> Self {
        let wgsl = wgsl.into();
        let hash = fnv1a_64(wgsl.as_bytes());
        Self {
            wgsl,
            label: label.into(),
            hash,
            uniform_params: [0.0; 16],
        }
    }

    /// Sets the 16 scalar uniform parameters carried to the custom shader.
    #[must_use]
    pub fn with_uniform_params(mut self, uniform_params: [f32; 16]) -> Self {
        self.uniform_params = uniform_params;
        self
    }

    /// Validates that source text is non-empty and all uniform parameters are finite.
    pub fn validate(&self) -> Result<(), FrameError> {
        if self.wgsl.trim().is_empty() {
            return Err(FrameError::InvalidMaterial(FieldIssue {
                field: "custom shader wgsl",
                value: 0.0,
                expected: "WGSL source text that is not empty",
            }));
        }
        let params = self.uniform_params;
        check(&params.map(|value| ("custom shader uniform_params", value, Span::Finite)))
            .map_err(FrameError::InvalidMaterial)
    }
}

/// Typed handle to a compiled [`CustomShaderSource`] registered on a [`Stage`].
pub type ShaderHandle = Handle<CustomShaderSource>;

/// Shading model selecting the PBR or custom WGSL pipeline for a [`Material`].
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, Hash)]
pub enum ShadingModel {
    /// Standard Cook-Torrance GGX metallic-roughness PBR.
    #[default]
    Standard,
    /// Extended physical PBR (EON rough diffuse, clearcoat, sheen, iridescence, transmission, IOR).
    Physical,
    /// Flat unlit shading bypassing lighting and tone mapping.
    Unlit,
    /// Custom compiled WGSL shader registered on [`Stage::custom_shaders`].
    CustomShader(ShaderHandle),
    /// Cel shading: diffuse light in flat bands, without highlights. Every light is rounded to
    /// the nearest of `steps` equal levels above black (at least 1). A rectangular area light
    /// is rounded by the angle to its mean direction. Brightness still falls smoothly with
    /// the distance to a light. Ambient and environment light, shadows, occlusion and
    /// `emissive` work as in [`Self::Standard`]. `metallic`, `roughness` and the reflection
    /// layers have no effect.
    Toon {
        /// Bright levels above black.
        steps: u8,
    },
    /// Light painted into [`Material::matcap_texture`], looked up by the normal as the camera
    /// sees it and multiplied by the base color. Scene lights, fog and the default tone
    /// mapping have no effect, as in [`Self::Unlit`].
    Matcap,
    /// Shows the normal in camera space, normal map included. X (right), Y (up) and Z (towards
    /// the camera) from -1 to 1 become sRGB red, green and blue from 0 to 255.
    Normal,
    /// Shows the clip depth as an sRGB gray, white at the near plane and black at the far
    /// plane. Depth is not linear, so fit the planes closely around the scene.
    Depth,
}

/// How a surface mixes with what is behind it, with `c` its color, `a` its opacity and `behind`
/// the color behind it. All of it is linear light, before tone mapping.
#[derive(Debug, Clone, Copy, Default, Eq, Hash, PartialEq)]
pub enum Blending {
    /// Covers what is behind it by its opacity: `c * a + behind * (1 - a)`.
    #[default]
    Normal,
    /// Adds its light to what is behind it: `c * a + behind`, for glows, flames and holograms.
    Add,
    /// Filters what is behind it: `behind * (1 - a + c * a)`, for stains, shades and tinted foil.
    /// White changes nothing. The inline tone curve of a frame without post-processing leaves the
    /// filter alone.
    Multiply,
}

impl Blending {
    /// The color and opacity of a pixel after a surface of color `src` is drawn over `dst`.
    #[inline]
    pub(crate) fn mix(self, src: [f32; 4], dst: [f32; 4]) -> [f32; 4] {
        let [.., alpha] = src;
        let keep = 1.0 - alpha;
        match self {
            Self::Normal => std::array::from_fn(|k| match k {
                3 => alpha + dst[3] * keep,
                _ => src[k] * alpha + dst[k] * keep,
            }),
            Self::Add => std::array::from_fn(|k| match k {
                3 => alpha + dst[3] * keep,
                _ => src[k] * alpha + dst[k],
            }),
            Self::Multiply => std::array::from_fn(|k| match k {
                3 => dst[3],
                _ => src[k] * alpha * dst[k] + dst[k] * keep,
            }),
        }
    }

    /// What fog turns the surface into where nothing of it can be seen any more. Light that is
    /// added fades to none, and a filter to one that lets everything through.
    pub(crate) fn lost(self, fog: [f32; 3]) -> [f32; 3] {
        match self {
            Self::Normal => fog,
            Self::Add => [0.0; 3],
            Self::Multiply => [1.0; 3],
        }
    }
}

/// Linear metallic-roughness and physical PBR surface. Colors are straight-alpha.
#[derive(Debug, Clone)]
pub struct Material {
    /// Linear RGBA tint.
    pub base_color: [f32; 4],
    /// Metal contribution from zero to one.
    pub metallic: f32,
    /// Perceptual roughness from zero to one.
    pub roughness: f32,
    /// Additive linear RGB radiance.
    pub emissive: [f32; 3],
    /// Bypass lighting and tone mapping for flat, color-critical surfaces.
    pub unlit: bool,
    /// Optional sRGB base color map.
    pub texture: Option<Arc<Texture>>,
    /// Discard fragments below this finite, nonnegative alpha. A cutoff overrides
    /// blending; survivors are fully opaque. Values greater than one mask the
    /// entire draw, including its shadows and outline. Unstyled one-pixel
    /// lines and points test tint times vertex alpha, without texture sampling.
    pub alpha_cutoff: Option<f32>,
    /// Enable sorted transparency even for an opaque tint.
    pub blend: bool,
    /// How it mixes with what is behind it. Other than [`Blending::Normal`] the surface is drawn
    /// among the transparent ones, as with [`Self::blend`]. A cutoff overrides it, and
    /// custom shaders mix the normal way. What adds or filters is not glass, so a renderer that
    /// shows the scene behind [`Self::transmission`] does not here.
    pub blending: Blending,
    /// Optional tangent-space normal map (expected [`ColorSpace::Linear`]).
    pub normal_texture: Option<Arc<Texture>>,
    /// Finite signed normal map XY scale (default `1.0`).
    /// Negative reverses both tangent-space XY axes; zero disables perturbation.
    pub normal_scale: f32,
    /// Optional glTF packed metallic (`B`) + roughness (`G`) map (expected [`ColorSpace::Linear`]).
    pub metallic_roughness_texture: Option<Arc<Texture>>,
    /// Optional ambient occlusion map (`R` channel, expected [`ColorSpace::Linear`]).
    pub occlusion_texture: Option<Arc<Texture>>,
    /// Ambient occlusion blend factor in `[0.0, 1.0]` (default `1.0`).
    pub occlusion_strength: f32,
    /// Optional sRGB emissive radiance map.
    pub emissive_texture: Option<Arc<Texture>>,
    /// Emissive radiance multiplier (`>= 0.0`, default `1.0`, `KHR_materials_emissive_strength`).
    pub emissive_strength: f32,
    /// UV transform for `texture` (base color).
    pub base_color_uv: TextureTransform,
    /// UV transform for `normal_texture`.
    pub normal_uv: TextureTransform,
    /// UV transform for `metallic_roughness_texture`.
    pub metallic_roughness_uv: TextureTransform,
    /// UV transform for `occlusion_texture`.
    pub occlusion_uv: TextureTransform,
    /// UV transform for `emissive_texture`.
    pub emissive_uv: TextureTransform,
    /// Clearcoat layer strength in `[0.0, 1.0]` (`KHR_materials_clearcoat`).
    pub clearcoat: f32,
    /// Clearcoat layer perceptual roughness in `[0.0, 1.0]`.
    pub clearcoat_roughness: f32,
    /// Fabric sheen linear RGB tint in `[0.0, 1.0]` (`KHR_materials_sheen`).
    pub sheen_color: [f32; 3],
    /// Fabric sheen perceptual roughness in `[0.0, 1.0]`.
    pub sheen_roughness: f32,
    /// Thin-film iridescence strength in `[0.0, 1.0]` (`KHR_materials_iridescence`).
    pub iridescence: f32,
    /// Thin-film iridescence dielectric index of refraction (`>= 1.0`, default `1.3`).
    pub iridescence_ior: f32,
    /// Thin-film thickness in nanometers (`>= 0.0`, default `400.0`).
    pub iridescence_thickness: f32,
    /// Dielectric index of refraction (`KHR_materials_ior`): zero for legacy specular-glossiness, otherwise >= 1.0 (default 1.5).
    pub ior: f32,
    /// Strength of the reflection of a dielectric in `[0.0, 1.0]` (default `1.0`,
    /// `KHR_materials_specular`). Metals keep their full reflection.
    pub specular: f32,
    /// Linear RGB tint of the dielectric reflection seen head-on (`>= 0.0`, default white,
    /// `KHR_materials_specular`). Grazing reflections stay white, and metals ignore it.
    pub specular_color: [f32; 3],
    /// Stretch of the highlight along the tangent in `[0.0, 1.0]`, as on brushed metal
    /// (default `0.0`, `KHR_materials_anisotropy`).
    pub anisotropy: f32,
    /// Counter-clockwise turn of that direction from the tangent in radians (default `0.0`).
    /// Without mesh tangents each triangle takes the direction where U grows in `normal_uv`, so
    /// add tangents to a curved mesh for a smooth highlight.
    pub anisotropy_rotation: f32,
    /// Optical transmission factor in `[0.0, 1.0]` (`KHR_materials_transmission`).
    pub transmission: f32,
    /// How deep the glass below the surface is, in units of the mesh (`>= 0.0`, default `0.0`,
    /// `KHR_materials_volume`). It bends what is seen through it. A pane of no thickness does not.
    /// This and the two fields below work where a GPU renderer shows the scene behind glass.
    pub thickness: f32,
    /// Linear RGB color that white light has after `attenuation_distance` inside the glass
    /// (`[0.0, 1.0]`, default white, `KHR_materials_volume`).
    pub attenuation_color: [f32; 3],
    /// The way through the glass after which light has `attenuation_color` (`>= 0.0`), in units of
    /// the scene: a mesh drawn larger is deeper glass, and darker. The default
    /// `0.0` is glass that swallows nothing.
    pub attenuation_distance: f32,
    /// Picture of a lit sphere for [`ShadingModel::Matcap`] (expected [`ColorSpace::Srgb`]).
    /// Other shading models ignore it. Without it a matcap surface is a gray ramp that is
    /// bright on top.
    pub matcap_texture: Option<Arc<Texture>>,
    /// Disable backface culling when `true`.
    pub double_sided: bool,
    /// Pipeline shading model selection.
    pub shading_model: ShadingModel,
    /// Width and dashes of line meshes. Without it a line is one pixel wide. Lines are never
    /// lit: they show the base color and `emissive`; styled lines also sample `texture`.
    /// Other meshes ignore this.
    pub line: Option<LineStyle>,
    /// Size of the points of a point mesh, which then show `texture` like a sprite. Without it a
    /// point is one pixel. Points are never lit, as lines. Other meshes ignore this.
    pub point: Option<PointStyle>,
}
impl Default for Material {
    fn default() -> Self {
        Self {
            base_color: [1.; 4],
            metallic: 0.,
            roughness: 0.55,
            emissive: [0.; 3],
            unlit: false,
            texture: None,
            alpha_cutoff: None,
            blend: false,
            blending: Blending::Normal,
            normal_texture: None,
            normal_scale: 1.0,
            metallic_roughness_texture: None,
            occlusion_texture: None,
            occlusion_strength: 1.0,
            emissive_texture: None,
            emissive_strength: 1.0,
            base_color_uv: TextureTransform::default(),
            normal_uv: TextureTransform::default(),
            metallic_roughness_uv: TextureTransform::default(),
            occlusion_uv: TextureTransform::default(),
            emissive_uv: TextureTransform::default(),
            clearcoat: 0.0,
            clearcoat_roughness: 0.0,
            sheen_color: [0.0; 3],
            sheen_roughness: 0.0,
            iridescence: 0.0,
            iridescence_ior: 1.3,
            iridescence_thickness: 400.0,
            ior: 1.5,
            specular: 1.0,
            specular_color: [1.0; 3],
            anisotropy: 0.0,
            anisotropy_rotation: 0.0,
            transmission: 0.0,
            thickness: 0.0,
            attenuation_color: [1.0; 3],
            attenuation_distance: 0.0,
            matcap_texture: None,
            double_sided: false,
            shading_model: ShadingModel::Standard,
            line: None,
            point: None,
        }
    }
}
impl Material {
    /// True when a non-masked material blends by alpha coverage.
    /// Optical transmission alone is not alpha coverage.
    #[must_use]
    pub fn alpha_blended(&self) -> bool {
        self.alpha_cutoff.is_none()
            && (self.blend || self.base_color[3] < 1. || self.blending != Blending::Normal)
    }
    /// True when draw order can change the final color, including optical transmission.
    pub fn transparent(&self) -> bool {
        self.alpha_blended() || (self.alpha_cutoff.is_none() && self.transmission > 0.0)
    }
    /// Finite rendering index of refraction, preserving the authored
    /// zero legacy specular-glossiness sentinel in [`Self::ior`].
    #[must_use]
    pub fn effective_ior(&self) -> f32 {
        crate::surface::effective_ior(self.ior)
    }
    /// Effective shading model honoring the legacy [`Self::unlit`] flag.
    #[must_use]
    pub const fn effective_shading_model(&self) -> ShadingModel {
        if self.unlit {
            ShadingModel::Unlit
        } else {
            self.shading_model
        }
    }
    /// The entire draw is masked out (glTF MASK with cutoff above 1).
    /// Rasterization and shadow/outline passes skip it; authored draws and
    /// geometry-only queries keep their geometry and exact cutoff value.
    #[must_use]
    pub fn fully_masked(&self) -> bool {
        self.alpha_cutoff.is_some_and(|cutoff| cutoff > 1.0)
    }
    /// Returns `true` if the material should bypass PBR lighting.
    #[must_use]
    pub const fn is_unlit(&self) -> bool {
        self.unlit || matches!(self.shading_model, ShadingModel::Unlit)
    }
    /// Whether any supported PBR slot selects the complementary stream.
    #[doc(hidden)]
    #[must_use]
    pub fn uses_secondary_pbr_uv(&self) -> bool {
        [
            &self.normal_texture,
            &self.metallic_roughness_texture,
            &self.occlusion_texture,
            &self.emissive_texture,
        ]
        .into_iter()
        .any(|slot| slot.as_ref().is_some_and(|tex| tex.uses_secondary_uv()))
    }

    /// Reject a secondary sampling view on a mesh without a complementary
    /// triangle stream (for example, after rebuilding its geometry).
    #[doc(hidden)]
    pub fn validate_secondary_uv(&self, mesh: &MeshData) -> Result<(), FrameError> {
        if self.uses_secondary_pbr_uv()
            && (mesh.topology() != Topology::TriangleList || mesh.secondary_sampling_uv().is_none())
        {
            return Err(FrameError::InvalidMaterial(FieldIssue {
                field: "secondary_uv",
                value: 0.0,
                expected: "a complementary per-vertex UV stream on triangle geometry",
            }));
        }
        Ok(())
    }

    /// Validate factors, extensions, and UV transforms before submitting a frame.
    pub fn validate(&self) -> Result<(), FrameError> {
        let [r, g, b, a] = self.base_color;
        let [er, eg, eb] = self.emissive;
        let [sr, sg, sb] = self.sheen_color;
        let [spec_r, spec_g, spec_b] = self.specular_color;
        let [swallow_r, swallow_g, swallow_b] = self.attenuation_color;
        check(&[
            ("base_color[0]", r, Span::Unit),
            ("base_color[1]", g, Span::Unit),
            ("base_color[2]", b, Span::Unit),
            ("base_color[3]", a, Span::Unit),
            ("metallic", self.metallic, Span::Unit),
            ("roughness", self.roughness, Span::Unit),
            ("emissive[0]", er, Span::NonNegative),
            ("emissive[1]", eg, Span::NonNegative),
            ("emissive[2]", eb, Span::NonNegative),
            (
                "emissive_strength",
                self.emissive_strength,
                Span::NonNegative,
            ),
            (
                "alpha_cutoff",
                self.alpha_cutoff.unwrap_or(0.0),
                Span::NonNegative,
            ),
            ("normal_scale", self.normal_scale, Span::Finite),
            ("occlusion_strength", self.occlusion_strength, Span::Unit),
            ("clearcoat", self.clearcoat, Span::Unit),
            ("clearcoat_roughness", self.clearcoat_roughness, Span::Unit),
            ("sheen_color[0]", sr, Span::Unit),
            ("sheen_color[1]", sg, Span::Unit),
            ("sheen_color[2]", sb, Span::Unit),
            ("sheen_roughness", self.sheen_roughness, Span::Unit),
            ("iridescence", self.iridescence, Span::Unit),
            ("iridescence_ior", self.iridescence_ior, Span::AtLeastOne),
            (
                "iridescence_thickness",
                self.iridescence_thickness,
                Span::NonNegative,
            ),
            ("ior", self.ior, Span::ZeroOrAtLeastOne),
            ("specular", self.specular, Span::Unit),
            ("specular_color[0]", spec_r, Span::NonNegative),
            ("specular_color[1]", spec_g, Span::NonNegative),
            ("specular_color[2]", spec_b, Span::NonNegative),
            ("anisotropy", self.anisotropy, Span::Unit),
            (
                "anisotropy_rotation",
                self.anisotropy_rotation,
                Span::Finite,
            ),
            ("transmission", self.transmission, Span::Unit),
            ("thickness", self.thickness, Span::NonNegative),
            ("attenuation_color[0]", swallow_r, Span::Unit),
            ("attenuation_color[1]", swallow_g, Span::Unit),
            ("attenuation_color[2]", swallow_b, Span::Unit),
            (
                "attenuation_distance",
                self.attenuation_distance,
                Span::NonNegative,
            ),
        ])
        .map_err(FrameError::InvalidMaterial)?;
        for (field, uv) in [
            ("base_color_uv", self.base_color_uv),
            ("normal_uv", self.normal_uv),
            ("metallic_roughness_uv", self.metallic_roughness_uv),
            ("occlusion_uv", self.occlusion_uv),
            ("emissive_uv", self.emissive_uv),
        ] {
            let parts = [
                uv.offset[0],
                uv.offset[1],
                uv.scale[0],
                uv.scale[1],
                uv.rotation,
            ];
            check(&parts.map(|value| (field, value, Span::Finite)))
                .map_err(FrameError::InvalidMaterial)?;
        }
        if matches!(self.shading_model, ShadingModel::Toon { steps: 0 }) {
            return Err(FrameError::InvalidMaterial(FieldIssue {
                field: "shading_model.steps",
                value: 0.0,
                expected: "a whole number from 1 to 255",
            }));
        }
        flat::validate(self).map_err(FrameError::InvalidMaterial)
    }
}
fn radiance(field: &'static str, color: [f32; 3]) -> Result<(), FieldIssue> {
    check(&color.map(|value| (field, value, Span::NonNegative)))
}
fn hdr_issue(len: usize) -> FrameError {
    FrameError::Lighting(FieldIssue {
        field: "environment.data.len()",
        value: len as f32,
        expected: "width * height * 3 finite, nonnegative values and at most 16 Mi pixels",
    })
}

/// Environment map source for Image-Based Lighting (IBL).
#[derive(Clone, Debug, PartialEq)]
pub enum EnvironmentMap {
    /// Analytical procedural sky gradient (linear RGB).
    ProceduralSky {
        /// Zenith (`+Y`) linear RGB radiance.
        zenith: [f32; 3],
        /// Horizon (`Y = 0`) linear RGB radiance.
        horizon: [f32; 3],
        /// Ground (`-Y`) linear RGB radiance.
        ground: [f32; 3],
    },
    /// Equirectangular linear RGB `f32` HDR buffer (`data.len() == width * height * 3`).
    EquirectangularHdr {
        /// Image width in texels (`> 0`).
        width: u32,
        /// Image height in texels (`> 0`).
        height: u32,
        /// Tightly packed linear RGB `f32` texels.
        data: SharedBuffer<f32>,
    },
}

/// Complete Image-Based Lighting (IBL) configuration carrying sky/HDR map, intensity, and SH9 irradiance.
#[derive(Clone, Debug, PartialEq)]
pub struct IblData {
    /// Environment radiance source.
    pub map: EnvironmentMap,
    /// Global IBL intensity multiplier (`>= 0.0`).
    pub intensity: f32,
    /// Pre-integrated 9-band Spherical Harmonics diffuse irradiance.
    pub sh9: EnvironmentLighting,
}

impl IblData {
    /// Neutral studio procedural sky + SH9 irradiance.
    #[must_use]
    pub const fn procedural_studio(intensity: f32) -> Self {
        Self {
            map: EnvironmentMap::ProceduralSky {
                zenith: [0.18, 0.24, 0.34],
                horizon: [0.34, 0.36, 0.40],
                ground: [0.08, 0.075, 0.07],
            },
            intensity,
            sh9: EnvironmentLighting::studio(intensity),
        }
    }

    /// Constructs [`IblData`] from an equirectangular linear RGB `f32` HDR image and projects 9-band SH.
    pub fn from_equirectangular_hdr(
        width: u32,
        height: u32,
        data: Vec<f32>,
        intensity: f32,
    ) -> Result<Self, FrameError> {
        let pixels = u64::from(width) * u64::from(height);
        if pixels == 0
            || pixels > 16 * 1024 * 1024
            || pixels * 3 != data.len() as u64
            || !intensity.is_finite()
            || intensity < 0.0
            || !data.iter().all(|v| v.is_finite() && *v >= 0.0)
        {
            check(&[("environment.intensity", intensity, Span::NonNegative)])
                .map_err(FrameError::Lighting)?;
            return Err(hdr_issue(data.len()));
        }
        // Project equirectangular HDR into 2nd-order (9-band) SH irradiance via area-weighted integration.
        let mut sh = [[0.0_f64; 3]; 9];
        let mut weight_sum = 0.0_f64;
        let w_f = width as f64;
        let h_f = height as f64;
        for y in 0..height {
            let theta = ((y as f64 + 0.5) / h_f) * std::f64::consts::PI;
            let sin_theta = theta.sin();
            let cos_theta = theta.cos();
            let d_omega = sin_theta;
            for x in 0..width {
                let phi = ((x as f64 + 0.5) / w_f) * std::f64::consts::TAU;
                let dir_x = sin_theta * phi.cos();
                let dir_y = cos_theta;
                let dir_z = sin_theta * phi.sin();
                let basis = [
                    0.282_095_f64,
                    0.488_603 * dir_y,
                    0.488_603 * dir_z,
                    0.488_603 * dir_x,
                    1.092_548 * dir_x * dir_y,
                    1.092_548 * dir_y * dir_z,
                    0.315_392 * (3.0 * dir_z * dir_z - 1.0),
                    1.092_548 * dir_x * dir_z,
                    0.546_274 * (dir_x * dir_x - dir_y * dir_y),
                ];
                let off = 3 * ((y as usize) * (width as usize) + (x as usize));
                for (slot, b) in sh.iter_mut().zip(basis) {
                    slot[0] += f64::from(data[off]) * b * d_omega;
                    slot[1] += f64::from(data[off + 1]) * b * d_omega;
                    slot[2] += f64::from(data[off + 2]) * b * d_omega;
                }
                weight_sum += d_omega;
            }
        }
        let scale = if weight_sum > 0.0 {
            (4.0 * std::f64::consts::PI) / weight_sum
        } else {
            0.0
        };
        let sh_coefficients = std::array::from_fn(|i| {
            [
                (sh[i][0] * scale) as f32,
                (sh[i][1] * scale) as f32,
                (sh[i][2] * scale) as f32,
            ]
        });
        Ok(Self {
            map: EnvironmentMap::EquirectangularHdr {
                width,
                height,
                data: data.into(),
            },
            intensity,
            sh9: EnvironmentLighting {
                sh_coefficients,
                intensity,
            },
        })
    }

    /// Validates environment map dimensions, finiteness, and intensity.
    pub fn validate(&self) -> Result<(), FrameError> {
        check(&[
            ("environment.intensity", self.intensity, Span::NonNegative),
            (
                "environment.sh9.intensity",
                self.sh9.intensity,
                Span::NonNegative,
            ),
        ])
        .map_err(FrameError::Lighting)?;
        for band in self.sh9.sh_coefficients {
            check(&band.map(|v| ("environment.sh9.sh_coefficients", v, Span::Finite)))
                .map_err(FrameError::Lighting)?;
        }
        match &self.map {
            EnvironmentMap::ProceduralSky {
                zenith,
                horizon,
                ground,
            } => {
                for (field, color) in [
                    ("environment.zenith", zenith),
                    ("environment.horizon", horizon),
                    ("environment.ground", ground),
                ] {
                    radiance(field, *color).map_err(FrameError::Lighting)?;
                }
            }
            EnvironmentMap::EquirectangularHdr {
                width,
                height,
                data,
            } => {
                let pixels = u64::from(*width) * u64::from(*height);
                if pixels == 0
                    || pixels > 16 * 1024 * 1024
                    || pixels * 3 != data.len() as u64
                    || !data.validate_once(|all| all.iter().all(|v| v.is_finite() && *v >= 0.0))
                {
                    return Err(hdr_issue(data.len()));
                }
            }
        }
        Ok(())
    }
}

/// Cascaded Shadow Maps (CSM) settings stored on [`Stage`] and [`Frame`].
///
/// Mirrors `tria_shadows::CsmConfig` without coupling `tria-render` to optional
/// workspace crates.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CsmSettings {
    /// Number of cascades (`1..=4`).
    pub cascade_count: usize,
    /// Practical Split Scheme blend factor in `[0.0, 1.0]`.
    pub lambda: f32,
    /// Shadow map resolution in texels per cascade (`>= 16`).
    pub resolution: u32,
    /// Maximum shadow distance from camera (`> 0.0`).
    pub max_distance: f32,
    /// Constant depth bias (`>= 0.0`).
    pub depth_bias: f32,
    /// Normal-offset bias along surface normal (`>= 0.0`).
    pub normal_bias: f32,
}

impl Default for CsmSettings {
    fn default() -> Self {
        Self {
            cascade_count: 4,
            lambda: 0.65,
            resolution: 1024,
            max_distance: 120.0,
            depth_bias: 0.0015,
            normal_bias: 0.02,
        }
    }
}

impl CsmSettings {
    /// Validates cascade count, split blend, resolution, distance, and bias terms.
    pub fn validate(&self) -> Result<(), FrameError> {
        check(&[
            (
                "csm.cascade_count",
                self.cascade_count as f32,
                Span::Between(1.0, 4.0),
            ),
            ("csm.lambda", self.lambda, Span::Unit),
            (
                "csm.resolution",
                self.resolution as f32,
                Span::Between(16.0, 65_536.0),
            ),
            ("csm.max_distance", self.max_distance, Span::Positive),
            ("csm.depth_bias", self.depth_bias, Span::NonNegative),
            ("csm.normal_bias", self.normal_bias, Span::NonNegative),
        ])
        .map_err(FrameError::Lighting)?;
        Ok(())
    }
}

/// Unified GPU/CPU post-processing configuration.
///
/// `Default` preserves neutral parity with the reference Reinhard pipeline
/// (`bloom_enabled = false`, `ssao_enabled = false`, `exposure = 1.0`,
/// `tone_map = ToneMapMode::Reinhard`, `fxaa_enabled = false`). Use
/// [`PostProcessConfig::cinematic`] for ACES + Bloom + SSAO + FXAA defaults.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PostProcessConfig {
    /// Enable HDR bloom extraction, separable blur, and additive composite.
    pub bloom_enabled: bool,
    /// Luminance threshold above which pixels contribute to bloom (`>= 0.0`).
    pub bloom_threshold: f32,
    /// Additive bloom strength (`>= 0.0`).
    pub bloom_intensity: f32,
    /// Enable Screen-Space Ambient Occlusion (SSAO).
    pub ssao_enabled: bool,
    /// SSAO hemisphere sample radius in world/view units (`> 0.0`).
    pub ssao_radius: f32,
    /// SSAO depth bias to suppress self-occlusion (`>= 0.0`).
    pub ssao_bias: f32,
    /// SSAO darkening multiplier (`>= 0.0`).
    pub ssao_intensity: f32,
    /// Linear exposure multiplier (`> 0.0`).
    pub exposure: f32,
    /// Radial vignette strength in `[0.0, 1.0]`.
    pub vignette: f32,
    /// Radial chromatic aberration strength in `[0.0, 1.0]`.
    pub chromatic_aberration: f32,
    /// Tone-mapping operator.
    pub tone_map: ToneMapMode,
    /// Enable Fast Approximate Anti-Aliasing (FXAA).
    pub fxaa_enabled: bool,
    /// Enable Tier 0 Temporal Anti-Aliasing (TAA) with YCoCg variance clipping and persistent history.
    /// Automatically bypassed on Tier 1 WebGL2 downlevel adapters.
    pub taa_enabled: bool,
    /// Temporal history blend factor in `[0.0, 0.95]` (default `0.85`).
    pub taa_blend: f32,
    /// Enable Tier 0 Hi-Z Screen-Space Reflections (SSR).
    pub ssr_enabled: bool,
    /// SSR blend intensity in `[0.0, 1.0]` (default `0.55`).
    pub ssr_intensity: f32,
    /// Maximum view-space ray march distance for SSR (`> 0.0`, default `16.0`).
    pub ssr_max_distance: f32,
    /// Enable Tier 0 3D volumetric froxel fog (gracefully falls back to exponential fog on Tier 1).
    pub volumetric_fog_enabled: bool,
    /// Volumetric fog scattering density (`>= 0.0`, default `0.04`).
    pub volumetric_fog_density: f32,
    /// Henyey-Greenstein phase anisotropy `g` in `[-0.95, 0.95]` (default `0.55`).
    pub volumetric_fog_anisotropy: f32,
    /// Blur what lies in front of or behind the focus distance, like a camera lens.
    pub dof_enabled: bool,
    /// Distance that is sharp, in world units along the view direction from the eye
    /// (`> 0.0`, default `10.0`).
    pub dof_focus_distance: f32,
    /// Blur radius of an infinitely far point, as a share of the image height (`>= 0.0`,
    /// default `0.02`). A point at distance `d` gets `dof_aperture * |1 - focus / d|`.
    pub dof_aperture: f32,
    /// Largest blur radius as a share of the image height, in `[0.0, 0.1]` (default `0.03`).
    /// The radius never exceeds 64 pixels.
    pub dof_max_blur: f32,
    /// Smear the image along the way that the camera moved since
    /// [`Frame::prev_view_projection`]. Moving objects do not smear.
    pub motion_blur_enabled: bool,
    /// Share of the time between two frames that the shutter is open, in `[0.0, 1.0]`
    /// (default `0.5`). A streak is at most a twentieth of the image height long.
    pub motion_blur_shutter: f32,
    /// Film grain strength in `[0.0, 1.0]` (default `0.0`). The pattern follows from the pixel
    /// and [`Frame::time`] in steps of 1/24 second, so equal frames stay equal.
    pub film_grain: f32,
    /// Width in pixels of the line around selected draws, in `[0.0, 16.0]` (default `2.0`).
    /// Nothing is drawn while no draw is selected, see [`Stage::set_node_selected`].
    pub outline_width: f32,
    /// Linear RGBA of the outline where the selected object can be seen, each in
    /// `[0.0, 1.0]`. Shown as given, without tone mapping.
    pub outline_color: [f32; 4],
    /// Linear RGBA of the outline where another object hides the selected one, each in
    /// `[0.0, 1.0]`. Alpha `0.0` leaves hidden parts without an outline.
    pub outline_hidden_color: [f32; 4],
}

impl Default for PostProcessConfig {
    fn default() -> Self {
        Self::NEUTRAL
    }
}

impl PostProcessConfig {
    const NEUTRAL: Self = Self {
        bloom_enabled: false,
        bloom_threshold: 1.0,
        bloom_intensity: 0.25,
        ssao_enabled: false,
        ssao_radius: 0.5,
        ssao_bias: 0.025,
        ssao_intensity: 1.0,
        exposure: 1.0,
        vignette: 0.0,
        chromatic_aberration: 0.0,
        tone_map: ToneMapMode::Reinhard,
        fxaa_enabled: false,
        taa_enabled: false,
        taa_blend: 0.85,
        ssr_enabled: false,
        ssr_intensity: 0.55,
        ssr_max_distance: 16.0,
        volumetric_fog_enabled: false,
        volumetric_fog_density: 0.04,
        volumetric_fog_anisotropy: 0.55,
        dof_enabled: false,
        dof_focus_distance: 10.0,
        dof_aperture: 0.02,
        dof_max_blur: 0.03,
        motion_blur_enabled: false,
        motion_blur_shutter: 0.5,
        film_grain: 0.0,
        outline_width: 2.0,
        outline_color: [1.0, 0.5, 0.08, 1.0],
        outline_hidden_color: [0.15, 0.35, 0.8, 0.6],
    };

    /// Preset enabling ACES filmic tone mapping, bloom, SSAO, subtle vignette, and FXAA.
    #[must_use]
    pub const fn cinematic() -> Self {
        Self {
            bloom_enabled: true,
            bloom_threshold: 1.0,
            bloom_intensity: 0.35,
            ssao_enabled: true,
            ssao_radius: 0.5,
            ssao_bias: 0.025,
            ssao_intensity: 1.0,
            exposure: 1.0,
            vignette: 0.18,
            chromatic_aberration: 0.0,
            tone_map: ToneMapMode::Aces,
            fxaa_enabled: true,
            ..Self::NEUTRAL
        }
    }

    /// Validates all post-processing scalar ranges.
    pub fn validate(&self) -> Result<(), FrameError> {
        check(&[
            ("bloom_threshold", self.bloom_threshold, Span::NonNegative),
            ("bloom_intensity", self.bloom_intensity, Span::NonNegative),
            ("ssao_radius", self.ssao_radius, Span::Positive),
            ("ssao_bias", self.ssao_bias, Span::NonNegative),
            ("ssao_intensity", self.ssao_intensity, Span::NonNegative),
            ("exposure", self.exposure, Span::Positive),
            ("vignette", self.vignette, Span::Unit),
            (
                "chromatic_aberration",
                self.chromatic_aberration,
                Span::Unit,
            ),
            ("taa_blend", self.taa_blend, Span::Between(0.0, 0.95)),
            ("ssr_intensity", self.ssr_intensity, Span::Unit),
            ("ssr_max_distance", self.ssr_max_distance, Span::Positive),
            (
                "volumetric_fog_density",
                self.volumetric_fog_density,
                Span::NonNegative,
            ),
            (
                "volumetric_fog_anisotropy",
                self.volumetric_fog_anisotropy,
                Span::Between(-0.95, 0.95),
            ),
            (
                "dof_focus_distance",
                self.dof_focus_distance,
                Span::Positive,
            ),
            ("dof_aperture", self.dof_aperture, Span::NonNegative),
            ("dof_max_blur", self.dof_max_blur, Span::Between(0.0, 0.1)),
            ("motion_blur_shutter", self.motion_blur_shutter, Span::Unit),
            ("film_grain", self.film_grain, Span::Unit),
            (
                "outline_width",
                self.outline_width,
                Span::Between(0.0, 16.0),
            ),
        ])
        .and_then(|()| check(&self.outline_color.map(|v| ("outline_color", v, Span::Unit))))
        .and_then(|()| {
            let hidden = self.outline_hidden_color;
            check(&hidden.map(|v| ("outline_hidden_color", v, Span::Unit)))
        })
        .map_err(FrameError::InvalidEffect)?;
        Ok(())
    }
}

/// GPU-ready instanced billboard particle record (`32` bytes, 16-byte aligned).
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct ParticleInstance {
    /// World-space center `(x, y, z)` and billboard size in `w`.
    pub position_size: [f32; 4],
    /// Linear RGBA color.
    pub color: [f32; 4],
}

/// A batch of GPU-ready billboard particles with blend mode and optional sprite texture.
#[derive(Clone, Debug, Default)]
pub struct ParticleBatch {
    /// Per-particle world positions, sizes, and linear RGBA colors.
    pub instances: SharedBuffer<ParticleInstance>,
    /// When `true`, use additive blending; otherwise standard alpha blending.
    pub additive: bool,
    /// Optional sprite texture sampled across the billboard quad.
    pub texture: Option<Arc<Texture>>,
}

/// Projected or raw 3D Gaussian splat record ready for GPU EWA quad or CPU rendering.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct SplatRecord {
    /// World-space mean `(x, y, z)` when raw, or `(ndc_x, ndc_y, view_depth)` when projected.
    pub position: [f32; 3],
    /// Opacity in `[0.0, 1.0]`.
    pub opacity: f32,
    /// 3D scale `(sx, sy, sz)` when raw, or symmetric 2D conic `(a, b, c)` when projected.
    pub scale_or_conic: [f32; 3],
    /// Conservative screen-space bounding radius in pixels (used when projected).
    pub radius_px: f32,
    /// Orientation quaternion `[x, y, z, w]` (used when raw).
    pub rotation: [f32; 4],
    /// Linear RGBA color (`rgb` + `opacity` in `a`).
    pub color: [f32; 4],
}

/// A batch of Gaussian splats ready for GPU/CPU draw.
#[derive(Clone, Debug)]
pub struct SplatBatch {
    /// Splat records (back-to-front sorted when [`Self::projected`] is `true`).
    pub splats: SharedBuffer<SplatRecord>,
    /// `true` when records are pre-projected 2D EWA ellipses; `false` for raw 3D Gaussians.
    pub projected: bool,
    /// Object-to-world transform for raw 3D splats (identity for projected splats).
    pub model: Mat4,
}

impl Default for SplatBatch {
    fn default() -> Self {
        Self {
            splats: SharedBuffer::default(),
            projected: false,
            model: Mat4::IDENTITY,
        }
    }
}

/// One endpoint of a debug wireframe line segment.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct DebugLineVertex {
    /// World-space position.
    pub position: [f32; 3],
    /// Linear RGBA color.
    pub color: [f32; 4],
}

/// A batch of world-space debug line segments (`vertices.len()` must be even).
#[derive(Clone, Debug, Default, PartialEq)]
pub struct DebugLineBatch {
    /// Endpoint pairs (`[a0, b0, a1, b1, ...]`).
    pub vertices: Vec<DebugLineVertex>,
    /// Test against scene depth when `true`; draw always-on-top overlay when `false`.
    pub depth_test: bool,
}

impl DebugLineBatch {
    /// Appends one line segment `(a, b)` with uniform linear RGBA `color`.
    pub fn push_line(&mut self, a: Vec3, b: Vec3, color: [f32; 4]) {
        self.vertices.push(DebugLineVertex {
            position: a.to_array(),
            color,
        });
        self.vertices.push(DebugLineVertex {
            position: b.to_array(),
            color,
        });
    }

    /// Appends all 12 wireframe edges of an [`Aabb`].
    pub fn push_aabb(&mut self, aabb: Aabb, color: [f32; 4]) {
        let lo = aabb.min();
        let hi = aabb.max();
        let c = [
            Vec3::new(lo.x, lo.y, lo.z),
            Vec3::new(hi.x, lo.y, lo.z),
            Vec3::new(hi.x, hi.y, lo.z),
            Vec3::new(lo.x, hi.y, lo.z),
            Vec3::new(lo.x, lo.y, hi.z),
            Vec3::new(hi.x, lo.y, hi.z),
            Vec3::new(hi.x, hi.y, hi.z),
            Vec3::new(lo.x, hi.y, hi.z),
        ];
        for (i, j) in [
            (0, 1),
            (1, 2),
            (2, 3),
            (3, 0),
            (4, 5),
            (5, 6),
            (6, 7),
            (7, 4),
            (0, 4),
            (1, 5),
            (2, 6),
            (3, 7),
        ] {
            self.push_line(c[i], c[j], color);
        }
    }
}

/// Joint skinning matrix palette (`joint_world * inverse_bind_matrix`) for GPU skinning.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct SkinPalette {
    /// Joint skinning matrices indexed by vertex `JOINTS_0`.
    pub matrices: Vec<Mat4>,
}

impl SkinPalette {
    /// Creates a new skinning palette from joint matrices.
    #[must_use]
    pub fn new(matrices: Vec<Mat4>) -> Self {
        Self { matrices }
    }

    /// Validates that every matrix entry is finite.
    pub fn validate(&self) -> Result<(), FrameError> {
        if !self
            .matrices
            .iter()
            .all(|m| m.elements.iter().all(|v| v.is_finite()))
        {
            return Err(FrameError::InvalidBatch);
        }
        Ok(())
    }
}

/// Directional light, with the direction pointing towards the source.
#[derive(Clone, Copy, Debug)]
pub struct Sun {
    /// World direction from surface to light.
    pub direction: Vec3,
    /// Linear RGB radiance.
    pub color: [f32; 3],
}
impl Default for Sun {
    fn default() -> Self {
        Self {
            direction: Vec3::new(-0.5, 0.8, 0.46).try_normalize().unwrap(),
            color: [4.5, 4.25, 3.9],
        }
    }
}
/// Whether an object takes part in shadows, see [`Stage::set_node_shadows`].
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct NodeShadows {
    /// The object darkens others in the shadow maps of the sun, spot and point lights
    /// (default `true`).
    pub cast: bool,
    /// Shadow maps darken the object (default `true`). Without it every light reaches the
    /// surface, except where it faces away.
    pub receive: bool,
}
impl Default for NodeShadows {
    fn default() -> Self {
        Self {
            cast: true,
            receive: true,
        }
    }
}
/// One indexed mesh instance. Data remains valid across later scene edits.
#[derive(Debug, Clone)]
pub struct Draw {
    /// Source node.
    pub node: NodeId,
    /// Shared immutable geometry.
    pub mesh: Arc<MeshData>,
    /// Shared immutable material.
    pub material: Arc<Material>,
    /// Object-to-world matrix. Use [`Draw::set_model`] to edit this and the
    /// derived normal matrix together.
    pub model: Mat4,
    /// Previous frame's object-to-world matrix for temporal velocity / reprojection.
    pub prev_model: Mat4,
    /// Inverse-transpose for normals.
    pub normal: Mat4,
    /// Optional index into [`Frame::skin_palettes`] for GPU skeletal skinning.
    pub skin_index: Option<u32>,
    /// Active morph-target weights corresponding to `mesh.morph_targets()`.
    pub morph_weights: Vec<f32>,
    /// 32-bit visibility layer bitmask (default `u32::MAX` = all layers).
    pub layer_mask: u32,
    /// Outlined with [`PostProcessConfig::outline_color`]. Applies to triangle meshes.
    pub selected: bool,
    /// Whether the object casts and receives shadows.
    pub shadows: NodeShadows,
    /// Which copy of a node with [instances](crate::InstanceSet) this is.
    pub instance: Option<u32>,
}
impl Draw {
    /// Construct an instance with validated normal transform.
    pub fn new(
        node: NodeId,
        mesh: Arc<MeshData>,
        material: Arc<Material>,
        model: Mat4,
    ) -> Result<Self, FrameError> {
        material.validate()?;
        material.validate_secondary_uv(&mesh)?;
        let normal = model
            .inverse_transpose_affine()
            .ok_or(FrameError::Transform(node))?;
        Ok(Self {
            node,
            mesh,
            material,
            model,
            prev_model: model,
            normal,
            skin_index: None,
            morph_weights: Vec::new(),
            layer_mask: u32::MAX,
            selected: false,
            shadows: NodeShadows::default(),
            instance: None,
        })
    }
    /// Overrides the previous-frame object-to-world matrix used for motion vectors.
    #[must_use]
    pub const fn with_prev_model(mut self, prev_model: Mat4) -> Self {
        self.prev_model = prev_model;
        self
    }
    /// Associates this draw with a [`Frame::skin_palettes`] entry.
    #[must_use]
    pub fn with_skin(mut self, skin_index: u32) -> Self {
        self.skin_index = Some(skin_index);
        self
    }
    /// Sets active morph-target weights for this draw.
    #[must_use]
    pub fn with_morph_weights(mut self, morph_weights: Vec<f32>) -> Self {
        self.morph_weights = morph_weights;
        self
    }
    /// Sets the 32-bit render layer bitmask for this draw.
    #[must_use]
    pub const fn with_layer_mask(mut self, layer_mask: u32) -> Self {
        self.layer_mask = layer_mask;
        self
    }
    /// Marks this draw as selected, which outlines it.
    #[must_use]
    pub const fn with_selected(mut self, selected: bool) -> Self {
        self.selected = selected;
        self
    }
    /// Sets whether this draw casts and receives shadows.
    #[must_use]
    pub const fn with_shadows(mut self, shadows: NodeShadows) -> Self {
        self.shadows = shadows;
        self
    }
    /// Atomically updates the model and its inverse transpose. Invalid
    /// transforms leave the original draw intact.
    pub fn set_model(&mut self, model: Mat4) -> Result<(), FrameError> {
        let normal = model
            .inverse_transpose_affine()
            .ok_or(FrameError::Transform(self.node))?;
        self.model = model;
        self.normal = normal;
        Ok(())
    }
    /// Internal shared CPU/GPU admission for the authored single-sided
    /// color winding of a static reflected triangle draw. Unknown parity,
    /// posed, selected, transparent and custom surfaces retain the old
    /// two-sided reflection path. Used only with a validated frame.
    #[doc(hidden)]
    #[must_use]
    pub fn uses_reflected_static_color_culling(&self) -> bool {
        if self.mesh.topology() != Topology::TriangleList
            || self.material.double_sided
            || self.material.transparent()
            || self.material.transmission != 0.0
            || matches!(
                self.material.effective_shading_model(),
                ShadingModel::CustomShader(_)
            )
            || self.selected
            || self.skin_index.is_some()
            || !self.morph_weights.is_empty()
            || !self.model.is_affine()
        {
            return false;
        }
        // Keep the legacy sign classification for ordinary inputs. Do not
        // extend the new cull decision to overflow or an uncertain sign.
        let legacy = crate::raster::upper3_det(self.model);
        if !legacy.is_finite() || legacy >= 0.0 {
            return false;
        }
        // All entries are finite represented f32. The first multiplication
        // of each promoted triple is exact; the second and the final sum
        // are guarded by a conservative relative roundoff bound.
        let e = self.model.elements.map(f64::from);
        let terms = [
            e[0] * e[5] * e[10],
            e[4] * e[9] * e[2],
            e[8] * e[1] * e[6],
            -e[8] * e[5] * e[2],
            -e[4] * e[1] * e[10],
            -e[0] * e[9] * e[6],
        ];
        let determinant: f64 = terms.iter().sum();
        let magnitude: f64 = terms.iter().map(|term| term.abs()).sum();
        determinant < -16.0 * f64::EPSILON * magnitude
    }
    fn sort_key(
        &self,
        eye: Vec3,
        index: usize,
        posed_center: Option<Vec3>,
        parallel_view_z: Option<[f32; 4]>,
    ) -> u64 {
        let center = sort_center(&self.mesh, self.model, posed_center);
        sort_key(
            center,
            self.material.transparent(),
            eye,
            index,
            parallel_view_z,
        )
    }
}
/// Whether shadow maps draw this mesh. Blended/fully masked surfaces, lines and points let light through.
pub(crate) fn casts_shadow(mesh: &MeshData, material: &Material) -> bool {
    !material.transparent()
        && !material.fully_masked()
        && mesh.topology() == Topology::TriangleList
        && !mesh.indices().is_empty()
}
// The same rest/posed center used by CPU sorting; the canonical
// orthographic GPU path also uses it rather than a rounded world-AABB center.
fn sort_center(mesh: &MeshData, model: Mat4, posed_center: Option<Vec3>) -> Vec3 {
    posed_center.unwrap_or_else(|| {
        mesh.bounds().map_or(Vec3::ZERO, |b| {
            let [x, y, z, _] =
                model.transform_vec4([b.center().x, b.center().y, b.center().z, 1.0]);
            Vec3::new(x, y, z)
        })
    })
}

fn custom_transparent(material: &Material) -> bool {
    material.transparent()
        && matches!(
            material.effective_shading_model(),
            ShadingModel::CustomShader(_)
        )
}

/// Why an explicit perspective transparent-depth request retained the ordinary sort.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PerspectiveTransparencySortFallback {
    /// The separately represented standard rigid perspective camera was not admitted.
    UnsupportedCamera,
    /// At least one active transparent draw was outside the bounded static triangle profile.
    UnsupportedGroup,
}

/// Outcome of an explicit perspective transparent draw-center ordering request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PerspectiveTransparencySortStatus {
    /// The retained active transparent group used the shared signed camera-depth key.
    Applied,
    /// There were no active retained transparent draws to reorder.
    NoTransparentDraws,
    /// The exact ordinary sorting convention was retained for the full group.
    LegacyFallback(PerspectiveTransparencySortFallback),
}

// Initial opt-in: ordinary static alpha-blended triangles only. No mixed
// scalar units, optical/custom routes, or guessed positional pose centers.
fn perspective_transparency_surface(
    mesh: &MeshData,
    material: &Material,
    model: Mat4,
    skin_index: Option<u32>,
    morph_weights: &[f32],
    center: Vec3,
    view_z: [f32; 4],
) -> bool {
    if !material.alpha_blended()
        || material.transmission != 0.0
        || custom_transparent(material)
        || mesh.topology() != Topology::TriangleList
        || skin_index.is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !morph_weights.is_empty()
        || !mesh.morph_targets().is_empty()
        || !model.is_affine()
        || !center.is_finite()
    {
        return false;
    }
    // Preserve the exact existing widened signed-depth operation order.
    // Do not admit a request whose represented key would saturate.
    let [x, y, z] = center.to_array().map(f64::from);
    let [zx, zy, zz, offset] = view_z.map(f64::from);
    let depth = -(x * zx + y * zy + z * zz + offset);
    depth.is_finite() && depth.abs() <= f64::from(f32::MAX)
}

// A shared represented view Z depth coordinate excludes lateral eye
// distance. The existing orthographic path and the explicit canonical
// perspective path use the same signed depth arithmetic. Widen the finite row dot
// and camera offset before converting to f32, so ordinary translated
// cameras retain relative depth without intermediate f32 overflow.
// Do not mix the legacy distance units into a canonical depth group.
fn parallel_transparency_depth(center: Vec3, view_z: [f32; 4]) -> f32 {
    let [x, y, z] = center.to_array().map(f64::from);
    let [zx, zy, zz, offset] = view_z.map(f64::from);
    let depth = -(x * zx + y * zy + z * zz + offset);
    if !depth.is_finite() {
        return f32::NEG_INFINITY;
    }
    let max = f64::from(f32::MAX);
    let depth = depth.clamp(-max, max) as f32;
    // Equal signed zeros are a real depth tie, not distinct sort keys.
    if depth == 0.0 { 0.0 } else { depth }
}

// Ascending integer order equivalent to descending finite signed f32 order
// (and the explicit negative-infinity sentinel). Keep original index ties.
fn descending_signed_depth_key(depth: f32) -> u32 {
    let bits = depth.to_bits();
    let ascending = if bits & 0x8000_0000 != 0 {
        !bits
    } else {
        bits ^ 0x8000_0000
    };
    !ascending
}

// Opaque first, near to far by eye distance; transparent center order is
// far to near. The canonical orthographic lane uses signed parallel depth.
// Ties keep original index; legacy positive distance encoding is unchanged.
fn sort_key(
    center: Vec3,
    transparent: bool,
    eye: Vec3,
    index: usize,
    parallel_view_z: Option<[f32; 4]>,
) -> u64 {
    let depth = match (transparent, parallel_view_z) {
        (true, Some(view_z)) => {
            descending_signed_depth_key(parallel_transparency_depth(center, view_z))
        }
        (transparent, _) => {
            let distance = (center - eye).length_squared().to_bits() & 0x7FFF_FFFF;
            if transparent {
                0xFFFF_FFFF - distance
            } else {
                distance
            }
        }
    };
    (u64::from(depth) << 32) | (index as u64 & 0xFFFF_FFFF)
}
// No per-vertex work is needed for the typical static/normal-only draw.
fn has_positional_pose(mesh: &MeshData, weights: &[f32], skin: Option<&SkinPalette>) -> bool {
    let skin_moves = skin.filter(|p| !p.matrices.is_empty()).is_some_and(|p| {
        let max = p.matrices.len() - 1;
        mesh.active_skin_joints()
            .iter()
            .any(|&j| p.matrices[usize::from(j).min(max)] != Mat4::IDENTITY)
    });
    skin_moves
        || weights
            .iter()
            .zip(mesh.morph_targets())
            .any(|(&weight, target)| weight != 0.0 && !target.position_deltas.is_empty())
}

#[derive(Default)]
struct CheckedMaterials {
    last: Option<*const Material>,
    seen: HashSet<*const Material>,
}
impl CheckedMaterials {
    fn check(&mut self, material: &Arc<Material>) -> Result<(), FrameError> {
        let key = Arc::as_ptr(material);
        if self.last != Some(key) {
            if self.seen.insert(key) {
                material.validate()?;
            }
            self.last = Some(key);
        }
        Ok(())
    }
}
/// Geometric triangle hit in a frame.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Pick {
    /// Source node.
    pub node: NodeId,
    /// Draw index within this snapshot.
    pub draw: usize,
    /// Local triangle index.
    pub triangle: usize,
    /// World position of the hit.
    pub position: Vec3,
    /// Ray distance in world units.
    pub distance: f32,
    /// Interpolated texture coordinates.
    pub uv: [f32; 2],
    /// Which copy of a node with [instances](crate::InstanceSet) was hit.
    pub instance: Option<u32>,
}
/// Geometric primitive selected by [`Frame::pick_pixel`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PickPrimitive {
    /// Ordinal of the mesh's original indexed triangle.
    Triangle(usize),
    /// Ordinal in the viewport-expanded triangle list of [`Frame::flat_triangles`].
    /// A dashed segment, join or sprite may produce multiple triangles; this
    /// ordinal is not an index into the original line or point mesh.
    FlatTriangle(usize),
}

/// Nearest geometrically covered pixel in the current frame.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PixelPick {
    /// Source node.
    pub node: NodeId,
    /// Draw index in this snapshot.
    pub draw: usize,
    /// Selected primitive.
    pub primitive: PickPrimitive,
    /// World position on the selected raster geometry, using perspective-correct
    /// interpolation before depth quantization. Styled primitives are on the
    /// viewport-expanded geometry, not necessarily on the source line or point.
    pub position: Vec3,
    /// Unjittered WebGPU depth in `[0, 1)`; smaller values are nearer.
    pub depth: f32,
    /// Perspective-correct UV. Raw mesh UV for triangles; texture-transformed
    /// UV for flat geometry, matching [`crate::FlatVertex`].
    pub uv: [f32; 2],
}
/// Nearest geometric raw PointList point at a pixel, independent of other
/// topology and alpha/compositing. Returned by [`Frame::pick_raw_point_pixel`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RawPointPixelPick {
    /// Source node.
    pub node: NodeId,
    /// Draw index in this snapshot.
    pub draw: usize,
    /// Original occurrence ordinal in the mesh index array.
    pub occurrence: usize,
    /// Original vertex index stored at that occurrence.
    pub vertex: u32,
    /// Current posed world position of the point itself.
    pub position: Vec3,
    /// Unjittered WebGPU depth in `[0, 1)`; smaller is nearer.
    pub depth: f32,
    /// Original vertex UV, before material texture transforms.
    pub uv: [f32; 2],
}
/// Portable backend input, independent of the mutable stage.
#[derive(Clone, Debug)]
pub struct Frame {
    /// WebGPU projection times view.
    pub view_projection: Mat4,
    /// Camera world-to-view matrix (defaults to [`Mat4::IDENTITY`] when built via [`Frame::new`]).
    pub view: Mat4,
    /// Camera view-to-clip projection matrix (defaults to [`Mat4::IDENTITY`] when built via [`Frame::new`]).
    pub projection: Mat4,
    /// Saved unjittered camera projection. While jitter is active on a
    /// combined-only frame (no separate view/projection matrices), this slot
    /// retains the original combined view-projection instead, to preserve
    /// the exact matrix without adding required public struct fields.
    /// Use [`Self::unjittered_projection_matrix`] and
    /// [`Self::unjittered_view_projection`] to obtain their respective matrices.
    pub unjittered_projection: Mat4,
    /// Current absolute subpixel NDC camera jitter offset `[dx, dy]`.
    /// Use [`Self::apply_subpixel_jitter`] to change it and keep the matrices in sync.
    pub jitter_offset: [f32; 2],
    /// Previous frame's unjittered view-projection matrix for temporal reprojection.
    pub prev_view_projection: Mat4,
    /// Camera world position.
    pub eye: Vec3,
    /// Elapsed scene time in seconds for animated shaders and particles.
    pub time: f32,
    /// Linear background.
    pub clear: [f32; 4],
    /// Ambient light in linear RGB.
    pub ambient: [f32; 3],
    /// Primary directional light.
    pub sun: Sun,
    /// Multi-light PBR rig (point, spot, hemisphere, SH IBL, atmospheric fog).
    pub lights: LightingRig,
    /// Optional Image-Based Lighting sky or HDR equirectangular environment.
    pub environment: Option<IblData>,
    /// Optional Cascaded Shadow Maps configuration.
    pub csm: Option<CsmSettings>,
    /// Post-processing pipeline parameters (bloom, SSAO, exposure, tone mapping, FXAA).
    pub post_process: PostProcessConfig,
    /// Opaque then transparent mesh instances.
    pub draws: Vec<Draw>,
    /// Opaque instances outside the camera whose sun shadow can still fall inside it, or
    /// that a point or spot light with a shadow can see.
    ///
    /// [`Stage::extract`] fills this when culling. Shadow passes draw it together with
    /// [`Self::draws`], color passes and picking ignore it. The list is built for
    /// [`Self::sun`], [`Self::csm`] and [`Self::lights`] as extracted, so change those on
    /// the [`Stage`].
    pub shadow_casters: Vec<Draw>,
    /// Many copies of one mesh each, from [`Stage::extract_instanced`]. Only the GPU renderer
    /// draws them as they are, and [`Self::expand_instances`] turns them into ordinary draws.
    pub instance_batches: Vec<InstanceBatch>,
    /// Box around everything on the stage that can cast a shadow, inside and outside the
    /// camera. [`Stage::extract`] measures it before culling, and [`Self::shadow_bounds`]
    /// reads it, so a shadow map that covers the scene does not depend on culling.
    pub caster_bounds: Option<Aabb>,
    /// GPU skeletal skinning joint-matrix palettes referenced by [`Draw::skin_index`].
    pub skin_palettes: Vec<SkinPalette>,
    /// GPU/CPU billboard particle batches.
    pub particle_batches: Vec<ParticleBatch>,
    /// Projected or raw 3D Gaussian splat batches.
    pub splat_batches: Vec<SplatBatch>,
    /// Gaussian clouds that stay on the GPU and need no work when the camera moves.
    pub splat_clouds: Vec<SplatCloudBatch>,
    /// Snapshotted custom compiled WGSL shaders referenced by [`ShadingModel::CustomShader`].
    pub custom_shaders: HashMap<ShaderHandle, Arc<CustomShaderSource>>,
    /// World-space debug line batches.
    pub debug_lines: Vec<DebugLineBatch>,
    /// Active camera layer bitmask (default `u32::MAX`).
    pub layer_mask: u32,
    /// World planes that cut the meshes open, at most [`Frame::MAX_CLIP_PLANES`]. What is left of a
    /// triangle has `normal.dot(point) + constant >= 0` for every plane.
    ///
    /// Lines, points and sprites are cut too. Splats, particles, debug lines and materials with a
    /// shader of their own are not, nor are shadows unless [`Self::clip_shadows`] says so.
    /// [`Self::pick`] hits what is left and [filled cuts](Self::clip_caps), [`Self::pick_pixel`]
    /// only what is left. Entry points of the CPU renderer that bind something to single draws
    /// leave meshes whole. The inside of a mesh is seen where its material is double sided.
    pub clip_planes: Vec<ClipPlane>,
    /// The planes cut what the meshes hide from the lights too. Without it they keep the shadow of
    /// the whole mesh.
    pub clip_shadows: bool,
    /// What a cut looks like where it opens a solid. A mesh is a solid if its material is opaque,
    /// single sided and without a cutoff, so close it. `None` shows nothing there.
    ///
    /// The cut is painted where the inside of the mesh would be seen. That is right for solids that
    /// share no space, as real parts do not. A mesh that stands within the material of another is
    /// not hidden by the cut through that one. A call of the CPU renderer that names single draws
    /// cuts them and fills nothing.
    pub clip_caps: Option<ClipCaps>,
    /// How wide the sun is, as its width at a distance of one (`>= 0.0`). The edge of a shadow
    /// in the maps of [`Frame::csm`] gets as wide as this times the distance to what casts it:
    /// sharp at the foot of a pole, soft at its top. `0.0` (default) keeps every edge sharp, a hazy
    /// day is about `0.05`, and the sun of a clear one is `0.009`, which needs fine shadow maps to
    /// show.
    pub sun_softness: f32,
}
impl Frame {
    /// The most planes that can cut a frame.
    pub const MAX_CLIP_PLANES: usize = 6;

    /// Empty frame with a warm key light and a cool ambient fill.
    pub fn new(view_projection: Mat4, eye: Vec3) -> Self {
        Self {
            view_projection,
            view: Mat4::IDENTITY,
            projection: Mat4::IDENTITY,
            unjittered_projection: Mat4::IDENTITY,
            jitter_offset: [0.0, 0.0],
            prev_view_projection: view_projection,
            eye,
            time: 0.0,
            clear: [0.006, 0.012, 0.025, 1.],
            ambient: [0.24, 0.275, 0.34],
            sun: Sun::default(),
            lights: LightingRig::default(),
            environment: None,
            csm: None,
            post_process: PostProcessConfig::default(),
            draws: vec![],
            shadow_casters: vec![],
            instance_batches: Vec::new(),
            caster_bounds: None,
            skin_palettes: Vec::new(),
            particle_batches: Vec::new(),
            splat_batches: Vec::new(),
            splat_clouds: Vec::new(),
            custom_shaders: HashMap::new(),
            debug_lines: Vec::new(),
            clip_planes: Vec::new(),
            clip_shadows: false,
            clip_caps: None,
            sun_softness: 0.0,
            layer_mask: u32::MAX,
        }
    }
    /// Empty frame carrying separate `view` and `projection` matrices alongside their product.
    pub fn new_with_camera(view: Mat4, projection: Mat4, eye: Vec3) -> Self {
        let mut frame = Self::new(projection.mul_mat4(view), eye);
        frame.view = view;
        frame.projection = projection;
        frame.unjittered_projection = projection;
        frame
    }
    fn jitter_active(&self) -> bool {
        self.jitter_offset != [0.0, 0.0]
    }

    fn has_camera_matrices(&self) -> bool {
        // Identity is not an invalid view: a camera at the origin looking
        // along -Z has exactly that view. A supplied projection OR view is
        // sufficient. Legacy callers may fill the public matrices directly.
        // When jitter is active, the saved slot alone cannot identify a
        // separate camera because a combined-only frame uses it as storage.
        self.view != Mat4::IDENTITY
            || self.projection != Mat4::IDENTITY
            || (!self.jitter_active() && self.unjittered_projection != Mat4::IDENTITY)
    }

    /// Returns the unjittered camera projection matrix, falling back to
    /// [`Self::projection`] before the first jitter is applied. For a
    /// combined-only frame this remains identity: there is no known separate
    /// camera projection, even while its combined matrix is jittered.
    #[must_use]
    pub fn unjittered_projection_matrix(&self) -> Mat4 {
        if self.jitter_active() {
            if self.has_camera_matrices() {
                // Identity itself is a possible unjittered projection.
                self.unjittered_projection
            } else {
                self.projection
            }
        } else if self.unjittered_projection != Mat4::IDENTITY {
            self.unjittered_projection
        } else {
            self.projection
        }
    }

    // The existing canonical right-handed orthographic projection shape.
    // Do not infer a separate camera from a combined-only matrix.
    fn canonical_orthographic_projection(&self) -> Option<Mat4> {
        let projection = self.unjittered_projection_matrix();
        let e = projection.elements;
        if !projection.is_finite()
            || e[0] == 0.0
            || e[5] == 0.0
            || e[10] >= 0.0
            || e[14] > 0.0
            || e[15] != 1.0
            || [e[1], e[2], e[3], e[4], e[6], e[7], e[8], e[9], e[11]]
                .into_iter()
                .any(|v| v != 0.0)
        {
            return None;
        }
        Some(projection)
    }

    /// Internal shared CPU/GPU scale for the existing isotropic raw splat
    /// fallback. Only a separately represented, canonical right-handed
    /// orthographic projection supplies non-unit XY scales. Unknown,
    /// combined-only, custom and unit/identity projections retain the legacy
    /// footprint. Read the unjittered projection, not the view-projection:
    /// camera translation and subpixel jitter do not change its XY scale.
    #[doc(hidden)]
    #[must_use]
    pub fn raw_splat_orthographic_scales(&self) -> Option<[f32; 2]> {
        let e = self.canonical_orthographic_projection()?.elements;
        let scales = [e[0].abs(), e[5].abs()];
        (scales != [1.0, 1.0]).then_some(scales)
    }

    /// Internal built-in mesh shading view direction, from the surface toward
    /// a separately represented standard right-handed orthographic camera.
    /// Its rays are parallel, including at unit zoom and with image shifts.
    /// Combined-only, perspective, inconsistent or nonstandard camera
    /// matrices retain the existing eye-relative shading path. This is
    /// independent of eye position, fog distance and subpixel jitter.
    #[doc(hidden)]
    #[must_use]
    pub fn orthographic_mesh_view_direction(&self) -> Option<Vec3> {
        let projection = self.canonical_orthographic_projection()?;
        let e = self.view.elements;
        if !self.view.is_finite()
            || [e[3], e[7], e[11], e[15]] != [0.0, 0.0, 0.0, 1.0]
            || projection.mul_mat4(self.view) != self.unjittered_view_projection()
        {
            return None;
        }
        let right = Vec3::new(e[0], e[4], e[8]);
        let up = Vec3::new(e[1], e[5], e[9]);
        let back = Vec3::new(e[2], e[6], e[10]);
        // Recognize an ordinary rigid camera, allowing only represented
        // f32 roundoff in its orthonormal axes. Reject singular, scaled,
        // sheared or reflected custom views rather than infer new semantics.
        const AXIS_TOLERANCE: f32 = 1e-4;
        if [right, up, back]
            .into_iter()
            .any(|axis| (axis.length_squared() - 1.0).abs() > AXIS_TOLERANCE)
            || right.dot(up).abs() > AXIS_TOLERANCE
            || right.dot(back).abs() > AXIS_TOLERANCE
            || up.dot(back).abs() > AXIS_TOLERANCE
        {
            return None;
        }
        // Parallel rays annihilate both view X and Y rows. Their cross
        // product is the actual world direction; a right-handed view
        // points it toward the camera. The same construction is used by
        // the built-in GPU shader, only after this validated flag is set.
        let ray = right.cross(up);
        if ray.dot(back) <= 0.0 {
            return None;
        }
        ray.try_normalize()
    }

    // Use the same camera eligibility as the established parallel shading
    // path, but measure the represented view Z row (including translation).
    fn canonical_orthographic_view_z(&self) -> Option<[f32; 4]> {
        self.orthographic_mesh_view_direction()?;
        let e = self.view.elements;
        Some([e[2], e[6], e[10], e[14]])
    }

    /// Internal standard orthographic transparent sorting view Z row. A
    /// frame containing an active custom transparent draw keeps its entire
    /// transparent lane in the legacy eye-distance convention. The custom
    /// GPU pass remains separate; never mix the two scalar order metrics.
    #[doc(hidden)]
    #[must_use]
    pub fn orthographic_transparency_sort_view_z(&self) -> Option<[f32; 4]> {
        let view_z = self.canonical_orthographic_view_z()?;
        if self.draws.iter().any(|draw| {
            (draw.layer_mask & self.layer_mask) != 0
                && !draw.mesh.indices().is_empty()
                && !draw.material.fully_masked()
                && custom_transparent(&draw.material)
        }) {
            return None;
        }
        Some(view_z)
    }

    // A separate standard RH perspective camera, including a coherent
    // represented jitter from Frame::apply_subpixel_jitter. Neither the
    // combined-only matrix nor a custom/skewed/off-axis view is guessed.
    fn canonical_perspective_transparency_view_z(&self) -> Option<[f32; 4]> {
        let projection = self.unjittered_projection_matrix();
        let p = projection.elements;
        if !projection.is_finite()
            || p[0] <= 0.0
            || p[5] <= 0.0
            || p[10] >= -1.0
            || p[14] >= 0.0
            || p[11] != -1.0
            || p[15] != 0.0
            || [p[1], p[2], p[3], p[4], p[6], p[7], p[8], p[9], p[12], p[13]]
                .into_iter()
                .any(|v| v != 0.0)
            || !self.view.is_affine()
            || !self.eye.is_finite()
            || !self.jitter_offset.iter().all(|v| v.is_finite())
        {
            return None;
        }
        let represented = if self.jitter_active() {
            Mat4::from_translation(Vec3::new(self.jitter_offset[0], self.jitter_offset[1], 0.0))
                .mul_mat4(projection)
        } else {
            projection
        };
        let vp = represented.mul_mat4(self.view);
        if !represented.is_finite()
            || !vp.is_finite()
            || vp.inverse().is_none()
            || represented != self.projection
            || vp != self.view_projection
        {
            return None;
        }
        let e = self.view.elements;
        let right = Vec3::new(e[0], e[4], e[8]);
        let up = Vec3::new(e[1], e[5], e[9]);
        let back = Vec3::new(e[2], e[6], e[10]);
        const TOLERANCE: f32 = 1e-4;
        if [right, up, back]
            .into_iter()
            .any(|axis| (axis.length_squared() - 1.0).abs() > TOLERANCE)
            || right.dot(up).abs() > TOLERANCE
            || right.dot(back).abs() > TOLERANCE
            || up.dot(back).abs() > TOLERANCE
            || right.cross(up).dot(back) <= 0.0
        {
            return None;
        }
        let eye = self
            .view
            .transform_vec4([self.eye.x, self.eye.y, self.eye.z, 1.0]);
        if eye.iter().any(|v| !v.is_finite())
            || eye[..3].iter().any(|v| v.abs() > TOLERANCE)
            || eye[3] != 1.0
        {
            return None;
        }
        Some([e[2], e[6], e[10], e[14]])
    }

    /// Shared native explicit perspective transparency admission. Only
    /// retained active transparent draws determine the group status.
    /// The returned row is absent on ordinary fallback or an empty group.
    #[doc(hidden)]
    #[must_use]
    pub fn perspective_transparency_sort_admission(
        &self,
    ) -> (Option<[f32; 4]>, PerspectiveTransparencySortStatus) {
        use PerspectiveTransparencySortFallback as Fallback;
        use PerspectiveTransparencySortStatus as Status;
        let mut active = self
            .draws
            .iter()
            .filter(|draw| {
                (draw.layer_mask & self.layer_mask) != 0
                    && !draw.mesh.indices().is_empty()
                    && !draw.material.fully_masked()
                    && draw.material.transparent()
            })
            .peekable();
        if active.peek().is_none() {
            return (None, Status::NoTransparentDraws);
        }
        let Some(view_z) = self.canonical_perspective_transparency_view_z() else {
            return (None, Status::LegacyFallback(Fallback::UnsupportedCamera));
        };
        if !active.all(|draw| {
            perspective_transparency_surface(
                &draw.mesh,
                &draw.material,
                draw.model,
                draw.skin_index,
                &draw.morph_weights,
                sort_center(&draw.mesh, draw.model, None),
                view_z,
            )
        }) {
            return (None, Status::LegacyFallback(Fallback::UnsupportedGroup));
        }
        (Some(view_z), Status::Applied)
    }

    /// Internal standard GPU sort value using the CPU rest/posed center
    /// and the same signed camera-depth scalar (canonical orthographic or
    /// explicitly admitted perspective). Compute the validated view Z row
    /// once per snapshot, not once per draw.
    #[doc(hidden)]
    #[must_use]
    pub fn orthographic_transparent_depth(
        draw: &Draw,
        posed_center: Option<Vec3>,
        view_z: [f32; 4],
    ) -> f32 {
        parallel_transparency_depth(sort_center(&draw.mesh, draw.model, posed_center), view_z)
    }

    /// Internal shared CPU/GPU footprint for the canonical orthographic
    /// scale. The caller computes legacy pixel sigmas with its original
    /// arithmetic; this candidate retains the existing low-pass and radius
    /// convention. If the scaled footprint cannot be represented by finite
    /// positive variances, determinant and conic, keep the legacy path.
    #[doc(hidden)]
    #[must_use]
    pub fn raw_splat_orthographic_footprint(
        scales: [f32; 2],
        legacy_pixel_sigmas: [f32; 2],
        max_radius: f32,
    ) -> Option<([f32; 3], f32)> {
        if !scales.into_iter().all(|v| v.is_finite() && v > 0.0)
            || !legacy_pixel_sigmas
                .into_iter()
                .all(|v| v.is_finite() && v >= 0.0)
            || !max_radius.is_finite()
            || max_radius < 1.0
        {
            return None;
        }
        let vx = (legacy_pixel_sigmas[0] * scales[0]).powi(2) + 0.3;
        let vy = (legacy_pixel_sigmas[1] * scales[1]).powi(2) + 0.3;
        let det = vx * vy;
        if !vx.is_finite() || !vy.is_finite() || !det.is_finite() || det <= 0.0 {
            return None;
        }
        let det = det.max(1e-6);
        let conic = [vy / det, 0.0, vx / det];
        let radius = (3.0 * vx.max(vy).sqrt()).clamp(1.0, max_radius);
        if !conic[0].is_finite()
            || !conic[2].is_finite()
            || conic[0] <= 0.0
            || conic[2] <= 0.0
            || !radius.is_finite()
        {
            return None;
        }
        Some((conic, radius))
    }

    /// Returns the unjittered view-projection matrix used by CSM, culling,
    /// picking, and CPU reference rendering, regardless of the current jitter.
    #[must_use]
    pub fn unjittered_view_projection(&self) -> Mat4 {
        if self.jitter_active() {
            if self.has_camera_matrices() {
                self.unjittered_projection.mul_mat4(self.view)
            } else {
                // Frame::new carries only the combined matrix. Recover the
                // original from its saved slot, not by undoing a rounded shift.
                self.unjittered_projection
            }
        } else {
            self.view_projection
        }
    }
    /// Two rows that turn a point of clip space into its distance from the eye along the view
    /// direction: `dot(rows[0], p) / dot(rows[1], p)` with `p = [ndc_x, ndc_y, depth, 1]`.
    ///
    /// Derived from [`Self::view_projection`] and [`Self::eye`] alone, so [`Self::view`] may be
    /// the identity. Works for perspective and orthographic cameras.
    #[must_use]
    pub fn view_distance_rows(&self) -> [[f32; 4]; 2] {
        let e = self.view_projection.elements;
        let row = |i: usize| [e[i], e[i + 4], e[i + 8], e[i + 12]];
        let length = |r: [f32; 4]| Vec3::new(r[0], r[1], r[2]).length();
        // Clip w grows along the view of a perspective camera and depth along any view.
        let (w, z) = (row(3), row(2));
        let plane = if length(w) > 1e-6 {
            w.map(|v| v / length(w))
        } else {
            let [x, y, z, _] = z.map(|v| v / length(z).max(1e-30));
            [x, y, z, -Vec3::new(x, y, z).dot(self.eye)]
        };
        let inverse = self.view_projection.inverse().unwrap_or(Mat4::IDENTITY);
        let columns = inverse.elements.as_chunks::<4>().0;
        let distance =
            std::array::from_fn(|c| (0..4).map(|r| plane[r] * columns[c][r]).sum::<f32>());
        [distance, std::array::from_fn(|c| columns[c][3])]
    }
    /// Whether any draw gets an outline.
    #[must_use]
    pub fn has_outline(&self) -> bool {
        self.post_process.outline_width > 0.0 && self.draws.iter().any(|d| self.outlines(d))
    }
    /// Whether this draw is one of those that [`Self::has_outline`] looks for.
    #[must_use]
    pub fn outlines(&self, draw: &Draw) -> bool {
        draw.selected
            && !draw.material.fully_masked()
            && (draw.layer_mask & self.layer_mask) != 0
            && draw.mesh.topology() == Topology::TriangleList
            && !draw.mesh.indices().is_empty()
    }
    /// Sets an absolute subpixel NDC jitter offset on this camera. Calling
    /// this repeatedly replaces, rather than accumulates, earlier offsets.
    /// Passing `[0.0, 0.0]` restores the unjittered matrices exactly.
    ///
    /// A separate camera updates both projection and view-projection. A
    /// combined-only [`Frame::new`] updates just the combined matrix; its
    /// identity projection/view remain unknown, not inferred from the product.
    /// If both supplied matrices are identity they are indistinguishable
    /// from a combined-only camera and use the combined path.
    ///
    /// The unjittered accessors (and previous-frame temporal history) retain
    /// their original values across replacement and reset. Rebuild the frame
    /// or reset jitter before editing the public camera matrices directly.
    /// Rejects nonfinite offsets or invalid/unrepresentable camera states
    /// without changing the frame. A synthetic separate camera whose shifted
    /// projection and view would both equal identity at a nonzero offset is
    /// unrepresentable as separate in the public identity-sentinel fields.
    pub fn apply_subpixel_jitter(&mut self, offset_ndc: [f32; 2]) -> Result<(), FrameError> {
        if !offset_ndc.iter().all(|v| v.is_finite()) {
            return Err(FrameError::InvalidCamera);
        }
        let separate = self.has_camera_matrices();
        let base_proj = self.unjittered_projection_matrix();
        let base_vp = if separate {
            base_proj.mul_mat4(self.view)
        } else {
            self.unjittered_view_projection()
        };
        let reset = offset_ndc == [0.0, 0.0];
        let shift = Mat4::from_translation(Vec3::new(offset_ndc[0], offset_ndc[1], 0.0));

        let (projection, view_projection, saved) = if separate {
            let projection = if reset {
                base_proj
            } else {
                shift.mul_mat4(base_proj)
            };
            let view_projection = if reset {
                base_vp
            } else {
                projection.mul_mat4(self.view)
            };
            (projection, view_projection, base_proj)
        } else {
            let view_projection = if reset {
                base_vp
            } else {
                shift.mul_mat4(base_vp)
            };
            // No separate projection was supplied. Keep its identity
            // sentinel visible through the projection accessor and save
            // only the exact combined matrix until jitter is cleared.
            let saved = if reset { Mat4::IDENTITY } else { base_vp };
            (self.projection, view_projection, saved)
        };
        // Do not allow a synthetic separate camera (such as a pure
        // translation projection) to collide with the combined-only marker
        // after applying a nonzero offset. Standard perspective and
        // orthographic projections cannot make this transition.
        if (separate && !reset && self.view == Mat4::IDENTITY && projection == Mat4::IDENTITY)
            || !projection.is_finite()
            || base_vp.inverse().is_none()
            || view_projection.inverse().is_none()
        {
            return Err(FrameError::InvalidCamera);
        }

        self.projection = projection;
        self.view_projection = view_projection;
        self.unjittered_projection = saved;
        self.jitter_offset = offset_ndc;
        Ok(())
    }
    /// World box to fit when one sun shadow map covers the whole scene, as for cameras
    /// without a separate perspective [`Self::projection`]: [`Self::caster_bounds`] and the
    /// opaque triangle meshes in this frame.
    #[must_use]
    pub fn shadow_bounds(&self) -> Option<Aabb> {
        self.draws
            .iter()
            .chain(&self.shadow_casters)
            .filter(|d| d.layer_mask & self.layer_mask != 0 && d.shadows.cast)
            .filter(|d| casts_shadow(&d.mesh, &d.material))
            .filter_map(|d| {
                let skin = d.skin_index;
                let skin = skin.and_then(|i| self.skin_palettes.get(i as usize));
                let local = posed_bounds(&d.mesh, &d.morph_weights, skin)?;
                let [low, high] = WorldBounds::new(local, d.model).corners();
                Aabb::new(low, high)
            })
            .chain(self.caster_bounds)
            // Nodes that stand still are among the caster bounds already.
            .chain(self.instance_batches.iter().filter_map(|batch| {
                let d = &batch.draw;
                let casts = d.layer_mask & self.layer_mask != 0
                    && !batch.is_still()
                    && d.shadows.cast
                    && casts_shadow(&d.mesh, &d.material);
                casts.then(|| batch.bounds()).flatten()
            }))
            .reduce(Aabb::union)
    }
    /// Validate projection, lighting, post-processing, materials, world transforms, and batches.
    pub fn validate(&self) -> Result<(), FrameError> {
        self.validate_globals()?;
        if !self.instance_batches.iter().all(InstanceBatch::is_sound) {
            return Err(FrameError::InvalidBatch);
        }
        // Instances share materials, so check each allocation once.
        let mut checked = CheckedMaterials::default();
        let copied = self.instance_batches.iter();
        let copied = copied.filter(|b| !b.is_hidden()).map(|b| &b.draw);
        for d in self.draws.iter().chain(&self.shadow_casters).chain(copied) {
            checked.check(&d.material)?;
            if !d.prev_model.is_affine() || d.model.inverse_transpose_affine() != Some(d.normal) {
                return Err(FrameError::Transform(d.node));
            }
            self.validate_attachments(d)?;
        }
        Ok(())
    }
    fn validate_attachments(&self, d: &Draw) -> Result<(), FrameError> {
        d.material.validate_secondary_uv(&d.mesh)?;
        if let Some(skin_idx) = d.skin_index
            && (skin_idx as usize) >= self.skin_palettes.len()
        {
            return Err(FrameError::StaleResource(d.node));
        }
        if !d.morph_weights.iter().all(|w| w.is_finite()) {
            return Err(FrameError::InvalidBatch);
        }
        if let ShadingModel::CustomShader(handle) = d.material.effective_shading_model()
            && !self.custom_shaders.contains_key(&handle)
        {
            return Err(FrameError::StaleResource(d.node));
        }
        Ok(())
    }
    fn validate_globals(&self) -> Result<(), FrameError> {
        if !self.eye.is_finite()
            || !self.time.is_finite()
            || !self.jitter_offset[0].is_finite()
            || !self.jitter_offset[1].is_finite()
            || !self.unjittered_projection.is_finite()
            || !self.prev_view_projection.is_finite()
            || self.view_projection.inverse().is_none()
        {
            return Err(FrameError::InvalidCamera);
        }
        radiance("sun.color", self.sun.color).map_err(FrameError::Lighting)?;
        radiance("ambient", self.ambient).map_err(FrameError::Lighting)?;
        check(&self.clear.map(|value| ("clear", value, Span::Unit)))
            .map_err(FrameError::Lighting)?;
        if self.sun.direction.try_normalize().is_none() {
            return Err(FrameError::Lighting(FieldIssue {
                field: "sun.direction length",
                value: self.sun.direction.length(),
                expected: "a finite vector that is not zero, pointing from surfaces to the sun",
            }));
        }
        self.lights.validate_local().map_err(FrameError::Lighting)?;
        self.post_process.validate()?;
        if let Some(csm) = &self.csm {
            csm.validate()?;
        }
        ClipPlane::validate(&self.clip_planes)?;
        if let Some(ClipCaps::Color(color)) = self.clip_caps {
            let rows = color.map(|c| ("clip_caps", c, Span::NonNegative));
            check(&rows).map_err(FrameError::Lighting)?;
        }
        check(&[("sun_softness", self.sun_softness, Span::NonNegative)])
            .map_err(FrameError::Lighting)?;
        if let Some(env) = &self.environment {
            env.validate()?;
        }
        for palette in &self.skin_palettes {
            palette.validate()?;
        }
        for shader in self.custom_shaders.values() {
            shader.validate()?;
        }
        for batch in &self.debug_lines {
            if !batch.vertices.len().is_multiple_of(2)
                || !batch.vertices.iter().all(|v| {
                    v.position.iter().all(|c| c.is_finite())
                        && v.color.iter().all(|c| c.is_finite())
                })
            {
                return Err(FrameError::InvalidBatch);
            }
        }
        for batch in &self.particle_batches {
            if !batch.instances.validate_once(|all| {
                all.iter().all(|p| {
                    p.position_size.iter().all(|c| c.is_finite())
                        && p.color.iter().all(|c| c.is_finite())
                })
            }) {
                return Err(FrameError::InvalidBatch);
            }
        }
        for batch in &self.splat_batches {
            if !batch.model.elements.iter().all(|c| c.is_finite())
                || !batch.splats.validate_once(|all| {
                    all.iter().all(|s| {
                        s.position.iter().all(|c| c.is_finite())
                            && s.opacity.is_finite()
                            && s.scale_or_conic.iter().all(|c| c.is_finite())
                            && s.radius_px.is_finite()
                            && s.rotation.iter().all(|c| c.is_finite())
                            && s.color.iter().all(|c| c.is_finite())
                    })
                })
            {
                return Err(FrameError::InvalidBatch);
            }
        }
        if (self.splat_clouds.iter()).any(|c| !c.model.is_affine() || c.model.inverse().is_none()) {
            return Err(FrameError::InvalidBatch);
        }
        Ok(())
    }
    /// Conservative posed world-bounds center for a transparent, potentially
    /// position-deformed draw. The GPU renderer uses this same center when
    /// sorting blended draws. Returns `None` for rest/opaque draws or an
    /// unknown pose extent so callers retain their ordinary rest sort.
    ///
    /// This is a draw-center distance heuristic, not exact per-triangle
    /// transparency ordering or order-independent transparency.
    #[must_use]
    pub fn posed_transparency_center(&self, draw: &Draw) -> Option<Vec3> {
        if !draw.material.transparent() {
            return None;
        }
        let skin = draw
            .skin_index
            .and_then(|i| self.skin_palettes.get(i as usize));
        if !has_positional_pose(&draw.mesh, &draw.morph_weights, skin) {
            return None;
        }
        let local = transparency_pose_bounds(&draw.mesh, &draw.morph_weights, skin)?;
        let center = WorldBounds::new(local, draw.model).center();
        center.is_finite().then_some(center)
    }

    /// Stable front-to-back opaque and back-to-front transparent draw order.
    /// A separately represented canonical rigid orthographic camera uses
    /// parallel view depth for transparent centers, except frames with an
    /// active custom transparent draw retain the legacy eye-distance order.
    /// Opaque, perspective, combined-only and nonstandard cases retain eye
    /// distance. Transparent positional poses use the conservative posed
    /// center; equal keys preserve input order. This is a draw-center
    /// heuristic, not individual triangle sorting or order independence.
    pub fn sort(&mut self) {
        let parallel_view_z = self.orthographic_transparency_sort_view_z();
        self.sort_with_transparency_view_z(parallel_view_z);
    }

    /// Explicitly sort the bounded ordinary static alpha-blended triangle
    /// group by signed camera depth for a separately represented standard
    /// perspective camera. This is still a draw-center heuristic, not
    /// triangle sorting or order-independent transparency. Equal keys retain
    /// input order. Unsupported requests use the existing ordinary sort.
    /// Bind any per-draw ordinal profile requests after sorting.
    pub fn sort_with_perspective_transparency_depth(
        &mut self,
    ) -> PerspectiveTransparencySortStatus {
        let (view_z, status) = self.perspective_transparency_sort_admission();
        if view_z.is_some() {
            self.sort_with_transparency_view_z(view_z);
        } else {
            self.sort();
        }
        status
    }

    fn sort_with_transparency_view_z(&mut self, parallel_view_z: Option<[f32; 4]>) {
        let mut keys: [Vec<u64>; 2] = [Vec::new(), Vec::new()];
        for (i, d) in self.draws.iter().enumerate() {
            keys[usize::from(d.material.transparent())].push(d.sort_key(
                self.eye,
                i,
                self.posed_transparency_center(d),
                parallel_view_z,
            ));
        }
        let mut slots: Vec<Option<Draw>> = std::mem::take(&mut self.draws)
            .into_iter()
            .map(Some)
            .collect();
        for keys in &mut keys {
            keys.sort_unstable();
            self.draws
                .extend(keys.iter().filter_map(|&k| slots[k as u32 as usize].take()));
        }
    }
    /// One-off nearest triangle query in the current morph/skin pose. Ignores
    /// alpha and accepts both windings. Ties prefer the earlier draw, then triangle.
    /// What [`Self::clip_planes`] cut away is not hit, and a filled cut is, where the ray enters it.
    /// Skips draws whose posed positions cannot be represented; use [`Self::picker`]
    /// to validate the snapshot and report an error instead.
    /// For repeated queries, build a [`FramePicker`] once using [`Self::picker`].
    #[must_use]
    pub fn pick(&self, ray: Ray) -> Option<Pick> {
        self.pick_filtered(ray, |_, _| true)
    }

    /// Nearest geometric hit among retained draws accepted by `include`.
    ///
    /// The predicate sees the original snapshot draw index and borrowed draw
    /// (including its node and layer mask), before pose evaluation or triangle
    /// intersection. It should be a pure selection rule; invocation order and
    /// count are not part of the contract. Hit data, triangle and draw ties,
    /// double-sided/alpha-independent coverage and invalid-pose handling are
    /// identical to [`Self::pick`]. This cannot select draws omitted at
    /// extraction, or filter individual triangles by hit distance.
    #[must_use]
    pub fn pick_filtered(&self, ray: Ray, include: impl Fn(usize, &Draw) -> bool) -> Option<Pick> {
        // The indices are those of a frame after `expand_instances`.
        let Ok(frame) = self.expanded() else {
            return None;
        };
        frame.pick_draws(ray, include)
    }

    fn pick_draws(&self, ray: Ray, include: impl Fn(usize, &Draw) -> bool) -> Option<Pick> {
        let mut best: Option<Pick> = None;
        let kept = KeptRay::new(&self.clip_planes, ray);
        for (index, draw) in self.draws.iter().enumerate() {
            if !include(index, draw) {
                continue;
            }
            let search = |mesh: &MeshData| {
                cut_hit(self, draw, ray, kept.as_ref(), mesh, |ray| {
                    mesh.intersect_world(ray, draw.model)
                })
            };
            let hit = if pick_pose(self, draw).is_some() {
                posed_pick_mesh(self, draw)
                    .ok()
                    .and_then(|mesh| search(&mesh))
            } else {
                search(&draw.mesh)
            };
            if let Some(hit) = hit
                && best.is_none_or(|current| hit.distance < current.distance)
            {
                best = Some(Pick::from_hit(draw, index, hit));
            }
        }
        best
    }

    /// Tight axis-aligned world bounds of the active retained indexed
    /// triangle geometry in this snapshot's current represented CPU pose.
    ///
    /// This is a geometry query, not a visibility, shadow, occlusion or
    /// pixel-coverage test. Unreferenced vertices, other topologies,
    /// shadow-only draws, separate caster bounds, and non-mesh batches
    /// do not contribute. Custom shader displacement is not evaluated.
    /// For selection, use [`Self::triangle_world_bounds_filtered`].
    ///
    /// Returns `Ok(None)` if no eligible indexed triangles remain.
    pub fn triangle_world_bounds(&self) -> Result<Option<Aabb>, FrameError> {
        self.triangle_world_bounds_filtered(|_, _| true)
    }

    /// As [`Self::triangle_world_bounds`], restricted by the original
    /// snapshot draw index and a borrowed draw. The predicate ought to
    /// be a pure rule (for example, `|_, draw| draw.selected`); its call
    /// order and count are not part of the contract.
    ///
    /// The entire frame is validated before the query. Only retained
    /// TriangleList draws on active frame layers accepted by the filter
    /// are deformed or measured. Extrema are over referenced finite
    /// vertices after the existing CPU morph-then-skin position policy
    /// and represented affine model transform. Errors from referenced
    /// nonrepresentable posed/model positions are returned rather than
    /// dropping a draw and reporting partial bounds.
    ///
    /// Selection from an authoring Stage includes only the draws retained
    /// during extraction; use `cull = false` when extracting if off-camera
    /// active geometry is needed. Alpha and sidedness do not affect the
    /// geometric envelope. No shader- or screen-space displacement, lines,
    /// points, particles, splats, or debug geometry is measured.
    pub fn triangle_world_bounds_filtered(
        &self,
        include: impl Fn(usize, &Draw) -> bool,
    ) -> Result<Option<Aabb>, FrameError> {
        self.validate()?;
        let mut min = Vec3::ONE * f32::INFINITY;
        let mut max = Vec3::ONE * f32::NEG_INFINITY;
        let mut found = false;
        for (index, draw) in self.draws.iter().enumerate() {
            if draw.mesh.triangle_count() == 0
                || draw.layer_mask & self.layer_mask == 0
                || !include(index, draw)
            {
                continue;
            }
            let posed = pick_pose(self, draw).map(|_| crate::raster::deform_vertices(self, draw));
            for &index in draw.mesh.indices() {
                let i = index as usize;
                let point = posed.as_ref().map_or_else(
                    || draw.mesh.vertices()[i].position,
                    |vertices| vertices[i].0,
                );
                if !point.is_finite() {
                    return Err(FrameError::InvalidBatch);
                }
                let world = draw
                    .model
                    .transform_point(point)
                    .ok_or(FrameError::Transform(draw.node))?;
                min = min.min(world);
                max = max.max(world);
                found = true;
            }
        }
        if found {
            Aabb::new(min, max)
                .map(Some)
                .ok_or(FrameError::InvalidBatch)
        } else {
            Ok(None)
        }
    }

    /// Builds a reusable two-level spatial index for this snapshot.
    pub fn picker(&self) -> Result<FramePicker<'_>, FrameError> {
        FramePicker::new(self)
    }
}

/// What a ray hits of a mesh that the planes of the frame may have cut.
fn cut_hit(
    frame: &Frame,
    draw: &Draw,
    ray: Ray,
    kept: Option<&KeptRay>,
    mesh: &MeshData,
    search: impl Fn(Ray) -> Option<MeshHit>,
) -> Option<MeshHit> {
    if !world_clip::cuts(frame, draw) {
        return search(ray);
    }
    let kept = kept?;
    let solid = frame.clip_caps.is_some() && world_clip::is_solid(&draw.material);
    kept.hit(search(kept.ray)?, solid, mesh, draw.model)
}

impl Pick {
    fn from_hit(source: &Draw, draw: usize, hit: MeshHit) -> Self {
        Self {
            node: source.node,
            instance: source.instance,
            draw,
            triangle: hit.triangle,
            position: hit.position,
            distance: hit.distance,
            uv: hit.uv,
        }
    }
}

// The optional values that can move triangle positions. Missing and extra weights
// don't distinguish poses. No allocation is needed to identify an undeformed draw.
fn pick_pose<'a>(frame: &Frame, draw: &'a Draw) -> Option<(Option<u32>, &'a [f32])> {
    if draw.mesh.triangle_count() == 0 {
        return None;
    }
    let skin = draw.skin_index.filter(|&i| {
        draw.mesh.joints().is_some()
            && draw.mesh.weights().is_some()
            && frame
                .skin_palettes
                .get(i as usize)
                .is_some_and(|p| !p.matrices.is_empty())
    });
    let weight_count = draw
        .morph_weights
        .iter()
        .zip(draw.mesh.morph_targets())
        .rposition(|(&w, target)| w != 0.0 && !target.position_deltas.is_empty())
        .map_or(0, |i| i + 1);
    (skin.is_some() || weight_count != 0).then(|| (skin, &draw.morph_weights[..weight_count]))
}

// Bake only the data the geometry query needs. Use the renderer's deformation
// routine so the order (morph, then skin), blend and zero-weight policy agree.
fn posed_pick_mesh(frame: &Frame, draw: &Draw) -> Result<MeshData, FrameError> {
    let positions = crate::raster::deform_vertices(frame, draw);
    let vertices = draw
        .mesh
        .vertices()
        .iter()
        .zip(positions)
        .map(|(&v, (position, _, _))| tria_geometry::Vertex { position, ..v })
        .collect();
    MeshData::from_vertices(vertices, draw.mesh.indices().to_vec())
        .map_err(|_| FrameError::InvalidBatch)
}

#[derive(Default)]
struct PickTrees {
    rest: Option<(usize, Option<Aabb>)>,
    poses: HashMap<PickPoseKey, (usize, Option<Aabb>)>,
}

#[derive(PartialEq, Eq, Hash)]
struct PickPoseKey {
    skin: Option<u32>,
    weight_bits: Vec<u32>,
}

/// Repeated geometry queries over an immutable frame.
/// Nearest-only queries are allocation-free.
///
/// The top-level BVH partitions world-space instance bounds. Each distinct
/// shared mesh has one object-space triangle BVH per palette/weight combination.
/// Static meshes borrow their original data. Active morphs and skins use
/// snapshot-owned, deformed positions with the original UVs and triangle order.
/// Lines, points, sprites and custom shader displacement are not picked.
/// Borrowing the frame prevents stale indices after edits.
/// The picker sees only retained draws. Use [`Stage::extract`] with culling
/// disabled to include geometry outside the camera.
#[derive(Debug)]
pub struct FramePicker<'a> {
    frame: &'a Frame,
    instances: BoundsBvh,
    meshes: Vec<MeshBvh<'a>>,
    mesh_count: usize,
    mesh_for_draw: Vec<usize>,
}

impl<'a> FramePicker<'a> {
    /// Checks the frame, builds shared triangle trees and indexes world bounds.
    /// Rejects models whose transformed bounds overflow.
    /// A frame with [`Frame::instance_batches`] has to be
    /// [expanded](Frame::expand_instances) first.
    pub fn new(frame: &'a Frame) -> Result<Self, FrameError> {
        if !frame.instance_batches.is_empty() {
            return Err(FrameError::InvalidBatch);
        }
        frame.validate()?;
        let mut shared = HashMap::<_, PickTrees>::new();
        let mut meshes = Vec::new();
        let mut mesh_for_draw = Vec::with_capacity(frame.draws.len());
        let mut bounds = Vec::with_capacity(frame.draws.len());
        for (index, draw) in frame.draws.iter().enumerate() {
            let source = shared.entry(Arc::as_ptr(&draw.mesh)).or_default();
            let (tree, local) = if let Some((skin, weights)) = pick_pose(frame, draw) {
                let key = PickPoseKey {
                    skin,
                    weight_bits: weights.iter().map(|w| w.to_bits()).collect(),
                };
                match source.poses.entry(key) {
                    std::collections::hash_map::Entry::Occupied(entry) => *entry.get(),
                    std::collections::hash_map::Entry::Vacant(entry) => {
                        let posed = posed_pick_mesh(frame, draw)?;
                        let local = posed.bounds();
                        meshes.push(MeshBvh::from_owned(posed));
                        *entry.insert((meshes.len() - 1, local))
                    }
                }
            } else {
                *source.rest.get_or_insert_with(|| {
                    meshes.push(MeshBvh::new(&draw.mesh));
                    (meshes.len() - 1, draw.mesh.bounds())
                })
            };
            mesh_for_draw.push(tree);
            if let Some(local) = local {
                let world = local
                    .transformed(draw.model)
                    .ok_or(FrameError::Transform(draw.node))?;
                bounds.push((index, world));
            }
        }
        Ok(Self {
            frame,
            instances: BoundsBvh::new(bounds),
            mesh_count: shared.len(),
            meshes,
            mesh_for_draw,
        })
    }

    /// Number of distinct shared mesh allocations indexed by this picker.
    #[must_use]
    pub fn mesh_count(&self) -> usize {
        self.mesh_count
    }

    /// Number of object-space trees, including distinct poses of the same source mesh.
    #[must_use]
    pub fn tree_count(&self) -> usize {
        self.meshes.len()
    }

    /// Nearest double-sided geometric hit, independent of material alpha.
    /// Ties are resolved identically to [`Frame::pick`].
    #[must_use]
    pub fn pick(&self, ray: Ray) -> Option<Pick> {
        self.pick_filtered(ray, |_, _| true)
    }

    /// Searches the existing snapshot index for the nearest accepted draw,
    /// with the same selection contract as [`Frame::pick_filtered`].
    ///
    /// Rejected candidates are skipped before triangle intersection and
    /// cannot hide a farther accepted hit. The BVH may omit candidates from
    /// the predicate, or visit them in a different order from a one-off query.
    /// Construction still validates and indexes the entire retained frame;
    /// changing the filter requires neither editing nor rebuilding it.
    #[must_use]
    pub fn pick_filtered(&self, ray: Ray, include: impl Fn(usize, &Draw) -> bool) -> Option<Pick> {
        let kept = KeptRay::new(&self.frame.clip_planes, ray);
        let (_, hit) = self.instances.nearest(ray, |index| {
            let draw = &self.frame.draws[index];
            if !include(index, draw) {
                return None;
            }
            let mesh = &self.meshes[self.mesh_for_draw[index]];
            // Reuse the validated inverse linear basis, but subtract the
            // original model translation before mapping the ray origin.
            let hit = cut_hit(self.frame, draw, ray, kept.as_ref(), mesh.mesh(), |ray| {
                mesh.intersect_with_world_inverse(ray, draw.model, draw.normal.transpose())
            })?;
            Some((hit.distance, Pick::from_hit(draw, index, hit)))
        })?;
        Some(hit)
    }

    /// One nearest double-sided geometric triangle hit per retained draw.
    ///
    /// Hits are ordered by increasing finite, nonnegative world-ray distance.
    /// Equal distances (including signed zero) prefer the original draw index.
    /// Each draw contributes at most one [`Pick`], using its original triangle
    /// tie rule. Different primitives of the same node are not merged.
    /// Like [`Self::pick`], this query ignores material alpha and does not
    /// recover draws omitted during frame extraction.
    #[must_use]
    pub fn pick_draw_hits(&self, ray: Ray) -> Vec<Pick> {
        self.pick_draw_hits_filtered(ray, |_, _| true)
    }

    /// Ordered per-draw hits restricted by an original draw index and borrowed
    /// draw. As with [`Self::pick_filtered`], the predicate is a pure selection
    /// rule; its call count and order are unspecified. Use it to select layers
    /// or nodes explicitly.
    ///
    /// Traverses the retained world-bound index once, reuses the existing
    /// per-pose triangle trees, and skips rejected draws before triangle
    /// intersection. Allocates a result list, unlike the nearest-only query.
    /// This is geometric selection, not a list of every intersected triangle
    /// or fragment.
    #[must_use]
    pub fn pick_draw_hits_filtered(
        &self,
        ray: Ray,
        include: impl Fn(usize, &Draw) -> bool,
    ) -> Vec<Pick> {
        let mut hits = Vec::new();
        let kept = KeptRay::new(&self.frame.clip_planes, ray);
        self.instances.search(
            |bounds| ray.intersect_aabb(bounds).is_some(),
            |index| {
                let draw = &self.frame.draws[index];
                if include(index, draw) {
                    let mesh = &self.meshes[self.mesh_for_draw[index]];
                    if let Some(hit) =
                        cut_hit(self.frame, draw, ray, kept.as_ref(), mesh.mesh(), |ray| {
                            mesh.intersect_with_world_inverse(
                                ray,
                                draw.model,
                                draw.normal.transpose(),
                            )
                        })
                        && hit.distance.is_finite()
                        && hit.distance >= 0.0
                    {
                        hits.push(Pick::from_hit(draw, index, hit));
                    }
                }
                true
            },
        );
        // Finite distances have numeric ordering, so -0 and +0 compare equal.
        // Original draw indices are unique within this list, independent of
        // the BVH's visitation order.
        hits.sort_unstable_by(|a, b| {
            a.distance
                .partial_cmp(&b.distance)
                .expect("finite hit distances")
                .then_with(|| a.draw.cmp(&b.draw))
        });
        hits
    }
}

/// Primitive attachment linking a scene node to mesh, material, skin, and render layers.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct NodeBinding {
    /// Attached geometry handle.
    pub mesh: Handle<MeshData>,
    /// Attached material handle.
    pub material: Handle<Material>,
    /// Optional index into [`Stage::skin_palettes`].
    pub skin_index: Option<u32>,
    /// 32-bit visibility layer bitmask.
    pub layer_mask: u32,
}

/// Authoring container with typed mesh/material/shader ownership and frame-level rendering state.
/// Nodes can own multiple primitives.
pub struct Stage {
    /// Hierarchy and local transforms.
    pub scene: Scene,
    /// Geometry resources.
    pub meshes: Store<MeshData>,
    /// Material resources.
    pub materials: Store<Material>,
    /// Image resources. Materials retain their shared allocation.
    pub textures: Store<Texture>,
    /// Registered custom compiled WGSL shaders.
    pub custom_shaders: Store<CustomShaderSource>,
    /// Multi-light PBR rig snapshotted onto extracted frames.
    pub lights: LightingRig,
    /// Optional Image-Based Lighting sky or HDR environment.
    pub environment: Option<IblData>,
    /// Optional Cascaded Shadow Maps configuration.
    pub csm: Option<CsmSettings>,
    /// Post-processing pipeline parameters.
    pub post_process: PostProcessConfig,
    /// GPU skeletal skinning joint-matrix palettes.
    pub skin_palettes: Vec<SkinPalette>,
    /// GPU/CPU billboard particle batches.
    pub particle_batches: Vec<ParticleBatch>,
    /// Projected or raw 3D Gaussian splat batches.
    pub splat_batches: Vec<SplatBatch>,
    /// Gaussian clouds that stay on the GPU and need no work when the camera moves.
    pub splat_clouds: Vec<SplatCloudBatch>,
    /// World-space debug line batches.
    pub debug_lines: Vec<DebugLineBatch>,
    /// Elapsed scene time in seconds propagated to extracted frames.
    pub time: f32,
    /// Active camera layer bitmask used during extraction (default `u32::MAX`).
    pub layer_mask: u32,
    /// World planes that cut the meshes open, as [`Frame::clip_planes`]. A scene document does not
    /// keep them.
    pub clip_planes: Vec<ClipPlane>,
    /// As [`Frame::clip_shadows`]. A scene document does not keep it.
    pub clip_shadows: bool,
    /// As [`Frame::clip_caps`]. A scene document does not keep it.
    pub clip_caps: Option<ClipCaps>,
    /// As [`Frame::sun_softness`].
    pub sun_softness: f32,
    bindings: NodeMap<Vec<NodeBinding>>,
    morph_weights: NodeMap<Vec<f32>>,
    prev_world_matrices: NodeMap<Mat4>,
    prev_view_projection: Option<Mat4>,
    // Counts edits of the private fields above.
    edits: u64,
    settled: Mutex<Settled>,
    selected: NodeMap<()>,
    // Nodes that differ from the default.
    shadows: NodeMap<NodeShadows>,
    /// Nodes here draw their primitives once for each copy.
    instances: NodeMap<Arc<InstanceSet>>,
}

impl Default for Stage {
    fn default() -> Self {
        Self {
            scene: Scene::default(),
            meshes: Store::default(),
            materials: Store::default(),
            textures: Store::default(),
            custom_shaders: Store::default(),
            lights: LightingRig::default(),
            environment: None,
            csm: None,
            post_process: PostProcessConfig::default(),
            skin_palettes: Vec::new(),
            particle_batches: Vec::new(),
            splat_batches: Vec::new(),
            splat_clouds: Vec::new(),
            debug_lines: Vec::new(),
            time: 0.0,
            layer_mask: u32::MAX,
            clip_planes: Vec::new(),
            clip_shadows: false,
            clip_caps: None,
            sun_softness: 0.0,
            bindings: NodeMap::default(),
            morph_weights: NodeMap::default(),
            prev_world_matrices: NodeMap::default(),
            prev_view_projection: None,
            edits: 0,
            settled: Mutex::default(),
            selected: NodeMap::default(),
            shadows: NodeMap::default(),
            instances: NodeMap::default(),
        }
    }
}

impl Stage {
    /// Wrap an existing hierarchy.
    pub fn new(scene: Scene) -> Self {
        Self {
            scene,
            ..Self::default()
        }
    }
    /// Registers a compiled custom WGSL shader and returns its typed [`ShaderHandle`].
    pub fn register_shader(&mut self, source: CustomShaderSource) -> ShaderHandle {
        self.custom_shaders.insert(source)
    }
    /// Attach one primitive. Invalid references do not change existing bindings.
    pub fn attach(
        &mut self,
        node: NodeId,
        mesh: Handle<MeshData>,
        material: Handle<Material>,
    ) -> Result<(), FrameError> {
        self.attach_skinned(node, mesh, material, None)
    }
    /// Attach one primitive with an optional GPU skin palette index.
    pub fn attach_skinned(
        &mut self,
        node: NodeId,
        mesh: Handle<MeshData>,
        material: Handle<Material>,
        skin_index: Option<u32>,
    ) -> Result<(), FrameError> {
        if self.scene.node(node).is_none()
            || self.meshes.get(mesh).is_none()
            || self.materials.get(material).is_none()
        {
            return Err(FrameError::StaleResource(node));
        }
        self.edits += 1;
        self.bindings.entry(node).or_default().push(NodeBinding {
            mesh,
            material,
            skin_index,
            layer_mask: u32::MAX,
        });
        Ok(())
    }
    /// Duplicate an unskinned authoring subtree with fresh node IDs and shared resources.
    ///
    /// The returned original-to-new IDs (root first) follow [`Scene::duplicate_subtree`].
    /// Copies local transforms, names, visibility, ordered primitive bindings (including
    /// per-binding layers), morph weights and node-shadow settings. Mesh, material and
    /// effective custom shader handles are reused, not cloned: replacing a shared resource
    /// affects both subtrees in future snapshots. Morph-weight vectors are independent.
    ///
    /// A skin-palette binding anywhere in the source, even on a hidden node, is unsupported.
    /// This method does **not** duplicate rigs, tracks/mixers, physics, cameras, lights, audio,
    /// external node metadata or other NodeId-keyed attachments. Use the returned map to
    /// manage data owned outside Stage. Explicit selection and temporal history are not
    /// copied; destination ancestors can still supply inherited selection and visibility.
    /// New nodes start with their current transforms as their previous models.
    ///
    /// Typed failures (including stale resources, nonfinite weights and invalid scene
    /// transforms) leave the hierarchy, resource stores and per-node state unchanged.
    /// This checks the copied authoring state, not validity of every unrelated frame setting.
    pub fn duplicate_unskinned_subtree(
        &mut self,
        source: NodeId,
        destination_parent: Option<NodeId>,
    ) -> Result<Vec<(NodeId, NodeId)>, SubtreeCloneError> {
        self.duplicate_subtree_with(source, destination_parent, |_| false, |_, _| None)
    }

    /// Like [`Self::duplicate_unskinned_subtree`], also for skinned primitives.
    ///
    /// Leaves out every node for which `skip` holds, with all below it, but never `source`.
    /// `palette` gets a skinned node and its index in [`Self::skin_palettes`], and returns the
    /// index for the copy, which needs a palette of its own to move by itself. `None` is
    /// [`SubtreeCloneError::SkinnedBinding`]. The caller fills the new palettes.
    pub fn duplicate_subtree_with(
        &mut self,
        source: NodeId,
        destination_parent: Option<NodeId>,
        skip: impl Fn(NodeId) -> bool,
        palette: impl Fn(NodeId, u32) -> Option<u32>,
    ) -> Result<Vec<(NodeId, NodeId)>, SubtreeCloneError> {
        struct CopyState {
            source: NodeId,
            bindings: Vec<NodeBinding>,
            weights: Option<Vec<f32>>,
            shadows: Option<NodeShadows>,
            instances: Option<Arc<InstanceSet>>,
        }
        let mut pending = vec![source];
        let mut states = Vec::new();
        // Read all relevant Stage state before any mutation, including invisible nodes.
        // The Scene copy below does an independent transform/ID preflight and emits the
        // same original preorder. No fallible Stage attachments follow its successful commit.
        while let Some(id) = pending.pop() {
            let node = self
                .scene
                .node(id)
                .ok_or(SubtreeCloneError::Scene(SceneError::MissingNode))?;
            let children = node.children().iter().rev().copied();
            pending.extend(children.filter(|child| !skip(*child)));
            let mut bindings = self.node_bindings(id).to_vec();
            for binding in &mut bindings {
                if let Some(index) = binding.skin_index {
                    let own = palette(id, index).ok_or(SubtreeCloneError::SkinnedBinding(id))?;
                    binding.skin_index = Some(own);
                }
                if self.meshes.get(binding.mesh).is_none() {
                    return Err(SubtreeCloneError::StaleResource(id));
                }
                let material = self
                    .materials
                    .get(binding.material)
                    .ok_or(SubtreeCloneError::StaleResource(id))?;
                if let ShadingModel::CustomShader(handle) = material.effective_shading_model()
                    && self.custom_shaders.get(handle).is_none()
                {
                    return Err(SubtreeCloneError::StaleResource(id));
                }
            }
            let weights = self.morph_weights.get(&id);
            if weights.is_some_and(|w| !w.iter().all(|v| v.is_finite())) {
                return Err(SubtreeCloneError::InvalidMorphWeights(id));
            }
            states.push(CopyState {
                source: id,
                bindings,
                weights: weights.cloned(),
                shadows: self.shadows.get(&id).copied(),
                instances: self.instances.get(&id).cloned(),
            });
        }
        let mapping = self
            .scene
            .duplicate_subtree_without(source, destination_parent, skip)
            .map_err(SubtreeCloneError::Scene)?;
        debug_assert_eq!(mapping.len(), states.len());
        for (&(original, copied), state) in mapping.iter().zip(states) {
            debug_assert_eq!(original, state.source);
            if !state.bindings.is_empty() {
                self.bindings.insert(copied, state.bindings);
            }
            if let Some(weights) = state.weights {
                self.morph_weights.insert(copied, weights);
            }
            if let Some(shadows) = state.shadows {
                self.shadows.insert(copied, shadows);
            }
            if let Some(instances) = state.instances {
                self.instances.insert(copied, instances);
            }
        }
        self.edits += 1;
        Ok(mapping)
    }

    /// Returns all primitive bindings currently attached to `node`.
    #[must_use]
    pub fn node_bindings(&self, node: NodeId) -> &[NodeBinding] {
        self.bindings.get(&node).map_or(&[], Vec::as_slice)
    }
    /// Replaces primitive bindings for `node` after validating all handles.
    pub fn restore_node_bindings(
        &mut self,
        node: NodeId,
        bindings: Vec<NodeBinding>,
    ) -> Result<(), FrameError> {
        if self.scene.node(node).is_none() {
            return Err(FrameError::StaleResource(node));
        }
        for binding in &bindings {
            if self.meshes.get(binding.mesh).is_none()
                || self.materials.get(binding.material).is_none()
            {
                return Err(FrameError::StaleResource(node));
            }
        }
        self.edits += 1;
        if bindings.is_empty() {
            self.bindings.remove(&node);
        } else {
            self.bindings.insert(node, bindings);
        }
        Ok(())
    }
    /// Returns active morph-target weights attached to `node`, if any.
    #[must_use]
    pub fn node_morph_weights(&self, node: NodeId) -> Option<&[f32]> {
        self.morph_weights.get(&node).map(Vec::as_slice)
    }
    /// Snapshots current world transforms and camera `unjittered_vp` as the previous-frame
    /// temporal history for subsequent [`Self::extract`] / [`Self::extract_with_camera`] calls.
    pub fn record_temporal_history(&mut self, unjittered_vp: Mat4) -> Result<(), FrameError> {
        if !unjittered_vp.is_finite() {
            return Err(FrameError::InvalidCamera);
        }
        let world = self
            .scene
            .world_nodes()
            .map_err(|source| FrameError::Scene(WorldExtractError::InvalidScene { source }))?;
        self.edits += 1;
        self.prev_world_matrices.clear();
        for node in world {
            self.prev_world_matrices.insert(node.id, node.world);
        }
        self.prev_view_projection = Some(unjittered_vp);
        Ok(())
    }
    /// Clears temporal reprojection history (call on camera cut or scene reset).
    pub fn reset_temporal_history(&mut self) {
        if self.prev_view_projection.is_none() && self.prev_world_matrices.is_empty() {
            return;
        }
        self.edits += 1;
        self.prev_world_matrices.clear();
        self.prev_view_projection = None;
    }
    /// Updates the layer bitmask on all draw bindings attached to `node`.
    pub fn set_node_layer_mask(&mut self, node: NodeId, layer_mask: u32) {
        self.edits += 1;
        if let Some(list) = self.bindings.get_mut(&node) {
            for binding in list {
                binding.layer_mask = layer_mask;
            }
        }
    }
    /// Selects a node together with everything below it, or takes it out of the selection.
    /// Selected objects get an outline, see [`PostProcessConfig::outline_width`].
    ///
    /// The selection belongs to the program, so scene files do not store it.
    pub fn set_node_selected(&mut self, node: NodeId, selected: bool) -> Result<(), FrameError> {
        if self.scene.node(node).is_none() {
            return Err(FrameError::StaleResource(node));
        }
        if selected {
            self.selected.insert(node, ());
        } else {
            self.selected.remove(&node);
        }
        Ok(())
    }
    /// Whether this node itself was selected. False for a node that is only below one.
    #[must_use]
    pub fn is_node_selected(&self, node: NodeId) -> bool {
        self.selected.contains_key(&node)
    }
    /// Nodes given to [`Self::set_node_selected`], in no particular order.
    pub fn selected_nodes(&self) -> impl Iterator<Item = NodeId> + '_ {
        self.selected.keys().copied()
    }
    /// Empties the selection.
    pub fn clear_selection(&mut self) {
        self.selected.clear();
    }
    /// Sets whether the meshes of a node cast and receive shadows. Nodes below it keep their own
    /// setting.
    ///
    /// ```
    /// use tria_render::{NodeShadows, Stage};
    /// use tria_scene::Node;
    /// let mut stage = Stage::default();
    /// let glow = stage.scene.add_root(Node::new("glow")).unwrap();
    /// stage.set_node_shadows(glow, NodeShadows { cast: false, ..Default::default() }).unwrap();
    /// assert!(!stage.node_shadows(glow).cast && stage.node_shadows(glow).receive);
    /// ```
    pub fn set_node_shadows(
        &mut self,
        node: NodeId,
        shadows: NodeShadows,
    ) -> Result<(), FrameError> {
        self.edits += 1;
        if shadows == NodeShadows::default() {
            // Allowed for a node that is gone, to forget its setting.
            self.shadows.remove(&node);
        } else if self.scene.node(node).is_none() {
            return Err(FrameError::StaleResource(node));
        } else {
            self.shadows.insert(node, shadows);
        }
        Ok(())
    }
    /// Whether the meshes of a node cast and receive shadows.
    #[must_use]
    pub fn node_shadows(&self, node: NodeId) -> NodeShadows {
        if self.shadows.is_empty() {
            return NodeShadows::default();
        }
        self.shadows.get(&node).copied().unwrap_or_default()
    }
    /// Stores active morph-target weights applied to draws emitted for `node`.
    pub fn set_node_morph_weights(&mut self, node: NodeId, weights: Vec<f32>) {
        self.edits += 1;
        if weights.is_empty() {
            self.morph_weights.remove(&node);
        } else {
            self.morph_weights.insert(node, weights);
        }
    }
    /// Remove all draw bindings and morph weights at this node.
    ///
    /// If the scene node has already been deleted, also forget its other per-node
    /// state. Detaching a live node does not discard its selection or shadows.
    pub fn detach(&mut self, node: NodeId) {
        self.edits += 1;
        self.bindings.remove(&node);
        self.morph_weights.remove(&node);
        if self.scene.node(node).is_none() {
            self.prev_world_matrices.remove(&node);
            self.selected.remove(&node);
            self.shadows.remove(&node);
            self.instances.remove(&node);
        }
    }
    /// Remove bindings whose source nodes have been deleted.
    pub fn prune(&mut self) {
        self.edits += 1;
        self.bindings
            .retain(|node, _| self.scene.node(*node).is_some());
        self.morph_weights
            .retain(|node, _| self.scene.node(*node).is_some());
        self.prev_world_matrices
            .retain(|node, _| self.scene.node(*node).is_some());
        self.selected
            .retain(|node, _| self.scene.node(*node).is_some());
        self.shadows
            .retain(|node, _| self.scene.node(*node).is_some());
        self.instances
            .retain(|node, _| self.scene.node(*node).is_some());
    }

    /// Draws every primitive of `node` once for each placement of `instances`, or once at the
    /// node again with `None`. Children of the node are not repeated.
    ///
    /// [`Self::extract_instanced`] keeps many copies cheap on a GPU.
    pub fn set_node_instances(
        &mut self,
        node: NodeId,
        instances: Option<InstanceSet>,
    ) -> Result<(), FrameError> {
        if self.scene.node(node).is_none() {
            return Err(FrameError::StaleResource(node));
        }
        self.edits += 1;
        match instances {
            Some(set) => self.instances.insert(node, Arc::new(set)),
            None => self.instances.remove(&node),
        };
        Ok(())
    }

    /// The placements given to a node.
    #[must_use]
    pub fn node_instances(&self, node: NodeId) -> Option<&InstanceSet> {
        self.instances.get(&node).map(Arc::as_ref)
    }

    /// The placements given to a node, to move or color them. Frames that were taken before
    /// keep what they have.
    pub fn node_instances_mut(&mut self, node: NodeId) -> Option<&mut InstanceSet> {
        // No list of settled nodes holds these, so the edit does not count.
        self.instances.get_mut(&node).map(Arc::make_mut)
    }
    /// Take a scene snapshot, cull bounds and sort draws.
    pub fn frame(&self, vp: Mat4, eye: Vec3) -> Result<Frame, FrameError> {
        self.extract(vp, eye, true)
    }
    /// Take a scene snapshot carrying separate camera `view` and `projection` matrices.
    /// Uses the same draw-center sorting convention as [`Frame::sort`].
    pub fn extract_with_camera(
        &self,
        view: Mat4,
        projection: Mat4,
        eye: Vec3,
        cull: bool,
    ) -> Result<Frame, FrameError> {
        self.snapshot(Frame::new_with_camera(view, projection, eye), cull)
    }
    /// [`Self::extract_with_camera`] for the GPU renderer: nodes with
    /// [many copies](Self::set_node_instances) come as [`Frame::instance_batches`] where the
    /// picture allows it, instead of one draw for each copy. A batch leaves the frame as a
    /// whole when the camera sees nothing of it and no shadow of it can matter.
    ///
    /// Nodes that share a mesh and a material come as batches too, once at least 32 of them
    /// have stood still for eight frames, whatever the camera and a few other nodes do. One of those that the
    /// camera does not see stays in the list and [says so](InstanceBatch::is_hidden), so that
    /// a renderer can leave its data where it is.
    ///
    /// The software renderer draws the copies as well. Calls that name draws by their number,
    /// and the pickers, want [`Frame::expand_instances`] first and return
    /// [`FrameError::InvalidBatch`] without it.
    pub fn extract_instanced(
        &self,
        view: Mat4,
        projection: Mat4,
        eye: Vec3,
        cull: bool,
    ) -> Result<Frame, FrameError> {
        let frame = Frame::new_with_camera(view, projection, eye);
        self.snapshot_in_order(frame, cull, false, true)
            .map(|(frame, _)| frame)
    }
    /// Take a native snapshot and explicitly request bounded perspective
    /// transparent draw-center depth ordering. Equal keys retain authored
    /// traversal order, not a previous radial sort's ordering. Admission
    /// applies to the retained active group after extraction/culling; an
    /// unsupported group keeps the exact ordinary sort.
    pub fn extract_with_perspective_transparency_depth(
        &self,
        view: Mat4,
        projection: Mat4,
        eye: Vec3,
        cull: bool,
    ) -> Result<(Frame, PerspectiveTransparencySortStatus), FrameError> {
        self.snapshot_with_perspective_order(
            Frame::new_with_camera(view, projection, eye),
            cull,
            true,
        )
    }

    /// Snapshot the stage for one camera.
    ///
    /// With `cull`, objects outside the camera leave [`Frame::draws`]. Those that can
    /// still cast a shadow into view move to [`Frame::shadow_casters`], so culling
    /// does not change the picture. Skinned and morphed meshes are tested in their
    /// current pose. Disable culling for full-scene queries such as picking.
    /// World-sized styled lines and sprites assume that the viewport aspect
    /// matches its camera. Their one-pixel minimum footprint is conservatively
    /// bounded without knowing the viewport size; skew/asymmetric perspective
    /// cameras with an unknown footprint retain them.
    ///
    /// The first frame after an edit walks the whole hierarchy. While nodes, bindings and
    /// resources then stay the same, frames from any camera reuse the world matrices.
    pub fn extract(&self, vp: Mat4, eye: Vec3, cull: bool) -> Result<Frame, FrameError> {
        self.snapshot(Frame::new(vp, eye), cull)
    }

    /// Fills a frame that holds a camera and nothing else yet.
    fn snapshot(&self, frame: Frame, cull: bool) -> Result<Frame, FrameError> {
        self.snapshot_with_perspective_order(frame, cull, false)
            .map(|(frame, _)| frame)
    }

    fn snapshot_with_perspective_order(
        &self,
        frame: Frame,
        cull: bool,
        perspective_requested: bool,
    ) -> Result<(Frame, PerspectiveTransparencySortStatus), FrameError> {
        self.snapshot_in_order(frame, cull, perspective_requested, false)
    }

    fn snapshot_in_order(
        &self,
        mut frame: Frame,
        cull: bool,
        perspective_requested: bool,
        batched: bool,
    ) -> Result<(Frame, PerspectiveTransparencySortStatus), FrameError> {
        if !self.instances.is_empty() {
            let copies = self.copies(&mut frame, cull, batched)?;
            if !copies.is_empty() {
                return self.collect(frame, cull, perspective_requested, None, |_, place| {
                    self.visit_bindings(place)?;
                    copies.iter().try_for_each(|copy| copy.visit(self, place))
                });
            }
        }
        let Some(settled) = self.settled() else {
            return self.collect(frame, cull, perspective_requested, None, |_, place| {
                self.visit_bindings(place)
            });
        };
        // An outline needs its nodes one by one.
        let still = (batched && self.selected.is_empty()).then(|| self.still(&settled));
        let still = still.flatten();
        let groups = still.as_ref().map(|still| (&**still, &settled[..]));
        let rest = still.as_ref().map(|still| &still.rest);
        self.collect(
            frame,
            cull,
            perspective_requested,
            groups,
            |single, place| {
                let beside = rest.map_or(settled.len(), Vec::len);
                (0..beside + single.len()).try_for_each(|i| {
                    let i = match rest {
                        Some(rest) if i < beside => rest[i] as usize,
                        _ if i < beside => i,
                        _ => single[i - beside] as usize,
                    };
                    let placed = &settled[i];
                    let binding = &placed.binding;
                    let resources = self.meshes.get(binding.mesh);
                    let resources = resources.zip(self.materials.get(binding.material));
                    let stale = FrameError::StaleResource(placed.node);
                    let (mesh, material) = resources.ok_or(stale)?;
                    place(SettledItem {
                        placed,
                        mesh,
                        material,
                    })
                })
            },
        )
    }

    /// The groups among a list of settled nodes, once these have been still for a while.
    fn still(&self, list: &Arc<Vec<Placed>>) -> Option<Arc<Still>> {
        let mut settled = self.settled.lock().unwrap_or_else(PoisonError::into_inner);
        let settled = &mut *settled;
        if !settled.list.as_ref().is_some_and(|l| Arc::ptr_eq(l, list)) {
            return None;
        }
        settled.frames = settled.frames.saturating_add(1);
        if settled.frames < still::AFTER {
            return None;
        }
        // Those that moved and then rested come back when there are enough of them.
        let (now, moved) = (settled.now, &mut settled.moved);
        let check = settled.frames.is_multiple_of(still::REST);
        if check && let (Some(made), Some(places)) = (&mut settled.still, &settled.places) {
            // To their own places as long as they are near.
            let mut returned = Vec::new();
            moved.retain(|node, last| {
                let places = places.get(node).cloned().unwrap_or_default();
                let back = now - *last >= u64::from(still::REST)
                    && !places.is_empty()
                    && places
                        .clone()
                        .all(|i| made.may_come_back(i as u32, &list[i]));
                if back {
                    returned.push(places);
                }
                !back
            });
            if !returned.is_empty() {
                Arc::make_mut(made).come_back(returned.into_iter().flatten(), list);
            }
        }
        let rested = |last: &u64| now - last >= u64::from(still::AFTER);
        if settled.still.is_none()
            || check
                && settled.frames >= settled.again
                && moved.values().filter(|n| rested(n)).count() >= still::MANY
        {
            settled.wait = (settled.wait * 4).clamp(*still::WAIT.start(), *still::WAIT.end());
            settled.again = settled.frames.saturating_add(settled.wait);
            moved.retain(|_, last| !rested(last));
            settled.still = Some(Arc::new(Still::new(
                list,
                |node| moved.contains_key(&node),
                |b| self.meshes.get(b.mesh).zip(self.materials.get(b.material)),
                |node| self.node_shadows(node),
            )));
        }
        let made = settled.still.clone()?;
        (!made.groups.is_empty()).then_some(made)
    }

    /// Fills `frame` with the batches of nodes with many copies, and returns the primitives
    /// whose copies have to be drawn one by one.
    fn copies(
        &self,
        frame: &mut Frame,
        cull: bool,
        batched: bool,
    ) -> Result<Vec<Copies<'_>>, FrameError> {
        let selected = self.selected_subtrees()?;
        let view = cull.then(|| ViewVolume::new(frame.view_projection));
        let shadowed = self.lights.sun.is_some() || !self.lights.shadow_views(16).is_empty();
        let mut single = Vec::new();
        let mut nodes: Vec<_> = self.instances.iter().collect();
        nodes.sort_unstable_by_key(|(node, _)| **node);
        for (&node, set) in nodes {
            if set.is_empty() || !self.is_shown(node) {
                continue;
            }
            let world = self
                .scene
                .world_matrix(node)
                .map_err(|source| FrameError::Scene(WorldExtractError::InvalidScene { source }))?;
            for binding in self.node_bindings(node) {
                let stale = || FrameError::StaleResource(node);
                let mesh = self.meshes.get(binding.mesh).ok_or_else(stale)?;
                let material = self.materials.get(binding.material).ok_or_else(stale)?;
                if binding.layer_mask & self.layer_mask == 0 || mesh.indices().is_empty() {
                    continue;
                }
                if !world.is_affine() {
                    return Err(FrameError::Transform(node));
                }
                if batched && let Some(normal) = world.inverse_transpose_affine() {
                    let draw = Draw {
                        node,
                        mesh: mesh.clone(),
                        material: material.clone(),
                        model: world,
                        prev_model: *self.prev_world_matrices.get(&node).unwrap_or(&world),
                        normal,
                        skin_index: binding.skin_index,
                        morph_weights: self.node_morph_weights(node).unwrap_or(&[]).to_vec(),
                        layer_mask: binding.layer_mask,
                        selected: selected.contains_key(&node),
                        shadows: self.node_shadows(node),
                        instance: None,
                    };
                    if InstanceBatch::fits(&draw, set) {
                        let batch = InstanceBatch::new(draw, set.clone());
                        let casts =
                            shadowed && batch.draw.shadows.cast && casts_shadow(mesh, material);
                        let seen = view.as_ref().zip(batch.world_bounds());
                        if casts || seen.is_none_or(|(view, bounds)| view.may_contain(&bounds)) {
                            frame.instance_batches.push(batch);
                        }
                        continue;
                    }
                }
                single.push(Copies {
                    node,
                    world,
                    binding,
                    mesh,
                    material,
                    tints: tinted(material, set),
                    set,
                });
            }
        }
        Ok(single)
    }

    /// Whatever extraction derives from nodes, bindings and meshes alone, once these stay
    /// the same for a second frame, or all but a few nodes do. A stage that moves as a whole
    /// never pays for the list.
    fn settled(&self) -> Option<Arc<Vec<Placed>>> {
        let state = StageRevision {
            scene: self.scene.revision(),
            meshes: self.meshes.revision(),
            materials: self.materials.revision(),
            edits: self.edits,
        };
        let mut settled = self.settled.lock().unwrap_or_else(PoisonError::into_inner);
        settled.now += 1;
        if settled.state != Some(state) {
            let earlier = settled.state.replace(state);
            let few = earlier.is_some_and(|earlier| {
                let same = StageRevision {
                    scene: state.scene,
                    ..earlier
                };
                let lent = (same == state).then(|| self.scene.lent_since(earlier.scene));
                lent.flatten()
                    .is_some_and(|nodes| self.follow(&mut settled, nodes))
            });
            if !few {
                settled.end();
                settled.list = None;
                settled.places = None;
                settled.moved.clear();
                settled.tried = false;
                return None;
            }
        }
        if !settled.tried {
            settled.tried = true;
            let mut list = Vec::with_capacity(self.bindings.len());
            let placed = self.visit_bindings(&mut |item: DrawItem<'_>| {
                list.push(item.placed(self)?);
                Ok(())
            });
            // A broken stage reports its error for every frame from scratch.
            settled.list = placed.is_ok().then(|| Arc::new(list));
        }
        settled.list.clone()
    }

    /// Brings the list up to date after an edit of some nodes. Fails if these are many, if
    /// another part of the list would change too, or if there is an error to report.
    fn follow(&self, settled: &mut Settled, nodes: &[NodeId]) -> bool {
        let most = 64 + self.scene.len() / 8;
        if nodes.len() > most {
            return false;
        }
        let Settled { list, places, .. } = settled;
        let Some(list) = list.as_mut().and_then(Arc::get_mut) else {
            // Nothing was listed so far. The next step does that, unless it failed before.
            return !settled.tried;
        };
        let places = places.get_or_insert_with(|| {
            let mut places = NodeMap::<Range<usize>>::default();
            for (i, placed) in list.iter().enumerate() {
                places.entry(placed.node).or_insert(i..i).end = i + 1;
            }
            places
        });
        let (mut moved, mut visits) = (Vec::new(), 0);
        // One that is gone would have been another edit.
        let followed = self.scene.visit_world_from(nodes, |node, _| {
            visits += 1;
            let place = places.get(&node.id).cloned().unwrap_or_default();
            let changed = self.place_again(node, &mut list[place]);
            if changed == Some(true) {
                moved.push(node.id);
            }
            visits <= most && changed.is_some()
        });
        if followed != Ok(true) {
            return false;
        }
        moved.retain(|id| settled.moved.insert(*id, settled.now).is_none());
        if let Some(still) = settled.still.as_mut().filter(|_| !moved.is_empty()) {
            let places = moved.iter().filter_map(|id| places.get(id).cloned());
            Arc::make_mut(still).leave(places.flatten(), list);
        }
        true
    }

    /// Fills the places of a node in the list anew and tells whether it moved. `None` if it now
    /// has another number of them or is broken.
    fn place_again(&self, node: WorldNode, places: &mut [Placed]) -> Option<bool> {
        // See [`Self::copies`].
        let listed = node.visible && !self.instances.contains_key(&node.id);
        let bindings = self.bindings.get(&node.id).filter(|_| listed);
        let bindings = bindings.map_or(&[][..], |bindings| &bindings[..]);
        if bindings.len() != places.len() {
            return None;
        }
        let mut moved = false;
        for (placed, binding) in places.iter_mut().zip(bindings) {
            let item = DrawItem {
                node: node.id,
                world: node.world,
                binding,
                mesh: self.meshes.get(binding.mesh)?,
                material: self.materials.get(binding.material)?,
                morph_weights: self.node_morph_weights(node.id).unwrap_or(&[]),
                instance: None,
            };
            let new = item.placed(self).ok()?;
            moved |= new.world != placed.world || new.prev_model != placed.prev_model;
            *placed = new;
        }
        Some(moved)
    }

    /// Whether a node and everything above it is visible.
    fn is_shown(&self, node: NodeId) -> bool {
        std::iter::successors(Some(node), |&id| self.scene.node(id)?.parent()).all(|id| {
            self.scene
                .node(id)
                .is_some_and(tria_scene::Node::is_visible)
        })
    }

    /// Calls `visit` for every binding of a visible node, in the order of the hierarchy, up
    /// to the first error.
    fn visit_bindings<'a>(
        &'a self,
        visit: &mut dyn FnMut(DrawItem<'a>) -> Result<(), FrameError>,
    ) -> Result<(), FrameError> {
        let mut result = Ok(());
        let mut at_node = |n: WorldNode| -> Result<(), FrameError> {
            let Some(bindings) = self.bindings.get(&n.id) else {
                return Ok(());
            };
            // See [`Self::copies`].
            if !self.instances.is_empty() && self.instances.contains_key(&n.id) {
                return Ok(());
            }
            let morph_weights = if self.morph_weights.is_empty() {
                &[]
            } else {
                self.node_morph_weights(n.id).unwrap_or(&[])
            };
            for binding in bindings {
                let (Some(mesh), Some(material)) = (
                    self.meshes.get(binding.mesh),
                    self.materials.get(binding.material),
                ) else {
                    return Err(FrameError::StaleResource(n.id));
                };
                visit(DrawItem {
                    node: n.id,
                    world: n.world,
                    binding,
                    mesh,
                    material,
                    morph_weights,
                    instance: None,
                })?;
            }
            Ok(())
        };
        self.scene
            .visit_world(|n, _| {
                if n.visible && result.is_ok() {
                    result = at_node(n);
                }
            })
            .map_err(|source| FrameError::Scene(WorldExtractError::InvalidScene { source }))?;
        result
    }

    /// The selected nodes and all nodes below them.
    fn selected_subtrees(&self) -> Result<NodeMap<()>, FrameError> {
        let mut selected = self.selected.clone();
        if !selected.is_empty() {
            // Parents come before their children, so one pass spreads the selection downwards.
            self.scene
                .visit_world(|n, _| {
                    if n.parent.is_some_and(|p| selected.contains_key(&p)) {
                        selected.insert(n.id, ());
                    }
                })
                .map_err(|source| FrameError::Scene(WorldExtractError::InvalidScene { source }))?;
        }
        Ok(selected)
    }

    /// Culls and sorts what `visit` passes on, and fills the frame with it.
    fn collect<T: Item>(
        &self,
        mut frame: Frame,
        cull: bool,
        perspective_requested: bool,
        still: Option<(&Still, &[Placed])>,
        // Takes places of nodes that are in a group and yet to be drawn one by one.
        visit: impl FnOnce(
            &[u32],
            &mut dyn FnMut(T) -> Result<(), FrameError>,
        ) -> Result<(), FrameError>,
    ) -> Result<(Frame, PerspectiveTransparencySortStatus), FrameError> {
        use PerspectiveTransparencySortFallback as Fallback;
        use PerspectiveTransparencySortStatus as Status;
        let (vp, eye) = (frame.view_projection, frame.eye);
        let perspective_view_z = if perspective_requested {
            frame.canonical_perspective_transparency_view_z()
        } else {
            None
        };
        let parallel_view_z = perspective_view_z.or_else(|| frame.canonical_orthographic_view_z());
        frame.prev_view_projection = self.prev_view_projection.unwrap_or(vp);
        frame.time = self.time;
        frame.lights = self.lights.clone();
        if let Some(sun) = self.lights.sun {
            frame.sun = sun;
        }
        frame.environment = self.environment.clone();
        frame.csm = self.csm;
        frame.clip_planes.clone_from(&self.clip_planes);
        frame.clip_shadows = self.clip_shadows;
        frame.clip_caps = self.clip_caps;
        frame.sun_softness = self.sun_softness;
        frame.post_process = self.post_process;
        frame.skin_palettes = self.skin_palettes.clone();
        frame.particle_batches = self.particle_batches.clone();
        frame.splat_batches = self.splat_batches.clone();
        frame.splat_clouds = self.splat_clouds.clone();
        frame.debug_lines = self.debug_lines.clone();
        frame.layer_mask = self.layer_mask;

        let view = cull.then(|| ViewVolume::new(vp));
        // A light may light any visible point, so everything that it sees counts.
        let lamps: Vec<ViewVolume> = if cull {
            let views = self.lights.shadow_views(1024);
            views
                .iter()
                .map(|v| ViewVolume::new(v.view_projection))
                .collect()
        } else {
            Vec::new()
        };

        let casters = view.as_ref().filter(|_| self.lights.sun.is_some());
        let casters = casters.map(|view| {
            let perspective = extract_perspective(frame.unjittered_projection_matrix());
            let cascades = self.csm.as_ref().filter(|_| perspective.is_some());
            let cascades = cascades.map(|csm| (csm, self.sun_softness));
            CasterVolume::new(view, vp, eye, frame.sun.direction, cascades)
        });
        let known_slack = casters.as_ref().and_then(|c| c.slack).unwrap_or(f32::MAX);

        // Order small records first and build each large draw once, in its final place.
        let mut items: Vec<T> = Vec::with_capacity(self.bindings.len());
        let mut keys: [Vec<u64>; 2] = [Vec::with_capacity(self.bindings.len()), Vec::new()];
        // With a canonical depth row, keep a legacy key for each visible
        // transparent item until the complete group is eligible. Ordinary
        // orthographic retains its original custom fallback; the explicit
        // perspective path has a separately bounded group admission.
        let mut legacy_transparent_keys = Vec::new();
        let mut legacy_for_custom = false;
        let mut perspective_active = false;
        let mut perspective_group = true;
        // Possible casters outside the camera, and by how much their shadows miss the view.
        let mut outside: Vec<(T, f32)> = Vec::new();
        let mut checked = CheckedMaterials::default();
        let mut casts_from = [Vec3::ONE * f32::INFINITY, Vec3::ONE * f32::NEG_INFINITY];
        for batch in &frame.instance_batches {
            let casts =
                batch.draw.shadows.cast && casts_shadow(&batch.draw.mesh, &batch.draw.material);
            if let Some(bounds) = casts.then(|| batch.bounds()).flatten() {
                casts_from = [
                    casts_from[0].min(bounds.min()),
                    casts_from[1].max(bounds.max()),
                ];
            }
        }
        // Each with the distance by which its shadow misses the view, if it is outside.
        let list = still.map_or(&[][..], |(still, _)| &still.groups);
        let mut groups = Vec::with_capacity(list.len());
        let mut single = Vec::new();
        let beside = still.map_or(0, |(still, _)| still.beside());
        for group in list {
            let parts = self.meshes.get(group.binding.mesh);
            let parts = parts.zip(self.materials.get(group.binding.material));
            let batch = |(mesh, material)| group.batch(mesh, material, beside);
            let mut batch = parts
                .map(batch)
                .ok_or(FrameError::StaleResource(group.node()))?;
            let (mesh, material) = (&batch.draw.mesh, &batch.draw.material);
            let shown = group.binding.layer_mask & self.layer_mask != 0;
            let casts = shown && group.shadows.cast && casts_shadow(mesh, material);
            if casts {
                let [low, high] = group.corners;
                casts_from = [casts_from[0].min(low), casts_from[1].max(high)];
            }
            let bounds = group.bounds();
            let seen = shown && view.as_ref().is_none_or(|view| view.may_contain(&bounds));
            let sees = |view: &ViewVolume, bounds: Option<WorldBounds>| {
                bounds.is_none_or(|bounds| view.may_contain(&bounds))
            };
            if group.is_empty() {
                batch.set_hidden(true);
                groups.push((batch, f32::INFINITY));
                continue;
            }
            if seen
                && let (Some(view), Some((still, placed))) = (&view, still)
                && let Some(places) = still.singly(group, |i| sees(view, placed[i as usize].bounds))
            {
                single.extend(places);
                batch.set_hidden(true);
                groups.push((batch, f32::INFINITY));
                continue;
            }
            let gap = if seen || lamps.iter().any(|lamp| lamp.may_contain(&bounds)) {
                0.0
            } else {
                casters.as_ref().map_or(f32::INFINITY, |c| c.gap(&bounds))
            };
            batch.set_hidden(!seen && !casts);
            groups.push((batch, gap));
        }
        // Local skin bounds depend on a shared mesh and the exact palette,
        // not its instance world matrix. Reuse only adjacent eligible poses
        // within this extraction, never across a public palette edit.
        let mut shared_pose = None;
        // Entirely static and small-palette scenes keep the old bounds path.
        let memo_enabled = self
            .skin_palettes
            .iter()
            .any(|p| p.matrices.len() >= MIN_SHARED_PALETTE);
        visit(&single, &mut |item: T| {
            let (mesh, material) = item.resources();
            if (item.binding().layer_mask & self.layer_mask) == 0 || mesh.indices().is_empty() {
                shared_pose = None;
                return Ok(());
            }
            let casts = casts_shadow(mesh, material) && self.node_shadows(item.node()).cast;
            let transparent = material.transparent();
            let skin = if transparent {
                item.binding()
                    .skin_index
                    .and_then(|i| self.skin_palettes.get(i as usize))
            } else {
                None
            };
            let pose_sort = transparent && has_positional_pose(mesh, item.morph_weights(), skin);
            let reuse_sort_bounds = pose_sort && transparency_bounds_reuse_culling(mesh, skin);
            let bounds = if cull || casts || reuse_sort_bounds {
                if memo_enabled {
                    collect_pose_bounds(&item, mesh, self, &mut shared_pose)
                } else {
                    item.bounds(self)
                }
            } else {
                shared_pose = None;
                None
            };
            // Reuse pre-expansion culling bounds only when they contain the
            // same active joints. A transparent pose with a sparse active
            // palette gets a separate conservative subset center; culling
            // and shadow fitting retain their original broader bounds.
            let posed_center = if pose_sort {
                let sort_bounds = if reuse_sort_bounds {
                    bounds
                } else {
                    transparency_pose_bounds(mesh, item.morph_weights(), skin)
                        .map(|local| WorldBounds::new(local, *item.world()))
                };
                sort_bounds
                    .map(|b| b.center())
                    .filter(|center| center.is_finite())
            } else {
                None
            };
            // Pixel styles have unknown physical reach. World styles
            // also clamp their projected size to at least one pixel. With
            // no viewport here, bound the floor for even a one-row image.
            // Nonstandard cameras or unrepresentable reach retain the draw.
            let bounds = match flat::spread(mesh, material, *item.world()) {
                None => bounds,
                Some((_, SizeUnit::Pixels)) => None,
                Some((physical_reach, SizeUnit::World)) => {
                    // Styled lines and points never enter shadow maps.
                    // Do the style-aware view test here, then bypass the
                    // ordinary physical-bounds test below.
                    if let (Some(view), Some(bounds)) = (&view, bounds)
                        // This correction is monotone: every world style
                        // admitted by the old physical test stays admitted,
                        // including at translated/zoomed f32 cancellations.
                        && !view.may_contain(&bounds.grown(physical_reach))
                        && let Some((minimum, scales)) = bounds.world_style_floor(vp)
                        && let Some((reach, _)) =
                            flat::spread_at_least(mesh, material, *item.world(), minimum)
                        && !bounds.may_contain_world_style(vp, reach, scales)
                    {
                        return Ok(());
                    }
                    None
                }
            };
            if casts && let Some(bounds) = &bounds {
                let [low, high] = bounds.corners();
                casts_from = [casts_from[0].min(low), casts_from[1].max(high)];
            }
            // An unknown extent is drawn rather than guessed at.
            if let (Some(view), Some(bounds)) = (&view, &bounds)
                && !view.may_contain(bounds)
            {
                if casts {
                    let gap = if lamps.iter().any(|lamp| lamp.may_contain(bounds)) {
                        0.0
                    } else {
                        casters.as_ref().map_or(f32::INFINITY, |c| c.gap(bounds))
                    };
                    if gap <= known_slack {
                        outside.push((item, gap));
                    }
                }
                return Ok(());
            }
            checked.check(material)?;
            let center = sort_center(mesh, *item.world(), posed_center);
            // In the opt-in path, a zero-scale item that push_draw will
            // omit must not determine the retained transparent group.
            if perspective_requested && transparent && item.matrices(self)?.0.is_some() {
                perspective_active = true;
                if let Some(view_z) = perspective_view_z {
                    perspective_group &= perspective_transparency_surface(
                        mesh,
                        material,
                        *item.world(),
                        item.binding().skin_index,
                        item.morph_weights(),
                        center,
                        view_z,
                    );
                }
            }
            let key = sort_key(center, transparent, eye, items.len(), parallel_view_z);
            if transparent && parallel_view_z.is_some() {
                legacy_transparent_keys.push(sort_key(center, true, eye, items.len(), None));
                if perspective_view_z.is_none() {
                    legacy_for_custom |= custom_transparent(material);
                }
            }
            keys[usize::from(transparent)].push(key);
            items.push(item);
            Ok(())
        })?;
        let caster_bounds = Aabb::new(casts_from[0], casts_from[1]);
        let perspective_fallback = perspective_view_z.is_some() && !perspective_group;
        if legacy_for_custom || perspective_fallback {
            keys[1] = legacy_transparent_keys;
        }
        let sort_status = if !perspective_active {
            Status::NoTransparentDraws
        } else if perspective_view_z.is_none() {
            Status::LegacyFallback(Fallback::UnsupportedCamera)
        } else if perspective_fallback {
            Status::LegacyFallback(Fallback::UnsupportedGroup)
        } else {
            Status::Applied
        };

        let selected = self.selected_subtrees()?;
        let mut shaders = HashMap::new();
        let mut draws = Vec::with_capacity(items.len());
        for keys in &mut keys {
            keys.sort_unstable();
            for &key in keys.iter() {
                self.push_draw(
                    &items[key as u32 as usize],
                    &selected,
                    &frame,
                    &mut shaders,
                    &mut draws,
                )?;
            }
        }
        // The texels of a map over the whole scene have a size only now.
        let slack = casters.and_then(|c| c.slack);
        let slack = slack
            .unwrap_or_else(|| fitted_slack(caster_bounds, self.csm.as_ref(), self.sun_softness));
        let mut shadow_casters = Vec::new();
        for (item, gap) in &outside {
            if *gap > slack {
                continue;
            }
            checked.check(item.resources().1)?;
            self.push_draw(item, &selected, &frame, &mut shaders, &mut shadow_casters)?;
        }
        for (batch, gap) in &mut groups {
            batch.set_hidden(batch.is_hidden() || *gap > slack);
            // Like a single draw, one that nobody sees may have a broken material.
            if !batch.is_hidden() {
                checked.check(&batch.draw.material)?;
                batch
                    .draw
                    .material
                    .validate_secondary_uv(&batch.draw.mesh)?;
            }
        }
        // Their order stays, so that their rows on the card do as well.
        let groups = groups.into_iter().map(|(batch, _)| batch);
        frame.instance_batches.splice(0..0, groups);
        frame.draws = draws;
        frame.shadow_casters = shadow_casters;
        frame.caster_bounds = caster_bounds;
        frame.custom_shaders = shaders;
        frame.validate_globals()?;
        Ok((frame, sort_status))
    }

    // Builds in place. A draw is 256 bytes, so returning one by value costs several copies.
    fn push_draw<T: Item>(
        &self,
        item: &T,
        selected: &NodeMap<()>,
        frame: &Frame,
        shaders: &mut HashMap<ShaderHandle, Arc<CustomShaderSource>>,
        draws: &mut Vec<Draw>,
    ) -> Result<(), FrameError> {
        let (mesh, material) = item.resources();
        material.validate_secondary_uv(mesh)?;
        let stale = || FrameError::StaleResource(item.node());
        if let ShadingModel::CustomShader(handle) = material.effective_shading_model() {
            let shader = self.custom_shaders.get(handle).ok_or_else(stale)?;
            shaders.entry(handle).or_insert_with(|| shader.clone());
        }
        let skin_index = item.binding().skin_index;
        if skin_index.is_some_and(|i| i as usize >= frame.skin_palettes.len()) {
            return Err(stale());
        }
        // Scaled to nothing, as at the first frame of a pop-in animation. It has no normals
        // and covers no volume, so it is left out instead of failing the whole frame.
        let (Some(normal), prev_model) = item.matrices(self)? else {
            return Ok(());
        };
        draws.push(Draw {
            node: item.node(),
            mesh: mesh.clone(),
            material: material.clone(),
            model: *item.world(),
            prev_model,
            normal,
            skin_index,
            morph_weights: item.morph_weights().to_vec(),
            layer_mask: item.binding().layer_mask,
            selected: selected.contains_key(&item.node()),
            shadows: self.node_shadows(item.node()),
            instance: item.instance(),
        });
        Ok(())
    }
}

/// One binding of a visible node on its way into a frame.
trait Item {
    fn node(&self) -> NodeId;
    fn world(&self) -> &Mat4;
    fn binding(&self) -> &NodeBinding;
    fn resources(&self) -> (&Arc<MeshData>, &Arc<Material>);
    fn morph_weights(&self) -> &[f32];
    /// Extent as drawn, if known.
    fn bounds(&self, stage: &Stage) -> Option<WorldBounds>;
    /// Checked normal matrix, `None` for an object that is scaled to nothing, and the world
    /// matrix of the frame before.
    fn matrices(&self, stage: &Stage) -> Result<(Option<Mat4>, Mat4), FrameError>;
    /// Which copy of the node, with its placement.
    fn instance(&self) -> Option<u32> {
        None
    }
}

/// A primitive of a node with many copies that are drawn one by one.
struct Copies<'a> {
    node: NodeId,
    world: Mat4,
    binding: &'a NodeBinding,
    mesh: &'a Arc<MeshData>,
    material: &'a Arc<Material>,
    tints: Option<Vec<Arc<Material>>>,
    set: &'a InstanceSet,
}

impl Copies<'_> {
    fn visit<'a>(
        &'a self,
        stage: &'a Stage,
        place: &mut dyn FnMut(DrawItem<'a>) -> Result<(), FrameError>,
    ) -> Result<(), FrameError> {
        let morph_weights = stage.node_morph_weights(self.node).unwrap_or(&[]);
        for (i, pose) in self.set.poses().enumerate() {
            place(DrawItem {
                node: self.node,
                world: self.world.mul_mat4(pose.model),
                binding: self.binding,
                mesh: self.mesh,
                material: self.tints.as_ref().map_or(self.material, |tints| &tints[i]),
                morph_weights,
                instance: Some((i as u32, pose.model)),
            })?;
        }
        Ok(())
    }
}

/// One exact local pose result, including an unknown extent (`None`). The
/// entry is stack-local to `Stage::collect`, so neither an uncounted palette
/// mutation nor a resource/scene edit can leave a stale snapshot cache.
#[derive(Clone, Copy)]
struct SharedLocalPose {
    mesh: *const MeshData,
    skin: u32,
    local: Option<Aabb>,
}

const MIN_SHARED_PALETTE: usize = 8;

fn collect_pose_bounds<T: Item>(
    item: &T,
    mesh: &Arc<MeshData>,
    stage: &Stage,
    memo: &mut Option<SharedLocalPose>,
) -> Option<WorldBounds> {
    let Some(skin) = item.binding().skin_index else {
        *memo = None;
        // Settled non-skinned items already have their cached world bounds.
        return item.bounds(stage);
    };
    let palette = stage.skin_palettes.get(skin as usize);
    let weights = item.morph_weights();
    // A tiny palette needs little work; nonempty morph weights may differ
    // even between instances of the same mesh. Preserve the ordinary path
    // for these, missing/invalid palettes, and independently cleared streams.
    let local = if weights.is_empty()
        && palette.is_some_and(|p| p.matrices.len() >= MIN_SHARED_PALETTE)
        && mesh.joints().is_some()
        && mesh.weights().is_some()
    {
        let ptr = Arc::as_ptr(mesh);
        match *memo {
            Some(entry) if entry.mesh == ptr && entry.skin == skin => entry.local,
            _ => {
                // Same original conservative union of every joint transform;
                // do not substitute the active-joint transparency bounds.
                let local = posed_bounds(mesh, weights, palette);
                *memo = Some(SharedLocalPose {
                    mesh: ptr,
                    skin,
                    local,
                });
                local
            }
        }
    } else {
        *memo = None;
        posed_bounds(mesh, weights, palette)
    };
    local.map(|local| WorldBounds::new(local, *item.world()))
}

/// [`Item`] straight from the stage.
struct DrawItem<'a> {
    node: NodeId,
    world: Mat4,
    binding: &'a NodeBinding,
    mesh: &'a Arc<MeshData>,
    material: &'a Arc<Material>,
    morph_weights: &'a [f32],
    /// The copy of the node and its placement, which is part of `world`.
    instance: Option<(u32, Mat4)>,
}

impl DrawItem<'_> {
    fn placed(&self, stage: &Stage) -> Result<Placed, FrameError> {
        debug_assert!(self.instance.is_none());
        let (normal, prev_model) = self.matrices(stage)?;
        Ok(Placed {
            node: self.node,
            world: self.world,
            prev_model,
            normal,
            binding: *self.binding,
            bounds: self.bounds(stage),
            morph_weights: self.morph_weights.to_vec(),
        })
    }
}

impl Item for DrawItem<'_> {
    fn instance(&self) -> Option<u32> {
        self.instance.map(|(i, _)| i)
    }
    fn node(&self) -> NodeId {
        self.node
    }
    fn world(&self) -> &Mat4 {
        &self.world
    }
    fn binding(&self) -> &NodeBinding {
        self.binding
    }
    fn resources(&self) -> (&Arc<MeshData>, &Arc<Material>) {
        (self.mesh, self.material)
    }
    fn morph_weights(&self) -> &[f32] {
        self.morph_weights
    }
    fn bounds(&self, stage: &Stage) -> Option<WorldBounds> {
        let skin = self.binding.skin_index;
        let skin = skin.and_then(|i| stage.skin_palettes.get(i as usize));
        let local = posed_bounds(self.mesh, self.morph_weights, skin)?;
        Some(WorldBounds::new(local, self.world))
    }
    fn matrices(&self, stage: &Stage) -> Result<(Option<Mat4>, Mat4), FrameError> {
        if !self.morph_weights.iter().all(|w| w.is_finite()) {
            return Err(FrameError::InvalidBatch);
        }
        let prev_model = if stage.prev_world_matrices.is_empty() {
            self.world
        } else {
            let known = stage.prev_world_matrices.get(&self.node);
            match (known.copied(), self.instance) {
                (Some(node), Some((_, pose))) => node.mul_mat4(pose),
                (Some(node), None) => node,
                (None, _) => self.world,
            }
        };
        if !self.world.is_affine() || !prev_model.is_affine() {
            return Err(FrameError::Transform(self.node));
        }
        Ok((self.world.inverse_transpose_affine(), prev_model))
    }
}

/// [`Item`] whose matrices are known from earlier frames.
struct SettledItem<'a> {
    placed: &'a Placed,
    mesh: &'a Arc<MeshData>,
    material: &'a Arc<Material>,
}

impl Item for SettledItem<'_> {
    fn node(&self) -> NodeId {
        self.placed.node
    }
    fn world(&self) -> &Mat4 {
        &self.placed.world
    }
    fn binding(&self) -> &NodeBinding {
        &self.placed.binding
    }
    fn resources(&self) -> (&Arc<MeshData>, &Arc<Material>) {
        (self.mesh, self.material)
    }
    fn morph_weights(&self) -> &[f32] {
        &self.placed.morph_weights
    }
    fn bounds(&self, stage: &Stage) -> Option<WorldBounds> {
        let Some(skin) = self.placed.binding.skin_index else {
            return self.placed.bounds;
        };
        // The palettes are public, so a pose changes without a counted edit.
        let skin = stage.skin_palettes.get(skin as usize);
        let local = posed_bounds(self.mesh, &self.placed.morph_weights, skin)?;
        Some(WorldBounds::new(local, self.placed.world))
    }
    fn matrices(&self, _: &Stage) -> Result<(Option<Mat4>, Mat4), FrameError> {
        Ok((self.placed.normal, self.placed.prev_model))
    }
}

/// Every input of [`Placed`] except the skin palettes.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct StageRevision {
    scene: SceneRevision,
    meshes: (usize, u64),
    materials: (usize, u64),
    edits: u64,
}

/// List of [`Stage::settled`] and the state it belongs to.
#[derive(Default)]
struct Settled {
    state: Option<StageRevision>,
    // Whether the list was made for this state. It stays empty if that failed.
    tried: bool,
    list: Option<Arc<Vec<Placed>>>,
    /// Where the list has the bindings of a node. Made with the first need.
    places: Option<NodeMap<Range<usize>>>,
    /// Calls so far, to tell how long ago something was.
    now: u64,
    /// The nodes that are out of every group because they moved, and when they did so last.
    moved: NodeMap<u64>,
    /// Frames that asked for [`Stage::still`] for this list.
    frames: u32,
    still: Option<Arc<Still>>,
    /// The groups may be made again from this frame on, and how many later after that.
    again: u32,
    wait: u32,
}

impl Settled {
    fn end(&mut self) {
        self.still = None;
        [self.frames, self.again, self.wait] = [0; 3];
    }
}

/// One binding with everything that a frame needs from its node. It holds no resource, so
/// that a mesh or material leaves memory as soon as it is removed.
pub(crate) struct Placed {
    pub node: NodeId,
    pub world: Mat4,
    pub prev_model: Mat4,
    /// `None` for an object that is scaled to nothing.
    pub normal: Option<Mat4>,
    pub binding: NodeBinding,
    /// Not used with a skin.
    pub bounds: Option<WorldBounds>,
    pub morph_weights: Vec<f32>,
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_scene::Node;

    #[test]
    fn duplicate_unskinned_subtree_preserves_private_state_on_failure_and_resource_revisions() {
        let mut stage = Stage::default();
        let root = stage.scene.add_root(Node::new("source")).unwrap();
        let child = stage
            .scene
            .add_child(root, Node::new("hidden skin"))
            .unwrap();
        stage.scene.node_mut(child).unwrap().set_visible(false);
        let mesh = stage.meshes.insert(MeshData::plane(1.0, 1.0).unwrap());
        let material = stage.materials.insert(Material::default());
        stage.attach(root, mesh, material).unwrap();
        stage
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
        stage
            .attach_skinned(child, mesh, material, Some(0))
            .unwrap();
        stage.set_node_morph_weights(root, vec![0.25]);
        stage.set_node_selected(root, true).unwrap();
        stage
            .set_node_shadows(
                child,
                NodeShadows {
                    cast: false,
                    receive: false,
                },
            )
            .unwrap();
        stage.record_temporal_history(Mat4::IDENTITY).unwrap();
        stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
        stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
        let (settled_state, settled_list) = {
            let settled = stage.settled.lock().unwrap();
            (settled.state, settled.list.clone().unwrap())
        };
        let edits = stage.edits;
        let scene_revision = stage.scene.revision();
        let revisions = (
            stage.meshes.revision(),
            stage.materials.revision(),
            stage.textures.revision(),
            stage.custom_shaders.revision(),
        );
        let bindings = stage.bindings.clone();
        let weights = stage.morph_weights.clone();
        let selected = stage.selected.clone();
        let shadows = stage.shadows.clone();
        let previous = stage.prev_world_matrices.clone();
        let vp = stage.prev_view_projection;
        assert_eq!(
            stage.duplicate_unskinned_subtree(root, None),
            Err(SubtreeCloneError::SkinnedBinding(child))
        );
        assert_eq!(stage.edits, edits);
        assert_eq!(stage.scene.revision(), scene_revision);
        assert_eq!(stage.bindings, bindings);
        assert_eq!(stage.morph_weights, weights);
        assert_eq!(stage.selected, selected);
        assert_eq!(stage.shadows, shadows);
        assert_eq!(stage.prev_world_matrices, previous);
        assert_eq!(stage.prev_view_projection, vp);
        {
            let settled = stage.settled.lock().unwrap();
            assert_eq!(settled.state, settled_state);
            assert!(Arc::ptr_eq(settled.list.as_ref().unwrap(), &settled_list));
        }
        stage.detach(child);
        let now = stage.edits;
        let mapping = stage.duplicate_unskinned_subtree(root, None).unwrap();
        assert_eq!(stage.edits, now + 1);
        assert_ne!(stage.scene.revision(), scene_revision);
        assert_eq!(stage.scene.len(), 4);
        assert_eq!(stage.node_bindings(root), &bindings[&root]);
        assert_eq!(stage.node_bindings(mapping[0].1), &bindings[&root]);
        assert_eq!(stage.morph_weights.get(&mapping[0].1), weights.get(&root));
        assert_eq!(stage.selected, selected);
        assert_eq!(stage.prev_world_matrices, previous);
        assert_eq!(stage.prev_view_projection, vp);
        assert_eq!(stage.node_shadows(mapping[1].1), shadows[&child]);
        assert_eq!(
            revisions,
            (
                stage.meshes.revision(),
                stage.materials.revision(),
                stage.textures.revision(),
                stage.custom_shaders.revision()
            )
        );
        let frame = stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
        assert!(frame.draws.iter().any(|draw| draw.node == mapping[0].1));
        println!(
            "R54_STAGE_PRIVATE failed_revision_exact=true failed_cache_exact=true history_exact=true resource_revisions_exact=true success_edit=1"
        );
    }

    #[test]
    fn signed_parallel_depth_keys_are_stable_and_do_not_overflow() {
        let ordered = [-3.0, -1.0, 0.0, 1.0, 3.0].map(descending_signed_depth_key);
        assert!(ordered.windows(2).all(|pair| pair[0] > pair[1]));
        let depth = |z| parallel_transparency_depth(Vec3::new(1e6, 0.0, z), [0.0, 0.0, 1.0, 0.0]);
        assert_eq!(depth(-2.25), 2.25);
        assert_eq!(depth(2.0), -2.0);
        assert_eq!(depth(0.0).to_bits(), depth(-0.0).to_bits());
        assert_eq!(
            parallel_transparency_depth(
                Vec3::new(1e6, 0.0, -1_000_002.0),
                [0.0, 0.0, 1.0, 1_000_000.0],
            ),
            2.0
        );
        let diagonal = Vec3::ONE.try_normalize().unwrap();
        assert_eq!(
            parallel_transparency_depth(
                Vec3::ONE * f32::MAX,
                [diagonal.x, diagonal.y, diagonal.z, 0.0]
            ),
            -f32::MAX
        );
        assert_eq!(
            parallel_transparency_depth(Vec3::new(f32::INFINITY, 0.0, 0.0), [0.0, 0.0, 1.0, 0.0]),
            f32::NEG_INFINITY
        );
    }

    #[test]
    fn orthographic_transparency_keeps_custom_mixed_group_in_legacy_order() {
        let mut stage = Stage::default();
        let mesh = stage.meshes.insert(MeshData::plane(0.25, 0.25).unwrap());
        let ordinary = stage.materials.insert(Material {
            unlit: true,
            blend: true,
            ..Default::default()
        });
        let shader = stage.register_shader(CustomShaderSource::new(
            "sort scope",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        let custom = stage.materials.insert(Material {
            blend: true,
            shading_model: ShadingModel::CustomShader(shader),
            ..Default::default()
        });
        let mut ids = Vec::new();
        for (pos, mat) in [
            (Vec3::new(0.0, 0.0, -2.25), ordinary),
            (Vec3::new(1.5, 0.0, -2.0), ordinary),
            (Vec3::new(0.0, 0.0, -1.0), custom),
        ] {
            let mut node = Node::new("ortho sort");
            node.transform_mut().set_translation(pos);
            let id = stage.scene.add_root(node).unwrap();
            stage.attach(id, mesh, mat).unwrap();
            ids.push(id);
        }
        let [far, near, custom] = [ids[0], ids[1], ids[2]];
        let projection = Mat4::orthographic_rh_zo(-4.0, 4.0, -4.0, 4.0, 0.0, 4.0).unwrap();
        let order = |frame: &Frame| frame.draws.iter().map(|draw| draw.node).collect::<Vec<_>>();
        for cull in [false, true, true] {
            let mut frame = stage
                .extract_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO, cull)
                .unwrap();
            assert_eq!(frame.orthographic_mesh_view_direction(), Some(Vec3::Z));
            assert_eq!(frame.orthographic_transparency_sort_view_z(), None);
            assert_eq!(order(&frame), [near, far, custom]);
            frame.draws.reverse();
            frame.sort();
            assert_eq!(order(&frame), [near, far, custom]);

            // An inactive custom draw still in a directly constructed Frame
            // does not turn off the conventional visible group depth order.
            frame.layer_mask = 1;
            frame
                .draws
                .iter_mut()
                .find(|draw| draw.node == custom)
                .unwrap()
                .layer_mask = 2;
            assert_eq!(
                frame.orthographic_transparency_sort_view_z(),
                Some([0.0, 0.0, 1.0, 0.0])
            );
            frame.sort();
            assert_eq!(
                frame
                    .draws
                    .iter()
                    .filter(|draw| draw.layer_mask & frame.layer_mask != 0)
                    .map(|draw| draw.node)
                    .collect::<Vec<_>>(),
                [far, near]
            );
        }
        stage.set_node_layer_mask(custom, 2);
        stage.layer_mask = 1;
        for cull in [false, true, true] {
            let frame = stage
                .extract_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO, cull)
                .unwrap();
            assert_eq!(
                frame.orthographic_transparency_sort_view_z(),
                Some([0.0, 0.0, 1.0, 0.0])
            );
            assert_eq!(order(&frame), [far, near]);
        }
    }

    #[test]
    fn constant_decoded_alpha_is_exact_across_generated_mips_and_texture_views() {
        for (w, h) in [(2, 2), (5, 3), (1, 7)] {
            for alpha in 0..=u8::MAX {
                let rgba = (0..w * h)
                    .flat_map(|i| [(i * 17) as u8, (i * 29) as u8, 91, alpha])
                    .collect();
                let source = Texture::new(w, h, rgba).unwrap();
                assert_eq!(source.constant_alpha_byte(), Some(alpha));
                for space in [ColorSpace::Srgb, ColorSpace::Linear] {
                    let view = source
                        .clone()
                        .with_mipmaps()
                        .with_color_space(space)
                        .with_filter(TextureFilter::Nearest)
                        .with_address_modes(AddressMode::MirrorRepeat, AddressMode::ClampToEdge);
                    assert_eq!(view.constant_alpha_byte(), Some(alpha));
                    assert_eq!(view.mip_levels(), view.max_mip_levels());
                    for level in 0..view.mip_levels() {
                        let (_, _, bytes) = view.mip_level_data(level).unwrap();
                        assert!(bytes.as_chunks::<4>().0.iter().all(|p| p[3] == alpha));
                    }
                }
            }
        }
        // Even a single one-byte difference means the exact uniform proof
        // must not be used. The compressed RGBA placeholder is not evidence
        // about any of the encoded texels, even if it is opaque white.
        let varied = Texture::new(2, 1, vec![255, 0, 0, 127, 255, 0, 0, 128])
            .unwrap()
            .with_mipmaps();
        assert_eq!(varied.constant_alpha_byte(), None);
        let compressed = Texture::from_compressed(
            4,
            4,
            CompressedFormat::Bc7RgbaUnorm,
            vec![CompressedMip {
                width: 4,
                height: 4,
                data: vec![0; 16],
            }],
        )
        .unwrap();
        assert_eq!(compressed.rgba(), &[255, 255, 255, 255]);
        assert_eq!(compressed.constant_alpha_byte(), None);
        assert_eq!(
            compressed
                .with_color_space(ColorSpace::Srgb)
                .with_mipmaps()
                .constant_alpha_byte(),
            None
        );
    }

    #[test]
    fn r69_opacity_green_constant_and_varying_level_zero() {
        // Four represented bilinear weights here sum one code below one in
        // the existing RGB arithmetic. Ordinary sampling stays unchanged.
        let uv = [f32::from_bits(0x3e804189), f32::from_bits(0x3e92f1aa)];
        let make = |green: [u8; 4]| {
            let rgba = green
                .into_iter()
                .enumerate()
                .flat_map(|(i, g)| [17 * i as u8, g, 255 - 11 * i as u8, 31 * i as u8])
                .collect();
            Texture::new(2, 2, rgba)
                .unwrap()
                .with_color_space(ColorSpace::Linear)
        };
        let white = make([255; 4]);
        assert_eq!(white.sample(uv)[1].to_bits(), 0x3f7fffff);
        assert_eq!(white.sample_opacity_green(uv), 1.0);
        for g in [0, 127, 128, 255] {
            for mode in [
                AddressMode::Repeat,
                AddressMode::MirrorRepeat,
                AddressMode::ClampToEdge,
            ] {
                let t = make([g; 4]).with_address_modes(mode, mode);
                for filter in [TextureFilter::Nearest, TextureFilter::Linear] {
                    let view = t.clone().with_filter(filter);
                    for coord in [uv, [-0.001, 1.1], [0.5, 0.5], [0.25, 0.75]] {
                        assert_eq!(view.sample_opacity_green(coord), f32::from(g) / 255.0);
                    }
                }
            }
        }
        let varied = make([0, 127, 128, 255]);
        for mode in [
            AddressMode::Repeat,
            AddressMode::MirrorRepeat,
            AddressMode::ClampToEdge,
        ] {
            let t = varied.clone().with_address_modes(mode, mode);
            for coord in [uv, [-0.15, 1.1], [0.5, 0.5], [1.0, 0.25]] {
                assert_eq!(
                    t.sample_opacity_green(coord),
                    t.sample(coord)[1].clamp(0.0, 1.0)
                );
            }
            let nearest = t.with_filter(TextureFilter::Nearest);
            for coord in [uv, [-0.15, 1.1], [0.5, 0.5], [1.0, 0.25]] {
                assert_eq!(
                    nearest.sample_opacity_green(coord),
                    nearest.sample(coord)[1]
                );
            }
        }
        // Zero-weight neighboring green bytes cannot spoil exact coverage.
        assert_eq!(varied.sample_opacity_green([0.75, 0.75]), 1.0);
        assert_eq!(varied.sample_opacity_green([0.25, 0.75]), 128.0 / 255.0);
    }

    #[test]
    fn nearest_filter_matches_texel_centers_wrap_and_gamma() {
        let tex = Texture::new(
            2,
            2,
            vec![255, 0, 0, 255, 0, 255, 0, 128, 0, 0, 255, 64, 128, 0, 0, 0],
        )
        .unwrap();
        assert_eq!(tex.filter(), TextureFilter::Linear);
        assert_eq!(tex.sample([0.25, 0.25]), [1.0, 0.0, 0.0, 1.0]);
        let nearest = tex
            .clone()
            .with_filter(TextureFilter::Nearest)
            .with_mipmaps();
        // Just either side of a texel boundary; explicit mips do not blur a pixel texture.
        assert_eq!(nearest.sample([0.499, 0.25]), [1.0, 0.0, 0.0, 1.0]);
        assert_eq!(
            nearest.sample([0.501, 0.25]),
            [0.0, 1.0, 0.0, 128.0 / 255.0]
        );
        assert_eq!(nearest.sample([1.0, -0.1]), [0.0, 0.0, 1.0, 64.0 / 255.0]);
        let mirrored = nearest
            .clone()
            .with_address_modes(AddressMode::MirrorRepeat, AddressMode::ClampToEdge);
        assert_eq!(mirrored.sample([-0.1, -9.0]), [1.0, 0.0, 0.0, 1.0]);
        assert_eq!(mirrored.sample([1.3, -9.0]), [0.0, 1.0, 0.0, 128.0 / 255.0]);
        let c = nearest
            .clone()
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
        let srgb = c.sample([1.1, 1.0]);
        assert!((srgb[0] - 0.215_860_5).abs() < 1e-6 && srgb[3] == 0.0);
        let linear = c.with_color_space(ColorSpace::Linear);
        assert_eq!(linear.filter(), TextureFilter::Nearest);
        assert_eq!(linear.sample([1.1, 1.0]), [128.0 / 255.0, 0.0, 0.0, 0.0]);
        // A repeated seam blends only in the default filtering mode.
        assert!(tex.sample([1.0, 0.25])[0] > 0.0 && tex.sample([1.0, 0.25])[1] > 0.0);
    }

    #[test]
    fn r62_nearest_mip_represented_ties_and_fallbacks() {
        let raw = [0, 255, 0, 0, 255, 255, 0, 255]
            .into_iter()
            .flat_map(|v| [v, v, v, 173])
            .collect();
        let base = Texture::new(8, 1, raw)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest);
        let tex = base.clone().with_cpu_nearest_mip_sampling(true);
        let uv = [0.0625, 0.5];
        let half_below = f64::from_bits(0.5f64.to_bits() - 1);
        let half_above = f64::from_bits(0.5f64.to_bits() + 1);
        let next_below = f64::from_bits(1.5f64.to_bits() - 1);
        let expected = |v: u8| [f32::from(v) / 255.; 3];
        for (lod, byte) in [
            (f64::NAN, 0),
            (f64::INFINITY, 0),
            (-1., 0),
            (0., 0),
            (half_below, 0),
            (0.5, 128),
            (half_above, 128),
            (next_below, 128),
            (1.5, 64),
            (2.5, 128),
            (1e100, 128),
        ] {
            let got = tex.sample_cpu_nearest_mip(uv, lod);
            assert_eq!(&got[..3], &expected(byte));
            assert_eq!(got[3], 173. / 255.);
            assert_eq!(tex.sample(uv), base.sample(uv));
            assert_eq!(tex.sample_lod(uv, lod as f32), base.sample(uv));
        }
        let disabled = tex.with_cpu_nearest_mip_sampling(false);
        assert_eq!(disabled.mip_levels(), 4);
        assert_eq!(disabled.sample_cpu_nearest_mip(uv, 1.5), base.sample(uv));
        // This opt-in is not a request to create GPU-visible linear mips.
        let linear = base
            .with_filter(TextureFilter::Linear)
            .with_cpu_nearest_mip_sampling(true);
        assert_eq!(linear.mip_levels(), 1);
        assert!(!linear.cpu_nearest_mip_sampling());
    }

    #[test]
    fn texture_color_space_and_mipmaps_work() {
        let mut linear = Texture::new(4, 4, vec![128; 4 * 4 * 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear);
        assert_eq!(linear.color_space(), ColorSpace::Linear);
        assert_eq!(linear.mip_levels(), 1);
        assert_eq!(linear.max_mip_levels(), 3);
        let sample = linear.sample([0.5, 0.5]);
        assert!((sample[0] - 128.0 / 255.0).abs() < 1e-4);

        linear.generate_mipmaps();
        assert_eq!(linear.mip_levels(), 3);
        let (w1, h1, d1) = linear.mip_level_data(1).unwrap();
        assert_eq!((w1, h1, d1.len()), (2, 2, 16));
        let (w2, h2, d2) = linear.mip_level_data(2).unwrap();
        assert_eq!((w2, h2, d2.len()), (1, 1, 4));
        assert_eq!(d2, &[128, 128, 128, 255 - 127]);
    }

    #[test]
    fn a_node_scaled_to_zero_is_left_out() {
        let mut stage = Stage::default();
        let mesh = stage
            .meshes
            .insert(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
        let material = stage.materials.insert(Material::default());
        let mut ids = Vec::new();
        for scale in [Vec3::ONE, Vec3::ZERO, Vec3::new(1.0, 0.0, 1.0)] {
            let mut node = Node::new("");
            node.transform_mut().set_scale(scale);
            ids.push(stage.scene.add_root(node).unwrap());
            stage.attach(*ids.last().unwrap(), mesh, material).unwrap();
        }
        let frame = stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
        assert_eq!(
            frame.draws.iter().map(|d| d.node).collect::<Vec<_>>(),
            &ids[..1]
        );
    }

    #[test]
    fn material_pbr_extensions_and_custom_shader_snapshot_validate() {
        let mut stage = Stage::default();
        let node = stage.scene.add_root(Node::new("custom")).unwrap();
        let mesh = stage.meshes.insert(MeshData::plane(1.0, 1.0).unwrap());
        let shader = stage.register_shader(
            CustomShaderSource::new(
                "test_shader",
                "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
            )
            .with_uniform_params([1.0; 16]),
        );
        let mat = stage.materials.insert(Material {
            clearcoat: 0.7,
            clearcoat_roughness: 0.1,
            sheen_color: [0.5, 0.4, 0.3],
            sheen_roughness: 0.5,
            iridescence: 0.4,
            iridescence_ior: 1.4,
            iridescence_thickness: 380.0,
            ior: 1.52,
            transmission: 0.25,
            double_sided: true,
            shading_model: ShadingModel::CustomShader(shader),
            ..Default::default()
        });
        stage
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
        stage.attach_skinned(node, mesh, mat, Some(0)).unwrap();
        stage.set_node_morph_weights(node, vec![0.25, 0.75]);
        stage.csm = Some(CsmSettings::default());
        stage.post_process = PostProcessConfig::cinematic();
        stage.environment =
            Some(IblData::from_equirectangular_hdr(4, 2, vec![0.5; 4 * 2 * 3], 1.0).unwrap());
        stage.particle_batches.push(ParticleBatch {
            instances: vec![ParticleInstance {
                position_size: [0.0, 1.0, 0.0, 0.2],
                color: [1.0, 0.8, 0.2, 1.0],
            }]
            .into(),
            additive: true,
            texture: None,
        });
        stage.splat_batches.push(SplatBatch {
            splats: vec![SplatRecord {
                position: [0.0, 0.0, 0.0],
                opacity: 0.9,
                scale_or_conic: [0.1, 0.1, 0.1],
                radius_px: 8.0,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: [1.0, 0.5, 0.2, 0.9],
            }]
            .into(),
            projected: false,
            model: Mat4::IDENTITY,
        });
        let mut dbg = DebugLineBatch::default();
        dbg.push_line(Vec3::ZERO, Vec3::Y, [0.0, 1.0, 0.0, 1.0]);
        stage.debug_lines.push(dbg);

        let frame = stage.extract(Mat4::IDENTITY, Vec3::Z * 3.0, false).unwrap();
        assert_eq!(frame.draws.len(), 1);
        assert_eq!(frame.draws[0].skin_index, Some(0));
        assert_eq!(frame.draws[0].morph_weights, vec![0.25, 0.75]);
        assert!(frame.custom_shaders.contains_key(&shader));
        assert_eq!(frame.particle_batches.len(), 1);
        assert_eq!(frame.splat_batches.len(), 1);
        assert_eq!(frame.debug_lines.len(), 1);
        assert!(frame.csm.is_some());
        assert!(frame.environment.is_some());
        frame.validate().unwrap();
    }

    /// What a frame draws, without the camera.
    fn contents(frame: &Frame) -> Vec<String> {
        let line = |kind: &str, d: &Draw| {
            let (mesh, material) = (Arc::as_ptr(&d.mesh), Arc::as_ptr(&d.material));
            let rest = (d.node, d.skin_index, &d.morph_weights, d.layer_mask);
            let matrices = (d.model, d.prev_model, d.normal);
            format!("{kind} {mesh:p} {material:p} {rest:?} {matrices:?}")
        };
        let draws = frame.draws.iter().map(|d| line("draw", d));
        let casters = frame.shadow_casters.iter().map(|d| line("caster", d));
        let bounds = std::iter::once(format!("{:?}", frame.caster_bounds));
        draws.chain(casters).chain(bounds).collect()
    }

    #[test]
    fn a_settled_stage_gives_the_same_frames_after_any_edit() {
        let mut state = 0x1F12_3BB5_u32;
        let mut dice = move |sides: usize| {
            state ^= state << 13;
            state ^= state >> 17;
            state ^= state << 5;
            (state >> 8) as usize % sides
        };
        let mut stage = Stage::default();
        stage.lights.sun = Some(Sun::default());
        stage.csm = Some(CsmSettings::default());
        stage.skin_palettes = vec![SkinPalette::new(vec![Mat4::IDENTITY])];
        let cube = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
        let count = cube.vertices().len();
        let skinned = cube.clone();
        let skinned = skinned
            .with_skinning(vec![[0; 4]; count], vec![[1.0, 0.0, 0.0, 0.0]; count])
            .unwrap();
        let morphed = cube.clone();
        let morphed = morphed
            .with_morph_targets(vec![tria_geometry::MorphTarget {
                position_deltas: vec![[3.0, 0.0, 0.0]; count],
                ..Default::default()
            }])
            .unwrap();
        let meshes = [cube, skinned, morphed].map(|mesh| stage.meshes.insert(mesh));
        let materials: Vec<_> = (0..4)
            .map(|_| stage.materials.insert(Material::default()))
            .collect();
        let mut nodes = Vec::new();
        for i in 0..24 {
            let node = Node::new("node");
            let node = match nodes.last() {
                Some(parent) if i % 3 == 2 => stage.scene.add_child(*parent, node),
                _ => stage.scene.add_root(node),
            };
            nodes.push(node.unwrap());
        }
        let (mut settled, mut filled) = (0, 0);
        for round in 0..3000 {
            let node = nodes[dice(nodes.len())];
            let mesh = dice(3);
            let material = materials[dice(4)];
            match dice(18) {
                0..3 => {
                    let at = Vec3::new(
                        dice(41) as f32 - 20.0,
                        dice(9) as f32 - 4.0,
                        dice(41) as f32 - 20.0,
                    );
                    if let Some(mut node) = stage.scene.node_mut(node) {
                        node.transform_mut().set_translation(at);
                    }
                }
                3 => {
                    let size = Vec3::new(1.0, dice(3) as f32, 1.0);
                    if let Some(mut node) = stage.scene.node_mut(node) {
                        node.transform_mut().set_scale(size);
                    }
                }
                4 => {
                    if let Some(mut node) = stage.scene.node_mut(node) {
                        let visible = node.is_visible();
                        node.set_visible(!visible);
                    }
                }
                5 => {
                    let _ = stage.scene.reparent(node, None);
                }
                6 => {
                    let parent = nodes[dice(nodes.len())];
                    let _ = stage.scene.reparent(node, Some(parent));
                }
                7 | 8 => {
                    let skin = (mesh == 1).then_some(0);
                    let _ = stage.attach_skinned(node, meshes[mesh], material, skin);
                }
                9 => stage.detach(node),
                10 => {
                    let alpha = [1.0, 0.5][dice(2)];
                    let changed = Material {
                        base_color: [1.0, 1.0, 1.0, alpha],
                        ..Default::default()
                    };
                    stage.materials.replace(material, changed);
                }
                11 => {
                    let size = 1.0 + dice(3) as f32;
                    let changed = MeshData::cuboid(size, size, size).unwrap();
                    stage.meshes.replace(meshes[0], changed);
                }
                12 => stage.set_node_layer_mask(node, [1, u32::MAX][dice(2)]),
                13 => stage.layer_mask = [2, u32::MAX, u32::MAX][dice(3)],
                14 => stage.set_node_morph_weights(node, vec![dice(9) as f32]),
                15 => {
                    // The pose changes without a counted edit.
                    let shift = Vec3::X * (dice(21) as f32 - 10.0);
                    stage.skin_palettes =
                        vec![SkinPalette::new(vec![Mat4::from_translation(shift)])];
                }
                16 if dice(2) == 0 => stage.reset_temporal_history(),
                16 => stage.record_temporal_history(Mat4::IDENTITY).unwrap(),
                _ => {
                    let retired = stage.scene.remove_subtree(node).unwrap_or_default();
                    nodes.retain(|n| !retired.contains(n));
                    stage.prune();
                    while nodes.len() < 24 {
                        nodes.push(stage.scene.add_root(Node::new("new")).unwrap());
                    }
                }
            }
            for _ in 0..dice(4) {
                let eye = Vec3::new(dice(11) as f32 - 5.0, 2.0, 6.0);
                let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
                let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 50.0).unwrap();
                let camera = Frame::new_with_camera(view, projection, eye);
                let cull = dice(4) > 0;
                let known = stage.settled().is_some();
                let frame = stage.snapshot(camera.clone(), cull).unwrap();
                let (fresh, _) = stage
                    .collect(camera, cull, false, None, |_, place| {
                        stage.visit_bindings(place)
                    })
                    .unwrap();
                assert_eq!(contents(&frame), contents(&fresh), "round {round}");
                settled += usize::from(known);
                filled += frame.draws.len();
            }
        }
        assert!(settled > 1000 && filled > 10_000, "{settled}, {filled}");
    }

    #[test]
    fn copies_of_still_nodes_and_moving_nodes_beside_them_are_what_the_scene_says() {
        let mut state = 0x9E37_79B9_u32;
        let mut dice = move |sides: usize| {
            state ^= state << 13;
            state ^= state >> 17;
            state ^= state << 5;
            (state >> 8) as usize % sides
        };
        let mut stage = Stage::default();
        stage.lights.sun = Some(Sun::default());
        let mesh = MeshData::cuboid(0.2, 0.2, 0.2).unwrap();
        let mesh = stage.meshes.insert(mesh);
        let paint = [Material::default(), Material::default()];
        let paint = paint.map(|material| stage.materials.insert(material));
        let mut nodes: Vec<NodeId> = Vec::new();
        for i in 0..900_usize {
            let mut node = Node::new("box");
            let [x, y] = [i % 30, i / 30].map(|v| v as f32 * 0.3 - 4.0);
            node.transform_mut().set_translation(Vec3::new(x, y, 0.0));
            // A few have others below them.
            let node = match i % 9 {
                8 => stage.scene.add_child(nodes[i / 30 * 9], node),
                _ => stage.scene.add_root(node),
            };
            nodes.push(node.unwrap());
            stage.attach(nodes[i], mesh, paint[i % 2]).unwrap();
            if i % 50 == 0 {
                stage.attach(nodes[i], mesh, paint[1]).unwrap();
            }
        }
        let all = stage.bindings.values().map(Vec::len).sum::<usize>();
        let content = |frame: &Frame| -> Vec<String> {
            let draws = frame.draws.iter().chain(&frame.shadow_casters);
            let mut all: Vec<_> = draws
                .map(|d| {
                    let parts = (Arc::as_ptr(&d.mesh), Arc::as_ptr(&d.material));
                    format!("{:?}", (d.node, d.model, d.prev_model, d.normal, parts))
                })
                .collect();
            all.sort_unstable();
            all
        };
        let (mut both, mut whole, mut lists) = (0, 0, 0);
        let mut last = std::ptr::null();
        for round in 0..1500 {
            // Long times in which the same few move, and now and then something else.
            let phase = round / 100;
            for k in 0..phase % 5 * 3 {
                let id = nodes[(phase * 131 + k * 17) % nodes.len()];
                let mut node = stage.scene.node_mut(id).unwrap();
                let z = (round as f32 * 0.1 + k as f32).sin();
                node.transform_mut()
                    .set_translation(Vec3::new(k as f32, z, z));
            }
            if dice(40) == 0 {
                let id = nodes[dice(nodes.len())];
                match dice(6) {
                    0 | 1 => {
                        let mut node = stage.scene.node_mut(id).unwrap();
                        let visible = node.is_visible();
                        node.set_visible(!visible);
                    }
                    2 => {
                        let _ = stage.scene.reparent(id, Some(nodes[dice(nodes.len())]));
                    }
                    3 => stage.record_temporal_history(Mat4::IDENTITY).unwrap(),
                    4 => stage.set_node_layer_mask(id, u32::MAX),
                    _ => {
                        let mut node = stage.scene.node_mut(id).unwrap();
                        node.transform_mut().set_scale(Vec3::new(1.0, -1.0, 2.0));
                    }
                }
            }
            let eye = Vec3::new(0.0, 0.0, 12.0);
            let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
            let projection = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 50.0).unwrap();
            let mut frame = stage
                .extract_instanced(view, projection, eye, false)
                .unwrap();
            let camera = Frame::new_with_camera(view, projection, eye);
            let (fresh, _) = stage
                .collect(camera, false, false, None, |_, place| {
                    stage.visit_bindings(place)
                })
                .unwrap();
            assert_eq!(frame.caster_bounds, fresh.caster_bounds, "round {round}");
            let copies = !frame.instance_batches.is_empty();
            both += usize::from(copies && !frame.draws.is_empty());
            whole += usize::from(copies && frame.draws.is_empty());
            frame.expand_instances().unwrap();
            assert!(frame.draws.len() <= all);
            assert_eq!(content(&frame), content(&fresh), "round {round}");
            let list = stage.settled.lock().unwrap().list.clone();
            let list = list.map_or(std::ptr::null(), |list| Arc::as_ptr(&list));
            lists += usize::from(list != last);
            last = list;
        }
        assert!(
            both > 800 && whole > 0 && lists < 100,
            "{both} {whole} {lists}"
        );
    }

    #[test]
    fn a_settled_stage_notices_swapped_parts_and_keeps_no_resource() {
        let mut stages: Vec<Stage> = (0..2).map(|_| Stage::default()).collect();
        for (stage, size) in stages.iter_mut().zip([1.0, 2.0]) {
            let mesh = MeshData::cuboid(size, size, size).unwrap();
            let mesh = stage.meshes.insert(mesh);
            let material = stage.materials.insert(Material::default());
            let mut node = Node::new("box");
            node.transform_mut().set_translation(Vec3::X * size);
            let node = stage.scene.add_root(node).unwrap();
            stage.attach(node, mesh, material).unwrap();
        }
        let draw = |stage: &Stage| {
            for _ in 0..3 {
                stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
            }
            assert!(stage.settled().is_some());
            stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap().draws
        };
        assert_eq!(draw(&stages[0])[0].model.elements[12], 1.0);
        let [a, b] = &mut stages[..] else {
            unreachable!()
        };
        std::mem::swap(a, b);
        assert_eq!(draw(a)[0].model.elements[12], 2.0);
        // The bindings name nodes of the other scene, so nothing is left to draw.
        std::mem::swap(&mut a.scene, &mut b.scene);
        assert!(draw(a).is_empty());
        std::mem::swap(&mut a.scene, &mut b.scene);
        assert_eq!(draw(a).len(), 1);

        let handle = a.node_bindings(a.scene.roots()[0])[0].mesh;
        let mesh = a.meshes.remove(handle).unwrap();
        assert_eq!(Arc::strong_count(&mesh), 1);
        assert!(a.extract(Mat4::IDENTITY, Vec3::Z, false).is_err());
    }

    #[test]
    fn orthographic_mesh_view_direction_is_explicit_stable_and_unjittered() {
        let eye = Vec3::new(0.0, 4.0, 4.0);
        let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
        let unit = Mat4::orthographic_rh_zo(-1.0, 1.0, -5.0, -3.0, 0.0, 8.0).unwrap();
        let mut known = Frame::new_with_camera(view, unit, eye);
        assert_eq!(known.orthographic_mesh_view_direction(), Some(Vec3::Z));
        assert_eq!(known.raw_splat_orthographic_scales(), None);
        for offset in [[0.02, -0.03], [-0.04, 0.07], [0.0, 0.0]] {
            known.apply_subpixel_jitter(offset).unwrap();
            assert_eq!(known.orthographic_mesh_view_direction(), Some(Vec3::Z));
            assert_eq!(known.raw_splat_orthographic_scales(), None);
        }

        let zoom = Mat4::orthographic_rh_zo(0.5, -0.5, -5.0, -3.0, 0.0, 8.0).unwrap();
        let flipped = Frame::new_with_camera(view, zoom, eye);
        assert_eq!(flipped.orthographic_mesh_view_direction(), Some(Vec3::Z));
        assert_eq!(flipped.raw_splat_orthographic_scales(), Some([2.0, 1.0]));

        let rotated_eye = Vec3::new(3.0, 4.0, 5.0);
        let rotated_view = Mat4::look_at_rh(rotated_eye, Vec3::ZERO, Vec3::Y).unwrap();
        let rotated = Frame::new_with_camera(rotated_view, unit, rotated_eye);
        let direction = rotated.orthographic_mesh_view_direction().unwrap();
        assert!(direction.dot(rotated_eye.try_normalize().unwrap()) > 0.999999);
        assert!((direction.length_squared() - 1.0).abs() < 1e-6);

        let mut combined = Frame::new(unit.mul_mat4(view), eye);
        assert_eq!(combined.orthographic_mesh_view_direction(), None);
        combined.apply_subpixel_jitter([0.02, -0.03]).unwrap();
        assert_eq!(combined.orthographic_mesh_view_direction(), None);
        let perspective = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 8.0).unwrap();
        assert_eq!(
            Frame::new_with_camera(view, perspective, eye).orthographic_mesh_view_direction(),
            None
        );
        assert_eq!(
            Frame::new_with_camera(view, Mat4::IDENTITY, eye).orthographic_mesh_view_direction(),
            None
        );

        let mut custom = unit;
        custom.elements[4] = 0.25;
        assert_eq!(
            Frame::new_with_camera(view, custom, eye).orthographic_mesh_view_direction(),
            None
        );
        for scale in [
            Vec3::new(2.0, 1.0, 1.0),
            Vec3::new(-1.0, 1.0, 1.0),
            Vec3::new(0.0, 1.0, 1.0),
        ] {
            let custom_view = view.mul_mat4(Mat4::from_scale(scale));
            assert_eq!(
                Frame::new_with_camera(custom_view, unit, eye).orthographic_mesh_view_direction(),
                None
            );
        }
        let mut projective = view;
        projective.elements[3] = 0.25;
        assert_eq!(
            Frame::new_with_camera(projective, unit, eye).orthographic_mesh_view_direction(),
            None
        );
        let mut inconsistent = known;
        inconsistent.view_projection = Mat4::IDENTITY;
        assert_eq!(inconsistent.orthographic_mesh_view_direction(), None);
    }

    #[test]
    fn temporal_history_tracks_prev_matrices_and_jitter_is_excluded_from_cpu_reference() {
        use crate::SoftwareFramebuffer;

        let mut stage = Stage::default();
        let node = stage.scene.add_root(Node::new("mover")).unwrap();
        let mesh = stage.meshes.insert(MeshData::plane(1.2, 1.2).unwrap());
        let mat = stage.materials.insert(Material {
            base_color: [0.9, 0.3, 0.2, 1.0],
            unlit: true,
            ..Default::default()
        });
        stage.attach(node, mesh, mat).unwrap();
        assert_eq!(stage.node_bindings(node).len(), 1);

        let view = Mat4::look_at_rh(Vec3::new(0.0, 0.0, 3.0), Vec3::ZERO, Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 20.0).unwrap();
        let vp0 = proj.mul_mat4(view);

        let f0 = stage
            .extract_with_camera(view, proj, Vec3::new(0.0, 0.0, 3.0), false)
            .unwrap();
        assert_eq!(f0.unjittered_projection, proj);
        assert_eq!(f0.prev_view_projection, vp0);
        assert_eq!(f0.draws[0].prev_model, f0.draws[0].model);

        // Snapshot frame 0 history, then move node and camera
        stage.record_temporal_history(vp0).unwrap();
        stage
            .scene
            .node_mut(node)
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::new(0.4, 0.0, 0.0));
        let view1 = Mat4::look_at_rh(Vec3::new(0.2, 0.0, 3.0), Vec3::ZERO, Vec3::Y).unwrap();
        let mut f1 = stage
            .extract_with_camera(view1, proj, Vec3::new(0.2, 0.0, 3.0), false)
            .unwrap();
        assert_eq!(f1.prev_view_projection, vp0);
        assert_eq!(f1.draws[0].prev_model, Mat4::IDENTITY);
        assert_ne!(f1.draws[0].model, f1.draws[0].prev_model);

        // Render unjittered CPU reference, apply significant subpixel jitter, and verify CPU output is bit-exact!
        let mut fb_clean = SoftwareFramebuffer::new(32, 32).unwrap();
        fb_clean.render(&f1).unwrap();

        f1.apply_subpixel_jitter([0.08, -0.06]).unwrap();
        assert_eq!(f1.jitter_offset, [0.08, -0.06]);
        assert_eq!(f1.unjittered_projection_matrix(), proj);
        assert_ne!(f1.projection, proj);
        assert_eq!(f1.unjittered_view_projection(), proj.mul_mat4(view1));

        let mut fb_jittered = SoftwareFramebuffer::new(32, 32).unwrap();
        fb_jittered.render(&f1).unwrap();
        assert_eq!(
            fb_clean.pixels(),
            fb_jittered.pixels(),
            "camera jitter must never alter SoftwareFramebuffer reference output"
        );

        // Verify node_bindings detach + restore round-trip
        let saved = stage.node_bindings(node).to_vec();
        stage.detach(node);
        assert!(stage.node_bindings(node).is_empty());
        stage.restore_node_bindings(node, saved.clone()).unwrap();
        assert_eq!(stage.node_bindings(node), saved.as_slice());

        stage.reset_temporal_history();
        let f2 = stage
            .extract_with_camera(view1, proj, Vec3::new(0.2, 0.0, 3.0), false)
            .unwrap();
        assert_eq!(f2.draws[0].prev_model, f2.draws[0].model);
    }
}
