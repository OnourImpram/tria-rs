//! Real typed glTF 2.0 extension structs and JSON-backed extension parsing.
//!
//! Parses `KHR_lights_punctual`, `KHR_texture_transform`, `KHR_materials_unlit`,
//! `KHR_materials_clearcoat`, `KHR_materials_sheen`, `KHR_materials_ior`,
//! `KHR_materials_iridescence`, `KHR_materials_transmission`,
//! `KHR_materials_emissive_strength`, `KHR_materials_specular`, `KHR_materials_anisotropy`,
//! `KHR_mesh_quantization`, `EXT_mesh_gpu_instancing`, `EXT_texture_webp`, and
//! `EXT_meshopt_compression` directly from deserialized JSON documents.

use crate::{AssetError, Result};
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeSet;

/// Summary of standard glTF extensions declared or used inside a parsed glTF 2.0 JSON document.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct GltfExtensionReport {
    /// `KHR_lights_punctual` is present.
    pub lights_punctual: bool,
    /// `KHR_texture_transform` is present.
    pub texture_transform: bool,
    /// `KHR_materials_unlit` is present.
    pub materials_unlit: bool,
    /// `KHR_materials_clearcoat` is present.
    pub materials_clearcoat: bool,
    /// `KHR_materials_sheen` is present.
    pub materials_sheen: bool,
    /// `KHR_materials_ior` is present.
    pub materials_ior: bool,
    /// `KHR_materials_iridescence` is present.
    pub materials_iridescence: bool,
    /// `KHR_materials_transmission` is present.
    pub materials_transmission: bool,
    /// `KHR_materials_volume` is present.
    pub materials_volume: bool,
    /// `KHR_materials_emissive_strength` is present.
    pub materials_emissive_strength: bool,
    /// `KHR_materials_specular` is present.
    pub materials_specular: bool,
    /// `KHR_materials_anisotropy` is present.
    pub materials_anisotropy: bool,
    /// `KHR_mesh_quantization` is present.
    pub mesh_quantization: bool,
    /// `EXT_mesh_gpu_instancing` is present.
    pub gpu_instancing: bool,
    /// `EXT_texture_webp` is present.
    pub texture_webp: bool,
    /// `EXT_texture_avif` is present.
    pub texture_avif: bool,
    /// `EXT_meshopt_compression` is present.
    pub meshopt_compression: bool,
    /// `KHR_draco_mesh_compression` is present.
    pub draco_compression: bool,
}

impl GltfExtensionReport {
    /// Builds a report from structured glTF extension declaration lists and parsed extension blocks.
    #[must_use]
    pub fn from_declared_and_used<'a>(names: impl IntoIterator<Item = &'a str>) -> Self {
        let mut report = Self::default();
        for name in names {
            match name {
                "KHR_lights_punctual" => report.lights_punctual = true,
                "KHR_texture_transform" => report.texture_transform = true,
                "KHR_materials_unlit" => report.materials_unlit = true,
                "KHR_materials_clearcoat" => report.materials_clearcoat = true,
                "KHR_materials_sheen" => report.materials_sheen = true,
                "KHR_materials_ior" => report.materials_ior = true,
                "KHR_materials_iridescence" => report.materials_iridescence = true,
                "KHR_materials_transmission" => report.materials_transmission = true,
                "KHR_materials_volume" => report.materials_volume = true,
                "KHR_materials_emissive_strength" => report.materials_emissive_strength = true,
                "KHR_materials_specular" => report.materials_specular = true,
                "KHR_materials_anisotropy" => report.materials_anisotropy = true,
                "KHR_mesh_quantization" => report.mesh_quantization = true,
                "EXT_mesh_gpu_instancing" => report.gpu_instancing = true,
                "EXT_texture_webp" => report.texture_webp = true,
                "EXT_texture_avif" => report.texture_avif = true,
                "EXT_meshopt_compression" => report.meshopt_compression = true,
                "KHR_draco_mesh_compression" => report.draco_compression = true,
                _ => {}
            }
        }
        report
    }

    /// Parses raw glTF JSON text structurally (ignoring mesh names/comments/strings)
    /// and reports extensions declared in `extensionsUsed`, `extensionsRequired`,
    /// and `extensions` objects across the document.
    #[must_use]
    pub fn inspect_gltf_json(json: &str) -> Self {
        let Ok(root) = serde_json::from_str::<Value>(json) else {
            return Self::default();
        };
        let mut names = BTreeSet::new();
        for list_key in ["extensionsUsed", "extensionsRequired"] {
            if let Some(arr) = root.get(list_key).and_then(Value::as_array) {
                for item in arr.iter().filter_map(Value::as_str) {
                    names.insert(item);
                }
            }
        }
        collect_extension_keys(&root, &mut names);
        Self::from_declared_and_used(names)
    }

    /// Returns the number of detected supported extensions.
    #[must_use]
    pub const fn supported_count(&self) -> usize {
        self.lights_punctual as usize
            + self.texture_transform as usize
            + self.materials_unlit as usize
            + self.materials_clearcoat as usize
            + self.materials_sheen as usize
            + self.materials_ior as usize
            + self.materials_iridescence as usize
            + self.materials_transmission as usize
            + self.materials_volume as usize
            + self.materials_emissive_strength as usize
            + self.materials_specular as usize
            + self.materials_anisotropy as usize
            + self.mesh_quantization as usize
            + self.gpu_instancing as usize
            + self.texture_webp as usize
            + self.texture_avif as usize
            + self.meshopt_compression as usize
    }
}

