use super::{Reader, data_uri, raw};
use crate::{
    AlphaMode, Asset, AssetError, GltfPunctualLight, GltfTextureFilter, Image, Limits, Material,
    MaterialPbrExtensions, Result, Texture, WrapMode, charge,
};
use crate::{MaterialUv, UvTransform};
use std::borrow::Cow;

fn wrapping(code: Option<u32>) -> Result<WrapMode> {
    match code.unwrap_or(10497) {
        10497 => Ok(WrapMode::Repeat),
        33071 => Ok(WrapMode::ClampToEdge),
        33648 => Ok(WrapMode::MirroredRepeat),
        _ => Err(AssetError::Invalid("sampler wrapping mode")),
    }
}

pub(super) enum ImageSource<'a> {
    EmbeddedUri(&'a str),
    External(&'a str),
    BufferView(usize),
}

// Classify the source without resolving or decoding it. Dependency inspection
// and full import must agree on which image declarations name external bytes.
pub(super) fn image_source(image: &raw::Image) -> Result<ImageSource<'_>> {
    match (image.uri.as_deref(), image.buffer_view) {
        (Some(uri), None) if uri.starts_with("data:") => Ok(ImageSource::EmbeddedUri(uri)),
        (Some(uri), None) => Ok(ImageSource::External(uri)),
        (None, Some(index)) if image.mime_type.is_some() => Ok(ImageSource::BufferView(index)),
        _ => Err(AssetError::Invalid("image source or MIME type")),
    }
}

