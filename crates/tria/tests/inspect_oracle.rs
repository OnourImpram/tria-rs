//! Compares every status of `inspect` with the picture: a node is seen when leaving it out
//! changes a pixel.
use std::sync::Arc;

use tria::{
    geometry::disc,
    inspect::{InspectCamera, NodeStatus, inspect},
    prelude::*,
};

const SIZE: [u32; 2] = [96, 64];
/// Random scenes per test. An unoptimized build is about ten times slower.
const ROUNDS: usize = if cfg!(debug_assertions) { 80 } else { 400 };

struct Random(u64);

impl Random {
    fn next(&mut self) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 40) as f32 / (1_u64 << 24) as f32
    }

    fn range(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.next()
    }

    fn below(&mut self, count: usize) -> usize {
        ((self.next() * count as f32) as usize).min(count - 1)
    }

    fn vector(&mut self, size: f32) -> Vec3 {
        let mut one = || self.range(-size, size);
        Vec3::new(one(), one(), one())
    }

    fn pose(&mut self, spread: f32) -> Transform {
        let place = self.vector(spread);
        let turn = Quat::from_axis_angle(self.vector(1.0) + Vec3::Y * 1.5, self.range(-3.0, 3.0));
        let mut scale = Vec3::new(
            self.range(0.2, 1.8),
            self.range(0.2, 1.8),
            self.range(0.2, 1.8),
        );
        if self.below(4) == 0 {
            scale.x = -scale.x;
        }
        Transform::new(place, turn.unwrap(), scale)
    }
}

fn mesh(kind: usize) -> MeshData {
    let sphere = MeshData::uv_sphere(0.6, 10, 6).unwrap();
    match kind {
        0..=2 => MeshData::plane(1.0, 1.0).unwrap(),
        3 => MeshData::cuboid(1.0, 1.0, 1.0).unwrap(),
        4 => sphere,
        5 => disc(0.6, 12).unwrap(),
        6 => sphere.wireframe().unwrap(),
        _ => {
            let count = sphere.vertices().len() as u32;
            MeshData::from_points(sphere.vertices().to_vec(), (0..count).collect()).unwrap()
        }
    }
}

fn stage(random: &mut Random) -> (Stage, Vec<NodeId>) {
    let mut stage = Stage::default();
    let grid = (0..64).flat_map(|i| [90, 200, 250, if i % 3 == 0 { 255 } else { 0 }]);
    let holes = Arc::new(Texture::new(8, 8, grid.collect()).unwrap());
    let mut nodes = Vec::new();
    for i in 0..3 + random.below(6) {
        let mut node = Node::new(format!("n{i}"));
        *node.transform_mut() = random.pose(1.6);
        let parent = random.below(2 * nodes.len() + 1);
        let id = match nodes.get(parent) {
            Some(parent) => stage.scene.add_child(*parent, node),
            None => stage.scene.add_root(node),
        };
        let id = id.unwrap();
        let mut data = mesh(random.below(8));
        if random.below(4) == 0 {
            let colors = data.vertices().iter().map(|_| {
                let channel = random.range(0.3, 1.0);
                [channel, 1.0, channel, 1.0]
            });
            let colors = colors.collect();
            data = data.with_colors(colors).unwrap();
        }
        let mut material = Material {
            base_color: [0.15 + 0.09 * i as f32, random.next(), random.next(), 1.0],
            unlit: true,
            double_sided: random.below(4) == 0,
            ..Default::default()
        };
        match random.below(8) {
            0 => material.base_color[3] = 0.5,
            1 if data.topology() == Topology::TriangleList => {
                material.alpha_cutoff = Some(0.5);
                material.texture = Some(holes.clone());
            }
            _ => {}
        }
        let mesh = stage.meshes.insert(data);
        let material = stage.materials.insert(material);
        stage.attach(id, mesh, material).unwrap();
        nodes.push(id);
    }
    (stage, nodes)
}

fn camera(random: &mut Random, perspective: bool) -> InspectCamera {
    let eye = random.vector(3.0) + Vec3::Z * 2.0;
    let target = random.vector(1.0);
    let (near, far) = (random.range(0.05, 1.0), random.range(4.0, 12.0));
    let aspect = SIZE[0] as f32 / SIZE[1] as f32;
    if perspective {
        let fov = random.range(0.4, 1.4);
        PerspectiveCamera::new(eye, target, Vec3::Y, fov, aspect, near, far)
            .unwrap()
            .into()
    } else {
        let half = random.range(0.8, 3.0);
        let wide = half * aspect;
        OrthographicCamera::new(eye, target, Vec3::Y, -wide, wide, -half, half, near, far)
            .unwrap()
            .into()
    }
}

fn picture(stage: &Stage, camera: InspectCamera) -> Vec<[u8; 4]> {
    let (vp, eye) = match camera {
        InspectCamera::Perspective(c) => (c.view_projection_matrix().unwrap(), c.eye()),
        InspectCamera::Orthographic(c) => (c.view_projection_matrix().unwrap(), c.eye()),
    };
    let mut frame = stage.frame(vp, eye).unwrap();
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render(&frame).unwrap();
    image.pixels().to_vec()
}

/// Pixels that change when `node` loses its geometry. Its children stay.
fn drawn(stage: &mut Stage, node: NodeId, camera: InspectCamera, all: &[[u8; 4]]) -> usize {
    let bindings = stage.node_bindings(node).to_vec();
    stage.detach(node);
    let without = picture(stage, camera);
    stage.restore_node_bindings(node, bindings).unwrap();
    all.iter().zip(&without).filter(|(a, b)| a != b).count()
}

