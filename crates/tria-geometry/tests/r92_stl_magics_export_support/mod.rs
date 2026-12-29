//! Independent authored Magics-style binary STL wire oracle, not product encoder.
use std::fmt::Write as _;
use tria_geometry::MeshData;
use tria_math::Color;

pub const CAP: usize = 8 * 1024 * 1024;
pub const FACES: [[[f32; 3]; 3]; 3] = [
    [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]],
    [[1., 0., 0.], [1., 1., 0.], [0., 1., 0.]],
    [[2., 0., 0.], [3., 0., 0.], [2., 1., 0.]],
];
pub const ATTRS: [u16; 3] = [0x001f, 0x8000, 0x7623];
pub const DEFAULT: [u8; 4] = [13, 97, 222, 173];

pub fn wire(faces: &[[[f32; 3]; 3]], attrs: &[u16], default: Option<[u8; 4]>) -> Vec<u8> {
    assert_eq!(faces.len(), attrs.len());
    let mut b = b"Tria.rs binary".to_vec();
    b.resize(80, 0);
    if let Some(rgba) = default {
        b[14..20].copy_from_slice(b"COLOR=");
        b[20..24].copy_from_slice(&rgba);
    }
    b.extend((faces.len() as u32).to_le_bytes());
    for (face, word) in faces.iter().zip(attrs) {
        b.extend([0_f32, 0., 1.].into_iter().flat_map(f32::to_le_bytes));
        for v in face {
            b.extend(v.iter().copied().flat_map(f32::to_le_bytes));
        }
        b.extend(word.to_le_bytes());
    }
    assert_eq!(b.len(), 84 + 50 * faces.len());
    b
}
pub fn color(word: u16, default: [u8; 4]) -> [f32; 4] {
    let [r, g, b] = if word & 0x8000 != 0 {
        [default[0], default[1], default[2]].map(|v| f32::from(v) / 255.)
    } else {
        [word & 31, (word >> 5) & 31, (word >> 10) & 31].map(|v| f32::from(v) / 31.)
    };
    let c = Color::from_srgb(r, g, b, f32::from(default[3]) / 255.);
    [c.r, c.g, c.b, c.a]
}
pub fn check_mesh(m: &MeshData, faces: &[[[f32; 3]; 3]], attrs: &[u16], default: [u8; 4]) {
    assert_eq!(m.triangle_count(), faces.len());
    let stream = m.colors().unwrap();
    for ((ix, face), &word) in m.indices().as_chunks::<3>().0.iter().zip(faces).zip(attrs) {
        let want = color(word, default);
        for (&i, pos) in ix.iter().zip(face) {
            let v = m.vertices()[i as usize];
            assert_eq!(
                v.position.to_array().map(f32::to_bits),
                pos.map(f32::to_bits)
            );
            assert_eq!(v.normal.to_array(), [0., 0., 1.]);
            assert_eq!(v.uv, [0.; 2]);
            assert_eq!(stream[i as usize].map(f32::to_bits), want.map(f32::to_bits));
        }
    }
}
pub fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |a, x| {
        (a ^ u64::from(*x)).wrapping_mul(0x100000001b3)
    })
}
pub fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        write!(s, "{x:02x}").unwrap();
    }
    s
}
