//! Shared skinned bindings retain exact broad local bounds, order, shadow
//! fit and actual images; only repeated extraction work is timed.
use std::{
    hash::{Hash, Hasher},
    hint::black_box,
    time::Instant,
};
use tria_geometry::{Aabb, MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SkinPalette, SoftwareFramebuffer, Stage};
use tria_scene::{Node, NodeId};

fn skinned_mesh(size: f32, morph: bool) -> MeshData {
    let mesh = MeshData::plane(size, size).unwrap();
    let n = mesh.vertices().len();
    let mut mesh = mesh
        .with_skinning(vec![[0; 4]; n], vec![[1., 0., 0., 0.]; n])
        .unwrap();
    if morph {
        mesh.set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[2., 0., 0.]; n],
            ..Default::default()
        }])
        .unwrap();
    }
    mesh
}
fn palette(len: usize, shift: f32) -> SkinPalette {
    SkinPalette::new(vec![Mat4::from_translation(Vec3::X * shift); len])
}
fn unknown_palette(len: usize) -> SkinPalette {
    let mut p = palette(len, 0.);
    p.matrices[len - 1].elements[3] = 0.01; // finite, not affine; broad extent unknown
    p
}
fn snapshot(stage: &Stage, cull: bool) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z, cull).unwrap();
    f.clear = [0., 0., 0., 1.];
    f.validate().unwrap();
    f
}
fn render(f: &Frame) -> SoftwareFramebuffer {
    let mut im = SoftwareFramebuffer::new(128, 96).unwrap();
    im.render(f).unwrap();
    im
}
fn draw_eq(a: &Draw, b: &Draw) {
    assert_eq!(a.mesh, b.mesh);
    assert_eq!(a.model, b.model);
    assert_eq!(a.prev_model, b.prev_model);
    assert_eq!(a.normal, b.normal);
    assert_eq!(a.skin_index, b.skin_index);
    assert_eq!(a.morph_weights, b.morph_weights);
    assert_eq!(a.layer_mask, b.layer_mask);
    assert_eq!(a.selected, b.selected);
    assert_eq!(a.shadows, b.shadows);
    assert_eq!(a.material.base_color, b.material.base_color);
}
fn exact_frames(a: &Frame, b: &Frame, anodes: &[NodeId], bnodes: &[NodeId]) {
    assert_eq!(a.draws.len(), b.draws.len());
    assert_eq!(a.shadow_casters.len(), b.shadow_casters.len());
    for (a, b) in a
        .draws
        .iter()
        .zip(&b.draws)
        .chain(a.shadow_casters.iter().zip(&b.shadow_casters))
    {
        assert_eq!(
            anodes.iter().position(|&id| id == a.node),
            bnodes.iter().position(|&id| id == b.node),
            "same fixture ordinal and draw order"
        );
        draw_eq(a, b);
    }
    assert_eq!(a.caster_bounds, b.caster_bounds);
    assert_eq!(a.shadow_bounds(), b.shadow_bounds());
    assert_eq!(a.skin_palettes, b.skin_palettes);
    assert!(
        render(a) == render(b),
        "entire software color/depth image must remain exact"
    );
}

#[derive(Clone, Copy, Debug)]
enum Work {
    Shared(usize),
    Unique,
    Morph,
    Unknown,
    Static,
}
fn fixture(n: usize, work: Work, mixed: bool) -> (Stage, Vec<NodeId>) {
    let mut s = Stage::default();
    let static_mesh = matches!(work, Work::Static);
    let template = if static_mesh {
        MeshData::plane(0.07, 0.07).unwrap()
    } else {
        skinned_mesh(0.07, mixed || matches!(work, Work::Morph))
    };
    if !static_mesh {
        s.skin_palettes.push(match work {
            Work::Unknown => unknown_palette(256),
            Work::Shared(len) => palette(len, 0.02),
            _ => palette(256, 0.02),
        });
    }
    let shared = s.meshes.insert(template.clone());
    let opaque = s.materials.insert(Material {
        unlit: true,
        base_color: [1., 0., 0., 1.],
        ..Default::default()
    });
    let transparent = s.materials.insert(Material {
        unlit: true,
        base_color: [0., 0., 1., 0.5],
        ..Default::default()
    });
    let side = (n as f32).sqrt().ceil() as usize;
    let coord = |i: usize| {
        if side <= 1 {
            0.
        } else {
            2.4 * (i as f32 / (side - 1) as f32) - 1.2
        }
    };
    let mut nodes = Vec::new();
    for i in 0..n {
        let mesh = if matches!(work, Work::Unique) {
            s.meshes.insert(template.clone())
        } else {
            shared
        };
        let mut node = Node::new("shared pose");
        node.transform_mut().set_translation(Vec3::new(
            coord(i % side),
            coord(i / side),
            0.4 + i as f32 / n as f32 * 0.1,
        ));
        let node = s.scene.add_root(node).unwrap();
        nodes.push(node);
        let blended = mixed && i % 3 == 0;
        s.attach_skinned(
            node,
            mesh,
            if blended { transparent } else { opaque },
            (!static_mesh).then_some(0),
        )
        .unwrap();
        s.set_node_shadows(
            node,
            NodeShadows {
                cast: mixed && !blended,
                receive: mixed,
            },
        )
        .unwrap();
        if matches!(work, Work::Morph) {
            s.set_node_morph_weights(node, vec![0.]);
        }
    }
    (s, nodes)
}

