//! A glTF file that is read and checked but not in the scene yet, so that the browser can decode
//! its PNG images beside the main thread. That gives the pixels that this crate would decode.
use std::collections::BTreeMap;

use tria::Imported;
use tria::assets::{
    AssetError, GltfCopies, GltfOptions, Image, Limits, ParsedGltf, RgbaImage,
    load_gltf_with_options,
};
use wasm_bindgen::prelude::*;

use super::Files;
use crate::{Result, TriaEngine};

/// Below this many pixels an image is decoded faster than handed around.
const WORTH_HANDING: u64 = 256 * 256;

/// Width and height of a PNG image with at most eight bits a channel. Deeper ones are rounded to
/// eight bits, and not by everyone in the same way.
fn png_size(bytes: &[u8]) -> Option<[u32; 2]> {
    let head: &[u8; 25] = bytes.first_chunk()?;
    if !head.starts_with(b"\x89PNG\r\n\x1a\n") || &head[12..16] != b"IHDR" || head[24] > 8 {
        return None;
    }
    let number = |at: usize| u32::from_be_bytes([head[at], head[at + 1], head[at + 2], head[at + 3]]);
    Some([number(16), number(20)])
}

/// A glTF file between reading and adding it to the scene.
#[wasm_bindgen]
pub struct OpenGltf {
    parsed: ParsedGltf,
    decoded: BTreeMap<usize, RgbaImage>,
}

#[wasm_bindgen]
impl OpenGltf {
    /// Indices of the PNG images that a texture uses and that are worth decoding elsewhere.
    pub fn png_images(&self) -> Vec<u32> {
        let asset = self.parsed.asset();
        let limits = Limits::default();
        let mut used: Vec<_> = asset.textures.iter().map(|t| t.image).collect();
        used.sort_unstable();
        used.dedup();
        used.retain(|&index| {
            let Some(Image::Encoded(bytes)) = asset.images.get(index) else {
                return false;
            };
            png_size(bytes).is_some_and(|[width, height]| {
                let pixels = u64::from(width) * u64::from(height);
                width.max(height) <= limits.max_image_dimension
                    && (WORTH_HANDING..=limits.max_image_pixels as u64).contains(&pixels)
            })
        });
        used.into_iter().map(|index| index as u32).collect()
    }

    /// The encoded bytes of an image.
    pub fn image_bytes(&self, index: u32) -> Result<Vec<u8>> {
        match self.parsed.asset().images.get(index as usize) {
            Some(Image::Encoded(bytes)) => Ok(bytes.clone()),
            _ => Err(AssetError::Invalid("image index").into()),
        }
    }

    /// Takes the straight pixels of an image, RGBA or `bgra`. Does not if they are not as large as
    /// the file says, and the engine then decodes the image itself.
    pub fn set_pixels(
        &mut self,
        index: u32,
        width: u32,
        height: u32,
        mut pixels: Vec<u8>,
        bgra: bool,
    ) -> bool {
        let size = match self.parsed.asset().images.get(index as usize) {
            Some(Image::Encoded(bytes)) => png_size(bytes),
            _ => None,
        };
        let fits = size == Some([width, height])
            && pixels.len() as u64 == 4 * u64::from(width) * u64::from(height);
        if fits {
            if bgra {
                for texel in pixels.as_chunks_mut().0 {
                    let word = u32::from_le_bytes(*texel);
                    let ends = (word >> 16) & 0xff | (word & 0xff) << 16;
                    *texel = (word & 0xff00_ff00 | ends).to_le_bytes();
                }
            }
            let image = RgbaImage {
                width,
                height,
                pixels,
            };
            self.decoded.insert(index as usize, image);
        }
        fits
    }
}

#[wasm_bindgen]
impl TriaEngine {
    /// Reads a binary or JSON glTF file with the other files in `files`, and with one authored
    /// material variant if an ordinal is given. With `lists` the copies of `EXT_mesh_gpu_instancing`
    /// stay a list at their node, without it each becomes a node. The scene stays as it is.
    pub fn open_gltf(
        &self,
        bytes: &[u8],
        files: &Files,
        ordinal: Option<u32>,
        lists: bool,
    ) -> Result<OpenGltf> {
        let mut options = GltfOptions::default();
        options.material_variant = ordinal.map(|ordinal| ordinal as usize);
        if lists {
            options.copies = GltfCopies::List;
        }
        let parsed = load_gltf_with_options(bytes, &options, |uri| files.get(uri).map(Into::into))?;
        Ok(OpenGltf {
            parsed,
            decoded: BTreeMap::new(),
        })
    }

    /// Adds an opened file to the scene and returns the id of the model. Images without pixels
    /// are decoded here.
    pub fn load_open_gltf(&mut self, file: OpenGltf, name: &str, lights: bool) -> Result<u32> {
        let OpenGltf { parsed, decoded } = file;
        let imported = Imported::from_parsed_gltf_with_images(&parsed, decoded)?;
        self.add_imported_asset(parsed.asset(), &imported, name, lights)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_png_with_up_to_eight_bits_is_handed_out() {
        let png = |depth: u8| {
            let mut bytes = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\x02\0\0\0\x01\0".to_vec();
            bytes.extend([depth, 6, 0, 0, 0]);
            bytes
        };
        assert_eq!(png_size(&png(8)), Some([512, 256]));
        assert_eq!(png_size(&png(16)), None);
        assert_eq!(png_size(&png(8)[..24]), None);
        assert_eq!(png_size(b"\xff\xd8\xff\xe0 a JPEG image is not of this kind"), None);
    }
}
