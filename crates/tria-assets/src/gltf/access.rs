//! Validate every byte range before allocating output arrays. A sparse overlay
//! obeys separate tightly packed view rules and cannot escape its own view.

use super::{meshopt, raw};
use crate::{AssetError, Limits, Result, charge};
use std::borrow::Cow;

pub(super) const BYTE: u32 = 5120;
pub(super) const U8: u32 = 5121;
pub(super) const SHORT: u32 = 5122;
pub(super) const U16: u32 = 5123;
pub(super) const U32: u32 = 5125;
pub(super) const FLOAT: u32 = 5126;

fn width(component: u32) -> Result<usize> {
    match component {
        BYTE | U8 => Ok(1),
        SHORT | U16 => Ok(2),
        U32 | FLOAT => Ok(4),
        _ => Err(AssetError::Invalid("accessor component type")),
    }
}

fn unsigned(bytes: &[u8]) -> Result<u32> {
    match bytes {
        [a] => Ok(u32::from(*a)),
        [a, b] => Ok(u16::from_le_bytes([*a, *b]).into()),
        [a, b, c, d] => Ok(u32::from_le_bytes([*a, *b, *c, *d])),
        _ => Err(AssetError::Invalid("unsigned element width")),
    }
}

fn scalar(bytes: &[u8], component: u32, normalized: bool) -> Result<f32> {
    let raw = unsigned(bytes)?;
    let (value, max) = match component {
        BYTE => (raw as i8 as f32, 127.0),
        U8 => (raw as f32, 255.0),
        SHORT => (raw as i16 as f32, 32767.0),
        U16 => (raw as f32, 65535.0),
        FLOAT => (f32::from_bits(raw), 1.0),
        _ => return Err(AssetError::Invalid("floating attribute component")),
    };
    if !value.is_finite() {
        return Err(AssetError::Invalid("non-finite accessor data"));
    }
    Ok(if normalized {
        (value / max).max(-1.0)
    } else {
        value
    })
}

#[derive(Clone, Copy)]
pub(super) enum Usage {
    Position,
    MorphPosition,
    Normal,
    Tangent,
    Uv,
    Color,
    Joints,
    Weights,
    Floats,
    AnimationNormalized,
    InstanceRotation,
    InstanceVector,
}

struct View<'a> {
    raw: &'a raw::View,
    bytes: Cow<'a, [u8]>,
}

pub(super) struct Reader<'a> {
    views: Vec<View<'a>>,
    accessors: &'a [raw::Accessor],
    quantized: bool,
}

struct Span<'a> {
    bytes: &'a [u8],
    stride: usize,
    width: usize,
}

impl Span<'_> {
    fn element(&self, index: usize) -> &[u8] {
        // The greatest possible end offset is already checked by Reader::span.
        let start = index * self.stride;
        &self.bytes[start..start + self.width]
    }
}

#[derive(Clone, Copy)]
enum Layout {
    Vertex,
    Packed,
    Animation,
    Sparse,
}

