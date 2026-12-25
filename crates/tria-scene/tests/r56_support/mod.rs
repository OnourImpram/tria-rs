use tria_math::{Mat4, Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, SceneError, SceneRevision, Transform};

pub fn node(name: &str, position: Vec3, rotation: Quat, scale: Vec3) -> Node {
    let mut n = Node::new(name);
    *n.transform_mut() = Transform::new(position, rotation, scale);
    n
}

pub fn local_bits(t: &Transform) -> [u32; 10] {
    let p = t.translation();
    let q = t.rotation();
    let s = t.scale();
    [p.x, p.y, p.z, q.w, q.x, q.y, q.z, s.x, s.y, s.z].map(f32::to_bits)
}

#[derive(Debug, PartialEq, Eq)]
struct AuthoredNode {
    id: NodeId,
    parent: Option<NodeId>,
    children: Vec<NodeId>,
    name: String,
    visible: bool,
    local: [u32; 10],
    world: Result<[u32; 16], SceneError>,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Snapshot {
    revision: SceneRevision,
    roots: Vec<NodeId>,
    len: usize,
    nodes: Vec<AuthoredNode>,
}

pub fn snapshot(s: &Scene) -> Snapshot {
    let mut pending: Vec<_> = s.roots().iter().rev().copied().collect();
    let mut nodes = Vec::new();
    while let Some(id) = pending.pop() {
        let n = s.node(id).unwrap();
        assert_eq!(n.id(), Some(id));
        nodes.push(AuthoredNode {
            id,
            parent: n.parent(),
            children: n.children().to_vec(),
            name: n.name().to_owned(),
            visible: n.is_visible(),
            local: local_bits(n.transform()),
            world: s.world_matrix(id).map(|m| m.elements.map(f32::to_bits)),
        });
        pending.extend(n.children().iter().rev().copied());
    }
    assert_eq!(nodes.len(), s.len());
    Snapshot {
        revision: s.revision(),
        roots: s.roots().to_vec(),
        len: s.len(),
        nodes,
    }
}

pub fn near_matrix(a: Mat4, b: Mat4) {
    for (x, y) in a.elements.into_iter().zip(b.elements) {
        assert!(
            (x - y).abs() <= 2e-5 * (1.0_f32.max(x.abs()).max(y.abs())),
            "{x} != {y}"
        );
    }
}

pub struct Shear {
    pub scene: Scene,
    pub parent: NodeId,
    pub good: NodeId,
    pub bad: NodeId,
    pub good_child: NodeId,
    pub bad_child: NodeId,
    pub existing: NodeId,
}

pub fn shear() -> Shear {
    let mut scene = Scene::new();
    let parent = scene
        .add_root(node(
            "destination",
            Vec3::new(8., -2., 0.),
            Quat::IDENTITY,
            Vec3::new(2., 1., 1.),
        ))
        .unwrap();
    let existing = scene.add_child(parent, Node::new("existing")).unwrap();
    let good = scene
        .add_root(node(
            "a",
            Vec3::new(2., 1., 3.),
            Quat::IDENTITY,
            Vec3::new(2., 1., 3.),
        ))
        .unwrap();
    let good_child = scene
        .add_child(good, node("same", Vec3::Y, Quat::IDENTITY, Vec3::ONE))
        .unwrap();
    let bad = scene
        .add_root(node(
            "b",
            Vec3::new(4., 1., 0.),
            Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_4).unwrap(),
            Vec3::ONE,
        ))
        .unwrap();
    let bad_child = scene
        .add_child(bad, node("same", Vec3::X, Quat::IDENTITY, Vec3::ONE))
        .unwrap();
    Shear {
        scene,
        parent,
        good,
        bad,
        good_child,
        bad_child,
        existing,
    }
}

// Independent f64 shear oracle from the represented WORLD columns of B,
// applying the known destination diagonal inverse, not Transform decomposition.
pub fn shear_dot(s: &Scene, bad: NodeId) -> f64 {
    let m = s.world_matrix(bad).unwrap().elements.map(f64::from);
    let x = [m[0] / 2., m[1], m[2]];
    let y = [m[4] / 2., m[5], m[6]];
    let dot = |a: [f64; 3], b: [f64; 3]| a.into_iter().zip(b).map(|(i, j)| i * j).sum::<f64>();
    let nd = dot(x, y) / (dot(x, x) * dot(y, y)).sqrt();
    assert!((nd - 0.6).abs() < 2e-6, "{nd}");
    nd
}

// Two old-single-API finite precision witnesses. Root translation loses 1
// at 2^25; tiny represented basis drift amplifies in a child cancellation.
pub struct PrecisionCase {
    pub scene: Scene,
    pub destination: NodeId,
    pub first: NodeId,
    pub selected: NodeId,
    pub descendant: Option<NodeId>,
}

pub fn precision_case(child_amplification: bool) -> PrecisionCase {
    let mut scene = Scene::new();
    if child_amplification {
        let p = Quat::from_axis_angle(Vec3::Z, 0.37).unwrap();
        let r = Quat::from_axis_angle(Vec3::Z, 0.75).unwrap();
        let destination = scene
            .add_root(node("rotated parent", Vec3::ZERO, p, Vec3::ONE))
            .unwrap();
        let first = scene
            .add_root(node("plain control", Vec3::ZERO, p, Vec3::ONE))
            .unwrap();
        let selected = scene
            .add_root(node("rotated source", Vec3::ZERO, r, Vec3::ONE))
            .unwrap();
        let old = scene.world_matrix(selected).unwrap().elements;
        let large = (1_u32 << 20) as f32;
        let descendant = scene
            .add_child(
                selected,
                node(
                    "cancelling child",
                    Vec3::new(-old[4] * large, old[0] * large, 0.),
                    Quat::IDENTITY,
                    Vec3::ONE,
                ),
            )
            .unwrap();
        PrecisionCase {
            scene,
            destination,
            first,
            selected,
            descendant: Some(descendant),
        }
    } else {
        let h = (1_u32 << 25) as f32;
        let destination = scene
            .add_root(node("large parent", Vec3::X * h, Quat::IDENTITY, Vec3::ONE))
            .unwrap();
        let first = scene
            .add_root(node(
                "representable aligned control",
                Vec3::X * 8.,
                Quat::IDENTITY,
                Vec3::ONE,
            ))
            .unwrap();
        let selected = scene
            .add_root(node(
                "rounded-away source",
                Vec3::X,
                Quat::IDENTITY,
                Vec3::ONE,
            ))
            .unwrap();
        PrecisionCase {
            scene,
            destination,
            first,
            selected,
            descendant: None,
        }
    }
}
