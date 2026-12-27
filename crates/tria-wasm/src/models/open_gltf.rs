//! A glTF file that is read and checked but not in the scene yet, so that the browser can decode
//! its PNG images beside the main thread. That gives the pixels that this crate would decode.
use std::collections::{BTreeMap, BTreeSet};

use tria::Imported;
use tria::assets::{
    Asset, AssetError, GltfCopies, GltfOptions, Image, Limits, ParsedGltf, RgbaImage,
    load_gltf_with_options,
};
use wasm_bindgen::prelude::*;

use super::Files;
use crate::{Result, TriaEngine};

/// Below this many pixels an image is decoded faster than handed around.
const WORTH_HANDING: u64 = 256 * 256;
/// The images that the browser decodes take at most this many bytes together. The engine decodes
/// the others one after the other when a material needs them.
const MOST_BYTES: u64 = 256 << 20;

/// Chunks beside the picture that neither side needs for its numbers. An image with another one is
/// left to the engine: animations have a second first picture, and a camera may have turned it.
const HARMLESS: [&[u8; 4]; 16] = [
    b"tRNS", b"sRGB", b"gAMA", b"cHRM", b"iCCP", b"cICP", b"mDCV", b"cLLI", b"sBIT", b"bKGD",
    b"hIST", b"sPLT", b"pHYs", b"tIME", b"tEXt", b"zTXt",
];

/// Width and height of a PNG image that browsers and this crate read alike. Deeper ones than eight
/// bits a channel are rounded, and not by everyone in the same way, and so are the numbers behind
/// the end of a palette.
fn png_size(bytes: &[u8]) -> Option<[u32; 2]> {
    let number = |at: usize| Some(u32::from_be_bytes(*bytes.get(at..)?.first_chunk()?));
    if !bytes.starts_with(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR") {
        return None;
    }
    let &[depth, color, compression, filter, interlace] = bytes.get(24..)?.first_chunk()?;
    if depth != 8 || compression != 0 || filter != 0 || interlace > 1 {
        return None;
    }
    let mut at = 33_usize;
    let (mut whole_palette, mut picture) = (false, false);
    loop {
        let length = number(at)? as usize;
        let kind: &[u8; 4] = bytes.get(at + 4..)?.first_chunk()?;
        let end = at.checked_add(length)?.checked_add(12)?;
        if end > bytes.len() {
            return None;
        }
        match kind {
            b"IEND" => break,
            b"IDAT" => picture = true,
            b"PLTE" => whole_palette = length == 3 * 256,
            b"iTXt" => {}
            other if HARMLESS.contains(&other) => {}
            _ => return None,
        }
        at = end;
    }
    let sound = picture && matches!(color, 0 | 2 | 4 | 6) || color == 3 && whole_palette && picture;
    sound.then_some([number(16)?, number(20)?])
}

/// A glTF file between reading and adding it to the scene.
#[wasm_bindgen]
pub struct OpenGltf {
    parsed: ParsedGltf,
    /// Width and height of the images that the browser may decode.
    admitted: BTreeMap<usize, [u32; 2]>,
    decoded: BTreeMap<usize, RgbaImage>,
}

/// The images that are worth decoding elsewhere, of those that a material in use has.
fn admit(asset: &Asset) -> BTreeMap<usize, [u32; 2]> {
    let limits = Limits::default();
    let meshes: BTreeSet<_> = asset.nodes.iter().filter_map(|node| node.mesh).collect();
    let meshes = meshes.into_iter().filter_map(|i| asset.meshes.get(i));
    let primitives = meshes.flat_map(|mesh| &mesh.primitives);
    let materials: BTreeSet<_> = primitives.filter_map(|p| p.material).collect();
    let materials = materials.into_iter().filter_map(|i| asset.materials.get(i));
    let textures = materials.flat_map(|m| {
        [
            m.base_color_texture,
            m.normal_texture,
            m.metallic_roughness_texture,
            m.occlusion_texture,
            m.emissive_texture,
        ]
    });
    let textures = textures.flatten().filter_map(|i| asset.textures.get(i));
    let images: BTreeSet<_> = textures.map(|texture| texture.image).collect();
    let (mut admitted, mut left) = (BTreeMap::new(), MOST_BYTES);
    for index in images {
        let Some(Image::Encoded(bytes)) = asset.images.get(index) else {
            continue;
        };
        let Some([width, height]) = png_size(bytes) else {
            continue;
        };
        let pixels = u64::from(width) * u64::from(height);
        let fits = width.max(height) <= limits.max_image_dimension
            && (WORTH_HANDING..=limits.max_image_pixels as u64).contains(&pixels);
        // The product is within a few times `max_image_pixels` once that holds.
        if fits && 4 * pixels <= left {
            left -= 4 * pixels;
            admitted.insert(index, [width, height]);
        }
    }
    admitted
}

#[wasm_bindgen]
impl OpenGltf {
    /// The PNG images that are worth decoding elsewhere, three numbers each: index, width and
    /// height. A material uses them, and together they stay below 256 MiB.
    pub fn png_images(&self) -> Vec<u32> {
        let each = |(index, size): (&usize, &[u32; 2])| [*index as u32, size[0], size[1]];
        self.admitted.iter().flat_map(each).collect()
    }

    /// The encoded bytes of an image.
    pub fn image_bytes(&self, index: u32) -> Result<Vec<u8>> {
        match self.parsed.asset().images.get(index as usize) {
            Some(Image::Encoded(bytes)) => Ok(bytes.clone()),
            _ => Err(AssetError::Invalid("image index").into()),
        }
    }

