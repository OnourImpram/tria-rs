//! Images for materials.
use std::sync::Arc;

use tria::render::{AddressMode, ColorSpace, Material, Texture};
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

fn image(width: u32, height: u32, rgba: Vec<u8>) -> Result<Texture> {
    let expected = u64::from(width) * u64::from(height) * 4;
    if rgba.len() as u64 != expected {
        return Err(Failure(format!(
            "`data` has {} bytes, expected {expected}, which is RGBA for {width} x {height} pixels",
            rgba.len()
        )));
    }
    Texture::new(width, height, rgba).map_err(|_| {
        Failure(format!(
            "a texture of {width} x {height} pixels is not possible, use 1 to 67108864 pixels"
        ))
    })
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
        let texture = image(width, height, rgba)?
            .with_color_space(color_space(space)?)
            .with_address_modes(wrap("wrapU", wrap_u)?, wrap("wrapV", wrap_v)?);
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
            .with_filter(old.filter());
        let new = Arc::new(new);
        for (_, &handle) in self.materials.iter() {
            let Some(material) = self.stage.materials.get(handle) else {
                continue;
            };
            if !shows(material, &old) {
                continue;
            }
            let mut material = Material::clone(material);
            for slot in images(&mut material) {
                if slot.as_ref().is_some_and(|image| Arc::ptr_eq(image, &old)) {
                    *slot = Some(new.clone());
                }
            }
            self.stage.materials.replace(handle, material);
        }
        *self.textures.get_mut(id)? = new;
        Ok(())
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

fn shows(material: &Material, texture: &Arc<Texture>) -> bool {
    images(&mut material.clone())
        .into_iter()
        .flatten()
        .any(|image| Arc::ptr_eq(image, texture))
}
