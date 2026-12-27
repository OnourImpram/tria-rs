//! Copies in `EXT_mesh_gpu_instancing` read as a list look like those read as nodes, and the file
//! that they are written to again is the same.
#![cfg(feature = "assets")]
use tria::assets::{GltfCopies, GltfOptions, ParsedGltf, load_gltf_with_options};
use tria::{export::GlbExport, prelude::*};
use tria_render::InstanceSet;

fn read(file: &[u8], copies: GltfCopies) -> ParsedGltf {
    let mut options = GltfOptions::default();
    options.copies = copies;
    load_gltf_with_options(file, &options, |_| None).unwrap()
}

/// `count` boxes under a turned node below a stretched one, some mirrored, and one flattened.
fn grove(count: usize, mirrored: bool, colors: bool) -> Vec<u8> {
    let mut stage = Stage::default();
    let mesh = MeshData::cuboid(0.5, 0.8, 0.4).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        base_color: [0.9, 0.7, 0.5, 1.0],
        ..Material::default()
    });
    let mut ground = Node::new("ground");
    *ground.transform_mut() =
        Transform::new(Vec3::X * 0.1, Quat::IDENTITY, Vec3::new(1.2, 1.0, 0.8));
    let ground = stage.scene.add_root(ground).unwrap();
    let mut trees = Node::new("trees");
    let turn = Quat::from_axis_angle(Vec3::Y, 0.4).unwrap();
    *trees.transform_mut() = Transform::new(Vec3::ZERO, turn, Vec3::ONE);
    let trees = stage.scene.add_child(ground, trees).unwrap();
    stage.attach(trees, mesh, material).unwrap();
    let mut poses = Vec::new();
    for i in 0..count {
        let at = i as f32;
        let (x, y) = ((at * 0.7).sin() * 1.4, (at * 1.3).cos() * 1.1);
        let mirror = if mirrored && i % 5 == 3 { -0.7 } else { 0.7 };
        let flat = if i == 7 { 0.0 } else { 0.9 };
        poses.extend([x, y, -at * 0.01, 0.0, (at * 0.2).sin()]);
        poses.extend([0.0, (at * 0.2).cos(), mirror, 0.8, flat]);
    }
    let mut set = InstanceSet::from_transforms(&poses).unwrap();
    if colors {
        let paint = |i: usize| [1.0, i as f32 / count as f32, 0.25];
        let paint: Vec<_> = (0..count).map(paint).collect();
        set.set_colors(Some(&paint)).unwrap();
    }
    stage.set_node_instances(trees, Some(set)).unwrap();
    GlbExport::new(&stage).to_bytes().unwrap()
}

fn picture(stage: &Stage) -> Vec<u8> {
    let camera = PerspectiveCamera::new(Vec3::Z * 4.0, Vec3::ZERO, Vec3::Y, 0.9, 1.0, 0.1, 100.0);
    let camera = camera.unwrap();
    let (view, projection) = (
        camera.view_matrix().unwrap(),
        camera.projection_matrix().unwrap(),
    );
    let mut frame = stage
        .extract_with_camera(view, projection, camera.eye(), true)
        .unwrap();
    frame.lights = tria_render::LightingRig::default();
    let mut image = SoftwareFramebuffer::new(128, 128).unwrap();
    image.render(&frame).unwrap();
    image.pixels().concat()
}

#[test]
fn a_list_looks_like_the_nodes_and_is_written_again() {
    for colors in [false, true] {
        let file = grove(40, true, colors);
        let nodes = Imported::from_parsed_gltf(&read(&file, GltfCopies::Nodes)).unwrap();
        let list = Imported::from_parsed_gltf(&read(&file, GltfCopies::List)).unwrap();
        assert_eq!((nodes.stage.scene.len(), list.stage.scene.len()), (43, 3));
        let trees = list.nodes[1].unwrap();
        assert_eq!(list.stage.node_instances(trees).unwrap().len(), 40);
        let (a, b) = (picture(&nodes.stage), picture(&list.stage));
        let differ = a
            .iter()
            .zip(&b)
            .filter(|(a, b)| a.abs_diff(**b) > 1)
            .count();
        assert!(differ <= 8, "{differ} values differ");
        assert!(a.iter().any(|v| *v != a[0]));

        // Written again, the file has the same copies.
        let again = GlbExport::new(&list.stage).to_bytes().unwrap();
        let (file, again) = (
            read(&file, GltfCopies::List),
            read(&again, GltfCopies::List),
        );
        let ([a], [b]) = (file.copy_lists(), again.copy_lists()) else {
            panic!("one list each");
        };
        assert_eq!((a.node(), a.colors()), (b.node(), b.colors()));
        assert_eq!(a.colors().is_some(), colors);
        assert_eq!(a.transforms().len(), b.transforms().len());
        let near = |(a, b): (&f32, &f32)| (a - b).abs() < 1e-6;
        assert!(a.transforms().iter().zip(b.transforms()).all(near));
    }
}

