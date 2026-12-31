//! R103 isolated native actual Gaussian-splat queue and draw witness.
use super::*;
use crate::{
    RenderedImage,
    cache::{R103SplatUpload, r103_start_splat_uploads, r103_take_splat_uploads},
};
use std::{
    cell::{Cell, RefCell},
    ops::Range,
    path::PathBuf,
};
use tria_math::{Mat4, Vec3};
use tria_render::{SplatBatch, SplatRecord, ToneMapMode};

const W: u32 = 64;
const H: u32 = 64;
const ROW: usize = 48;
const N: usize = (2 * 1024 * 1024) / ROW;
const CAP: u64 = 2 * 1024 * 1024;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const ABORT: &str = "R103 test-only abort after actual splat upload";

#[derive(Clone, Copy, Eq, PartialEq, Debug)]
enum Fault {
    None,
    Clear,
    Portable,
    Typed,
    Backend,
}

#[derive(Clone, Copy, Debug)]
struct Phase {
    name: &'static str,
    rows: usize,
    cap: u64,
    off: usize,
    bytes: usize,
    fault: Fault,
}
const PHASES: [Phase; 23] = [
    Phase {
        name: "cold",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: N * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "warm",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "camera-only",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "active-edit",
        rows: N,
        cap: CAP,
        off: 17 * ROW,
        bytes: ROW,
        fault: Fault::None,
    },
    Phase {
        name: "equal-depth-reorder",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 2 * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "shrink",
        rows: N / 2,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "regrow",
        rows: N,
        cap: CAP,
        off: N / 2 * ROW,
        bytes: (N - N / 2) * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "warm-grown",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "empty",
        rows: 0,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "restore",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: N * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "portable-warm",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::Portable,
    },
    Phase {
        name: "typed-abort",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: ROW,
        fault: Fault::Typed,
    },
    Phase {
        name: "typed-recovery",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: N * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "typed-warm",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "backend-abort",
        rows: N,
        cap: CAP,
        off: ROW,
        bytes: ROW,
        fault: Fault::Backend,
    },
    Phase {
        name: "backend-recovery",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: N * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "backend-warm",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "clear-cache",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: N * ROW,
        fault: Fault::Clear,
    },
    Phase {
        name: "clear-warm",
        rows: N,
        cap: CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
    Phase {
        name: "over-cap",
        rows: N + 1,
        cap: 2 * CAP,
        off: 0,
        bytes: (N + 1) * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "over-cap-repeat",
        rows: N + 1,
        cap: 2 * CAP,
        off: 0,
        bytes: (N + 1) * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "below-cap",
        rows: N,
        cap: 2 * CAP,
        off: 0,
        bytes: N * ROW,
        fault: Fault::None,
    },
    Phase {
        name: "final-warm",
        rows: N,
        cap: 2 * CAP,
        off: 0,
        bytes: 0,
        fault: Fault::None,
    },
];

#[derive(Debug, PartialEq, Eq)]
struct Draw {
    indices: Range<u32>,
    instances: Range<u32>,
}
thread_local! {
    static DRAWS: RefCell<Option<Vec<Draw>>> = const { RefCell::new(None) };
    static AFTER_UPLOAD_FAULT: Cell<Fault> = const { Cell::new(Fault::None) };
}
pub(super) fn record_draw(indices: Range<u32>, instances: Range<u32>) {
    DRAWS.with(|slot| {
        if let Some(d) = slot.borrow_mut().as_mut() {
            d.push(Draw { indices, instances });
        }
    });
}
pub(super) fn after_cache_update(renderer: &mut Renderer) -> Result<(), GpuError> {
    match AFTER_UPLOAD_FAULT.with(|f| f.replace(Fault::None)) {
        Fault::None => Ok(()),
        Fault::Typed => Err(GpuError::InvalidFrame(ABORT)),
        Fault::Backend => {
            let _invalid = renderer
                .device()
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("R103 real backend error after splat write"),
                    source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
                });
            let _ = renderer.device().poll(wgpu::Maintain::Wait);
            renderer.check_frame_errors().map(|_| ())
        }
        _ => panic!("only post-write faults may be armed"),
    }
}
fn projected(i: usize) -> SplatRecord {
    let (x, y, rgb) = match i {
        0 => (-0.5, 0.0, [1.0, 0.0, 0.0]),
        1 => (-0.5, 0.0, [0.0, 0.0, 1.0]),
        17 => (0.5, 0.5, [0.0, 1.0, 0.0]),
        i => (
            8.0 + (i % 32) as f32 / 32.0,
            0.0,
            [(i % 64) as f32 / 64.0, ((i / 64) % 64) as f32 / 64.0, 0.25],
        ),
    };
    SplatRecord {
        position: [x, y, 0.5],
        opacity: 0.75,
        scale_or_conic: [0.25, 0.0, 0.25],
        radius_px: 8.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [rgb[0], rgb[1], rgb[2], 0.75],
    }
}
fn frame(records: &[SplatRecord], camera: f32, projected: bool) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut f = Frame::new_with_camera(
        Mat4::from_translation(Vec3::new(camera, 0.0, 0.0)),
        projection,
        Vec3::new(-camera, 0.0, 0.0),
    );
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.csm = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    if !records.is_empty() {
        f.splat_batches.push(SplatBatch {
            splats: records.to_vec().into(),
            projected,
            model: Mat4::IDENTITY,
        });
    }
    f
}
// Independent literal ABI, all projected rows have exactly the same depth;
// stable equal-depth order must remain authored order, not sorted by color.
fn projected_table(rows: &[SplatRecord]) -> Vec<u8> {
    let mut out = Vec::with_capacity(rows.len() * ROW);
    for s in rows {
        for f in [
            s.position[0],
            s.position[1],
            0.5,
            8.0,
            0.25,
            0.0,
            0.25,
            0.75,
            s.color[0],
            s.color[1],
            s.color[2],
            1.0,
        ] {
            out.extend_from_slice(&f.to_le_bytes());
        }
    }
    out
}
fn raw(mode: &str, phase: &str, role: &str, kind: &str, b: &[u8]) {
    let d = PathBuf::from(
        std::env::var_os("TRIA_R103_SPLAT_EVIDENCE").expect("exact evidence destination"),
    );
    std::fs::create_dir_all(&d).unwrap();
    let p = d.join(format!("{mode}-{phase}-{role}.{kind}"));
    assert!(!p.exists(), "never overwrite evidence");
    std::fs::write(p, b).unwrap();
}
fn renderer(mode: &str, samples: u32, tier1: bool, role: &str) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: tier1,
    }))
    .unwrap();
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), samples);
    let info = r.adapter_info();
    assert_eq!(
        (info.backend, info.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(info.name.to_lowercase().contains("llvmpipe"));
    assert!(r.device().limits().max_buffer_size >= 2 * CAP);
    println!(
        "R103_SPLAT_ADAPTER mode={mode} role={role} tier={:?} samples={samples} {info:?}",
        r.tier()
    );
    r
}
type Observed = (
    Result<RenderedImage, GpuError>,
    Vec<R103SplatUpload>,
    Vec<Draw>,
);
fn observe(r: &mut Renderer, f: &Frame) -> Observed {
    r103_start_splat_uploads();
    DRAWS.with(|s| assert!(s.replace(Some(Vec::new())).is_none()));
    let im = r.render_to_rgba(f, W, H);
    let writes = r103_take_splat_uploads();
    let draws = DRAWS.with(|s| s.take().unwrap());
    (im, writes, draws)
}
fn pixels(b: &[u8], x: usize, y: usize) -> [u8; 4] {
    let i = (y * W as usize + x) * 4;
    b[i..i + 4].try_into().unwrap()
}
fn picture(p: Phase, b: &[u8], prev: Option<&[u8]>) {
    assert_eq!(b.len(), (W * H * 4) as usize);
    assert_eq!(pixels(b, 2, 2), BLACK);
    let rgba = b.as_chunks::<4>().0;
    if p.rows == 0 {
        assert!(rgba.iter().all(|x| *x == BLACK));
    } else {
        assert!(
            rgba.iter().filter(|x| **x != BLACK).count() > 60,
            "actual nontrivial splats"
        );
        let left = pixels(b, 16, 32);
        if p.name == "cold" {
            assert!(left[0] > 0 && left[2] > 0, "overlapping authored colors");
            assert!(
                left[2] > left[0],
                "actual equal-depth authored order blue last"
            );
            assert!(pixels(b, 48, 16)[1] > 0, "actual green positional witness");
        }
        if p.name == "equal-depth-reorder" {
            let before = pixels(prev.unwrap(), 16, 32);
            assert!(
                before[2] > before[0] && left[0] > left[2],
                "equal-depth reorder visible"
            );
        }
        if p.name == "camera-only" {
            assert_eq!(
                b,
                prev.unwrap(),
                "projected rows disregard view camera change"
            );
        }
        if p.name == "active-edit" {
            let before = prev.unwrap();
            assert!(pixels(before, 48, 16)[1] > pixels(b, 48, 16)[1]);
            assert!(pixels(b, 40, 16)[1] > pixels(before, 40, 16)[1]);
        }
    }
}
fn draw_expected(n: usize) -> Vec<Draw> {
    if n == 0 {
        vec![]
    } else {
        vec![Draw {
            indices: 0..6,
            instances: 0..n as u32,
        }]
    }
}
fn queue_bytes(calls: &[R103SplatUpload], cap: u64, table: &[u8], off: usize, n: usize) -> bool {
    let same = if n == 0 {
        calls.is_empty()
    } else {
        calls.len() == 1 && calls[0].offset == off as u64 && calls[0].bytes.len() == n
    };
    for c in calls {
        let o = c.offset as usize;
        assert_eq!(c.capacity, cap);
        assert_eq!(o % ROW, 0);
        assert_eq!(c.bytes.len() % ROW, 0);
        assert_eq!(
            &c.bytes[..],
            &table[o..o + c.bytes.len()],
            "actual exact selected rows"
        );
    }
    same
}
fn dump(
    mode: &str,
    phase: &str,
    role: &str,
    calls: &[R103SplatUpload],
    cap: u64,
    draws: &[Draw],
    im: Option<&RenderedImage>,
) {
    let (offset, b) = calls
        .first()
        .map_or((0, &[][..]), |c| (c.offset, c.bytes.as_slice()));
    assert!(calls.len() <= 1);
    raw(mode, phase, role, "upload", b);
    if let Some(i) = im {
        raw(mode, phase, role, "rgba", &i.rgba);
    }
    println!(
        "R103_SPLAT_ROW mode={mode} phase={phase} role={role} calls={} offset={offset} bytes={} capacity={cap} image={} draws={}",
        calls.len(),
        b.len(),
        im.is_some(),
        draws.len()
    );
    for d in draws {
        println!(
            "R103_SPLAT_DRAW mode={mode} phase={phase} role={role} indices={}..{} instances={}..{}",
            d.indices.start, d.indices.end, d.instances.start, d.instances.end
        );
    }
}
fn raw_records() -> [SplatRecord; 2] {
    let mut a = projected(0);
    a.position = [-0.5, 0.0, -2.0];
    a.scale_or_conic = [0.0625; 3];
    let mut b = projected(17);
    b.position = [0.5, 0.5, -2.0];
    b.scale_or_conic = [0.0625; 3];
    [a, b]
}
fn raw_controls(
    mode: &str,
    candidate: &mut Renderer,
    reference: &mut Renderer,
    old: bool,
) -> usize {
    let mut prev_image = None;
    let mut prev_bytes = None;
    let mut unresolved = 0;
    for (phase, camera, n) in [
        ("raw-cold", 0.0, 2 * ROW),
        ("raw-warm", 0.0, 0),
        ("raw-camera", 0.125, 2 * ROW),
    ] {
        let f = frame(&raw_records(), camera, false);
        let (im, c, d) = observe(candidate, &f);
        let im = im.unwrap();
        candidate.check_errors().unwrap();
        reference.clear_cache();
        let (ri, rc, rd) = observe(reference, &f);
        let ri = ri.unwrap();
        reference.check_errors().unwrap();
        assert_eq!(d, draw_expected(2));
        assert_eq!(rd, d);
        assert_eq!(rc.len(), 1);
        let table = &rc[0].bytes;
        assert_eq!(table.len(), 2 * ROW);
        assert!(queue_bytes(&rc, 2 * CAP, table, 0, 2 * ROW));
        assert_eq!(im.rgba, ri.rgba);
        assert_eq!(pixels(&im.rgba, 2, 2), BLACK);
        let rgba = im.rgba.as_chunks::<4>().0;
        assert!(rgba.iter().filter(|x| **x != BLACK).count() > 8);
        if phase == "raw-camera" {
            assert_ne!(Some(&im.rgba), prev_image.as_ref());
            assert_ne!(Some(table), prev_bytes.as_ref());
        } else if phase == "raw-warm" {
            assert_eq!(Some(&im.rgba), prev_image.as_ref());
            assert_eq!(Some(table), prev_bytes.as_ref());
        }
        let pass = queue_bytes(&c, 2 * CAP, table, 0, n);
        if !pass {
            assert!(old && n == 0 && queue_bytes(&c, 2 * CAP, table, 0, 2 * ROW));
            unresolved += 1;
        }
        dump(mode, phase, "candidate", &c, 2 * CAP, &d, Some(&im));
        dump(mode, phase, "reference", &rc, 2 * CAP, &rd, Some(&ri));
        prev_image = Some(im.rgba);
        prev_bytes = Some(table.clone());
    }
    unresolved
}

#[test]
#[ignore = "requires actual native software Vulkan Full1 and negotiated Full4"]
fn r103_actual_splat_instance_rows() {
    let old = std::env::var_os("TRIA_R103_EXPECT_OLD_RED").is_some();
    let mut misses = 0usize;
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut c = renderer(mode, samples, false, "candidate");
        let mut r = renderer(mode, samples, false, "reference");
        let mut all: Vec<_> = (0..=N).map(projected).collect();
        let mut camera = 0.0;
        let mut previous = None;
        let mut replay = Vec::new();
        let mut unresolved = 0;
        let (mut calls, mut bytes, mut reference_bytes) = (0, 0, 0);
        for p in PHASES {
            match p.name {
                "camera-only" => camera = 0.125,
                "active-edit" => all[17].position[0] = 0.25,
                "equal-depth-reorder" => all.swap(0, 1),
                "typed-abort" => all[0].position[0] = -0.25,
                "backend-abort" => all[1].color[1] = 0.5,
                _ => {}
            }
            let rows = &all[..p.rows];
            let table = projected_table(rows);
            let f = frame(rows, camera, true);
            if p.fault == Fault::Clear {
                c.clear_cache();
            }
            if p.fault == Fault::Portable {
                let mut bad = f.clone();
                let v = &mut bad.splat_batches[0].splats;
                let rev = v.revision();
                v.to_mut()[0].position[0] = f32::NAN;
                assert_ne!(rev, v.revision());
                let (im, wr, dr) = observe(&mut c, &bad);
                assert!(matches!(im, Err(GpuError::Frame(_))) && wr.is_empty() && dr.is_empty());
                c.check_errors().unwrap();
                raw(mode, "portable-denial", "candidate", "upload", &[]);
                println!("R103_SPLAT_PORTABLE mode={mode} writes=0 draws=0 typed=true");
            }
            let abort = matches!(p.fault, Fault::Typed | Fault::Backend);
            if abort {
                AFTER_UPLOAD_FAULT.with(|x| assert_eq!(x.replace(p.fault), Fault::None));
            }
            let (im, wr, dr) = observe(&mut c, &f);
            let im = if abort {
                match p.fault {
                    Fault::Typed => assert!(matches!(im, Err(GpuError::InvalidFrame(ABORT)))),
                    Fault::Backend => assert!(matches!(im, Err(GpuError::Backend(_)))),
                    _ => unreachable!(),
                }
                assert_eq!(AFTER_UPLOAD_FAULT.with(Cell::get), Fault::None);
                assert_eq!(wr.len(), 1);
                assert!(dr.is_empty());
                println!(
                    "R103_SPLAT_ABORT mode={mode} phase={} actual_write=true draws=0",
                    p.name
                );
                None
            } else {
                assert_eq!(dr, draw_expected(p.rows));
                Some(im.unwrap())
            };
            c.check_errors().unwrap();
            assert_eq!(c.cache.splat_instances.size(), p.cap);
            r.clear_cache();
            let (ri, rw, rd) = observe(&mut r, &f);
            let ri = ri.unwrap();
            r.check_errors().unwrap();
            assert_eq!(rd, draw_expected(p.rows));
            assert_eq!(r.cache.splat_instances.size(), p.cap);
            assert!(queue_bytes(&rw, p.cap, &table, 0, table.len()));
            let actual = queue_bytes(&wr, p.cap, &table, p.off, p.bytes);
            if !actual {
                assert!(old && queue_bytes(&wr, p.cap, &table, 0, table.len()));
                unresolved += 1;
            }
            if replay.len() != p.cap as usize {
                replay = vec![0xcd; p.cap as usize];
            }
            for w in &wr {
                let o = w.offset as usize;
                replay[o..o + w.bytes.len()].copy_from_slice(&w.bytes);
            }
            assert_eq!(
                &replay[..table.len()],
                &table[..],
                "exact actual active prefix"
            );
            picture(p, &ri.rgba, previous.as_deref());
            if let Some(ref image) = im {
                assert_eq!(image.rgba, ri.rgba, "actual candidate/cold image");
            }
            dump(mode, p.name, "candidate", &wr, p.cap, &dr, im.as_ref());
            dump(mode, p.name, "reference", &rw, p.cap, &rd, Some(&ri));
            calls += wr.len();
            bytes += wr.iter().map(|c| c.bytes.len()).sum::<usize>();
            reference_bytes += table.len();
            previous = Some(ri.rgba);
        }
        unresolved += raw_controls(mode, &mut c, &mut r, old);
        println!(
            "R103_SPLAT_MODE mode={mode} projected_phases=23 raw_phases=3 projected_calls={calls} projected_bytes={bytes} projected_reference_bytes={reference_bytes} unresolved={unresolved}"
        );
        misses += unresolved;
    }
    let mut down = renderer("downlevel1", 1, true, "candidate");
    let small = [projected(0), projected(17)];
    let f = frame(&small, 0.0, true);
    let table = projected_table(&small);
    let mut previous = None;
    for phase in ["cold", "repeat"] {
        let (im, w, d) = observe(&mut down, &f);
        let im = im.unwrap();
        down.check_errors().unwrap();
        assert_eq!(d, draw_expected(2));
        assert!(queue_bytes(&w, 256, &table, 0, 2 * ROW));
        if let Some(b) = previous.as_ref() {
            assert_eq!(&im.rgba, b);
        } else {
            let rgba = im.rgba.as_chunks::<4>().0;
            assert!(rgba.iter().filter(|x| **x != BLACK).count() > 60);
        }
        dump("downlevel1", phase, "candidate", &w, 256, &d, Some(&im));
        previous = Some(im.rgba);
    }
    println!(
        "R103_SPLAT_DONE phase={} modes=2 downlevel=2 targets=30 unresolved={misses}",
        if old { "legacy" } else { "desired" }
    );
    if old {
        assert_eq!(misses, 30, "R103 actual OLD expected target inventory");
    }
    assert_eq!(
        misses, 0,
        "R103 redundant native Full Gaussian splat queue writes after all healthy actual controls"
    );
}
