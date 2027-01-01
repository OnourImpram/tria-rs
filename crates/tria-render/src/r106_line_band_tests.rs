use super::{Band, Corner, LineDepth, RawMask, clip_segment, split};
use std::cell::Cell;

const WIDTH: usize = 128;
const HEIGHT: usize = 512;
const WORKERS: [(usize, usize); 4] = [(1, 1), (2, 8), (8, 32), (17, 64)];
const BLACK: [f32; 4] = [0., 0., 0., 1.];
const WHITE: [f32; 4] = [1.; 4];
thread_local! {
    static CAPTURE: Cell<Option<(usize, usize)>> = const { Cell::new(None) };
}

pub(super) fn visit() {
    CAPTURE.with(|c| {
        if let Some((steps, probes)) = c.get() {
            c.set(Some((steps + 1, probes)));
        }
    });
}

#[allow(dead_code)]
pub(super) fn probe() {
    CAPTURE.with(|c| {
        if let Some((steps, probes)) = c.get() {
            c.set(Some((steps, probes + 1)));
        }
    });
}

fn corner(x: f32, y: f32, z: f32, color: [f32; 4]) -> Corner {
    Corner {
        clip: [x / 64. - 1., 1. - y / 256., z, 1.],
        color,
        ..Corner::default()
    }
}

fn paint(band: &mut Band<'_>) {
    let line = |x0, y0, x1, y1, z, color| (corner(x0, y0, z, color), corner(x1, y1, z, color));
    for y in [1., 9., 65., 509.] {
        let (a, b) = line(16., y, 80., y, 0.5, WHITE);
        band.raster_line(a, b, LineDepth::MeshOpaque, None);
    }
    for (a, b) in [
        line(32., 128., 96., 192., 0.25, WHITE),
        line(96., 320., 32., 256., 0.25, WHITE),
    ] {
        band.raster_line(a, b, LineDepth::MeshOpaque, None);
    }
    let (a, b) = line(10.25, 210., 10.75, 210., 0.25, [1., 0., 0., 0.5]);
    band.raster_line(a, b, LineDepth::MeshBlend, None);
    let (a, b) = line(16., 400., 80., 400., 0.5, [1., 1., 1., 0.5]);
    band.raster_line(
        a,
        b,
        LineDepth::MeshOpaque,
        Some(RawMask {
            factor: 1.,
            cutoff: 0.5,
        }),
    );
    let (a, b) = line(16., 420., 80., 420., 0.75, WHITE);
    band.raster_line(a, b, LineDepth::DebugOverlay, None);
    let (a, b) = line(16., 430., 80., 430., 0.25, WHITE);
    band.raster_line(a, b, LineDepth::DebugScene, None);
    let (a, b) = clip_segment(
        corner(16., 440., -0.5, WHITE),
        corner(80., 440., 0.5, WHITE),
    )
    .unwrap();
    band.raster_line(a, b, LineDepth::MeshOpaque, None);
}

fn initial() -> (Vec<[f32; 4]>, Vec<f32>) {
    let mut depth = vec![1.; WIDTH * HEIGHT];
    for y in [420, 430] {
        depth[y * WIDTH..(y + 1) * WIDTH].fill(0.25);
    }
    (vec![BLACK; WIDTH * HEIGHT], depth)
}

fn gold() -> (Vec<[f32; 4]>, Vec<f32>) {
    let (mut hdr, mut depth) = initial();
    for y in [1, 9, 65, 509, 400, 420, 430] {
        for x in 16..=80 {
            hdr[y * WIDTH + x] = WHITE;
            if y != 420 && y != 430 {
                depth[y * WIDTH + x] = 0.5;
            }
        }
    }
    for s in 0..=64 {
        for y in [128 + s, 256 + s] {
            let i = y * WIDTH + 32 + s;
            hdr[i] = WHITE;
            depth[i] = 0.25;
        }
    }
    hdr[210 * WIDTH + 10] = [0.5, 0., 0., 1.];
    for s in 0..=32 {
        let i = 440 * WIDTH + 48 + s;
        hdr[i] = WHITE;
        depth[i] = s as f32 / 64.;
    }
    (hdr, depth)
}

