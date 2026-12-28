//! Independent old ordered draw and original triangle coordinate controls.
use super::*;
use tria::geometry::MorphTarget;
use tria::render::Pick;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const EYE: [f32; 3] = [0., 0., 8.];
pub(super) const ORIGIN: [f32; 3] = [12.5, 0.25, 8.];
pub(super) const DIRECTION: [f32; 3] = [0., 0., -2.];
pub(super) const CAP: u32 = 8;
pub(super) const WEIGHTS: [f64; 3] = [0.625, 0.25, 0.125];

fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    perspective(&mut e);
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
pub(super) fn perspective(e: &mut TriaEngine) {
    e.set_camera_with_up(&EYE, &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
}
fn material(e: &mut TriaEngine) -> u32 {
    e.set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap()
}
fn geometry(
    e: &mut TriaEngine,
    p: Vec<f32>,
    i: Vec<u32>,
    uv: Option<Vec<f32>>,
    topology: Option<&str>,
) -> u32 {
    e.create_geometry(
        p,
        Some(i),
        None,
        uv,
        None,
        None,
        None,
        topology.map(str::to_owned),
    )
    .unwrap()
}
fn front(e: &mut TriaEngine) -> u32 {
    // Stored B,C,A for near and far, FAR face first. Winning face ordinal1 [2,0,1].
    geometry(
        e,
        vec![
            14., 0., 2., 12., 2., 2., 12., 0., 2., 14., 0., 1., 12., 2., 1., 12., 0., 1.,
        ],
        vec![5, 3, 4, 2, 0, 1],
        Some(vec![1., 0., 0., 1., 0., 0., 1., 0., 0., 1., 0., 0.]),
        None,
    )
}
fn back(e: &mut TriaEngine) -> u32 {
    // Stored A,C,B; reversed winding and original triplet [1,2,0].
    geometry(
        e,
        vec![12., 0., 0., 12., 2., 0., 14., 0., 0.],
        vec![1, 2, 0],
        Some(vec![0., 0., 0., 1., 1., 0.]),
        None,
    )
}
fn trs(x: f32, y: f32, z: f32, s: [f32; 3]) -> [f32; 10] {
    [x, y, z, 0., 0., 0., 1., s[0], s[1], s[2]]
}
fn add(e: &mut TriaEngine, name: &str, g: u32, m: u32, x: f32, z: f32) -> u32 {
    e.add_node(name, None, Some(g), Some(m), &trs(x, 0., z, [1.; 3]), true)
        .unwrap()
}
pub(super) struct Fixture {
    pub e: TriaEngine,
    pub front: u32,
    pub tie: u32,
    pub other: u32,
    pub masked: u32,
    pub raw_point: u32,
}
pub(super) fn fixture() -> Fixture {
    let mut e = engine();
    let m = material(&mut e);
    let fg = front(&mut e);
    let bg = back(&mut e);
    let front = add(&mut e, "near/front", fg, m, 0., 0.);
    // Same node, distinct retained draw and authored source triplet.
    e.stage
        .attach(
            *e.nodes.get(front).unwrap(),
            e.geometries.get(bg).unwrap().handle,
            *e.materials.get(m).unwrap(),
        )
        .unwrap();
    let tie = add(&mut e, "far/tie", bg, m, 0., 0.);
    let other = add(&mut e, "other offscreen", bg, m, 8., 0.);
    let behind = add(&mut e, "behind ray", bg, m, 0., 10.);
    let lg = geometry(
        &mut e,
        vec![12., 0.25, 3., 14., 0.25, 3.],
        vec![0, 1],
        None,
        Some("lines"),
    );
    let line = add(&mut e, "raw line", lg, m, 0., 0.);
    let pg = geometry(&mut e, vec![12.5, 0.25, 4.], vec![0], None, Some("points"));
    let raw_point = add(&mut e, "raw point", pg, m, 0., 0.);
    let marker = geometry(&mut e, vec![0., 0., 0.], vec![0], None, Some("points"));
    let marker = add(&mut e, "visible red marker", marker, m, 0., 0.);
    let group = e
        .add_node(
            "hidden ancestor",
            None,
            None,
            None,
            &trs(0., 0., 0., [1.; 3]),
            false,
        )
        .unwrap();
    let child = e
        .add_node(
            "visible but ancestor hidden",
            Some(group),
            Some(bg),
            Some(m),
            &trs(0., 0., 5., [1.; 3]),
            true,
        )
        .unwrap();
    let masked = add(&mut e, "other layer", bg, m, 0., 6.);
    for id in [front, tie, other, behind, line, raw_point, marker, child] {
        e.set_node_draw_layer_mask(id, 1).unwrap();
    }
    e.set_node_draw_layer_mask(masked, 2).unwrap();
    e.set_active_draw_layer_mask(1);
    Fixture {
        e,
        front,
        tie,
        other,
        masked,
        raw_point,
    }
}
pub(super) fn literal() -> Vec<u8> {
    let mut b = [0u8, 0, 0, 255].repeat((W * H) as usize);
    let i = ((H / 2 * W + W / 2) * 4) as usize;
    b[i..i + 4].copy_from_slice(&[255, 0, 0, 255]);
    b
}
#[derive(Debug, PartialEq)]
pub(super) struct State {
    ids: Vec<u32>,
    json: Option<String>,
    glb: Vec<u8>,
    png: Option<Vec<u8>>,
    telemetry: String,
    camera: Vec<f32>,
    bounds: Vec<f32>,
    up: Vec<f32>,
}
pub(super) fn state(e: &TriaEngine) -> State {
    State {
        ids: e.find_nodes(None, None).unwrap(),
        json: e
            .orthographic_camera
            .is_none()
            .then(|| e.export_scene_json().unwrap()),
        glb: e.export_scene_glb(false).unwrap(),
        png: e.export_png().ok(),
        telemetry: e.telemetry_json(),
        camera: e.camera_values(),
        bounds: e.orthographic_camera_bounds_values(),
        up: e.camera_up(),
    }
}
fn frame(e: &TriaEngine) -> Frame {
    let (v, p, eye) = e.active_camera_matrices().unwrap();
    e.stage.extract_with_camera(v, p, eye, false).unwrap()
}
pub(super) fn legacy(e: &mut TriaEngine, o: [f32; 3], cap: u32) -> Vec<f64> {
    let f = frame(e);
    let ray = Ray::new(Vec3::from_array(o), Vec3::from_array(DIRECTION)).unwrap();
    // Existing independent one-off per-draw loop rather than new ABI or query.
    let mut want: Vec<Pick> = (0..f.draws.len())
        .filter_map(|draw| f.pick_filtered(ray, |n, _| n == draw))
        .collect();
    want.sort_unstable_by(|a, b| {
        a.distance
            .partial_cmp(&b.distance)
            .unwrap()
            .then(a.draw.cmp(&b.draw))
    });
    assert_eq!(f.picker().unwrap().pick_draw_hits(ray), want);
    let packet: Vec<f64> = want
        .iter()
        .flat_map(|h| {
            let [x, y, z] = h.position.to_array().map(f64::from);
            let [u, v] = h.uv.map(f64::from);
            [
                f64::from(e.node_numbers[&h.node]),
                h.draw as f64,
                f64::from(h.distance),
                x,
                y,
                z,
                u,
                v,
                h.triangle as f64,
            ]
        })
        .collect();
    let raw = e.pick_draw_hits(&o, &DIRECTION, cap).unwrap();
    assert_eq!(raw, packet);
    raw
}
pub(super) fn surface_reference(
    e: &mut TriaEngine,
    o: [f32; 3],
    cap: u32,
    abc: [f64; 3],
) -> Vec<f64> {
    // Literal analytic A/B/C weights, not reconstructed from rounded hit.
    let old = legacy(e, o, cap);
    let f = frame(e);
    let mut expected = Vec::new();
    for row in old.as_chunks::<9>().0 {
        assert_eq!([row[3], row[4]], [f64::from(o[0]), f64::from(o[1])]);
        assert_eq!(row[5], f64::from(o[2]) - row[2]);
        assert_eq!([row[6], row[7]], [abc[1], abc[2]]);
        let (vertices, weights) = if row[8] == 1. {
            ([2u32, 0, 1], abc)
        } else {
            assert_eq!(row[8], 0.);
            ([1u32, 2, 0], [abc[2], abc[1], abc[0]])
        };
        let i = row[8] as usize * 3;
        assert_eq!(
            &f.draws[row[1] as usize].mesh.indices()[i..i + 3],
            &vertices
        );
        expected.extend(row);
        expected.extend(vertices.map(f64::from));
        expected.extend(weights);
    }
    expected
}
pub(super) fn ordered(f: &mut Fixture) -> Vec<f64> {
    assert_eq!(frame(&f.e).draws.len(), CAP as usize);
    let raw = surface_reference(&mut f.e, ORIGIN, CAP, WEIGHTS);
    let rows = raw.as_chunks::<15>().0;
    assert_eq!(rows.len(), 3);
    assert_eq!(
        [rows[0][0], rows[0][2], rows[0][8]],
        [f64::from(f.front), 6., 1.]
    );
    let mut tied = [rows[1][0], rows[2][0]];
    tied.sort_unstable_by(|a, b| a.partial_cmp(b).unwrap());
    let mut wanted = [f64::from(f.front), f64::from(f.tie)];
    wanted.sort_unstable_by(|a, b| a.partial_cmp(b).unwrap());
    assert_eq!(tied, wanted);
    assert!(rows[1][1] < rows[2][1] && rows[1][2] == 8. && rows[2][2] == 8.);
    assert_eq!(&rows[0][9..], &[2., 0., 1., 0.625, 0.25, 0.125]);
    assert_eq!(&rows[1][9..], &[1., 2., 0., 0.125, 0.25, 0.625]);
    assert_eq!(&rows[2][9..], &rows[1][9..]);
    raw
}
pub(super) fn reflected() -> (TriaEngine, u32) {
    let mut e = engine();
    let m = material(&mut e);
    let g = back(&mut e);
    let p = e
        .add_node(
            "reflected nonuniform parent",
            None,
            None,
            None,
            &trs(40., 0., 0., [-2., 0.5, 1.]),
            true,
        )
        .unwrap();
    let n = e
        .add_node(
            "indexed child",
            Some(p),
            Some(g),
            Some(m),
            &trs(0., 0., 0., [1.; 3]),
            true,
        )
        .unwrap();
    (e, n)
}
pub(super) fn posed() -> (TriaEngine, u32) {
    let mut e = engine();
    let m = material(&mut e);
    let g = back(&mut e);
    let handle = e.geometries.get(g).unwrap().handle;
    let mut mesh = e
        .stage
        .meshes
        .get(handle)
        .unwrap()
        .as_ref()
        .clone()
        .with_skinning(vec![[0; 4]; 3], vec![[1., 0., 0., 0.]; 3])
        .unwrap();
    // Stretch B by 2*.5; joint translation (.25,.25,1) then model z -.5.
    // A=(12.25,.25,.5), B=(15.25,.25,.5), C=(12.25,2.25,.5).
    // Ray at (13,.5,.5) gives exact [.625,.25,.125], not the rest weights.
    mesh.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.; 3], [0.; 3], [2., 0., 0.]],
        ..Default::default()
    }])
    .unwrap();
    assert!(e.stage.meshes.replace(handle, mesh).is_some());
    let id = e
        .add_node(
            "morph then skin",
            None,
            None,
            None,
            &trs(0., 0., -0.5, [1.; 3]),
            true,
        )
        .unwrap();
    let n = *e.nodes.get(id).unwrap();
    e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(Vec3::new(
            0.25, 0.25, 1.,
        ))]));
    e.stage
        .attach_skinned(n, handle, *e.materials.get(m).unwrap(), Some(0))
        .unwrap();
    e.stage.set_node_morph_weights(n, vec![0.5]);
    (e, id)
}
pub(super) fn invalid_pose() -> TriaEngine {
    let (mut e, id) = posed();
    e.stage
        .set_node_morph_weights(*e.nodes.get(id).unwrap(), vec![f32::MAX]);
    e
}
pub(super) fn legacy_picks(f: &mut Fixture) {
    assert!(f.e.pick_ndc(0., 0.).unwrap().is_empty());
    assert!(f.e.pick_pixel(W / 2, H / 2).unwrap().is_empty());
    let p = f.e.pick_raw_ray(&ORIGIN, &DIRECTION, 0., 0., 8.).unwrap();
    assert_eq!(p[0], f64::from(f.raw_point));
    assert_eq!(p[7], 4.);
}
#[test]
fn r85_draw_surface_native_existing_controls() {
    let mut f = fixture();
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let before = state(&f.e);
    ordered(&mut f);
    legacy_picks(&mut f);
    for (o, w) in [
        ([12., 0., 8.], [1., 0., 0.]),
        ([13., 0., 8.], [0.5, 0.5, 0.]),
        ([12., 1., 8.], [0.5, 0., 0.5]),
    ] {
        assert_eq!(surface_reference(&mut f.e, o, CAP, w).len(), 45);
    }
    let off = surface_reference(&mut f.e, [20.5, 0.25, 8.], CAP, WEIGHTS);
    assert_eq!(off.len(), 15);
    assert_eq!(off[0], f64::from(f.other));
    assert!(surface_reference(&mut f.e, [30., 0.25, 8.], CAP, WEIGHTS).is_empty());
    let zero = surface_reference(&mut f.e, [12.5, 0.25, 0.], CAP, WEIGHTS);
    assert_eq!(zero.len(), 30);
    assert_eq!(zero[2], 0.);
    assert_eq!(zero[17], 0.);
    assert_eq!(state(&f.e), before);
    f.e.set_active_draw_layer_mask(2);
    let layer = surface_reference(&mut f.e, ORIGIN, 1, WEIGHTS);
    assert_eq!(layer.len(), 15);
    assert_eq!(layer[0], f64::from(f.masked));
    assert_eq!(layer[2], 2.);
    f.e.set_active_draw_layer_mask(0);
    assert!(legacy(&mut f.e, ORIGIN, 1).is_empty());
    f.e.set_active_draw_layer_mask(1);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let (mut r, n) = reflected();
    let raw = surface_reference(&mut r, [15., 0.125, 8.], 1, WEIGHTS);
    assert_eq!(raw.len(), 15);
    assert_eq!([raw[0], raw[2]], [f64::from(n), 8.]);
    let (mut p, n) = posed();
    let raw = surface_reference(&mut p, [13., 0.5, 8.], 1, WEIGHTS);
    assert_eq!(raw.len(), 15);
    assert_eq!([raw[0], raw[2], raw[5]], [f64::from(n), 7.5, 0.5]);
    let mut bad = invalid_pose();
    assert!(bad.pick_draw_hits(&[30., 0., 8.], &DIRECTION, 1).is_err());
    println!(
        "R85_DRAW_SURFACE_NATIVE old_reference=true original_winding=true near_per_draw=true same_node=true tie=true edge_vertex=true off_camera=true zero_distance=true active_layers=true reflected_nonuniform=true morph_skin_pose=true invalid_pose=true complete_rgba=true old_raw9=true no_render_query=true"
    );
}
