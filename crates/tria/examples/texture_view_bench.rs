//! R8 benchmark witness: deterministic synthetic glTF using one atlas
//! under distinct sampler wrapping combinations.
#![cfg(feature = "assets")]
use std::{collections::HashMap, time::Instant};
use tria::{
    assets::{Asset, Limits, load_gltf_with},
    prelude::*,
    render::encode_png,
};

fn fixture(size: u32, variants: usize) -> (Asset, usize) {
    let pixels: Vec<u8> = (0..size)
        .flat_map(|y| {
            (0..size).flat_map(move |x| {
                [
                    (x * 17 + y * 31) as u8,
                    (x * 7 + y * 13) as u8,
                    (x ^ y) as u8,
                    255,
                ]
            })
        })
        .collect();
    let png = encode_png(size, size, &pixels).unwrap();
    let positions: Vec<_> = [
        0.0f32, 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    let wrap = [10497, 33071, 33648];
    let samplers = (0..variants)
        .map(|i| format!(r#"{{"wrapS":{},"wrapT":{}}}"#, wrap[i % 3], wrap[i / 3]))
        .collect::<Vec<_>>()
        .join(",");
    let textures = (0..variants)
        .map(|i| format!(r#"{{"source":0,"sampler":{i}}}"#))
        .collect::<Vec<_>>()
        .join(",");
    let materials = (0..variants)
        .map(|i| format!(r#"{{"pbrMetallicRoughness":{{"baseColorTexture":{{"index":{i}}}}}}}"#))
        .collect::<Vec<_>>()
        .join(",");
    let primitives = (0..variants)
        .map(|i| format!(r#"{{"attributes":{{"POSITION":0,"TEXCOORD_0":1}},"material":{i}}}"#))
        .collect::<Vec<_>>()
        .join(",");
    let doc = format!(
        r#"{{"asset":{{"version":"2.0"}},"scenes":[{{"nodes":[0]}}],"nodes":[{{"mesh":0}}],"meshes":[{{"primitives":[{primitives}]}}],"buffers":[{{"uri":"geo.bin","byteLength":60}}],"bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":24}}],"accessors":[{{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[0,0,0],"max":[1,1,0]}},{{"bufferView":1,"componentType":5126,"type":"VEC2","count":3}}],"images":[{{"uri":"atlas.png"}}],"samplers":[{samplers}],"textures":[{textures}],"materials":[{materials}]}}"#
    );
    let asset = load_gltf_with(doc.as_bytes(), Limits::default(), |uri| match uri {
        "atlas.png" => Some(png.as_slice()),
        "geo.bin" => Some(positions.as_slice()),
        _ => None,
    })
    .unwrap();
    (asset, png.len())
}

fn stats(model: &Imported) -> (usize, usize, usize, usize) {
    let node = model.nodes[0].unwrap();
    let mut unique = HashMap::new();
    let mut total = 0;
    for bind in model.stage.node_bindings(node) {
        let mat = model.stage.materials.get(bind.material).unwrap();
        let tex = mat.texture.as_ref().unwrap();
        let data = tex.rgba();
        total += data.len();
        unique.entry(data.as_ptr()).or_insert(data.len());
    }
    let views = model.stage.node_bindings(node).len();
    (views, unique.len(), total, unique.values().sum())
}
fn main() {
    let n = 1024;
    let (a, encoded) = fixture(n, 1);
    let (b, _) = fixture(n, 9);
    let mut samples = [Vec::new(), Vec::new()];
    for i in 0..7 {
        let order = if i % 2 == 0 {
            [(&a, 0), (&b, 1)]
        } else {
            [(&b, 1), (&a, 0)]
        };
        for (asset, j) in order {
            let start = Instant::now();
            let model =
                std::hint::black_box(Imported::from_asset(std::hint::black_box(asset)).unwrap());
            let us = start.elapsed().as_micros();
            if i == 0 {
                println!(
                    "views={} unique_level0_allocations={} logical_rgba_bytes={} unique_rgba_bytes={} png={} size={}x{}",
                    stats(&model).0,
                    stats(&model).1,
                    stats(&model).2,
                    stats(&model).3,
                    encoded,
                    n,
                    n
                );
            } else {
                samples[j].push(us);
            }
        }
    }
    for (i, raw) in samples.iter().enumerate() {
        let mut sorted = raw.clone();
        sorted.sort_unstable();
        println!(
            "views={} raw_us={raw:?} median_us={}",
            if i == 0 { 1 } else { 9 },
            (sorted[2] + sorted[3]) / 2
        );
    }
}
