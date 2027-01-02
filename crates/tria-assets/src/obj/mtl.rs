use super::{malformed, number, statement};
use crate::{
    AlphaMode, Asset, AssetError, Image, Limits, Material, Result, Texture, UvTransform, WrapMode,
    charge,
};
use std::collections::HashMap;

// A complete option prefix is intentionally bounded to the common -s/-o
// triplets. Return the original filename remainder, not rebuilt tokens.
fn word(args: &str) -> (&str, &str) {
    args.split_once(char::is_whitespace)
        .map_or((args, ""), |(token, rest)| (token, rest.trim_start()))
}

#[derive(Clone, Copy)]
enum MapSlot {
    Diffuse,
    Emissive,
    Normal,
    Opacity,
}

fn map_texture(mut args: &str, line: usize, slot: MapSlot) -> Result<Option<(&str, UvTransform)>> {
    if args.is_empty() {
        return Ok(None);
    }
    // Keep the same bounded grammar and its slot-specific diagnostics.
    let (duplicate, missing, invalid_offset) = match slot {
        MapSlot::Diffuse => (
            "duplicate map_Kd option",
            "missing map_Kd image name",
            "map_Kd UV offset out of range",
        ),
        MapSlot::Emissive => (
            "duplicate map_Ke option",
            "missing map_Ke image name",
            "map_Ke UV offset out of range",
        ),
        MapSlot::Normal => (
            "duplicate norm option",
            "missing norm image name",
            "norm UV offset out of range",
        ),
        MapSlot::Opacity => (
            "duplicate map_d option",
            "missing map_d image name",
            "map_d UV offset out of range",
        ),
    };
    let mut scale = None;
    let mut offset = None;
    while args.starts_with('-') {
        let (flag, rest) = word(args);
        let target = match flag {
            "-s" => &mut scale,
            "-o" => &mut offset,
            // Unsupported options retain the previous whole-map omission,
            // even after an otherwise recognized transform prefix.
            _ => return Ok(None),
        };
        if target.is_some() {
            return Err(malformed(line, duplicate));
        }
        args = rest;
        let mut values = [0.; 3];
        for (i, value) in values.iter_mut().enumerate() {
            let (token, rest) = word(args);
            if i == 0 {
                *value = number(Some(token), line)?;
            } else {
                if token.is_empty() {
                    return Err(malformed(line, missing));
                }
                match token.parse::<f32>() {
                    Ok(n) if n.is_finite() => *value = n,
                    Ok(_) => return Err(malformed(line, "expected finite number")),
                    // Historical shorter forms can have a path or another
                    // flag here. They are not in this complete-triplet profile.
                    Err(_) => return Ok(None),
                }
            }
            args = rest;
        }
        // The finite third component belongs to volume textures; this is a
        // two-dimensional image-map option.
        *target = Some([values[0], values[1]]);
    }
    if args.is_empty() {
        return Err(malformed(line, missing));
    }
    let scale = scale.unwrap_or([1.; 2]);
    let offset = offset.unwrap_or([0.; 2]);
    // OBJ vt was converted to top-left texture space. Conjugate the authored
    // bottom-left transform by v -> 1-v: v' = sv*v + 1-(sv+ov). Widen and
    // group the sum to avoid overflow and retain the unit term when huge
    // opposite signed values cancel.
    let y = (1.0_f64 - (f64::from(scale[1]) + f64::from(offset[1]))) as f32;
    if !y.is_finite() {
        return Err(malformed(line, invalid_offset));
    }
    Ok(Some((
        args,
        UvTransform {
            scale,
            offset: [offset[0], y],
            ..UvTransform::default()
        },
    )))
}

fn resolve_map<'a>(
    textures: &mut Vec<Texture>,
    images: &mut Vec<Image>,
    name: &str,
    limits: &mut Limits,
    resolve: &mut impl FnMut(&str) -> Option<&'a [u8]>,
) -> Result<usize> {
    charge(&mut limits.max_entries, 1, "texture count")?;
    let source = if let Some(data) = resolve(name) {
        charge(
            &mut limits.max_buffer_bytes,
            data.len(),
            "external image bytes",
        )?;
        Image::Encoded(data.to_vec())
    } else {
        Image::External(name.to_owned())
    };
    let slot = textures.len();
    textures.push(Texture {
        image: images.len(),
        wrap_s: WrapMode::Repeat,
        wrap_t: WrapMode::Repeat,
    });
    images.push(source);
    Ok(slot)
}

