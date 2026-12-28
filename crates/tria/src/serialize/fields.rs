//! How each type of scene field is written to and read from JSON.
//!
//! The `record!` lists at the end hold the fields of every object in a scene file. To add a
//! field, add its name there, a row to `FIELDS` and a value to `sample.json` for the schema.
//! A field that older files do not have goes into `when_set` with its default.
use std::{collections::HashMap, fmt::Write as _};

use tria_math::{Quat, Vec3};
use tria_render::{
    Blending, CsmSettings, DirectionalLight, EnvironmentLighting, Fog, HemisphereLight,
    LightShadow, LineStyle, PointLight, PointStyle, PostProcessConfig, RectAreaLight, SizeUnit,
    SpotLight, ToneMapMode,
};

use super::{
    DEFAULT_TOON_STEPS, SerializeError, SerializedCamera, SerializedMatcap, SerializedMaterial,
    SerializedNode, SerializedShading, SerializedSky, SerializedSun, SerializedTexture,
};
use crate::json::{JsonValue, write_json_str};

/// A value with one JSON form. `key` names it in errors.
pub(super) trait Field: Sized {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError>;
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError>;
}

/// Appends `"key":value` to the object that `out` ends in.
pub(super) fn write_member(
    out: &mut String,
    key: &'static str,
    value: &impl Field,
) -> Result<(), SerializeError> {
    write_key(out, key);
    value.write(out, key)
}

/// Leaves out a value that equals its default.
fn write_when_set<T: Field + PartialEq>(
    out: &mut String,
    key: &'static str,
    value: &T,
    default: &T,
) -> Result<(), SerializeError> {
    if value == default {
        return Ok(());
    }
    write_member(out, key, value)
}

/// Appends `"key":`, with a comma unless the object has just been opened.
pub(super) fn write_key(out: &mut String, key: &str) {
    if !out.ends_with('{') {
        out.push(',');
    }
    write_json_str(out, key);
    out.push(':');
}

/// Reads one field of an object that `schema::complete` has filled.
pub(super) fn member<T: Field>(
    map: &HashMap<String, JsonValue>,
    key: &str,
) -> Result<T, SerializeError> {
    T::read(map.get(key).unwrap_or(&JsonValue::Null), key)
}

fn expected(what: &str, key: &str) -> SerializeError {
    SerializeError::Schema(format!("expected {what} `{key}`"))
}

/// Writes comma-separated numbers in brackets. The shortest text that reads back equal.
pub(super) fn write_numbers<'a>(
    out: &mut String,
    key: &'static str,
    values: impl IntoIterator<Item = &'a f32>,
) -> Result<(), SerializeError> {
    out.push('[');
    for (i, value) in values.into_iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        value.write(out, key)?;
    }
    out.push(']');
    Ok(())
}

impl Field for f32 {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        if !self.is_finite() {
            return Err(SerializeError::NonFiniteValue(key));
        }
        let clean = if *self == 0.0 { 0.0 } else { *self };
        let _ = write!(out, "{clean}");
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::Number(n) if (*n as f32).is_finite() => Ok(*n as f32),
            _ => Err(expected("number", key)),
        }
    }
}

impl Field for bool {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        out.push_str(if *self { "true" } else { "false" });
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::Bool(b) => Ok(*b),
            _ => Err(expected("bool", key)),
        }
    }
}

impl Field for u32 {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        let _ = write!(out, "{self}");
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::Number(n) if (0.0..=f64::from(Self::MAX)).contains(n) => Ok(*n as Self),
            _ => Err(expected("u32", key)),
        }
    }
}

impl Field for usize {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        let _ = write!(out, "{self}");
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::Number(n) if *n >= 0.0 => Ok(*n as Self),
            _ => Err(expected("usize", key)),
        }
    }
}

impl Field for String {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        write_json_str(out, self);
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::String(s) => Ok(s.clone()),
            _ => Err(expected("string", key)),
        }
    }
}

