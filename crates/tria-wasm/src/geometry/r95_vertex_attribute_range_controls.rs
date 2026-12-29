//! R95 old healthy full reads and authored literal range reference (test only).
use super::*;
use std::sync::Arc;

pub(super) const CAP: u32 = 64 * 1024 * 1024;
pub(super) const PAYLOAD: u32 = 504;
pub(super) const P: [f32; 18] = [
    -0.5, -0.625, -0.0, -0.25, -0.625, 0., -0.375, -0.375, 0., 0.25, -0.625, 0., 0.5, -0.625, 0.,
    0.375, -0.375, -0.0,
];
pub(super) const I: [u32; 6] = [0, 1, 2, 3, 4, 5];
pub(super) const N: [f32; 18] = [
    -0.0, 0., 2., 0., -0.0, 3., 0., 0., 4., 0., 0., 5., 0., 0., 6., -0.0, 0., 7.,
];
pub(super) const U: [f32; 12] = [
    -0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1., 0.25, 0.125, -0.0,
];
pub(super) const U1: [f32; 12] = [
    0.875, 0.75, 0.625, 0.5, 0.375, 0.25, 0.125, -0.0, 0.25, 0.5, 0.75, 1.,
];
pub(super) const U0: [f32; 12] = [
    0.0625, 0.125, 0.1875, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.5625, 0.625, -0.0, 0.75,
];
pub(super) const T: [f32; 24] = [
    2., -0.0, 0., 1., 3., 0., 0., 1., 4., 0., 0., -1., 5., 0., 0., -1., 6., 0., -0.0, 1., 7., 0.,
    0., -1.,
];
pub(super) const RED: [f32; 4] = [1., 0., 0., 1.];
pub(super) const GREEN: [f32; 4] = [0., 1., 0., 1.];
pub(super) const BLUE: [f32; 4] = [0., 0., 1., 1.];
const W: usize = 96;
const H: usize = 72;

pub(super) fn colors(c: [f32; 4]) -> Vec<f32> {
    [RED.repeat(3), c.repeat(3)].concat()
}

pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}

pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}

pub(super) fn replace(e: &mut TriaEngine, id: u32, m: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, m).is_some());
}

pub(super) fn authored(e: &mut TriaEngine) -> u32 {
    let g = e
        .create_geometry(
            P.to_vec(),
            Some(I.to_vec()),
            Some(N.to_vec()),
            Some(U.to_vec()),
            Some(U1.to_vec()),
            Some(colors(GREEN)),
            Some(T.to_vec()),
            None,
        )
        .unwrap();
    let mut m = allocation(e, g).as_ref().clone();
    m.set_source_uv0(Some(U0.as_chunks::<2>().0.to_vec()))
        .unwrap();
    replace(e, g, m);
    g
}

pub(super) fn basic(e: &mut TriaEngine, p: &[f32], i: &[u32], kind: &str) -> u32 {
    e.create_geometry(
        p.to_vec(),
        Some(i.to_vec()),
        None,
        None,
        None,
        None,
        None,
        Some(kind.into()),
    )
    .unwrap()
}

pub(super) fn whole_blue(e: &mut TriaEngine, g: u32) {
    e.update_geometry(
        g,
        None,
        None,
        None,
        None,
        None,
        Some(colors(BLUE)),
        None,
        None,
    )
    .unwrap();
}

pub(super) fn words(xs: &[f32]) -> Vec<u32> {
    xs.iter().map(|v| v.to_bits()).collect()
}

/// Literal complete R79-style packet, independently authored (not a decoder).
pub(super) fn packet(c: [f32; 4]) -> Vec<u8> {
    let mut b = Vec::new();
    for x in [1_u32, 0, 6, 6, 15] {
        b.extend(x.to_le_bytes());
    }
    for x in P
        .into_iter()
        .chain(N)
        .chain(U)
        .chain(U1)
        .chain(U0)
        .chain(colors(c))
        .chain(T)
    {
        b.extend(x.to_le_bytes());
    }
    for x in I {
        b.extend(x.to_le_bytes());
    }
    assert_eq!(b.len(), 524);
    b
}

pub(super) struct Fixture {
    pub e: TriaEngine,
    pub g: u32,
    pub copy: u32,
    pub nodes: [u32; 3],
}

pub(super) fn fixture() -> Fixture {
    let mut e = TriaEngine::new(W as u32, H as u32).unwrap();
    e.set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let g = authored(&mut e);
    let copy = e.clone_geometry(g).unwrap();
    let nodes =
        [("left", g, -1.), ("right", g, 1.), ("clone", copy, 0.)].map(|(name, geometry, x)| {
            let material = e
                .set_material(
                    None,
                    "unlit,baseColor,alphaCutoff",
                    &[1., 1., 1., 1., 1., 0.5],
                )
                .unwrap();
            e.add_node(
                name,
                None,
                Some(geometry),
                Some(material),
                &[x, 0., 0., 0., 0., 0., 1., 1., 1., 1.],
                true,
            )
            .unwrap()
        });
    Fixture { e, g, copy, nodes }
}