fn collect_extension_keys<'a>(value: &'a Value, out: &mut BTreeSet<&'a str>) {
    match value {
        Value::Object(map) => {
            if let Some(Value::Object(exts)) = map.get("extensions") {
                for key in exts.keys() {
                    out.insert(key.as_str());
                }
            }
            for child in map.values() {
                collect_extension_keys(child, out);
            }
        }
        Value::Array(items) => {
            for item in items {
                collect_extension_keys(item, out);
            }
        }
        _ => {}
    }
}

/// Typed material PBR extensions decoded from glTF 2.0 `material.extensions`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MaterialPbrExtensions {
    /// `KHR_materials_clearcoat` intensity in `[0, 1]`.
    pub clearcoat_factor: f32,
    /// `KHR_materials_clearcoat` roughness in `[0, 1]`.
    pub clearcoat_roughness_factor: f32,
    /// Optional `KHR_materials_clearcoat` intensity texture index.
    pub clearcoat_texture: Option<usize>,
    /// Optional `KHR_materials_clearcoat` roughness texture index.
    pub clearcoat_roughness_texture: Option<usize>,
    /// Optional `KHR_materials_clearcoat` normal texture index.
    pub clearcoat_normal_texture: Option<usize>,
    /// `KHR_materials_sheen` linear RGB color tint in `[0, 1]`.
    pub sheen_color_factor: [f32; 3],
    /// `KHR_materials_sheen` roughness in `[0, 1]`.
    pub sheen_roughness_factor: f32,
    /// Optional `KHR_materials_sheen` color texture index.
    pub sheen_color_texture: Option<usize>,
    /// Optional `KHR_materials_sheen` roughness texture index.
    pub sheen_roughness_texture: Option<usize>,
    /// `KHR_materials_ior` index of refraction (0 for legacy specular-glossiness, otherwise >= 1, default 1.5).
    pub ior: f32,
    /// `KHR_materials_iridescence` strength in `[0, 1]`.
    pub iridescence_factor: f32,
    /// `KHR_materials_iridescence` dielectric IOR (`>= 1.0`, default `1.3`).
    pub iridescence_ior: f32,
    /// `KHR_materials_iridescence` minimum thickness in nanometers (`>= 0.0`, default `100.0`).
    pub iridescence_thickness_min: f32,
    /// `KHR_materials_iridescence` maximum thickness in nanometers (`>= 0.0`, default `400.0`).
    pub iridescence_thickness_max: f32,
    /// `KHR_materials_transmission` factor in `[0, 1]`.
    pub transmission_factor: f32,
    /// Optional `KHR_materials_transmission` texture index.
    pub transmission_texture: Option<usize>,
    /// `KHR_materials_volume` thickness in units of the mesh (`>= 0.0`).
    pub thickness_factor: f32,
    /// Optional `KHR_materials_volume` thickness texture index.
    pub thickness_texture: Option<usize>,
    /// `KHR_materials_volume` linear RGB color of white light after `attenuation_distance`.
    pub attenuation_color: [f32; 3],
    /// `KHR_materials_volume` distance to that color (`> 0.0`), `None` for clear glass.
    pub attenuation_distance: Option<f32>,
    /// `KHR_materials_emissive_strength` multiplier (`>= 0.0`, default `1.0`; never clamped to `<= 1.0`).
    pub emissive_strength: f32,
    /// `KHR_materials_specular` specular factor in `[0, 1]` (default `1.0`).
    pub specular_factor: f32,
    /// `KHR_materials_specular` linear RGB tint (`>= 0.0`, default `[1.0; 3]`).
    pub specular_color_factor: [f32; 3],
    /// Optional `KHR_materials_specular` strength texture index.
    pub specular_texture: Option<usize>,
    /// Optional `KHR_materials_specular` color texture index.
    pub specular_color_texture: Option<usize>,
    /// `KHR_materials_anisotropy` strength in `[0, 1]`.
    pub anisotropy_strength: f32,
    /// `KHR_materials_anisotropy` rotation in radians, counter-clockwise from the tangent.
    pub anisotropy_rotation: f32,
    /// Optional `KHR_materials_anisotropy` direction and strength texture index.
    pub anisotropy_texture: Option<usize>,
    /// `KHR_materials_unlit` flag.
    pub unlit: bool,
}

