//! Original tiny SPZ v3 wire. Prior parser/PLY/packed/projection controls.
//! No provider model, no renderer comparison across engines.
use super::*;

pub(super) const POS: [[f32; 3]; 2] = [[-0.5, -0.25, 0.], [0.5, 0.25, 0.125]];
pub(super) const SCALE_BYTES: [[u8; 3]; 2] = [[128, 144, 136], [136, 128, 144]];
pub(super) const COLOR_BYTES: [[u8; 3]; 2] = [[255, 128, 0], [0, 255, 128]];
pub(super) fn sh(point: usize, basis: usize, rgb: usize) -> u8 {
    match (point, basis, rgb) {
        (0, 1, 0) => 160,
        (0, 5, 2) => 96,
        (0, 11, 1) => 144,
        (1, 0, 2) => 64,
        (1, 1, 0) => 192,
        (1, 8, 1) => 176,
        _ => 128,
    }
}
pub(super) fn wire(degree: u8, aa: bool) -> Vec<u8> {
    let mut b = b"NGSP".to_vec();
    b.extend(3_u32.to_le_bytes());
    b.extend(2_u32.to_le_bytes());
    b.extend([degree, 12, u8::from(aa), 0]);
    for p in POS {
        for v in p {
            let q = (v * 4096.) as i32;
            b.extend(&q.to_le_bytes()[..3]);
        }
    }
    b.extend([255, 255]);
    b.extend(COLOR_BYTES.into_iter().flatten());
    b.extend(SCALE_BYTES.into_iter().flatten());
    b.extend(0xc000_0000_u32.to_le_bytes());
    b.extend(0xc000_0000_u32.to_le_bytes());
    let n = (usize::from(degree) + 1).pow(2) - 1;
    for i in 0..2 {
        for basis in 0..n {
            for rgb in 0..3 {
                b.push(sh(i, basis, rgb));
            }
        }
    }
    b
}
pub(super) fn gzip(payload: &[u8]) -> Vec<u8> {
    let count = u16::try_from(payload.len()).unwrap();
    let mut crc = 0xffff_ffff_u32;
    for &byte in payload {
        crc ^= u32::from(byte);
        for _ in 0..8 {
            crc = (crc >> 1) ^ if crc & 1 != 0 { 0xedb8_8320 } else { 0 };
        }
    }
    let mut b = vec![31, 139, 8, 0, 0, 0, 0, 0, 0, 255, 1];
    b.extend(count.to_le_bytes());
    b.extend((!count).to_le_bytes());
    b.extend(payload);
    b.extend((!crc).to_le_bytes());
    b.extend(u32::from(count).to_le_bytes());
    b
}
pub(super) fn ply(degree: u8) -> Vec<u8> {
    let mut b = b"ply\nformat binary_little_endian 1.0\nelement vertex 2\n".to_vec();
    for k in ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2"] {
        b.extend(format!("property float {k}\n").bytes());
    }
    let n = (usize::from(degree) + 1).pow(2) - 1;
    for k in 0..n * 3 {
        b.extend(format!("property float f_rest_{k}\n").bytes());
    }
    for k in [
        "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3",
    ] {
        b.extend(format!("property float {k}\n").bytes());
    }
    b.extend(b"end_header\n");
    // Float32 values independently authored from quantized color and scale law.
    let dc = [
        [3.333_333_3, 0.013_071_895, -3.333_333_3],
        [-3.333_333_3, 3.333_333_3, 0.013_071_895],
    ];
    let logs = [[-2., -1., -1.5], [-1.5, -2., -1.]];
    for i in 0..2 {
        let mut row = POS[i].to_vec();
        row.extend(dc[i]);
        for rgb in 0..3 {
            for basis in 0..n {
                row.push((f32::from(sh(i, basis, rgb)) - 128.) / 128.);
            }
        }
        row.push(f32::INFINITY);
        row.extend(logs[i]);
        row.extend([1., 0., 0., 0.]);
        for v in row {
            b.extend(v.to_le_bytes());
        }
    }
    b
}
pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(96, 80).unwrap();
    e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 20.).unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
