//! Additional independent sparse-accessor and multi-group metadata controls.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, AssetError, Limits},
    prelude::*,
};

const JSON: &[u8] = br#"{"asset":{"version":"2.0"},
 "extensionsUsed":["EXT_mesh_gpu_instancing"],"extensionsRequired":["EXT_mesh_gpu_instancing"],
 "buffers":[{"uri":"tints.bin","byteLength":76}],
 "bufferViews":[{"buffer":0,"byteLength":36},
 {"buffer":0,"byteOffset":36,"byteLength":3},{"buffer":0,"byteOffset":40,"byteLength":36}],
 "accessors":[{"bufferView":0,"type":"VEC3","componentType":5126,"count":3,"min":[0,0,0],"max":[1,1,0]},
 {"type":"VEC3","componentType":5126,"count":3,"sparse":{"count":3,
 "indices":{"bufferView":1,"componentType":5121},"values":{"bufferView":2}}}],
 "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[0.5,0.25,0.75,0.5]}}],
 "meshes":[{"primitives":[{"attributes":{"POSITION":0},"material":0}]},
 {"primitives":[{"attributes":{"POSITION":0},"material":0,"mode":0}]}],
 "nodes":[{"mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"_COLOR_0":1}}}},
 {"mesh":0},
 {"mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"_COLOR_0":1}}}},
 {"mesh":1,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"_COLOR_0":1}}}}],
 "scenes":[{"nodes":[0,1,2,3]}]}"#;

#[test]
fn r48_sparse_color_metadata_is_ordinal_bounded_and_aliased() {
    let mut wire = [[0_f32, 0., 0.], [1., 0., 0.], [0., 1., 0.]]
        .into_iter()
        .flatten()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    wire.extend([0, 1, 2, 0]);
    wire.extend(
        [[1_f32, -0., 0.], [1., 1., 1.], [1., 0., 0.]]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    assert_eq!(wire.len(), 76);
    let load = |max_samples| {
        assets::load_gltf_with_sampler_filters(
            JSON,
            Limits {
                max_samples,
                ..Limits::default()
            },
            |uri| {
                assert_eq!(uri, "tints.bin");
                Some(wire.as_slice().into())
            },
        )
    };
    let parsed = load(6).unwrap();
    assert!(matches!(
        load(5),
        Err(AssetError::Limit("instance color samples"))
    ));
    assert_eq!(parsed.asset().nodes.len(), 13);
    for ordinal in 0..13 {
        let expected = match ordinal {
            4 | 6 | 7 | 9 => Some([1., 0., 0.]),
            _ => None,
        };
        assert_eq!(
            parsed.instance_color(ordinal),
            expected,
            "ordinal {ordinal}"
        );
        if let Some(color) = parsed.instance_color(ordinal) {
            assert_eq!(color[1].to_bits(), 0);
        }
    }
    assert_eq!(parsed.instance_color(usize::MAX), None);
    let imported = Imported::from_parsed_gltf(&parsed).unwrap();
    let material = |ordinal: usize| {
        imported
            .stage
            .node_bindings(imported.nodes[ordinal].unwrap())[0]
            .material
    };
    let red = material(4);
    let white = material(1);
    assert_ne!(red, white);
    for ordinal in [6, 7, 9] {
        assert_eq!(material(ordinal), red);
    }
    for ordinal in [5, 8, 10, 11, 12] {
        assert_eq!(material(ordinal), white);
    }
    assert_eq!(imported.stage.materials.len(), 2);
    assert_eq!(imported.stage.meshes.len(), 2);
    assert_eq!(
        imported
            .warnings
            .iter()
            .filter(|w| w.contains("custom instance attributes ignored"))
            .count(),
        1
    );
    println!(
        "R48_COLOR_METADATA groups=2 samples=6 red_aliases=4 canonical_zero=true points_ignored=3 geometry=2"
    );
}