fn set_double_sided(stage: &mut Stage, node: NodeId, value: bool) {
    let handle = stage.node_bindings(node)[0].material;
    let mut material = Material::clone(stage.materials.get(handle).unwrap());
    material.double_sided = value;
    stage.materials.replace(handle, material).unwrap();
}

#[test]
fn every_status_agrees_with_the_picture() {
    let mut random = Random(0x5EED_1234_ABCD_0001);
    let mut counts = [0; 4];
    for round in 0..ROUNDS {
        let (mut stage, nodes) = stage(&mut random);
        let camera = camera(&mut random, round % 2 == 0);
        let report = inspect(&stage, camera, SIZE[0], SIZE[1]).unwrap();
        let all = picture(&stage, camera);
        let glass = nodes.iter().any(|n| {
            let material = stage.node_bindings(*n)[0].material;
            stage.materials.get(material).unwrap().transparent()
        });
        for node in &report.nodes {
            let pixels = drawn(&mut stage, node.id, camera, &all);
            let label = format!("round {round} node {}: {report}", node.index);
            let seen = node.status == NodeStatus::Visible;
            assert_eq!(seen, pixels > 0, "{pixels} pixels, {label}");
            counts[usize::from(seen)] += 1;
            if !glass {
                let expected = pixels as f32 / all.len() as f32;
                assert!((node.coverage - expected).abs() < 1e-6, "{label}");
            }
            if seen {
                continue;
            }
            // The advice for a node that faces away has to work, and be given when it would.
            let handle = stage.node_bindings(node.id)[0].material;
            let before = stage.materials.get(handle).unwrap().double_sided;
            set_double_sided(&mut stage, node.id, true);
            let turned = picture(&stage, camera);
            let appears = drawn(&mut stage, node.id, camera, &turned) > 0;
            set_double_sided(&mut stage, node.id, before);
            let facing_away = node.status == NodeStatus::FacingAway;
            assert_eq!(facing_away, appears, "{label}");
            counts[2 + usize::from(facing_away)] += 1;
            let found = |code| {
                let mut findings = report.findings.iter();
                findings.any(|f| f.code == code && f.node == Some(node.index))
            };
            assert_eq!(facing_away, found("facing_away"), "{label}");
        }
    }
    // The scenes hold plenty of every case.
    assert!(counts.iter().all(|n| *n > ROUNDS / 4), "{counts:?}");
}

#[test]
fn the_view_in_nothing_visible_shows_something_every_time() {
    let mut random = Random(0xC0FF_EE00_1234_5678);
    let mut planes = 0;
    for round in 0..ROUNDS {
        let scale = 10_f32.powf(random.range(-5.0, 5.0));
        let spread = scale * 10_f32.powf(random.range(0.0, 2.5));
        let offset = random.vector(spread);
        let kinds = ["box", "sphere", "plane", "cone", "torus"];
        let kind = kinds[random.below(kinds.len())];
        let nodes: Vec<String> = (0..1 + random.below(3))
            .map(|i| {
                let place = (offset + random.vector(scale)).to_array();
                format!(
                    r#"{{"name":"n{i}","primitive":"{kind}","translation":{place:?},
                        "scale":[{scale},{scale},{scale}]}}"#
                )
            })
            .collect();
        let nodes = nodes.join(",");
        // Looks away from everything, with clip planes that fit some scenes only.
        let eye = offset * 2.0 + Vec3::splat(scale * 9.0);
        let target = eye + (eye - offset);
        let first = format!(
            r#"{{"camera":{{"eye":{:?},"target":{:?},"near":0.1,"far":100}},"nodes":[{nodes}]}}"#,
            eye.to_array(),
            target.to_array()
        );
        let report = |text: &str| {
            let (stage, camera) = SceneDocument::from_json(text)
                .unwrap_or_else(|e| panic!("{e}: {text}"))
                .into_stage()
                .unwrap_or_else(|e| panic!("{e}: {text}"));
            inspect(&stage, camera, 160, 90).unwrap()
        };
        let before = report(&first);
        assert_eq!(before.findings[0].code, "nothing_visible", "{before}");
        let hint = &before.findings[0].message;
        let value = |key: &str| {
            let rest = &hint[hint.find(key)? + key.len()..];
            let end = if rest.starts_with('[') {
                rest.find(']')? + 1
            } else {
                rest.find(',').unwrap_or(rest.len())
            };
            Some(rest[..end].to_owned())
        };
        planes += usize::from(value(" far ").is_some());
        let second = format!(
            r#"{{"camera":{{"eye":{},"target":{},"near":{},"far":{}}},"nodes":[{nodes}]}}"#,
            value("eye ").unwrap_or_else(|| panic!("round {round}, scale {scale}: {hint}")),
            value("target ").unwrap(),
            value(" near ").unwrap_or("0.1".into()),
            value(" far ").unwrap_or("100".into()),
        );
        let after = report(&second);
        let visible = after.nodes.iter().map(|n| n.status == NodeStatus::Visible);
        let visible = visible.filter(|v| *v).count();
        assert!(visible > 0, "round {round}: {hint}\n{after}");
        if hint.contains("shows all of them") {
            assert_eq!(visible, after.nodes.len(), "round {round}: {hint}\n{after}");
        }
        let outside = |s: NodeStatus| {
            let inside = [
                NodeStatus::Visible,
                NodeStatus::Covered,
                NodeStatus::FacingAway,
            ];
            !inside.contains(&s)
        };
        assert!(!after.nodes.iter().any(|n| outside(n.status)), "{after}");
    }
    assert!(
        planes > ROUNDS / 4,
        "{planes} scenes needed other clip planes"
    );
}