#[derive(Debug, PartialEq)]
pub(super) struct State {
    telemetry: String,
    counts: (usize, usize),
    nodes: [Vec<f32>; 3],
    bindings: [Vec<u32>; 3],
    packets: [Vec<u8>; 2],
    glb: Vec<u8>,
}

pub(super) fn state(f: &Fixture) -> State {
    State {
        telemetry: f.e.telemetry_json(),
        counts: (f.e.geometries.len(), f.e.stage.meshes.len()),
        nodes: f.nodes.map(|n| f.e.node_values(n).unwrap()),
        bindings: f.nodes.map(|n| f.e.node_geometries(n).unwrap()),
        packets: [f.g, f.copy].map(|g| f.e.geometry_attributes_snapshot(g, PAYLOAD).unwrap()),
        glb: f.e.export_scene_glb(false).unwrap(),
    }
}

pub(super) fn image(f: &mut Fixture, blue: bool) -> Vec<u8> {
    let actual = f.e.render_cpu().unwrap();
    let red = [255, 0, 0, 255];
    let green = [0, 255, 0, 255];
    let other = if blue { [0, 0, 255, 255] } else { green };
    let mut expected = [0, 0, 0, 255].repeat(W * H);
    for (shift, c) in [(-24_i32, other), (0, green), (24, other)] {
        for (left, rgb) in [(36_i32, red), (54_i32, c)] {
            for y in 45..51 {
                for x in left + shift..left + shift + 6 {
                    if 2 * (2 * x + 1 - 2 * (left + shift + 3)).abs() < 2 * y + 1 - 90 {
                        let at = (y as usize * W + x as usize) * 4;
                        expected[at..at + 4].copy_from_slice(&rgb);
                    }
                }
            }
        }
    }
    assert_eq!(actual, expected);
    let [a, b, c] = f.nodes;
    for (x, y, n) in [
        (15, 48, Some(a)),
        (33, 48, Some(a)),
        (63, 48, Some(b)),
        (81, 48, Some(b)),
        (39, 48, Some(c)),
        (57, 48, Some(c)),
        (57, 30, None),
    ] {
        assert_eq!(
            f.e.pick_pixel(x, y).unwrap().first().copied(),
            n.map(f64::from)
        );
    }
    actual
}

#[test]
fn r95_vertex_attribute_range_native_existing_whole_read() {
    let mut f = fixture();
    let old = allocation(&f.e, f.g);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    let before_frame = image(&mut f, false);
    let before = state(&f);
    let p = f.e.geometry_attributes_snapshot(f.g, PAYLOAD).unwrap();
    assert_eq!(p, packet(GREEN));
    assert_eq!(static_mesh_payload(&old), Some(PAYLOAD as usize));
    let mut invalid = old.as_ref().clone();
    assert!(invalid.set_uv1(Some(vec![[0., 0.]; 5])).is_err());
    assert!(
        invalid
            .set_colors(Some(vec![[f32::NAN, 0., 0., 1.]; 6]))
            .is_err()
    );
    assert_eq!(&invalid, old.as_ref());
    for cap in [0, 8, 12, 16, PAYLOAD - 1] {
        assert!(f.e.geometry_attributes_snapshot(f.g, cap).is_err());
    }
    assert!(f.e.geometry_mesh_snapshot(f.g, 12).is_err());
    let mut owned = f.e.geometry_attributes_snapshot(f.g, PAYLOAD).unwrap();
    owned.fill(0);
    assert_eq!(state(&f), before);
    let telemetry = f.e.telemetry_json();
    whole_blue(&mut f.e, f.g);
    assert_eq!(f.e.telemetry_json(), telemetry);
    let blue = f.e.geometry_attributes_snapshot(f.g, PAYLOAD).unwrap();
    assert_eq!(blue, packet(BLUE));
    assert_eq!(
        f.e.geometry_attributes_snapshot(f.copy, PAYLOAD).unwrap(),
        p
    );
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    assert_eq!(p, packet(GREEN));
    let blue_frame = image(&mut f, true);
    println!("R95_VERTEX_RANGE_NATIVE CONTROL_PACKET {p:?}");
    println!("R95_VERTEX_RANGE_NATIVE CONTROL_BLUE_PACKET {blue:?}");
    println!("R95_VERTEX_RANGE_NATIVE CONTROL_RGBA {before_frame:?}");
    println!("R95_VERTEX_RANGE_NATIVE CONTROL_BLUE_RGBA {blue_frame:?}");
    println!(
        "R95_VERTEX_RANGE_NATIVE CONTROL full_payload=504 small_whole_caps_denied=true owned=true authored_bits=true clone=true safe_setter_denials=2 no_read_mutation=true"
    );
}
