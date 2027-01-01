//! R109 interleaved broad skinned pose bounds: real extraction work and exact frames.
use crate::{
    Draw, Frame, FrameError, Material, NodeShadows, SkinPalette, SoftwareFramebuffer, Stage,
    culling::r109_pose_observation::measure,
};
use tria_geometry::{Aabb, MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, NodeId};

const LARGE: usize = 1024;
const SMALL: usize = 64;
const JOINTS: usize = 256;
const WIDTH: u32 = 128;
const HEIGHT: u32 = 96;

#[derive(Clone, Copy)]
enum Pattern {
    Alternating,
    Adjacent,
    SmallPalette,
    Morph,
    Unknown,
    Unpaired,
}

fn palette(n: usize, shift: f32) -> SkinPalette {
    SkinPalette::new(vec![Mat4::from_translation(Vec3::X * shift); n])
}

fn fixture(n: usize, pattern: Pattern, unique: bool) -> (Stage, Vec<NodeId>) {
    let mut stage = Stage::default();
    let mesh = MeshData::plane(0.065, 0.065).unwrap();
    let vertices = mesh.vertices().len();
    let mut mesh = if matches!(pattern, Pattern::Unpaired) {
        mesh
    } else {
        mesh.with_skinning(vec![[0; 4]; vertices], vec![[1.0, 0.0, 0.0, 0.0]; vertices])
            .unwrap()
    };
    if matches!(pattern, Pattern::Morph) {
        mesh.set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.125, 0.0, 0.0]; vertices],
            ..Default::default()
        }])
        .unwrap();
    }
    let joints = if matches!(pattern, Pattern::SmallPalette) {
        7
    } else {
        JOINTS
    };
    let mut first = palette(joints, -0.125);
    if matches!(pattern, Pattern::Unknown) {
        // An unused final joint is finite but not affine: broad bounds are
        // unknown, while the actual weighted vertex transform remains valid.
        first.matrices[joints - 1].elements[3] = 0.01;
    }
    stage.skin_palettes = vec![first, palette(joints, 0.375)];
    let shared = stage.meshes.insert(mesh.clone());
    let materials = [
        stage.materials.insert(Material {
            unlit: true,
            base_color: [1.0, 0.0, 0.0, 1.0],
            ..Default::default()
        }),
        stage.materials.insert(Material {
            unlit: true,
            base_color: [0.0, 1.0, 0.0, 1.0],
            ..Default::default()
        }),
    ];
    let side = if n == LARGE { 32 } else { 8 };
    let coord = |i: usize| 2.4 * (i as f32 / (side - 1) as f32) - 1.2;
    let mut nodes = Vec::with_capacity(n);
    for i in 0..n {
        let skin = if matches!(pattern, Pattern::Adjacent | Pattern::Unknown) {
            0
        } else {
            i % 2
        };
        let mut node = Node::new("r109 pose");
        node.transform_mut().set_translation(Vec3::new(
            coord(i % side),
            coord(i / side),
            0.4 + i as f32 / n as f32 * 0.1,
        ));
        let node = stage.scene.add_root(node).unwrap();
        nodes.push(node);
        let handle = if unique {
            stage.meshes.insert(mesh.clone())
        } else {
            shared
        };
        stage
            .attach_skinned(node, handle, materials[skin], Some(skin as u32))
            .unwrap();
        stage
            .set_node_shadows(
                node,
                NodeShadows {
                    cast: i % 16 < 2,
                    receive: false,
                },
            )
            .unwrap();
        if matches!(pattern, Pattern::Morph) {
            stage.set_node_morph_weights(node, vec![0.25]);
        }
    }
    (stage, nodes)
}

fn extract(stage: &Stage) -> Result<Frame, FrameError> {
    stage.extract(Mat4::IDENTITY, Vec3::Z, true)
}

fn warm(stage: &Stage) {
    // The second extraction installs the existing settled placement list.
    for _ in 0..2 {
        std::hint::black_box(extract(stage).unwrap());
    }
}

fn ordinal(nodes: &[NodeId], draw: &Draw) -> usize {
    nodes.iter().position(|&node| node == draw.node).unwrap()
}

