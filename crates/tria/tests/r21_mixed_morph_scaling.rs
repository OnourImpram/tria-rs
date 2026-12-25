//! Original bounded grid fixture for measuring omitted vs explicit zero targets.
//! No real asset, network access, adapter or unbounded allocation is involved.
#![cfg(feature = "assets")]

use std::{collections::HashSet, hint::black_box, mem::size_of_val, sync::Arc, time::Instant};
use tria::{assets, prelude::*};

const TARGETS: usize = 16;

fn fixture(side: usize, padded: bool) -> Vec<u8> {
    assert!(side.is_power_of_two() && side <= 128);
    let width = side + 1;
    let vertices = width * width;
    let indices = 6 * side * side;
    let mut bin = Vec::new();
    let append = |data: &mut Vec<u8>, values: &[f32]| {
        data.extend(values.iter().flat_map(|v| v.to_le_bytes()));
    };
    let mut views = Vec::new();
    let view = |views: &mut Vec<String>, start: usize, end: usize, target: Option<u32>| {
        let extra = target.map_or_else(String::new, |t| format!(r#","target":{t}"#));
        views.push(format!(
            r#"{{"buffer":0,"byteOffset":{start},"byteLength":{}{extra}}}"#,
            end - start
        ));
    };
    let mut start = 0;
    for row in 0..width {
        for col in 0..width {
            append(
                &mut bin,
                &[
                    -1.0 + 0.875 * col as f32 / side as f32,
                    -0.75 + 1.5 * row as f32 / side as f32,
                    0.25,
                ],
            );
        }
    }
    view(&mut views, start, bin.len(), Some(34962));
    start = bin.len();
    for _ in 0..vertices {
        append(&mut bin, &[0., 0., 1.]);
    }
    view(&mut views, start, bin.len(), Some(34962));
    start = bin.len();
    for row in 0..side {
        for col in 0..side {
            let i = row * width + col;
            for index in [i, i + 1, i + width + 1, i, i + width + 1, i + width] {
                bin.extend((index as u16).to_le_bytes());
            }
        }
    }
    view(&mut views, start, bin.len(), Some(34963));
    start = bin.len();
    append(
        &mut bin,
        &[0.125, -0.5, 0.25, 0.875, -0.5, 0.25, 0.5, 0.5, 0.25],
    );
    view(&mut views, start, bin.len(), Some(34962));
    start = bin.len();
    append(&mut bin, &[0., 0., 0., 0., 0., 0., 0., 0.25, 0.]);
    view(&mut views, start, bin.len(), Some(34962));
    start = bin.len();
    append(&mut bin, &[0., 1.]);
    view(&mut views, start, bin.len(), None);
    start = bin.len();
    let mut weights = [0.; 2 * TARGETS];
    weights[TARGETS] = 1.;
    append(&mut bin, &weights);
    view(&mut views, start, bin.len(), None);
    let views = views.join(",");

    let static_targets = if padded {
        format!(
            r#","targets":[{}]"#,
            [r#"{"POSITION":7}"#; TARGETS].join(",")
        )
    } else {
        String::new()
    };
    let dynamic_targets = [r#"{"POSITION":4}"#; TARGETS].join(",");
    let zero = if padded {
        format!(
            r#",{{"type":"VEC3","componentType":5126,"count":{vertices},"min":[0,0,0],"max":[0,0,0]}}"#
        )
    } else {
        String::new()
    };
    let json = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_unlit"],
          "buffers":[{{"byteLength":{}}}],"bufferViews":[{views}],
          "accessors":[
            {{"bufferView":0,"componentType":5126,"count":{vertices},"type":"VEC3","min":[-1,-0.75,0.25],"max":[-0.125,0.75,0.25]}},
            {{"bufferView":1,"componentType":5126,"count":{vertices},"type":"VEC3"}},
            {{"bufferView":2,"componentType":5123,"count":{indices},"type":"SCALAR"}},
            {{"bufferView":3,"componentType":5126,"count":3,"type":"VEC3","min":[0.125,-0.5,0.25],"max":[0.875,0.5,0.25]}},
            {{"bufferView":4,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,0.25,0]}},
            {{"bufferView":5,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]}},
            {{"bufferView":6,"componentType":5126,"count":{},"type":"SCALAR"}}{zero}],
          "materials":[
            {{"extensions":{{"KHR_materials_unlit":{{}}}},"doubleSided":true,"pbrMetallicRoughness":{{"baseColorFactor":[0,1,0,1]}}}},
            {{"extensions":{{"KHR_materials_unlit":{{}}}},"doubleSided":true,"pbrMetallicRoughness":{{"baseColorFactor":[1,0,0,1]}}}}],
          "meshes":[{{"primitives":[
            {{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":0{static_targets}}},
            {{"attributes":{{"POSITION":3}},"material":1,"targets":[{dynamic_targets}]}}]}}],
          "nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0,
          "animations":[{{"name":"Single moving tip","samplers":[{{"input":5,"output":6}}],
            "channels":[{{"sampler":0,"target":{{"node":0,"path":"weights"}}}}]}}]}}"#,
        bin.len(),
        2 * TARGETS,
    );
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
    glb.extend((json.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend((bin.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    glb
}

fn binary(glb: &[u8]) -> &[u8] {
    let json = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    &glb[28 + json..]
}

/// Sum unique retained POSITION deltas, not allocator overhead/RSS. The
/// low-level Primitive and MeshData each maintain their own public stream.
fn retained_asset_delta_bytes(asset: &assets::Asset) -> usize {
    let mut seen = HashSet::<*const u8>::new();
    let mut bytes = 0;
    for p in asset.meshes.iter().flat_map(|m| &m.primitives) {
        for target in &p.morph_targets {
            if let Some(delta) = &target.positions
                && !delta.is_empty()
                && seen.insert(delta.as_ptr().cast())
            {
                bytes += size_of_val(delta.as_slice());
            }
        }
        for target in p.mesh.morph_targets() {
            let delta = &target.position_deltas;
            if !delta.is_empty() && seen.insert(delta.as_ptr().cast()) {
                bytes += size_of_val(delta.as_slice());
            }
        }
    }
    bytes
}

/// Stage CPU rest mesh storage after the GPU-rest transition, not GPU
/// buffers or the Motion object's internal source snapshots.
fn retained_stage_delta_bytes(model: &Imported) -> usize {
    let mut seen = HashSet::<*const u8>::new();
    model
        .stage
        .node_bindings(model.nodes[0].unwrap())
        .iter()
        .flat_map(|binding| {
            model
                .stage
                .meshes
                .get(binding.mesh)
                .unwrap()
                .morph_targets()
        })
        .map(|target| &target.position_deltas)
        .filter(|delta| !delta.is_empty() && seen.insert(delta.as_ptr().cast()))
        .map(|delta| size_of_val(delta.as_slice()))
        .sum()
}

fn render(model: &Imported) -> SoftwareFramebuffer {
    let mut frame = model.stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
    frame.clear = [0.; 4];
    let mut image = SoftwareFramebuffer::new(96, 72).unwrap();
    image.render(&frame).unwrap();
    image
}

fn limits(side: usize, padded: bool) -> assets::Limits {
    let vertices = (side + 1).pow(2);
    assets::Limits {
        max_vertices: vertices + 3,
        max_indices: 6 * side * side + 3,
        max_samples: 3 * TARGETS + 2 + 2 * TARGETS + if padded { TARGETS * vertices } else { 0 },
        ..Default::default()
    }
}

fn checked_load(bytes: &[u8], limit: assets::Limits) -> assets::Asset {
    let asset = assets::load_gltf_with(bytes, limit, |_| None).unwrap();
    let tight = assets::Limits {
        max_samples: limit.max_samples - 1,
        ..limit
    };
    assert!(matches!(
        assets::load_gltf_with(bytes, tight, |_| None),
        Err(assets::AssetError::Limit(_))
    ));
    asset
}

fn storage_and_pixels(side: usize) {
    let omitted = fixture(side, false);
    let padded = fixture(side, true);
    assert_eq!(binary(&omitted), binary(&padded), "no extra BIN bytes");
    let lo = limits(side, false);
    let lp = limits(side, true);
    let a = checked_load(&omitted, lo);
    let b = checked_load(&padded, lp);
    let vertices = (side + 1).pow(2);
    let static_samples = vertices * TARGETS;
    assert_eq!(lp.max_samples - lo.max_samples, static_samples);
    assert!(a.meshes[0].primitives[0].morph_targets.is_empty());
    assert_eq!(b.meshes[0].primitives[0].morph_targets.len(), TARGETS);
    assert_eq!(a.meshes[0].primitives[0].mesh.vertices().len(), vertices);
    let src_a = retained_asset_delta_bytes(&a);
    let src_b = retained_asset_delta_bytes(&b);
    assert_eq!(src_a, 3 * TARGETS * 2 * 12);
    assert_eq!(src_b - src_a, static_samples * 2 * 12);
    let mut m = Imported::from_asset(&a).unwrap();
    let mut n = Imported::from_asset(&b).unwrap();
    let static_a = m.stage.node_bindings(m.nodes[0].unwrap())[0].mesh;
    let static_b = n.stage.node_bindings(n.nodes[0].unwrap())[0].mesh;
    let initial_a = m.stage.meshes.get(static_a).unwrap().clone();
    let initial_b = n.stage.meshes.get(static_b).unwrap().clone();
    for t in [0., 0.5, 1.] {
        m.motion.sample(&mut m.stage, 0, t, Playback::Once).unwrap();
        n.motion.sample(&mut n.stage, 0, t, Playback::Once).unwrap();
        let a = render(&m);
        let b = render(&n);
        assert!(a == b, "CPU baked pose {t}");
        assert!(a.pixels().contains(&[0, 255, 0, 255]));
        assert!(a.pixels().contains(&[255, 0, 0, 255]));
        assert!(Arc::ptr_eq(
            &initial_a,
            m.stage.meshes.get(static_a).unwrap()
        ));
        assert!(!Arc::ptr_eq(
            &initial_b,
            n.stage.meshes.get(static_b).unwrap()
        ));
        m.motion
            .sample_gpu(&mut m.stage, 0, t, Playback::Once)
            .unwrap();
        n.motion
            .sample_gpu(&mut n.stage, 0, t, Playback::Once)
            .unwrap();
        assert!(a == render(&m), "omitted rest pose {t}");
        assert!(b == render(&n), "padded rest pose {t}");
    }
    let stage_a = retained_stage_delta_bytes(&m);
    let stage_b = retained_stage_delta_bytes(&n);
    assert_eq!(stage_a, 3 * TARGETS * 12);
    assert_eq!(stage_b - stage_a, static_samples * 12);
    println!(
        "R21 side={side} static_vertices={vertices} targets={TARGETS}          source_bytes={}/{} bin_bytes={} samples={}/{}          source_delta_bytes={src_a}/{src_b} stage_rest_delta_bytes={stage_a}/{stage_b}          semantic=exact",
        omitted.len(),
        padded.len(),
        binary(&omitted).len(),
        lo.max_samples,
        lp.max_samples,
    );
}

#[test]
fn mixed_primitive_zero_omission_saves_declared_samples_and_retained_arrays() {
    storage_and_pixels(64);
}

/// One independent parse and stage, followed by first CPU bake and GPU-rest
/// switch. Timings are strictly for this fixture/build/host.
fn measure(bytes: &[u8]) -> [u128; 4] {
    let start = Instant::now();
    let asset = assets::load_glb(black_box(bytes)).unwrap();
    let parse = start.elapsed().as_micros();
    let start = Instant::now();
    let mut model = Imported::from_asset(&asset).unwrap();
    let stage = start.elapsed().as_micros();
    let start = Instant::now();
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let cpu = start.elapsed().as_micros();
    let start = Instant::now();
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let gpu_rest = start.elapsed().as_micros();
    black_box(retained_stage_delta_bytes(&model));
    [parse, stage, cpu, gpu_rest]
}

fn median(values: &[[u128; 4]]) -> [u128; 4] {
    std::array::from_fn(|i| {
        let mut times: Vec<_> = values.iter().map(|v| v[i]).collect();
        times.sort_unstable();
        times[times.len() / 2]
    })
}

#[test]
#[ignore = "bounded fixture-specific timing benchmark; run explicitly in release mode"]
fn scale_mixed_morph_omission() {
    for side in [64, 128] {
        storage_and_pixels(side);
        let omitted = fixture(side, false);
        let padded = fixture(side, true);
        black_box(measure(&omitted));
        black_box(measure(&padded));
        let (mut a, mut b) = (Vec::new(), Vec::new());
        for i in 0..7 {
            if i % 2 == 0 {
                a.push(measure(&omitted));
                b.push(measure(&padded));
            } else {
                b.push(measure(&padded));
                a.push(measure(&omitted));
            }
        }
        println!(
            "R21 side={side} timings_us=parse,stage,cpu,gpu_rest              omitted_median={:?} padded_median={:?} omitted_raw={a:?} padded_raw={b:?}",
            median(&a),
            median(&b),
        );
    }
}
