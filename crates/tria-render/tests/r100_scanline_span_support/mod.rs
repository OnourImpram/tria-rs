//! Frozen authored raster geometry and independent widened integer coverage oracle.
#![allow(dead_code)]
use super::render_api::{
    Draw, Frame, FrameError, Material, SoftwareFramebuffer, Texture, ToneMapMode,
};
use std::{ops::Range, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, Scene};

pub const CASES: [&str; 17] = [
    "diagonal",
    "anti-diagonal",
    "wide-sliver",
    "dense",
    "half-pixel",
    "shared-edge",
    "depth-tie",
    "clip-fan",
    "perspective",
    "small",
    "culled",
    "textured",
    "masked",
    "blended",
    "jitter",
    "wide-one-row",
    "tall-one-col",
];
pub const PRIMARY: [&str; 4] = ["diagonal", "anti-diagonal", "wide-sliver", "dense"];
pub const WORKERS: [usize; 4] = [0, 1, 4, 17];
const S: i128 = 1 << 16;
const SENTINEL: [u8; 4] = [37, 19, 71, 43];
const SENTINEL_DEPTH: u32 = 0x7fc0_2345;
type P = [i128; 2];

pub fn dimensions(case: &str) -> [u32; 2] {
    if PRIMARY.contains(&case) {
        [1024, 1024]
    } else if case == "wide-one-row" {
        [4096, 1]
    } else if case == "tall-one-col" {
        [1, 4096]
    } else if case == "small" {
        [64, 64]
    } else {
        [256, 256]
    }
}

fn primary_pixels(case: &str) -> [[i128; 2]; 3] {
    match case {
        "diagonal" => [[1, 1], [1023, 1022], [1022, 1023]],
        "anti-diagonal" => [[1023, 1], [1, 1022], [2, 1023]],
        "wide-sliver" => [[1, 1], [1023, 1019], [1019, 1023]],
        "dense" => [[1, 1], [1023, 1], [1, 1023]],
        _ => panic!("nonprimary chart"),
    }
}

pub fn expected_counts(case: &str) -> (u64, u64, u64, u64) {
    // (actual old candidate visits, desired candidate visits, covered before
    // depth, exact classified-row attempts). These are frozen integer-chart
    // predictions, not executed renderer measurements until old proof passes.
    match case {
        "diagonal" => (523_774, 1_021, 1_021, 1_022),
        "anti-diagonal" => (523_774, 1_022, 1_022, 1_022),
        "wide-sliver" => (525_300, 4_078, 4_078, 1_022),
        "dense" => (523_774, 523_774, 521_731, 0),
        _ => panic!("nonprimary chart"),
    }
}

fn camera(perspective: bool) -> Frame {
    let eye = Vec3::Z * 4.;
    let p = if perspective {
        Mat4::perspective_rh_zo(1., 1., 1., 8.).unwrap()
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 2., 6.).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::from_translation(-eye), p, eye);
    f.clear = [0., 0., 0., 1.];
    f.environment = None;
    f.csm = None;
    f.post_process.outline_width = 0.;
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

fn material(color: [f32; 4]) -> Material {
    Material {
        unlit: true,
        base_color: color,
        ..Default::default()
    }
}

