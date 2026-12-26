//! Independently authored OBJ physical/logical continuation fixtures.
use std::fmt::Write as _;
use tria_assets::{Asset, AssetError, Limits, load_obj, load_obj_with};
use tria_geometry::{MeshData, Topology};
use tria_math::Vec3;

const H: &str = "o shape\nv -0.75 -0.5 0.25 1 0 0\nv -0.25 -0.5 0.25 0 1 0\nv -0.25 0.5 0.25 0 0 1\nv -0.75 0.5 0.25 1 1 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\n";
const FACE: &str = "f 1/1/1 2/2/1 3/3/1\n";
const FACE_CONT: &str = "f 1/1/1 2/2/1 \\\n 3/3/1\n";
const LINE: &str = "l -4/-4 -3/-3 -2/-2\n";
const LINE_CONT: &str = "l -4/-4 \\\n -3/-3 \\\n -2/-2\n";
const POINT: &str = "p -3 -1 -3\n";
const POINT_CONT: &str = "p -3 \\\n -1 -3\n";
const POS: [[f32; 3]; 4] = [
    [-0.75, -0.5, 0.25],
    [-0.25, -0.5, 0.25],
    [-0.25, 0.5, 0.25],
    [-0.75, 0.5, 0.25],
];
const UV: [[f32; 2]; 4] = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
const RGB: [[f32; 4]; 4] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 1.],
    [1.; 4],
];
const MTL: &[u8] = b"newmtl painted\nKd 0.25 0.5 0.75\n";

fn text(record: &str) -> String {
    format!("{H}{record}")
}
fn one(asset: &Asset) -> &MeshData {
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.nodes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 1);
    assert!(asset.warnings.is_empty());
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(p.colors.as_deref(), p.mesh.colors());
    &p.mesh
}
fn check(asset: &Asset, topology: Topology) {
    let mesh = one(asset);
    let (source, indices): (&[usize], &[u32]) = match topology {
        Topology::TriangleList => (&[0, 1, 2], &[0, 1, 2]),
        Topology::LineList => (&[0, 1, 2], &[0, 1, 1, 2]),
        Topology::PointList => (&[1, 3], &[0, 1, 0]),
    };
    assert_eq!(mesh.topology(), topology);
    assert_eq!(mesh.indices(), indices);
    assert_eq!(mesh.vertices().len(), source.len());
    let colors = mesh.colors().unwrap();
    for ((v, c), &s) in mesh.vertices().iter().zip(colors).zip(source) {
        assert_eq!(v.position.to_array(), POS[s]);
        assert_eq!(*c, RGB[s]);
        assert_eq!(
            v.normal,
            if topology == Topology::TriangleList {
                Vec3::Z
            } else {
                Vec3::ZERO
            }
        );
        assert_eq!(
            v.uv,
            if topology == Topology::PointList {
                [0.; 2]
            } else {
                UV[s]
            }
        );
    }
}
fn plain(record: &str, topology: Topology) -> Asset {
    let asset = load_obj(&text(record)).unwrap();
    check(&asset, topology);
    asset
}
fn error(line: usize, reason: &'static str) -> AssetError {
    AssetError::Wavefront { line, reason }
}
fn report(label: &str, result: &Result<Asset, AssetError>) {
    match result {
        Ok(asset) => {
            let count =
                asset
                    .meshes
                    .iter()
                    .flat_map(|m| &m.primitives)
                    .fold([0; 3], |[b, v, i], p| {
                        [
                            b + 1,
                            v + p.mesh.vertices().len(),
                            i + p.mesh.indices().len(),
                        ]
                    });
            println!(
                "R63 native probe {label}: Ok({},{},{})",
                count[0], count[1], count[2]
            );
        }
        Err(e) => println!("R63 native probe {label}: Err({e:?})"),
    }
}
fn same(a: &Asset, b: &Asset) {
    assert_eq!(a.meshes.len(), b.meshes.len());
    assert_eq!(a.nodes.len(), b.nodes.len());
    for (x, y) in a.meshes.iter().zip(&b.meshes) {
        assert_eq!(x.name, y.name);
        assert_eq!(x.primitives.len(), y.primitives.len());
        for (p, q) in x.primitives.iter().zip(&y.primitives) {
            assert_eq!(p.mesh, q.mesh);
            assert_eq!(p.material, q.material);
            assert_eq!(p.colors, q.colors);
        }
    }
}
fn with_limits(source: &str, limits: Limits) -> Result<Asset, AssetError> {
    load_obj_with(source, limits, |_| None)
}
fn literal(source: &str, calls: &mut Vec<String>) -> Result<Asset, AssetError> {
    load_obj_with(source, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        if matches!(
            uri,
            "folder/longname.mtl" | "folder\\literal.mtl" | "trailing\\"
        ) {
            Some(MTL)
        } else {
            None
        }
    })
}

