//! Frozen ASCII STL facet boundary witnesses; no production implementation.
use tria_geometry::{MeshData, MeshFileError, Topology, parse_stl};
use tria_math::Vec3;

const CORPUS: &str = include_str!("r112-stl-facet-boundaries.tsv");

fn decode(s: &str) -> Vec<u8> {
    assert!(s.len().is_multiple_of(2));
    s.as_bytes()
        .as_chunks::<2>()
        .0
        .iter()
        .map(|p| u8::from_str_radix(std::str::from_utf8(p).unwrap(), 16).unwrap())
        .collect()
}

fn fnv(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325_u64, |h, &b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

fn check_mesh(mesh: &MeshData, code: &str) {
    let a = [
        (Vec3::ZERO, Vec3::Z),
        (Vec3::X, Vec3::Z),
        (Vec3::Y, Vec3::Z),
    ];
    let b = [
        (Vec3::new(10., 0., 0.), Vec3::X),
        (Vec3::new(10., 1., 0.), Vec3::X),
        (Vec3::new(10., 0., 1.), Vec3::X),
    ];
    let c = [
        (Vec3::ZERO, Vec3::Y),
        (Vec3::X, Vec3::Y),
        (Vec3::new(2., 0., 0.), Vec3::Y),
    ];
    let expected = match code {
        "A" => a.to_vec(),
        "AB" => a.into_iter().chain(b).collect(),
        "C" => c.to_vec(),
        _ => panic!("unexpected mesh oracle {code}"),
    };
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.vertices().len(), expected.len());
    assert_eq!(
        mesh.indices(),
        (0..expected.len() as u32).collect::<Vec<_>>()
    );
    assert!(mesh.colors().is_none());
    for (vertex, (position, normal)) in mesh.vertices().iter().zip(expected) {
        assert_eq!(vertex.position, position);
        assert_eq!(vertex.normal, normal);
        assert_eq!(vertex.uv, [0.; 2]);
    }
}

fn observe(group: &str) -> usize {
    let mut divergences = 0;
    for row in CORPUS.lines().skip(1) {
        let fields: Vec<_> = row.split('\t').collect();
        let [name, kind, wire, desired, old] = fields[..] else {
            panic!("bad frozen corpus row");
        };
        if kind != group {
            continue;
        }
        let bytes = decode(wire);
        let before = bytes.clone();
        let actual = match parse_stl(&bytes) {
            Ok(mesh) => {
                let expected = if group == "target" { old } else { desired };
                let code = expected.strip_prefix("mesh:").expect("unexpected success");
                check_mesh(&mesh, code);
                expected.to_owned()
            }
            Err(MeshFileError::Format(message)) => format!("deny:{message}"),
            Err(err) => panic!("unexpected typed error {err:?}"),
        };
        assert_eq!(bytes, before);
        assert!(actual == desired || actual == old, "{name}: {actual}");
        divergences += usize::from(actual != desired);
        println!(
            "R112_STL_NATIVE {name}\t{kind}\t{}\t{:016x}\t{actual}",
            bytes.len(),
            fnv(&bytes)
        );
    }
    divergences
}

#[test]
fn r112_stl_facet_boundary_controls() {
    assert_eq!(observe("healthy"), 0);
}

#[test]
fn r112_stl_facet_boundary_prior_denials() {
    assert_eq!(observe("deny"), 0);
}

#[test]
fn r112_stl_facet_boundary_required() {
    assert_eq!(observe("target"), 0, "R112_STL_BOUNDARY_REQUIRED");
}
