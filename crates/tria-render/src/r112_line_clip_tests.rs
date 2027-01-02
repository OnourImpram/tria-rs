//! R112 finite outside-first homogeneous line clipping. Native CPU only.
use super::{Corner, clip_segment};
use crate::{DebugLineBatch, Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, Scene};

const SIZE: usize = 32;
const FAR: f32 = 268_435_456.0; // Exact 2^28.
const RED: [f32; 4] = [1.0, 0.0, 0.0, 1.0];
const BLACK: [f32; 4] = [0.0, 0.0, 0.0, 1.0];
const WORKERS: [usize; 3] = [1, 4, 16];

fn corner(x: f32, w: f32) -> Corner {
    Corner {
        clip: [x, 0.0, 0.5 * w, w],
        world: Vec3::new(x, 0.0, 0.5 * w),
        normal: Vec3::Z,
        tangent: [1.0, 0.0, 0.0, 1.0],
        uv: [0.25, 0.75],
        secondary_uv: [0.5, 0.25],
        color: RED,
    }
}
fn cut(case: &str, a: Corner, b: Corner) -> (Corner, Corner) {
    let (a, b) = clip_segment(a, b).expect("partially visible finite segment");
    println!(
        "R112_CLIP case={case} ax={:08x} bx={:08x} aw={:08x} bw={:08x} az={:08x} bz={:08x} world_a={:08x} world_b={:08x}",
        a.clip[0].to_bits(),
        b.clip[0].to_bits(),
        a.clip[3].to_bits(),
        b.clip[3].to_bits(),
        a.clip[2].to_bits(),
        b.clip[2].to_bits(),
        a.world.x.to_bits(),
        b.world.x.to_bits()
    );
    assert_eq!(a.color, RED);
    assert_eq!(b.color, RED);
    assert_eq!(a.uv, [0.25, 0.75]);
    assert_eq!(b.uv, [0.25, 0.75]);
    assert_eq!(a.secondary_uv, [0.5, 0.25]);
    assert_eq!(b.secondary_uv, [0.5, 0.25]);
    (a, b)
}
#[test]
fn extreme_outside_first_clips_to_plane() {
    let mut correct = true;
    for (side, sign) in [("left", -1.0), ("right", 1.0)] {
        let (a, b) = cut(
            &format!("target-{side}"),
            corner(sign * FAR, 1.0),
            corner(0.0, 1.0),
        );
        correct &=
            a.clip == [sign, 0.0, 0.5, 1.0] && b.clip == [0.0, 0.0, 0.5, 1.0] && a.world.x == sign;
    }
    assert!(
        correct,
        "R112_LINE_CLIP_TARGET: finite outside-first segment lost its boundary"
    );
}
#[derive(Clone, Copy)]
enum Route {
    Raw,
    DebugScene,
    DebugOverlay,
}
impl Route {
    fn name(self) -> &'static str {
        match self {
            Self::Raw => "raw",
            Self::DebugScene => "debug-scene",
            Self::DebugOverlay => "debug-overlay",
        }
    }
}
const ROUTES: [Route; 3] = [Route::Raw, Route::DebugScene, Route::DebugOverlay];
fn frame(route: Route, a: f32, b: f32) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = BLACK;
    f.post_process.tone_map = ToneMapMode::Linear;
    let points = [a, b].map(|x| Vec3::new(x, 0.0, 0.5));
    match route {
        Route::Raw => {
            let vertices = points.map(|position| Vertex {
                position,
                normal: Vec3::Z,
                uv: [0.0; 2],
            });
            let mesh = MeshData::from_lines(vertices.to_vec(), vec![0, 1]).unwrap();
            let node = Scene::new()
                .add_root(Node::new("R112 finite line"))
                .unwrap();
            f.draws.push(
                Draw::new(
                    node,
                    Arc::new(mesh),
                    Arc::new(Material {
                        base_color: RED,
                        unlit: true,
                        ..Default::default()
                    }),
                    Mat4::IDENTITY,
                )
                .unwrap(),
            );
        }
        Route::DebugScene | Route::DebugOverlay => {
            let mut batch = DebugLineBatch {
                depth_test: matches!(route, Route::DebugScene),
                ..Default::default()
            };
            batch.push_line(points[0], points[1], RED);
            f.debug_lines.push(batch);
        }
    }
    f.validate().unwrap();
    f
}
fn raw(case: &str, workers: usize, img: &SoftwareFramebuffer) {
    if let Some(root) = std::env::var_os("TRIA_R112_LINE_CLIP_RAW") {
        let root = std::path::PathBuf::from(root);
        std::fs::create_dir_all(&root).unwrap();
        let depth: Vec<_> = img.depth().iter().flat_map(|d| d.to_le_bytes()).collect();
        for (suffix, data) in [("rgba", img.rgba8()), ("depth", depth.as_slice())] {
            let path = root.join(format!("{case}-w{workers}.{suffix}"));
            assert!(!path.exists());
            std::fs::write(path, data).unwrap();
        }
    }
}
fn expected(side: &str, route: Route) -> (Vec<u8>, Vec<u32>) {
    // Identity clip: x=-1 -> column 0, x=0 -> 16, x=+1 -> exclusive 32.
    // Exactly 16 DDA steps, top-left y=16. Debug does not write mesh depth.
    let cols = if side == "left" { 0..17 } else { 16..32 };
    let mut rgba = vec![0; SIZE * SIZE * 4];
    for pixel in rgba.as_chunks_mut::<4>().0 {
        pixel[3] = 255;
    }
    let mut depth = vec![1.0_f32.to_bits(); SIZE * SIZE];
    for x in cols {
        let i = 16 * SIZE + x;
        rgba[4 * i] = 255;
        if matches!(route, Route::Raw) {
            depth[i] = 0.5_f32.to_bits();
        }
    }
    (rgba, depth)
}
fn render(case: &str, side: &str, route: Route, a: f32, b: f32) -> bool {
    let frame = frame(route, a, b);
    let (rgba, depth) = expected(side, route);
    let mut correct = true;
    for workers in WORKERS {
        let mut img = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
        img.render_with_workers(&frame, workers).unwrap();
        raw(case, workers, &img);
        let red = img
            .pixels()
            .iter()
            .filter(|&&p| p == [255, 0, 0, 255])
            .count();
        let written = img
            .depth()
            .iter()
            .filter(|&&d| d.to_bits() == 0.5_f32.to_bits())
            .count();
        println!("R112_RASTER case={case} workers={workers} red={red} written={written}");
        correct &= img.rgba8() == rgba.as_slice()
            && img
                .depth()
                .iter()
                .map(|d| d.to_bits())
                .eq(depth.iter().copied());
    }
    correct
}
#[test]
fn extreme_outside_first_raster_preserves_visible_segment() {
    let mut correct = true;
    for (side, sign) in [("left", -1.0), ("right", 1.0)] {
        for route in ROUTES {
            correct &= render(
                &format!("target-{side}-{}", route.name()),
                side,
                route,
                sign * FAR,
                0.0,
            );
        }
    }
    assert!(
        correct,
        "R112_LINE_RASTER_TARGET: visible finite line coverage lost"
    );
}
#[test]
fn healthy_clipping_and_direction_controls() {
    for (side, sign) in [("left", -1.0), ("right", 1.0)] {
        let (a, b) = cut(
            &format!("reverse-{side}"),
            corner(0.0, 1.0),
            corner(sign * FAR, 1.0),
        );
        assert_eq!(
            (a.clip, b.clip),
            ([0.0, 0.0, 0.5, 1.0], [sign, 0.0, 0.5, 1.0])
        );
        let (a, b) = cut(
            &format!("ordinary-{side}"),
            corner(sign * 2.0, 1.0),
            corner(0.0, 1.0),
        );
        assert_eq!(
            (a.clip, b.clip),
            ([sign, 0.0, 0.5, 1.0], [0.0, 0.0, 0.5, 1.0])
        );
        for route in ROUTES {
            for (label, a, b) in [("reverse", 0.0, sign * FAR), ("ordinary", sign * 2.0, 0.0)] {
                assert!(render(
                    &format!("{label}-{side}-{}", route.name()),
                    side,
                    route,
                    a,
                    b
                ));
            }
        }
        assert!(clip_segment(corner(sign * FAR, 1.0), corner(sign * 2.0, 1.0)).is_none());
    }
    let (a, b) = cut("unequal-w", corner(-3.0, 1.0), corner(0.0, 2.0));
    assert_eq!(
        (a.clip, b.clip),
        ([-1.5, 0.0, 0.75, 1.5], [0.0, 0.0, 1.0, 2.0])
    );
    println!("R112_CLIP_HEALTHY fully_outside=2 unequal_w=1");
}
