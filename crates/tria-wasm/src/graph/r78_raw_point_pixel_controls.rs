//! Independent old raw point frame reference and retained ordinary pixel/ray controls.
use super::*;
use tria::geometry::MorphTarget;
use tria::render::RawPointPixelPick;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const W2: u32 = 128;
pub(super) const OFFSET: f32 = 1. / 64.;
pub(super) const EYE: [f32; 3] = [0., 0., 8.];
pub(super) const DIRECTION: [f32; 3] = [0., 0., -1.];
pub(super) const RED: [u8; 4] = [255, 0, 0, 255];
pub(super) const GREEN: [u8; 4] = [0, 255, 0, 255];
pub(super) const BLACK: [u8; 4] = [0, 0, 0, 255];

pub(super) struct Fixture {
    pub e: TriaEngine,
    pub a: u32,
    pub b: u32,
    pub far: u32,
    pub masked: u32,
}

pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_orthographic_camera(&EYE, &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.5, 16.5)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
fn geometry(e: &mut TriaEngine, p: Vec<f32>, indices: Vec<u32>, uv: Vec<f32>, kind: &str) -> u32 {
    e.create_geometry(
        p,
        Some(indices),
        None,
        Some(uv),
        None,
        None,
        None,
        Some(kind.into()),
    )
    .unwrap()
}
fn material(e: &mut TriaEngine, rgb: [f64; 3]) -> u32 {
    e.set_material(None, "unlit,baseColor", &[1., rgb[0], rgb[1], rgb[2], 1.])
        .unwrap()
}
fn node(e: &mut TriaEngine, name: &str, geo: u32, mat: u32, visible: bool) -> u32 {
    e.add_node(
        name,
        None,
        Some(geo),
        Some(mat),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        visible,
    )
    .unwrap()
}
fn single(e: &mut TriaEngine, p: [f32; 3]) -> u32 {
    geometry(e, p.to_vec(), vec![0], vec![0.25, 0.75], "points")
}
pub(super) fn fixture() -> Fixture {
    let mut e = engine();
    let red = material(&mut e, [1., 0., 0.]);
    let blue = material(&mut e, [0., 0., 1.]);
    let green = material(&mut e, [0., 1., 0.]);
    let p = geometry(
        &mut e,
        vec![
            2., 0., 2., -2., 1.5, 2., OFFSET, -OFFSET, 2., 0., -1.5, 2., 1., -0.5, 7.5, -1., -0.5,
            -8.5, 1., 0.5, 9.,
        ],
        vec![1, 2, 2, 0, 3, 4, 5, 6],
        vec![
            0., 0., 0.125, 0.875, 0.375, 0.625, 0., 0., 0.75, 0.25, 0., 0., 0., 0.,
        ],
        "points",
    );
    let far_g = single(&mut e, [0., 0., 0.]);
    let mask_g = single(&mut e, [OFFSET, -OFFSET, 3.]);
    let hidden_g = single(&mut e, [OFFSET, -OFFSET, 4.]);
    let a = node(&mut e, "first tied point draw", p, red, true);
    let b = node(&mut e, "second tied point draw", p, red, true);
    let far = node(&mut e, "far ray point", far_g, blue, true);
    let masked = node(&mut e, "inactive closer point", mask_g, green, true);
    let hidden = node(&mut e, "hidden closer point", hidden_g, green, false);
    for id in [a, b, far, hidden] {
        e.set_node_draw_layer_mask(id, 1).unwrap();
    }
    e.set_node_draw_layer_mask(masked, 2).unwrap();
    e.set_active_draw_layer_mask(1);
    Fixture {
        e,
        a,
        b,
        far,
        masked,
    }
}
pub(super) fn frame(e: &TriaEngine) -> Frame {
    let (v, p, eye) = e.active_camera_matrices().unwrap();
    e.stage.extract_with_camera(v, p, eye, false).unwrap()
}
pub(super) fn reference(e: &TriaEngine, x: u32, y: u32) -> Option<RawPointPixelPick> {
    frame(e)
        .pick_raw_point_pixel([x, y], [e.width, e.height])
        .unwrap()
}
pub(super) fn packet(e: &TriaEngine, x: u32, y: u32) -> Vec<f64> {
    reference(e, x, y).map_or_else(Vec::new, |h| {
        let [x, y, z] = h.position.to_array().map(f64::from);
        let [u, v] = h.uv.map(f64::from);
        vec![
            f64::from(e.node_numbers[&h.node]),
            h.draw as f64,
            h.occurrence as f64,
            f64::from(h.vertex),
            f64::from(h.depth),
            x,
            y,
            z,
            u,
            v,
        ]
    })
}
pub(super) fn literal(w: u32, coords: &[[u32; 2]], colour: [u8; 4]) -> Vec<u8> {
    let mut b = BLACK.repeat((w * H) as usize);
    for [x, y] in coords {
        let i = (4 * (y * w + x)) as usize;
        b[i..i + 4].copy_from_slice(&colour);
    }
    b
}
pub(super) fn literal_red(w: u32) -> Vec<u8> {
    literal(w, &[[0, 0], [w / 2, H / 2], [w * 3 / 4, 48]], RED)
}
#[allow(clippy::too_many_arguments)]
pub(super) fn native_hit(
    e: &TriaEngine,
    px: [u32; 2],
    id: u32,
    occurrence: usize,
    vertex: u32,
    p: [f32; 3],
    depth: f32,
    uv: [f32; 2],
) -> RawPointPixelPick {
    let f = frame(e);
    let h = f
        .pick_raw_point_pixel(px, [e.width, e.height])
        .unwrap()
        .unwrap();
    assert_eq!(e.node_numbers[&h.node], id);
    assert_eq!(f.draws[h.draw].node, h.node);
    assert_eq!((h.occurrence, h.vertex), (occurrence, vertex));
    assert_eq!(h.position.to_array(), p);
    assert_eq!(h.depth, depth);
    assert_eq!(h.uv, uv);
    h
}
pub(super) fn analytic(f: &Fixture) {
    let e = &f.e;
    let w = e.width;
    let hit = native_hit(
        e,
        [w / 2, H / 2],
        f.a,
        1,
        2,
        [OFFSET, -OFFSET, 2.],
        5.5 / 16.,
        [0.375, 0.625],
    );
    native_hit(
        e,
        [0, 0],
        f.a,
        0,
        1,
        [-2., 1.5, 2.],
        5.5 / 16.,
        [0.125, 0.875],
    );
    native_hit(
        e,
        [w * 3 / 4, 48],
        f.a,
        5,
        4,
        [1., -0.5, 7.5],
        0.,
        [0.75, 0.25],
    );
    let frame = frame(e);
    let later = frame
        .draws
        .iter()
        .position(|d| d.node == *e.nodes.get(f.b).unwrap())
        .unwrap();
    assert!(hit.draw < later);
    for [x, y] in [
        [w, H / 2],
        [w / 2, H],
        [w / 4, 48],
        [w * 3 / 4, 24],
        [w - 1, H / 2],
        [w / 2, H - 1],
        [w / 2 + 1, H / 2],
    ] {
        assert!(reference(e, x, y).is_none(), "{x},{y}");
    }
}
pub(super) fn mixed(f: &mut Fixture) -> [u32; 2] {
    let e = &mut f.e;
    let blue = material(e, [0., 0., 1.]);
    let green = e
        .set_material(
            None,
            "unlit,baseColor,line",
            &[1., 0., 1., 0., 1., 8., 0., 0., 0., 0.],
        )
        .unwrap();
    let tri = geometry(
        e,
        vec![-1., -1., 4., 1., -1., 4., 0., 1., 4.],
        vec![0, 1, 2],
        vec![0.; 6],
        "triangles",
    );
    let line = geometry(
        e,
        vec![-1., 0., 5., 1., 0., 5.],
        vec![0, 1],
        vec![0.; 4],
        "lines",
    );
    let t = node(e, "ordinary nearer triangle", tri, blue, true);
    let l = node(e, "styled nearer line", line, green, true);
    e.set_node_draw_layer_mask(t, 1).unwrap();
    e.set_node_draw_layer_mask(l, 1).unwrap();
    [t, l]
}
pub(super) fn pose_fixture() -> (TriaEngine, u32) {
    let mut e = engine();
    let red = material(&mut e, [1., 0., 0.]);
    let g = single(&mut e, [0., 0., 2.]);
    let handle = e.geometries.get(g).unwrap().handle;
    let mut mesh = e
        .stage
        .meshes
        .get(handle)
        .unwrap()
        .as_ref()
        .clone()
        .with_skinning(vec![[0; 4]], vec![[1., 0., 0., 0.]])
        .unwrap();
    mesh.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.25, 0., 0.]],
        ..Default::default()
    }])
    .unwrap();
    assert!(e.stage.meshes.replace(handle, mesh).is_some());
    let id = e
        .add_node(
            "posed raw point",
            None,
            None,
            None,
            &[-0.5, 0., 0., 0., 0., 0., 1., 1., 1., 1.],
            true,
        )
        .unwrap();
    let n = *e.nodes.get(id).unwrap();
    e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(
            Vec3::Y * 0.25,
        )]));
    let m = *e.materials.get(red).unwrap();
    e.stage.attach_skinned(n, handle, m, Some(0)).unwrap();
    e.stage.set_node_morph_weights(n, vec![1.]);
    (e, id)
}

