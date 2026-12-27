//! Independently authored ordinary PCD import wire and existing native controls.
use super::*;
use std::sync::Arc;
use tria::geometry::parse_pcd;

pub(super) const CAP: usize = 8 * 1024 * 1024;
pub(super) const ENCODINGS: [&str; 3] = ["ascii", "binary", "binary_compressed"];
pub(super) const HEADER: &str = "VERSION 0.7\nFIELDS rgb z normal_y x normal_z y normal_x\nSIZE 4 4 4 4 4 4 4\nTYPE U F F F F F F\nCOUNT 1 1 1 1 1 1 1\nWIDTH 4\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 4\nDATA ";
const ASCII: &str = "16711680 0.5 0.0 -1.0 1.0 0.0 0.0\n65280 0.25 1.0 1.0 0.0 -0.0 0.0\n255 0.5 0.0 -1.0 0.0 0.0 1.0\n16777215 -0.5 0.0 0.25 0.0 0.75 -1.0\n";
const ROWS: [(u32, [f32; 6]); 4] = [
    (0xff0000, [0.5, 0., -1., 1., 0., 0.]),
    (0x00ff00, [0.25, 1., 1., 0., -0.0, 0.]),
    (0x0000ff, [0.5, 0., -1., 0., 0., 1.]),
    (0xffffff, [-0.5, 0., 0.25, 0., 0.75, -1.]),
];
pub(super) const POS: [[f32; 3]; 4] = [
    [-1., 0., 0.5],
    [1., -0.0, 0.25],
    [-1., 0., 0.5],
    [0.25, 0.75, -0.5],
];
pub(super) const NORMAL: [[f32; 3]; 4] = [[0., 0., 1.], [0., 1., 0.], [1., 0., 0.], [-1., 0., 0.]];
pub(super) const COLOR: [[f32; 4]; 4] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 1.],
    [1., 1., 1., 1.],
];
pub(super) const PLAIN:&[u8]=b"VERSION .7\nFIELDS z x y\nSIZE 4 4 4\nTYPE F F F\nWIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA ascii\n0.5 -1 0\n0.25 1 -0\n";
pub(super) const PLY:&[u8]=b"ply\nformat ascii 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nend_header\n-1 0 0.5\n1 -0 0.25\n";
const TRS: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];

