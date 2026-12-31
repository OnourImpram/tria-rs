//! Images for materials.
use std::{collections::HashSet, sync::Arc};

use tria::render::{AddressMode, ColorSpace, Material, Texture, TextureFilter};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, geometry::in_use, materials::images};

/// A texture slot of a material.
pub(crate) type ImageSlot = Option<Arc<Texture>>;

fn color_space(name: &str) -> Result<ColorSpace> {
    match name {
        "srgb" => Ok(ColorSpace::Srgb),
        "linear" => Ok(ColorSpace::Linear),
        _ => Err(Failure(format!(
            "`colorSpace` is \"{name}\", use srgb or linear"
        ))),
    }
}

fn wrap(field: &str, name: &str) -> Result<AddressMode> {
    match name {
        "repeat" => Ok(AddressMode::Repeat),
        "mirror" => Ok(AddressMode::MirrorRepeat),
        "clamp" => Ok(AddressMode::ClampToEdge),
        _ => Err(Failure(format!(
            "`{field}` is \"{name}\", use repeat, mirror or clamp"
        ))),
    }
}

fn filter(name: &str) -> Result<TextureFilter> {
    match name {
        "linear" => Ok(TextureFilter::Linear),
        "nearest" => Ok(TextureFilter::Nearest),
        _ => Err(Failure(format!(
            "`filter` is \"{name}\", use linear or nearest"
        ))),
    }
}

fn image(width: u32, height: u32, rgba: Vec<u8>) -> Result<Texture> {
    const MAX_TEXTURE_PIXELS: u64 = 64 * 1024 * 1024;
    let pixels = u64::from(width) * u64::from(height);
    let invalid_size = || {
        Failure(format!(
            "a texture of {width} x {height} pixels is not possible, use 1 to {MAX_TEXTURE_PIXELS} pixels"
        ))
    };
    // The pixel product fits u64 for every pair of u32 dimensions, but
    // multiplying it by four before checking the limit need not.
    if pixels == 0 || pixels > MAX_TEXTURE_PIXELS {
        return Err(invalid_size());
    }
    let expected = pixels * 4;
    if rgba.len() as u64 != expected {
        return Err(Failure(format!(
            "`data` has {} bytes, expected {expected}, which is RGBA for {width} x {height} pixels",
            rgba.len()
        )));
    }
    Texture::new(width, height, rgba).map_err(|_| invalid_size())
}

#[wasm_bindgen]
impl TriaEngine {
    /// Adds an image of RGBA bytes, top row first, and returns its id.
    pub fn create_texture(
        &mut self,
        width: u32,
        height: u32,
        rgba: Vec<u8>,
        space: &str,
        wrap_u: &str,
        wrap_v: &str,
    ) -> Result<u32> {
        self.create_texture_with_filter(width, height, rgba, space, wrap_u, wrap_v, "linear")
    }

    /// Adds an RGBA image with the given sampling filter. `nearest` uses
    /// mip level zero on both renderers; `linear` keeps the default behavior.
    #[allow(clippy::too_many_arguments)]
    pub fn create_texture_with_filter(
        &mut self,
        width: u32,
        height: u32,
        rgba: Vec<u8>,
        space: &str,
        wrap_u: &str,
        wrap_v: &str,
        sampling: &str,
    ) -> Result<u32> {
        let filter = filter(sampling)?;
        let texture = image(width, height, rgba)?
            .with_color_space(color_space(space)?)
            .with_address_modes(wrap("wrapU", wrap_u)?, wrap("wrapV", wrap_v)?)
            .with_filter(filter);
        Ok(self.textures.insert(Arc::new(texture)))
    }