pub(super) fn load<'a>(
    doc: &raw::Document,
    reader: &Reader<'_>,
    asset: &mut Asset,
    limits: &mut Limits,
    resolve: &mut impl FnMut(&str) -> Option<Cow<'a, [u8]>>,
    mut texture_sampling: Option<(&mut Vec<GltfTextureFilter>, &mut Vec<bool>)>,
) -> Result<()> {
    for image in &doc.images {
        let source = match image_source(image)? {
            ImageSource::EmbeddedUri(uri) => {
                Image::Encoded(data_uri(uri, &mut limits.max_buffer_bytes)?)
            }
            ImageSource::External(uri) => {
                if let Some(bytes) = resolve(uri) {
                    charge(
                        &mut limits.max_buffer_bytes,
                        bytes.len(),
                        "external image bytes",
                    )?;
                    Image::Encoded(bytes.into_owned())
                } else {
                    Image::External(uri.to_owned())
                }
            }
            ImageSource::BufferView(index) => {
                let bytes = reader.image(index)?;
                charge(
                    &mut limits.max_buffer_bytes,
                    bytes.len(),
                    "embedded image bytes",
                )?;
                Image::Encoded(bytes.to_vec())
            }
        };
        asset.images.push(source);
    }
    let default_sampler = raw::Sampler::default();
    for texture in &doc.textures {
        let image = if let Some(ext) = texture.extensions.get("EXT_texture_webp") {
            ext.get("source")
                .and_then(|s| s.as_u64())
                .and_then(|i| usize::try_from(i).ok())
        } else if let Some(ext) = texture.extensions.get("EXT_texture_avif")
            && (texture.source.is_none()
                || doc
                    .extensions_required
                    .iter()
                    .any(|e| e == "EXT_texture_avif"))
        {
            ext.get("source")
                .and_then(|s| s.as_u64())
                .and_then(|i| usize::try_from(i).ok())
        } else if let Some(ext) = texture.extensions.get("KHR_texture_basisu")
            && (cfg!(feature = "ktx2") || texture.source.is_none())
        {
            ext.get("source")
                .and_then(|s| s.as_u64())
                .and_then(|i| usize::try_from(i).ok())
        } else {
            texture.source
        }
        .ok_or(AssetError::Invalid("texture source"))?;
        if image >= asset.images.len() {
            return Err(AssetError::Invalid("texture image index"));
        }
        let sampler = match texture.sampler {
            Some(id) => doc
                .samplers
                .get(id)
                .ok_or(AssetError::Invalid("sampler index"))?,
            None => &default_sampler,
        };
        // Only explicitly authored exact pairs select level-zero sampling.
        // The legacy wrapping-only route retains its previous warnings.
        let nearest = sampler.mag_filter == Some(9728) && sampler.min_filter == Some(9728);
        let linear_level_zero =
            sampler.mag_filter == Some(9729) && sampler.min_filter == Some(9729);
        if let Some((filters, level_zero)) = texture_sampling.as_mut() {
            filters.push(if nearest {
                GltfTextureFilter::Nearest
            } else {
                GltfTextureFilter::Linear
            });
            level_zero.push(linear_level_zero);
        }
        if !((nearest || linear_level_zero) && texture_sampling.is_some())
            && (sampler.mag_filter.is_some_and(|f| f != 9729)
                || sampler.min_filter.is_some_and(|f| f != 9987))
        {
            asset.warnings.push(format!(
                "texture {} has a non-default sampler filter; import retains only wrapping (rendering uses the default linear filter)",
                asset.textures.len()
            ));
        }
        asset.textures.push(Texture {
            image,
            wrap_s: wrapping(sampler.wrap_s)?,
            wrap_t: wrapping(sampler.wrap_t)?,
        });
    }

    asset.lights =
        GltfPunctualLight::parse_document_lights(doc.extensions.get("KHR_lights_punctual"))?;

    for raw in &doc.materials {
        let slot = |info: &Option<raw::TextureInfo>| -> Result<Option<usize>> {
            let Some(info) = info else {
                return Ok(None);
            };
            if info.index >= asset.textures.len() {
                return Err(AssetError::Invalid("material texture index"));
            }
            Ok(Some(info.index))
        };
        let pbr = &raw.pbr_metallic_roughness;
        let pbr_extensions =
            MaterialPbrExtensions::from_raw(&raw.extensions, asset.textures.len())?;
        let normal_scale = raw
            .normal_texture
            .as_ref()
            .and_then(|t| t.scale)
            .unwrap_or(1.0);
        let occlusion_strength = raw
            .occlusion_texture
            .as_ref()
            .and_then(|t| t.strength)
            .unwrap_or(1.0);
        // glTF normalTexture.scale is signed; only occlusion strength
        // has the unit-interval restriction.
        if !normal_scale.is_finite() || !(0.0..=1.0).contains(&occlusion_strength) {
            return Err(AssetError::Invalid("material texture scale out of range"));
        }
        let material = Material {
            name: raw.name.clone(),
            uv: MaterialUv {
                base_color: transform(&pbr.base_color_texture)?,
                metallic_roughness: transform(&pbr.metallic_roughness_texture)?,
                normal: transform(&raw.normal_texture)?,
                occlusion: transform(&raw.occlusion_texture)?,
                emissive: transform(&raw.emissive_texture)?,
            },
            base_color: pbr.base_color_factor.unwrap_or([1.; 4]),
            metallic: pbr.metallic_factor.unwrap_or(1.),
            roughness: pbr.roughness_factor.unwrap_or(1.),
            emissive: raw.emissive_factor.unwrap_or_default(),
            alpha_mode: match raw.alpha_mode.as_deref().unwrap_or("OPAQUE") {
                "OPAQUE" => AlphaMode::Opaque,
                "MASK" => AlphaMode::Mask,
                "BLEND" => AlphaMode::Blend,
                _ => return Err(AssetError::Invalid("alpha mode")),
            },
            alpha_cutoff: raw.alpha_cutoff.unwrap_or(0.5),
            double_sided: raw.double_sided,
            unlit: pbr_extensions.unlit,
            base_color_texture: slot(&pbr.base_color_texture)?,
            metallic_roughness_texture: slot(&pbr.metallic_roughness_texture)?,
            normal_texture: slot(&raw.normal_texture)?,
            occlusion_texture: slot(&raw.occlusion_texture)?,
            emissive_texture: slot(&raw.emissive_texture)?,
            normal_scale,
            occlusion_strength,
            pbr_extensions,
        };
        if material
            .base_color
            .into_iter()
            .chain(material.emissive)
            .chain([material.metallic, material.roughness])
            .any(|v| !(0.0..=1.0).contains(&v))
            || !material.alpha_cutoff.is_finite()
            || material.alpha_cutoff < 0.0
        {
            return Err(AssetError::Invalid("material factor out of range"));
        }
        let ext = &material.pbr_extensions;
        for (name, used) in [
            (
                "KHR_materials_specular",
                ext.specular_texture.or(ext.specular_color_texture),
            ),
            ("KHR_materials_anisotropy", ext.anisotropy_texture),
            ("KHR_materials_transmission", ext.transmission_texture),
            ("KHR_materials_volume", ext.thickness_texture),
        ] {
            if used.is_some() {
                asset.warnings.push(format!(
                    "material {} ({:?}): the textures of {name} are ignored, its factors are used",
                    asset.materials.len(),
                    material.name
                ));
            }
        }
        asset.materials.push(material);
    }
    Ok(())
}

fn transform(info: &Option<raw::TextureInfo>) -> Result<UvTransform> {
    let Some(info) = info else {
        return Ok(UvTransform::default());
    };
    let ext: raw::TextureTransform = info
        .extensions
        .get("KHR_texture_transform")
        .map(|data| serde_json::from_value(data.clone()))
        .transpose()
        .map_err(|_| AssetError::Invalid("texture transform"))?
        .unwrap_or_default();
    let uv = UvTransform {
        set: ext.tex_coord.unwrap_or(info.tex_coord),
        offset: ext.offset.unwrap_or([0.; 2]),
        rotation: ext.rotation.unwrap_or_default(),
        scale: ext.scale.unwrap_or([1.; 2]),
    };
    if uv
        .offset
        .into_iter()
        .chain(uv.scale)
        .chain([uv.rotation])
        .any(|v| !v.is_finite())
    {
        return Err(AssetError::Invalid("non-finite UV transform"));
    }
    Ok(uv)
}