    /// Takes the straight pixels of an image, RGBA or `bgra`, once for each of
    /// [`Self::png_images`]. Does not if they are not as large as the file says, and the engine
    /// then decodes the image itself.
    pub fn set_pixels(
        &mut self,
        index: u32,
        width: u32,
        height: u32,
        mut pixels: Vec<u8>,
        bgra: bool,
    ) -> bool {
        let index = index as usize;
        let fits = self.admitted.get(&index) == Some(&[width, height])
            && pixels.len() as u64 == 4 * u64::from(width) * u64::from(height)
            && !self.decoded.contains_key(&index);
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
            self.decoded.insert(index, image);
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
            admitted: admit(parsed.asset()),
            parsed,
            decoded: BTreeMap::new(),
        })
    }

    /// Adds an opened file to the scene and returns the id of the model. Images without pixels
    /// are decoded here. The file comes last: a name that is none leaves it with the page.
    pub fn load_open_gltf(&mut self, name: &str, lights: bool, file: OpenGltf) -> Result<u32> {
        let OpenGltf {
            parsed, decoded, ..
        } = file;
        let imported = Imported::from_parsed_gltf_with_images(&parsed, decoded)?;
        self.add_imported_asset(parsed.asset(), &imported, name, lights)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn png(depth: u8, color: u8, chunks: &[(&[u8; 4], usize)]) -> Vec<u8> {
        let mut bytes = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\x02\0\0\0\x01\0".to_vec();
        bytes.extend([depth, color, 0, 0, 0, 0, 0, 0, 0]);
        for (kind, length) in chunks {
            bytes.extend((*length as u32).to_be_bytes());
            bytes.extend(*kind);
            bytes.resize(bytes.len() + length + 4, 0);
        }
        bytes
    }

    #[test]
    fn only_png_that_everyone_reads_alike_is_handed_out() {
        let (data, end) = ((b"IDAT", 9), (b"IEND", 0));
        let plain = png(8, 6, &[(b"gAMA", 4), data, data, end]);
        assert_eq!(png_size(&plain), Some([512, 256]));
        assert_eq!(
            png_size(&png(8, 3, &[(b"PLTE", 768), data, end])),
            Some([512, 256])
        );
        for other in [
            png(16, 6, &[data, end]),
            png(8, 5, &[data, end]),
            png(8, 6, &[end]),
            png(8, 6, &[data]),
            png(8, 6, &[(b"acTL", 8), data, end]),
            png(8, 6, &[(b"eXIf", 8), data, end]),
            png(8, 6, &[(b"ABCD", 8), data, end]),
            // An index behind the end of the palette is black for one and an error for another.
            png(8, 3, &[(b"PLTE", 765), data, end]),
            png(8, 3, &[data, end]),
            b"\xff\xd8\xff\xe0 a JPEG image is not of this kind".to_vec(),
        ] {
            assert_eq!(png_size(&other), None);
        }
        for length in 0..plain.len() {
            assert_eq!(png_size(&plain[..length.min(plain.len() - 12)]), None);
        }
        let mut endless = png(8, 6, &[data, end]);
        endless[33..37].fill(0xff);
        assert_eq!(png_size(&endless), None);
    }

    #[test]
    fn the_images_of_one_file_have_a_budget_and_only_those_in_use_count() {
        // 4096 x 4096 each, 64 MiB of pixels.
        let mut image = png(8, 6, &[(b"IDAT", 9), (b"IEND", 0)]);
        image[16..24].copy_from_slice(&[0, 0, 16, 0, 0, 0, 16, 0]);
        let each = |what: &dyn Fn(usize) -> String| (0..9).map(what).collect::<Vec<_>>().join(",");
        let textures = each(&|i| format!("{{\"source\":{i}}}"));
        let materials = each(&|i| format!("{{\"normalTexture\":{{\"index\":{i}}}}}"));
        let parts = each(&|i| format!("{{\"attributes\":{{\"POSITION\":0}},\"material\":{i}}}"));
        // The first mesh has the first material and no node.
        let (first, others) = parts.split_once("},{\"attributes").unwrap();
        let triangle = "AAAAAAAAAAAAAAAAAACAPwAAAAAAAAAAAAAAAAAAgD8AAAAA";
        let json = format!(
            r#"{{"asset":{{"version":"2.0"}},"scenes":[{{"nodes":[0]}}],"nodes":[{{"mesh":1}}],
            "buffers":[{{"byteLength":36,"uri":"data:application/octet-stream;base64,{triangle}"}}],
            "bufferViews":[{{"buffer":0,"byteLength":36}}],
            "accessors":[{{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}}],
            "images":[{images}],"textures":[{textures}],"materials":[{materials}],
            "meshes":[{{"primitives":[{first}}}]}},{{"primitives":[{{"attributes{others}]}}]}}"#,
            images = each(&|_| r#"{"uri":"one.png"}"#.to_owned()),
        );
        let resolve = |_: &str| Some(image.clone().into());
        let parsed =
            load_gltf_with_options(json.as_bytes(), &GltfOptions::default(), resolve).unwrap();
        let mut asset = parsed.asset().clone();
        assert_eq!(admit(&asset).into_keys().collect::<Vec<_>>(), [1, 2, 3, 4]);
        asset.nodes[0].mesh = None;
        assert!(admit(&asset).is_empty(), "nothing is shown");
    }
}
