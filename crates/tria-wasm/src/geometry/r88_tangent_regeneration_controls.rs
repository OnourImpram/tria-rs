//! Retained native tangent maths and manual full-stream update, independent of the proposed bridge.
use super::*;
use std::sync::Arc;
use tria::geometry::compute_tangents;

pub(super) const CAP: u32 = 64 * 1024 * 1024;
pub(super) const PAYLOAD: u32 = 344;
pub(super) const P: [f32; 12] = [
    -0.25, -0.25, 0., 0.25, -0.25, 0., 0.25, 0.25, 0., -0.25, 0.25, 0.,
];
pub(super) const I: [u32; 6] = [0, 1, 2, 0, 2, 3];
pub(super) const UV: [f32; 8] = [0., 0., 1., 0., 1., 1., 0., 1.];
pub(super) const PX: [f32; 4] = [1., 0., 0., 1.];
pub(super) const MX: [f32; 4] = [1., 0., 0., -1.];
pub(super) const MY: [f32; 4] = [0., 1., 0., -1.];
pub(super) const PY: [f32; 4] = [0., 1., 0., 1.];
pub(super) const FALLBACK: [f32; 4] = [-1., 0., 0., 1.];
const SMALL: f32 = f32::from_bits((127 - 14) << 23);

pub(super) fn vertices(p: &[Vec3], uv: &[[f32; 2]]) -> Vec<Vertex> {
    p.iter()
        .zip(uv)
        .map(|(&position, &uv)| Vertex {
            position,
            normal: Vec3::Z,
            uv,
        })
        .collect()
}
pub(super) fn triangle(uv: [[f32; 2]; 3]) -> MeshData {
    MeshData::from_vertices(
        vertices(&[Vec3::ZERO, Vec3::X, Vec3::Y], &uv),
        vec![0, 1, 2],
    )
    .unwrap()
}
pub(super) struct Case {
    pub name: &'static str,
    pub mesh: MeshData,
    pub expect: Vec<[f32; 4]>,
}
pub(super) fn cases() -> Vec<Case> {
    let sample = |name, mesh, expect| Case { name, mesh, expect };
    vec![
        sample(
            "ordinary",
            triangle([[0., 0.], [1., 0.], [0., 1.]]),
            vec![PX; 3],
        ),
        sample(
            "mirror",
            triangle([[0., 0.], [1., 0.], [0., -1.]]),
            vec![MX; 3],
        ),
        sample(
            "swap",
            triangle([[0., 0.], [0., 1.], [1., 0.]]),
            vec![MY; 3],
        ),
        sample(
            "atlas",
            triangle([[0., 0.], [0., SMALL], [SMALL, 0.]]),
            vec![MY; 3],
        ),
        sample(
            "quad",
            MeshData::from_vertices(
                vertices(
                    &[Vec3::ZERO, Vec3::X, Vec3::X + Vec3::Y, Vec3::Y],
                    &[[0., 0.], [1., 0.], [1., 1.], [0., 1.]],
                ),
                I.to_vec(),
            )
            .unwrap(),
            vec![PX; 4],
        ),
        sample(
            "mixed",
            MeshData::from_vertices(
                vertices(
                    &[
                        Vec3::ZERO,
                        Vec3::X * 3.,
                        Vec3::Y,
                        Vec3::Y * (4. * SMALL),
                        Vec3::X * (-SMALL),
                    ],
                    &[[0., 0.], [1., 0.], [0., 1.], [SMALL, 0.], [0., SMALL]],
                ),
                vec![0, 1, 2, 0, 3, 4],
            )
            .unwrap(),
            vec![[0.6, 0.8, 0., 1.], PX, PX, PY, PY],
        ),
        sample("degenerate", triangle([[0., 0.]; 3]), vec![FALLBACK; 3]),
        sample(
            "unused",
            MeshData::from_vertices(
                vertices(
                    &[Vec3::ZERO, Vec3::X, Vec3::Y, Vec3::new(8., 8., 8.)],
                    &[[0., 0.], [1., 0.], [0., 1.], [0.5, 0.5]],
                ),
                vec![0, 1, 2],
            )
            .unwrap(),
            vec![PX, PX, PX, FALLBACK],
        ),
    ]
}
pub(super) fn words(t: &[[f32; 4]]) -> Vec<u32> {
    t.iter()
        .flatten()
        .map(|&x| if x == 0. { 0 } else { x.to_bits() })
        .collect()
}
pub(super) fn computed(mesh: &MeshData) -> Vec<[f32; 4]> {
    compute_tangents(mesh)
        .into_iter()
        .map(|t| [t.x, t.y, t.z, t.w])
        .collect()
}
pub(super) fn install(e: &mut TriaEngine, mesh: MeshData) -> u32 {
    let h = e.stage.meshes.insert(mesh);
    e.geometries.insert(Geometry::imported(h))
}
pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}
pub(super) fn assert_other(a: &MeshData, b: &MeshData) {
    assert_eq!(a.vertices(), b.vertices());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.uv1(), b.uv1());
    assert_eq!(a.source_uv0(), b.source_uv0());
    assert_eq!(a.colors(), b.colors());
    assert_eq!(a.joints(), b.joints());
    assert_eq!(a.weights(), b.weights());
    assert_eq!(a.morph_targets(), b.morph_targets());
}
pub(super) fn authored(e: &mut TriaEngine, smooth: bool) -> u32 {
    let id = e
        .create_geometry(
            P.to_vec(),
            Some(I.to_vec()),
            (!smooth).then(|| [0., 0., 1.].repeat(4)),
            Some(UV.to_vec()),
            Some([0.25, 0.75].repeat(4)),
            Some([1., 1., 1., 1.].repeat(4)),
            None,
            None,
        )
        .unwrap();
    let mut m = allocation(e, id).as_ref().clone();
    m.set_source_uv0(Some(vec![[0.125, 0.25]; 4])).unwrap();
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, m).is_some());
    id
}
pub(super) fn manual(e: &mut TriaEngine, id: u32, tangents: &[[f32; 4]]) {
    e.update_geometry(
        id,
        None,
        None,
        None,
        None,
        None,
        None,
        Some(tangents.iter().flatten().copied().collect()),
        None,
    )
    .unwrap();
}
fn node(e: &mut TriaEngine, name: &str, id: u32, rgb: [f64; 3], x: f32) -> u32 {
    let material = e
        .set_material(None, "unlit,baseColor", &[1., rgb[0], rgb[1], rgb[2], 1.])
        .unwrap();
    e.add_node(
        name,
        None,
        Some(id),
        Some(material),
        &[x, 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap()
}
pub(super) struct Fixture {
    pub e: TriaEngine,
    pub id: u32,
    pub copy: u32,
    pub nodes: [u32; 3],
}
pub(super) fn fixture() -> Fixture {
    let mut e = TriaEngine::new(96, 72).unwrap();
    e.set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let id = authored(&mut e, false);
    let copy = e.clone_geometry(id).unwrap();
    let nodes = [
        node(&mut e, "left", id, [1., 0., 0.], -1.),
        node(&mut e, "right", id, [0., 1., 0.], 1.),
        node(&mut e, "copy", copy, [0., 0., 1.], 0.),
    ];
    Fixture { e, id, copy, nodes }
}
pub(super) fn frame(f: &mut Fixture) -> Vec<u8> {
    let actual = f.e.render_cpu().unwrap();
    let mut expected = [0u8, 0, 0, 255].repeat(96 * 72);
    for (cx, rgba, n) in [
        (24, [255, 0, 0, 255], f.nodes[0]),
        (72, [0, 255, 0, 255], f.nodes[1]),
        (48, [0, 0, 255, 255], f.nodes[2]),
    ] {
        for y in 30..42 {
            for x in cx - 6..cx + 6 {
                let p = 4 * (y * 96 + x);
                expected[p..p + 4].copy_from_slice(&rgba);
            }
        }
        assert_eq!(
            f.e.pick_pixel(cx as u32, 36).unwrap().first().copied(),
            Some(f64::from(n))
        );
    }
    assert_eq!(actual, expected);
    expected
}
pub(super) fn attachments(f: &Fixture) {
    assert_eq!(f.e.node_geometries(f.nodes[0]).unwrap(), vec![f.id]);
    assert_eq!(f.e.node_geometries(f.nodes[1]).unwrap(), vec![f.id]);
    assert_eq!(f.e.node_geometries(f.nodes[2]).unwrap(), vec![f.copy]);
}
#[test]
fn r88_tangent_native_existing_controls() {
    for c in cases() {
        let before = c.mesh.clone();
        assert_eq!(words(&computed(&c.mesh)), words(&c.expect), "{}", c.name);
        assert_eq!(c.mesh, before);
        println!(
            "R88_TANGENT_NATIVE_CONTROL {} words={:?}",
            c.name,
            words(&computed(&c.mesh))
        );
    }
    let mut f = fixture();
    let before = frame(&mut f);
    let source = allocation(&f.e, f.id);
    let h = handle(&f.e, f.id);
    assert!(Arc::ptr_eq(&source, &allocation(&f.e, f.copy)));
    assert_eq!(static_mesh_payload(&source), Some((PAYLOAD - 64) as usize));
    let glb = f.e.export_scene_glb(false).unwrap();
    let telemetry = f.e.telemetry_json();
    manual(&mut f.e, f.id, &[PX; 4]);
    let now = allocation(&f.e, f.id);
    assert_other(&source, &now);
    assert_eq!(now.tangents(), Some(&[PX; 4][..]));
    assert_eq!(static_mesh_payload(&now), Some(PAYLOAD as usize));
    assert_eq!(handle(&f.e, f.id), h);
    assert!(Arc::ptr_eq(&source, &allocation(&f.e, f.copy)));
    assert_eq!(f.e.telemetry_json(), telemetry);
    attachments(&f);
    assert_ne!(f.e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut f), before);
    println!(
        "R88_TANGENT_NATIVE old_math8=true manual_stream=true exact_hidden_uv0=true shared_users=true independent_clone=true full_rgba=true glb_changed=true no_render=true"
    );
}