    /// Adds an independent decoded texture view, sharing immutable level-zero
    /// RGBA texels but retaining a distinct resource identity. Existing material
    /// bindings are unchanged. Compressed and stored-pyramid textures are not
    /// admitted by this level-zero clone API.
    pub fn clone_texture(&mut self, id: u32) -> Result<u32> {
        let source = self.textures.get(id)?;
        if source.compressed_data().is_some() {
            return Err("cannot clone a compressed texture".into());
        }
        if source.mip_levels() != 1 {
            return Err("cannot clone a texture with stored mip levels".into());
        }
        // Material references use the outer Arc identity. Cloning that Arc
        // instead of its Texture would alias later edits and ID lookup.
        let clone = Arc::new(source.as_ref().clone());
        Ok(self.textures.insert(clone))
    }

    /// Replaces the pixels, and the size if it differs, in every material that shows the
    /// texture.
    pub fn update_texture(
        &mut self,
        id: u32,
        width: u32,
        height: u32,
        rgba: Vec<u8>,
    ) -> Result<()> {
        let old = self.textures.get(id)?.clone();
        let [u, v] = old.address_modes();
        let new = image(width, height, rgba)?
            .with_color_space(old.color_space())
            .with_address_modes(u, v)
            .with_filter(old.filter())
            .with_linear_level_zero(old.linear_level_zero())
            .with_secondary_uv(old.uses_secondary_uv());
        self.replace_texture(id, &old, Arc::new(new))
    }

