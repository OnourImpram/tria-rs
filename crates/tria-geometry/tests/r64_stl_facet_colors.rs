//! Independent explicit Magics-style STL facet color admission; native only.
use tria_geometry::{MeshData, Topology, parse_stl, to_stl};
use tria_math::Vec3;

// Authored four binary facets, exact 284 bytes (documented in the R64 fixture
// map), a complete COLOR=RGBA header at offset 70 and asymmetric facet words.
const MAIN: [u8; 284] = [
    0x73, 0x6f, 0x6c, 0x69, 0x64, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x43, 0x4f, 0x4c, 0x4f, 0x52, 0x3d, 0x40, 0x80, 0xe0, 0xc0,
    0x04, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x80, 0x3f,
    0x00, 0x00, 0x40, 0xbf, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x3f,
    0x00, 0x00, 0x80, 0x3e, 0x1f, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x80, 0x3f, 0x00, 0x00, 0x40, 0xbf, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x40, 0xbf, 0x00, 0x00,
    0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x34, 0x92, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x80, 0x3f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e,
    0x00, 0x00, 0x40, 0x3f, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x1f, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x80, 0x3f, 0x00, 0x00, 0x40, 0x3f, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00,
    0x80, 0x3e, 0x00, 0x00, 0x40, 0x3f, 0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x23, 0x7f,
];

const POS: [[f32; 3]; 6] = [
    [-0.75, -0.5, 0.25],
    [0., -0.5, 0.25],
    [0., 0.5, 0.25],
    [-0.75, 0.5, 0.25],
    [0.75, -0.5, 0.25],
    [0.75, 0.5, 0.25],
];
const OCCURRENCES: [usize; 12] = [0, 1, 2, 0, 2, 3, 1, 4, 2, 4, 5, 2];
const OLD_INDEX: [u32; 12] = [0, 1, 2, 0, 2, 3, 1, 4, 2, 4, 5, 2];
const NEW_INDEX: [u32; 12] = [0, 1, 2, 3, 4, 5, 1, 6, 2, 7, 8, 9];
const NEW_SOURCE: [usize; 10] = [0, 1, 2, 0, 2, 3, 4, 4, 5, 2];
const NEW_COLOR: [usize; 10] = [0, 0, 0, 1, 1, 1, 0, 2, 2, 2];

fn ordinary_bytes() -> [u8; 284] {
    let mut raw = MAIN;
    raw[70..80].fill(0);
    raw
}

fn check_layout(mesh: &MeshData, source: &[usize], indices: &[u32]) {
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.triangle_count(), 4);
    assert_eq!(mesh.indices(), indices);
    assert_eq!(mesh.vertices().len(), source.len());
    for (vertex, &s) in mesh.vertices().iter().zip(source) {
        assert_eq!(vertex.position.to_array(), POS[s]);
        assert_eq!(vertex.normal, Vec3::Z);
        assert_eq!(vertex.uv, [0.; 2]);
    }
    for (&index, &s) in mesh.indices().iter().zip(&OCCURRENCES) {
        assert_eq!(mesh.vertices()[index as usize].position.to_array(), POS[s]);
    }
}

fn check_plain(mesh: &MeshData) {
    check_layout(mesh, &[0, 1, 2, 3, 4, 5], &OLD_INDEX);
    assert!(mesh.colors().is_none());
}

// Independent double-precision IEC sRGB transfer, narrowed only at comparison.
fn linear(v: f64) -> f64 {
    if v <= 0.04045 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}
fn ordered_colors() -> [[f64; 4]; 3] {
    [
        [linear(1.), linear(0.), linear(4. / 31.), 192. / 255.],
        [
            linear(64. / 255.),
            linear(128. / 255.),
            linear(224. / 255.),
            192. / 255.,
        ],
        [linear(3. / 31.), linear(25. / 31.), linear(1.), 192. / 255.],
    ]
}
fn check_colors(mesh: &MeshData) {
    check_layout(mesh, &NEW_SOURCE, &NEW_INDEX);
    let actual = mesh.colors().unwrap();
    let expected = ordered_colors();
    assert_eq!(actual.len(), NEW_COLOR.len());
    for (rgba, &which) in actual.iter().zip(&NEW_COLOR) {
        for (&got, want) in rgba.iter().zip(expected[which]) {
            assert!((f64::from(got) - want).abs() < 2e-6);
        }
        assert_eq!(rgba[3], 192.0_f32 / 255.);
    }
}