pub(super) fn view(e: &mut TriaEngine, z: f32) {
    e.set_camera(0., 0., z, 0., 0., 0., 0.9, 0.1, 20.).unwrap();
}
pub(super) fn close(a: f32, b: f32) {
    assert!((a - b).abs() <= 2e-6 * b.abs().max(1.), "{a} != {b}");
}
pub(super) fn check_numeric(c: &SplatCloud, degree: u8) {
    assert_eq!(c.len(), 2);
    assert_eq!(c.sh_degree(), degree);
    for (i, s) in c.splats().iter().enumerate() {
        assert_eq!(s.position.to_array(), POS[i]);
        assert_eq!(s.rotation, Quat::IDENTITY);
        assert_eq!(s.opacity, 1.);
        for (j, scale) in s.scale.to_array().into_iter().enumerate() {
            close(scale, (f32::from(SCALE_BYTES[i][j]) / 16. - 10.).exp());
            let v = 0.5 + 0.282_094_8 * ((f32::from(COLOR_BYTES[i][j]) / 255. - 0.5) / 0.15);
            close(s.color[j], if degree == 0 { v.max(0.) } else { v });
        }
    }
    if degree > 0 {
        let n = (usize::from(degree) + 1).pow(2) - 1;
        let rest = c.sh_rest().unwrap();
        assert_eq!(rest.len(), 2);
        for (i, coeffs) in rest.iter().enumerate() {
            for (basis, values) in coeffs.iter().enumerate() {
                for (rgb, actual) in values.iter().enumerate() {
                    let v = if basis < n {
                        (f32::from(sh(i, basis, rgb)) - 128.) / 128.
                    } else {
                        0.
                    };
                    assert_eq!(*actual, v);
                }
            }
        }
    } else {
        assert!(c.sh_rest().is_none());
    }
}
pub(super) fn hash(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf2_9ce4_8422_2325_u64, |h, b| {
        (h ^ u64::from(*b)).wrapping_mul(0x100_0000_01b3)
    })
}
#[test]
fn r76_spz_native_prior_parser_and_ply_packed_controls() {
    let mut e = engine();
    let blank = e.render_cpu().unwrap();
    let mut controls = Vec::new();
    for degree in 0..=3 {
        for aa in [false, true] {
            let data = gzip(&wire(degree, aa));
            let parsed = SplatCloud::parse_spz_v3(&data, 2).unwrap();
            assert_eq!(parsed.version(), 3);
            assert_eq!(parsed.antialiased(), aa);
            check_numeric(parsed.cloud(), degree);
        }
        assert_eq!(e.load_splats_ply(&ply(degree), 2).unwrap(), 2);
        assert_eq!(e.splat_sh_degree(), degree);
        assert!(e.stage.splat_batches.is_empty());
        assert_eq!(e.render_cpu().unwrap(), blank);
        for z in [4., -4.] {
            view(&mut e, z);
            assert_eq!(e.project_splats_batch().unwrap(), 2);
            let image = e.render_cpu().unwrap();
            assert_ne!(image, blank);
            controls.push(hash(&image));
            let state = e.telemetry_json();
            assert!(e.load_splats_ply(b"not PLY", 2).is_err());
            assert_eq!(e.telemetry_json(), state);
            assert_eq!(e.render_cpu().unwrap(), image);
        }
    }
    e.load_splats_packed(&[
        0., 0., 0., 0.125, 0.125, 0.125, 0., 0., 0., 1., 1., 0., 0., 1.,
    ])
    .unwrap();
    assert_eq!(e.splat_sh_degree(), 0);
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    assert_ne!(e.render_cpu().unwrap(), blank);
    assert_eq!(controls.len(), 8);
    println!(
        "R76_SPZ_NATIVE control=prior degrees=4 antialias_flags=2 views=2 ply_atomic=true packed=true hashes={controls:016x?}"
    );
}
