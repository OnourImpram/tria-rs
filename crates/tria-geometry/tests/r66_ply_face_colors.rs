//! Original ordinary face RGB(A) PLY convention fixtures.
use tria_geometry::{MeshData, MeshFileError, Topology, parse_ply, to_ply};
use tria_math::Vec3;
const POS: [[f32; 3]; 4] = [[0., 0., 0.], [2., 0., 0.], [0., 1., 0.], [0., 0., 3.]];
const FACES: [[i32; 3]; 2] = [[0, 1, 2], [0, 3, 1]];
const RGBA: [[u8; 4]; 2] = [[255, 0, 0, 255], [0, 128, 255, 128]];
const RED: [f32; 4] = [1., 0., 0., 1.];
const GREEN: [f32; 4] = [0., 1., 0., 1.];
const WHITE: [f32; 4] = [1.; 4];
const PLAIN: &str = "ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement face 2\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n2 0 0\n0 1 0\n0 0 3\n3 0 1 2\n3 0 3 1\n";
const VERTEX: &str = "ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nelement face 2\nproperty list uchar int vertex_indices\nend_header\n0 0 0 0 255 0 64\n2 0 0 0 255 0 64\n0 1 0 0 255 0 64\n0 0 3 0 255 0 64\n3 0 1 2\n3 0 3 1\n";
const UV: &str = "ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty float s\nproperty float t\nelement face 2\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nend_header\n0 0 0 .5 .5\n2 0 0 .5 .5\n0 1 0 .5 .5\n0 0 3 .5 .5\n3 0 1 2 6 .25 .75 .25 .75 .25 .75\n3 0 3 1 6 .75 .25 .75 .25 .75 .25\n";
const BAD: &str = "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2 255 0 0 255\n";
fn mesh(bytes: &[u8]) -> MeshData {
    parse_ply(bytes).unwrap()
}
fn approx(a: [f32; 4], b: [f32; 4]) -> bool {
    a.into_iter().zip(b).all(|(x, y)| (x - y).abs() <= 2e-6)
}
fn linear(c: [u8; 4]) -> [f32; 4] {
    let [r, g, b, a] = c.map(|v| f64::from(v) / 255.);
    let rgb = |v: f64| {
        if v <= 0.04045 {
            (v / 12.92) as f32
        } else {
            (((v + 0.055) / 1.055).powf(2.4)) as f32
        }
    };
    [rgb(r), rgb(g), rgb(b), a as f32]
}
fn corners(m: &MeshData) -> Vec<(Vec3, Vec3, [f32; 2])> {
    m.indices()
        .iter()
        .map(|&i| {
            let v = m.vertices()[i as usize];
            (v.position, v.normal, v.uv)
        })
        .collect()
}
fn color(m: &MeshData, from: usize, count: usize, want: [f32; 4]) -> bool {
    m.colors().is_some_and(|c| {
        m.indices()[from..from + count]
            .iter()
            .all(|&i| approx(c[i as usize], want))
    })
}
fn fixture(encoding: &str, reverse: bool, alpha: bool) -> Vec<u8> {
    let index = "property list uchar int vertex_indices\n";
    let rgb = if alpha {
        "property uint8 blue\nproperty uchar red\nproperty uchar alpha\nproperty uchar green\n"
    } else {
        "property uint8 blue\nproperty uchar red\nproperty uchar green\n"
    };
    let face = if reverse {
        format!("{rgb}{index}")
    } else {
        format!("{index}{rgb}")
    };
    let mut b=format!("ply\nformat {encoding} 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement face 2\n{face}end_header\n").into_bytes();
    let rows = RGBA.map(|[r, g, b, a]| {
        if alpha {
            vec![b, r, a, g]
        } else {
            vec![b, r, g]
        }
    });
    if encoding == "ascii" {
        for [x, y, z] in POS {
            b.extend(format!("{x} {y} {z}\n").bytes());
        }
        for (face, c) in FACES.into_iter().zip(rows) {
            let idx = format!("3 {} {} {}", face[0], face[1], face[2]);
            let c = c.iter().map(u8::to_string).collect::<Vec<_>>().join(" ");
            let row = if reverse {
                format!("{c} {idx}\n")
            } else {
                format!("{idx} {c}\n")
            };
            b.extend(row.bytes());
        }
    } else {
        let big = encoding == "binary_big_endian";
        for x in POS.into_iter().flatten() {
            b.extend(if big {
                x.to_be_bytes()
            } else {
                x.to_le_bytes()
            });
        }
        for (face, c) in FACES.into_iter().zip(rows) {
            if reverse {
                b.extend(&c);
            }
            b.push(3);
            for x in face {
                b.extend(if big {
                    x.to_be_bytes()
                } else {
                    x.to_le_bytes()
                });
            }
            if !reverse {
                b.extend(&c);
            }
        }
    }
    b
}
#[test]
fn r66_prior_vertex_color_plain_points_and_strips() {
    let plain = mesh(PLAIN.as_bytes());
    assert_eq!(plain.indices(), &[0, 1, 2, 0, 3, 1]);
    assert!(plain.colors().is_none());
    let rgba = mesh(VERTEX.as_bytes());
    assert_eq!(corners(&rgba), corners(&plain));
    let want = [0., 1., 0., 64. / 255.];
    assert!(color(&rgba, 0, 6, want));
    let point = VERTEX
        .replace(
            "element face 2\nproperty list uchar int vertex_indices\n",
            "",
        )
        .replace("3 0 1 2\n3 0 3 1\n", "");
    let point = mesh(point.as_bytes());
    assert_eq!(point.topology(), Topology::PointList);
    assert_eq!(point.indices(), &[0, 1, 2, 3]);
    assert!(color(&point, 0, 4, want));
    let strip=PLAIN.replace("element face 2\nproperty list uchar int vertex_indices","element tristrips 1\nproperty list uchar int vertex_indices\nproperty uchar red\nproperty uchar green\nproperty uchar blue").replace("3 0 1 2\n3 0 3 1\n","4 0 1 2 3 255 0 0\n");
    let strip = mesh(strip.as_bytes());
    assert_eq!(strip.indices(), &[0, 1, 2, 1, 3, 2]);
    assert!(strip.colors().is_none());
    println!(
        "R66_PLY_PRIOR plain=true vertex_rgba=true point_rgba=true strip_face_color_ignored=true"
    );
}
#[test]
fn r66_prior_partial_and_unsupported_color_schema() {
    let base = mesh(VERTEX.as_bytes());
    for (schema, suffix, label) in [
        ("property uchar red\n", " 255", "partial"),
        (
            "property float red\nproperty float green\nproperty float blue\n",
            " 1 0 0",
            "float",
        ),
        (
            "property uchar diffuse_red\nproperty uchar diffuse_green\nproperty uchar diffuse_blue\n",
            " 255 0 0",
            "alias",
        ),
    ] {
        let s = VERTEX
            .replace(
                "property list uchar int vertex_indices\n",
                &format!("property list uchar int vertex_indices\n{schema}"),
            )
            .replace("3 0 1 2\n", &format!("3 0 1 2{suffix}\n"))
            .replace("3 0 3 1\n", &format!("3 0 3 1{suffix}\n"));
        assert_eq!(mesh(s.as_bytes()), base);
        println!("R66_PLY_PRIOR schema={label} legacy_exact=true");
    }
}
#[test]
fn r66_prior_uv_chart_smooth_normals() {
    let p = mesh(PLAIN.as_bytes());
    let u = mesh(UV.as_bytes());
    assert_eq!(u.indices(), &[0, 1, 2, 4, 3, 5]);
    assert_eq!(u.vertices().len(), 6);
    assert!(u.colors().is_none());
    for (i, ((a, n, _), (b, m, uv))) in corners(&p).into_iter().zip(corners(&u)).enumerate() {
        assert_eq!((a, n), (b, m));
        assert_eq!(uv, if i < 3 { [0.25, 0.25] } else { [0.75, 0.75] });
    }
    let normal = Vec3::new(0., 3. / 10.0f32.sqrt(), 1. / 10.0f32.sqrt());
    assert!((u.vertices()[0].normal - normal).length() < 1e-6);
    assert_eq!(u.vertices()[0].normal, u.vertices()[4].normal);
    println!("R66_PLY_PRIOR uv_chart=true smooth_shared=true old_split=6");
}
#[test]
fn r66_desired_face_color_all_encodings_and_order() {
    let p = mesh(PLAIN.as_bytes());
    let mut gap = 0;
    for encoding in ["ascii", "binary_little_endian", "binary_big_endian"] {
        for reverse in [false, true] {
            for alpha in [false, true] {
                let m = mesh(&fixture(encoding, reverse, alpha));
                assert_eq!(corners(&m), corners(&p));
                let mut want = RGBA[1];
                if !alpha {
                    want[3] = 255;
                }
                let selected = m.vertices().len() == 6
                    && m.indices() == [0, 1, 2, 4, 3, 5]
                    && color(&m, 0, 3, RED)
                    && color(&m, 3, 3, linear(want));
                let old =
                    m.colors().is_none() && m.vertices().len() == 4 && m.indices() == p.indices();
                assert!(old ^ selected, "unexpected face-color behavior");
                println!(
                    "R66_PLY_ENCODINGS encoding={encoding} color_first={reverse} alpha={alpha} old={old} selected={selected} geometry_exact=true"
                );
                gap += usize::from(!selected);
            }
        }
    }
    assert_eq!(
        gap, 0,
        "R66 explicit face colors must survive all encodings and property orders"
    );
}
#[test]
fn r66_desired_color_alias_and_unused_vertex() {
    let s = "ply\nformat ascii 1.0\nelement vertex 5\nproperty float x\nproperty float y\nproperty float z\nelement face 3\nproperty list uchar int vertex_indices\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header\n0 0 0\n2 0 0\n0 1 0\n0 0 3\n9 9 9\n3 0 1 2 255 0 0 255\n3 0 3 1 255 0 0 0\n3 0 3 1 255 0 0 0\n";
    let m = mesh(s.as_bytes());
    assert_eq!(m.vertices()[4].position, Vec3::new(9., 9., 9.));
    assert_eq!(m.indices()[3..6], m.indices()[6..9]);
    let selected = m.vertices().len() == 7
        && m.indices() == [0, 1, 2, 5, 3, 6, 5, 3, 6]
        && color(&m, 0, 3, RED)
        && color(&m, 3, 6, [1., 0., 0., 0.])
        && m.colors().is_some_and(|c| c[4] == WHITE);
    let old = m.colors().is_none()
        && m.vertices().len() == 5
        && m.indices() == [0, 1, 2, 0, 3, 1, 0, 3, 1];
    assert!(old ^ selected);
    println!(
        "R66_PLY_ALIAS case=alpha_seam old={old} selected={selected} same_color_alias=true unused_position=true"
    );
    let same = mesh(s.replace("255 0 0 0\n", "255 0 0 255\n").as_bytes());
    assert_eq!(same.vertices().len(), 5);
    assert_eq!(same.indices(), &[0, 1, 2, 0, 3, 1, 0, 3, 1]);
    let same_selected = color(&same, 0, 9, RED) && same.colors().is_some_and(|c| c[4] == WHITE);
    let same_old = same.colors().is_none();
    assert!(same_old ^ same_selected);
    println!(
        "R66_PLY_ALIAS case=same_rgba old={same_old} selected={same_selected} same_color_alias=true unused_position=true"
    );
    assert_eq!(
        usize::from(!selected) + usize::from(!same_selected),
        0,
        "R66 face RGBA aliases must split only different corner colors"
    );
}
#[test]
fn r66_desired_quad_color_and_native_ply_flattening() {
    let s = "ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty uchar red\nproperty list uchar int vertex_indices\nproperty uchar green\nproperty uchar blue\nend_header\n0 0 0\n1 0 0\n1 1 0\n0 1 0\n255 4 0 1 2 3 0 0\n";
    let m = mesh(s.as_bytes());
    assert_eq!(m.indices(), &[0, 1, 2, 0, 2, 3]);
    assert_eq!(m.vertices().len(), 4);
    let flat = mesh(&to_ply(&m).unwrap());
    assert_eq!(flat.indices(), m.indices());
    assert_eq!(corners(&flat), corners(&m));
    let old = m.colors().is_none() && flat.colors().is_none();
    let selected = color(&m, 0, 6, RED) && color(&flat, 0, 6, RED);
    assert!(old ^ selected);
    println!(
        "R66_PLY_QUAD old={old} selected={selected} fan=true no_extra_vertices=true ply_flattened=true"
    );
    assert!(
        selected,
        "R66 complete face colors must cover every triangulated polygon corner"
    );
}
#[test]
fn r66_desired_combined_uv_and_normal_color_seams() {
    let s=UV.replace("property list uchar float texcoord\n","property list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\n").replace("6 .25 .75 .25 .75 .25 .75\n","6 .25 .75 .25 .75 .25 .75 255 0 0\n").replace("6 .75 .25 .75 .25 .75 .25\n","6 .75 .25 .75 .25 .75 .25 0 255 0\n");
    let mut gap = 0;
    for authored in [false, true] {
        let norm = |text: &str| {
            text.replace(
                "property float t\n",
                "property float t\nproperty float nx\nproperty float ny\nproperty float nz\n",
            )
            .replace(".5 .5\n", ".5 .5 0 0 1\n")
        };
        let expected = if authored {
            mesh(norm(UV).as_bytes())
        } else {
            mesh(UV.as_bytes())
        };
        let m = if authored {
            mesh(norm(&s).as_bytes())
        } else {
            mesh(s.as_bytes())
        };
        assert_eq!(corners(&m), corners(&expected));
        assert_eq!(m.indices(), expected.indices());
        assert_eq!(m.vertices().len(), 6);
        let old = m.colors().is_none();
        let selected = color(&m, 0, 3, RED) && color(&m, 3, 3, GREEN);
        assert!(old ^ selected);
        println!(
            "R66_PLY_COMBINED authored_normals={authored} old={old} selected={selected} uv_normal_exact=true no_extra_split=true"
        );
        gap += usize::from(!selected);
    }
    assert_eq!(
        gap, 0,
        "R66 face colors must compose with existing UV charts and normals"
    );
}
#[test]
fn r66_desired_vertex_override_and_mixed_face_fallback() {
    let s=VERTEX.replace("element face 2\nproperty list uchar int vertex_indices","element face 1\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty list uchar int vertex_indices\nelement face 1\nproperty list uchar int vertex_indices").replace("3 0 1 2\n","255 0 0 3 0 1 2\n");
    let plain = mesh(VERTEX.as_bytes());
    let m = mesh(s.as_bytes());
    assert_eq!(corners(&m), corners(&plain));
    let old = m == plain;
    let selected = m.vertices().len() == 6
        && m.indices() == [0, 1, 2, 4, 3, 5]
        && color(&m, 0, 3, RED)
        && color(&m, 3, 3, [0., 1., 0., 64. / 255.]);
    assert!(old ^ selected);
    println!(
        "R66_PLY_MIXED old={old} selected={selected} original_geometry=true vertex_fallback_rgba=true"
    );
    assert!(
        selected,
        "R66 selected face color overrides only its own corners"
    );
}
#[test]
fn r66_desired_selected_domain_and_limits() {
    let color_error = "PLY face color must be an integer of its declared unsigned-byte type";
    let cases = [
        (
            "negative",
            BAD.replace("255 0 0 255\n", "-1 0 0 255\n"),
            color_error,
        ),
        (
            "overflow",
            BAD.replace("255 0 0 255\n", "256 0 0 255\n"),
            color_error,
        ),
        (
            "fraction",
            BAD.replace("255 0 0 255\n", "0.5 0 0 255\n"),
            color_error,
        ),
        (
            "nonfinite",
            BAD.replace("255 0 0 255\n", "NaN 0 0 255\n"),
            color_error,
        ),
        (
            "alpha",
            BAD.replace("255 0 0 255\n", "255 0 0 256\n"),
            color_error,
        ),
        (
            "fraction_count",
            BAD.replace("3 0 1 2 255", "3.5 0 1 2 255"),
            "PLY face-color list count must be an integer of its declared type",
        ),
        (
            "fraction_index",
            BAD.replace("3 0 1 2 255", "3 0 1.5 2 255"),
            "PLY face-color vertex index must be an integer of its declared type",
        ),
        (
            "duplicate",
            BAD.replace(
                "property uchar red\n",
                "property uchar red\nproperty uchar red\n",
            )
            .replace("255 0 0 255\n", "255 255 0 0 255\n"),
            "PLY face color needs one scalar uchar red, green and blue",
        ),
    ];
    let mut gap = 0;
    for (name, s, error) in cases {
        let result = parse_ply(s.as_bytes());
        let old = result.as_ref().is_ok_and(|m| {
            m.vertices().len() == 3 && m.indices() == [0, 1, 2] && m.colors().is_none()
        });
        let selected = result == Err(MeshFileError::Format(error.into()));
        assert!(
            old ^ selected,
            "unexpected domain result {name}: {result:?}"
        );
        println!(
            "R66_PLY_DOMAIN case={name} old={old} selected={selected} typed_or_old_plain=true"
        );
        gap += usize::from(!selected);
    }
    let huge = format!(
        "ply\nformat ascii 1.0\nelement vertex {}\nproperty float x\nproperty float y\nproperty float z\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n",
        1u32 << 25
    );
    let result = parse_ply(huge.as_bytes());
    let old = result == Err(MeshFileError::Format("the PLY file ends too early".into()));
    let selected = result == Err(MeshFileError::Format("PLY face-color item limit".into()));
    assert!(old ^ selected, "unexpected preflight result {result:?}");
    println!(
        "R66_PLY_DOMAIN case=aggregate_vertices old={old} selected={selected} before_allocation=true"
    );
    gap += usize::from(!selected);
    assert_eq!(
        gap, 0,
        "R66 selected face colors must enforce declared scalar/index domain and item limits"
    );
}