#[test]
fn shared_pose_culling_and_shadows_match_unique_resources_after_live_edits() {
    let (mut shared, ns) = fixture(36, Work::Shared(256), true);
    let (mut unique, nu) = fixture(36, Work::Unique, true);
    let check = |a: &Stage, b: &Stage| {
        for _ in 0..3 {
            // cold, settling, warm
            for cull in [false, true] {
                exact_frames(&snapshot(a, cull), &snapshot(b, cull), &ns, &nu);
            }
        }
    };
    check(&shared, &unique);
    let before = render(&snapshot(&shared, true));
    // Public palette edits do not increment Stage's settled revision. Keep
    // broad bounds exact, including a far unused transform for shadow fitting.
    for stage in [&mut shared, &mut unique] {
        stage.skin_palettes[0] = palette(256, 0.8);
        stage.skin_palettes[0].matrices[255] = Mat4::from_translation(Vec3::X * 2.0);
    }
    check(&shared, &unique);
    assert!(
        render(&snapshot(&shared, true)) != before,
        "pose edit must really move pixels"
    );
    for (stage, nodes) in [(&mut shared, &ns), (&mut unique, &nu)] {
        stage
            .scene
            .node_mut(nodes[0])
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::new(-0.7, 0., 0.4));
        stage.set_node_morph_weights(nodes[1], vec![0.5]);
        stage.set_node_morph_weights(nodes[2], vec![0.]);
    }
    check(&shared, &unique);
    for (stage, nodes) in [(&mut shared, &ns), (&mut unique, &nu)] {
        stage.set_node_morph_weights(nodes[1], vec![]);
        stage.set_node_morph_weights(nodes[2], vec![]);
    }
    check(&shared, &unique);
}

#[test]
fn different_palettes_morphs_and_unknown_bounds_never_alias_shared_memo() {
    fn make(unique: bool) -> (Stage, Vec<NodeId>) {
        let mut s = Stage::default();
        let template = skinned_mesh(0.2, true);
        let shared = s.meshes.insert(template.clone());
        s.skin_palettes = vec![
            palette(8, 0.),
            unknown_palette(8),
            palette(8, 2.),
            palette(8, 0.),
        ];
        // An inactive but far transform must still contribute to the broad
        // culling bound. Active-only shrinking is explicitly not this change.
        s.skin_palettes[3].matrices[7] = Mat4::from_translation(Vec3::X * 2.0);
        let material = s.materials.insert(Material {
            unlit: true,
            base_color: [1., 0., 0., 1.],
            ..Default::default()
        });
        let mut ids = Vec::new();
        for (x, skin, weight) in [
            (2.4, 0, None),
            (2.4, 0, None),
            (2.4, 1, None),
            (2.4, 1, None),
            (-2.4, 2, None),
            (-2.4, 2, None),
            (2.4, 0, None),
            (-2.4, 0, Some(1.)),
            (-2.4, 0, Some(0.)),
            (-2.4, 0, None),
            (0.4, 0, None),
            (-2.4, 3, None),
            (-2.4, 3, None),
        ] {
            let mesh = if unique {
                s.meshes.insert(template.clone())
            } else {
                shared
            };
            let mut node = Node::new("palette/morph edge");
            node.transform_mut().set_translation(Vec3::new(x, 0., 0.4));
            let id = s.scene.add_root(node).unwrap();
            ids.push(id);
            s.attach_skinned(id, mesh, material, Some(skin)).unwrap();
            s.set_node_shadows(
                id,
                NodeShadows {
                    cast: false,
                    receive: false,
                },
            )
            .unwrap();
            if let Some(w) = weight {
                s.set_node_morph_weights(id, vec![w]);
            }
        }
        (s, ids)
    }
    let (a, ids) = make(false);
    let (b, ids_b) = make(true);
    for _ in 0..3 {
        for cull in [false, true] {
            let a = snapshot(&a, cull);
            let b = snapshot(&b, cull);
            exact_frames(&a, &b, &ids, &ids_b);
            let wanted = if cull {
                vec![2, 3, 4, 5, 7, 10, 11, 12]
            } else {
                (0..ids.len()).collect()
            };
            assert_eq!(a.draws.len(), wanted.len());
            for i in wanted {
                assert!(a.draws.iter().any(|d| d.node == ids[i]));
            }
        }
    }
}

