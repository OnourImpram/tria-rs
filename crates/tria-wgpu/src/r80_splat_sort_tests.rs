//! Native actual witness for redundant global staging/sorting after a single raw
//! perspective batch's EWA projector has already produced the final order.
//! Only test-only observers; no public counters or timing/allocator claims.
use super::{SplatInstanceGpu, build_splats};
use crate::{Options, RenderTier, Renderer, wgpu};
use std::{cell::RefCell, path::PathBuf};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, SplatBatch, SplatRecord, ToneMapMode};
use tria_shadows::extract_perspective_params;

const SIZE: u32 = 256;
const LARGE: usize = 65_536;
const SURVIVORS: usize = 62_464;
const GRID: usize = 4_096;
const ROW: usize = 48;
const RED: [f32; 3] = [1.0, 0.0, 0.0];
const BLUE: [f32; 3] = [0.0, 0.0, 1.0];

#[derive(Default)]
struct Trace {
    sorts: usize,
    staged: usize,
    tuple_stride: usize,
    comparisons: usize,
    prepared_calls: usize,
    packed: Vec<u8>,
}

thread_local! {
    static ACTIVE: RefCell<Option<Trace>> = const { RefCell::new(None) };
}

pub(super) fn recording() -> bool {
    ACTIVE.with(|slot| slot.borrow().is_some())
}

// Called only after the actual combined.sort_by; counter increments are
// inside its real comparison closure, not inferred from record count.
pub(super) fn combined_sort(records: usize, stride: usize, comparisons: usize) {
    ACTIVE.with(|slot| {
        if let Some(trace) = slot.borrow_mut().as_mut() {
            trace.sorts += 1;
            trace.staged += records;
            trace.tuple_stride = stride;
            trace.comparisons += comparisons;
        }
    });
}

// Common Prepared::from_frame seam: the actual packed rows handed to
// rendering, including any future direct single-batch preparation route.
pub(super) fn prepared(rows: &[SplatInstanceGpu]) {
    ACTIVE.with(|slot| {
        if let Some(trace) = slot.borrow_mut().as_mut() {
            trace.prepared_calls += 1;
            trace.packed.extend_from_slice(bytemuck::cast_slice(rows));
        }
    });
}

fn begin() {
    ACTIVE.with(|slot| {
        assert!(slot.borrow_mut().replace(Trace::default()).is_none());
    });
}

fn end() -> Trace {
    ACTIVE.with(|slot| slot.borrow_mut().take().unwrap())
}

fn configure(frame: &mut Frame) {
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
}

fn perspective() -> Mat4 {
    Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 0.125, 8.0).unwrap()
}

fn camera(projection: Mat4) -> Frame {
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    configure(&mut frame);
    frame
}

fn raw(position: [f32; 3], scale: f32, opacity: f32, rgb: [f32; 3]) -> SplatRecord {
    SplatRecord {
        position,
        opacity,
        scale_or_conic: [scale; 3],
        radius_px: 1.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [rgb[0], rgb[1], rgb[2], opacity],
    }
}

fn batch(records: Vec<SplatRecord>, projected: bool) -> SplatBatch {
    SplatBatch {
        splats: records.into(),
        projected,
        model: Mat4::IDENTITY,
    }
}

fn id(j: usize) -> usize {
    (257 * j + 13) & 65_535
}

fn code(i: usize) -> usize {
    (73 * i) & 15
}

fn depth(i: usize) -> f32 {
    1.0 + code(i) as f32 / 8.0
}

fn color(i: usize) -> [f32; 3] {
    [(i & 255) as f32 / 256.0, (i >> 8) as f32 / 256.0, 0.25]
}

fn large_input() -> Vec<SplatRecord> {
    (0..LARGE)
        .map(|j| {
            let i = id(j);
            let d = depth(i);
            let k = i & 63;
            raw(
                [
                    if k == 2 {
                        8.0 * d
                    } else {
                        ((i & 31) as f32 - 15.0) * d / 32.0
                    },
                    (((i >> 5) & 31) as f32 - 15.0) * d / 32.0,
                    if k == 1 { d } else { -d },
                ],
                d / 1024.0,
                if k == 0 { 0.0 } else { 0.5 },
                color(i),
            )
        })
        .collect()
}

fn grid_input() -> Vec<SplatRecord> {
    (0..GRID)
        .map(|i| {
            let d = depth(i);
            raw(
                [
                    ((i % 64) as f32 - 31.5) * d / 32.0,
                    ((i / 64) as f32 - 31.5) * d / 32.0,
                    -d,
                ],
                d / 2048.0,
                0.5,
                color(i),
            )
        })
        .collect()
}