impl<const N: usize> Field for [f32; N] {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        write_numbers(out, key, self)
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let all = match value {
            JsonValue::Numbers(all) if all.len() == N => all,
            _ => return Err(expected(&format!("array of {N} floats"), key)),
        };
        let out: Self = std::array::from_fn(|i| all[i] as f32);
        if out.iter().all(|v| v.is_finite()) {
            Ok(out)
        } else {
            Err(expected("finite floats inside", key))
        }
    }
}

/// Spherical harmonics, band after band in one list of numbers.
impl Field for [[f32; 3]; 9] {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        write_numbers(out, key, self.as_flattened())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let flat = <[f32; 27]>::read(value, key)?;
        Ok(std::array::from_fn(|i| {
            std::array::from_fn(|k| flat[i * 3 + k])
        }))
    }
}

impl Field for Vec3 {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        self.to_array().write(out, key)
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        <[f32; 3]>::read(value, key).map(super::vec3)
    }
}

impl Field for Quat {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        [self.x, self.y, self.z, self.w].write(out, key)
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let [x, y, z, w] = <[f32; 4]>::read(value, key)?;
        Ok(Self::new(w, x, y, z))
    }
}

impl<T: Field> Field for Option<T> {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        match self {
            None => {
                out.push_str("null");
                Ok(())
            }
            Some(value) => value.write(out, key),
        }
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::Null => Ok(None),
            value => T::read(value, key).map(Some),
        }
    }
}

impl<T: Field> Field for Vec<T> {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        out.push('[');
        for (i, item) in self.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            item.write(out, key)?;
        }
        out.push(']');
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match value {
            JsonValue::Array(items) => items.iter().map(|item| T::read(item, key)).collect(),
            _ => Err(expected("array", key)),
        }
    }
}

impl Field for ToneMapMode {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        write_json_str(
            out,
            match self {
                Self::Aces => "aces",
                Self::AgX => "agx",
                Self::Reinhard => "reinhard",
                Self::Linear => "linear",
                Self::Cineon => "cineon",
                Self::Neutral => "neutral",
            },
        );
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match String::read(value, key)?.as_str() {
            "aces" => Ok(Self::Aces),
            "agx" => Ok(Self::AgX),
            "reinhard" => Ok(Self::Reinhard),
            "linear" => Ok(Self::Linear),
            "cineon" => Ok(Self::Cineon),
            "neutral" => Ok(Self::Neutral),
            other => Err(SerializeError::Schema(format!(
                "unknown {key} mode `{other}`"
            ))),
        }
    }
}

impl Field for SizeUnit {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        let name = match self {
            Self::Pixels => "pixels",
            Self::World => "world",
        };
        write_json_str(out, name);
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        match String::read(value, key)?.as_str() {
            "pixels" => Ok(Self::Pixels),
            "world" => Ok(Self::World),
            _ => Err(expected("pixels or world in", key)),
        }
    }
}

const BLENDINGS: [(&str, Blending); 3] = [
    ("normal", Blending::Normal),
    ("add", Blending::Add),
    ("multiply", Blending::Multiply),
];

impl Field for Blending {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        let name = BLENDINGS.iter().find(|(_, blending)| blending == self);
        write_json_str(out, name.map_or("", |(name, _)| name));
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let name = String::read(value, key)?;
        let found = BLENDINGS.iter().find(|(known, _)| *known == name);
        found
            .map(|(_, blending)| *blending)
            .ok_or_else(|| expected("normal, add or multiply in", key))
    }
}

impl Field for SerializedShading {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        let name = Self::ALL.iter().find(|(_, model)| model == self);
        write_json_str(out, name.map_or("", |(name, _)| name));
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let name = String::read(value, key)?;
        let found = Self::ALL.iter().find(|(known, _)| *known == name);
        found.map(|(_, model)| *model).ok_or_else(|| {
            SerializeError::Schema(format!("`{key}` is `{name}`, which is no shading model"))
        })
    }
}

/// A light with its `cast_shadow` object. The document keeps shadows in a list of their own, as
/// `LightingRig` does.
struct Lamp<L>(L, Option<LightShadow>);