impl Default for MaterialPbrExtensions {
    fn default() -> Self {
        Self {
            clearcoat_factor: 0.0,
            clearcoat_roughness_factor: 0.0,
            clearcoat_texture: None,
            clearcoat_roughness_texture: None,
            clearcoat_normal_texture: None,
            sheen_color_factor: [0.0; 3],
            sheen_roughness_factor: 0.0,
            sheen_color_texture: None,
            sheen_roughness_texture: None,
            ior: 1.5,
            iridescence_factor: 0.0,
            iridescence_ior: 1.3,
            iridescence_thickness_min: 100.0,
            iridescence_thickness_max: 400.0,
            transmission_factor: 0.0,
            transmission_texture: None,
            thickness_factor: 0.0,
            thickness_texture: None,
            attenuation_color: [1.0; 3],
            attenuation_distance: None,
            emissive_strength: 1.0,
            specular_factor: 1.0,
            specular_color_factor: [1.0; 3],
            specular_texture: None,
            specular_color_texture: None,
            anisotropy_strength: 0.0,
            anisotropy_rotation: 0.0,
            anisotropy_texture: None,
            unlit: false,
        }
    }
}

impl MaterialPbrExtensions {
    /// Returns `true` when any extended physical PBR feature is active on the material.
    #[must_use]
    pub fn has_physical_features(&self) -> bool {
        self.clearcoat_factor > 0.0
            || self.sheen_color_factor.iter().any(|&v| v > 0.0)
            || self.iridescence_factor > 0.0
            || self.transmission_factor > 0.0
            || (self.ior - 1.5).abs() > f32::EPSILON
            || self.anisotropy_strength > 0.0
            || (self.specular_factor - 1.0).abs() > f32::EPSILON
            || self
                .specular_color_factor
                .iter()
                .any(|&v| (v - 1.0).abs() > f32::EPSILON)
    }

