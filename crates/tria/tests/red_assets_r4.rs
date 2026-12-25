//! R4 red-team witnesses retained as R5 regressions. All inputs are synthetic.
#![cfg(feature = "assets")]
use tria::{
    animation::{Clip, Interpolation, Track},
    export::GlbExport,
    prelude::*,
};
const RIBBON: &[u8] = include_bytes!("../../tria-assets/fixtures/ribbon.glb");

#[test]
fn clip_roundtrip_preserves_repeat_hold() {
    let mut stage = Stage::default();
    let node = stage.scene.add_root(Node::new("Marker")).unwrap();
    let track = Track::translation(
        node,
        vec![0., 1.],
        vec![Vec3::ZERO, Vec3::X],
        Interpolation::Linear,
    )
    .unwrap();
    let clip = Clip::new("Move then hold", vec![track])
        .unwrap()
        .with_duration(3.)
        .unwrap();
    let bytes = GlbExport::new(&stage).clip(&clip).to_bytes().unwrap();
    let mut model = Imported::glb(&bytes).unwrap();
    clip.apply(&mut stage.scene, 1.5, Playback::Repeat).unwrap();
    model
        .motion
        .sample(&mut model.stage, 0, 1.5, Playback::Repeat)
        .unwrap();
    let old = stage.scene.node(node).unwrap().transform().translation().x;
    let new = model
        .stage
        .scene
        .node(model.nodes[0].unwrap())
        .unwrap()
        .transform()
        .translation()
        .x;
    assert_eq!(
        (model.motion.clips().next().unwrap().1, new),
        (clip.duration(), old)
    );
}

#[test]
fn gpu_sampling_preserves_extra_draw_and_layer() {
    let mut model = Imported::glb(RIBBON).unwrap();
    let n = model.nodes[1].unwrap();
    let bind = model.stage.node_bindings(n)[0];
    model.stage.attach(n, bind.mesh, bind.material).unwrap(); // second, app-owned draw
    model.stage.set_node_layer_mask(n, 2);
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let layers: Vec<_> = model
        .stage
        .node_bindings(n)
        .iter()
        .map(|b| b.layer_mask)
        .collect();
    assert_eq!(layers, vec![2u32, 2]);
}

#[test]
fn failed_cpu_switch_preserves_active_gpu_bindings() {
    let mut model = Imported::glb(RIBBON).unwrap();
    let n = model.nodes[1].unwrap();
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    let before = (
        model.stage.node_bindings(n)[0].skin_index,
        model.stage.skin_palettes.len(),
        model.stage.node_morph_weights(n).map(<[f32]>::to_vec),
    );
    // A user-authored zero scale is a normal, reversible scene edit. CPU skinning
    // must report it cannot invert this transform, but must not commit a mode switch.
    model
        .stage
        .scene
        .node_mut(n)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::ZERO);
    let result = model
        .motion
        .sample(&mut model.stage, 0, 0.25, Playback::Once);
    assert!(result.is_err());
    let after = (
        model.stage.node_bindings(n)[0].skin_index,
        model.stage.skin_palettes.len(),
        model.stage.node_morph_weights(n).map(<[f32]>::to_vec),
    );
    assert_eq!(after, before);
}

