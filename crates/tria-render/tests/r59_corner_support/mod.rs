use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SkinPalette, SoftwareFramebuffer};
use tria_scene::{Node, Scene};

pub const ORDER: [u32; 6] = [2, 0, 1, 2, 1, 3];
const RED: [f32; 4] = [1., 0., 0., 1.];
const GREEN: [f32; 4] = [0., 1., 0., 1.];

pub fn source() -> MeshData {
    let p = [
        [-0.5, -0.5, 0.5],
        [0.5, -0.5, 0.5],
        [-0.5, 0.5, 0.5],
        [0.5, 0.5, 0.5],
        [2., -2., 0.5],
    ];
    let uv = [[0., 0.], [1., 0.], [0., 1.], [1., 1.], [2., -1.]];
    MeshData::from_vertices(
        p.into_iter()
            .zip(uv)
            .map(|(p, uv)| Vertex {
                position: Vec3::new(p[0], p[1], p[2]),
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        ORDER.to_vec(),
    )
    .unwrap()
}

pub fn manual(source: &MeshData) -> MeshData {
    let order = source.indices();
    MeshData::from_vertices(
        order
            .iter()
            .map(|&i| source.vertices()[i as usize])
            .collect(),
        (0..order.len() as u32).collect(),
    )
    .unwrap()
}

fn draw(frame: &mut Frame, mesh: MeshData, color: [f32; 4]) {
    let mut scene = Scene::new();
    let node = scene.add_root(Node::new("corner")).unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                unlit: true,
                base_color: color,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
}

fn frame(mesh: MeshData) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0., 0., 0., 1.];
    draw(&mut f, mesh, [1.; 4]);
    f
}
fn capture(f: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(65, 65).unwrap();
    out.render_with_workers(f, workers).unwrap();
    out
}
fn check_pick(before: &Frame, after: &Frame) {
    let old = before.picker().unwrap();
    let new = after.picker().unwrap();
    for (x, y, tri, uv) in [
        (-0.25, -0.25, 0, [0.25, 0.25]),
        (0.25, 0.25, 1, [0.75, 0.75]),
    ] {
        let ray = Ray::new(Vec3::new(x, y, 1.), -Vec3::Z).unwrap();
        let a = old.pick(ray).unwrap();
        let b = new.pick(ray).unwrap();
        assert_eq!(a.triangle, tri);
        assert_eq!(a.uv, uv);
        assert_eq!(
            (a.triangle, a.position, a.uv, a.distance),
            (b.triangle, b.position, b.uv, b.distance)
        );
        assert_eq!(before.pick(ray), Some(a));
        assert_eq!(after.pick(ray), Some(b));
    }
}
pub fn assert_face_color(source: &MeshData, mut expanded: MeshData) {
    let before = source.clone();
    assert_eq!(expanded.indices(), [0, 1, 2, 3, 4, 5]);
    assert_eq!(expanded.vertices().len(), 6);
    // Existing immutable geometry queries preserve primitive ordinals.
    check_pick(&frame(source.clone()), &frame(expanded.clone()));
    // Physically independent per-face edit enabled by corner expansion.
    expanded
        .set_colors(Some(vec![RED, RED, RED, GREEN, GREEN, GREEN]))
        .unwrap();
    let colored = frame(expanded);
    let mut reference = Frame::new(Mat4::IDENTITY, Vec3::Z);
    reference.clear = [0., 0., 0., 1.];
    for (indices, color) in [([2, 0, 1], RED), ([2, 1, 3], GREEN)] {
        let m = MeshData::from_vertices(
            indices.into_iter().map(|i| source.vertices()[i]).collect(),
            vec![0, 1, 2],
        )
        .unwrap();
        draw(&mut reference, m, color);
    }
    let a = capture(&colored, 1);
    let b = capture(&reference, 1);
    let c = capture(&colored, 4);
    assert_eq!(a.pixels(), b.pixels());
    assert_eq!(a.depth(), b.depth());
    assert_eq!(a.pixels(), c.pixels());
    assert_eq!(a.depth(), c.depth());
    let red = a
        .pixels()
        .iter()
        .filter(|p| **p == [255, 0, 0, 255])
        .count();
    let green = a
        .pixels()
        .iter()
        .filter(|p| **p == [0, 255, 0, 255])
        .count();
    assert!(red > 100 && green > 100);
    // Shared topology cannot assign these two independent constant colors.
    let mut shared = source.clone();
    shared
        .set_colors(Some(vec![RED, RED, RED, GREEN, RED]))
        .unwrap();
    let wrong = capture(&frame(shared), 1);
    assert_eq!(a.depth(), wrong.depth());
    assert!(
        a.pixels()
            .iter()
            .zip(wrong.pixels())
            .filter(|(x, y)| x != y)
            .count()
            > 100
    );
    assert_eq!(source, &before);
    println!(
        "R59_FACE_COLOR red={red} green={green} rgba_reference_exact=true depth_exact=true worker_exact=true shared_cannot_match=true picks_exact=true source_unchanged=true"
    );
}