impl<L: Field> Field for Lamp<L> {
    fn write(&self, out: &mut String, key: &'static str) -> Result<(), SerializeError> {
        self.0.write(out, key)?;
        if let Some(shadow) = &self.1 {
            out.pop();
            write_key(out, "cast_shadow");
            out.push('{');
            write_member(out, "near", &shadow.near)?;
            write_member(out, "bias", &shadow.bias)?;
            out.push_str("}}");
        }
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let shadow = match value.as_object(key)?.get("cast_shadow") {
            None | Some(JsonValue::Null) => None,
            Some(shadow) => {
                let map = shadow.as_object("cast_shadow")?;
                Some(LightShadow {
                    light: 0,
                    near: member(map, "near")?,
                    bias: member(map, "bias")?,
                })
            }
        };
        Ok(Self(L::read(value, key)?, shadow))
    }
}

/// Writes lights, each with the shadow that names it.
pub(super) fn write_lamps<L: Field + Copy>(
    out: &mut String,
    key: &'static str,
    lights: &[L],
    shadows: &[LightShadow],
) -> Result<(), SerializeError> {
    let shadow = |i| shadows.iter().copied().find(|s| s.light == i);
    let lamps = lights.iter().enumerate().map(|(i, l)| Lamp(*l, shadow(i)));
    write_member(out, key, &lamps.collect::<Vec<_>>())
}

/// Reads what [`write_lamps`] writes.
pub(super) fn read_lamps<L: Field>(
    map: &HashMap<String, JsonValue>,
    key: &str,
) -> Result<(Vec<L>, Vec<LightShadow>), SerializeError> {
    let lamps: Vec<Lamp<L>> = member(map, key)?;
    let mut shadows = Vec::new();
    let split = |(light, Lamp(lamp, shadow)): (usize, Lamp<L>)| {
        shadows.extend(shadow.map(|s| LightShadow { light, ..s }));
        lamp
    };
    Ok((lamps.into_iter().enumerate().map(split).collect(), shadows))
}

/// The quaternion is called `rotation`, as in a node.
impl Field for RectAreaLight {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        out.push('{');
        write_member(out, "position", &self.position)?;
        write_member(out, "rotation", &self.orientation)?;
        write_member(out, "width", &self.width)?;
        write_member(out, "height", &self.height)?;
        write_member(out, "color", &self.color)?;
        write_member(out, "intensity", &self.intensity)?;
        out.push('}');
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let map = value.as_object(key)?;
        Ok(Self {
            position: member(map, "position")?,
            orientation: member(map, "rotation")?,
            width: member(map, "width")?,
            height: member(map, "height")?,
            color: member(map, "color")?,
            intensity: member(map, "intensity")?,
        })
    }
}

impl Field for Fog {
    fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
        out.push('{');
        write_key(out, "mode");
        match self {
            Self::None => out.push_str("\"none\""),
            Self::Linear { color, near, far } => {
                out.push_str("\"linear\"");
                write_member(out, "color", color)?;
                write_member(out, "near", near)?;
                write_member(out, "far", far)?;
            }
            Self::Exp { color, density } | Self::Exp2 { color, density } => {
                let squared = matches!(self, Self::Exp2 { .. });
                out.push_str(if squared { "\"exp2\"" } else { "\"exp\"" });
                write_member(out, "color", color)?;
                write_member(out, "density", density)?;
            }
        }
        out.push('}');
        Ok(())
    }
    fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
        let map = value.as_object(key)?;
        let color = member(map, "color")?;
        match member::<String>(map, "mode")?.as_str() {
            "none" => Ok(Self::None),
            "linear" => Ok(Self::Linear {
                color,
                near: member(map, "near")?,
                far: member(map, "far")?,
            }),
            "exp" => Ok(Self::Exp {
                color,
                density: member(map, "density")?,
            }),
            "exp2" => Ok(Self::Exp2 {
                color,
                density: member(map, "density")?,
            }),
            other => Err(SerializeError::Schema(format!(
                "unknown fog mode `{other}`"
            ))),
        }
    }
}

