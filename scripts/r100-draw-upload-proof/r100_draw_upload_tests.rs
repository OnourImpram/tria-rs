//! Frozen R100 actual native draw-record queue upload witness.
//! Same fixture runs on old-proof instrumentation and corrected code. No product API.
use super::*;
use crate::{
    RenderedImage,
    cache::{R100DrawFault, R100DrawTrace, R100DrawUpload, r100_start_draw_uploads, r100_take_draw_uploads},
};
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 256;
const GRID: usize = 64;
const ROW: usize = 160;
const COUNT: usize = GRID * GRID;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Reject { No, Portable, Typed, Backend }
#[derive(Clone, Copy)]
struct Phase {
    name: &'static str, active: usize, toggle: &'static [usize],
    rotate: Option<bool>, clear: bool, reject: Reject, recovery: bool,
    desired: &'static [(usize, usize)], old: &'static [(usize, usize)],
}
const PHASES: &[Phase] = &[
    Phase { name: "cold", active: 1024, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(0, 1024)], old: &[(0, 1024)] },
    Phase { name: "warm", active: 1024, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "one", active: 1024, toggle: &[512], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(512, 1)], old: &[(512, 1)] },
    Phase { name: "gap63", active: 1024, toggle: &[100, 164], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(100, 65)], old: &[(100, 65)] },
    Phase { name: "gap64", active: 1024, toggle: &[300, 365], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(300, 1), (365, 1)], old: &[(300, 66)] },
    Phase { name: "shrink", active: 512, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "regrow", active: 768, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(512, 256)], old: &[(512, 256)] },
    Phase { name: "grow", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(0, 4096)], old: &[(0, 4096)] },
    Phase { name: "warm-grow", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "distant", active: 4096, toggle: &[0, 4095], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(0, 1), (4095, 1)], old: &[(0, 4096)] },
    Phase { name: "ranked", active: 4096, toggle: &[20, 85, 150, 215, 416, 617], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(20, 1), (85, 131), (416, 1), (617, 1)], old: &[(20, 598)] },
    Phase { name: "warm-ranked", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "shrink-large", active: 1024, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "grow-dirty-prefix", active: 1536, toggle: &[0], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(0, 1), (1024, 512)], old: &[(0, 1536)] },
    Phase { name: "rotate", active: 1536, toggle: &[], rotate: Some(true), clear: false, reject: Reject::No, recovery: false, desired: &[(0, 1536)], old: &[(0, 1536)] },
    Phase { name: "empty", active: 0, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[(0, 1)], old: &[(0, 1)] },
    Phase { name: "restore", active: 4096, toggle: &[], rotate: Some(false), clear: false, reject: Reject::No, recovery: false, desired: &[(0, 4096)], old: &[(0, 4096)] },
    Phase { name: "clear-cache", active: 4096, toggle: &[], rotate: None, clear: true, reject: Reject::No, recovery: false, desired: &[(0, 4096)], old: &[(0, 4096)] },
    Phase { name: "warm-clear", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "portable-rejected", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::Portable, recovery: false, desired: &[], old: &[] },
    Phase { name: "portable-recovery", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "typed-abort", active: 4096, toggle: &[8, 4000], rotate: None, clear: false, reject: Reject::Typed, recovery: false, desired: &[(8, 1), (4000, 1)], old: &[(8, 3993)] },
    Phase { name: "typed-recovery", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: true, desired: &[(0, 4096)], old: &[] },
    Phase { name: "warm-typed-recovery", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
    Phase { name: "backend-abort", active: 4096, toggle: &[30, 3500], rotate: None, clear: false, reject: Reject::Backend, recovery: false, desired: &[(30, 1), (3500, 1)], old: &[(30, 3471)] },
    Phase { name: "backend-recovery", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: true, desired: &[(0, 4096)], old: &[] },
    Phase { name: "warm-backend-recovery", active: 4096, toggle: &[], rotate: None, clear: false, reject: Reject::No, recovery: false, desired: &[], old: &[] },
];

fn model(i: usize, shifted: bool) -> Mat4 {
    // Exact binary-fraction screen coordinates; quad covers a 2x2 integer
    // pixel square inside a unique 4x4 cell. Shift right one pixel only.
    Mat4::from_translation(Vec3::new(
        -1.0 + (4 * (i % GRID) + 2 + usize::from(shifted)) as f32 / 128.0,
        1.0 - (4 * (i / GRID) + 2) as f32 / 128.0,
        0.0,
    ))
}

