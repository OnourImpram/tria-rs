//! R102 OLD-first PCL PointXYZRGBA import. Authored PCD bytes and independent
//! uchar PLY oracle, with the existing opaque RGB exporter left unchanged.
#![cfg(feature = "assets")]
use std::fmt::Write as _;
use tria::{
    assets,
    export::GlbExport,
    geometry::{
        MeshData, MeshFileError, Topology, parse_pcd, parse_ply, to_pcd_bounded, to_ply_bounded,
    },
    prelude::*,
};

const CAP: usize = 8 * 1024 * 1024;
const OLD: &str = "PCD unsupported FIELDS entry";
const DIM: &str =
    "PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS";
const OPAQUE: &str = "PCD export requires opaque exactly representable sRGB8 colors";
const POS: [[f32; 3]; 8] = [
    [-1., 0., 0.5],
    [1., -0., 0.25],
    [-1., 0., 0.5],
    [0.25, 0.75, -0.5],
    [0.5, -0.5, 0.125],
    [-0.25, 0.625, -0.25],
    [0.125, 0., 0.5],
    [0.5, 0.25, 0.],
];
const NORMAL: [[f32; 3]; 8] = [
    [0., 0., 1.],
    [0., 1., 0.],
    [1., 0., 0.],
    [-1., 0., 0.],
    [0., -1., 0.],
    [0., 0., -1.],
    [0., -0., 1.],
    [0., 1., 0.],
];
const WORDS: [u32; 8] = [
    0xffffffff, 0xff800000, 0x7fc01234, 0x80000000, 0x00010203, 0x010080ff, 0x00ff1234, 0x807f80ff,
];
const ENCODINGS: [&str; 3] = ["ascii", "binary", "binary_compressed"];
const IDX: [u32; 8] = [0, 1, 2, 3, 4, 5, 6, 7];
const RGB_FIELDS: [&str; 7] = ["x", "y", "z", "normal_x", "normal_y", "normal_z", "rgba"];