fn equal_draws(a: &[Draw], b: &[Draw], an: &[NodeId], bn: &[NodeId]) {
    assert_eq!(a.len(), b.len());
    for (a, b) in a.iter().zip(b) {
        assert_eq!(ordinal(an, a), ordinal(bn, b));
        assert_eq!(a.mesh, b.mesh);
        assert_eq!(a.material.base_color, b.material.base_color);
        assert_eq!(a.model, b.model);
        assert_eq!(a.prev_model, b.prev_model);
        assert_eq!(a.normal, b.normal);
        assert_eq!(a.skin_index, b.skin_index);
        assert_eq!(a.morph_weights, b.morph_weights);
        assert_eq!(a.layer_mask, b.layer_mask);
        assert_eq!(a.selected, b.selected);
        assert_eq!(a.shadows, b.shadows);
    }
}

fn bounds_bytes(out: &mut Vec<u8>, bounds: Option<Aabb>) {
    out.push(u8::from(bounds.is_some()));
    if let Some(bounds) = bounds {
        for v in [bounds.min(), bounds.max()] {
            for x in v.to_array() {
                out.extend(x.to_bits().to_le_bytes());
            }
        }
    }
}

fn frame_bytes(frame: &Frame, nodes: &[NodeId]) -> Vec<u8> {
    let mut bytes = Vec::new();
    for draws in [&frame.draws, &frame.shadow_casters] {
        bytes.extend((draws.len() as u32).to_le_bytes());
        for draw in draws {
            bytes.extend((ordinal(nodes, draw) as u32).to_le_bytes());
        }
    }
    bounds_bytes(&mut bytes, frame.caster_bounds);
    bounds_bytes(&mut bytes, frame.shadow_bounds());
    bytes
}

fn emit(case: &str, role: &str, suffix: &str, bytes: &[u8]) {
    use std::io::Write as _;
    if let Some(root) = std::env::var_os("TRIA_R109_POSE_EVIDENCE") {
        let path = std::path::PathBuf::from(root).join(format!("{case}-{role}.{suffix}"));
        std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .unwrap()
            .write_all(bytes)
            .unwrap();
    }
}

fn compare(
    case: &str,
    candidate: &Frame,
    reference: &Frame,
    cn: &[NodeId],
    rn: &[NodeId],
) -> Vec<[u8; 4]> {
    candidate.validate().unwrap();
    reference.validate().unwrap();
    equal_draws(&candidate.draws, &reference.draws, cn, rn);
    equal_draws(&candidate.shadow_casters, &reference.shadow_casters, cn, rn);
    assert_eq!(candidate.skin_palettes, reference.skin_palettes);
    let scene = frame_bytes(candidate, cn);
    let reference_scene = frame_bytes(reference, rn);
    assert_eq!(scene, reference_scene);
    assert!(!candidate.draws.is_empty());
    let mut a = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    let mut b = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    a.render(candidate).unwrap();
    b.render(reference).unwrap();
    assert_eq!(a.pixels(), b.pixels());
    assert!(a.depth().iter().any(|&d| d < 1.0));
    let a_depth: Vec<u8> = a
        .depth()
        .iter()
        .flat_map(|&x| x.to_bits().to_le_bytes())
        .collect();
    let b_depth: Vec<u8> = b
        .depth()
        .iter()
        .flat_map(|&x| x.to_bits().to_le_bytes())
        .collect();
    assert_eq!(a_depth, b_depth);
    for (role, image, depth, scene) in [
        ("candidate", &a, &a_depth, &scene),
        ("reference", &b, &b_depth, &reference_scene),
    ] {
        let rgba: Vec<u8> = image.pixels().iter().flatten().copied().collect();
        emit(case, role, "rgba", &rgba);
        emit(case, role, "depth", depth);
        emit(case, role, "scene", scene);
    }
    a.pixels().to_vec()
}

fn sample(
    case: &str,
    candidate: &Stage,
    reference: &Stage,
    cn: &[NodeId],
    rn: &[NodeId],
    expected_reference: (usize, usize),
) -> ((usize, usize), Vec<[u8; 4]>) {
    let (a, count) = measure(|| extract(candidate).unwrap());
    let (b, reference_count) = measure(|| extract(reference).unwrap());
    assert_eq!(reference_count, expected_reference);
    let pixels = compare(case, &a, &b, cn, rn);
    println!(
        "R109_POSE case={case} calls={} joints={} reference_calls={} reference_joints={} visible={} shadow={} exact=true",
        count.0,
        count.1,
        reference_count.0,
        reference_count.1,
        a.draws.len(),
        a.shadow_casters.len()
    );
    (count, pixels)
}