fn probe(label: &str, mesh: &MeshData) {
    println!(
        "R64 STL probe {label}: vertices={} indices={} colors={}",
        mesh.vertices().len(),
        mesh.indices().len(),
        mesh.colors().is_some()
    );
}

#[test]
fn r64_prior_unmarked_and_incomplete_binary_records() {
    let plain = ordinary_bytes();
    let old = parse_stl(&plain).unwrap();
    check_plain(&old);
    // Marker wholly within header but no four remaining header bytes. The
    // following facet-count bytes must never become a header default color.
    let mut partial = plain;
    partial[74..80].copy_from_slice(b"COLOR=");
    let no_marker = parse_stl(&partial).unwrap();
    assert_eq!(no_marker, old);
    let mut trailing = plain.to_vec();
    trailing.extend([0xa5, 0x5a]);
    assert_eq!(parse_stl(&trailing).unwrap(), old);
    // Nonzero attribute words without a complete marker are not an automatic
    // color convention. The legacy single-mesh STL writer remains colorless.
    let out = to_stl(&old).unwrap();
    assert_eq!(out.len(), 284);
    assert_eq!(&out[..14], b"Tria.rs binary");
    for record in out[84..].as_chunks::<50>().0 {
        assert_eq!(&record[48..50], &[0, 0]);
    }
    assert_eq!(parse_stl(&out).unwrap(), old);
    println!(
        "R64 prior STL no marker and incomplete header retain exact 6 welded vertices/12 indices, nonzero attributes ignored, trailing bytes and plain writer exact"
    );
}

#[test]
fn r64_prior_ascii_and_malformed_counts() {
    let ascii = b"SOLID part\nFACET NORMAL 0 0 1\nOUTER LOOP\nVERTEX 0 0 0\nVERTEX 1 0 0\nVERTEX 0 1 0\nENDLOOP\nENDFACET\nENDSOLID part\n";
    let mesh = parse_stl(ascii).unwrap();
    assert_eq!((mesh.triangle_count(), mesh.indices()), (1, &[0, 1, 2][..]));
    assert!(mesh.colors().is_none());
    assert_eq!(mesh.vertices()[0].normal, Vec3::Z);
    assert!(parse_stl(&MAIN[..283]).is_err());
    let mut huge = [0u8; 84];
    huge[..8].copy_from_slice(b"not-STL!");
    huge[80..84].copy_from_slice(&u32::MAX.to_le_bytes());
    assert!(parse_stl(&huge).is_err());
    println!("R64 prior ASCII colorless and truncated/oversized binary fail without partial mesh");
}

#[test]
fn r64_desired_header_default_and_linear_facet_colors() {
    let mesh = parse_stl(&MAIN).unwrap();
    // Source ordering and geometry are independently observable even before
    // any color support exists.
    assert_eq!(mesh.indices().len(), OCCURRENCES.len());
    for (&index, &s) in mesh.indices().iter().zip(&OCCURRENCES) {
        assert_eq!(mesh.vertices()[index as usize].position.to_array(), POS[s]);
    }
    probe("linear", &mesh);
    assert!(
        mesh.colors().is_some(),
        "R64 explicit Magics linear RGBA must be retained"
    );
    check_colors(&mesh);
    println!(
        "R64 exact default bit, asymmetric RGB5 order, sRGB conversion and constant header alpha all 12 occurrences"
    );
}

#[test]
fn r64_desired_color_seam_and_same_color_weld() {
    let mesh = parse_stl(&MAIN).unwrap();
    let plain = parse_stl(&ordinary_bytes()).unwrap();
    check_plain(&plain);
    probe("seam", &mesh);
    assert_eq!(
        mesh.vertices().len(),
        10,
        "R64 facet color seam must preserve ten vertices"
    );
    check_colors(&mesh);
    assert_eq!(mesh.welded(0.).unwrap(), mesh);
    // Same-color B,C occurrences share ids 1,2, while default and other
    // different colors split coincident positions. The existing STL writer
    // still emits exactly the uncolored geometry bytes.
    assert_eq!(to_stl(&mesh).unwrap(), to_stl(&plain).unwrap());
    println!(
        "R64 exact color-aware 10 vertex seam and same-color weld; uncolored STL writer bytes unchanged"
    );
}

