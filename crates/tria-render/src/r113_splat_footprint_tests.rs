//! Native CPU raw Gaussian footprint admission and literal framebuffer witness.
use super::project_splats;
use crate::{Frame, SoftwareFramebuffer, SplatBatch, SplatRecord, ToneMapMode};
use tria_math::{Mat4, Vec3};

const SIDE: u32 = 32;
const CONIC: f32 = f32::from_bits(0x3c7ece3c);
const RADIUS: f32 = f32::from_bits(0x41c07311);
const EDGES: [(&str, f32, f32, usize, usize); 4] = [
    ("left", -1.5, 0.0, 0, 15),
    ("right", 1.5, 0.0, 31, 15),
    ("top", 0.0, 1.5, 15, 0),
    ("bottom", 0.0, -1.5, 15, 31),
];

fn raw(x: f32, y: f32, z: f32, scale: f32, opacity: f32) -> SplatRecord {
    SplatRecord {
        position: [x, y, z],
        opacity,
        scale_or_conic: [scale; 3],
        radius_px: 1.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [1.0, 0.0, 0.0, opacity],
    }
}

fn frame(records: Vec<SplatRecord>, projected: bool) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.splat_batches.push(SplatBatch {
        splats: records.into(),
        projected,
        model: Mat4::IDENTITY,
    });
    f.validate().unwrap();
    f
}

fn render(f: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut img = SoftwareFramebuffer::new(SIDE, SIDE).unwrap();
    img.render_with_workers(f, workers).unwrap();
    assert!(img.depth().iter().all(|d| *d == 1.0));
    img
}

fn save(case: &str, workers: usize, kind: &str, img: &SoftwareFramebuffer) {
    if let Some(path) = std::env::var_os("TRIA_R113_SPLAT_RAW") {
        let path = std::path::PathBuf::from(path);
        std::fs::create_dir_all(&path).unwrap();
        let depth: Vec<_> = img.depth().iter().flat_map(|d| d.to_le_bytes()).collect();
        for (suffix, bytes) in [("rgba", img.rgba8()), ("depth", depth.as_slice())] {
            let file = path.join(format!("{case}-{kind}-w{workers}.{suffix}"));
            assert!(!file.exists());
            std::fs::write(file, bytes).unwrap();
        }
    }
}

#[test]
fn r113_cpu_offscreen_splat_footprints_render() {
    // Independent projected oracle: sigma=16*0.5=8 px, variance=64.3;
    // inverse covariance 1/64.3, radius 3*sqrt(64.3), both literal f32 words.
    let mut correct = true;
    for (case, x, y, px, py) in EDGES {
        let r = raw(x, y, 0.5, 0.5, 0.5);
        let mut p = r;
        p.scale_or_conic = [CONIC, 0.0, CONIC];
        p.radius_px = RADIUS;
        let source = frame(vec![r], false);
        let reference = frame(vec![p], true);
        let rows = project_splats(&source, SIDE as usize, SIDE as usize);
        let row_ok = rows.len() == 1
            && rows[0].ndc_x == x
            && rows[0].ndc_y == y
            && rows[0].ndc_z == 0.5
            && rows[0].conic == [CONIC, 0.0, CONIC]
            && rows[0].radius_px == RADIUS;
        for workers in [1, 4, 16] {
            let a = render(&source, workers);
            let b = render(&reference, workers);
            let ar = a.pixels()[py * SIDE as usize + px][0];
            let br = b.pixels()[py * SIDE as usize + px][0];
            assert!(br > 0);
            let equal = a.rgba8() == b.rgba8();
            save(case, workers, "raw", &a);
            save(case, workers, "projected", &b);
            println!(
                "R113_CPU case={case} workers={workers} rows={} raw_edge={ar} projected_edge={br} equal={equal}",
                rows.len()
            );
            correct &= row_ok && equal;
        }
    }
    assert!(
        correct,
        "R113_CPU_SPLAT_TARGET: intersecting raw footprints culled"
    );
}

#[test]
fn r113_cpu_splat_healthy_controls() {
    // Exact legacy guard-band retention, even if tiny footprint is disjoint.
    let mut b = raw(0.0, 0.0, 0.75, 0.01, 0.5);
    b.color = [0.0, 0.0, 1.0, 0.5];
    let records = vec![
        raw(0.0, 0.0, 0.5, 0.01, 0.5),
        raw(1.25, 0.0, 0.5, 0.01, 0.5),
        b,
        raw(1.5, 0.0, 0.5, 0.01, 0.5),
        raw(4.0, 0.0, 0.5, 10.0, 0.5),
        raw(0.0, 0.0, 0.5, 0.5, 0.003),
        raw(0.0, 0.0, -0.5, 0.5, 0.5),
        raw(0.0, 0.0, 1.5, 0.5, 0.5),
    ];
    let rows = project_splats(&frame(records, false), SIDE as usize, SIDE as usize);
    assert_eq!(rows.len(), 3);
    assert_eq!(
        rows.iter()
            .map(|r| (r.ndc_x, r.sort_depth, r.rgba))
            .collect::<Vec<_>>(),
        vec![
            (0.0, 0.75, [0.0, 0.0, 1.0, 0.5]),
            (0.0, 0.5, [1.0, 0.0, 0.0, 0.5]),
            (1.25, 0.5, [1.0, 0.0, 0.0, 0.5])
        ]
    );
    println!("R113_CPU_HEALTHY rows=3 far_first=true tie_stable=true");
}