fn fixture() -> (Frame, Vec<Draw>) {
    let eye = Vec3::ZERO;
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.0; 3];
    frame.sun.color = [0.0; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.csm = None;
    frame.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.0;
    let a = 1.0 / 128.0;
    let mesh = Arc::new(MeshData::from_vertices(
        [[-a, -a], [a, -a], [a, a], [-a, a]].into_iter().map(|[x, y]| Vertex {
            position: Vec3::new(x, y, -2.0), normal: Vec3::Z, uv: [0.0; 2],
        }).collect(), vec![0, 1, 2, 0, 2, 3],
    ).unwrap());
    let material = Arc::new(Material { base_color: [0.0, 1.0, 0.0, 1.0], unlit: true, ..Default::default() });
    let mut scene = Scene::new();
    let draws = (0..COUNT).map(|i| {
        let node = scene.add_root(Node::new("R100 sparse draw transform")).unwrap();
        Draw::new(node, mesh.clone(), material.clone(), model(i, false)).unwrap()
            .with_shadows(NodeShadows { cast: false, receive: false })
    }).collect();
    (frame, draws)
}

fn image_oracle(active: usize, shifted: &[bool]) -> Vec<u8> {
    let mut rgba = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE as usize {
        for x in 0..SIZE as usize {
            let i = (y / 4) * GRID + x / 4;
            let start = 1 + usize::from(shifted[i]);
            let inside = i < active && (1..3).contains(&(y % 4)) && (start..start + 2).contains(&(x % 4));
            rgba.extend(if inside { GREEN } else { BLACK });
        }
    }
    rgba
}

fn record_oracle(draws: &[Draw], active: &[usize]) -> Vec<u8> {
    if active.is_empty() { return vec![0; ROW]; }
    let mut bytes = Vec::with_capacity(active.len() * ROW);
    for &i in active {
        let d = &draws[i];
        // Independent fixed-schema layout from the authored transform. No
        // Prepared, pack_draw_record, mirror or changed-span implementation.
        for v in d.model.elements.into_iter().chain(d.normal.elements) {
            bytes.extend(v.to_le_bytes());
        }
        for v in [0u32, 0, 0, 0, 0, 4, 0, 0] { bytes.extend(v.to_le_bytes()); }
    }
    assert_eq!(bytes.len(), active.len() * ROW);
    bytes
}

fn renderer(samples: u32, role: &str) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true, sample_count: samples, shadow_size: 0, force_tier1: false,
    })).unwrap();
    assert_eq!(r.tier(), RenderTier::WebGpuFull);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), wgpu::TextureFormat::Rgba8UnormSrgb);
    let info = r.adapter_info();
    assert_eq!((info.backend, info.device_type), (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu));
    assert!(info.name.to_lowercase().contains("llvmpipe"));
    println!("R100_DRAW_ADAPTER samples={samples} role={role} {info:?}");
    r
}

fn capacity(r: &Renderer) -> u64 {
    match &r.cache.frame_data {
        FrameDataStore::StorageBuffers(s) => s.draw_records.size(),
        FrameDataStore::DataTextures(_) => panic!("R100 native Full storage required"),
    }
}

fn observe(r: &mut Renderer, f: &Frame, reject: Reject) -> (Result<RenderedImage, GpuError>, R100DrawTrace) {
    let fault = match reject {
        Reject::Typed => Some(R100DrawFault::TypedAbort),
        Reject::Backend => Some(R100DrawFault::BackendAfterWrite),
        _ => None,
    };
    r100_start_draw_uploads(fault);
    let result = if reject == Reject::Portable {
        let mut bad = f.clone();
        bad.clear[0] = f32::NAN;
        r.render_to_rgba(&bad, SIZE, SIZE)
    } else {
        r.render_to_rgba(f, SIZE, SIZE)
    };
    let trace = r100_take_draw_uploads();
    assert_eq!(trace.fired, fault, "test-only injection must occur after actual draw upload exactly once");
    match reject {
        Reject::No => assert!(result.is_ok(), "accepted frame returned error"),
        Reject::Portable => assert!(matches!(&result, Err(GpuError::Frame(_)))),
        Reject::Typed => assert!(matches!(&result, Err(GpuError::InvalidFrame(s)) if *s == crate::cache::R100_TEST_ABORT)),
        Reject::Backend => assert!(matches!(&result, Err(GpuError::Backend(_)))),
    }
    assert!(r.check_errors().is_ok(), "one-shot backend diagnostic must have been consumed");
    (result, trace)
}

