//! Independent native ordered per-retained-draw reference and old SDK controls.
use super::*;
use tria::geometry::MorphTarget;
use tria::render::Pick;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const ORIGIN: [f32; 3] = [0., 0., 8.];
pub(super) const DIRECTION: [f32; 3] = [0., 0., -2.];
pub(super) const CAP: u32 = 7;
const UV: [f32; 2] = [0.25, 0.75];

pub(super) struct Fixture {
    pub engine: TriaEngine,
    pub front: u32,
    pub tie: u32,
    pub off: u32,
    pub styled: u32,
    pub point: u32,
    pub masked: u32,
}

pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(&ORIGIN, &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}

fn geometry(
    e: &mut TriaEngine,
    positions: Vec<f32>,
    indices: Vec<u32>,
    topology: Option<&str>,
) -> u32 {
    let uvs = UV.repeat(positions.len() / 3);
    e.create_geometry(
        positions,
        Some(indices),
        None,
        Some(uvs),
        None,
        None,
        None,
        topology.map(str::to_owned),
    )
    .unwrap()
}

fn tri(e: &mut TriaEngine, z: f32) -> u32 {
    geometry(
        e,
        vec![-1., -1., z, 1., -1., z, 0., 1., z],
        vec![2, 1, 0],
        None,
    )
}

fn add(e: &mut TriaEngine, name: &str, g: u32, m: u32, x: f32, z: f32, visible: bool) -> u32 {
    e.add_node(
        name,
        None,
        Some(g),
        Some(m),
        &[x, 0., z, 0., 0., 0., 1., 1., 1., 1.],
        visible,
    )
    .unwrap()
}

pub(super) fn fixture() -> Fixture {
    let mut e = engine();
    let red = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let green = e
        .set_material(
            None,
            "unlit,baseColor,line",
            &[1., 0., 1., 0., 1., 8., 0., 0., 0., 0.],
        )
        .unwrap();
    let front_g = geometry(
        &mut e,
        vec![
            -1., -1., 1., 1., -1., 1., 0., 1., 1., -1., -1., 2., 1., -1., 2., 0., 1., 2.,
        ],
        vec![0, 1, 2, 3, 4, 5],
        None,
    );
    let far_g = tri(&mut e, 0.);
    let line = geometry(
        &mut e,
        vec![-1., 0., 0., 1., 0., 0.],
        vec![0, 1],
        Some("lines"),
    );
    let points = geometry(&mut e, vec![0., 0., 0.], vec![0], Some("points"));
    let front = add(&mut e, "front(two triangles)", front_g, red, 0., 0., true);
    // Two distinct attachments on the same node must not be merged.
    e.stage
        .attach(
            *e.nodes.get(front).unwrap(),
            e.geometries.get(far_g).unwrap().handle,
            *e.materials.get(red).unwrap(),
        )
        .unwrap();
    let tie = add(&mut e, "tie(back winding)", far_g, red, 0., 0., true);
    let off = add(&mut e, "off camera", far_g, red, 12., 0., true);
    let behind = add(&mut e, "behind ray", far_g, red, 0., 10., true);
    let styled = add(&mut e, "styled line", line, green, 0., 3., true);
    let point = add(&mut e, "raw point", points, red, 0., 4., true);
    let hidden = add(&mut e, "hidden", far_g, red, 0., 5., false);
    let masked = add(&mut e, "inactive layer", far_g, red, 0., 6., true);
    for id in [front, tie, off, behind, styled, point, hidden] {
        e.set_node_draw_layer_mask(id, 1).unwrap();
    }
    e.set_node_draw_layer_mask(masked, 2).unwrap();
    e.set_active_draw_layer_mask(1);
    Fixture {
        engine: e,
        front,
        tie,
        off,
        styled,
        point,
        masked,
    }
}

pub(super) fn frame(e: &TriaEngine) -> Frame {
    let (view, projection, eye) = e.active_camera_matrices().unwrap();
    e.stage
        .extract_with_camera(view, projection, eye, false)
        .unwrap()
}

pub(super) fn invalid_pose() -> TriaEngine {
    let (mut e, id) = posed_fixture();
    // Finite authored inputs but 2*MAX in the represented pose. No render or
    // camera intersection is needed to reject the invalid full snapshot.
    e.stage
        .set_node_morph_weights(*e.nodes.get(id).unwrap(), vec![f32::MAX]);
    let (v, p, eye) = e.active_camera_matrices().unwrap();
    assert!(
        e.stage
            .extract_with_camera(v, p, eye, false)
            .and_then(|f| f.picker().map(|_| ()))
            .is_err()
    );
    e
}

pub(super) fn reference(e: &TriaEngine, origin: [f32; 3], direction: [f32; 3]) -> Vec<Pick> {
    let f = frame(e);
    let ray = Ray::new(Vec3::from_array(origin), Vec3::from_array(direction)).unwrap();
    // Independent old one-off exact per-draw loop, rather than trusting the
    // new bridge or BVH's ordering and tie logic.
    let mut expected: Vec<_> = (0..f.draws.len())
        .filter_map(|i| f.pick_filtered(ray, |ordinal, _| ordinal == i))
        .collect();
    expected.sort_unstable_by(|a, b| {
        a.distance
            .partial_cmp(&b.distance)
            .unwrap()
            .then(a.draw.cmp(&b.draw))
    });
    let p = f.picker().unwrap();
    let actual = p.pick_draw_hits(ray);
    assert_eq!(actual, expected);
    assert_eq!(p.pick(ray), expected.first().copied());
    actual
}