#[test]
fn gltf_implicit_material_matches_empty_material() {
    fn factors(binding: &str) -> (f32, f32) {
        let document = format!(
            r#"{{"asset":{{"version":"2.0"}},"scenes":[{{"nodes":[0]}}],"nodes":[{{"mesh":0}}],"meshes":[{{"primitives":[{{"attributes":{{"POSITION":0}}{binding}}}]}}],"buffers":[{{"uri":"geo.bin","byteLength":36}}],"bufferViews":[{{"buffer":0,"byteLength":36}}],"accessors":[{{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}}],"materials":[{{}}]}}"#
        );
        let data: Vec<_> = [0.0f32, 0., 0., 1., 0., 0., 0., 1., 0.]
            .into_iter()
            .flat_map(f32::to_le_bytes)
            .collect();
        let model = Imported::gltf(&document, |_| Some(data.clone())).unwrap();
        let binding = model.stage.node_bindings(model.nodes[0].unwrap())[0];
        let m = model.stage.materials.get(binding.material).unwrap();
        (m.metallic, m.roughness)
    }
    // Khronos glTF 2.0 §3.9.6: unspecified material == a material with no properties.
    assert_eq!(factors(""), factors(r#","material":0"#));
}

const PNG_URI: &str = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAD0lEQVR4nGP4jwQYiOMAANuQL9FuRbCyAAAAAElFTkSuQmCC";

#[test]
fn optional_basis_uses_core_png_in_default_build() {
    // Khronos' dual-source example. Image inspection is lazy; the default
    // build has no KTX2 backend and need not even resolve the optional URI.
    let doc = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_texture_basisu"],"images":[{{"uri":"{PNG_URI}"}},{{"uri":"tile.ktx2"}}],"textures":[{{"source":0,"extensions":{{"KHR_texture_basisu":{{"source":1}}}}}},{{"source":0}}]}}"#
    );
    let a = tria::assets::load_gltf(doc.as_bytes()).unwrap();
    let control = a.decode_texture(1).unwrap();
    assert_eq!((control.width, control.height), (4, 4));
    if a.warnings
        .iter()
        .any(|w| w.contains("optional extension ignored"))
    {
        assert_eq!(
            a.textures[0].image, 0,
            "incapable reader must keep the core source"
        );
        assert_eq!(a.decode_texture(0).unwrap().pixels, control.pixels);
    } else {
        // Workspace builds may enable the optional decoder via feature unification.
        // In that build the supported extension can select the deferred KTX2 sidecar.
        assert_eq!(a.textures[0].image, 1);
    }
}

#[test]
fn uv1_selected_material_roundtrip_preserves_inactive_uv0() {
    let doc = format!(
        r#"{{"asset":{{"version":"2.0"}},"scenes":[{{"nodes":[0]}}],"scene":0,"nodes":[{{"mesh":0}}],"meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"TEXCOORD_0":1,"TEXCOORD_1":2}},"material":0}}]}}],"buffers":[{{"uri":"geo.bin","byteLength":84}}],"bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":24}},{{"buffer":0,"byteOffset":60,"byteLength":24}}],"accessors":[{{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}},{{"bufferView":1,"componentType":5126,"count":3,"type":"VEC2"}},{{"bufferView":2,"componentType":5126,"count":3,"type":"VEC2"}}],"materials":[{{"pbrMetallicRoughness":{{"baseColorTexture":{{"index":0,"texCoord":1}}}}}}],"textures":[{{"source":0}}],"images":[{{"uri":"{PNG_URI}"}}]}}"#
    );
    let data: Vec<_> = [
        0.0f32, 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 1., 0.25, 0.25, 0.75, 0.25,
        0.25, 0.75,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    let from =
        tria::assets::load_gltf_with(doc.as_bytes(), Default::default(), |_| Some(&data)).unwrap();
    let imported = Imported::from_asset(&from).unwrap();
    let mut stage = imported.stage;
    // A material used by a native mesh must still sample UV0, even when the
    // same material handle is shared with a mesh selecting authored UV1.
    let mat = stage.node_bindings(imported.nodes[0].unwrap())[0].material;
    let native = stage.meshes.insert(MeshData::plane(1., 1.).unwrap());
    let native_node = stage.scene.add_root(Node::new("Native UV0")).unwrap();
    stage.attach(native_node, native, mat).unwrap();
    let to = tria::assets::load_glb(&GlbExport::new(&stage).to_bytes().unwrap()).unwrap();
    assert_eq!(
        to.meshes[0].primitives[0].uv_sets.get(&1),
        from.meshes[0].primitives[0].uv_sets.get(&1)
    );
    assert_eq!(
        to.meshes[0].primitives[0].uv_sets.get(&0),
        from.meshes[0].primitives[0].uv_sets.get(&0)
    );
    let first = &to.meshes[0].primitives[0];
    let second = &to.meshes[1].primitives[0];
    assert_eq!(to.materials[first.material.unwrap()].uv_set(), 1);
    assert_eq!(to.materials[second.material.unwrap()].uv_set(), 0);
    assert_eq!(
        first
            .mesh
            .vertices()
            .iter()
            .map(|v| v.uv)
            .collect::<Vec<_>>(),
        *from.meshes[0].primitives[0].uv_sets.get(&1).unwrap()
    );
}

#[test]
fn extended_duration_holds_step_linear_and_cubic_without_changing_earlier_curve() {
    for mode in [
        Interpolation::Step,
        Interpolation::Linear,
        Interpolation::CubicSpline,
    ] {
        let mut stage = Stage::default();
        let node = stage.scene.add_root(Node::new("Animate")).unwrap();
        let values = if mode == Interpolation::CubicSpline {
            // Nonzero incoming and outgoing tangents. The final outgoing derivative
            // is unused until the duration is extended; it must not move the hold.
            vec![
                Vec3::ZERO,
                Vec3::ZERO,
                Vec3::Y,
                2. * Vec3::Y,
                Vec3::X,
                90. * Vec3::Z,
            ]
        } else {
            vec![Vec3::ZERO, Vec3::X]
        };
        let track = Track::translation(node, vec![0., 1.], values, mode).unwrap();
        let clip = Clip::new("Move then hold", vec![track])
            .unwrap()
            .with_duration(3.)
            .unwrap();
        let mut model =
            Imported::glb(&GlbExport::new(&stage).clip(&clip).to_bytes().unwrap()).unwrap();
        assert_eq!(model.motion.clips().next().unwrap().1, 3.);
        for playback in [Playback::Once, Playback::Repeat, Playback::PingPong] {
            for time in [
                -2.5f32, -0.5, 0., 0.125, 0.5, 0.99, 1., 1.5, 2.75, 3., 3.25, 4.75, 6.,
            ] {
                clip.apply(&mut stage.scene, time, playback).unwrap();
                model
                    .motion
                    .sample(&mut model.stage, 0, time, playback)
                    .unwrap();
                let old = stage.scene.node(node).unwrap().transform().translation();
                let new = model
                    .stage
                    .scene
                    .node(model.nodes[0].unwrap())
                    .unwrap()
                    .transform()
                    .translation();
                assert!(
                    (old - new).length() < 1e-5,
                    "{mode:?} {playback:?} at {time}: {old:?} vs {new:?}"
                );
            }
        }
    }
}

#[test]
fn mode_switch_preserves_distinct_draws_material_edits_and_external_palettes() {
    use tria::render::SkinPalette;
    let mut model = Imported::glb(RIBBON).unwrap();
    let n = model.nodes[1].unwrap();
    let external = SkinPalette::new(vec![Mat4::from_translation(Vec3::Y)]);
    let later = SkinPalette::new(vec![Mat4::from_translation(Vec3::X)]);
    model.stage.skin_palettes.push(external.clone());
    let extra = model.stage.meshes.insert(MeshData::plane(1., 1.).unwrap());
    let mat = model.stage.materials.insert(Material {
        base_color: [0.2, 0.4, 0.6, 1.0],
        ..Default::default()
    });
    // Replace the imported material and layer without disturbing deformation.
    let mut list = model.stage.node_bindings(n).to_vec();
    list[0].material = mat;
    list[0].layer_mask = 2;
    model.stage.restore_node_bindings(n, list).unwrap();
    model.stage.attach_skinned(n, extra, mat, Some(0)).unwrap();
    let before = model.stage.node_bindings(n).to_vec();
    for _ in 0..2 {
        model
            .motion
            .sample_gpu(&mut model.stage, 0, 0.2, Playback::Once)
            .unwrap();
        let bindings = model.stage.node_bindings(n);
        assert_eq!(bindings.len(), 2);
        assert_eq!(bindings[1], before[1]);
        assert_eq!(
            (
                bindings[0].mesh,
                bindings[0].material,
                bindings[0].layer_mask
            ),
            (before[0].mesh, mat, 2)
        );
        let slot = bindings[0].skin_index.unwrap();
        assert_ne!(slot, 0);
        assert_eq!(model.stage.skin_palettes[0], external);
        // Append a second external palette after our owned slot. Retiring it
        // must not shift or replace external palette indices.
        let appended = model.stage.skin_palettes.len() == 2;
        if appended {
            model.stage.skin_palettes.push(later.clone());
        }
        model
            .motion
            .sample(&mut model.stage, 0, 0.4, Playback::Once)
            .unwrap();
        assert_eq!(model.stage.node_bindings(n), before);
        assert_eq!(model.stage.skin_palettes[0], external);
        assert_eq!(model.stage.skin_palettes[2], later);
        assert!(model.stage.skin_palettes[1].matrices.is_empty());
    }
}

#[test]
fn failed_gpu_switch_preserves_cpu_mesh_and_bindings() {
    let mut model = Imported::glb(RIBBON).unwrap();
    let n = model.nodes[1].unwrap();
    model
        .motion
        .sample(&mut model.stage, 0, 0.75, Playback::Once)
        .unwrap();
    let list = model.stage.node_bindings(n).to_vec();
    let mesh = model.stage.meshes.get(list[0].mesh).unwrap().clone();
    model.stage.materials.remove(list[0].material).unwrap();
    assert!(
        model
            .motion
            .sample_gpu(&mut model.stage, 0, 0.1, Playback::Once)
            .is_err()
    );
    assert_eq!(model.stage.node_bindings(n), list);
    assert_eq!(model.stage.meshes.get(list[0].mesh).unwrap(), &mesh);
    assert!(model.stage.skin_palettes.is_empty());
    assert!(model.stage.node_morph_weights(n).is_none());
}

#[test]
fn inactive_uv_metadata_survives_skin_and_morph_baking() {
    let mut asset = tria::assets::load_glb(RIBBON).unwrap();
    let p = &mut asset.meshes[0].primitives[0];
    let n = p.mesh.vertices().len();
    let authored: Vec<_> = (0..n).map(|i| [i as f32 / n as f32, 0.25]).collect();
    p.mesh.set_source_uv0(Some(authored.clone())).unwrap();
    let mut model = Imported::from_asset(&asset).unwrap();
    let node = model.nodes[1].unwrap();
    let check = |stage: &Stage| {
        let binding = stage.node_bindings(node)[0];
        let mesh = stage.meshes.get(binding.mesh).unwrap();
        assert_eq!(mesh.source_uv0(), Some(authored.as_slice()));
    };
    check(&model.stage);
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    check(&model.stage);
    model
        .motion
        .sample_gpu(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    check(&model.stage);
    model.motion.refresh(&mut model.stage).unwrap();
    check(&model.stage);
}

#[test]
fn optional_avif_falls_back_to_core_png() {
    let json = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["EXT_texture_avif"],"images":[{{"uri":"{PNG_URI}"}},{{"uri":"unsupported.avif"}}],"textures":[{{"source":0,"extensions":{{"EXT_texture_avif":{{"source":1}}}}}}]}}"#
    );
    let a = tria::assets::load_gltf(json.as_bytes()).unwrap();
    assert_eq!(a.textures[0].image, 0);
    assert_eq!(a.decode_texture(0).unwrap().pixels.len(), 4 * 4 * 4);
}