#[test]
fn r64_desired_complete_boundary_last_marker_and_trailing() {
    let main = parse_stl(&MAIN).unwrap();
    let mut double = MAIN;
    double[15..25].copy_from_slice(b"COLOR=\xff\xff\xff\xff");
    let repeated = parse_stl(&double).unwrap();
    let mut trailing = MAIN.to_vec();
    trailing.extend([0xa5, 0x5a]);
    let extra = parse_stl(&trailing).unwrap();
    probe("boundary", &main);
    probe("duplicate", &repeated);
    probe("trailing", &extra);
    assert!(
        main.colors().is_some(),
        "R64 complete header at byte seventy must admit colors"
    );
    check_colors(&main);
    assert_eq!(repeated, main);
    assert_eq!(extra, main);
    println!(
        "R64 exact complete marker at header boundary, last complete precedence and native trailing bytes"
    );
}

// Independently authored transparent, coincident degenerate facets. The
// selected header and both RGB words must not alter existing normal fallback
// or collapse distinct color attributes even when alpha is zero.
const DEGENERATE: [u8; 184] = [
    0x52, 0x36, 0x34, 0x64, 0x65, 0x67, 0x21, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x43, 0x4f, 0x4c, 0x4f, 0x52, 0x3d, 0x00, 0x00, 0x00, 0x00,
    0x02, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x80, 0x3f, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x3e, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x00, 0x3e,
    0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x00, 0x3e, 0x00, 0x00, 0x80, 0x3e,
    0x00, 0x00, 0x00, 0xbf, 0x1f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x80, 0x3f, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x3e, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00,
    0x00, 0x3e, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x00, 0x3e, 0x00, 0x00,
    0x80, 0x3e, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x7c,
];

#[test]
fn r64_desired_degenerate_zero_alpha_color_and_selected_limits() {
    // A complete color marker must not allocate an output sidecar from an
    // impossible announced facet count before the existing binary admission.
    let mut impossible = [0u8; 84];
    impossible[..8].copy_from_slice(b"not-STL!");
    impossible[70..76].copy_from_slice(b"COLOR=");
    impossible[76..80].copy_from_slice(&[64, 128, 224, 192]);
    for count in [(1u32 << 25) + 1, u32::MAX] {
        impossible[80..84].copy_from_slice(&count.to_le_bytes());
        assert!(parse_stl(&impossible).is_err());
    }
    let mut raw = DEGENERATE;
    raw[70..80].fill(0);
    let plain = parse_stl(&raw).unwrap();
    assert_eq!(plain.vertices().len(), 1);
    assert_eq!(plain.indices(), &[0, 0, 0, 0, 0, 0]);
    assert_eq!(plain.vertices()[0].position.to_array(), [0.125, 0.25, -0.5]);
    assert_eq!(plain.vertices()[0].normal, Vec3::Y);
    assert_eq!(plain.vertices()[0].uv, [0.; 2]);
    assert!(plain.colors().is_none());
    println!(
        "R64 prior selected oversized headers reject and unmarked degenerate normal/indices exact"
    );

    let colored = parse_stl(&DEGENERATE).unwrap();
    println!(
        "R64 STL degenerate probe: vertices={} indices={} colors={}",
        colored.vertices().len(),
        colored.indices().len(),
        colored.colors().is_some()
    );
    assert!(
        colored.colors().is_some(),
        "R64 degenerate alpha-zero facet colors must be retained"
    );
    assert_eq!(colored.vertices().len(), 2);
    assert_eq!(colored.indices(), &[0, 0, 0, 1, 1, 1]);
    assert!(colored.vertices().iter().all(|v| *v == plain.vertices()[0]));
    assert_eq!(
        colored.colors().unwrap(),
        &[[1., 0., 0., 0.], [0., 0., 1., 0.]]
    );
    assert_eq!(colored.welded(0.).unwrap(), colored);
    println!(
        "R64 exact degenerate fallback normal, zero alpha and color-separated vertex identities"
    );
}
