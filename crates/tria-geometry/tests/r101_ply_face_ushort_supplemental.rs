//! R101 corrected-only supplemental checks for shared face-color plumbing.
use std::fmt::Write;
use tria_geometry::{MeshData, MeshFileError, PlyImportLimits, parse_ply, parse_ply_with_limits};

const VERTEX: &str = "element vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\n";
const XYZ: &str = "0 0 0 0 0 1\n1 0 0 0 0 1\n0 1 0 0 0 1\n";
const INDICES: &str = "property list uchar int vertex_indices\n";
const BYTE: &str =
    "property uchar red\nproperty uint8 green\nproperty uchar blue\nproperty uint8 alpha\n";
const SHORT: &str =
    "property ushort red\nproperty uint16 green\nproperty ushort blue\nproperty uint16 alpha\n";

fn both(text: &str) -> [Result<MeshData, MeshFileError>; 2] {
    [
        parse_ply(text.as_bytes()),
        parse_ply_with_limits(text.as_bytes(), PlyImportLimits::default()),
    ]
}

fn paired_faces(second_wide: bool) -> String {
    let second = if second_wide { SHORT } else { BYTE };
    let mut text = format!(
        "ply\nformat ascii 1.0\n{VERTEX}element face 256\n{INDICES}{BYTE}element face 256\n{INDICES}{second}end_header\n{XYZ}"
    );
    for scale in [1u16, if second_wide { 257 } else { 1 }] {
        for n in 0u16..=255 {
            let channels = [n, 255 - n, (n * 17) % 256, (n * 73) % 256];
            let [r, g, b, a] = channels.map(|v| v * scale);
            writeln!(text, "3 0 1 2 {r} {g} {b} {a}").unwrap();
        }
    }
    text
}

#[test]
fn r101_all_promoted_byte_colors_share_seam_identity() {
    let expected = both(&paired_faces(false)).map(Result::unwrap);
    let actual = both(&paired_faces(true)).map(Result::unwrap);
    assert_eq!(expected[0], expected[1]);
    assert_eq!(actual, expected);
    let mesh = &actual[0];
    assert_eq!(mesh.vertices().len(), 256 * 3);
    assert_eq!(&mesh.indices()[..256 * 3], &mesh.indices()[256 * 3..]);
    assert_eq!(mesh.colors().unwrap().len(), 256 * 3);
}

#[test]
fn r101_selected_short_connectivity_retains_typed_admission() {
    let declaration = |index: &str, row: &str| {
        format!(
            "ply\nformat ascii 1.0\n{VERTEX}element face 1\n{index}{SHORT}end_header\n{XYZ}{row}\n"
        )
    };
    let schema_error = "PLY face color needs one integer vertex index list";
    let count_error = "PLY face-color list count must be an integer of its declared type";
    let index_error = "PLY face-color vertex index must be an integer of its declared type";
    for (schema, row, message) in [
        ("property list float int vertex_indices\n", "", schema_error),
        (
            "property list uchar float vertex_indices\n",
            "",
            schema_error,
        ),
        (
            "property list uchar int vertex_indices\nproperty list uchar int vertex_index\n",
            "",
            schema_error,
        ),
        (INDICES, "3.5 0 1 2 65535 0 2 4097", count_error),
        (INDICES, "256 0 1 2 65535 0 2 4097", count_error),
        (INDICES, "3 0 1.5 2 65535 0 2 4097", index_error),
        (INDICES, "3 0 2147483648 2 65535 0 2 4097", index_error),
    ] {
        for result in both(&declaration(schema, row)) {
            assert_eq!(result, Err(MeshFileError::Format(message.into())));
        }
    }
    let good = declaration(INDICES, "3 0 1 2 65535 0 2 4097");
    for result in both(&good) {
        assert_eq!(result.unwrap().indices(), [0, 1, 2]);
    }
}

#[test]
fn r101_selected_short_zero_emitted_corners_do_not_color_mesh() {
    let points = format!("ply\nformat ascii 1.0\n{VERTEX}end_header\n{XYZ}");
    let zero_faces =
        format!("ply\nformat ascii 1.0\n{VERTEX}element face 0\n{INDICES}{SHORT}end_header\n{XYZ}");
    let triangles = format!(
        "ply\nformat ascii 1.0\n{VERTEX}element face 1\n{INDICES}end_header\n{XYZ}3 0 1 2\n"
    );
    let empty_colored = format!(
        "ply\nformat ascii 1.0\n{VERTEX}element face 1\n{INDICES}element face 1\n{INDICES}{SHORT}end_header\n{XYZ}3 0 1 2\n2 0 1 65535 0 2 4097\n"
    );
    for (a, b) in [(points, zero_faces), (triangles, empty_colored)] {
        let plain = both(&a).map(Result::unwrap);
        let selected = both(&b).map(Result::unwrap);
        assert_eq!(selected, plain);
        assert!(selected.iter().all(|mesh| mesh.colors().is_none()));
    }
}
