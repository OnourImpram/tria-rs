//! Independent healthy native raw-world-radius reference; no new WASM method.
use super::*;
use tria::geometry::Ray;
use tria::render::{RawRayPick, RawRayPickSettings, RawRayPrimitive};

pub(super) const ORIGIN: [f32; 3] = [0., 0., 0.];
pub(super) const DIRECTION: [f32; 3] = [0., 0., 2.];
const W: u32 = 96;
const H: u32 = 72;
pub(super) struct SceneFixture {
    pub engine: TriaEngine,
    pub point: u32,
    pub line: u32,
    pub triangle: u32,
    pub styled: u32,
}
fn trs(x: f32, y: f32, z: f32) -> [f32; 10] {
    [x, y, z, 0., 0., 0., 1., 1., 1., 1.]
}
pub(super) fn fixture() -> SceneFixture {
    let mut engine = TriaEngine::new(W, H).unwrap();
    engine
        .set_camera_with_up(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    engine.set_clear_color(0., 0., 0., 1.).unwrap();
    engine.set_post_process("toneMap", &[5.]).unwrap();
    let mat = engine
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let style = engine
        .set_material(
            None,
            "unlit,baseColor,line",
            &[1., 0., 1., 0., 1., 8., 0., 0., 0., 0.],
        )
        .unwrap();
    let points = engine
        .create_geometry(
            vec![0.125, 0., 0., 10., 0., 0.],
            Some(vec![1, 0, 0]),
            None,
            Some(vec![0.25, 0.75, 0.75, 0.25]),
            None,
            None,
            None,
            Some("points".into()),
        )
        .unwrap();
    let lines = engine
        .create_geometry(
            vec![-1., 0., 0., 1., 0., 0.],
            Some(vec![1, 0]),
            None,
            Some(vec![0., 0., 1., 1.]),
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let tri = engine
        .create_geometry(
            vec![-0.75, -0.75, 0., 0.75, -0.75, 0., 0., 0.75, 0.],
            Some(vec![0, 1, 2]),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let parent = engine
        .add_node("p", None, None, None, &trs(0., 0., 2.), true)
        .unwrap();
    let point = engine
        .add_node(
            "raw point",
            Some(parent),
            Some(points),
            Some(mat),
            &trs(0., 0., 0.),
            true,
        )
        .unwrap();
    let line = engine
        .add_node(
            "raw line",
            None,
            Some(lines),
            Some(mat),
            &trs(0., 0., 4.),
            true,
        )
        .unwrap();
    let _hidden = engine
        .add_node(
            "hidden point",
            None,
            Some(points),
            Some(mat),
            &trs(0., 0., 1.),
            false,
        )
        .unwrap();
    let triangle = engine
        .add_node(
            "ordinary triangle",
            None,
            Some(tri),
            Some(mat),
            &trs(0., 0., 0.5),
            true,
        )
        .unwrap();
    let styled = engine
        .add_node(
            "styled line",
            None,
            Some(lines),
            Some(style),
            &trs(0., 0., 1.),
            true,
        )
        .unwrap();
    SceneFixture {
        engine,
        point,
        line,
        triangle,
        styled,
    }
}
pub(super) fn reference(
    engine: &TriaEngine,
    origin: [f32; 3],
    direction: [f32; 3],
    settings: [f32; 3],
) -> Option<RawRayPick> {
    let [radius, near, far] = settings;
    let (view, projection, eye) = engine.active_camera_matrices().unwrap();
    let frame = engine
        .stage
        .extract_with_camera(view, projection, eye, false)
        .unwrap();
    let ray = Ray::new(Vec3::from_array(origin), Vec3::from_array(direction)).unwrap();
    frame
        .pick_raw_ray(ray, RawRayPickSettings::new(radius, near, far).unwrap())
        .unwrap()
}
pub(super) fn expected_packet(engine: &TriaEngine, hit: RawRayPick) -> Vec<f64> {
    let (tag, ordinal, a, b, fraction) = match hit.primitive {
        RawRayPrimitive::Point { occurrence, vertex } => (0., occurrence, vertex, 0, 0.),
        RawRayPrimitive::Line { segment, vertices } => (
            1.,
            segment,
            vertices[0],
            vertices[1],
            hit.segment_fraction.unwrap(),
        ),
    };
    let [x, y, z] = hit.position.to_array().map(f64::from);
    let [u, v] = hit.uv.map(f64::from);
    vec![
        f64::from(engine.node_numbers[&hit.node]),
        hit.draw as f64,
        tag,
        ordinal as f64,
        f64::from(a),
        f64::from(b),
        fraction,
        hit.ray_distance,
        hit.separation,
        x,
        y,
        z,
        u,
        v,
    ]
}
pub(super) fn analytic(f: &SceneFixture) {
    let e = &f.engine;
    let point = reference(e, ORIGIN, DIRECTION, [0.125, 0., 4.]).unwrap();
    assert_eq!(e.node_numbers[&point.node], f.point);
    assert_eq!(
        point.primitive,
        RawRayPrimitive::Point {
            occurrence: 1,
            vertex: 0
        }
    );
    assert_eq!(point.position, Vec3::new(0.125, 0., 2.));
    assert_eq!(point.uv, [0.25, 0.75]);
    assert_eq!(point.ray_distance, 2.);
    assert_eq!(point.separation, 0.125);
    assert!(point.segment_fraction.is_none());
    // Smaller separation on a farther line is not earlier ray distance.
    let line = reference(e, ORIGIN, DIRECTION, [0., 4., 4.]).unwrap();
    assert_eq!(e.node_numbers[&line.node], f.line);
    assert_eq!(
        line.primitive,
        RawRayPrimitive::Line {
            segment: 0,
            vertices: [1, 0]
        }
    );
    assert_eq!(line.position, Vec3::new(0., 0., 4.));
    assert_eq!(line.uv, [0.5, 0.5]);
    assert_eq!(line.ray_distance, 4.);
    assert_eq!(line.separation, 0.);
    assert_eq!(line.segment_fraction, Some(0.5));
    assert!(reference(e, ORIGIN, DIRECTION, [0.124, 2., 2.]).is_none());
    let off = reference(e, [10., 0., 0.], DIRECTION, [0., 2., 2.]).unwrap();
    assert_eq!(e.node_numbers[&off.node], f.point);
    assert_eq!(
        off.primitive,
        RawRayPrimitive::Point {
            occurrence: 0,
            vertex: 1
        }
    );
    assert_eq!(off.position, Vec3::new(10., 0., 2.));
    assert_eq!(off.ray_distance, 2.);
    assert_eq!(off.separation, 0.);
    assert!(
        reference(e, ORIGIN, DIRECTION, [0., 0., 1.]).is_none(),
        "hidden, styled and triangles excluded"
    );
}

#[test]
fn r70_raw_ray_legacy_and_native_analytic_control() {
    let mut f = fixture();
    analytic(&f);
    let before = f.engine.telemetry_json();
    let triangle = f.engine.pick_ndc(0., 0.).unwrap();
    assert_eq!(triangle[0], f64::from(f.triangle));
    let styled = f.engine.pick_pixel(W / 2, H / 2).unwrap();
    assert_eq!(styled[0], f64::from(f.styled));
    assert_eq!(styled[1], 1.);
    assert_eq!(f.engine.telemetry_json(), before);
    let pixels = f.engine.render_cpu().unwrap();
    let at = ((H / 2 * W + W / 2) * 4) as usize;
    // The existing styled/triangle pick remains a separate geometric query.
    assert_eq!(pixels.len(), (W * H * 4) as usize);
    assert_eq!(pixels[at + 3], 255);
    println!(
        "R70_RAW_RAY_CONTROL native_analytic=true raw_point_occurrence=1 raw_point_vertex=0 raw_line_segment=0 raw_line_fraction=0.5 closed_interval=true off_camera=true hidden_styled_triangle_excluded=true legacy_triangle_styled=true no_render_query=true"
    );
}
