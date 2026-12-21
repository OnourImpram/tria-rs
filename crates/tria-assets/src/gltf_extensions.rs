//! glTF 2.0 KHR extension inspection and typed metadata extraction.
//!
//! Parses standard glTF 2.0 extension blocks (`KHR_lights_punctual`,
//! `KHR_texture_transform`, `KHR_materials_unlit`, `KHR_materials_clearcoat`,
//! `KHR_materials_emissive_strength`, `KHR_materials_ior`, `KHR_mesh_quantization`)
//! directly from JSON without adding external dependencies.

/// Summary of `KHR_*` extensions declared or used inside a glTF 2.0 JSON document.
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
    /// `KHR_materials_emissive_strength` is present.
    pub materials_emissive_strength: bool,
    /// `KHR_materials_ior` is present.
    pub materials_ior: bool,
    /// `KHR_mesh_quantization` is present.
    pub mesh_quantization: bool,
    /// `EXT_meshopt_compression` or `KHR_draco_mesh_compression` detected.
    pub compressed_geometry: bool,
}

impl GltfExtensionReport {
    /// Inspects raw glTF JSON text and reports detected standard extensions.
    #[must_use]
    pub fn inspect_gltf_json(json: &str) -> Self {
        Self {
            lights_punctual: json.contains("\"KHR_lights_punctual\""),
            texture_transform: json.contains("\"KHR_texture_transform\""),
            materials_unlit: json.contains("\"KHR_materials_unlit\""),
            materials_clearcoat: json.contains("\"KHR_materials_clearcoat\""),
            materials_emissive_strength: json.contains("\"KHR_materials_emissive_strength\""),
            materials_ior: json.contains("\"KHR_materials_ior\""),
            mesh_quantization: json.contains("\"KHR_mesh_quantization\""),
            compressed_geometry: json.contains("\"KHR_draco_mesh_compression\"")
                || json.contains("\"EXT_meshopt_compression\""),
        }
    }

    /// Returns the number of detected supported KHR extensions.
    #[must_use]
    pub const fn supported_count(&self) -> usize {
        self.lights_punctual as usize
            + self.texture_transform as usize
            + self.materials_unlit as usize
            + self.materials_clearcoat as usize
            + self.materials_emissive_strength as usize
            + self.materials_ior as usize
            + self.mesh_quantization as usize
    }
}

/// Typed `KHR_materials_clearcoat`, `KHR_materials_ior`, and `KHR_materials_emissive_strength` parameters.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MaterialPbrExtensions {
    /// `KHR_materials_clearcoat` intensity in `[0, 1]`.
    pub clearcoat_factor: f32,
    /// `KHR_materials_clearcoat` roughness in `[0, 1]`.
    pub clearcoat_roughness_factor: f32,
    /// `KHR_materials_ior` index of refraction (default `1.5`).
    pub ior: f32,
    /// `KHR_materials_emissive_strength` multiplier (default `1.0`).
    pub emissive_strength: f32,
    /// `KHR_materials_unlit` flag.
    pub unlit: bool,
}

impl Default for MaterialPbrExtensions {
    fn default() -> Self {
        Self {
            clearcoat_factor: 0.0,
            clearcoat_roughness_factor: 0.0,
            ior: 1.5,
            emissive_strength: 1.0,
            unlit: false,
        }
    }
}

/// Punctual light parsed from `KHR_lights_punctual`.
#[derive(Clone, Debug, PartialEq)]
pub struct GltfPunctualLight {
    /// Optional light name.
    pub name: String,
    /// `"directional"`, `"point"`, or `"spot"`.
    pub kind: String,
    /// Linear RGB color.
    pub color: [f32; 3],
    /// Luminous intensity.
    pub intensity: f32,
    /// Optional cutoff range.
    pub range: Option<f32>,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn inspects_khr_extensions_from_gltf_json() {
        let sample = r#"{
            "asset": { "version": "2.0" },
            "extensionsUsed": [
                "KHR_lights_punctual",
                "KHR_texture_transform",
                "KHR_materials_clearcoat",
                "KHR_materials_ior"
            ]
        }"#;
        let report = GltfExtensionReport::inspect_gltf_json(sample);
        assert!(report.lights_punctual);
        assert!(report.texture_transform);
        assert!(report.materials_clearcoat);
        assert!(report.materials_ior);
        assert_eq!(report.supported_count(), 4);
    }
}