fn assign_map(material: &mut Material, slot: usize, transform: UvTransform, map: MapSlot) {
    match map {
        MapSlot::Diffuse => {
            material.base_color_texture = Some(slot);
            material.uv.base_color = transform;
        }
        MapSlot::Emissive => {
            material.emissive_texture = Some(slot);
            material.uv.emissive = transform;
        }
        MapSlot::Normal => {
            material.normal_texture = Some(slot);
            material.uv.normal = transform;
        }
        MapSlot::Opacity => {
            material.opacity_texture = Some(slot);
            material.uv.base_color = transform;
            material.alpha_mode = AlphaMode::Blend;
        }
    }
}

// Keep only one candidate (or the first syntax error) per charged material.
// Borrow the already charged library text and defer resolution: a diffuse map
// may be declared later, even in another library with the same material name.
#[derive(Default)]
struct PendingOpacity<'a> {
    paired: bool,
    map: Option<Result<(&'a str, UvTransform)>>,
}

#[derive(Default)]
pub(super) struct Library<'a> {
    names: HashMap<String, usize>,
    opacity: Vec<PendingOpacity<'a>>,
}

impl<'a> Library<'a> {
    pub fn id(&mut self, asset: &mut Asset, name: &str, limits: &mut Limits) -> Result<usize> {
        if let Some(&id) = self.names.get(name) {
            return Ok(id);
        }
        charge(&mut limits.max_entries, 1, "material count")?;
        let id = asset.materials.len();
        self.opacity
            .try_reserve(1)
            .map_err(|_| AssetError::Limit("material count"))?;
        self.opacity.push(PendingOpacity::default());
        asset.materials.push(Material {
            name: name.to_owned(),
            metallic: 0.,
            ..Material::default()
        });
        self.names.insert(name.to_owned(), id);
        Ok(id)
    }

    pub fn load(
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
                "map_d" => {
                    let pending = &mut self.opacity[id];
                    if !pending.paired && !matches!(&pending.map, Some(Err(_))) {
                        match map_texture(args, line, MapSlot::Opacity) {
                            Ok(Some(map)) => pending.map = Some(Ok(map)),
                            Ok(None) => (),
                            Err(error) => pending.map = Some(Err(error)),
                        }
                    }
                }
                "map_Kd" | "map_Ke" | "norm" => {
                    let map = match key {
                        "map_Ke" => MapSlot::Emissive,
                        "norm" => MapSlot::Normal,
                        _ => {
                            // Paired diffuse/dissolve maps are outside this
                            // profile: preserve previous whole-map omission.
                            self.opacity[id].paired = true;
                            self.opacity[id].map = None;
                            MapSlot::Diffuse
                        }
                    };
                    let Some((name, transform)) = map_texture(args, line, map)? else {
                        continue;
                    };
                    let slot = resolve_map(
                        &mut asset.textures,
                        &mut asset.images,
                        name,
                        limits,
                        resolve,
                    )?;
                    assign_map(material, slot, transform, map);
                }
                _ => (),
            }
        }
        Ok(())
    }

    pub fn finish(
        self,
        asset: &mut Asset,
        limits: &mut Limits,
        resolve: &mut impl FnMut(&str) -> Option<&'a [u8]>,
    ) -> Result<()> {
        for (id, pending) in self.opacity.into_iter().enumerate() {
            let Some(map) = pending.map else {
                continue;
            };
            let (name, transform) = map?;
            let slot = resolve_map(
                &mut asset.textures,
                &mut asset.images,
                name,
                limits,
                resolve,
            )?;
            // All d/Tr statements have been parsed, so even d 1 following a
            // valid standalone map cannot turn its coverage off.
            assign_map(&mut asset.materials[id], slot, transform, MapSlot::Opacity);
        }
        Ok(())
    }
}