impl<'a> Reader<'a> {
    pub fn new(
        document: &'a raw::Document,
        buffers: &'a [Cow<'_, [u8]>],
        limits: &mut Limits,
    ) -> Result<Self> {
        let mut views = Vec::with_capacity(document.buffer_views.len());
        for raw in &document.buffer_views {
            if raw.byte_length == 0
                || raw
                    .byte_stride
                    .is_some_and(|stride| !(4..=252).contains(&stride) || stride % 4 != 0)
            {
                return Err(AssetError::Invalid("bufferView length or stride"));
            }
            let bytes = if let Some((_, ext)) = raw.extensions.compression() {
                let src_buf = document
                    .buffers
                    .get(ext.buffer)
                    .ok_or(AssetError::Invalid("meshopt source buffer index"))?;
                if src_buf.extensions.fallback().is_some() {
                    return Err(AssetError::Invalid("meshopt source is fallback buffer"));
                }
                let expected = ext
                    .count
                    .checked_mul(ext.byte_stride)
                    .ok_or(AssetError::Limit("meshopt output size overflow"))?;
                if expected != raw.byte_length {
                    return Err(AssetError::Invalid("meshopt output byteLength mismatch"));
                }
                charge(
                    &mut limits.max_buffer_bytes,
                    expected,
                    "meshopt decoded bytes",
                )?;
                let compressed = buffers
                    .get(ext.buffer)
                    .and_then(|b| b.get(ext.byte_offset..))
                    .and_then(|tail| tail.get(..ext.byte_length))
                    .ok_or(AssetError::Invalid("meshopt bufferView outside buffer"))?;
                let mode = meshopt::Mode::parse(&ext.mode)?;
                let filter = meshopt::Filter::parse(ext.filter.as_deref())?;
                Cow::Owned(meshopt::decode_buffer(
                    compressed,
                    ext.count,
                    ext.byte_stride,
                    mode,
                    filter,
                )?)
            } else {
                let fallback = document
                    .buffers
                    .get(raw.buffer)
                    .and_then(|b| b.extensions.fallback());
                if let Some(flavor) = fallback {
                    return Err(AssetError::Invalid(match flavor {
                        raw::MeshoptFlavor::Ext => {
                            "fallback bufferView missing EXT_meshopt_compression"
                        }
                        raw::MeshoptFlavor::Khr => {
                            "fallback bufferView missing KHR_meshopt_compression"
                        }
                    }));
                }
                let slice = buffers
                    .get(raw.buffer)
                    .and_then(|b| b.get(raw.byte_offset..))
                    .and_then(|tail| tail.get(..raw.byte_length))
                    .ok_or(AssetError::Invalid("bufferView outside buffer"))?;
                Cow::Borrowed(slice)
            };
            views.push(View { raw, bytes });
        }
        let quantized = document
            .extensions_used
            .iter()
            .chain(&document.extensions_required)
            .any(|s| s == "KHR_mesh_quantization");
        Ok(Self {
            views,
            accessors: &document.accessors,
            quantized,
        })
    }

    pub fn image(&self, index: usize) -> Result<&[u8]> {
        let view = self
            .views
            .get(index)
            .ok_or(AssetError::Invalid("image bufferView index"))?;
        if view.raw.byte_stride.is_some() || view.raw.target.is_some() {
            return Err(AssetError::Invalid(
                "image bufferView with stride or target",
            ));
        }
        Ok(&view.bytes)
    }

    #[cfg(feature = "draco")]
    pub fn raw_view(&self, index: usize) -> Result<&[u8]> {
        let view = self
            .views
            .get(index)
            .ok_or(AssetError::Invalid("Draco bufferView index"))?;
        if view.raw.byte_stride.is_some() || view.raw.target.is_some() {
            return Err(AssetError::Invalid(
                "Draco bufferView with stride or target",
            ));
        }
        Ok(&view.bytes)
    }

    pub fn at(&self, index: usize) -> Result<&raw::Accessor> {
        self.accessors
            .get(index)
            .ok_or(AssetError::Invalid("accessor index"))
    }

    fn span(
        &self,
        view: usize,
        offset: usize,
        count: usize,
        component: usize,
        width: usize,
        layout: Layout,
    ) -> Result<Span<'_>> {
        let view = self
            .views
            .get(view)
            .ok_or(AssetError::Invalid("bufferView index"))?;
        let stride = view.raw.byte_stride.unwrap_or(width);
        if count == 0
            || stride < width
            || !offset.is_multiple_of(component)
            || !view.raw.byte_offset.is_multiple_of(component)
        {
            return Err(AssetError::Invalid("accessor alignment, stride or count"));
        }
        match layout {
            Layout::Vertex if !offset.is_multiple_of(4) || !stride.is_multiple_of(4) => {
                return Err(AssetError::Invalid("unaligned vertex attribute"));
            }
            // Some older exporters emit a redundant packed stride for
            // animation data. Still reject any interleaving of these streams.
            Layout::Animation if stride != width => {
                return Err(AssetError::Invalid("interleaved animation"));
            }
            Layout::Packed | Layout::Sparse if view.raw.byte_stride.is_some() => {
                return Err(AssetError::Invalid("unexpected byteStride"));
            }
            Layout::Sparse if view.raw.target.is_some() => {
                return Err(AssetError::Invalid("sparse bufferView target"));
            }
            _ => {}
        }
        let bytes = (count - 1)
            .checked_mul(stride)
            .and_then(|n| n.checked_add(width))
            .and_then(|n| view.bytes.get(offset..)?.get(..n))
            .ok_or(AssetError::Invalid("accessor outside bufferView"))?;
        Ok(Span {
            bytes,
            stride,
            width,
        })
    }

    fn read<T: Copy + Default>(
        &self,
        accessor: &raw::Accessor,
        components: usize,
        retain: usize,
        layout: Layout,
        decode: impl Fn(&[u8]) -> Result<T>,
    ) -> Result<Vec<T>> {
        let a = accessor;
        let component = width(a.component_type)?;
        let size = components * component;
        let base = if let Some(index) = a.buffer_view {
            Some(self.span(index, a.byte_offset, a.count, component, size, layout)?)
        } else {
            if a.byte_offset != 0 {
                return Err(AssetError::Invalid("offset without bufferView"));
            }
            None
        };
        let sparse = if let Some(s) = &a.sparse {
            if s.count == 0
                || s.count > a.count
                || !matches!(s.indices.component_type, U8 | U16 | U32)
            {
                return Err(AssetError::Invalid("sparse count or index component"));
            }
            let iw = width(s.indices.component_type)?;
            let indices = self.span(
                s.indices.buffer_view,
                s.indices.byte_offset,
                s.count,
                iw,
                iw,
                Layout::Sparse,
            )?;
            let values = self.span(
                s.values.buffer_view,
                s.values.byte_offset,
                s.count,
                component,
                size,
                Layout::Sparse,
            )?;
            Some((s.count, indices, values))
        } else {
            None
        };
        let mut out = Vec::new();
        out.try_reserve_exact(retain)
            .map_err(|_| AssetError::Limit("accessor allocation"))?;
        if let Some(base) = base {
            for i in 0..retain {
                out.push(decode(base.element(i))?);
            }
            // An inverse-bind accessor can legally contain an unused suffix.
            // Still validate its whole declared byte range and finite values,
            // without allocating storage for matrices the skin will not use.
            for i in retain..a.count {
                decode(base.element(i))?;
            }
        } else {
            out.resize(retain, T::default());
        }
        if let Some((count, indices, values)) = sparse {
            let mut last = None;
            for i in 0..count {
                let index = unsigned(indices.element(i))? as usize;
                if index >= a.count || last.is_some_and(|prev| prev >= index) {
                    return Err(AssetError::Invalid(
                        "sparse indices out of range or not strictly increasing",
                    ));
                }
                let value = decode(values.element(i))?;
                if let Some(entry) = out.get_mut(index) {
                    *entry = value;
                }
                last = Some(index);
            }
        }
        Ok(out)
    }

    pub fn indices(&self, index: usize, limit: usize) -> Result<Vec<u32>> {
        let a = self.at(index)?;
        if a.count > limit {
            return Err(AssetError::Limit("indices"));
        }
        if a.count == 0 || a.shape != "SCALAR" || a.normalized {
            return Err(AssetError::Invalid("index accessor"));
        }
        let restart = match a.component_type {
            U8 => u32::from(u8::MAX),
            U16 => u32::from(u16::MAX),
            U32 => u32::MAX,
            _ => return Err(AssetError::Invalid("index component type")),
        };
        self.read(a, 1, a.count, Layout::Packed, |bytes| {
            let i = unsigned(bytes)?;
            if i == restart {
                Err(AssetError::Invalid("reserved primitive restart index"))
            } else {
                Ok(i)
            }
        })
    }

    pub fn values<const N: usize>(
        &self,
        index: usize,
        usage: Usage,
        count: usize,
    ) -> Result<Vec<[f32; N]>>
    where
        [f32; N]: Default,
    {
        self.values_prefix(index, usage, count, count)
    }

    /// Decode a declared accessor, retaining only its first `retain` elements.
    /// Ordinary attribute/animation callers require exact counts; inverse
    /// binds may specify a longer accessor than their joint list.
    pub fn values_prefix<const N: usize>(
        &self,
        index: usize,
        usage: Usage,
        count: usize,
        retain: usize,
    ) -> Result<Vec<[f32; N]>>
    where
        [f32; N]: Default,
    {
        if retain > count {
            return Err(AssetError::Invalid("accessor retained count"));
        }
        let a = self.checked_values::<N>(index, usage, count)?;
        let layout = if matches!(usage, Usage::Floats | Usage::AnimationNormalized) {
            Layout::Animation
        } else {
            Layout::Vertex
        };
        let size = width(a.component_type)?;
        self.read(a, N, retain, layout, |bytes| {
            let mut out = [0.; N];
            for (value, chunk) in out.iter_mut().zip(bytes.chunks_exact(size)) {
                *value = scalar(chunk, a.component_type, a.normalized)?;
            }
            Ok(out)
        })
    }

    /// Check the declared shape/count/component policy independently of how
    /// an attribute's bytes are supplied (core accessors or Draco).
    pub fn checked_values<const N: usize>(
        &self,
        index: usize,
        usage: Usage,
        count: usize,
    ) -> Result<&raw::Accessor> {
        let a = self.at(index)?;
        let shape = match N {
            1 => "SCALAR",
            2 => "VEC2",
            3 => "VEC3",
            4 => "VEC4",
            16 => "MAT4",
            _ => return Err(AssetError::Invalid("accessor width")),
        };
        if a.count == 0 || a.count != count || a.shape != shape {
            return Err(AssetError::Invalid("accessor shape or count"));
        }
        let float = a.component_type == FLOAT && !a.normalized;
        let unorm = matches!(a.component_type, U8 | U16) && a.normalized;
        let quantized = self.quantized && matches!(a.component_type, BYTE | SHORT | U8 | U16);
        let valid = match usage {
            Usage::Position => float || quantized,
            // KHR_mesh_quantization allows unsigned base positions, but morph
            // position offsets must be signed BYTE/SHORT (raw or normalized).
            Usage::MorphPosition => {
                float || (quantized && matches!(a.component_type, BYTE | SHORT))
            }
            Usage::Normal | Usage::Tangent => {
                float || (quantized && a.normalized && matches!(a.component_type, BYTE | SHORT))
            }
            Usage::Uv => float || unorm || quantized,
            Usage::Color | Usage::Weights => float || unorm,
            Usage::Joints => matches!(a.component_type, U8 | U16) && !a.normalized,
            Usage::Floats | Usage::InstanceVector => float,
            // glTF 2.0 §5.8 allows normalized integer accessors for animation rotation & morph weight outputs.
            Usage::AnimationNormalized => {
                float || (a.normalized && matches!(a.component_type, BYTE | U8 | SHORT | U16))
            }
            Usage::InstanceRotation => {
                float || (a.normalized && matches!(a.component_type, BYTE | SHORT))
            }
        };
        if !valid {
            return Err(AssetError::Invalid(
                "invalid attribute component or normalization",
            ));
        }
        Ok(a)
    }
}