#[test]
fn r109_interleaved_shared_pose_work_is_bounded() {
    let (mut a, an) = fixture(LARGE, Pattern::Alternating, false);
    let (mut b, bn) = fixture(LARGE, Pattern::Alternating, true);
    warm(&a);
    warm(&b);
    let (before, image) = sample("alternating", &a, &b, &an, &bn, (LARGE, LARGE * JOINTS));
    // Public palettes can change without a Stage revision. Recompute local
    // bounds per extraction and preserve previously extracted frame pixels.
    let retained = extract(&a).unwrap();
    let mut old = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    old.render(&retained).unwrap();
    for stage in [&mut a, &mut b] {
        stage.skin_palettes[0] = palette(JOINTS, 0.75);
        stage.skin_palettes[1] = palette(JOINTS, -0.625);
    }
    let (after, changed) = sample("palette-edit", &a, &b, &an, &bn, (LARGE, LARGE * JOINTS));
    assert_ne!(image, changed);
    let mut kept = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    kept.render(&retained).unwrap();
    assert_eq!(old.pixels(), kept.pixels());
    assert_eq!(old.depth(), kept.depth());
    assert_eq!(
        [before, after],
        [(2, 2 * JOINTS); 2],
        "interleaved broad pose cache work"
    );
}

#[test]
fn r109_adjacent_and_distinct_pose_controls() {
    let (a, an) = fixture(SMALL, Pattern::Adjacent, false);
    let (b, bn) = fixture(SMALL, Pattern::Adjacent, true);
    warm(&a);
    warm(&b);
    assert_eq!(
        sample("adjacent", &a, &b, &an, &bn, (SMALL, SMALL * JOINTS)).0,
        (1, JOINTS)
    );
    let (a, an) = fixture(SMALL, Pattern::Alternating, true);
    let (b, bn) = fixture(SMALL, Pattern::Alternating, true);
    warm(&a);
    warm(&b);
    assert_eq!(
        sample("distinct", &a, &b, &an, &bn, (SMALL, SMALL * JOINTS)).0,
        (SMALL, SMALL * JOINTS)
    );
}

#[test]
fn r109_morph_small_unknown_unpaired_controls() {
    for (label, pattern, candidate_count, reference_count) in [
        (
            "morph",
            Pattern::Morph,
            (SMALL, SMALL * JOINTS),
            (SMALL, SMALL * JOINTS),
        ),
        (
            "small",
            Pattern::SmallPalette,
            (SMALL, SMALL * 7),
            (SMALL, SMALL * 7),
        ),
        (
            "unknown",
            Pattern::Unknown,
            (1, JOINTS),
            (SMALL, SMALL * JOINTS),
        ),
        ("unpaired", Pattern::Unpaired, (SMALL, 0), (SMALL, 0)),
    ] {
        let (a, an) = fixture(SMALL, pattern, false);
        let (b, bn) = fixture(SMALL, pattern, true);
        warm(&a);
        warm(&b);
        assert_eq!(
            sample(label, &a, &b, &an, &bn, reference_count).0,
            candidate_count
        );
    }
}

#[test]
fn r109_typed_error_and_recovery_control() {
    let (mut a, an) = fixture(SMALL, Pattern::Adjacent, false);
    let (mut b, bn) = fixture(SMALL, Pattern::Adjacent, true);
    warm(&a);
    warm(&b);
    let visible = extract(&a).unwrap().draws[0].node;
    let index = an.iter().position(|&n| n == visible).unwrap();
    for (stage, nodes) in [(&mut a, &an), (&mut b, &bn)] {
        stage.set_node_morph_weights(nodes[index], vec![f32::NAN]);
        assert_eq!(extract(stage).unwrap_err(), FrameError::InvalidBatch);
        stage.set_node_morph_weights(nodes[index], vec![]);
        warm(stage);
    }
    assert_eq!(
        sample("recovery", &a, &b, &an, &bn, (SMALL, SMALL * JOINTS)).0,
        (1, JOINTS)
    );
    println!("R109_POSE error=invalid_batch recovery=true");
}