fn actual_ranges(calls: &[R100DrawUpload], cap: u64, expected: &[u8]) -> Vec<(usize, usize)> {
    assert!(calls.len() <= 4, "native sparse write ceiling");
    let mut last = 0usize;
    let mut spans = Vec::new();
    for c in calls {
        assert_eq!(c.capacity, cap);
        let start = usize::try_from(c.offset).unwrap();
        assert!(!c.bytes.is_empty() && start.is_multiple_of(ROW) && c.bytes.len().is_multiple_of(ROW));
        let end = start.checked_add(c.bytes.len()).unwrap();
        assert!(start >= last && end <= expected.len() && end as u64 <= cap);
        assert_eq!(c.bytes.as_slice(), &expected[start..end], "actual queued bytes differ from authored record oracle");
        spans.push((start / ROW, c.bytes.len() / ROW));
        last = end;
    }
    spans
}

#[derive(Default)]
struct Replay { cap: u64, bytes: Vec<u8>, trust: bool }
impl Replay {
    fn reset(&mut self, cap: u64) {
        self.cap = cap; self.bytes = vec![0xcd; cap as usize]; self.trust = false;
    }
    fn accept(&mut self, cap: u64, calls: &[R100DrawUpload], expected: &[u8]) {
        if self.cap != cap { self.reset(cap); }
        if !self.trust {
            assert_eq!(calls.len(), 1, "untrusted or new allocation must fully rewrite active prefix");
            assert_eq!(calls[0].offset, 0);
            assert_eq!(calls[0].bytes.as_slice(), expected);
        }
        for c in calls {
            let off = c.offset as usize;
            self.bytes[off..off + c.bytes.len()].copy_from_slice(&c.bytes);
        }
        assert_eq!(&self.bytes[..expected.len()], expected);
        self.trust = true;
    }
}

fn raw(mode: &str, phase: &str, role: &str, suffix: &str, bytes: &[u8]) {
    if let Some(p) = std::env::var_os("TRIA_R100_DRAW_UPLOAD_EVIDENCE") {
        let dir = PathBuf::from(p); std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{mode}-{phase}-{role}.{suffix}"));
        assert!(!path.exists(), "must not replace old proof files");
        std::fs::write(path, bytes).unwrap();
    }
}

fn capture(mode: &str, phase: &str, role: &str, cap: u64, expected: &[u8],
           trace: &R100DrawTrace, image: Option<&RenderedImage>, result: &str, trusted_replay: bool) {
    let ranges = actual_ranges(&trace.calls, cap, expected);
    let list = ranges.iter().map(|(s, n)| format!("{s}:{n}")).collect::<Vec<_>>().join(",");
    let bytes: usize = trace.calls.iter().map(|c| c.bytes.len()).sum();
    let meta = format!("cap={cap}\nrows={}\nresult={result}\ntrusted_replay={trusted_replay}\ncalls={}\nranges={list}\nbytes={bytes}\n", expected.len()/ROW, ranges.len());
    raw(mode, phase, role, "meta", meta.as_bytes());
    raw(mode, phase, role, "table", expected);
    for (i, c) in trace.calls.iter().enumerate() { raw(mode, phase, role, &format!("upload-{i}"), &c.bytes); }
    if let Some(img) = image { raw(mode, phase, role, "rgba", &img.rgba); }
    println!("R100_DRAW_ROW mode={mode} phase={phase} role={role} cap={cap} rows={} result={result} trusted_replay={trusted_replay} calls={} ranges={list} bytes={bytes}", expected.len()/ROW, ranges.len());
}

fn check_image(img: &RenderedImage, bytes: &[u8], count: usize) {
    assert_eq!((img.width, img.height), (SIZE, SIZE));
    assert_eq!(img.stats.instances, count as u32);
    assert_eq!(img.stats.triangles, count as u64 * 2);
    assert_eq!(img.stats.color_draws, u32::from(count > 0));
    assert_eq!(img.stats.shadow_draws, 0);
    assert_eq!(img.rgba.as_slice(), bytes, "analytical integer-aligned RGBA fixture mismatch");
}