fn fnv(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325, |h, &b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}
fn fields(reverse: bool, normals: bool, color: &str) -> Vec<&str> {
    let mut f = if normals {
        RGB_FIELDS[..6].to_vec()
    } else {
        RGB_FIELDS[..3].to_vec()
    };
    if !color.is_empty() {
        f.push(color);
    }
    if reverse {
        f.reverse();
    }
    f
}
fn header(
    enc: &str,
    f: &[&str],
    kind: &str,
    reverse: bool,
    points: usize,
    width: usize,
) -> Vec<u8> {
    let types = f
        .iter()
        .map(|n| {
            if matches!(*n, "rgb" | "rgba") {
                kind
            } else {
                "F"
            }
        })
        .collect::<Vec<_>>();
    let mut h = format!(
        "VERSION .7\nFIELDS {}\nSIZE {}\nTYPE {}\n",
        f.join(" "),
        vec!["4"; f.len()].join(" "),
        types.join(" ")
    );
    if !reverse {
        writeln!(h, "COUNT {}", vec!["1"; f.len()].join(" ")).unwrap();
    }
    write!(
        h,
        "WIDTH {width}\nHEIGHT {}\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS {points}\nDATA {enc}\n",
        points / width
    )
    .unwrap();
    h.into_bytes()
}
fn value(field: &str, i: usize, words: &[u32; 8]) -> u32 {
    match field {
        "x" => POS[i][0].to_bits(),
        "y" => POS[i][1].to_bits(),
        "z" => POS[i][2].to_bits(),
        "normal_x" => NORMAL[i][0].to_bits(),
        "normal_y" => NORMAL[i][1].to_bits(),
        "normal_z" => NORMAL[i][2].to_bits(),
        "rgb" | "rgba" => words[i],
        _ => unreachable!(),
    }
}
fn lzf_literal(bytes: &[u8]) -> Vec<u8> {
    let mut payload = Vec::new();
    for chunk in bytes.chunks(32) {
        payload.push(u8::try_from(chunk.len() - 1).unwrap());
        payload.extend_from_slice(chunk);
    }
    let mut out = Vec::new();
    out.extend(u32::try_from(payload.len()).unwrap().to_le_bytes());
    out.extend(u32::try_from(bytes.len()).unwrap().to_le_bytes());
    out.extend(payload);
    out
}
fn wire(
    enc: &str,
    reverse: bool,
    normals: bool,
    color: &str,
    kind: &str,
    words: &[u32; 8],
) -> Vec<u8> {
    let f = fields(reverse, normals, color);
    let mut out = header(enc, &f, kind, reverse, 8, if reverse { 2 } else { 4 });
    match enc {
        "ascii" => {
            let mut rows = String::new();
            for i in 0..8 {
                for (j, &name) in f.iter().enumerate() {
                    if j != 0 {
                        rows.push(' ');
                    }
                    let bits = value(name, i, words);
                    if name == color && kind == "U" {
                        write!(rows, "{bits}").unwrap();
                    } else {
                        write!(rows, "{}", f32::from_bits(bits)).unwrap();
                    }
                }
                rows.push('\n');
            }
            out.extend(rows.as_bytes());
        }
        "binary" => {
            for i in 0..8 {
                for &name in &f {
                    out.extend(value(name, i, words).to_le_bytes());
                }
            }
        }
        "binary_compressed" => {
            let mut bytes = Vec::new();
            for name in f {
                for i in 0..8 {
                    bytes.extend(value(name, i, words).to_le_bytes());
                }
            }
            out.extend(lzf_literal(&bytes));
        }
        _ => unreachable!(),
    }
    out
}
fn gold_ply(normals: bool, colored: bool, words: &[u32; 8]) -> Vec<u8> {
    let mut h = String::from(
        "ply\nformat ascii 1.0\nelement vertex 8\nproperty float x\nproperty float y\nproperty float z\n",
    );
    if normals {
        h.push_str("property float nx\nproperty float ny\nproperty float nz\n");
    }
    if colored {
        h.push_str(
            "property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\n",
        );
    }
    h.push_str("end_header\n");
    for i in 0..8 {
        let [x, y, z] = POS[i];
        write!(h, "{x} {y} {z}").unwrap();
        if normals {
            let [x, y, z] = NORMAL[i];
            write!(h, " {x} {y} {z}").unwrap();
        }
        if colored {
            let [b, g, r, a] = words[i].to_le_bytes();
            write!(h, " {r} {g} {b} {a}").unwrap();
        }
        h.push('\n');
    }
    h.into_bytes()
}
fn opaque_words() -> [u32; 8] {
    WORDS.map(|w| w | 0xff000000)
}
fn rgb_words() -> [u32; 8] {
    WORDS.map(|w| w & 0x00ffffff)
}
fn error<T: std::fmt::Debug>(r: Result<T, MeshFileError>) -> String {
    match r {
        Err(MeshFileError::Format(s)) => s,
        other => panic!("expected exact PCD Format, got {other:?}"),
    }
}
fn glb(mesh: &MeshData) -> Vec<u8> {
    let mut s = Stage::default();
    let id = s.meshes.insert(mesh.clone());
    let mat = s.materials.insert(Material {
        unlit: true,
        ..Material::default()
    });
    let n = s.scene.add_root(Node::new("PointXYZRGBA")).unwrap();
    s.attach(n, id, mat).unwrap();
    GlbExport::new(&s).to_bytes().unwrap()
}
fn check(mesh: &MeshData, gold: &MeshData, normals: bool, words: Option<&[u32; 8]>) {
    assert_eq!(mesh, gold);
    assert_eq!(mesh.topology(), Topology::PointList);
    assert_eq!(mesh.indices(), IDX);
    assert_eq!(mesh.vertices().len(), 8);
    assert!(mesh.uv1().is_none() && mesh.source_uv0().is_none() && mesh.tangents().is_none());
    assert!(mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty());
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(
            v.position.to_array().map(f32::to_bits),
            POS[i].map(f32::to_bits)
        );
        assert_eq!(
            v.normal.to_array().map(f32::to_bits),
            if normals {
                NORMAL[i].map(f32::to_bits)
            } else {
                [0; 3]
            }
        );
        assert_eq!(v.uv.map(f32::to_bits), [0; 2]);
    }
    if let Some(w) = words {
        for (c, &packed) in mesh.colors().unwrap().iter().zip(w) {
            let [b, g, r, a] = packed.to_le_bytes();
            for (&actual, byte) in c[..3].iter().zip([r, g, b]) {
                let s = f64::from(byte) / 255.;
                let want = if s <= 0.04045 {
                    s / 12.92
                } else {
                    ((s + 0.055) / 1.055).powf(2.4)
                };
                assert!((f64::from(actual) - want).abs() < 1e-6);
            }
            assert_eq!(c[3].to_bits(), (f32::from(a) / 255.).to_bits());
        }
    } else {
        assert!(mesh.colors().is_none());
    }
    let actual = glb(mesh);
    assert_eq!(actual, glb(gold));
    let model = assets::load_glb(&actual).unwrap();
    let primitive = &model.meshes[0].primitives[0];
    assert_eq!(primitive.mesh, *mesh);
    assert_eq!(primitive.colors.as_deref(), mesh.colors());
    assert_eq!(
        to_ply_bounded(mesh, CAP).unwrap(),
        to_ply_bounded(gold, CAP).unwrap()
    );
}
#[test]
fn r102_prior_opaque_rgb_and_plain() {
    let low = rgb_words();
    let opaque = opaque_words();
    for enc in ENCODINGS {
        for (color, kind) in [("", "F"), ("rgb", "U"), ("rgb", "F")] {
            let colored = color == "rgb";
            let input = wire(enc, false, true, color, kind, &low);
            let m = parse_pcd(&input).unwrap();
            let gold = parse_ply(&gold_ply(true, colored, &opaque)).unwrap();
            check(&m, &gold, true, colored.then_some(&opaque));
            let out = to_pcd_bounded(&m, CAP).unwrap();
            assert_eq!(parse_pcd(&out).unwrap(), m);
            println!(
                "R102_PCD_RGBA_NATIVE case=prior enc={enc} color={color:?} kind={kind} wire={:016x} retained=true",
                fnv(&input)
            );
        }
        let high = wire(enc, false, true, "rgb", "U", &WORDS);
        assert_eq!(
            error(parse_pcd(&high)),
            "PCD rgb must contain only the low 24 packed RGB bits"
        );
        let negative = WORDS.map(|_| 0x80000000);
        let high_float = wire(enc, false, true, "rgb", "F", &negative);
        assert_eq!(
            error(parse_pcd(&high_float)),
            "PCD rgb must contain only the low 24 packed RGB bits"
        );
        println!(
            "R102_PCD_RGBA_NATIVE case=prior_high enc={enc} u={:016x} f={:016x} retained=true",
            fnv(&high),
            fnv(&high_float)
        );
    }
}
fn valid(enc: &str) {
    let mut old_count = 0;
    for reverse in [false, true] {
        for normals in [false, true] {
            for opaque in [false, true] {
                let words = if opaque { opaque_words() } else { WORDS };
                let mut input = wire(enc, reverse, normals, "rgba", "U", &words);
                let gold = parse_ply(&gold_ply(normals, true, &words)).unwrap();
                check(&gold, &gold, normals, Some(&words));
                let result = parse_pcd(&input);
                let old = matches!(&result,Err(MeshFileError::Format(s))if s==OLD);
                let digest = fnv(&input);
                if old {
                    old_count += 1;
                } else {
                    let m = result.unwrap();
                    input.fill(0);
                    check(&m, &gold, normals, Some(&words));
                    if opaque {
                        let reference =
                            parse_pcd(&wire(enc, reverse, normals, "rgb", "U", &rgb_words()))
                                .unwrap();
                        assert_eq!(
                            to_pcd_bounded(&m, CAP).unwrap(),
                            to_pcd_bounded(&reference, CAP).unwrap()
                        );
                    } else {
                        assert_eq!(error(to_pcd_bounded(&m, CAP)), OPAQUE);
                    }
                }
                println!(
                    "R102_PCD_RGBA_NATIVE case=valid enc={enc} reverse={reverse} normals={normals} opaque={opaque} wire={digest:016x} old={old} desired={}",
                    !old
                );
            }
        }
    }
    assert_eq!(old_count, 0, "R102_PCD_RGBA_REQUIRED valid {enc}");
}
#[test]
fn r102_rgba_ascii() {
    valid("ascii");
}
#[test]
fn r102_rgba_binary() {
    valid("binary");
}
#[test]
fn r102_rgba_lzf() {
    valid("binary_compressed");
}

