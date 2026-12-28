//! Materials as named fields, so that one table serves reading, writing and errors.
use std::sync::Arc;

use tria::render::{
    Blending, ColorSpace, FrameError, LineStyle, Material, PointStyle, ShaderHandle, ShadingModel,
    SizeUnit, Texture, TextureTransform,
};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, geometry::in_use, ids::Ids, textures::ImageSlot};

/// One field of a [`Material`] and how it looks as numbers.
enum Slot<'a> {
    /// One number each.
    Numbers(&'a mut [f32]),
    /// 0 or 1.
    Flag(&'a mut bool),
    /// NaN for none.
    Cutoff(&'a mut Option<f32>),
    /// Texture id, or -1 for none.
    Image(&'a mut Option<Arc<Texture>>, ColorSpace),
    /// 0 normal, 1 add, 2 multiply.
    Blending(&'a mut Blending),
    /// Offset, scale and rotation.
    Uv(&'a mut TextureTransform),
    /// Number of the model and its parameter, see [`model_numbers`].
    Model(&'a mut ShadingModel),
    /// Width, unit, dash, gap and offset, a NaN width for none.
    Line(&'a mut Option<LineStyle>),
    /// Width, height, unit, rotation and anchor, a NaN width for none.
    Point(&'a mut Option<PointStyle>),
}

impl Slot<'_> {
    fn len(&self) -> usize {
        match self {
            Self::Numbers(all) => all.len(),
            Self::Flag(_) | Self::Cutoff(_) | Self::Image(..) | Self::Blending(_) => 1,
            Self::Uv(_) | Self::Line(_) => 5,
            Self::Model(_) => 2,
            Self::Point(_) => 6,
        }
    }
}

/// The field with the name that JavaScript uses. Names every field of [`Material`], so a new
/// one cannot be forgotten here.
fn slot<'a>(material: &'a mut Material, name: &str) -> Option<Slot<'a>> {
    use std::slice::from_mut as one;
    let Material {
        base_color,
        metallic,
        roughness,
        emissive,
        unlit,
        texture,
        alpha_cutoff,
        blend,
        blending,
        normal_texture,
        normal_scale,
        metallic_roughness_texture,
        occlusion_texture,
        occlusion_strength,
        emissive_texture,
        emissive_strength,
        base_color_uv,
        normal_uv,
        metallic_roughness_uv,
        occlusion_uv,
        emissive_uv,
        clearcoat,
        clearcoat_roughness,
        sheen_color,
        sheen_roughness,
        iridescence,
        iridescence_ior,
        iridescence_thickness,
        ior,
        specular,
        specular_color,
        anisotropy,
        anisotropy_rotation,
        transmission,
        thickness,
        attenuation_color,
        attenuation_distance,
        matcap_texture,
        double_sided,
        shading_model,
        line,
        point,
    } = material;
    use ColorSpace::{Linear, Srgb};
    Some(match name {
        "baseColor" => Slot::Numbers(base_color),
        "metallic" => Slot::Numbers(one(metallic)),
        "roughness" => Slot::Numbers(one(roughness)),
        "emissive" => Slot::Numbers(emissive),
        "unlit" => Slot::Flag(unlit),
        "texture" => Slot::Image(texture, Srgb),
        "alphaCutoff" => Slot::Cutoff(alpha_cutoff),
        "blend" => Slot::Flag(blend),
        "blending" => Slot::Blending(blending),
        "normalTexture" => Slot::Image(normal_texture, Linear),
        "normalScale" => Slot::Numbers(one(normal_scale)),
        "metallicRoughnessTexture" => Slot::Image(metallic_roughness_texture, Linear),
        "occlusionTexture" => Slot::Image(occlusion_texture, Linear),
        "occlusionStrength" => Slot::Numbers(one(occlusion_strength)),
        "emissiveTexture" => Slot::Image(emissive_texture, Srgb),
        "emissiveStrength" => Slot::Numbers(one(emissive_strength)),
        "baseColorUv" => Slot::Uv(base_color_uv),
        "normalUv" => Slot::Uv(normal_uv),
        "metallicRoughnessUv" => Slot::Uv(metallic_roughness_uv),
        "occlusionUv" => Slot::Uv(occlusion_uv),
        "emissiveUv" => Slot::Uv(emissive_uv),
        "clearcoat" => Slot::Numbers(one(clearcoat)),
        "clearcoatRoughness" => Slot::Numbers(one(clearcoat_roughness)),
        "sheenColor" => Slot::Numbers(sheen_color),
        "sheenRoughness" => Slot::Numbers(one(sheen_roughness)),
        "iridescence" => Slot::Numbers(one(iridescence)),
        "iridescenceIor" => Slot::Numbers(one(iridescence_ior)),
        "iridescenceThickness" => Slot::Numbers(one(iridescence_thickness)),
        "ior" => Slot::Numbers(one(ior)),
        "specular" => Slot::Numbers(one(specular)),
        "specularColor" => Slot::Numbers(specular_color),
        "anisotropy" => Slot::Numbers(one(anisotropy)),
        "anisotropyRotation" => Slot::Numbers(one(anisotropy_rotation)),
        "transmission" => Slot::Numbers(one(transmission)),
        "thickness" => Slot::Numbers(one(thickness)),
        "attenuationColor" => Slot::Numbers(attenuation_color),
        "attenuationDistance" => Slot::Numbers(one(attenuation_distance)),
        "matcapTexture" => Slot::Image(matcap_texture, Srgb),
        "doubleSided" => Slot::Flag(double_sided),
        "shadingModel" => Slot::Model(shading_model),
        "line" => Slot::Line(line),
        "point" => Slot::Point(point),
        _ => return None,
    })
}

/// Every texture of a material.
pub(crate) fn images(material: &mut Material) -> [&mut ImageSlot; 6] {
    [
        &mut material.texture,
        &mut material.normal_texture,
        &mut material.metallic_roughness_texture,
        &mut material.occlusion_texture,
        &mut material.emissive_texture,
        &mut material.matcap_texture,
    ]
}

fn model_numbers(model: ShadingModel, shaders: &Ids<ShaderHandle>) -> [f64; 2] {
    match model {
        ShadingModel::Standard => [0.0, 0.0],
        ShadingModel::Physical => [1.0, 0.0],
        ShadingModel::Unlit => [2.0, 0.0],
        ShadingModel::Matcap => [3.0, 0.0],
        ShadingModel::Normal => [4.0, 0.0],
        ShadingModel::Depth => [5.0, 0.0],
        ShadingModel::Toon { steps } => [6.0, f64::from(steps)],
        ShadingModel::CustomShader(handle) => {
            let index = shaders.find(|shader| *shader == handle);
            [7.0, index.map_or(-1.0, f64::from)]
        }
    }
}

fn model_from([model, parameter]: [f64; 2], shaders: &Ids<ShaderHandle>) -> Result<ShadingModel> {
    Ok(match model as u32 {
        0 => ShadingModel::Standard,
        1 => ShadingModel::Physical,
        2 => ShadingModel::Unlit,
        3 => ShadingModel::Matcap,
        4 => ShadingModel::Normal,
        5 => ShadingModel::Depth,
        6 if (1.0..=255.0).contains(&parameter) && parameter.fract() == 0.0 => ShadingModel::Toon {
            steps: parameter as u8,
        },
        6 => {
            let message = format!("`toon` is {parameter}, expected a whole number from 1 to 255");
            return Err(Failure(message));
        }
        _ => {
            let shader = ((0.0..=f64::from(u32::MAX)).contains(&parameter)
                && parameter.fract() == 0.0)
                .then(|| shaders.get(parameter as u32).ok())
                .flatten()
                .ok_or_else(|| {
                    format!("`shader` is {parameter}, expected an id from compilePreset()")
                })?;
            ShadingModel::CustomShader(*shader)
        }
    })
}

fn unit_number(unit: SizeUnit) -> f32 {
    match unit {
        SizeUnit::Pixels => 0.0,
        SizeUnit::World => 1.0,
    }
}

fn unit_from(number: f32) -> SizeUnit {
    if number == 0.0 {
        SizeUnit::Pixels
    } else {
        SizeUnit::World
    }
}

/// A rejected field by the name that JavaScript uses.
pub(crate) fn rejected(error: FrameError) -> Failure {
    let (kind, issue) = match error {
        FrameError::InvalidMaterial(issue) => ("material", issue),
        FrameError::Lighting(issue) => ("light", issue),
        FrameError::InvalidEffect(issue) => ("effect", issue),
        other => return Failure(other.to_string()),
    };
    let mut field = String::new();
    for part in issue.field.split('_') {
        let mut letters = part.chars();
        match letters.next() {
            Some(first) if !field.is_empty() => {
                field.push(first.to_ascii_uppercase());
                field.push_str(letters.as_str());
            }
            _ => field.push_str(part),
        }
    }
    let (value, expected) = (issue.value, issue.expected);
    Failure(format!(
        "invalid {kind}: `{field}` is {value}, expected {expected}"
    ))
}

#[wasm_bindgen]
impl TriaEngine {
    /// Changes the named fields of a material, or of a new one without `id`. Returns its id.
    ///
    /// `names` is separated by commas and `values` holds the numbers of each field in turn.
    /// An error changes nothing.
    pub fn set_material(&mut self, id: Option<u32>, names: &str, values: &[f64]) -> Result<u32> {
        let mut material = match id {
            Some(id) => {
                let handle = *self.materials.get(id)?;
                Material::clone(self.stage.materials.get(handle).ok_or("missing material")?)
            }
            None => Material::default(),
        };
        let mut rest = values;
        for name in names.split(',').filter(|name| !name.is_empty()) {
            let slot = slot(&mut material, name)
                .ok_or_else(|| format!("unknown material option `{name}`"))?;
            let (numbers, tail) = rest
                .split_at_checked(slot.len())
                .ok_or_else(|| format!("`{name}` needs {} numbers", slot.len()))?;
            rest = tail;
            // For IOR the zero value is a distinct legacy mode. Validate
            // the JS f64 domain before a tiny nonzero value rounds to zero
            // or a value just below one rounds up to one.
            if name == "ior" && numbers[0] != 0.0 && numbers[0] < 1.0 {
                return Err(Failure(format!(
                    "invalid material: `ior` is {}, expected 0 or a finite number that is 1 or more",
                    numbers[0]
                )));
            }
            match slot {
                Slot::Numbers(all) => {
                    for (target, value) in all.iter_mut().zip(numbers) {
                        *target = *value as f32;
                    }
                }
                Slot::Flag(flag) => *flag = numbers[0] != 0.0,
                Slot::Blending(blending) => {
                    *blending = match numbers[0] {
                        0.0 => Blending::Normal,
                        1.0 => Blending::Add,
                        2.0 => Blending::Multiply,
                        other => {
                            let message = format!("`blending` is {other}, expected 0, 1 or 2");
                            return Err(Failure(message));
                        }
                    };
                }
                Slot::Cutoff(cutoff) => {
                    *cutoff = (!numbers[0].is_nan()).then_some(numbers[0] as f32);
                }
                Slot::Image(image, space) => {
                    *image = if numbers[0] < 0.0 {
                        None
                    } else {
                        let id = numbers[0] as u32;
                        let texture = self.textures.get(id)?;
                        if space == ColorSpace::Linear && texture.color_space() != space {
                            return Err(Failure(format!(
                                "`{name}` holds numbers, not colors, but texture {id} was \
                                 created as a color image. Create it with colorSpace: \"linear\""
                            )));
                        }
                        Some(texture.clone())
                    };
                }
                Slot::Uv(uv) => {
                    let v: [f32; 5] = std::array::from_fn(|i| numbers[i] as f32);
                    *uv = TextureTransform {
                        offset: [v[0], v[1]],
                        scale: [v[2], v[3]],
                        rotation: v[4],
                    };
                }
                Slot::Model(model) => {
                    *model = model_from([numbers[0], numbers[1]], &self.shaders)?;
                }
                Slot::Line(line) => {
                    let v: [f32; 5] = std::array::from_fn(|i| numbers[i] as f32);
                    *line = (!v[0].is_nan()).then_some(LineStyle {
                        width: v[0],
                        units: unit_from(v[1]),
                        dash: v[2],
                        gap: v[3],
                        dash_offset: v[4],
                    });
                }
                Slot::Point(point) => {
                    let v: [f32; 6] = std::array::from_fn(|i| numbers[i] as f32);
                    *point = (!v[0].is_nan()).then_some(PointStyle {
                        size: [v[0], v[1]],
                        units: unit_from(v[2]),
                        rotation: v[3],
                        anchor: [v[4], v[5]],
                    });
                }
            }
        }
        material.validate().map_err(rejected)?;
        Ok(match id {
            Some(id) => {
                let handle = *self.materials.get(id)?;
                self.stage.materials.replace(handle, material);
                id
            }
            None => {
                let handle = self.stage.materials.insert(material);
                self.materials.insert(handle)
            }
        })
    }

    /// Adds an independent editable material ID with the same current values.
    /// Referenced texture views and the custom shader handle remain shared.
    /// The source and existing node bindings are unchanged.
    pub fn clone_material(&mut self, id: u32) -> Result<u32> {
        let handle = *self.materials.get(id)?;
        let material = Arc::clone(self.stage.materials.get(handle).ok_or("missing material")?);
        let handle = self.stage.materials.share(material);
        Ok(self.materials.insert(handle))
    }

    /// Numbers of the named fields of a material, in the form that `set_material` takes.
    pub fn material_values(&self, id: u32, names: &str) -> Result<Vec<f64>> {
        let handle = *self.materials.get(id)?;
        let mut material =
            Material::clone(self.stage.materials.get(handle).ok_or("missing material")?);
        let mut values = Vec::new();
        for name in names.split(',') {
            match slot(&mut material, name)
                .ok_or_else(|| format!("unknown material option `{name}`"))?
            {
                Slot::Numbers(all) => values.extend(all.iter().map(|v| f64::from(*v))),
                Slot::Flag(flag) => values.push(f64::from(u8::from(*flag))),
                Slot::Blending(blending) => values.push(match blending {
                    Blending::Normal => 0.0,
                    Blending::Add => 1.0,
                    Blending::Multiply => 2.0,
                }),
                Slot::Cutoff(cutoff) => values.push(cutoff.map_or(f64::NAN, f64::from)),
                Slot::Image(image, _) => {
                    let id = image
                        .as_ref()
                        .and_then(|image| self.textures.find(|known| Arc::ptr_eq(known, image)));
                    values.push(id.map_or(-1.0, f64::from));
                }
                Slot::Uv(uv) => values.extend(
                    [
                        uv.offset[0],
                        uv.offset[1],
                        uv.scale[0],
                        uv.scale[1],
                        uv.rotation,
                    ]
                    .map(f64::from),
                ),
                Slot::Model(model) => values.extend(model_numbers(*model, &self.shaders)),
                Slot::Line(line) => {
                    let numbers = line.map_or([f32::NAN; 5], |l| {
                        [l.width, unit_number(l.units), l.dash, l.gap, l.dash_offset]
                    });
                    values.extend(numbers.map(f64::from));
                }
                Slot::Point(point) => {
                    let numbers = point.map_or([f32::NAN; 6], |p| {
                        let ([width, height], [u, v]) = (p.size, p.anchor);
                        [width, height, unit_number(p.units), p.rotation, u, v]
                    });
                    values.extend(numbers.map(f64::from));
                }
            }
        }
        Ok(values)
    }

    /// Frees a material. It must not be in use.
    pub fn remove_material(&mut self, id: u32) -> Result<()> {
        let handle = *self.materials.get(id)?;
        let users = self.nodes_where(|binding| binding.material == handle);
        if users > 0 {
            return Err(in_use("material", id, users, "node"));
        }
        self.free_material(id);
        Ok(())
    }

    pub(crate) fn free_material(&mut self, id: u32) {
        if let Some(handle) = self.materials.remove(id) {
            self.stage.materials.remove(handle);
        }
    }
}

#[cfg(test)]
mod r63_clone_tests;
