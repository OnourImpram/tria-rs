//! Desired explicit additive edge writer; old source lacks this API.
use tria_geometry::to_ply_edges_bounded;
use tria_geometry::{MeshData, MeshFileError, MorphTarget, Vertex};
mod r94_ply_edge_export_support;
use r94_ply_edge_export_support::*;

const TOPO: &str = "PLY edge export requires nonempty lines";
const STREAM: &str = "PLY edge export would omit an extra vertex stream";
const COLOR: &str = "PLY edge export requires linear RGBA in [0, 1]";
const COUNT: &str = "PLY edge export requires 1 to 250000 stored vertices";
const INDEX: &str = "PLY edge export index item limit exceeded";
fn deny(m: &MeshData, cap: usize, want: &str) {
    let before = m.clone();
    assert_eq!(
        to_ply_edges_bounded(m, cap),
        Err(MeshFileError::Format(want.into()))
    );
    assert_eq!(m, &before);
}
#[test]
fn r94_ply_edges_native_owned_exact_wire() {
    let mut golds = Vec::new();
    for c in [false, true] {
        let m = direct(c);
        let gold = wire(c, false);
        let before = m.clone();
        let first = to_ply_edges_bounded(&m, gold.len()).unwrap();
        let mut second = to_ply_edges_bounded(&m, CAP).unwrap();
        assert_eq!(first, gold);
        assert_eq!(second, first);
        second.fill(0);
        assert_eq!(to_ply_edges_bounded(&m, CAP).unwrap(), first);
        check(&reopen(&first), c, false);
        assert_eq!(m, before);
        deny(
            &m,
            gold.len() - 1,
            &format!("PLY edge export exceeds maxBytes ({})", gold.len() - 1),
        );
        golds.push(first);
    }
    let edited = reopen(&wire(true, true));
    assert_eq!(
        to_ply_edges_bounded(&edited, CAP).unwrap(),
        wire(true, true)
    );
    println!(
        "R94_PLY_EDGES_CORE case=owned plain={} colored={} edited={} owned=true immutable=true reopened=true exact_caps=2",
        hex(&golds[0]),
        hex(&golds[1]),
        hex(&wire(true, true))
    );
}
#[test]
fn r94_ply_edges_native_typed_loss_and_caps() {
    let m = direct(true);
    let v = m.vertices().to_vec();
    let n = v.len();
    let mut cases = vec![
        (MeshData::from_lines(v.clone(), vec![]).unwrap(), TOPO),
        (
            MeshData::from_vertices(v.clone(), vec![0, 1, 2]).unwrap(),
            TOPO,
        ),
        (MeshData::from_points(v, vec![0, 1, 2, 3, 4]).unwrap(), TOPO),
    ];
    let mut x = m.clone();
    x.set_tangents(Some(vec![[1., 0., 0., 1.]; n])).unwrap();
    cases.push((x, STREAM));
    let mut x = m.clone();
    x.set_uv1(Some(vec![[0.; 2]; n])).unwrap();
    cases.push((x, STREAM));
    let mut x = m.clone();
    x.set_source_uv0(Some(vec![[0.; 2]; n])).unwrap();
    cases.push((x, STREAM));
    let mut x = m.clone();
    x.set_joints(Some(vec![[0; 4]; n])).unwrap();
    cases.push((x, STREAM));
    let mut x = m.clone();
    x.set_weights(Some(vec![[1., 0., 0., 0.]; n])).unwrap();
    cases.push((x, STREAM));
    let mut x = m.clone();
    x.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.125, 0., 0.]; n],
        ..Default::default()
    }])
    .unwrap();
    cases.push((x, STREAM));
    for (channel, value) in [(0, -0.125), (1, 1.25), (3, -0.125), (3, 1.25)] {
        let mut x = m.clone();
        let mut colors = RGBA;
        colors[0][channel] = value;
        x.set_colors(Some(colors.to_vec())).unwrap();
        cases.push((x, COLOR));
    }
    assert_eq!(cases.len(), 13);
    for (x, want) in &cases {
        deny(x, CAP, want);
    }
    // Invalid topology is not fabricated outside MeshData's safe constructor.
    assert!(MeshData::from_lines(m.vertices().to_vec(), vec![0]).is_err());
    assert!(MeshData::from_lines(m.vertices().to_vec(), vec![0, 5]).is_err());
    deny(&MeshData::from_lines(vec![], vec![]).unwrap(), CAP, COUNT);
    deny(&m, 0, "PLY edge export exceeds maxBytes (0)");
    deny(&m, CAP + 1, "PLY edge export maxBytes exceeds 8 MiB");
    assert_eq!(to_ply_edges_bounded(&m, 639).unwrap(), wire(true, false));
    println!(
        "R94_PLY_EDGES_CORE case=denials lossy=13 invalid_construction=2 empty=1 caps=2 immutable=true exact_errors=true"
    );
}
fn large(vertices: usize, edges: usize) -> MeshData {
    MeshData::from_lines(
        vec![
            Vertex {
                position: tria_math::Vec3::ZERO,
                normal: tria_math::Vec3::ZERO,
                uv: [0., 1.]
            };
            vertices
        ],
        vec![0; edges * 2],
    )
    .unwrap()
}
fn large_gold(vertices: usize, edges: usize) -> Vec<u8> {
    let mut b = header(vertices, edges, false);
    b.resize(b.len() + vertices * 32 + edges * 8, 0);
    b
}
#[test]
fn r94_ply_edges_native_complete_file_and_item_boundaries() {
    let a = large(250000, 48540);
    let good = large_gold(250000, 48540);
    assert_eq!(good.len(), 8388607);
    assert_eq!(fnv(&good), 0x14c20f24a057e0ea);
    assert_eq!(to_ply_edges_bounded(&a, CAP).unwrap(), good);
    deny(&a, 8388606, "PLY edge export exceeds maxBytes (8388606)");
    deny(
        &large(250000, 48541),
        CAP,
        "PLY edge export exceeds maxBytes (8388608)",
    );
    deny(&large(250001, 1), CAP, COUNT);
    let b = large(1, 375000);
    let second = large_gold(1, 375000);
    assert_eq!(second.len(), 3000315);
    assert_eq!(fnv(&second), 0xb454a731324ba1ba);
    assert_eq!(to_ply_edges_bounded(&b, second.len()).unwrap(), second);
    deny(&large(1, 375001), CAP, INDEX);
    let r = reopen(&good);
    assert_eq!((r.vertices().len(), r.indices().len()), (250000, 97080));
    let r = reopen(&second);
    assert_eq!((r.vertices().len(), r.indices().len()), (1, 750000));
    println!(
        "R94_PLY_EDGES_CORE case=boundary vertices=250000 edges=48540 bytes={} fnv={:016x} index_items=750000 index_file={} index_fnv={:016x} over_file=true over_vertices=true over_indices=true reopened=true",
        good.len(),
        fnv(&good),
        second.len(),
        fnv(&second)
    );
}
