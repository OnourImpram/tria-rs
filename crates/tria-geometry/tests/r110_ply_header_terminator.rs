//! Frozen R110 ordinary PLY header terminator line and bounded scan controls.
use tria_geometry::{
    MeshData, MeshFileError, PlyImportLimits, Topology, parse_ply, parse_ply_with_limits,
};
use tria_math::Vec3;

const POS: [[f32; 3]; 3] = [[-0.75, -0.5, 0.], [0.75, -0.5, 0.], [-0.25, 0.75, 0.]];
const UV: [[f32; 2]; 3] = [[0.125, 0.25], [0.75, 0.5], [0.25, 0.875]];
const RGB: [[u8; 3]; 3] = [[255, 0, 0], [0, 255, 0], [0, 0, 255]];
const XYZ: &str = "element vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float u\nproperty float v\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face 1\nproperty list uchar int vertex_indices\n";
const ASCII: &str = "-0.75 -0.5 0 0 0 1 0.125 0.25 255 0 0\n0.75 -0.5 0 0 0 1 0.75 0.5 0 255 0\n-0.25 0.75 0 0 0 1 0.25 0.875 0 0 255\n3 0 1 2\n";
const FALSE_LINE: &str = "`end_header` must end its line";
const MISSING: &str = "not a PLY file: expected `ply` at the start and an `end_header` line";
const CAP: &str = "PLY header byte limit exceeded";
const SOURCE_CAP: &str = "PLY source byte limit exceeded";
const ENCODINGS: [&str; 3] = ["ascii", "binary_little_endian", "binary_big_endian"];
const NEWLINES: [&str; 2] = ["\n", "\r\n"];

fn wire(enc: &str, nl: &str, early: &str, late: &str, terminator: &str) -> (Vec<u8>, usize) {
    let head = format!("ply\nformat {enc} 1.0\n{early}{XYZ}{late}{terminator}").replace('\n', nl);
    let header = head.len();
    let mut out = head.into_bytes();
    if enc == "ascii" {
        out.extend(ASCII.replace('\n', nl).as_bytes());
    } else {
        let le = enc == "binary_little_endian";
        for i in 0..3 {
            for x in POS[i].into_iter().chain([0., 0., 1.]).chain(UV[i]) {
                out.extend(if le { x.to_le_bytes() } else { x.to_be_bytes() });
            }
            out.extend(RGB[i]);
        }
        out.push(3);
        for x in [0_i32, 1, 2] {
            out.extend(if le { x.to_le_bytes() } else { x.to_be_bytes() });
        }
    }
    (out, header)
}

fn parse(bytes: &[u8], bounded: bool) -> Result<MeshData, MeshFileError> {
    if bounded {
        parse_ply_with_limits(bytes, PlyImportLimits::default())
    } else {
        parse_ply(bytes)
    }
}
fn limits(n: usize) -> PlyImportLimits {
    PlyImportLimits {
        max_header_bytes: n,
        ..PlyImportLimits::default()
    }
}
fn error(text: &str) -> MeshFileError {
    MeshFileError::Format(text.into())
}
fn verify(mesh: &MeshData) {
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    assert_eq!(mesh.vertices().len(), 3);
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(v.position, Vec3::new(POS[i][0], POS[i][1], POS[i][2]));
        assert_eq!(v.normal, Vec3::new(0., 0., 1.));
        assert_eq!(v.uv, [UV[i][0], 1. - UV[i][1]]);
    }
    assert_eq!(
        mesh.colors().unwrap(),
        &[[1., 0., 0., 1.], [0., 1., 0., 1.], [0., 0., 1., 1.]]
    );
}
fn mark(case: &str, enc: &str, nl: &str, bounded: bool, header: usize, bytes: usize, got: &str) {
    println!(
        "R110_PLY_HEADER native {case} {enc} {} {} {header} {bytes} {got}",
        if nl == "\n" { "lf" } else { "crlf" },
        if bounded { "bounded" } else { "legacy" }
    );
}

#[test]
fn healthy_real_terminators_and_malformed_controls() {
    for enc in ENCODINGS {
        for nl in NEWLINES {
            let (plain, header) = wire(
                enc,
                nl,
                "comment harmless\nobj_info ordinary\n",
                "",
                "end_header\n",
            );
            for bounded in [false, true] {
                verify(&parse(&plain, bounded).unwrap());
                mark("plain", enc, nl, bounded, header, plain.len(), "mesh");
                let (missing, n) = wire(enc, nl, "", "", "");
                assert_eq!(parse(&missing, bounded).unwrap_err(), error(MISSING));
                mark("missing", enc, nl, bounded, n, missing.len(), "denied");
                let (bad, n) = wire(enc, nl, "", "", "end_header extra\n");
                assert!(matches!(
                    parse(&bad, bounded),
                    Err(MeshFileError::Format(_))
                ));
                mark("extra", enc, nl, bounded, n, bad.len(), "denied");
            }
            verify(&parse_ply_with_limits(&plain, limits(header)).unwrap());
            mark("exact-cap", enc, nl, true, header, plain.len(), "mesh");
            assert_eq!(
                parse_ply_with_limits(&plain, limits(header - 1)).unwrap_err(),
                error(CAP)
            );
            mark("short-cap", enc, nl, true, header, plain.len(), "denied");
            assert_eq!(
                parse_ply_with_limits(
                    &plain,
                    PlyImportLimits {
                        max_file_bytes: plain.len() - 1,
                        ..limits(header)
                    }
                )
                .unwrap_err(),
                error(SOURCE_CAP)
            );
            mark("source-cap", enc, nl, true, header, plain.len(), "denied");
        }
    }
}