fn check(workers: usize, bands: usize) -> (usize, usize) {
    let (mut hdr, mut depth) = initial();
    CAPTURE.with(|c| assert_eq!(c.replace(Some((0, 0))), None));
    let mut strips = split(WIDTH, HEIGHT, workers, &mut depth, &mut hdr);
    assert_eq!(strips.len(), bands);
    for band in &mut strips {
        paint(band);
    }
    drop(strips);
    let work = CAPTURE.with(|c| c.replace(None).unwrap());
    let (g_hdr, g_depth) = gold();
    let hdr_bits: Vec<_> = hdr.iter().flatten().map(|x| x.to_bits()).collect();
    let gold_bits: Vec<_> = g_hdr.iter().flatten().map(|x| x.to_bits()).collect();
    assert_eq!(hdr_bits, gold_bits, "literal HDR for workers={workers}");
    assert!(
        depth
            .iter()
            .zip(&g_depth)
            .all(|(a, b)| a.to_bits() == b.to_bits()),
        "literal depth for workers={workers}"
    );
    if let Ok(dir) = std::env::var("R106_LINE_RAW") {
        for (name, bytes) in [
            (
                "hdr",
                hdr_bits
                    .iter()
                    .flat_map(|v| v.to_le_bytes())
                    .collect::<Vec<_>>(),
            ),
            (
                "depth",
                depth
                    .iter()
                    .flat_map(|v| v.to_le_bytes())
                    .collect::<Vec<_>>(),
            ),
        ] {
            std::fs::write(
                std::path::Path::new(&dir).join(format!("{workers}-{name}.bin")),
                bytes,
            )
            .unwrap();
        }
    }
    println!(
        "R106_LINE_WORK workers={workers} bands={bands} steps={} probes={}",
        work.0, work.1
    );
    work
}

#[test]
fn single_band_literal_controls() {
    assert_eq!(check(1, 1), (620, 0));
}

#[test]
fn multiband_matches_literal_and_reduces_actual_steps() {
    let mut rows = Vec::new();
    for (workers, bands) in WORKERS.into_iter().skip(1) {
        rows.push((workers, bands, check(workers, bands)));
    }
    for (workers, bands, (steps, probes)) in rows {
        assert_eq!(
            steps, 620,
            "R106_LINE_INTENDED_WORK_ONLY workers={workers} bands={bands} probes={probes}"
        );
    }
}

// Public dispatch proves that both raw LineList and DebugLineBatch still call
// the shared raster path with the expected depth policy.
#[test]
fn public_raw_and_debug_dispatch_controls() {
    use crate::{
        DebugLineBatch, DebugLineVertex, Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode,
    };
    use std::sync::Arc;
    use tria_geometry::{MeshData, Vertex};
    use tria_math::{Mat4, Vec3};
    use tria_scene::{Node, Scene};

    let position = |x: f32, y: f32| Vec3::new(x / 64. - 1., 1. - y / 256., 0.5);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = BLACK;
    frame.post_process.tone_map = ToneMapMode::Linear;
    let vertices = [position(16., 9.), position(80., 9.)].map(|position| Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.; 2],
    });
    let mesh = MeshData::from_lines(vertices.to_vec(), vec![0, 1]).unwrap();
    let node = Scene::new().add_root(Node::new("R106 raw line")).unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                unlit: true,
                base_color: WHITE,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    for (y, depth_test) in [(65., true), (509., false)] {
        frame.debug_lines.push(DebugLineBatch {
            vertices: [position(16., y), position(80., y)]
                .map(|p| DebugLineVertex {
                    position: p.to_array(),
                    color: WHITE,
                })
                .to_vec(),
            depth_test,
        });
    }
    let mut expected = vec![[0, 0, 0, 255]; WIDTH * HEIGHT];
    let mut depth = vec![1.0_f32; WIDTH * HEIGHT];
    for y in [9, 65, 509] {
        for x in 16..=80 {
            expected[y * WIDTH + x] = [255; 4];
            if y == 9 {
                depth[y * WIDTH + x] = 0.5;
            }
        }
    }
    for (workers, _) in WORKERS {
        let mut image = SoftwareFramebuffer::new(WIDTH as u32, HEIGHT as u32).unwrap();
        image.render_with_workers(&frame, workers).unwrap();
        assert_eq!(image.pixels(), expected);
        assert!(
            image
                .depth()
                .iter()
                .zip(&depth)
                .all(|(a, b)| a.to_bits() == b.to_bits())
        );
    }
}