fn digest(f: &Frame, im: &SoftwareFramebuffer) -> u64 {
    let mut h = std::collections::hash_map::DefaultHasher::new();
    f.draws.len().hash(&mut h);
    f.shadow_casters.len().hash(&mut h);
    for d in f.draws.iter().chain(&f.shadow_casters) {
        d.model.elements.map(f32::to_bits).hash(&mut h);
        d.normal.elements.map(f32::to_bits).hash(&mut h);
        d.skin_index.hash(&mut h);
        d.morph_weights
            .iter()
            .map(|&v| v.to_bits())
            .for_each(|b| b.hash(&mut h));
    }
    let bounds = |b: Option<Aabb>| {
        b.map(|b| {
            [
                b.min().to_array().map(f32::to_bits),
                b.max().to_array().map(f32::to_bits),
            ]
        })
    };
    bounds(f.caster_bounds).hash(&mut h);
    im.pixels().hash(&mut h);
    im.depth()
        .iter()
        .map(|&v| v.to_bits())
        .for_each(|b| b.hash(&mut h));
    h.finish()
}
fn timed(s: &Stage, iterations: usize) -> u128 {
    let start = Instant::now();
    for _ in 0..iterations {
        black_box(s.extract(Mat4::IDENTITY, Vec3::Z, true).unwrap());
    }
    start.elapsed().as_nanos() / iterations as u128
}
#[test]
#[ignore = "local optimized timing only, no CI time assertions"]
fn shared_pose_extraction_workload() {
    for n in [1, 64, 512, 1024] {
        let mut modes = vec![Work::Shared(1), Work::Shared(256)];
        if n == 1024 {
            modes.extend([Work::Unique, Work::Morph, Work::Unknown, Work::Static]);
        }
        let stages = modes
            .iter()
            .map(|&m| fixture(n, m, false).0)
            .collect::<Vec<_>>();
        for s in &stages {
            for _ in 0..5 {
                black_box(s.extract(Mat4::IDENTITY, Vec3::Z, true).unwrap());
            }
        }
        // Identical color/depth and actual visible world draw order for the
        // one-joint and repeated identical 256-joint broad bounds controls.
        let a = snapshot(&stages[0], true);
        let b = snapshot(&stages[1], true);
        assert_eq!(a.draws.len(), b.draws.len());
        assert!(
            a.draws
                .iter()
                .zip(&b.draws)
                .all(|(a, b)| a.model == b.model)
        );
        assert!(render(&a) == render(&b));
        for (&mode, stage) in modes.iter().zip(&stages) {
            let f = snapshot(stage, true);
            let im = render(&f);
            let covered = im.depth().iter().filter(|&&d| d < 1.).count();
            assert!(covered > 0);
            println!(
                "n={n} mode={mode:?} visible={} covered={covered} digest={:016x}",
                f.draws.len(),
                digest(&f, &im)
            );
        }
        let iter = if n == 1 {
            64
        } else if n == 64 {
            8
        } else {
            1
        };
        let mut samples = vec![Vec::new(); modes.len()];
        for round in 0..9 {
            for i in 0..modes.len() {
                let idx = if round % 2 == 0 {
                    i
                } else {
                    modes.len() - 1 - i
                };
                samples[idx].push(timed(&stages[idx], iter));
            }
        }
        for (&mode, mut v) in modes.iter().zip(samples) {
            println!("n={n} mode={mode:?} raw_ns={v:?}");
            v.sort_unstable();
            println!(
                "n={n} mode={mode:?} median_ns={} min_ns={} max_ns={}",
                v[4], v[0], v[8]
            );
        }
    }
}
