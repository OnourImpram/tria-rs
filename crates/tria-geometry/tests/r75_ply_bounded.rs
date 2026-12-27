//! Desired bounded ordinary PLY profile; configurable tiny budgets, no large allocations.
use tria_geometry::{PlyImportLimits, parse_ply, parse_ply_with_limits};

const TRI:&[u8]=b"ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n";
const SEAM:&[u8]=b"ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face 2\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header\n-0.75 -0.5 0 0 0 1\n0.75 -0.5 0 0 0 1\n0.75 0.5 0 0 0 1\n-0.75 0.5 0 0 0 1\n3 0 1 2 6 0 0 1 0 1 1 255 0 0 255\n3 0 2 3 6 0.25 0 1 1 0 1 0 255 0 128\n";
fn header_len(b: &[u8]) -> usize {
    let end = b"end_header\n";
    b.windows(end.len()).position(|w| w == end).unwrap() + end.len()
}
fn base() -> PlyImportLimits {
    PlyImportLimits {
        max_file_bytes: TRI.len(),
        max_header_bytes: header_len(TRI),
        max_elements: 2,
        max_properties: 4,
        max_records: 4,
        max_source_vertices: 3,
        max_scalar_items: 13,
        max_indices: 3,
        max_output_vertices: 3,
        max_polygon_corners: 3,
    }
}
fn fail(bytes: &[u8], limits: PlyImportLimits, kind: &str) {
    let e = parse_ply_with_limits(bytes, limits)
        .unwrap_err()
        .to_string()
        .to_ascii_lowercase();
    assert!(
        e.contains("ply") && e.contains(kind) && e.contains("limit"),
        "limit={kind} actual={e}"
    );
}
#[test]
fn r75_ply_bounded_exact_tiny_profile_and_each_preflight() {
    let limits = base();
    let direct = parse_ply(TRI).unwrap();
    assert_eq!(parse_ply_with_limits(TRI, limits).unwrap(), direct);
    for (bad, kind) in [
        (
            PlyImportLimits {
                max_file_bytes: TRI.len() - 1,
                ..limits
            },
            "source",
        ),
        (
            PlyImportLimits {
                max_header_bytes: header_len(TRI) - 1,
                ..limits
            },
            "header",
        ),
        (
            PlyImportLimits {
                max_elements: 1,
                ..limits
            },
            "element",
        ),
        (
            PlyImportLimits {
                max_properties: 3,
                ..limits
            },
            "propert",
        ),
        (
            PlyImportLimits {
                max_records: 3,
                ..limits
            },
            "record",
        ),
        (
            PlyImportLimits {
                max_source_vertices: 2,
                ..limits
            },
            "source vertex",
        ),
        (
            PlyImportLimits {
                max_scalar_items: 12,
                ..limits
            },
            "scalar",
        ),
        (
            PlyImportLimits {
                max_indices: 2,
                ..limits
            },
            "index",
        ),
        (
            PlyImportLimits {
                max_output_vertices: 2,
                ..limits
            },
            "output vertex",
        ),
        (
            PlyImportLimits {
                max_polygon_corners: 2,
                ..limits
            },
            "polygon corner",
        ),
    ] {
        fail(TRI, bad, kind);
    }
    // Legacy parser remains the unmodified default route, independently of the new cap profile.
    assert_eq!(parse_ply(TRI).unwrap(), direct);
    println!(
        "R75_PLY_BUDGET case=triangle exact_header=true scalar_reads=13 indices=3 vertices=3 ten_boundaries=true legacy_equal=true"
    );
}
#[test]
fn r75_ply_bounded_checks_both_seam_expansions() {
    let limits = PlyImportLimits {
        max_file_bytes: SEAM.len(),
        max_header_bytes: header_len(SEAM),
        max_elements: 2,
        max_properties: 12,
        max_records: 6,
        max_source_vertices: 4,
        max_scalar_items: 54,
        max_indices: 6,
        max_output_vertices: 6,
        max_polygon_corners: 3,
    };
    // Vertex rows: 4*6=24. Each face: index list count+3=4,
    // UV list count+6=7, RGBA=4 => 15 each, total 54.
    let legacy = parse_ply(SEAM).unwrap();
    assert_eq!(legacy.vertices().len(), 6);
    assert_eq!(legacy.indices(), [0, 1, 2, 4, 5, 3]);
    let bounded = parse_ply_with_limits(SEAM, limits).unwrap();
    assert_eq!(bounded, legacy);
    // One new UV tuple at source vertex A, then one new color tuple at
    // source C. Check both copy phases, not just the initial source vertices.
    fail(
        SEAM,
        PlyImportLimits {
            max_output_vertices: 4,
            ..limits
        },
        "output vertex",
    );
    fail(
        SEAM,
        PlyImportLimits {
            max_output_vertices: 5,
            ..limits
        },
        "output vertex",
    );
    fail(
        SEAM,
        PlyImportLimits {
            max_scalar_items: 53,
            ..limits
        },
        "scalar",
    );
    fail(
        SEAM,
        PlyImportLimits {
            max_indices: 5,
            ..limits
        },
        "index",
    );
    assert_eq!(parse_ply(SEAM).unwrap(), legacy);
    println!(
        "R75_PLY_BUDGET case=seams source=4 final=6 scalar_reads=54 indices=6 uv_and_color_caps=true legacy_equal=true"
    );
}
#[test]
fn r75_ply_bounded_default_web_profile_pinned() {
    let p = PlyImportLimits::default();
    assert_eq!(
        [
            p.max_file_bytes,
            p.max_header_bytes,
            p.max_elements,
            p.max_properties,
            p.max_records,
            p.max_source_vertices,
            p.max_scalar_items,
            p.max_indices,
            p.max_output_vertices,
            p.max_polygon_corners
        ],
        [
            8 * 1024 * 1024,
            64 * 1024,
            64,
            512,
            1_000_000,
            250_000,
            4_000_000,
            750_000,
            500_000,
            1024
        ]
    );
    println!(
        "R75_PLY_BUDGET case=default source_bytes=8388608 header_bytes=65536 elements=64 properties=512 records=1000000 source_vertices=250000 scalar_items=4000000 indices=750000 final_vertices=500000 polygon_corners=1024"
    );
}