// Independent explicit descending-depth buckets, in original authored
// traversal order within ties: never invokes either production sorter.
fn expected_colors(large: bool) -> Vec<[f32; 3]> {
    let mut expected = Vec::with_capacity(if large { SURVIVORS } else { GRID });
    let count = if large { LARGE } else { GRID };
    for bucket in (0..16).rev() {
        for j in 0..count {
            let i = if large { id(j) } else { j };
            if code(i) == bucket && (!large || (i & 63) >= 3) {
                expected.push(color(i));
            }
        }
    }
    assert_eq!(expected.len(), if large { SURVIVORS } else { GRID });
    expected
}

fn centered(d: f32, rgb: [f32; 3]) -> SplatRecord {
    raw([0.0, 0.0, -d], d / 32.0, 0.5, rgb)
}

// Independently authored projected ellipse (not the production projector).
fn projected(d: f32, rgb: [f32; 3]) -> SplatRecord {
    SplatRecord {
        position: [0.0, 0.0, d],
        opacity: 0.5,
        scale_or_conic: [0.0625, 0.0, 0.0625],
        radius_px: 12.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [rgb[0], rgb[1], rgb[2], 0.5],
    }
}

fn write_raw(name: &str, kind: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R80_SPLAT_SORT_EVIDENCE") {
        let dir = PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{name}.{kind}"));
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

fn exact(a: &[u8], b: &[u8], label: &str) {
    assert_eq!(a.len(), b.len(), "{label} length");
    assert_eq!(
        a.iter().zip(b).filter(|(x, y)| x != y).count(),
        0,
        "{label}"
    );
}

fn validate_packed(packed: &[u8], expected: &[[f32; 3]]) {
    let (rows, rem) = packed.as_chunks::<ROW>();
    assert!(rem.is_empty());
    assert_eq!(rows.len(), expected.len());
    for (record, rgb) in rows.iter().zip(expected) {
        let v: [f32; 12] = std::array::from_fn(|k| {
            f32::from_ne_bytes(record[4 * k..4 * k + 4].try_into().unwrap())
        });
        assert!(v.iter().all(|x| x.is_finite()));
        assert!(v[0].abs() <= 1.3 && v[1].abs() <= 1.3);
        assert!((0.0..=1.0).contains(&v[2]));
        assert!((1.0..=SIZE as f32).contains(&v[3]));
        assert!(v[4] > 0.0 && v[6] > 0.0 && v[4] * v[6] > v[5] * v[5]);
        assert_eq!(v[7], 0.5);
        assert_eq!([v[8], v[9], v[10]], *rgb);
        assert_eq!(v[11], 1.0);
    }
}

fn check_trace(name: &str, trace: &Trace, rows: usize, target: bool, old: bool, gpu: bool) -> u32 {
    assert_eq!(trace.prepared_calls, usize::from(gpu));
    let wanted_sort = !target || old;
    let actual = (trace.sorts, trace.staged, trace.tuple_stride);
    let stride = std::mem::size_of::<(f32, SplatInstanceGpu)>();
    if wanted_sort {
        assert_eq!(actual, (1, rows, stride), "{name}: actual global staging");
        assert_eq!(trace.comparisons > 0, rows > 1);
    } else {
        assert_eq!(actual, (0, 0, 0), "{name}: no redundant staging");
        assert_eq!(trace.comparisons, 0);
    }
    assert_eq!(std::mem::size_of::<SplatInstanceGpu>(), ROW);
    println!(
        "R80_SPLAT_SORT_ROW name={name} target={target} rows={rows} sorts={} staged={} stride={} comparisons={} staged_bytes={} prepared={} packed_bytes={}",
        trace.sorts,
        trace.staged,
        trace.tuple_stride,
        trace.comparisons,
        trace.staged * trace.tuple_stride,
        trace.prepared_calls,
        rows * ROW
    );
    u32::from(target && trace.sorts != 0)
}

fn prepare(
    name: &str,
    frame: &Frame,
    expected: &[[f32; 3]],
    target: bool,
    old: bool,
    unresolved: &mut u32,
) -> Vec<u8> {
    begin();
    let persp = extract_perspective_params(frame.unjittered_projection_matrix()).is_some();
    let rows = build_splats(frame, SIZE, SIZE, persp);
    let trace = end();
    let packed = bytemuck::cast_slice::<SplatInstanceGpu, u8>(&rows).to_vec();
    assert!(trace.packed.is_empty());
    validate_packed(&packed, expected);
    *unresolved += check_trace(name, &trace, expected.len(), target, old, false);
    write_raw(name, "packed", &packed);
    packed
}

fn large_controls(old: bool, unresolved: &mut u32) {
    let expected = expected_colors(true);
    let input = large_input();
    assert_eq!(input.len(), LARGE);
    let mut f = camera(perspective());
    f.splat_batches = vec![batch(input.clone(), false)];
    let single = prepare("prep-large-single", &f, &expected, true, old, unresolved);
    f.splat_batches = vec![
        batch(input[..LARGE / 2].to_vec(), false),
        batch(input[LARGE / 2..].to_vec(), false),
    ];
    let split = prepare("prep-large-split", &f, &expected, false, old, unresolved);
    exact(&single, &split, "large single/split complete 48-byte rows");
    f.splat_batches = vec![
        SplatBatch::default(),
        batch(input, false),
        SplatBatch::default(),
    ];
    let empty = prepare("prep-large-empty", &f, &expected, true, old, unresolved);
    exact(&single, &empty, "large empty batch sentinels");

    let mut off_axis = perspective();
    off_axis.elements[8] = 0.125;
    let mut f = camera(off_axis);
    f.splat_batches = vec![batch(vec![centered(2.0, BLUE), centered(4.0, RED)], false)];
    let _ = prepare("prep-off-axis", &f, &[RED, BLUE], false, old, unresolved);

    let mut f = Frame::new(perspective(), Vec3::ZERO);
    configure(&mut f);
    f.splat_batches = vec![batch(vec![centered(2.0, BLUE), centered(4.0, RED)], false)];
    let _ = prepare(
        "prep-combined-only",
        &f,
        &[RED, BLUE],
        false,
        old,
        unresolved,
    );

    let mut f = camera(perspective());
    f.splat_batches = vec![batch(vec![projected(2.0, BLUE), projected(4.0, RED)], true)];
    let _ = prepare(
        "prep-projected-only",
        &f,
        &[RED, BLUE],
        false,
        old,
        unresolved,
    );
    f.splat_batches = vec![SplatBatch::default(), SplatBatch::default()];
    let _ = prepare("prep-empty-only", &f, &[], false, old, unresolved);

    println!(
        "R80_SPLAT_SORT_PREP source=65536 survivors=62464 row_bytes=48 culls=3072 targets=2 healthy=5 raw=7"
    );
}

const CASES: [(&str, bool); 12] = [
    ("grid-single", true),
    ("grid-split", false),
    ("grid-empty", true),
    ("jitter-single", false),
    ("jitter-split", false),
    ("tie-single", true),
    ("tie-split", false),
    ("tie-reversed", true),
    ("unequal-single", true),
    ("unequal-reversed", true),
    ("ortho-single", false),
    ("mixed", false),
];

fn gpu_case(name: &str) -> (Frame, Vec<[f32; 3]>) {
    let mut f = camera(perspective());
    let expected = match name {
        "grid-single" | "grid-split" | "grid-empty" | "jitter-single" | "jitter-split" => {
            let input = grid_input();
            f.splat_batches = if matches!(name, "grid-split" | "jitter-split") {
                vec![
                    batch(input[..GRID / 2].to_vec(), false),
                    batch(input[GRID / 2..].to_vec(), false),
                ]
            } else if name == "grid-empty" {
                vec![
                    SplatBatch::default(),
                    batch(input, false),
                    SplatBatch::default(),
                ]
            } else {
                vec![batch(input, false)]
            };
            if name.starts_with("jitter-") {
                f.apply_subpixel_jitter([0.03125, -0.015625]).unwrap();
            }
            expected_colors(false)
        }
        "tie-single" | "tie-split" | "tie-reversed" => {
            let red = centered(2.0, RED);
            let blue = centered(2.0, BLUE);
            f.splat_batches = match name {
                "tie-split" => vec![batch(vec![red], false), batch(vec![blue], false)],
                "tie-reversed" => vec![batch(vec![blue, red], false)],
                _ => vec![batch(vec![red, blue], false)],
            };
            if name == "tie-reversed" {
                vec![BLUE, RED]
            } else {
                vec![RED, BLUE]
            }
        }
        "unequal-single" | "unequal-reversed" => {
            let red = centered(4.0, RED);
            let blue = centered(2.0, BLUE);
            f.splat_batches = if name == "unequal-reversed" {
                vec![batch(vec![blue, red], false)]
            } else {
                vec![batch(vec![red, blue], false)]
            };
            vec![RED, BLUE]
        }
        "ortho-single" => {
            f = camera(Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.125, 8.0).unwrap());
            f.splat_batches = vec![batch(vec![centered(2.0, RED)], false)];
            vec![RED]
        }
        "mixed" => {
            f.splat_batches = vec![
                batch(vec![projected(2.0, BLUE)], true),
                batch(vec![centered(4.0, RED)], false),
            ];
            vec![RED, BLUE]
        }
        _ => panic!("unknown R80 fixture {name}"),
    };
    (f, expected)
}