    /// Edits a nonempty top-first RGBA8 rectangle of a live decoded level-zero
    /// texture without changing its size, ID or material bindings. The entire
    /// stored RGBA payload (not just the rectangle) must be within max_bytes,
    /// at most 64 MiB. Compressed textures, stored mip pyramids and active CPU
    /// mip sampling are rejected. A byte-identical edit keeps the old view;
    /// changed texels use an independent immutable backing with the existing
    /// sampling metadata. This does not issue a partial GPU upload.
    #[allow(clippy::too_many_arguments)]
    pub fn update_texture_region(
        &mut self,
        id: u32,
        x: u32,
        y: u32,
        width: u32,
        height: u32,
        rgba: Vec<u8>,
        max_bytes: u32,
    ) -> Result<()> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err("`maxBytes` must be at most 64 MiB".into());
        }
        let old = self.textures.get(id)?.clone();
        if old.compressed_data().is_some()
            || old.mip_levels() != 1
            || old.cpu_mip_sampling()
            || old.cpu_nearest_mip_sampling()
        {
            return Err(
                "texture region edits require decoded level-zero pixels without mip sampling"
                    .into(),
            );
        }
        let (full_width, full_height) = (old.width(), old.height());
        let payload = (full_width as usize)
            .checked_mul(full_height as usize)
            .and_then(|n| n.checked_mul(4))
            .ok_or("texture RGBA byte length overflow")?;
        let pixels = old.rgba();
        if payload == 0 || payload != pixels.len() {
            return Err("invalid decoded texture RGBA layout".into());
        }
        // Even an exact no-op must admit the complete resident payload.
        if payload > max_bytes as usize {
            return Err("texture region edit exceeds maxBytes".into());
        }
        if width == 0
            || height == 0
            || x.checked_add(width).is_none_or(|end| end > full_width)
            || y.checked_add(height).is_none_or(|end| end > full_height)
        {
            return Err("texture region is outside the stored image".into());
        }
        // The validated nonempty rectangle fits the checked full payload,
        // so row lengths, starts and every row endpoint fit usize.
        let stride = full_width as usize * 4;
        let row_bytes = width as usize * 4;
        let patch_bytes = row_bytes * height as usize;
        if rgba.len() != patch_bytes {
            return Err(
                "texture region data must contain exactly width * height * 4 RGBA bytes".into(),
            );
        }
        let start = y as usize * stride + x as usize * 4;
        if rgba.chunks_exact(row_bytes).enumerate().all(|(row, data)| {
            let at = start + row * stride;
            &pixels[at..at + row_bytes] == data
        }) {
            return Ok(());
        }

        let mut updated = Vec::new();
        updated.try_reserve_exact(payload)?;
        updated.extend_from_slice(pixels);
        for (row, data) in rgba.chunks_exact(row_bytes).enumerate() {
            let at = start + row * stride;
            updated[at..at + row_bytes].copy_from_slice(data);
        }
        // Reuse the existing whole-image update to recompute alpha proof and
        // preserve every sampler option and all live outer-Arc-based users.
        self.update_texture(id, full_width, full_height, updated)
    }

    /// Changes the wrapping and filter of an existing texture. Omitted settings
    /// retain their current values, including an authored level-zero linear
    /// policy. Explicitly choosing a filter selects the ordinary native
    /// filter policy. Pixel data and resource IDs stay unchanged.
    pub fn set_texture_sampling(
        &mut self,
        id: u32,
        wrap_u: Option<String>,
        wrap_v: Option<String>,
        sampling: Option<String>,
    ) -> Result<()> {
        let old = self.textures.get(id)?.clone();
        let [old_u, old_v] = old.address_modes();
        let old_filter = old.filter();
        let u = wrap_u
            .as_deref()
            .map(|name| wrap("wrapU", name))
            .transpose()?
            .unwrap_or(old_u);
        let v = wrap_v
            .as_deref()
            .map(|name| wrap("wrapV", name))
            .transpose()?
            .unwrap_or(old_v);
        let mode = sampling
            .as_deref()
            .map(filter)
            .transpose()?
            .unwrap_or(old_filter);
        let level_zero = sampling.is_none() && old.linear_level_zero();
        // Validation is complete before allocating or replacing any resource.
        // A no-op keeps the old Arc and native GPU cache identity. An explicit
        // linear selection on a level-zero view is not a no-op.
        if [u, v] == [old_u, old_v] && mode == old_filter && level_zero == old.linear_level_zero() {
            return Ok(());
        }
        let new = old
            .as_ref()
            .clone()
            .with_address_modes(u, v)
            .with_filter(mode)
            .with_linear_level_zero(level_zero);
        self.replace_texture(id, &old, Arc::new(new))
    }

    /// Reinterprets the stored RGB texels as sRGB or linear, without converting
    /// or copying them, and keeps the same texture ID. All referencing materials
    /// use the new view; independently cloned texture IDs are unaffected.
    /// Compressed textures and stored mip pyramids are not admitted. A texture
    /// used by any live normal, metallic-roughness or occlusion slot must stay
    /// linear, even if that material is not bound to a node.
    pub fn set_texture_color_space(&mut self, id: u32, space: &str) -> Result<()> {
        let old = self.textures.get(id)?.clone();
        let space = color_space(space)?;
        if old.compressed_data().is_some() {
            return Err("cannot change the color space of a compressed texture".into());
        }
        if old.mip_levels() != 1 {
            return Err("cannot change the color space of a texture with stored mip levels".into());
        }
        if space == ColorSpace::Srgb
            && self
                .materials
                .iter()
                .filter_map(|(_, &handle)| self.stage.materials.get(handle))
                .any(|material| {
                    [
                        &material.normal_texture,
                        &material.metallic_roughness_texture,
                        &material.occlusion_texture,
                    ]
                    .into_iter()
                    .flatten()
                    .any(|image| Arc::ptr_eq(image, &old))
                })
        {
            return Err(Failure(format!(
                "texture {id} must stay linear while a material uses it as a normal, metallic-roughness or occlusion map"
            )));
        }
        // Validate even a no-op before retaining the exact old view/cache
        // identity. A changed view shares level-zero RGBA and all other metadata.
        if space == old.color_space() {
            return Ok(());
        }
        let new = old.as_ref().clone().with_color_space(space);
        self.replace_texture(id, &old, Arc::new(new))
    }

    /// Copies the stored decoded level-zero RGBA8 pixels and sampling metadata.
    /// The little-endian packet contains seven u32 header values, then the
    /// original top-first RGBA bytes. The payload budget is at most 64 MiB.
    /// GPU-compressed views have no decoded RGBA here and are rejected.
    pub fn texture_pixel_snapshot(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        const HEADER: usize = 28;
        if max_bytes > MAX_BYTES {
            return Err(Failure("`maxBytes` must be at most 64 MiB".into()));
        }
        let texture = self.textures.get(id)?;
        // Compressed textures expose a white CPU placeholder, not decoded
        // pixels. Never copy that placeholder into a successful snapshot.
        if texture.compressed_data().is_some() {
            return Err("cannot read decoded pixels of a compressed texture".into());
        }
        let (width, height) = (texture.width(), texture.height());
        let payload = (width as usize)
            .checked_mul(height as usize)
            .and_then(|pixels| pixels.checked_mul(4))
            .ok_or("texture snapshot byte length overflow")?;
        let rgba = texture.rgba();
        if payload == 0 || payload != rgba.len() {
            return Err(Failure("invalid decoded texture RGBA layout".into()));
        }
        if payload > max_bytes as usize {
            return Err(Failure(format!(
                "texture snapshot exceeds maxBytes ({max_bytes})"
            )));
        }
        let total = HEADER
            .checked_add(payload)
            .ok_or("texture snapshot length overflow")?;
        let color = match texture.color_space() {
            ColorSpace::Srgb => 0u32,
            ColorSpace::Linear => 1,
        };
        let mode = |mode| match mode {
            AddressMode::Repeat => 0u32,
            AddressMode::MirrorRepeat => 1,
            AddressMode::ClampToEdge => 2,
        };
        let [u, v] = texture.address_modes();
        let sampling = match texture.filter() {
            TextureFilter::Linear => 0u32,
            TextureFilter::Nearest => 1,
        };
        // One allocation, after layout, compressed-data and byte-cap checks.
        let mut packet = Vec::new();
        packet.try_reserve_exact(total)?;
        for value in [
            width,
            height,
            color,
            mode(u),
            mode(v),
            sampling,
            u32::from(texture.linear_level_zero()),
        ] {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        packet.extend_from_slice(rgba);
        Ok(packet)
    }

    /// Copies a nonempty rectangle of stored decoded level-zero RGBA8 bytes.
    /// The payload budget bounds only the requested rectangle (at most 64 MiB).
    /// The eleven little-endian u32 header words describe the full dimensions,
    /// rectangle, color space, U/V wrapping, filter and linear-level-zero flag.
    /// No mip filtering, GPU readback, color conversion or full-image copy.
    pub fn texture_pixel_region(
        &self,
        id: u32,
        x: u32,
        y: u32,
        width: u32,
        height: u32,
        max_bytes: u32,
    ) -> Result<Vec<u8>> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        const MAX_PIXELS: u64 = 64 * 1024 * 1024;
        const HEADER: usize = 44;
        if max_bytes > MAX_BYTES {
            return Err("`maxBytes` must be at most 64 MiB".into());
        }
        let texture = self.textures.get(id)?;
        if texture.compressed_data().is_some() {
            return Err("cannot read decoded pixels of a compressed texture".into());
        }
        let (full_width, full_height) = (texture.width(), texture.height());
        let full_pixels = u64::from(full_width) * u64::from(full_height);
        let rgba = texture.rgba();
        if full_pixels == 0 || full_pixels > MAX_PIXELS || full_pixels * 4 != rgba.len() as u64 {
            return Err("invalid decoded texture RGBA layout".into());
        }
        if width == 0
            || height == 0
            || x.checked_add(width).is_none_or(|end| end > full_width)
            || y.checked_add(height).is_none_or(|end| end > full_height)
        {
            return Err("texture region is outside the stored image".into());
        }
        // The nonempty rectangle is inside the validated full layout. Even on
        // wasm32 every byte offset fits usize; no scan or copy of other rows.
        let stride = full_width as usize * 4;
        let row_bytes = width as usize * 4;
        let payload = row_bytes * height as usize;
        if payload > max_bytes as usize {
            return Err(Failure(format!(
                "texture region exceeds maxBytes ({max_bytes})"
            )));
        }
        let start = y as usize * stride + x as usize * 4;
        let color = match texture.color_space() {
            ColorSpace::Srgb => 0u32,
            ColorSpace::Linear => 1,
        };
        let mode = |mode| match mode {
            AddressMode::Repeat => 0u32,
            AddressMode::MirrorRepeat => 1,
            AddressMode::ClampToEdge => 2,
        };
        let [u, v] = texture.address_modes();
        let sampling = match texture.filter() {
            TextureFilter::Linear => 0u32,
            TextureFilter::Nearest => 1,
        };
        let mut packet = Vec::new();
        packet.try_reserve_exact(HEADER + payload)?;
        for value in [
            full_width,
            full_height,
            x,
            y,
            width,
            height,
            color,
            mode(u),
            mode(v),
            sampling,
            u32::from(texture.linear_level_zero()),
        ] {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        for row in 0..height as usize {
            let at = start + row * stride;
            packet.extend_from_slice(&rgba[at..at + row_bytes]);
        }
        Ok(packet)
    }

    /// Reads the authoritative stored texture metadata without copying texels.
    /// The owned packet contains twelve u32 values: dimensions, color space,
    /// U/V wrapping, filter, explicit linear-level-zero flag, stored and
    /// theoretical maximum mip counts, storage family, alpha-known flag and
    /// alpha byte (zero when unknown). Storage families are decoded RGBA8
    /// (0), BC7 (1), ETC2 RGBA8 (2) and ASTC 4x4 RGBA (3).
    /// No decoding, rendering, or device/mip-residency query is performed.
    pub fn texture_metadata_snapshot(&self, id: u32) -> Result<Vec<u32>> {
        use tria::render::CompressedFormat;
        let texture = self.textures.get(id)?;
        let color = match texture.color_space() {
            ColorSpace::Srgb => 0,
            ColorSpace::Linear => 1,
        };
        let mode = |mode| match mode {
            AddressMode::Repeat => 0,
            AddressMode::MirrorRepeat => 1,
            AddressMode::ClampToEdge => 2,
        };
        let [u, v] = texture.address_modes();
        let sampling = match texture.filter() {
            TextureFilter::Linear => 0,
            TextureFilter::Nearest => 1,
        };
        let storage = match texture.compressed_data() {
            None => 0,
            Some((CompressedFormat::Bc7RgbaUnorm | CompressedFormat::Bc7RgbaUnormSrgb, _)) => 1,
            Some((CompressedFormat::Etc2Rgba8Unorm | CompressedFormat::Etc2Rgba8UnormSrgb, _)) => 2,
            Some((
                CompressedFormat::Astc4x4RgbaUnorm | CompressedFormat::Astc4x4RgbaUnormSrgb,
                _,
            )) => 3,
        };
        // The compressed CPU placeholder is not evidence of source alpha.
        let alpha = if storage == 0 {
            texture.constant_alpha_byte()
        } else {
            None
        };
        let mut packet = Vec::new();
        packet.try_reserve_exact(12)?;
        packet.extend_from_slice(&[
            texture.width(),
            texture.height(),
            color,
            mode(u),
            mode(v),
            sampling,
            u32::from(texture.linear_level_zero()),
            texture.mip_levels(),
            texture.max_mip_levels(),
            storage,
            u32::from(alpha.is_some()),
            alpha.map_or(0, u32::from),
        ]);
        Ok(packet)
    }

    /// Returns owned ordered pairs of registered material IDs and authored
    /// texture-slot masks for the live texture view. Bits zero through five
    /// identify base color, normal, metallic-roughness, occlusion, emissive
    /// and matcap slots respectively. The budget admits the complete live
    /// material registry (zero through 65536 entries), not just matches.
    /// This observes material handles, including unbound or hidden users,
    /// without reading texels, rendering or changing the scene.
    pub fn texture_material_uses(&self, id: u32, max_materials: u32) -> Result<Vec<u32>> {
        if max_materials > 65536 {
            return Err("material snapshot limit must be from 0 to 65536".into());
        }
        let texture = self.textures.get(id)?;
        let count = self.materials.len();
        if count > max_materials as usize {
            return Err("material snapshot limit exceeded".into());
        }

        // Distinct registered handles may share the same Material Arc. They
        // are independent material IDs, but registering the same handle
        // twice would make this registry ambiguous.
        let mut seen = HashSet::new();
        seen.try_reserve(count)?;
        let mut rows = Vec::new();
        rows.try_reserve_exact(count)?;
        for (material_id, &handle) in self.materials.iter() {
            if !seen.insert(handle) {
                return Err("ambiguous material registration".into());
            }
            let material = self
                .stage
                .materials
                .get(handle)
                .ok_or("missing registered material")?;
            let mut mask = 0;
            // Compare outer texture views, not their potentially shared
            // immutable pixels, and do not copy the material or its images.
            for (bit, slot) in [
                &material.texture,
                &material.normal_texture,
                &material.metallic_roughness_texture,
                &material.occlusion_texture,
                &material.emissive_texture,
                &material.matcap_texture,
            ]
            .into_iter()
            .enumerate()
            {
                if slot
                    .as_ref()
                    .is_some_and(|image| Arc::ptr_eq(image, texture))
                {
                    mask |= 1 << bit;
                }
            }
            if mask != 0 {
                rows.push([material_id, mask]);
            }
        }
        rows.sort_unstable_by_key(|row| row[0]);
        Ok(rows.into_flattened())
    }

    /// `[width, height]` of a texture.
    pub fn texture_size(&self, id: u32) -> Result<Vec<u32>> {
        let texture = self.textures.get(id)?;
        Ok(vec![texture.width(), texture.height()])
    }

    /// Frees a texture. It must not be in use.
    pub fn remove_texture(&mut self, id: u32) -> Result<()> {
        let users = self.texture_users(id)?;
        if users > 0 {
            return Err(in_use("texture", id, users, "material"));
        }
        self.textures.remove(id);
        Ok(())
    }

    /// Number of materials that show a texture.
    pub(crate) fn texture_users(&self, id: u32) -> Result<usize> {
        let texture = self.textures.get(id)?;
        let users = self
            .materials
            .iter()
            .filter_map(|(_, &handle)| self.stage.materials.get(handle))
            .filter(|material| shows(material, texture));
        Ok(users.count())
    }
}