    pub(crate) fn from_raw(
        map: &std::collections::BTreeMap<String, Value>,
        texture_count: usize,
    ) -> Result<Self> {
        let check_tex = |info: Option<TexRef>| -> Result<Option<usize>> {
            let Some(t) = info else {
                return Ok(None);
            };
            if t.index >= texture_count {
                return Err(AssetError::Invalid("extension material texture index"));
            }
            Ok(Some(t.index))
        };
        let mut out = Self {
            unlit: map.contains_key("KHR_materials_unlit"),
            ..Self::default()
        };

        if let Some(v) = map.get("KHR_materials_clearcoat") {
            let raw: RawClearcoat = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_clearcoat"))?;
            out.clearcoat_factor = raw.clearcoat_factor.unwrap_or(0.0);
            out.clearcoat_roughness_factor = raw.clearcoat_roughness_factor.unwrap_or(0.0);
            out.clearcoat_texture = check_tex(raw.clearcoat_texture)?;
            out.clearcoat_roughness_texture = check_tex(raw.clearcoat_roughness_texture)?;
            out.clearcoat_normal_texture = check_tex(raw.clearcoat_normal_texture)?;
        }
        if let Some(v) = map.get("KHR_materials_sheen") {
            let raw: RawSheen = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_sheen"))?;
            out.sheen_color_factor = raw.sheen_color_factor.unwrap_or([0.0; 3]);
            out.sheen_roughness_factor = raw.sheen_roughness_factor.unwrap_or(0.0);
            out.sheen_color_texture = check_tex(raw.sheen_color_texture)?;
            out.sheen_roughness_texture = check_tex(raw.sheen_roughness_texture)?;
        }
        if let Some(v) = map.get("KHR_materials_ior") {
            let raw: RawIor = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_ior"))?;
            // Validate the declared number before rounding it to f32 so
            // a tiny nonzero value cannot become the legacy zero sentinel.
            let ior = raw.ior.unwrap_or(1.5);
            if !ior.is_finite() || (ior != 0.0 && ior < 1.0) {
                return Err(AssetError::Invalid(
                    "material extension factor out of range",
                ));
            }
            out.ior = ior as f32;
        }
        if let Some(v) = map.get("KHR_materials_iridescence") {
            let raw: RawIridescence = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_iridescence"))?;
            out.iridescence_factor = raw.iridescence_factor.unwrap_or(0.0);
            out.iridescence_ior = raw.iridescence_ior.unwrap_or(1.3);
            out.iridescence_thickness_min = raw.iridescence_thickness_minimum.unwrap_or(100.0);
            out.iridescence_thickness_max = raw.iridescence_thickness_maximum.unwrap_or(400.0);
        }
        if let Some(v) = map.get("KHR_materials_transmission") {
            let raw: RawTransmission = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_transmission"))?;
            out.transmission_factor = raw.transmission_factor.unwrap_or(0.0);
            out.transmission_texture = check_tex(raw.transmission_texture)?;
        }
        if let Some(v) = map.get("KHR_materials_volume") {
            let raw: RawVolume = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_volume"))?;
            out.thickness_factor = raw.thickness_factor.unwrap_or(0.0);
            out.thickness_texture = check_tex(raw.thickness_texture)?;
            out.attenuation_color = raw.attenuation_color.unwrap_or([1.0; 3]);
            out.attenuation_distance = raw.attenuation_distance;
        }
        if let Some(v) = map.get("KHR_materials_emissive_strength") {
            let raw: RawEmissiveStrength = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_emissive_strength"))?;
            out.emissive_strength = raw.emissive_strength.unwrap_or(1.0);
        }
        if let Some(v) = map.get("KHR_materials_specular") {
            let raw: RawSpecular = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_specular"))?;
            out.specular_factor = raw.specular_factor.unwrap_or(1.0);
            out.specular_color_factor = raw.specular_color_factor.unwrap_or([1.0; 3]);
            out.specular_texture = check_tex(raw.specular_texture)?;
            out.specular_color_texture = check_tex(raw.specular_color_texture)?;
        }
        if let Some(v) = map.get("KHR_materials_anisotropy") {
            let raw: RawAnisotropy = serde_json::from_value(v.clone())
                .map_err(|_| AssetError::Invalid("KHR_materials_anisotropy"))?;
            out.anisotropy_strength = raw.anisotropy_strength.unwrap_or(0.0);
            out.anisotropy_rotation = raw.anisotropy_rotation.unwrap_or(0.0);
            out.anisotropy_texture = check_tex(raw.anisotropy_texture)?;
        }

        let unit_ok = [
            out.clearcoat_factor,
            out.clearcoat_roughness_factor,
            out.sheen_roughness_factor,
            out.iridescence_factor,
            out.transmission_factor,
            out.specular_factor,
            out.anisotropy_strength,
        ]
        .into_iter()
        .chain(out.sheen_color_factor)
        .chain(out.attenuation_color)
        .all(|v| (0.0..=1.0).contains(&v));
        if !unit_ok
            || !out.anisotropy_rotation.is_finite()
            || !out.ior.is_finite()
            || (out.ior != 0.0 && out.ior < 1.0)
            || !out.iridescence_ior.is_finite()
            || out.iridescence_ior < 1.0
            || !out.iridescence_thickness_min.is_finite()
            || out.iridescence_thickness_min < 0.0
            || !out.iridescence_thickness_max.is_finite()
            || out.iridescence_thickness_max < 0.0
            || !out.thickness_factor.is_finite()
            || out.thickness_factor < 0.0
            || out
                .attenuation_distance
                .is_some_and(|v| !v.is_finite() || v <= 0.0)
            || !out.emissive_strength.is_finite()
            || out.emissive_strength < 0.0
            || !out
                .specular_color_factor
                .iter()
                .all(|&v| v.is_finite() && v >= 0.0)
        {
            return Err(AssetError::Invalid(
                "material extension factor out of range",
            ));
        }
        Ok(out)
    }
}