/// Lists the fields of a struct in the order of the file. Those after `when_set` are written
/// only when they differ from the given default, so that files without them keep their bytes.
macro_rules! record {
    (
        $type:ty { $($field:ident),* $(,)? }
        $(when_set { $($rare:ident = $default:expr),* $(,)? })?
    ) => {
        impl Field for $type {
            fn write(&self, out: &mut String, _: &'static str) -> Result<(), SerializeError> {
                out.push('{');
                $(write_member(out, stringify!($field), &self.$field)?;)*
                $($(write_when_set(out, stringify!($rare), &self.$rare, &$default)?;)*)?
                out.push('}');
                Ok(())
            }
            fn read(value: &JsonValue, key: &str) -> Result<Self, SerializeError> {
                let map = value.as_object(key)?;
                Ok(Self {
                    $($field: member(map, stringify!($field))?,)*
                    $($($rare: member(map, stringify!($rare))?,)*)?
                })
            }
        }
    };
}

record!(SerializedCamera {
    eye,
    target,
    up,
    fov_y,
    aspect,
    near,
    far,
});
record!(SerializedSun { direction, color });
record!(DirectionalLight {
    direction,
    color,
    intensity
});
record!(PointLight {
    position,
    color,
    intensity,
    range,
});
record!(SpotLight {
    position,
    direction,
    color,
    intensity,
    range,
    inner_angle,
    outer_angle,
});
record!(HemisphereLight {
    sky_color,
    ground_color,
    intensity,
});
record!(EnvironmentLighting {
    sh_coefficients,
    intensity
});
record!(SerializedSky {
    zenith,
    horizon,
    ground,
    intensity,
    sh9,
});
record!(PostProcessConfig {
    bloom_enabled,
    bloom_threshold,
    bloom_intensity,
    ssao_enabled,
    ssao_radius,
    ssao_bias,
    ssao_intensity,
    exposure,
    vignette,
    chromatic_aberration,
    tone_map,
    fxaa_enabled,
    taa_enabled,
    taa_blend,
    ssr_enabled,
    ssr_intensity,
    ssr_max_distance,
    volumetric_fog_enabled,
    volumetric_fog_density,
    volumetric_fog_anisotropy,
} when_set {
    dof_enabled = false,
    dof_focus_distance = 10.0,
    dof_aperture = 0.02,
    dof_max_blur = 0.03,
    motion_blur_enabled = false,
    motion_blur_shutter = 0.5,
    film_grain = 0.0,
    outline_width = 2.0,
    outline_color = [1.0, 0.5, 0.08, 1.0],
    outline_hidden_color = [0.15, 0.35, 0.8, 0.6],
});
record!(CsmSettings {
    cascade_count,
    lambda,
    resolution,
    max_distance,
    depth_bias,
    normal_bias,
} when_set {
    softness = 0.0,
});
record!(SerializedMaterial {
    base_color, metallic, roughness, emissive, unlit, alpha_cutoff, blend, normal_scale,
    occlusion_strength, emissive_strength, clearcoat, clearcoat_roughness, sheen_color,
    sheen_roughness, iridescence, iridescence_ior, iridescence_thickness, ior, transmission,
    double_sided,
} when_set {
    physical = false,
    shading = SerializedShading::Standard,
    toon_steps = DEFAULT_TOON_STEPS,
    specular = 1.0,
    specular_color = [1.0; 3],
    anisotropy = 0.0,
    anisotropy_rotation = 0.0,
    blending = Blending::Normal,
    thickness = 0.0,
    attenuation_color = [1.0; 3],
    attenuation_distance = 0.0,
    line = None,
    point = None,
    base_color_texture = None,
    normal_texture = None,
    metallic_roughness_texture = None,
    occlusion_texture = None,
    emissive_texture = None,
    matcap_texture = None,
});
record!(LineStyle {
    width,
    units,
    dash,
    gap,
    dash_offset,
});
record!(PointStyle {
    size,
    units,
    rotation,
    anchor,
});
record!(SerializedTexture { file } when_set {
    offset = [0.0; 2],
    scale = [1.0; 2],
    rotation = 0.0,
});
record!(SerializedMatcap { file });
record!(SerializedNode {
    name, parent, visible, translation, rotation, scale, material, primitive,
} when_set {
    mesh = None,
    cast_shadow = true,
    receive_shadow = true,
});