fn add(
    f: &mut Frame,
    s: &mut Scene,
    size: [u32; 2],
    points: [[f32; 3]; 3],
    m: Material,
    reverse: bool,
    perspective: bool,
) {
    // Authored screen x/y are exact dyadics on power-of-two orthographic
    // viewport; depth is world z ordinarily, camera depth w for perspective.
    let [width, height] = size.map(|n| n as f32);
    let p = f.projection.elements;
    let mut vertices = Vec::new();
    for (k, [x, y, z]) in points.into_iter().enumerate() {
        let ndc = [2. * x / width - 1., 1. - 2. * y / height];
        let position = if perspective {
            Vec3::new(ndc[0] * z / p[0], ndc[1] * z / p[5], 4. - z)
        } else {
            Vec3::new(ndc[0], ndc[1], z)
        };
        vertices.push(Vertex {
            position,
            normal: Vec3::Z,
            uv: [[0., 0.], [1., 0.], [0.5, 1.]][k],
        });
    }
    // Authored front faces project with negative signed screen area. Pick
    // the index order explicitly from desired coordinates; the culled
    // control uses the opposite order.
    let [[ax, ay, _], [bx, by, _], [cx, cy, _]] = points;
    let positive = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0.;
    let mut idx = if positive {
        vec![0, 2, 1]
    } else {
        vec![0, 1, 2]
    };
    if reverse {
        idx.swap(1, 2);
    }
    let mesh = MeshData::from_vertices(vertices, idx)
        .unwrap()
        .with_colors(vec![
            [1., 0.25, 0.5, 1.],
            [0.25, 1., 0.75, 1.],
            [0.5, 0.75, 1., 1.],
        ])
        .unwrap();
    f.draws.push(
        Draw::new(
            s.add_root(Node::new("R100 authored triangle")).unwrap(),
            Arc::new(mesh),
            Arc::new(m),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
}

pub fn chart(case: &str) -> Frame {
    let perspective = case == "perspective";
    let mut f = camera(perspective);
    let mut s = Scene::new();
    let size = dimensions(case);
    let base = material([0.8, 0.7, 0.6, 1.]);
    if PRIMARY.contains(&case) {
        let points = primary_pixels(case).map(|[x, y]| [x as f32, y as f32, 0.]);
        add(&mut f, &mut s, size, points, base, false, false);
        return f;
    }
    let thin = [[2., 2., 0.], [254., 250., 0.], [250., 254., 0.]];
    match case {
        "half-pixel" => add(
            &mut f,
            &mut s,
            size,
            [[2.5, 2.5, 0.], [253.5, 251.5, 0.], [251.5, 253.5, 0.]],
            base,
            false,
            false,
        ),
        "shared-edge" => {
            add(
                &mut f,
                &mut s,
                size,
                thin,
                material([1., 0.4, 0.1, 1.]),
                false,
                false,
            );
            add(
                &mut f,
                &mut s,
                size,
                [[2., 2., 0.], [250., 254., 0.], [1., 6., 0.]],
                material([0.1, 0.4, 1., 1.]),
                false,
                false,
            );
        }
        "depth-tie" => {
            add(
                &mut f,
                &mut s,
                size,
                thin,
                material([1., 0.1, 0.1, 1.]),
                false,
                false,
            );
            add(
                &mut f,
                &mut s,
                size,
                thin,
                material([0.1, 1., 0.1, 1.]),
                false,
                false,
            );
            add(
                &mut f,
                &mut s,
                size,
                [[32., 32., 1.], [224., 220., 1.], [220., 224., 1.]],
                material([0.1, 0.1, 1., 1.]),
                false,
                false,
            );
        }
        "clip-fan" => add(
            &mut f,
            &mut s,
            size,
            [[-16., -18., 0.], [254., 250., 0.], [248., 258., 0.]],
            base,
            false,
            false,
        ),
        "perspective" => add(
            &mut f,
            &mut s,
            size,
            [[2., 2., 3.], [254., 250., 5.], [250., 254., 4.]],
            base,
            false,
            true,
        ),
        "small" => add(
            &mut f,
            &mut s,
            size,
            [[2., 2., 0.], [62., 58., 0.], [58., 62., 0.]],
            base,
            false,
            false,
        ),
        "culled" => add(&mut f, &mut s, size, thin, base, true, false),
        "wide-one-row" => add(
            &mut f,
            &mut s,
            size,
            [[1., 0., 0.], [4094., 0., 0.], [2048., 1., 0.]],
            base,
            false,
            false,
        ),
        "tall-one-col" => add(
            &mut f,
            &mut s,
            size,
            [[0., 1., 0.], [1., 2048., 0.], [0., 4094., 0.]],
            base,
            false,
            false,
        ),
        "textured" => {
            let mut m = base;
            m.texture = Some(Arc::new(
                Texture::new(
                    2,
                    2,
                    vec![
                        255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255,
                    ],
                )
                .unwrap(),
            ));
            add(&mut f, &mut s, size, thin, m, false, false);
        }
        "masked" => {
            let mut m = base;
            m.alpha_cutoff = Some(0.5);
            m.base_color[3] = 0.25;
            add(&mut f, &mut s, size, thin, m, false, false);
        }
        "blended" => {
            let mut m = base;
            m.blend = true;
            m.base_color[3] = 0.5;
            add(&mut f, &mut s, size, thin, m, false, false);
        }
        "jitter" => {
            add(&mut f, &mut s, size, thin, base, false, false);
            f.apply_subpixel_jitter([1. / 128., 0.]).unwrap();
        }
        _ => panic!("unknown chart"),
    }
    f
}

pub fn target(case: &str) -> SoftwareFramebuffer {
    let [w, h] = dimensions(case);
    SoftwareFramebuffer::new(w, h).unwrap()
}

pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert_eq!(a.depth().len(), b.depth().len());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}

pub fn check(case: &str, t: &SoftwareFramebuffer) {
    let [w, h] = dimensions(case);
    assert_eq!(t.pixels().len(), (w * h) as usize);
    assert_eq!(t.depth().len(), (w * h) as usize);
    assert!(
        t.depth()
            .iter()
            .all(|z| z.is_finite() && (0. ..=1.).contains(z))
    );
    if PRIMARY.contains(&case) {
        let (_, _, covered, _) = expected_counts(case);
        let accepted = t
            .depth()
            .iter()
            .filter(|&&d| d.to_bits() == 0.5_f32.to_bits())
            .count();
        assert_eq!(accepted as u64, covered, "{case}: exact depth witness");
        assert_eq!(t.depth().iter().filter(|&&d| d < 1.).count(), accepted);
    } else if matches!(case, "culled" | "masked") {
        assert!(t.depth().iter().all(|&z| z == 1.));
    } else if case != "blended" {
        assert!(t.depth().iter().any(|&z| z < 1.), "{case}: visible control");
    }
    if case == "blended" {
        assert!(t.depth().iter().all(|&z| z == 1.));
        assert!(t.pixels().iter().any(|&p| p != [0, 0, 0, 255]));
    }
}

pub fn record(label: &str, workers: usize, t: &SoftwareFramebuffer) {
    if !matches!(workers, 1 | 4) {
        return;
    }
    if let Some(dir) = std::env::var_os("TRIA_R100_SCANLINE_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let z: Vec<u8> = t.depth().iter().flat_map(|z| z.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{label}-w{workers}.depth")), z).unwrap();
        std::fs::write(dir.join(format!("{label}-w{workers}.rgba")), t.rgba8()).unwrap();
    }
}

