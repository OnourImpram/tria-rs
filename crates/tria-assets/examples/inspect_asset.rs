//! Inspect a GLB, glTF or OBJ. Additional arguments explicitly allow sidecars
//! using `uri=local-path`. The input file cannot choose which paths are read.

use std::{collections::HashMap, error::Error, fs::File, io::Read, path::Path, process::ExitCode};
use tria_animation::Playback;
use tria_assets::{Asset, AssetError, Image, Limits, load_gltf_with, load_obj_with};

fn bounded_read(path: &str, limit: usize) -> Result<Vec<u8>, Box<dyn Error>> {
    let mut bytes = Vec::new();
    File::open(path)?
        .take(limit as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err("input size budget exceeded".into());
    }
    Ok(bytes)
}

fn inspect(asset: Asset, exercise: bool) -> Result<(), Box<dyn Error>> {
    let mut instance = asset.instantiate()?;
    let primitive = || asset.meshes.iter().flat_map(|m| &m.primitives);
    let triangles: usize = primitive().map(|p| p.mesh.triangle_count()).sum();
    let vertices: usize = primitive().map(|p| p.mesh.vertices().len()).sum();
    let mut decoded = 0;
    let mut sampled = 0;
    let mut deformed = 0;
    let mut morphed = 0;
    instance.scene.world_matrices()?;
    if exercise {
        let mut images_seen = std::collections::HashSet::new();
        for (i, tex) in asset.textures.iter().enumerate() {
            if images_seen.insert(tex.image) && matches!(asset.images[tex.image], Image::Encoded(_))
            {
                let _pixels = asset.decode_texture(i)?;
                decoded += 1;
            }
        }
        for anim in &asset.animations {
            if let Some(clip) = anim.clip(&instance)? {
                clip.apply(&mut instance.scene, 0.5 * anim.duration, Playback::Once)?;
                sampled += 1;
            }
        }
        for (i, source) in asset.nodes.iter().enumerate() {
            let (Some(node), Some(mesh)) = (instance.nodes[i], source.mesh) else {
                continue;
            };
            let geometry = &asset.meshes[mesh];
            let skin = source
                .skin
                .map(|id| asset.skins[id].bind(&instance))
                .transpose()?;
            let mut weights = source.weights.as_ref().unwrap_or(&geometry.weights).clone();
            if !weights.is_empty() {
                for anim in &asset.animations {
                    if let Some(values) = anim.weights(i, 0.5 * anim.duration)? {
                        weights = values;
                        sampled += 1;
                        break;
                    }
                }
            }
            for p in &geometry.primitives {
                let shape = if p.morph_targets.is_empty() {
                    None
                } else {
                    morphed += 1;
                    Some(p.morphed(&weights)?)
                };
                if let (Some(skin), Some(influences)) = (&skin, &p.influences) {
                    let _posed = skin.deform(
                        &instance.scene,
                        node,
                        shape.as_ref().unwrap_or(&p.mesh),
                        influences,
                    )?;
                    deformed += 1;
                }
            }
        }
        instance.scene.world_matrices()?;
    }
    println!(
        "{}",
        serde_json::json!({
            "meshes": asset.meshes.len(), "nodes": instance.scene.len(), "mesh_instances": instance.bindings.len(),
            "vertices": vertices, "triangles": triangles, "materials":asset.materials.len(),
            "textures":asset.textures.len(), "animations":asset.animations.len(), "skins":asset.skins.len(),
            "warnings":asset.warnings, "decoded_images":decoded, "samples":sampled,
            "deformed_primitives":deformed, "morphed_primitives":morphed,
        })
    );
    Ok(())
}

fn run() -> Result<(), Box<dyn Error>> {
    let mut exercise = false;
    let mut limits = Limits::default();
    let mut selected = None;
    let mut resources = HashMap::new();
    let mut remaining = limits.max_buffer_bytes;
    for arg in std::env::args().skip(1) {
        if arg == "--exercise" {
            exercise = true;
        } else if arg == "--allow-dup-ts" {
            limits.allow_duplicate_key_times = true;
        } else if selected.is_none() {
            selected = Some(arg);
        } else {
            let (uri, path) = arg.split_once('=').ok_or("expected uri=local-path")?;
            let bytes = bounded_read(path, remaining)?;
            remaining -= bytes.len();
            resources.insert(uri.to_owned(), bytes);
        }
    }
    let path = selected
        .as_deref()
        .unwrap_or(concat!(env!("CARGO_MANIFEST_DIR"), "/fixtures/gallery.glb"));
    let bytes = bounded_read(path, limits.max_file_bytes)?;
    let resolve = |uri: &str| resources.get(uri).map(Vec::as_slice);
    let is_obj = Path::new(path)
        .extension()
        .is_some_and(|v| v.eq_ignore_ascii_case("obj"));
    let asset = if is_obj {
        load_obj_with(std::str::from_utf8(&bytes)?, limits, resolve)?
    } else {
        load_gltf_with(&bytes, limits, resolve)?
    };
    inspect(asset, exercise)
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("{err}");
            match err.downcast_ref::<AssetError>() {
                Some(AssetError::Unsupported(_)) => ExitCode::from(2),
                Some(AssetError::Invalid(_) | AssetError::Wavefront { .. }) => ExitCode::from(3),
                _ => ExitCode::FAILURE,
            }
        }
    }
}
