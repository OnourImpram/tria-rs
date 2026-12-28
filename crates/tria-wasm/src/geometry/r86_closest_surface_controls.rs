//! Independent already-supported R71 static mesh closest-point controls.
use super::*;
use std::sync::Arc;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const CANDIDATES: [[f32; 3]; 6] = [
    [1., -1., -1.],
    [1., 1., -1.],
    [1., 0., 1.],
    [-1., 2., -1.],
    [1., 2., -1.],
    [0., 2., 1.],
];
pub(super) const ORDER: [u32; 6] = [0, 1, 2, 3, 4, 5];
const SWAP: [u32; 6] = [3, 4, 5, 0, 1, 2];
pub(super) const TRI: [u32; 3] = [0, 1, 2];
const OVERFLOW: [[f32; 3]; 6] = [
    [0., -1., -1.],
    [0., 1., -1.],
    [0., 0., 1.],
    [2., -1., -1.],
    [2., 1., -1.],
    [2., 0., 1.],
];
const Q: [f32; 3] = [0.; 3];
pub(super) const BARY: [f32; 3] = [0.25, 0.25, 0.5];
pub(super) const CAP: u32 = 250_000;

fn vertices(p: &[[f32; 3]]) -> Vec<Vertex> {
    p.iter()
        .map(|&p| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::Z,
            uv: [0.25, 0.75],
        })
        .collect()
}
pub(super) fn triangle(p: &[[f32; 3]], i: &[u32]) -> MeshData {
    MeshData::from_vertices(vertices(p), i.to_vec()).unwrap()
}
pub(super) fn install(e: &mut TriaEngine, mesh: MeshData) -> u32 {
    let handle = e.stage.meshes.insert(mesh);
    e.geometries.insert(Geometry::imported(handle))
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(
        e.stage
            .meshes
            .get(e.geometries.get(id).unwrap().handle)
            .unwrap(),
    )
}
pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.stage.post_process.tone_map = tria::render::ToneMapMode::Linear;
    let marker = install(
        &mut e,
        MeshData::from_points(vertices(&[Q]), vec![0]).unwrap(),
    );
    let material = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    e.add_node(
        "visible red marker",
        None,
        Some(marker),
        Some(material),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
    e
}
pub(super) fn literal() -> Vec<u8> {
    let mut b = [0u8, 0, 0, 255].repeat((W * H) as usize);
    let i = (4 * (H / 2 * W + W / 2)) as usize;
    b[i..i + 4].copy_from_slice(&[255, 0, 0, 255]);
    b
}
#[derive(Debug, PartialEq)]
pub(super) struct State {
    counts: [usize; 5],
    ids: Vec<u32>,
    json: String,
    glb: Vec<u8>,
    png: Option<Vec<u8>>,
    telemetry: String,
    camera: Vec<f32>,
}
pub(super) fn state(e: &TriaEngine) -> State {
    State {
        counts: [
            e.geometries.len(),
            e.stage.meshes.len(),
            e.nodes.len(),
            e.materials.len(),
            e.textures.len(),
        ],
        ids: e.find_nodes(None, None).unwrap(),
        json: e.export_scene_json().unwrap(),
        glb: e.export_scene_glb(false).unwrap(),
        png: e.export_png().ok(),
        telemetry: e.telemetry_json(),
        camera: e.camera_values(),
    }
}
pub(super) fn scaled() -> Mat4 {
    Mat4::from_scale(Vec3::new(4., 1., 2.))
}
fn reflected() -> Mat4 {
    Mat4::from_cols([
        0., 4., 0., 0., 1., 0., 0., 0., 0., 0., 2., 0., 8., -3., 1., 1.,
    ])
}
fn shear() -> Mat4 {
    Mat4::from_cols([
        1., 0., 0., 0., 2., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ])
}
pub(super) fn below(v: f32) -> f32 {
    f32::from_bits(v.to_bits() - 1)
}
pub(super) struct Fixture {
    pub e: TriaEngine,
    pub candidate: u32,
    reordered: u32,
    sheet: u32,
    collapsed: u32,
    overflow: u32,
    unused: u32,
    line: u32,
    point: u32,
    empty: u32,
}
pub(super) fn fixture() -> Fixture {
    let mut e = owner();
    let candidate = install(&mut e, triangle(&CANDIDATES, &ORDER));
    let reordered = install(&mut e, triangle(&CANDIDATES, &SWAP));
    let sheet = install(
        &mut e,
        triangle(&[[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]], &TRI),
    );
    let collapsed = install(
        &mut e,
        triangle(&[[0., 0., 0.], [4., 0., 0.], [0., 0., 4.]], &TRI),
    );
    let overflow = install(&mut e, triangle(&OVERFLOW, &ORDER));
    let unused = install(&mut e, triangle(&OVERFLOW, &TRI));
    let line = install(
        &mut e,
        MeshData::from_lines(vertices(&[Q, [1., 0., 0.]]), vec![0, 1]).unwrap(),
    );
    let point = install(
        &mut e,
        MeshData::from_points(vertices(&[Q]), vec![0]).unwrap(),
    );
    let empty = install(&mut e, triangle(&[], &[]));
    // Geometry query takes only its explicit model matrix; hidden scene placement
    // and active draw layers must not establish an implicit world transform.
    let material = e.set_material(None, "unlit", &[1.]).unwrap();
    let n = e
        .add_node(
            "hidden translated candidate",
            None,
            Some(candidate),
            Some(material),
            &[12., 0., 0., 0., 0., 0., 1., 2., 1., 1.],
            false,
        )
        .unwrap();
    e.set_node_draw_layer_mask(n, 2).unwrap();
    e.set_active_draw_layer_mask(1);
    Fixture {
        e,
        candidate,
        reordered,
        sheet,
        collapsed,
        overflow,
        unused,
        line,
        point,
        empty,
    }
}
pub(super) fn packet(triangle: usize, d: f32, p: [f32; 3], i: [u32; 3], w: [f32; 3]) -> Vec<f64> {
    let mut result = vec![triangle as f64, f64::from(d)];
    result.extend(p.map(f64::from));
    result.extend(i.map(f64::from));
    result.extend(w.map(f64::from));
    result
}
pub(super) struct Sample {
    pub id: u32,
    pub point: [f32; 3],
    pub cutoff: f32,
    pub matrix: Option<Mat4>,
    pub expected: Vec<f64>,
}
pub(super) fn samples(f: &Fixture) -> Vec<Sample> {
    let local = packet(0, 1., [1., 0., 0.], TRI, BARY);
    let scaled_hit = packet(1, 2., [0., 2., 0.], [3, 4, 5], BARY);
    let tie = Mat4::from_scale(Vec3::new(2., 1., 1.));
    let huge = Mat4::from_scale(Vec3::new(f32::MAX, 1., 1.));
    let s = |id, point, cutoff, matrix, expected| Sample {
        id,
        point,
        cutoff,
        matrix,
        expected,
    };
    vec![
        s(f.candidate, Q, 1., None, local.clone()),
        s(f.candidate, Q, below(1.), None, vec![]),
        s(f.candidate, Q, 0., None, vec![]),
        s(f.candidate, Q, 2., Some(scaled()), scaled_hit),
        s(f.candidate, Q, below(2.), Some(scaled()), vec![]),
        s(f.candidate, Q, 1., Some(Mat4::IDENTITY), local),
        s(
            f.candidate,
            Q,
            2.,
            Some(tie),
            packet(0, 2., [2., 0., 0.], TRI, BARY),
        ),
        s(
            f.reordered,
            Q,
            2.,
            Some(tie),
            packet(0, 2., [0., 2., 0.], [3, 4, 5], BARY),
        ),
        s(
            f.candidate,
            [8., -3., 1.],
            2.,
            Some(reflected()),
            packet(1, 2., [10., -3., 1.], [3, 4, 5], BARY),
        ),
        s(
            f.sheet,
            [1.5, 0.5, 3.],
            3.,
            Some(shear()),
            packet(0, 3., [1.5, 0.5, 0.], TRI, [0.5, 0.25, 0.25]),
        ),
        s(
            f.collapsed,
            [1., 0., 1.],
            1.,
            Some(Mat4::from_scale(Vec3::new(0., 1., 1.))),
            packet(0, 1., [0., 0., 1.], TRI, [0., 0.75, 0.25]),
        ),
        // Already-certified R71 ordinary exact-zero point. No lost-subtraction
        // or unresolved-zero case: the independent R86 geometry fix is not needed.
        s(
            f.collapsed,
            Q,
            0.,
            Some(Mat4::from_scale(Vec3::ZERO)),
            packet(0, 0., Q, TRI, [1., 0., 0.]),
        ),
        s(f.overflow, [0.5, 0., 0.], 0.5, Some(huge), vec![]),
        s(
            f.unused,
            [0.5, 0., 0.],
            0.5,
            Some(huge),
            packet(0, 0.5, Q, TRI, BARY),
        ),
        s(f.line, Q, 2., None, vec![]),
        s(f.point, Q, 2., Some(Mat4::IDENTITY), vec![]),
        s(f.empty, Q, 2., None, vec![]),
    ]
}
pub(super) fn existing(e: &TriaEngine, s: &Sample) -> Vec<f64> {
    let m = allocation(e, s.id);
    let q = Vec3::from_array(s.point);
    let h = match s.matrix {
        Some(matrix) => m
            .closest_surface_point_world(q, s.cutoff, matrix)
            .map(|h| (h.triangle, h.distance, h.position, h.barycentric)),
        None => m
            .closest_surface_point(q, s.cutoff)
            .map(|h| (h.triangle, h.distance, h.position, h.barycentric)),
    };
    h.map_or_else(Vec::new, |(n, d, p, w)| {
        let triplet = m.indices().as_chunks::<3>().0[n];
        packet(n, d, p.to_array(), triplet, w)
    })
}
#[test]
fn r86_closest_surface_native_existing_controls() {
    let mut f = fixture();
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let before = state(&f.e);
    let mesh = allocation(&f.e, f.candidate);
    let wire =
        f.e.geometry_mesh_snapshot(f.candidate, 64 * 1024 * 1024)
            .unwrap();
    for s in samples(&f) {
        assert_eq!(existing(&f.e, &s), s.expected);
    }
    assert!(Arc::ptr_eq(&mesh, &allocation(&f.e, f.candidate)));
    assert_eq!(
        f.e.geometry_mesh_snapshot(f.candidate, 64 * 1024 * 1024)
            .unwrap(),
        wire
    );
    assert_eq!(state(&f.e), before);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    println!(
        "R86_CLOSEST_SURFACE_NATIVE old_reference=17 local_metric=true world_metric=true original_ties=true affine_reflection_shear=true closed_collapsed_segment_point=true complete_referenced_preflight=true unsupported_topology_miss=true source_exact=true complete_rgba=true no_render_query=true"
    );
}