/// Punctual light type defined by `KHR_lights_punctual`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PunctualLightKind {
    /// Infinite directional light shining along the node's local `-Z` axis.
    Directional,
    /// Omnidirectional point light.
    Point,
    /// Cone-attenuated spot light shining along the node's local `-Z` axis.
    Spot,
}

/// Punctual light parsed from `KHR_lights_punctual`.
#[derive(Clone, Debug, PartialEq)]
pub struct GltfPunctualLight {
    /// Optional light name.
    pub name: String,
    /// Light kind (`Directional`, `Point`, or `Spot`).
    pub kind: PunctualLightKind,
    /// Linear RGB color.
    pub color: [f32; 3],
    /// Luminous intensity (candela for point/spot, lux for directional).
    pub intensity: f32,
    /// Optional cutoff range (`> 0.0`).
    pub range: Option<f32>,
    /// Spot light inner cone angle in radians (defaults to `0.0`).
    pub inner_cone_angle: f32,
    /// Spot light outer cone angle in radians (defaults to `FRAC_PI_4`).
    pub outer_cone_angle: f32,
}

impl GltfPunctualLight {
    pub(crate) fn parse_document_lights(value: Option<&Value>) -> Result<Vec<Self>> {
        let Some(val) = value else {
            return Ok(Vec::new());
        };
        let ext: RawLightsExt = serde_json::from_value(val.clone())
            .map_err(|_| AssetError::Invalid("KHR_lights_punctual"))?;
        let mut out = Vec::with_capacity(ext.lights.len());
        for raw in ext.lights {
            let kind = match raw.kind.as_str() {
                "directional" => PunctualLightKind::Directional,
                "point" => PunctualLightKind::Point,
                "spot" => PunctualLightKind::Spot,
                _ => return Err(AssetError::Invalid("KHR_lights_punctual light type")),
            };
            let color = raw.color.unwrap_or([1.0; 3]);
            let intensity = raw.intensity.unwrap_or(1.0);
            let spot = raw.spot.unwrap_or_default();
            let inner_cone_angle = spot.inner_cone_angle.unwrap_or(0.0);
            let outer_cone_angle = spot.outer_cone_angle.unwrap_or(std::f32::consts::FRAC_PI_4);
            if !color.iter().all(|&c| c.is_finite() && c >= 0.0)
                || !intensity.is_finite()
                || intensity < 0.0
                || raw.range.is_some_and(|r| !r.is_finite() || r <= 0.0)
                || !inner_cone_angle.is_finite()
                || !outer_cone_angle.is_finite()
                || inner_cone_angle < 0.0
                || outer_cone_angle < inner_cone_angle
                || outer_cone_angle > std::f32::consts::FRAC_PI_2
            {
                return Err(AssetError::Invalid("KHR_lights_punctual light parameter"));
            }
            out.push(Self {
                name: raw.name,
                kind,
                color,
                intensity,
                range: raw.range,
                inner_cone_angle,
                outer_cone_angle,
            });
        }
        Ok(out)
    }
}