#[test]
fn literal_marker_inside_metadata_is_not_the_terminator() {
    let mut old = 0;
    for enc in ENCODINGS {
        for nl in NEWLINES {
            for (case, early) in [
                ("comment", "comment literal end_header marker\n"),
                ("obj-info", "obj_info literal end_header marker\n"),
            ] {
                let (bytes, header) = wire(enc, nl, early, "", "end_header\n");
                for bounded in [false, true] {
                    let got = match parse(&bytes, bounded) {
                        Ok(mesh) => {
                            verify(&mesh);
                            "mesh"
                        }
                        Err(e) => {
                            assert_eq!(e, error(FALSE_LINE));
                            old += 1;
                            "old-false-marker"
                        }
                    };
                    mark(case, enc, nl, bounded, header, bytes.len(), got);
                }
            }
        }
    }
    // A marker at the end of a complete comment is also metadata. On OLD,
    // the real terminator becomes the first ASCII position token.
    for nl in NEWLINES {
        let (bytes, header) = wire("ascii", nl, "", "comment end_header\n", "end_header\n");
        for bounded in [false, true] {
            let got = match parse(&bytes, bounded) {
                Ok(mesh) => {
                    verify(&mesh);
                    "mesh"
                }
                Err(e) => {
                    assert_eq!(e, error("`end_header` in the PLY data is not a number"));
                    old += 1;
                    "old-false-marker-body"
                }
            };
            mark(
                "comment-tail",
                "ascii",
                nl,
                bounded,
                header,
                bytes.len(),
                got,
            );
        }
    }
    assert_eq!(old, 0, "R110_PLY_HEADER_METADATA_REQUIRED");
}

#[test]
fn metadata_marker_cannot_admit_an_unterminated_header() {
    let mut old = 0;
    for enc in ENCODINGS {
        for nl in NEWLINES {
            for (case, late) in [
                ("fake-comment", "comment end_header\n"),
                ("fake-obj-info", "obj_info end_header\n"),
            ] {
                let (bytes, header) = wire(enc, nl, "", late, "");
                for bounded in [false, true] {
                    let got = match parse(&bytes, bounded) {
                        Err(e) => {
                            assert_eq!(e, error(MISSING));
                            "denied"
                        }
                        Ok(mesh) => {
                            verify(&mesh);
                            old += 1;
                            "old-admitted"
                        }
                    };
                    mark(case, enc, nl, bounded, header, bytes.len(), got);
                }
            }
        }
    }
    assert_eq!(old, 0, "R110_PLY_HEADER_STANDALONE_REQUIRED");
}

#[test]
fn cap_counts_the_actual_terminator_not_metadata() {
    let mut old = 0;
    for nl in NEWLINES {
        let (empty, head) = wire(
            "ascii",
            nl,
            "comment literal end_header marker\n",
            "comment \n",
            "end_header\n",
        );
        assert!(empty.len() > head && head < 65536);
        let pad = format!("comment {}\n", "x".repeat(65536 - head));
        let (bytes, header) = wire(
            "ascii",
            nl,
            "comment literal end_header marker\n",
            &pad,
            "end_header\n",
        );
        assert_eq!(header, 65536);
        let got = match parse_ply_with_limits(&bytes, limits(header)) {
            Ok(mesh) => {
                verify(&mesh);
                "mesh"
            }
            Err(e) => {
                assert_eq!(e, error(FALSE_LINE));
                old += 1;
                "old-false-marker"
            }
        };
        mark(
            "decoy-exact-cap",
            "ascii",
            nl,
            true,
            header,
            bytes.len(),
            got,
        );
        let e = parse_ply_with_limits(&bytes, limits(header - 1)).unwrap_err();
        let got = if e == error(CAP) {
            "denied"
        } else {
            assert_eq!(e, error(FALSE_LINE));
            old += 1;
            "old-false-marker"
        };
        mark(
            "decoy-short-cap",
            "ascii",
            nl,
            true,
            header,
            bytes.len(),
            got,
        );
        assert_eq!(
            parse_ply_with_limits(
                &bytes,
                PlyImportLimits {
                    max_file_bytes: bytes.len() - 1,
                    ..limits(header)
                }
            )
            .unwrap_err(),
            error(SOURCE_CAP)
        );
        mark(
            "decoy-source-cap",
            "ascii",
            nl,
            true,
            header,
            bytes.len(),
            "denied",
        );
    }
    assert_eq!(old, 0, "R110_PLY_HEADER_CAP_REQUIRED");
}