#[test]
fn r63_prior_plain_topologies_and_literal_controls() {
    for (record, topology) in [
        (FACE, Topology::TriangleList),
        (LINE, Topology::LineList),
        (POINT, Topology::PointList),
    ] {
        let reference = plain(record, topology);
        same(
            &load_obj(&text(record).replace('\n', "\r\n")).unwrap(),
            &reference,
        );
        same(
            &load_obj(&format!("\u{feff}{}", text(record))).unwrap(),
            &reference,
        );
    }
    let comments = format!("{H}# ignored \\\n{FACE}# another \\\n");
    same(
        &load_obj(&comments).unwrap(),
        &plain(FACE, Topology::TriangleList),
    );
    let inline = format!("{H}{} # trailing comment \\\n{POINT}", FACE.trim_end());
    let simple = load_obj(&format!("{H}{FACE}{POINT}")).unwrap();
    same(&load_obj(&inline).unwrap(), &simple);
    let mut calls = Vec::new();
    let source = format!("{H}mtllib folder\\literal.mtl\nusemtl painted\n{FACE}mtllib trailing\\");
    let a = literal(&source, &mut calls).unwrap();
    assert_eq!(calls, ["folder\\literal.mtl", "trailing\\"]);
    assert_eq!(a.materials[0].name, "painted");
    assert_eq!(a.materials[0].base_color[..3], [0.25, 0.5, 0.75]);
    assert_eq!(a.meshes[0].primitives[0].material, Some(0));
    assert!(a.warnings.is_empty());
    println!(
        "R63 prior plain topology positions/indices/UV/RGB exact; LF/CRLF/BOM; comment backslash and literal resolver exact"
    );
}

fn ring() -> String {
    let mut out = String::new();
    for i in 0..256 {
        let t = f64::from(i) * std::f64::consts::TAU / 256.0;
        let (s, c) = t.sin_cos();
        writeln!(out, "v {} {} 0.25", c as f32, s as f32).unwrap();
    }
    out
}
fn face_refs(count: usize) -> String {
    (1..=count)
        .map(|i| i.to_string())
        .collect::<Vec<_>>()
        .join(" ")
}

#[test]
fn r63_prior_per_statement_limits_and_malformed_controls() {
    let base = text(FACE);
    assert!(
        with_limits(
            &base,
            Limits {
                max_file_bytes: base.len(),
                max_indices: 3,
                ..Limits::default()
            }
        )
        .is_ok()
    );
    assert_eq!(
        with_limits(
            &base,
            Limits {
                max_file_bytes: base.len() - 1,
                ..Limits::default()
            }
        )
        .unwrap_err(),
        AssetError::Limit("OBJ bytes")
    );
    assert_eq!(
        with_limits(
            &base,
            Limits {
                max_indices: 2,
                ..Limits::default()
            }
        )
        .unwrap_err(),
        AssetError::Limit("triangle indices")
    );
    assert_eq!(
        load_obj(&text("f 1 2 999\n")).unwrap_err(),
        error(11, "index out of range")
    );
    assert_eq!(
        load_obj(&text("p 1/1\n")).unwrap_err(),
        error(11, "malformed point corner")
    );
    assert_eq!(
        load_obj(&text("f 1 2 \\ \n3\n")).unwrap_err(),
        error(11, "invalid index")
    );
    assert_eq!(
        load_obj(&text("curv 1 2 3\n")).unwrap_err(),
        AssetError::Invalid("OBJ contains no faces")
    );
    let ring = ring();
    let a = load_obj(&format!("{ring}f {}\n", face_refs(256))).unwrap();
    assert_eq!(
        (one(&a).vertices().len(), one(&a).indices().len()),
        (256, 762)
    );
    assert_eq!(
        load_obj(&format!("{H}f {}\n", "1 ".repeat(257))).unwrap_err(),
        AssetError::Limit("256 corners per polygon")
    );
    println!(
        "R63 prior file/index caps, plain 256 polygon/762 indices, 257 cap, ordinary malformed and freeform exact"
    );
}

