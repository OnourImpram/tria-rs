//! R9 evidence: repeated CPU-to-GPU animation mode switches on instances sharing one authored mesh.
#![cfg(feature = "assets")]
#[path = "support/rest_mesh_fixture.rs"]
mod fixture;
use std::{collections::HashMap, time::Instant};
use tria::prelude::*;

fn payload_bytes(mesh: &MeshData) -> usize {
    let mut n = std::mem::size_of_val(mesh.vertices()) + std::mem::size_of_val(mesh.indices());
    n += mesh.tangents().map_or(0, std::mem::size_of_val);
    n += mesh.uv1().map_or(0, std::mem::size_of_val);
    n += mesh.source_uv0().map_or(0, std::mem::size_of_val);
    n += mesh.colors().map_or(0, std::mem::size_of_val);
    n += mesh.joints().map_or(0, std::mem::size_of_val);
    n += mesh.weights().map_or(0, std::mem::size_of_val);
    for t in mesh.morph_targets() {
        n += std::mem::size_of_val(t.position_deltas.as_slice())
            + std::mem::size_of_val(t.normal_deltas.as_slice())
            + std::mem::size_of_val(t.tangent_deltas.as_slice());
    }
    n
}
fn stats(model: &Imported) -> (usize, usize, usize, usize, usize) {
    let mut unique = HashMap::new();
    let mut logical = 0;
    let mut draws = 0;
    let mut vertex_count = 0;
    for node in model.nodes.iter().flatten() {
        for binding in model.stage.node_bindings(*node) {
            let mesh = model.stage.meshes.get(binding.mesh).unwrap();
            let bytes = payload_bytes(mesh);
            logical += bytes;
            unique.entry(std::sync::Arc::as_ptr(mesh)).or_insert(bytes);
            draws += 1;
            vertex_count = mesh.vertices().len();
        }
    }
    (
        draws,
        unique.len(),
        logical,
        unique.values().sum(),
        vertex_count,
    )
}

fn main() {
    let one = fixture::glb(1, 64, 32);
    let many = fixture::glb(64, 64, 32);
    assert_eq!(tria::assets::load_glb(&one).unwrap().meshes.len(), 1);
    assert_eq!(tria::assets::load_glb(&many).unwrap().meshes.len(), 1);
    println!(
        "fixtures glb_one_bytes={} glb_many_bytes={} (1 source mesh each)",
        one.len(),
        many.len()
    );
    let mut models = [Imported::glb(&one).unwrap(), Imported::glb(&many).unwrap()];
    let mut samples = [Vec::new(), Vec::new()];
    for i in 0..7 {
        for j in if i % 2 == 0 { [0, 1] } else { [1, 0] } {
            let model = &mut models[j];
            model
                .motion
                .sample(&mut model.stage, 0, 0.50, Playback::Once)
                .unwrap();
            let begin = Instant::now();
            model
                .motion
                .sample_gpu(&mut model.stage, 0, 0.50, Playback::Once)
                .unwrap();
            let us = begin.elapsed().as_micros();
            let (draws, allocs, logical, unique, vertices) = stats(model);
            assert_eq!(model.stage.skin_palettes.len(), draws);
            assert_eq!(draws, if j == 0 { 1 } else { 64 });
            if i == 0 {
                println!(
                    "instances={draws} vertices_per_mesh={vertices} unique_rest_allocations={allocs} logical_payload_bytes={logical} unique_payload_bytes={unique} palettes={}",
                    model.stage.skin_palettes.len()
                );
            } else {
                samples[j].push(us);
            }
            std::hint::black_box(&model.stage);
        }
    }
    for (j, raw) in samples.iter().enumerate() {
        let mut sorted = raw.clone();
        sorted.sort_unstable();
        println!(
            "instances={} raw_us={raw:?} median_us={}",
            if j == 0 { 1 } else { 64 },
            (sorted[2] + sorted[3]) / 2
        );
    }
}