#[derive(Deserialize)]
struct TexRef {
    index: usize,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawClearcoat {
    clearcoat_factor: Option<f32>,
    clearcoat_roughness_factor: Option<f32>,
    clearcoat_texture: Option<TexRef>,
    clearcoat_roughness_texture: Option<TexRef>,
    clearcoat_normal_texture: Option<TexRef>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawSheen {
    sheen_color_factor: Option<[f32; 3]>,
    sheen_roughness_factor: Option<f32>,
    sheen_color_texture: Option<TexRef>,
    sheen_roughness_texture: Option<TexRef>,
}

#[derive(Deserialize)]
struct RawIor {
    ior: Option<f64>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawIridescence {
    iridescence_factor: Option<f32>,
    iridescence_ior: Option<f32>,
    iridescence_thickness_minimum: Option<f32>,
    iridescence_thickness_maximum: Option<f32>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawTransmission {
    transmission_factor: Option<f32>,
    transmission_texture: Option<TexRef>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawVolume {
    thickness_factor: Option<f32>,
    thickness_texture: Option<TexRef>,
    attenuation_color: Option<[f32; 3]>,
    attenuation_distance: Option<f32>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawEmissiveStrength {
    emissive_strength: Option<f32>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawSpecular {
    specular_factor: Option<f32>,
    specular_color_factor: Option<[f32; 3]>,
    specular_texture: Option<TexRef>,
    specular_color_texture: Option<TexRef>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawAnisotropy {
    anisotropy_strength: Option<f32>,
    anisotropy_rotation: Option<f32>,
    anisotropy_texture: Option<TexRef>,
}

#[derive(Deserialize)]
struct RawLightsExt {
    #[serde(default)]
    lights: Vec<RawLight>,
}

#[derive(Deserialize)]
struct RawLight {
    #[serde(default)]
    name: String,
    #[serde(rename = "type")]
    kind: String,
    color: Option<[f32; 3]>,
    intensity: Option<f32>,
    range: Option<f32>,
    spot: Option<RawSpot>,
}

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawSpot {
    inner_cone_angle: Option<f32>,
    outer_cone_angle: Option<f32>,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn inspects_khr_extensions_structurally_without_false_positives() {
        let sample = r#"{
            "asset": { "version": "2.0" },
            "extensionsUsed": [
                "KHR_lights_punctual",
                "KHR_texture_transform",
                "KHR_materials_clearcoat",
                "KHR_materials_ior"
            ],
            "meshes": [
                { "name": "KHR_draco_mesh_compression decoy", "primitives": [] }
            ]
        }"#;
        let report = GltfExtensionReport::inspect_gltf_json(sample);
        assert!(report.lights_punctual);
        assert!(report.texture_transform);
        assert!(report.materials_clearcoat);
        assert!(report.materials_ior);
        assert!(!report.draco_compression);
        assert_eq!(report.supported_count(), 4);
    }

    #[test]
    fn parses_typed_material_extensions_and_emissive_strength_unclamped() {
        let map: std::collections::BTreeMap<String, Value> = serde_json::from_value(
            serde_json::json!({
                "KHR_materials_clearcoat": { "clearcoatFactor": 0.75, "clearcoatRoughnessFactor": 0.1 },
                "KHR_materials_sheen": { "sheenColorFactor": [0.9, 0.3, 0.1], "sheenRoughnessFactor": 0.6 },
                "KHR_materials_ior": { "ior": 1.65 },
                "KHR_materials_iridescence": { "iridescenceFactor": 0.8, "iridescenceIor": 1.4, "iridescenceThicknessMinimum": 200.0, "iridescenceThicknessMaximum": 500.0 },
                "KHR_materials_transmission": { "transmissionFactor": 0.45 },
                "KHR_materials_emissive_strength": { "emissiveStrength": 8.5 },
                "KHR_materials_specular": { "specularFactor": 0.9, "specularColorFactor": [1.0, 0.8, 0.6], "specularColorTexture": { "index": 1 } },
                "KHR_materials_anisotropy": { "anisotropyStrength": 0.6, "anisotropyRotation": 1.57 },
                "KHR_materials_unlit": {}
            }),
        )
        .unwrap();
        let ext = MaterialPbrExtensions::from_raw(&map, 2).unwrap();
        assert_eq!(ext.emissive_strength, 8.5);
        assert_eq!(ext.ior, 1.65);
        assert_eq!(ext.clearcoat_factor, 0.75);
        assert_eq!(ext.sheen_color_factor, [0.9, 0.3, 0.1]);
        assert_eq!(ext.iridescence_factor, 0.8);
        assert_eq!(ext.transmission_factor, 0.45);
        assert_eq!(ext.specular_factor, 0.9);
        assert_eq!(ext.specular_color_texture, Some(1));
        assert_eq!(ext.anisotropy_strength, 0.6);
        assert_eq!(ext.anisotropy_rotation, 1.57);
        assert!(ext.unlit);
        assert!(ext.has_physical_features());
    }
}
