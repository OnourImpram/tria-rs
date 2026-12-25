//! Shared strict material-variant validation and early load-time selection.

use super::raw;
use crate::{AssetError, Limits, Result, charge};
use serde_json::Value;
use std::collections::HashSet;

pub(super) const NAME: &str = "KHR_materials_variants";

fn malformed(field: &str) -> AssetError {
    AssetError::Decode(format!("invalid {NAME} {field}"))
}

fn index(value: Option<&Value>) -> Result<usize> {
    value
        .and_then(Value::as_u64)
        .and_then(|index| usize::try_from(index).ok())
        .ok_or_else(|| malformed("index"))
}

// Parse the recognized extension's objects explicitly: Serde's derived
// structs may also accept positional JSON arrays, which are not valid here.
// The shared lexical JSON limit has already bounded the source metadata.
// Charge sparse decoded entries separately before extra storage/validation.
pub(super) fn validate(
    doc: &mut raw::Document,
    limits: &mut Limits,
    selected: Option<usize>,
) -> Result<Vec<String>> {
    let count = |extensions: &[String]| {
        extensions
            .iter()
            .filter(|name| name.as_str() == NAME)
            .count()
    };
    let used = count(&doc.extensions_used);
    let required = count(&doc.extensions_required);
    if used > 1 || required > 1 || (required == 1 && used != 1) {
        return Err(AssetError::Invalid(
            "material variant extension declaration",
        ));
    }
    let root = doc.extensions.remove(NAME);
    let has_mapping = doc.meshes.iter().any(|mesh| {
        mesh.primitives
            .iter()
            .any(|p| p.extensions.material_variants.is_some())
    });
    let Some(root) = root else {
        if required == 1 || has_mapping {
            return Err(AssetError::Invalid("missing material variant root table"));
        }
        if selected.is_some() {
            return Err(AssetError::Invalid("material variant selection index"));
        }
        return Ok(Vec::new());
    };
    if used != 1 {
        return Err(AssetError::Invalid(
            "material variant extension declaration",
        ));
    }
    let Value::Object(mut root) = root else {
        return Err(malformed("root object"));
    };
    let Some(Value::Array(table)) = root.remove("variants") else {
        return Err(malformed("root variants array"));
    };
    if table.is_empty() {
        return Err(AssetError::Invalid("empty material variant table"));
    }
    charge(
        &mut limits.max_entries,
        table.len(),
        "material variant metadata",
    )?;
    let mut names = Vec::with_capacity(table.len());
    for variant in table {
        let Value::Object(mut variant) = variant else {
            return Err(malformed("variant object"));
        };
        let Some(Value::String(name)) = variant.remove("name") else {
            return Err(malformed("variant name"));
        };
        names.push(name);
    }
    if selected.is_some_and(|ordinal| ordinal >= names.len()) {
        return Err(AssetError::Invalid("material variant selection index"));
    }

    let materials = doc.materials.len();
    for mesh in &mut doc.meshes {
        for primitive in &mut mesh.primitives {
            // An alternate must never conceal an invalid authored core
            // material index, even when that alternate is chosen.
            if primitive
                .material
                .is_some_and(|material| material >= materials)
            {
                return Err(AssetError::Invalid("primitive material index"));
            }
            let Some(extension) = primitive.extensions.material_variants.take() else {
                continue;
            };
            let Value::Object(mut extension) = extension else {
                return Err(malformed("primitive extension object"));
            };
            let Some(Value::Array(mappings)) = extension.remove("mappings") else {
                return Err(malformed("primitive mappings array"));
            };
            if mappings.is_empty() {
                return Err(AssetError::Invalid("empty material variant mappings"));
            }
            charge(
                &mut limits.max_entries,
                mappings.len(),
                "material variant metadata",
            )?;
            let mut seen = HashSet::new();
            let mut chosen = primitive.material;
            for mapping in mappings {
                let Value::Object(mut mapping) = mapping else {
                    return Err(malformed("mapping object"));
                };
                if mapping.get("name").is_some_and(|name| !name.is_string()) {
                    return Err(malformed("mapping name"));
                }
                let material = index(mapping.get("material"))?;
                // The extension references authored resources, never an
                // implicit default appended later by the importer.
                if material >= materials {
                    return Err(AssetError::Invalid("material variant material index"));
                }
                let Some(Value::Array(indices)) = mapping.remove("variants") else {
                    return Err(malformed("mapping variants array"));
                };
                if indices.is_empty() {
                    return Err(AssetError::Invalid("empty material variant indices"));
                }
                charge(
                    &mut limits.max_entries,
                    indices.len(),
                    "material variant metadata",
                )?;
                for value in &indices {
                    let ordinal = index(Some(value))?;
                    if ordinal >= names.len() {
                        return Err(AssetError::Invalid("material variant index"));
                    }
                    if !seen.insert(ordinal) {
                        return Err(AssetError::Invalid(
                            "duplicate material variant index in primitive",
                        ));
                    }
                    if selected == Some(ordinal) {
                        chosen = Some(material);
                    }
                }
            }
            // This document is local and has not begun resource I/O. The
            // selected material must reach geometry decoding as well as the
            // later Stage adoption because it determines primary UV layout.
            primitive.material = chosen;
        }
    }
    Ok(names)
}

#[cfg(test)]
mod tests {
    use super::*;
    const MIN: &str = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_variants"],
        "extensions":{"KHR_materials_variants":{"variants":[{"name":"a"},{"name":"a"}]}},
        "materials":[{}],"meshes":[{"primitives":[{"attributes":{},"extensions":{"KHR_materials_variants":{"mappings":[{"material":0,"variants":[0,1]}]}}}]}],
        "cameras":[{"type":"perspective","perspective":{"yfov":0.5,"znear":0.1}}],"nodes":[{"camera":0}]}"#;
    #[test]
    fn sparse_variant_metadata_and_camera_share_remaining_budget() {
        let d = || serde_json::from_str::<raw::Document>(MIN).unwrap();
        let l = |max_entries| Limits {
            max_entries,
            ..Limits::default()
        };
        // Two names + one mapping + two indices = five entries. This tests
        // decoded metadata budget directly, separate from lexical JSON cap.
        let mut limits = l(5);
        assert_eq!(
            validate(&mut d(), &mut limits, Some(1)).unwrap(),
            ["a", "a"]
        );
        assert_eq!(limits.max_entries, 0);
        let mut limits = l(4);
        assert!(matches!(
            validate(&mut d(), &mut limits, None),
            Err(AssetError::Limit("material variant metadata"))
        ));
        for (budget, allowed) in [(7, true), (6, false)] {
            let mut doc = d();
            let mut limits = l(budget);
            validate(&mut doc, &mut limits, None).unwrap();
            let cameras = super::super::camera::load(&doc, &mut limits);
            assert_eq!(cameras.is_ok(), allowed);
            if allowed {
                assert_eq!(limits.max_entries, 0);
            } else {
                assert_eq!(cameras.unwrap_err(), AssetError::Limit("camera metadata"));
            }
        }
    }
}