#[test]
fn r63_desired_face_lf_crlf_and_quad() {
    let expected = plain(FACE, Topology::TriangleList);
    let quad = load_obj(&text("f 1/1/1 2/2/1 3/3/1 4/4/1\n")).unwrap();
    let q = one(&quad);
    assert_eq!((q.vertices().len(), q.indices().len()), (4, 6));
    for tri in q.indices().as_chunks::<3>().0 {
        let [p, r, s] = tri.map(|i| q.vertices()[i as usize].position);
        assert!((r - p).cross(s - p).z > 0.);
    }
    let source = text(FACE_CONT);
    let a = load_obj(&source);
    let b = load_obj(&source.replace('\n', "\r\n"));
    let c = load_obj(&text("f 1/1/1 2/2/1 \\\n 3/3/1 4/4/1\n"));
    report("face-lf", &a);
    report("face-crlf", &b);
    report("face-quad", &c);
    for result in [a, b] {
        let actual = result.expect("R63 continued FACE must import");
        check(&actual, Topology::TriangleList);
        same(&actual, &expected);
    }
    same(&c.unwrap(), &quad);
    println!("R63 exact continued LF/CRLF triangle, independent quad winding and attributes match");
}

#[test]
fn r63_desired_line_continuation() {
    let expected = plain(LINE, Topology::LineList);
    let source = text(LINE_CONT);
    let a = load_obj(&source);
    let b = load_obj(&source.replace('\n', "\r\n"));
    report("line-lf", &a);
    report("line-crlf", &b);
    for result in [a, b] {
        let actual = result.expect("R63 continued LINE must import");
        check(&actual, Topology::LineList);
        same(&actual, &expected);
    }
    let a = load_obj(&format!("{H}{LINE_CONT}l -1/-1 -4/-4\n")).unwrap();
    let b = load_obj(&format!("{H}{LINE}l -1/-1 -4/-4\n")).unwrap();
    same(&a, &b);
    assert_eq!(one(&a).indices(), &[0, 1, 1, 2, 3, 0]);
    println!("R63 exact continued line pair order, relative UV references and no implicit bridge");
}

#[test]
fn r63_desired_point_continuation() {
    let expected = plain(POINT, Topology::PointList);
    let source = text(POINT_CONT);
    let a = load_obj(&source);
    let b = load_obj(&source.replace('\n', "\r\n"));
    report("point-lf", &a);
    report("point-crlf", &b);
    for result in [a, b] {
        let actual = result.expect("R63 continued POINT must import");
        check(&actual, Topology::PointList);
        same(&actual, &expected);
    }
    println!("R63 exact continued point occurrences=3 unique=2 and RGB");
}

#[test]
fn r63_desired_numeric_token_continuation() {
    let expected = plain(FACE, Topology::TriangleList);
    let base = text(FACE);
    let a = load_obj(&base.replace("v -0.75 -0.5 0.25 1 0 0\n", "v -0.\\\n75 -0.5 0.25 1 0 0\n"));
    let b = load_obj(&base.replace("vt 1 0\n", "vt 1 \\\n0\n"));
    let c = load_obj(&base.replace("vn 0 0 1\n", "vn 0 0 \\\n1\n"));
    report("numeric-position", &a);
    report("numeric-uv", &b);
    report("numeric-normal", &c);
    for result in [a, b, c] {
        same(
            &result.expect("R63 numeric continuation must splice exact bytes"),
            &expected,
        );
    }
    println!("R63 exact numeric token splice and position/UV/normal source rows");
}