fn replace(src: &[u8], from: &str, to: &str) -> Vec<u8> {
    let b = std::str::from_utf8(src).unwrap();
    assert_eq!(b.matches(from).count(), 1);
    b.replace(from, to).into_bytes()
}
fn one_header(f: &[&str], kind: &str, enc: &str) -> Vec<u8> {
    header(enc, f, kind, false, 1, 1)
}
fn malformed() -> Vec<(&'static str, Vec<u8>, &'static str)> {
    let a = wire("ascii", false, false, "rgba", "U", &WORDS);
    let b = wire("binary", false, false, "rgba", "U", &WORDS);
    let mut cases = vec![
        (
            "mixed-rgb-first",
            one_header(&["x", "y", "z", "rgb", "rgba"], "U", "ascii"),
            "PCD rgb and rgba fields are mutually exclusive",
        ),
        (
            "mixed-rgba-first",
            one_header(&["rgba", "x", "y", "z", "rgb"], "U", "ascii"),
            "PCD rgb and rgba fields are mutually exclusive",
        ),
        (
            "mixed-normals-rgb-first",
            one_header(
                &[
                    "x", "y", "z", "normal_x", "normal_y", "normal_z", "rgb", "rgba",
                ],
                "U",
                "ascii",
            ),
            "PCD rgb and rgba fields are mutually exclusive",
        ),
        (
            "mixed-normals-rgba-first",
            one_header(
                &[
                    "rgba", "x", "y", "z", "normal_x", "normal_y", "normal_z", "rgb",
                ],
                "U",
                "ascii",
            ),
            "PCD rgb and rgba fields are mutually exclusive",
        ),
        (
            "duplicate-rgba",
            one_header(&["x", "y", "z", "rgba", "rgba"], "U", "ascii"),
            "PCD duplicate or excessive fields",
        ),
        (
            "rgba-f",
            replace(&a, "TYPE F F F U", "TYPE F F F F"),
            "PCD rgba requires scalar U TYPE",
        ),
        (
            "rgba-i",
            replace(&a, "TYPE F F F U", "TYPE F F F I"),
            "PCD rgba requires scalar U TYPE",
        ),
        (
            "size8",
            replace(&a, "SIZE 4 4 4 4", "SIZE 4 4 4 8"),
            "PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)",
        ),
        (
            "count2",
            replace(&a, "COUNT 1 1 1 1", "COUNT 1 1 1 2"),
            "PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)",
        ),
        (
            "negative",
            replace(&a, "4294967295", "-1"),
            "PCD invalid unsigned rgba word",
        ),
        (
            "overflow",
            replace(&a, "4294967295", "4294967296"),
            "PCD invalid unsigned rgba word",
        ),
        (
            "fraction",
            replace(&a, "4294967295", "1.5"),
            "PCD invalid unsigned rgba word",
        ),
        (
            "nonfinite-color",
            replace(&a, "4294967295", "NaN"),
            "PCD invalid unsigned rgba word",
        ),
        (
            "nonfinite-xyz",
            replace(&a, "-1 0 0.5 4294967295", "NaN 0 0.5 4294967295"),
            "PCD nonfinite float field",
        ),
        (
            "binary-short",
            b[..b.len() - 1].to_vec(),
            "PCD binary body size mismatch",
        ),
    ];
    let mut normal = wire("binary", false, true, "rgba", "U", &WORDS);
    let start = normal
        .windows(12)
        .position(|x| x == b"DATA binary\n")
        .unwrap()
        + 12;
    normal[start + 12..start + 16].copy_from_slice(&f32::INFINITY.to_le_bytes());
    cases.push((
        "nonfinite-normal",
        normal,
        "PCD nonfinite position or normal",
    ));
    let lzf = wire("binary_compressed", false, false, "rgba", "U", &WORDS);
    let start = lzf
        .windows(23)
        .position(|x| x == b"DATA binary_compressed\n")
        .unwrap()
        + 23;
    cases.push((
        "lzf-prefix",
        lzf[..start + 7].to_vec(),
        "PCD compressed size prefix is truncated",
    ));
    let mut wrong = lzf.clone();
    wrong[start + 4..start + 8].copy_from_slice(&129_u32.to_le_bytes());
    cases.push(("lzf-decoded", wrong, "PCD compressed decoded size mismatch"));
    let mut invalid = lzf[..start].to_vec();
    invalid.extend(2_u32.to_le_bytes());
    invalid.extend(128_u32.to_le_bytes());
    invalid.extend([32, 0]);
    cases.push((
        "lzf-history",
        invalid,
        "PCD compressed backreference exceeds available history",
    ));
    let mut truncated = lzf[..start].to_vec();
    truncated.extend(2_u32.to_le_bytes());
    truncated.extend(128_u32.to_le_bytes());
    truncated.extend([31, 0]);
    cases.push((
        "lzf-literal",
        truncated,
        "PCD compressed literal is truncated",
    ));
    cases
}
#[test]
fn r102_rgba_specific_malformed_domains() {
    let mut old_count = 0;
    let cases = malformed();
    assert_eq!(cases.len(), 20);
    for (name, input, want) in cases {
        let actual = error(parse_pcd(&input));
        let old = actual == OLD;
        if old {
            old_count += 1;
        } else {
            assert_eq!(actual, want, "{name}");
        }
        println!(
            "R102_PCD_RGBA_NATIVE case=domain name={name} wire={:016x} old={old} desired={} error={actual:?}",
            fnv(&input),
            !old
        );
    }
    assert_eq!(old_count, 0, "R102_PCD_RGBA_REQUIRED malformed");
}
#[test]
fn r102_rgba_bounds_and_dense_lzf() {
    let a = wire("ascii", false, false, "rgba", "U", &WORDS);
    let too_many = header("ascii", &["x", "y", "z", "rgba"], "U", true, 250001, 250001);
    assert_eq!(error(parse_pcd(&too_many)), DIM);
    let bad_view = replace(&a, "VIEWPOINT 0 0 0 1 0 0 0", "VIEWPOINT 1 0 0 1 0 0 0");
    assert_eq!(
        error(parse_pcd(&bad_view)),
        "PCD only omitted or identity VIEWPOINT is supported"
    );
    let mut big = a.clone();
    big.resize(CAP + 1, 0);
    assert_eq!(error(parse_pcd(&big)), "PCD source file exceeds 8 MiB");
    let mut huge = vec![b'#'; 16384];
    huge.push(b'\n');
    huge.extend(&a);
    assert_eq!(
        error(parse_pcd(&huge)),
        "PCD missing DATA or header exceeds 16 KiB"
    );
    let f = fields(false, true, "rgba");
    let mut dense = header("binary_compressed", &f, "U", false, 250000, 500);
    let mut data = Vec::new();
    for name in &f {
        let word = value(name, 4, &WORDS).to_le_bytes();
        for _ in 0..250000 {
            data.extend(word);
        }
    }
    assert_eq!(data.len(), 7000000);
    dense.extend(lzf_literal(&data));
    assert!(dense.len() < CAP);
    let digest = fnv(&dense);
    let result = parse_pcd(&dense);
    let old = matches!(&result,Err(MeshFileError::Format(s))if s==OLD);
    if !old {
        let m = result.unwrap();
        let oracle = parse_ply(&gold_ply(true, true, &WORDS)).unwrap();
        assert_eq!(m.topology(), Topology::PointList);
        assert_eq!(m.vertices().len(), 250000);
        assert_eq!(m.colors().unwrap().len(), 250000);
        for (i, ((v, c), &idx)) in m
            .vertices()
            .iter()
            .zip(m.colors().unwrap())
            .zip(m.indices())
            .enumerate()
        {
            assert_eq!(*v, oracle.vertices()[4]);
            assert_eq!(
                c.map(f32::to_bits),
                oracle.colors().unwrap()[4].map(f32::to_bits)
            );
            assert_eq!(usize::try_from(idx).unwrap(), i);
        }
    }
    println!(
        "R102_PCD_RGBA_NATIVE case=dense points=250000 decoded=7000000 wire={digest:016x} old={old} desired={} unchanged_caps=4",
        !old
    );
    assert!(!old, "R102_PCD_RGBA_REQUIRED dense");
}
