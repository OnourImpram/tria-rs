//! Images for materials.
use std::sync::Arc;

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
            .with_secondary_uv(old.uses_secondary_uv());
        self.replace_texture(id, &old, Arc::new(new))
    }

    /// Changes the wrapping and filter of an existing texture. Omitted settings
    /// retain their current values. Pixel data and resource IDs stay unchanged.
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
        // Validation is complete before allocating or replacing any resource.
        // A no-op keeps the old Arc and native GPU cache identity.
        if [u, v] == [old_u, old_v] && mode == old_filter {
            return Ok(());
        }
        let new = old
            .as_ref()
            .clone()
            .with_address_modes(u, v)
            .with_filter(mode);
        self.replace_texture(id, &old, Arc::new(new))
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