pub fn posed_source() -> MeshData {
    let mut source = source();
    source
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.125, 0., 0.]; 5],
            ..Default::default()
        }])
        .unwrap();
    source.set_joints(Some(vec![[0; 4]; 5])).unwrap();
    source.set_weights(Some(vec![[1., 0., 0., 0.]; 5])).unwrap();
    source
}
pub fn manual_pose(source: &MeshData) -> MeshData {
    let mut m = manual(source);
    let order = source.indices();
    m.set_joints(Some(
        order
            .iter()
            .map(|&i| source.joints().unwrap()[i as usize])
            .collect(),
    ))
    .unwrap();
    m.set_weights(Some(
        order
            .iter()
            .map(|&i| source.weights().unwrap()[i as usize])
            .collect(),
    ))
    .unwrap();
    let t = &source.morph_targets()[0];
    m.set_morph_targets(vec![MorphTarget {
        position_deltas: order
            .iter()
            .map(|&i| t.position_deltas[i as usize])
            .collect(),
        ..Default::default()
    }])
    .unwrap();
    m
}
fn pose_frame(mesh: MeshData) -> Frame {
    let mut f = frame(mesh);
    f.skin_palettes.push(SkinPalette::new(vec![
        Mat4::from_translation(Vec3::Y * 0.125).mul_mat4(Mat4::from_scale(Vec3::new(0.5, 1., 1.))),
    ]));
    f.draws[0].skin_index = Some(0);
    f.draws[0].morph_weights = vec![1.];
    f
}
pub fn assert_pose(source: &MeshData, expanded: MeshData) {
    let a = pose_frame(source.clone());
    let b = pose_frame(expanded);
    let ia = capture(&a, 1);
    let ib = capture(&b, 1);
    assert!(ia.pixels().iter().any(|p| p[0] != 0));
    assert_eq!(ia.pixels(), ib.pixels());
    assert_eq!(ia.depth(), ib.depth());
    // Analytic morph first, then skin model transformation of original interior samples.
    for (x, y, tri, uv) in [
        (-0.25, -0.25, 0, [0.25, 0.25]),
        (0.25, 0.25, 1, [0.75, 0.75]),
    ] {
        let ray = Ray::new(Vec3::new((x + 0.125) * 0.5, y + 0.125, 1.), -Vec3::Z).unwrap();
        let hit_a = a.picker().unwrap().pick(ray).unwrap();
        let hit_b = b.picker().unwrap().pick(ray).unwrap();
        assert_eq!(hit_a.triangle, tri);
        assert_eq!(hit_a.uv, uv);
        assert_eq!(
            (hit_a.triangle, hit_a.position, hit_a.uv, hit_a.distance),
            (hit_b.triangle, hit_b.position, hit_b.uv, hit_b.distance)
        );
        assert_eq!(a.pick(ray), Some(hit_a));
        assert_eq!(b.pick(ray), Some(hit_b));
    }
    assert_eq!(
        a.triangle_world_bounds().unwrap(),
        b.triangle_world_bounds().unwrap()
    );
    println!(
        "R59_POSE morph_skin_exact=true rgba_exact=true depth_exact=true bounds_exact=true original_pick_ordinals=true"
    );
}