#[test]
fn authored_uv_remapping_welding_transform_and_merge_are_explicit() {
    use tria::geometry::{Vertex, merge_meshes};
    let base = [
        Vertex {
            position: Vec3::ZERO,
            normal: Vec3::Z,
            uv: [0.25, 0.25],
        },
        Vertex {
            position: Vec3::X,
            normal: Vec3::Z,
            uv: [0.75, 0.25],
        },
        Vertex {
            position: Vec3::Y,
            normal: Vec3::Z,
            uv: [0.25, 0.75],
        },
    ];
    let mut mesh = MeshData::from_vertices([base, base].concat(), (0..6).collect()).unwrap();
    let authored = vec![[0., 0.], [1., 0.], [0., 1.], [0.5, 0.0], [1., 0.], [0., 1.]];
    mesh.set_source_uv0(Some(authored.clone())).unwrap();
    assert!(mesh.set_source_uv0(Some(vec![[0.; 2]])).is_err());
    assert!(mesh.set_source_uv0(Some(vec![[f32::NAN, 0.]; 6])).is_err());
    assert_eq!(mesh.source_uv0(), Some(authored.as_slice()));
    let welded = mesh.welded(0.).unwrap();
    assert_eq!(
        welded.vertices().len(),
        4,
        "inactive UV seam must prevent welding its two corners"
    );
    for (i, &index) in welded.indices().iter().enumerate() {
        assert_eq!(welded.source_uv0().unwrap()[index as usize], authored[i]);
    }
    let transformed = mesh.transformed(Mat4::from_translation(Vec3::Z)).unwrap();
    assert_eq!(transformed.source_uv0(), mesh.source_uv0());
    let merged = merge_meshes(&[&mesh, &transformed]).unwrap();
    assert_eq!(
        merged.source_uv0().unwrap(),
        [authored.clone(), authored.clone()].concat()
    );
    let ordinary = MeshData::from_vertices(base.to_vec(), vec![0, 1, 2]).unwrap();
    let mixed = merge_meshes(&[&mesh, &ordinary]).unwrap();
    assert!(
        mixed.source_uv0().is_none(),
        "mixed selection conventions collapse to sampling UVs"
    );
    assert!(mesh.wireframe().unwrap().source_uv0().is_none());
    assert!(
        tria::geometry::compute_smooth_normals(&mesh)
            .unwrap()
            .source_uv0()
            .is_none()
    );
}

#[cfg(feature = "lod")]
#[test]
fn source_uv_metadata_is_not_fabricated_after_lod_vertex_collapse() {
    let mut mesh = MeshData::uv_sphere(1., 12, 6).unwrap();
    let count = mesh.vertices().len();
    let authored: Vec<_> = (0..count).map(|i| [i as f32 / count as f32, 0.1]).collect();
    mesh.set_source_uv0(Some(authored.clone())).unwrap();
    let target = mesh.triangle_count() / 2;
    let grid = tria::lod::simplify_mesh_grid(&mesh, 1.).unwrap();
    assert!(grid.vertices().len() < mesh.vertices().len());
    assert!(grid.source_uv0().is_none());
    let qem = tria::lod::simplify_mesh_qem(&mesh, target).unwrap();
    assert!(qem.triangle_count() < mesh.triangle_count());
    assert!(qem.source_uv0().is_none());
    let unchanged = tria::lod::simplify_mesh_qem(&mesh, mesh.triangle_count()).unwrap();
    assert_eq!(unchanged.source_uv0(), Some(authored.as_slice()));
}