fn renderer(mode: &str, samples: u32, forced: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: forced,
    }))
    .unwrap();
    let tier = if forced {
        RenderTier::WebGl2Downlevel
    } else {
        RenderTier::WebGpuFull
    };
    assert_eq!(r.tier(), tier);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), wgpu::TextureFormat::Rgba8UnormSrgb);
    let info = r.adapter_info();
    assert_eq!(
        (info.backend, info.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(info.name.to_lowercase().contains("llvmpipe"));
    println!("R80_SPLAT_SORT_ADAPTER mode={mode} tier={tier:?} samples={samples} {info:?}");
    r
}

struct Capture {
    rgba: Vec<u8>,
    packed: Vec<u8>,
}

fn capture(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    target: bool,
    old: bool,
    unresolved: &mut u32,
) -> Capture {
    let (f, expected) = gpu_case(name);
    begin();
    let img = r.render_to_rgba(&f, SIZE, SIZE).unwrap();
    r.check_errors().unwrap();
    let trace = end();
    assert_eq!((img.width, img.height), (SIZE, SIZE));
    assert_eq!(img.rgba.len(), (SIZE * SIZE * 4) as usize);
    assert_eq!(img.stats.shadow_draws, 0);
    validate_packed(&trace.packed, &expected);
    let tag = format!("{mode}-{name}");
    *unresolved += check_trace(&tag, &trace, expected.len(), target, old, true);
    let (pixels, rem) = img.rgba.as_chunks::<4>();
    assert!(rem.is_empty());
    let covered = pixels.iter().filter(|p| p[..3] != [0; 3]).count();
    assert!(pixels.iter().all(|p| p[3] == 255));
    let [red, _, blue, _] = pixels[((SIZE / 2) * SIZE + SIZE / 2) as usize];
    if name.starts_with("grid-") || name.starts_with("jitter-") {
        assert!(covered >= GRID, "{tag}: grid must remain visible");
    } else {
        assert!(covered > 0, "{tag}: nonempty splat pixels");
        if matches!(name, "tie-reversed" | "ortho-single") {
            assert!(red > blue.saturating_add(20), "{tag}: red endpoint");
        } else {
            assert!(blue > red.saturating_add(20), "{tag}: blue endpoint");
        }
    }
    println!(
        "R80_SPLAT_SORT_IMAGE name={tag} width={SIZE} height={SIZE} covered={covered} center_red={red} center_blue={blue} rgba_bytes={}",
        img.rgba.len()
    );
    write_raw(&tag, "rgba", &img.rgba);
    write_raw(&tag, "packed", &trace.packed);
    Capture {
        rgba: img.rgba,
        packed: trace.packed,
    }
}

fn compare(a: &Capture, b: &Capture, label: &str) {
    exact(&a.rgba, &b.rgba, label);
    exact(&a.packed, &b.packed, label);
}

#[test]
#[ignore = "requires native llvmpipe Vulkan Full1/Full4/Tier1"]
fn r80_actual_single_perspective_splat_global_sort() {
    let phase = std::env::var_os("TRIA_R80_SPLAT_SORT_PHASE");
    let old = match phase.as_deref() {
        None => false,
        Some(v) if v == "legacy" => true,
        Some(v) if v == "desired" => false,
        _ => panic!("invalid R80 splat sort phase"),
    };
    let mut unresolved = 0;
    large_controls(old, &mut unresolved);
    for (mode, samples, forced) in [("full1", 1, false), ("full4", 4, false), ("tier1", 1, true)] {
        let mut r = renderer(mode, samples, forced);
        let before = unresolved;
        let captures: Vec<_> = CASES
            .iter()
            .map(|&(name, target)| capture(&mut r, mode, name, target, old, &mut unresolved))
            .collect();
        compare(&captures[0], &captures[1], "grid single/split");
        compare(&captures[0], &captures[2], "grid empty sentinels");
        compare(&captures[3], &captures[4], "jitter single/split fallback");
        compare(&captures[5], &captures[6], "equal depth original tie order");
        assert!(
            captures[5].rgba != captures[7].rgba,
            "reversed tie must alter full image"
        );
        compare(
            &captures[8],
            &captures[9],
            "unequal depth authored reversal",
        );
        let gaps = unresolved - before;
        assert_eq!(gaps, if old { 6 } else { 0 });
        println!(
            "R80_SPLAT_SORT_MODE mode={mode} targets=6 unresolved={gaps} healthy=6 buffers=12 packed=12"
        );
    }
    assert_eq!(unresolved, if old { 20 } else { 0 });
    println!(
        "R80_SPLAT_SORT_DONE phase={} targets=20 unresolved={unresolved} healthy=23 rgba=36 packed=43 raw=79",
        if old { "legacy" } else { "desired" }
    );
    assert_eq!(
        unresolved, 0,
        "R80 redundant single perspective raw splat global staging/sort"
    );
}
