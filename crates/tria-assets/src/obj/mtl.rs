use super::{malformed, number, statement};
use crate::{
    AlphaMode, Asset, AssetError, Image, Limits, Material, Result, Texture, WrapMode, charge,
};
use std::collections::HashMap;

#[derive(Default)]
pub(super) struct Library {
    names: HashMap<String, usize>,
}

impl Library {
    pub fn id(&mut self, asset: &mut Asset, name: &str, limits: &mut Limits) -> Result<usize> {
        if let Some(&id) = self.names.get(name) {
            return Ok(id);
        }
        charge(&mut limits.max_entries, 1, "material count")?;
        let id = asset.materials.len();
        asset.materials.push(Material {
            name: name.to_owned(),
            metallic: 0.,
            ..Material::default()
        });
        self.names.insert(name.to_owned(), id);
        Ok(id)
    }

    pub fn load<'a>(
        &mut self,
        asset: &mut Asset,
        uri: &str,
        limits: &mut Limits,
        resolve: &mut impl FnMut(&str) -> Option<&'a [u8]>,
    ) -> Result<()> {
        let Some(bytes) = resolve(uri) else {
            charge(&mut limits.max_entries, 1, "material library count")?;
            asset
                .warnings
                .push(format!("unresolved material library: {uri}"));
            return Ok(());
        };
        charge(
            &mut limits.max_buffer_bytes,
            bytes.len(),
            "material library bytes",
        )?;
        let text = std::str::from_utf8(bytes).map_err(|_| AssetError::Invalid("MTL UTF-8"))?;
        let mut current = None;
        for (index, raw) in text.lines().enumerate() {
            let line = index + 1;
            let (key, args) = statement(raw);
            if key == "newmtl" {
                if args.is_empty() {
                    return Err(malformed(line, "missing material name"));
                }
                current = Some(self.id(asset, args, limits)?);
                continue;
            }
            let Some(id) = current else {
                continue;
            };
            let material = &mut asset.materials[id];
            match key {
                "Kd" | "Ke" => {
                    let mut fields = args.split_whitespace();
                    let mut values = [0.; 3];
                    for value in &mut values {
                        *value = number(fields.next(), line)?;
                    }
                    if key == "Kd" {
                        material.base_color[..3].copy_from_slice(&values);
                    } else {
                        material.emissive = values;
                    }
                }
                "d" | "Tr" => {
                    let opacity = number(args.split_whitespace().next_back(), line)?.clamp(0., 1.);
                    let alpha = if key == "Tr" { 1. - opacity } else { opacity };
                    material.base_color[3] = alpha;
                    material.alpha_mode = if alpha < 1. {
                        AlphaMode::Blend
                    } else {
                        AlphaMode::Opaque
                    };
                }
                "Pm" => material.metallic = number(Some(args), line)?.clamp(0., 1.),
                "Pr" => material.roughness = number(Some(args), line)?.clamp(0., 1.),
                "map_Kd" if !args.starts_with('-') && !args.is_empty() => {
                    charge(&mut limits.max_entries, 1, "texture count")?;
                    let source = if let Some(data) = resolve(args) {
                        charge(
                            &mut limits.max_buffer_bytes,
                            data.len(),
                            "external image bytes",
                        )?;
                        Image::Encoded(data.to_vec())
                    } else {
                        Image::External(args.to_owned())
                    };
                    material.base_color_texture = Some(asset.textures.len());
                    asset.textures.push(Texture {
                        image: asset.images.len(),
                        wrap_s: WrapMode::Repeat,
                        wrap_t: WrapMode::Repeat,
                    });
                    asset.images.push(source);
                }
                _ => (),
            }
        }
        Ok(())
    }
}