pub(super) fn wire(kind: &str) -> Vec<u8> {
    let mut out = format!("{HEADER}{kind}\n").into_bytes();
    let words = ROWS.map(|(rgb, rest)| {
        let mut row = [0_u32; 7];
        row[0] = rgb;
        row[1..].copy_from_slice(&rest.map(f32::to_bits));
        row
    });
    match kind {
        "ascii" => out.extend_from_slice(ASCII.as_bytes()),
        "binary" => {
            for word in words.into_iter().flatten() {
                out.extend(word.to_le_bytes());
            }
        }
        "binary_compressed" => {
            let mut columns = Vec::new();
            for field in [0, 1, 2, 3, 4, 5, 6] {
                for row in &words {
                    columns.extend(row[field].to_le_bytes());
                }
            }
            let mut encoded = Vec::new();
            for literal in columns.chunks(32) {
                encoded.push((literal.len() - 1) as u8);
                encoded.extend_from_slice(literal);
            }
            assert_eq!((columns.len(), encoded.len()), (112, 116));
            out.extend(116_u32.to_le_bytes());
            out.extend(112_u32.to_le_bytes());
            out.extend(encoded);
        }
        _ => panic!("unexpected fixture encoding"),
    }
    out
}
pub(super) fn packet(plain: bool, position: &[[f32; 3]]) -> Vec<u8> {
    let n = position.len() as u32;
    let mut out = Vec::new();
    for v in [1, 2, n, n, if plain { 0 } else { 4 }] {
        out.extend(v.to_le_bytes());
    }
    for p in position.iter().flatten() {
        out.extend(p.to_le_bytes());
    }
    if plain {
        for _ in 0..n * 3 {
            out.extend(0_f32.to_le_bytes());
        }
    } else {
        for x in NORMAL.into_iter().flatten() {
            out.extend(x.to_le_bytes());
        }
    }
    for _ in 0..n * 2 {
        out.extend(0_f32.to_le_bytes());
    }
    if !plain {
        for x in COLOR.into_iter().flatten() {
            out.extend(x.to_le_bytes());
        }
    }
    for i in 0..n {
        out.extend(i.to_le_bytes());
    }
    out
}
pub(super) fn analytic(mesh: &MeshData, plain: bool) {
    let num = if plain { 2 } else { 4 };
    assert_eq!(mesh.topology(), Topology::PointList);
    assert_eq!(mesh.indices(), &[0, 1, 2, 3][..num]);
    assert_eq!(mesh.vertices().len(), num);
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(
            v.position.to_array().map(f32::to_bits),
            POS[i].map(f32::to_bits)
        );
        assert_eq!(
            v.normal.to_array().map(f32::to_bits),
            (if plain { [0.; 3] } else { NORMAL[i] }).map(f32::to_bits)
        );
        assert_eq!(v.uv.map(f32::to_bits), [0_u32; 2]);
    }
    assert_eq!(mesh.colors(), (!plain).then_some(COLOR.as_slice()));
    assert!(mesh.uv1().is_none() && mesh.source_uv0().is_none() && mesh.tangents().is_none());
    assert!(mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty());
}
pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(96, 80).unwrap();
    e.set_camera_with_up(&[0., 0., 4.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 16.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(
        e.stage
            .meshes
            .get(e.geometries.get(id).unwrap().handle)
            .unwrap(),
    )
}
pub(super) fn literal(e: &mut TriaEngine) -> u32 {
    e.create_geometry(
        POS.into_iter().flatten().collect(),
        Some(vec![0, 1, 2, 3]),
        Some(NORMAL.into_iter().flatten().collect()),
        Some(vec![0.; 8]),
        None,
        Some(COLOR.into_iter().flatten().collect()),
        None,
        Some("points".into()),
    )
    .unwrap()
}
pub(super) fn direct(e: &mut TriaEngine, b: &[u8]) -> u32 {
    let h = e.stage.meshes.insert(parse_pcd(b).unwrap());
    e.geometries.insert(Geometry::imported(h))
}
pub(super) fn bind(e: &mut TriaEngine, id: u32) -> u32 {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node("ordinary PCD", None, Some(id), Some(m), &TRS, true)
        .unwrap()
}
pub(super) fn state(e: &TriaEngine) -> ([usize; 6], String, String) {
    (
        [
            e.geometries.len(),
            e.stage.meshes.len(),
            e.nodes.len(),
            e.materials.len(),
            e.textures.len(),
            e.splat_cloud.as_ref().map_or(0, |s| s.len()),
        ],
        e.export_scene_json().unwrap(),
        e.telemetry_json(),
    )
}
pub(super) fn frame(e: &mut TriaEngine) -> (Vec<u8>, Vec<f32>) {
    let rgba = e.render_cpu().unwrap();
    let depth = e.framebuffer.as_ref().unwrap().depth().to_vec();
    assert_eq!(rgba.len(), 96 * 80 * 4);
    assert_eq!(depth.len(), 96 * 80);
    let (pixels, rem) = rgba.as_chunks::<4>();
    assert!(rem.is_empty());
    assert!(pixels.iter().any(|p| p[..3].iter().any(|&x| x > 40)));
    assert!(depth.iter().any(|&z| z < 1.));
    (rgba, depth)
}
pub(super) fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |h, v| {
        (h ^ u64::from(*v)).wrapping_mul(0x100000001b3)
    })
}
pub(super) fn bad_files() -> Vec<(Vec<u8>, &'static str)> {
    let a = String::from_utf8(wire("ascii")).unwrap();
    let mut b = wire("binary");
    b.pop();
    let mut c = wire("binary_compressed");
    let at = c.len() - 124;
    let mut wrong_decode = c.clone();
    wrong_decode[at + 4..at + 8].copy_from_slice(&113_u32.to_le_bytes());
    let mut wrong_encode = c.clone();
    wrong_encode[at..at + 4].copy_from_slice(&117_u32.to_le_bytes());
    let mut back = c[..at].to_vec();
    back.extend(2_u32.to_le_bytes());
    back.extend(112_u32.to_le_bytes());
    back.extend([32, 0]);
    let prefix = c[..at + 7].to_vec();
    c[at..at + 4].copy_from_slice(&118_u32.to_le_bytes());
    c.extend([0, 0]);
    let huge = format!("{HEADER}ascii\n")
        .replace("WIDTH 4", "WIDTH 250001")
        .replace("POINTS 4", "POINTS 250001");
    let long = format!("#{}\n{a}", " ".repeat(16384));
    vec![
        (b"not pcd\n".to_vec(), "unsupported header"),
        (
            a.replace("HEIGHT 1", "HEIGHT 2").into_bytes(),
            "unorganized",
        ),
        (a.replace("WIDTH 4", "WIDTH 5").into_bytes(), "unorganized"),
        (
            a.replace("VIEWPOINT 0 0 0 1 0 0 0", "VIEWPOINT 1 0 0 1 0 0 0")
                .into_bytes(),
            "VIEWPOINT",
        ),
        (
            a.replace("normal_x", "intensity").into_bytes(),
            "unsupported FIELDS",
        ),
        (
            a.replace("normal_z ", "").into_bytes(),
            "complete normal triples",
        ),
        (a.replace("COUNT 1", "COUNT 2").into_bytes(), "COUNT 1"),
        (
            a.replace("16777215 -0.5 0.0 0.25 0.0 0.75 -1.0\n", "")
                .into_bytes(),
            "ASCII point count",
        ),
        (a.replacen("-1.0", "NaN", 1).into_bytes(), "nonfinite float"),
        (a.replace("16711680", "4278190080").into_bytes(), "low 24"),
        (b, "binary body size"),
        (wrong_decode, "decoded size mismatch"),
        (wrong_encode, "payload size mismatch"),
        (back, "available history"),
        (huge.into_bytes(), "250000"),
        (long.into_bytes(), "header exceeds"),
        (prefix, "prefix is truncated"),
        (c, "literal exceeds"),
    ]
}