#[test]
fn ten_thousand_copies_are_one_node_and_one_draw() {
    let file = grove(10_000, false, false);
    let parsed = read(&file, GltfCopies::List);
    assert_eq!(parsed.asset().nodes.len(), 3);
    let [copies] = parsed.copy_lists() else {
        panic!("{} lists", parsed.copy_lists().len());
    };
    assert_eq!((copies.node(), copies.transforms().len()), (1, 100_000));
    assert!(copies.colors().is_none());
    let stage = Imported::from_parsed_gltf(&parsed).unwrap().stage;
    let camera = PerspectiveCamera::new(Vec3::Z * 9.0, Vec3::ZERO, Vec3::Y, 0.9, 1.0, 0.1, 999.0);
    let camera = camera.unwrap();
    let (view, projection) = (
        camera.view_matrix().unwrap(),
        camera.projection_matrix().unwrap(),
    );
    let frame = stage
        .extract_instanced(view, projection, camera.eye(), true)
        .unwrap();
    assert_eq!((frame.instance_batches.len(), frame.draws.len()), (1, 0));

    // The usual reading has nodes and no lists.
    let parsed = read(&file, GltfCopies::Nodes);
    assert_eq!(parsed.asset().nodes.len(), 10_003);
    assert!(parsed.copy_lists().is_empty());
}

#[test]
fn a_list_keeps_the_weights_and_their_animation_at_the_node() {
    // The file of `r34_instanced_shared_morph.rs`: two copies that share one animated weight.
    let source = include_str!("r34_instanced_shared_morph.rs");
    let from = source.find("r#\"").unwrap() + 3;
    let file = &source[from..from + source[from..].find("\"#").unwrap()];
    let pose = |copies| {
        let mut model = Imported::from_parsed_gltf(&read(file.as_bytes(), copies)).unwrap();
        let rest = picture(&model.stage);
        model
            .motion
            .sample(&mut model.stage, 0, 1.0, Playback::Once)
            .unwrap();
        let posed = picture(&model.stage);
        assert_ne!(rest, posed);
        (model.stage.scene.len(), posed)
    };
    let (nodes, list) = (pose(GltfCopies::Nodes), pose(GltfCopies::List));
    assert_eq!((nodes.0, list.0), (4, 2));
    let differ = nodes
        .1
        .iter()
        .zip(&list.1)
        .filter(|(a, b)| a.abs_diff(**b) > 1);
    assert!(differ.count() <= 8);
}

#[test]
fn copies_in_a_list_count_as_much_as_nodes_against_the_limit() {
    // Each copy of a mesh with 26 parts is 26 things to draw: 520,000 in all.
    let file = grove(20_000, false, false);
    let word = |at: usize| u32::from_le_bytes(file[at..at + 4].try_into().unwrap()) as usize;
    let end = 20 + word(12);
    let json = std::str::from_utf8(&file[20..end]).unwrap();
    let from = json.find("\"primitives\":[").unwrap() + 14;
    let part = &json[from..from + json[from..].find("}]").unwrap() + 1];
    let load = |parts: usize| {
        let parts = vec![part; parts].join(",");
        let mut json = json.replace(part, &parts);
        json.push_str(&" ".repeat(json.len().next_multiple_of(4) - json.len()));
        let mut file: Vec<u8> = [&file[..12], &(json.len() as u32).to_le_bytes(), b"JSON"]
            .concat()
            .into_iter()
            .chain(json.bytes())
            .chain(file[end..].iter().copied())
            .collect();
        let length = file.len() as u32;
        file[8..12].copy_from_slice(&length.to_le_bytes());
        [GltfCopies::Nodes, GltfCopies::List]
            .map(|copies| Imported::from_parsed_gltf(&read(&file, copies)).err())
    };
    assert!(load(25).iter().all(Option::is_none));
    for error in load(26) {
        assert!(error.unwrap().to_string().contains("primitive instances"));
    }
}