#[test]
fn r78_raw_point_pixel_native_existing_reference() {
    let mut f = fixture();
    analytic(&f);
    let before = f.e.telemetry_json();
    assert!(f.e.pick_pixel(W / 2, H / 2).unwrap().is_empty());
    assert!(f.e.pick_ndc(0., 0.).unwrap().is_empty());
    let ray = f.e.pick_raw_ray(&EYE, &DIRECTION, 0., 0., 16.).unwrap();
    assert_eq!(ray[0], f64::from(f.far));
    assert_eq!(ray[7], 8.);
    assert_eq!(f.e.telemetry_json(), before);
    assert_eq!(f.e.render_cpu().unwrap(), literal_red(W));
    f.e.resize(W2, H).unwrap();
    analytic(&f);
    assert_eq!(f.e.render_cpu().unwrap(), literal_red(W2));
    f.e.resize(W, H).unwrap();
    f.e.set_active_draw_layer_mask(2);
    native_hit(
        &f.e,
        [W / 2, H / 2],
        f.masked,
        0,
        0,
        [OFFSET, -OFFSET, 3.],
        4.5 / 16.,
        [0.25, 0.75],
    );
    assert_eq!(
        f.e.render_cpu().unwrap(),
        literal(W, &[[W / 2, H / 2]], GREEN)
    );
    f.e.set_active_draw_layer_mask(0);
    assert!(reference(&f.e, W / 2, H / 2).is_none());
    f.e.set_active_draw_layer_mask(1);
    let [tri, line] = mixed(&mut f);
    assert_eq!(f.e.pick_ndc(0., 0.).unwrap()[0], f64::from(tri));
    assert_eq!(f.e.pick_pixel(W / 2, H / 2).unwrap()[0], f64::from(line));
    native_hit(
        &f.e,
        [W / 2, H / 2],
        f.a,
        1,
        2,
        [OFFSET, -OFFSET, 2.],
        5.5 / 16.,
        [0.375, 0.625],
    );
    let (mut e, id) = pose_fixture();
    native_hit(
        &e,
        [42, 30],
        id,
        0,
        0,
        [-0.25, 0.25, 2.],
        5.5 / 16.,
        [0.25, 0.75],
    );
    assert!(reference(&e, 36, 36).is_none());
    assert_eq!(e.render_cpu().unwrap(), literal(W, &[[42, 30]], RED));
    println!(
        "R78_RAW_POINT_PIXEL_NATIVE old_reference=true analytic_full_rgba=true repeated_index=true tie_draw=true clip_edges=true near_far=true resize=true layer_masks=true legacy_triangle_styled_ray=true morph_skin_pose=true no_render_query=true"
    );
}