pub fn bad_frame() -> Frame {
    let mut f = chart("small");
    f.eye.x = f32::NAN;
    assert_eq!(f.validate(), Err(FrameError::InvalidCamera));
    f
}

pub fn sentinel() -> SoftwareFramebuffer {
    let mut t = target("small");
    t.clear(SENTINEL, f32::from_bits(SENTINEL_DEPTH));
    t
}

pub fn check_sentinel(t: &SoftwareFramebuffer) {
    assert!(t.pixels().iter().all(|&p| p == SENTINEL));
    assert!(t.depth().iter().all(|z| z.to_bits() == SENTINEL_DEPTH));
}

fn edge(a: P, b: P, p: P) -> i128 {
    (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
}

fn inclusive(a: P, b: P) -> bool {
    a[1] > b[1] || (a[1] == b[1] && a[0] < b[0])
}

// Independent signed widened interval oracle. Production may use checked
// i64 bounds or another exact derivation. Inputs here intentionally include
// i64 extrema, so widening before negation/division is essential.
pub fn exact_interval(e: [i128; 3], d: [i128; 3], n: usize) -> Range<usize> {
    let mut lo = 0_i128;
    let mut hi = n as i128;
    for (v, step) in e.into_iter().zip(d) {
        match step.cmp(&0) {
            std::cmp::Ordering::Greater => {
                // ceil(-v/step), Euclidean quotient + nonzero residue.
                let numerator = -v;
                let q = numerator.div_euclid(step);
                lo = lo.max(q + i128::from(numerator.rem_euclid(step) != 0));
            }
            std::cmp::Ordering::Less => {
                hi = hi.min(v.div_euclid(-step) + 1);
            }
            std::cmp::Ordering::Equal if v < 0 => return 0..0,
            std::cmp::Ordering::Equal => {}
        }
    }
    if lo >= hi {
        return 0..0;
    }
    lo as usize..hi as usize
}

pub fn primary_oracle(case: &str) -> (u64, u64) {
    let mut p = primary_pixels(case).map(|v| v.map(|x| x * S));
    if edge(p[0], p[1], p[2]) < 0 {
        p.swap(1, 2);
    }
    let pairs = [(p[1], p[2]), (p[2], p[0]), (p[0], p[1])];
    let excluded = pairs.map(|(a, b)| i128::from(!inclusive(a, b)));
    let d = pairs.map(|(a, b)| (a[1] - b[1]) * S);
    let min_x = p.iter().map(|p| p[0]).min().unwrap() / S;
    let max_x = p.iter().map(|p| p[0]).max().unwrap() / S;
    let min_y = p.iter().map(|p| p[1]).min().unwrap() / S;
    let max_y = p.iter().map(|p| p[1]).max().unwrap() / S;
    let width = (max_x - min_x) as usize;
    let mut old = 0_u64;
    let mut covered = 0_u64;
    for y in min_y..max_y {
        let first = [min_x * S + S / 2, y * S + S / 2];
        let e = std::array::from_fn(|i| edge(pairs[i].0, pairs[i].1, first) - excluded[i]);
        let interval = exact_interval(e, d, width);
        let brute: Vec<_> = (0..width)
            .filter(|&k| (0..3).all(|i| e[i] + d[i] * k as i128 >= 0))
            .collect();
        assert_eq!(interval.clone().collect::<Vec<_>>(), brute);
        covered += interval.len() as u64;
        // Genuine existing loop scans every leading miss, every hit, then
        // the first trailing miss (if present). Empty row scans all columns.
        old += if interval.is_empty() {
            width
        } else {
            width.min(interval.end + 1)
        } as u64;
    }
    (old, covered)
}