#[test]
fn r82_pcd_native_prior_direct_parser_and_literal_points() {
    let mut e = owner();
    let base = state(&e);
    let mut hashes = Vec::new();
    for kind in ENCODINGS {
        let b = wire(kind);
        let mesh = parse_pcd(&b).unwrap();
        analytic(&mesh, false);
        let id = direct(&mut e, &b);
        assert_eq!(allocation(&e, id).as_ref(), &mesh);
        assert_eq!(
            e.geometry_attributes_snapshot(id, CAP as u32).unwrap(),
            packet(false, &POS)
        );
        e.remove_geometry(id).unwrap();
        hashes.push(fnv(&b));
    }
    let plain = direct(&mut e, PLAIN);
    analytic(&allocation(&e, plain), true);
    assert_eq!(
        e.geometry_attributes_snapshot(plain, CAP as u32).unwrap(),
        packet(true, &POS[..2])
    );
    e.remove_geometry(plain).unwrap();
    assert_eq!(state(&e), base);
    let p = direct(&mut e, &wire("binary_compressed"));
    let mut reference = owner();
    let q = literal(&mut reference);
    bind(&mut e, p);
    bind(&mut reference, q);
    let actual = frame(&mut e);
    assert_eq!(actual, frame(&mut reference));
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(glb, reference.export_scene_glb(false).unwrap());
    let mut other = owner();
    let ply = other.import_ply(PLY).unwrap();
    analytic(&allocation(&other, ply), true);
    println!(
        "R82_PCD_NATIVE case=legacy wire={:016x},{:016x},{:016x} packet={:016x} plain={:016x} rgba={:016x} depth={} glb={} glb_fnv={:016x} points=true ply=true",
        hashes[0],
        hashes[1],
        hashes[2],
        fnv(&packet(false, &POS)),
        fnv(&packet(true, &POS[..2])),
        fnv(&actual.0),
        actual.1.iter().filter(|&&z| z < 1.).count(),
        glb.len(),
        fnv(&glb)
    );
}
#[test]
fn r82_pcd_native_prior_schema_denials_and_exact_cap() {
    for (b, label) in bad_files() {
        let error = parse_pcd(&b).unwrap_err().to_string();
        assert!(
            error.contains("PCD") && error.contains(label),
            "{label}: {error}"
        );
    }
    let mut b = wire("ascii");
    b.resize(CAP, b' ');
    analytic(&parse_pcd(&b).unwrap(), false);
    b.push(b' ');
    assert!(
        parse_pcd(&b)
            .unwrap_err()
            .to_string()
            .contains("source file exceeds 8 MiB")
    );
    println!(
        "R82_PCD_NATIVE case=prior_denials malformed=18 bytes_exact=8388608 one_over=true all_exact=true"
    );
}