#[test]
#[ignore = "requires real native llvmpipe Vulkan Full1 and Full4"]
fn r100_actual_sparse_draw_record_upload_and_trust() {
    let old = match std::env::var("TRIA_R100_EXPECT_OLD_RED") {
        Ok(v) if v == "1" => true, Err(std::env::VarError::NotPresent) => false, _ => panic!("old flag is explicit 1 or absent"),
    };
    assert_eq!(size_of::<crate::gpu_types_v5::DrawRecordV5>(), ROW);
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let (mut frame, mut draws) = fixture();
        let mut candidate = renderer(samples, "candidate");
        let mut reference = renderer(samples, "reference");
        let mut replay = Replay::default();
        let mut shifted = vec![false; COUNT];
        let mut rotated = false;
        let mut unresolved = 0;
        let mut old_pending_recovery = false;
        let mut total_bytes = 0usize;
        let mut total_calls = 0usize;
        for phase in PHASES {
            for &i in phase.toggle {
                shifted[i] = !shifted[i]; draws[i].set_model(model(i, shifted[i])).unwrap();
            }
            if let Some(r) = phase.rotate { rotated = r; }
            let mut active: Vec<_> = (0..phase.active).collect();
            if rotated && !active.is_empty() { active.rotate_left(17); }
            frame.draws = active.iter().map(|&i| draws[i].clone()).collect();
            let expected = record_oracle(&draws, &active);
            if phase.clear { candidate.clear_cache(); replay.reset(capacity(&candidate)); }
            let (result, trace) = observe(&mut candidate, &frame, phase.reject);
            let cap = capacity(&candidate);
            let expected_cap = if matches!(phase.name, "cold" | "warm" | "one" | "gap63" | "gap64" | "shrink" | "regrow") { 262_144 } else { 1_048_576 };
            assert_eq!(cap, expected_cap, "geometric allocation phase differs");
            let observed = actual_ranges(&trace.calls, cap, &expected);
            assert_eq!(observed.as_slice(), if old { phase.old } else { phase.desired }, "actual sparse span contract phase={}", phase.name);
            if phase.old != phase.desired { unresolved += usize::from(old); }
            total_calls += trace.calls.len(); total_bytes += trace.calls.iter().map(|c| c.bytes.len()).sum::<usize>();
            if phase.reject != Reject::No {
                let label = match phase.reject { Reject::Portable => "portable-rejected", Reject::Typed => "typed-post-write-rejected", Reject::Backend => "backend-post-write-rejected", _ => unreachable!() };
                if phase.reject != Reject::Portable {
                    assert!(!trace.calls.is_empty(), "fault did not follow actual write");
                    replay.reset(cap); old_pending_recovery = old;
                } else { assert!(trace.calls.is_empty()); }
                capture(mode, phase.name, "candidate", cap, &expected, &trace, None, label, false);
                continue;
            }
            let image = result.unwrap();
            let expected_image = image_oracle(phase.active, &shifted);
            check_image(&image, &expected_image, phase.active);
            reference.clear_cache();
            let (cold, ref_trace) = observe(&mut reference, &frame, Reject::No);
            let cold = cold.unwrap(); check_image(&cold, &expected_image, phase.active);
            assert_eq!(cold.rgba, image.rgba);
            let ref_cap = capacity(&reference); assert_eq!(ref_cap, cap);
            assert_eq!(actual_ranges(&ref_trace.calls, ref_cap, &expected), [(0, expected.len()/ROW)]);
            assert_eq!(ref_trace.calls[0].bytes.as_slice(), expected.as_slice());
            capture(mode, phase.name, "reference", ref_cap, &expected, &ref_trace, Some(&cold), "accepted", true);
            // The legacy recovery is expected to suppress the write entirely.
            // GPU queue staging might incidentally flush later: no corruption
            // claim and NEVER call that recovery a trusted table replay.
            if old_pending_recovery {
                assert!(old && phase.recovery && trace.calls.is_empty());
                old_pending_recovery = false;
                capture(mode, phase.name, "candidate", cap, &expected, &trace, Some(&image), "old-recovery-untrusted", false);
                // Keep subsequent old warm phase untrusted. A new old write
                // does not establish the entire active prefix; do not silently
                // synthesize data or promote the mirror's trust.
            } else if old && !replay.trust && phase.name.starts_with("warm-") && trace.calls.is_empty() {
                capture(mode, phase.name, "candidate", cap, &expected, &trace, Some(&image), "old-warm-untrusted", false);
            } else {
                replay.accept(cap, &trace.calls, &expected);
                capture(mode, phase.name, "candidate", cap, &expected, &trace, Some(&image), "accepted", true);
            }
        }
        assert_eq!(unresolved, if old { 8 } else { 0 });
        println!("R100_DRAW_SUMMARY mode={mode} old={old} unresolved={unresolved} phases={} actual_calls={total_calls} actual_bytes={total_bytes}", PHASES.len());
    }
}
