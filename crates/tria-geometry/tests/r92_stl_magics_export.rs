//! Desired additive bounded Magics writer; old source has no API.
use tria_geometry::to_stl_magics_bounded;
use tria_geometry::{MeshData, MeshFileError, MorphTarget, Topology, parse_stl};
mod r92_stl_magics_export_support;
use r92_stl_magics_export_support::*;

const STREAM: &str = "STL Magics export would omit an extra vertex stream";
const COLOR: &str = "STL Magics export requires a color stream";
const FACET: &str = "STL Magics export requires bit-identical facet colors";
const ALPHA: &str = "STL Magics export requires common exactly representable alpha8";
const RGB: &str = "STL Magics export requires exactly representable sRGB555 or one sRGB8 default";
const TOPO: &str = "STL Magics export requires nonempty triangles";
const COUNT: &str = "STL Magics export requires 1 to 250000 stored vertices";
fn deny(m: &MeshData, cap: usize, want: &str) {
    let before = m.clone();
    assert_eq!(
        to_stl_magics_bounded(m, cap),
        Err(MeshFileError::Format(want.into()))
    );
    assert_eq!(m, &before);
}
#[test]
fn r92_stl_magics_native_owned_exact_wire() {
    let a = wire(&FACES, &ATTRS, Some(DEFAULT));
    let b = wire(&FACES[..2], &[0x001f, 0x7623], Some([0; 4]));
    let mut repeated = FACES.to_vec();
    repeated.push(FACES[1]);
    let c = wire(&repeated, &[0x001f, 0x8000, 0x7623, 0x8000], Some(DEFAULT));
    let lattice = vec![FACES[0]; 32];
    let selectors: Vec<u16> = (0..32_u16)
        .map(|i| i | ((31 - i) << 5) | (((i * 7) % 32) << 10))
        .collect();
    let d = wire(&lattice, &selectors, Some([0, 0, 0, 255]));
    assert_eq!(
        (fnv(&a), fnv(&b), fnv(&c), fnv(&d)),
        (
            0x215efd30728ee41b,
            0x7591c6beb483ad29,
            0xe020a78f4b51b1fd,
            0x5727cec1e5917a00
        )
    );
    for (gold, faces, attrs, default) in [
        (&a, FACES.as_slice(), ATTRS.as_slice(), DEFAULT),
        (&b, &FACES[..2], &[0x001f, 0x7623], [0; 4]),
        (
            &c,
            repeated.as_slice(),
            &[0x001f, 0x8000, 0x7623, 0x8000],
            DEFAULT,
        ),
        (&d, lattice.as_slice(), selectors.as_slice(), [0, 0, 0, 255]),
    ] {
        let m = parse_stl(gold).unwrap();
        let before = m.clone();
        let first = to_stl_magics_bounded(&m, gold.len()).unwrap();
        let mut second = to_stl_magics_bounded(&m, CAP).unwrap();
        assert_eq!(&first, gold);
        assert_eq!(first, second);
        second.fill(0);
        assert_eq!(&first, gold);
        assert_eq!(to_stl_magics_bounded(&m, CAP).unwrap(), first);
        check_mesh(&parse_stl(&first).unwrap(), faces, attrs, default);
        assert_eq!(m, before);
        deny(
            &m,
            gold.len() - 1,
            &format!("STL Magics export exceeds maxBytes ({})", gold.len() - 1),
        );
    }
    println!(
        "R92_STL_MAGICS_CORE case=owned colored={} transparent={} defaultrepeat={} lattice={} lattice_entries=32 owned=true immutable=true exact_caps=4",
        hex(&a),
        hex(&b),
        hex(&c),
        hex(&d)
    );
}
#[test]
fn r92_stl_magics_native_typed_atomic_denials() {
    let m = parse_stl(&wire(&FACES, &ATTRS, Some(DEFAULT))).unwrap();
    let vertices = m.vertices().to_vec();
    let n = vertices.len();
    let source = m.colors().unwrap().to_vec();
    let mut cases = Vec::new();
    let mut no = m.clone();
    no.set_colors(None).unwrap();
    cases.push((no, COLOR));
    for (topology, indices) in [
        (Topology::PointList, vec![0]),
        (Topology::LineList, vec![0, 1]),
        (Topology::TriangleList, vec![]),
    ] {
        let mut x =
            MeshData::from_vertices_with_topology(vertices.clone(), indices, topology).unwrap();
        x.set_colors(Some(source.clone())).unwrap();
        cases.push((x, TOPO));
    }
    let mut x = m.clone();
    let mut colors = source.clone();
    colors[0][0] = 0.;
    x.set_colors(Some(colors)).unwrap();
    cases.push((x, FACET));
    for a in [0.5, -0., -0.125, 1.25] {
        let mut x = m.clone();
        let mut colors = source.clone();
        for c in &mut colors {
            c[3] = a;
        }
        x.set_colors(Some(colors)).unwrap();
        cases.push((x, ALPHA));
    }
    let mut x = m.clone();
    let mut colors = source.clone();
    for &i in &m.indices()[..3] {
        colors[i as usize][3] = 1.;
    }
    x.set_colors(Some(colors)).unwrap();
    cases.push((x, ALPHA));
    for c in [
        [0.5, 0., 1.],
        [-0., 0., 1.],
        [-0.125, 0., 1.],
        [1.25, 0., 1.],
    ] {
        let mut x = m.clone();
        let mut colors = source.clone();
        for &i in &m.indices()[..3] {
            colors[i as usize][..3].copy_from_slice(&c);
        }
        x.set_colors(Some(colors)).unwrap();
        cases.push((x, RGB));
    }
    let mut x = m.clone();
    let mut colors = source.clone();
    let another = color(0x8000, [17, 65, 201, 173]);
    for &i in &m.indices()[6..9] {
        colors[i as usize] = another;
    }
    x.set_colors(Some(colors)).unwrap();
    cases.push((x, RGB));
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
    assert_eq!(cases.len(), 21);
    for (x, want) in &cases {
        deny(x, CAP, want);
    }
    let empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    deny(&empty, CAP, COUNT);
    deny(&m, 0, "STL Magics export exceeds maxBytes (0)");
    deny(&m, CAP + 1, "STL Magics export maxBytes exceeds 8 MiB");
    assert_eq!(
        to_stl_magics_bounded(&m, 234).unwrap(),
        wire(&FACES, &ATTRS, Some(DEFAULT))
    );
    println!(
        "R92_STL_MAGICS_CORE case=denials lossy=21 empty=1 caps=2 immutable=true exact_errors=true"
    );
}
#[test]
fn r92_stl_magics_native_complete_extent_and_stored_vertices() {
    let gold = wire(&FACES[..1], &[31], Some([0, 0, 0, 255]));
    let base = parse_stl(&gold).unwrap();
    let vertex = base.vertices()[0];
    let c = base.colors().unwrap()[0];
    let n = 167770;
    let mut big = MeshData::from_vertices(base.vertices().to_vec(), [0, 1, 2].repeat(n)).unwrap();
    big.set_colors(Some(vec![c; 3])).unwrap();
    let exact = wire(&vec![FACES[0]; n], &vec![31; n], Some([0, 0, 0, 255]));
    assert_eq!(exact.len(), 8388584);
    assert_eq!(fnv(&exact), 0xc009e25bc1a00b1d);
    assert_eq!(to_stl_magics_bounded(&big, CAP).unwrap(), exact);
    deny(
        &big,
        exact.len() - 1,
        "STL Magics export exceeds maxBytes (8388583)",
    );
    let mut over =
        MeshData::from_vertices(base.vertices().to_vec(), [0, 1, 2].repeat(n + 1)).unwrap();
    over.set_colors(Some(vec![c; 3])).unwrap();
    deny(&over, CAP, "STL Magics export exceeds maxBytes (8388608)");
    for count in [250000, 250001] {
        let mut verts = base.vertices().to_vec();
        verts.resize(count, vertex);
        let mut x = MeshData::from_vertices(verts, vec![0, 1, 2]).unwrap();
        x.set_colors(Some(vec![c; count])).unwrap();
        if count == 250000 {
            assert_eq!(to_stl_magics_bounded(&x, CAP).unwrap(), gold);
        } else {
            deny(&x, CAP, COUNT);
        }
    }
    println!(
        "R92_STL_MAGICS_CORE case=boundary facets=167770 bytes=8388584 over=167771 fnv={:016x} stored=250000 over_stored=250001 complete=true",
        fnv(&exact)
    );
}