impl TriaEngine {
    /// Rebind only references to the replaced sampling view. Independent views
    /// may share immutable texels without sharing the outer Arc or its settings.
    fn replace_texture(&mut self, id: u32, old: &Arc<Texture>, new: Arc<Texture>) -> Result<()> {
        // Acquire the live ID before changing any material. There are no
        // fallible operations after the first replacement.
        let resident = self.textures.get_mut(id)?;
        for (_, &handle) in self.materials.iter() {
            let Some(material) = self.stage.materials.get(handle) else {
                continue;
            };
            if !shows(material, old) {
                continue;
            }
            let mut material = Material::clone(material);
            for slot in images(&mut material) {
                if slot.as_ref().is_some_and(|image| Arc::ptr_eq(image, old)) {
                    *slot = Some(new.clone());
                }
            }
            self.stage.materials.replace(handle, material);
        }
        *resident = new;
        Ok(())
    }
}

fn shows(material: &Material, texture: &Arc<Texture>) -> bool {
    images(&mut material.clone())
        .into_iter()
        .flatten()
        .any(|image| Arc::ptr_eq(image, texture))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r47_sampler_level_zero_survives_pixels_and_wrap_but_explicit_filter_replaces() {
        let mut engine = TriaEngine::new(16, 16).unwrap();
        let pixels = vec![255, 0, 0, 255, 0, 0, 255, 255];
        let texture = Texture::new(2, 1, pixels.clone())
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_linear_level_zero(true)
            .with_secondary_uv(true);
        let shared = engine.textures.insert(Arc::new(texture.clone()));
        let peer = engine
            .textures
            .insert(Arc::new(texture.with_filter(TextureFilter::Linear)));
        let original = engine.textures.get(shared).unwrap().clone();
        let independent = engine.textures.get(peer).unwrap().clone();
        assert!(original.linear_level_zero());
        assert!(!independent.linear_level_zero());
        assert!(std::ptr::eq(
            original.rgba().as_ptr(),
            independent.rgba().as_ptr()
        ));
        let material = engine
            .set_material(
                None,
                "normalTexture,occlusionTexture",
                &[f64::from(shared); 2],
            )
            .unwrap();
        let handle = *engine.materials.get(material).unwrap();
        let assert_bound = |engine: &TriaEngine, view: &Arc<Texture>| {
            let mat = engine.stage.materials.get(handle).unwrap();
            assert!(Arc::ptr_eq(mat.normal_texture.as_ref().unwrap(), view));
            assert!(Arc::ptr_eq(mat.occlusion_texture.as_ref().unwrap(), view));
            assert!(Arc::ptr_eq(
                engine.textures.get(peer).unwrap(),
                &independent
            ));
            assert_eq!(engine.texture_users(shared).unwrap(), 1);
            assert!(view.uses_secondary_uv());
            assert_eq!(view.color_space(), ColorSpace::Linear);
        };
        engine
            .set_texture_sampling(shared, None, None, None)
            .unwrap();
        assert!(Arc::ptr_eq(engine.textures.get(shared).unwrap(), &original));
        engine
            .set_texture_sampling(shared, Some("mirror".into()), None, None)
            .unwrap();
        let wrapped = engine.textures.get(shared).unwrap().clone();
        assert!(wrapped.linear_level_zero());
        assert!(!Arc::ptr_eq(&wrapped, &original));
        assert!(std::ptr::eq(
            wrapped.rgba().as_ptr(),
            original.rgba().as_ptr()
        ));
        assert_eq!(
            wrapped.address_modes(),
            [AddressMode::MirrorRepeat, AddressMode::Repeat]
        );
        assert_bound(&engine, &wrapped);
        engine
            .update_texture(shared, 2, 1, vec![0, 255, 0, 255, 255, 255, 0, 255])
            .unwrap();
        let updated = engine.textures.get(shared).unwrap().clone();
        assert!(updated.linear_level_zero());
        assert_eq!(updated.address_modes(), wrapped.address_modes());
        assert_bound(&engine, &updated);
        assert_eq!(independent.rgba(), pixels);
        assert!(
            engine
                .set_texture_sampling(shared, Some("clamp".into()), None, Some("invalid".into()))
                .is_err()
        );
        assert!(Arc::ptr_eq(engine.textures.get(shared).unwrap(), &updated));
        engine
            .set_texture_sampling(shared, None, None, Some("linear".into()))
            .unwrap();
        let ordinary = engine.textures.get(shared).unwrap().clone();
        assert!(!ordinary.linear_level_zero());
        assert_eq!(ordinary.filter(), TextureFilter::Linear);
        assert!(!Arc::ptr_eq(&ordinary, &updated));
        assert!(std::ptr::eq(
            ordinary.rgba().as_ptr(),
            updated.rgba().as_ptr()
        ));
        assert_bound(&engine, &ordinary);
        engine
            .set_texture_sampling(shared, None, None, Some("linear".into()))
            .unwrap();
        assert!(Arc::ptr_eq(engine.textures.get(shared).unwrap(), &ordinary));
        assert!(engine.remove_texture(shared).is_err());
        println!(
            "R47_LINEAR_SDK wrap_preserved=true update_preserved=true invalid_atomic=true explicit_override=true rebind_two_slots=true peer_unchanged=true"
        );
    }
}

#[cfg(test)]
mod r60_readback_tests;

#[cfg(test)]
mod r65_clone_controls;
#[cfg(test)]
mod r65_clone_tests;

#[cfg(test)]
mod r68_colorspace_controls;
#[cfg(test)]
mod r68_colorspace_tests;

#[cfg(test)]
mod r80_texture_region_controls;
#[cfg(test)]
mod r80_texture_region_tests;

#[cfg(test)]
mod r90_texture_metadata_controls;
#[cfg(test)]
mod r90_texture_metadata_tests;

#[cfg(test)]
mod r94_texture_material_uses_controls;

#[cfg(test)]
mod r94_texture_material_uses_tests;

#[cfg(test)]
mod r103_texture_read_region_tests;