#[test]
fn r63_desired_resolver_and_mixed_topology() {
    let ordinary =
        format!("{H}mtllib folder/longname.mtl\nusemtl painted\ns 1\n{FACE}{LINE}{POINT}");
    let continued =
        format!("{H}mtllib folder/long\\\nname.mtl\nusemtl painted\ns 1\n{FACE}{LINE}{POINT}");
    let mut old = Vec::new();
    let expected = literal(&ordinary, &mut old).unwrap();
    assert_eq!(old, ["folder/longname.mtl"]);
    assert_eq!(expected.meshes[0].primitives.len(), 3);
    let mut calls = Vec::new();
    let result = literal(&continued, &mut calls);
    report("resolver", &result);
    println!("R63 resolver calls={calls:?}");
    assert!(
        calls == ["folder/longname.mtl"],
        "R63 continued resolver name must splice exactly"
    );
    let actual = result.unwrap();
    assert!(actual.warnings.is_empty());
    same(&actual, &expected);
    assert_eq!(actual.materials.len(), 1);
    assert_eq!(actual.materials[0].name, "painted");
    assert_eq!(
        actual.materials[0].base_color,
        expected.materials[0].base_color
    );
    assert!(
        actual.meshes[0]
            .primitives
            .iter()
            .all(|p| p.material == Some(0))
    );
    // Additional fully continued mixed package uses the same authored material
    // and topology breaks; it must never lose or merge the separate runs.
    let mixed = format!(
        "{H}mtllib folder/longname.mtl\nusemtl painted\ns 1\n{FACE_CONT}{LINE_CONT}{POINT_CONT}"
    );
    let mut calls = Vec::new();
    same(&literal(&mixed, &mut calls).unwrap(), &expected);
    assert_eq!(calls, ["folder/longname.mtl"]);
    println!("R63 exact resolver literal once, material and three ordered topology batches");
}

#[test]
fn r63_desired_continued_limits() {
    let source = text(FACE_CONT);
    let a = with_limits(
        &source,
        Limits {
            max_file_bytes: source.len(),
            max_indices: 3,
            ..Limits::default()
        },
    );
    let b = with_limits(
        &source,
        Limits {
            max_file_bytes: source.len() - 1,
            ..Limits::default()
        },
    );
    let c = with_limits(
        &source,
        Limits {
            max_indices: 2,
            ..Limits::default()
        },
    );
    let oversized = text(&format!("f {}\\\n{}\n", "1 ".repeat(128), "1 ".repeat(129)));
    let d = load_obj(&oversized);
    report("limit-exact", &a);
    report("limit-file-low", &b);
    report("limit-index-low", &c);
    report("limit-polygon", &d);
    check(
        &a.expect("R63 exact continued budgets must admit"),
        Topology::TriangleList,
    );
    assert_eq!(b.unwrap_err(), AssetError::Limit("OBJ bytes"));
    assert_eq!(c.unwrap_err(), AssetError::Limit("triangle indices"));
    assert_eq!(d.unwrap_err(), AssetError::Limit("256 corners per polygon"));
    let ring = ring();
    let first = (1..=128)
        .map(|i| i.to_string())
        .collect::<Vec<_>>()
        .join(" ");
    let second = (129..=256)
        .map(|i| i.to_string())
        .collect::<Vec<_>>()
        .join(" ");
    let joined = load_obj(&format!("{ring}f {first} \\\n{second}\n")).unwrap();
    let single = load_obj(&format!("{ring}f {}\n", face_refs(256))).unwrap();
    same(&joined, &single);
    assert_eq!(one(&joined).indices().len(), 762);
    println!(
        "R63 exact raw byte cap, continued triangle index cap, 256/257 logical corner boundary"
    );
}

#[test]
fn r63_desired_logical_diagnostics() {
    let a = load_obj(&text("f 1 2 3 \\\n"));
    let b = load_obj(&text("f 1 2 \\\n999\n"));
    let c = load_obj(&format!("{H}{FACE_CONT}p 999\n"));
    report("diagnostic-dangling", &a);
    report("diagnostic-later", &b);
    report("diagnostic-next", &c);
    assert_eq!(
        a.unwrap_err(),
        error(11, "unterminated OBJ continuation"),
        "R63 logical-line diagnostics must retain physical start"
    );
    assert_eq!(b.unwrap_err(), error(11, "index out of range"));
    assert_eq!(c.unwrap_err(), error(13, "index out of range"));
    println!("R63 exact dangling start11, later-fragment start11, next physical13 diagnostics");
}