pub(super) fn packet(e: &TriaEngine, hits: &[Pick]) -> Vec<f64> {
    hits.iter()
        .flat_map(|hit| {
            let [x, y, z] = hit.position.to_array().map(f64::from);
            let [u, v] = hit.uv.map(f64::from);
            [
                f64::from(e.node_numbers[&hit.node]),
                hit.draw as f64,
                f64::from(hit.distance),
                x,
                y,
                z,
                u,
                v,
                hit.triangle as f64,
            ]
        })
        .collect()
}

pub(super) fn analytic(f: &Fixture) {
    let e = &f.engine;
    assert_eq!(frame(e).draws.len(), CAP as usize);
    let hits = reference(e, ORIGIN, DIRECTION);
    assert_eq!(hits.len(), 3);
    assert_eq!(e.node_numbers[&hits[0].node], f.front);
    assert_eq!(hits[0].distance, 6.);
    assert_eq!(hits[0].triangle, 1); // farther triangle of this draw is NOT another hit
    assert_eq!(hits[0].position, Vec3::new(0., 0., 2.));
    assert_eq!(hits[0].uv, UV);
    let mut nodes = hits[1..]
        .iter()
        .map(|h| e.node_numbers[&h.node])
        .collect::<Vec<_>>();
    nodes.sort_unstable();
    let mut want = [f.front, f.tie];
    want.sort_unstable();
    assert_eq!(nodes, want);
    assert!(hits[1].draw < hits[2].draw);
    for h in &hits[1..] {
        assert_eq!(h.distance, 8.);
        assert_eq!(h.triangle, 0);
        assert_eq!(h.position, Vec3::ZERO);
        assert_eq!(h.uv, UV);
    }
    let off = reference(e, [12., 0., 8.], DIRECTION);
    assert_eq!(off.len(), 1);
    assert_eq!(e.node_numbers[&off[0].node], f.off);
    assert_eq!(off[0].position, Vec3::new(12., 0., 0.));
    assert!(reference(e, [20., 0., 8.], DIRECTION).is_empty());
    // Closed ray starts on the triangle; numeric signed-zero distance is a hit.
    let zero = reference(e, [0., 0., 0.], DIRECTION);
    assert_eq!(zero.len(), 2);
    assert!(zero.iter().all(|h| h.distance == 0.));
}

pub(super) fn posed_fixture() -> (TriaEngine, u32) {
    let mut e = engine();
    let m = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let g = tri(&mut e, 0.);
    let handle = e.geometries.get(g).unwrap().handle;
    let mut posed = e.stage.meshes.get(handle).unwrap().as_ref().clone();
    posed
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0., 0., 2.]; 3],
            ..Default::default()
        }])
        .unwrap();
    assert!(e.stage.meshes.replace(handle, posed).is_some());
    let n = add(&mut e, "pose", g, m, 0., 0., true);
    e.stage
        .set_node_morph_weights(*e.nodes.get(n).unwrap(), vec![0.5]);
    (e, n)
}

#[test]
fn r74_draw_hits_native_existing_controls() {
    let mut f = fixture();
    analytic(&f);
    let before = f.engine.telemetry_json();
    assert_eq!(f.engine.pick_ndc(0., 0.).unwrap()[0], f64::from(f.front));
    assert_eq!(
        f.engine.pick_pixel(W / 2, H / 2).unwrap()[0],
        f64::from(f.styled)
    );
    assert_eq!(
        f.engine
            .pick_raw_ray(&ORIGIN, &DIRECTION, 0., 0., 8.)
            .unwrap()[0],
        f64::from(f.point)
    );
    assert_eq!(f.engine.telemetry_json(), before);
    let rgba = f.engine.render_cpu().unwrap();
    assert_eq!(rgba.len(), (W * H * 4) as usize);
    let at = ((H / 2 * W + W / 2) * 4) as usize;
    // Raw point color writes one central pixel in front of the styled band.
    // Pixel picking intentionally does not report that unstyled point.
    assert_eq!(&rgba[at..at + 4], &[255, 0, 0, 255]);
    assert_eq!(&rgba[at + 4..at + 8], &[0, 255, 0, 255]);
    let (mut posed, node) = posed_fixture();
    let h = reference(&posed, ORIGIN, DIRECTION);
    assert_eq!(h.len(), 1);
    assert_eq!(posed.node_numbers[&h[0].node], node);
    assert_eq!(h[0].distance, 7.);
    assert_eq!(h[0].position, Vec3::new(0., 0., 1.));
    assert_eq!(h[0].uv, UV);
    assert_eq!(posed.pick_ndc(0., 0.).unwrap()[0], f64::from(node));
    let _ = invalid_pose();
    println!(
        "R74_DRAW_HITS native_control=true per_draw=true same_node=true tie=true off_camera=true active_layers=true zero_distance=true morph_pose=true invalid_full_snapshot=true legacy_triangle_pixel_raw=true raw_center_styled_adjacent=true no_render_query=true"
    );
}
