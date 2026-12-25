//! Re-export the original shape-key interoperability fixture without baking weights.
//! This narrow example uses the geometry and motion of a known unskinned,
//! untextured synthetic model; it is not a general-purpose asset converter.
#![cfg(feature = "assets")]
use tria::{assets::load_glb, export::GlbExport, prelude::*};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    if args.len() != 2 {
        return Err("usage: shape_key_reexport <original-synthetic.glb> <roundtrip.glb>".into());
    }
    let input = std::fs::read(&args[0])?;
    let asset = load_glb(&input)?;
    let instance = asset.instantiate()?;
    let nodes = instance.nodes.clone();
    for (i, mesh) in asset.meshes.iter().enumerate() {
        println!(
            "SOURCE mesh={i} triangles={} vertex_count={} named_targets={:?}",
            mesh.primitives[0].mesh.triangle_count(),
            mesh.primitives[0].mesh.vertices().len(),
            mesh.primitives[0]
                .mesh
                .morph_targets()
                .iter()
                .map(|t| t.name.as_deref())
                .collect::<Vec<_>>()
        );
    }
    let source_node = asset.nodes.iter().position(|n| n.mesh.is_some()).unwrap();
    for a in &asset.animations {
        println!(
            "SOURCE animation name={:?} duration={} transform_clip={}",
            a.name,
            a.duration,
            a.clip(&instance)?.is_some()
        );
        for time in [0.0, 0.5, 1.0] {
            println!(
                "SOURCE time={time} weights={:?}",
                a.weights_at(source_node, time, Playback::Once)?
            );
        }
    }

    // Authoring stage: attach un-deformed source geometry, not the baked CPU
    // rest-pose snapshot returned by Imported. Retain node weights explicitly.
    let mut stage = Stage::new(instance.scene);
    let material = stage.materials.insert(Material::default());
    for (id, index) in instance.bindings {
        let source = nodes.iter().position(|x| *x == Some(id)).unwrap();
        let mesh = &asset.meshes[index];
        for p in &mesh.primitives {
            let handle = stage.meshes.insert(p.mesh.clone());
            stage.attach(id, handle, material)?;
        }
        stage.set_node_morph_weights(
            id,
            asset.nodes[source]
                .weights
                .clone()
                .unwrap_or_else(|| mesh.weights.clone()),
        );
    }
    let mut exporter = GlbExport::new(&stage);
    for animation in &asset.animations {
        exporter = exporter.asset_animation(animation, &nodes)?;
    }
    let bytes = exporter.to_bytes()?;
    std::fs::write(&args[1], &bytes)?;
    let back = load_glb(&bytes)?;
    if back.animations.len() != asset.animations.len() {
        return Err("animation count changed".into());
    }
    for (old, new) in asset.animations.iter().zip(&back.animations) {
        let a: Vec<_> = old.morph_channels().collect();
        let b: Vec<_> = new.morph_channels().collect();
        if a.len() != b.len() || old.name != new.name || old.duration != new.duration {
            return Err("animation name/duration/channel count changed".into());
        }
        for (a, b) in a.iter().zip(&b) {
            if (a.target_count, a.times, a.interpolation, a.values)
                != (b.target_count, b.times, b.interpolation, b.values)
            {
                return Err("original weight key stream changed".into());
            }
        }
    }
    println!(
        "EXPORTED mesh triangles={} vertex_count={} names={:?} animations={} bytes={} source_bytes={}",
        back.meshes[0].primitives[0].mesh.triangle_count(),
        back.meshes[0].primitives[0].mesh.vertices().len(),
        back.meshes[0].primitives[0]
            .mesh
            .morph_targets()
            .iter()
            .map(|t| t.name.as_deref())
            .collect::<Vec<_>>(),
        back.animations.len(),
        bytes.len(),
        input.len()
    );
    Ok(())
}
