//! Actual material upload call/byte witness. Test-only; no public counters.
use super::*;
use crate::{
    RenderedImage,
    cache::{R79MaterialUpload, r79_start_material_uploads, r79_take_material_uploads},
};
use std::path::PathBuf;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 128;
const GRID: usize = 64;
const ROW: usize = 240;
const TABLE_ROW: usize = 2048 * 16;
const PAL: [[u8; 4]; 4] = [
    [255, 0, 0, 255],
    [0, 255, 0, 255],
    [0, 0, 255, 255],
    [255, 255, 0, 255],
];
const BLACK: [u8; 4] = [0, 0, 0, 255];

#[derive(Clone, Copy)]
struct Phase {
    name: &'static str,
    active: usize,
    wanted_offset: usize,
    wanted_rows: usize,
}
const PHASES: [Phase; 17] = [
    Phase {
        name: "cold",
        active: 1024,
        wanted_offset: 0,
        wanted_rows: 1024,
    },
    Phase {
        name: "warm",
        active: 1024,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "transform-only",
        active: 1024,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "one-row-edit",
        active: 1024,
        wanted_offset: 512 * ROW,
        wanted_rows: 1,
    },
    Phase {
        name: "warm-edit",
        active: 1024,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "shrink",
        active: 512,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "regrow",
        active: 768,
        wanted_offset: 512 * ROW,
        wanted_rows: 256,
    },
    Phase {
        name: "grow",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 4096,
    },
    Phase {
        name: "warm-grow",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "scattered",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 4096,
    },
    Phase {
        name: "rotate",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 4096,
    },
    Phase {
        name: "empty",
        active: 0,
        wanted_offset: 0,
        wanted_rows: 1,
    },
    Phase {
        name: "restore",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 4096,
    },
    Phase {
        name: "clear-cache",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 4096,
    },
    Phase {
        name: "warm-clear",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "portable-recovery",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 0,
    },
    Phase {
        name: "backend-recovery",
        active: 4096,
        wanted_offset: 0,
        wanted_rows: 4096,
    },
];

fn roughness(i: usize) -> f32 {
    0.25 + i as f32 / 8192.0
}

fn color(i: usize, edit_one: bool, scatter: bool) -> [u8; 4] {
    let shift = usize::from(edit_one && i == 512) + usize::from(scatter && (i == 0 || i == 4095));
    PAL[(i + shift) % PAL.len()]
}

fn model(i: usize, z: f32) -> Mat4 {
    Mat4::from_translation(Vec3::new(
        -1.0 + (2 * (i % GRID) + 1) as f32 / 64.0,
        1.0 - (2 * (i / GRID) + 1) as f32 / 64.0,
        z,
    ))
}

fn fixture() -> (Frame, Vec<Draw>) {
    let eye = Vec3::ZERO;
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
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
    let a = 1.0 / 64.0;
    let mesh = Arc::new(
        MeshData::from_vertices(
            [[-a, -a], [a, -a], [a, a], [-a, a]]
                .into_iter()
                .map(|[x, y]| Vertex {
                    position: Vec3::new(x, y, -2.0),
                    normal: Vec3::Z,
                    uv: [0.0; 2],
                })
                .collect(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    );
    let mut scene = Scene::new();
    let draws = (0..GRID * GRID)
        .map(|i| {
            let node = scene
                .add_root(Node::new("R79 packed material table"))
                .unwrap();
            let mat = Arc::new(Material {
                base_color: color(i, false, false).map(|v| f32::from(v) / 255.0),
                unlit: true,
                roughness: roughness(i),
                ..Default::default()
            });
            Draw::new(node, mesh.clone(), mat, model(i, 0.0))
                .unwrap()
                .with_shadows(NodeShadows {
                    cast: false,
                    receive: false,
                })
        })
        .collect();
    (f, draws)
}

fn expected_image(active: usize, edit_one: bool, scatter: bool) -> Vec<u8> {
    let mut result = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE as usize {
        for x in 0..SIZE as usize {
            let id = (y / 2) * GRID + x / 2;
            result.extend(if id < active {
                color(id, edit_one, scatter)
            } else {
                BLACK
            });
        }
    }
    result
}

fn renderer(mode: &str, samples: u32, forced: bool, role: &str) -> Renderer {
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
    println!(
        "R79_MATERIAL_UPLOAD_ADAPTER mode={mode} role={role} tier={tier:?} samples={samples} {info:?}"
    );
    r
}

fn write_raw(mode: &str, phase: &str, role: &str, kind: &str, bytes: &[u8]) {
    if let Some(p) = std::env::var_os("TRIA_R79_MATERIAL_UPLOAD_EVIDENCE") {
        let dir = PathBuf::from(p);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{mode}-{phase}-{role}.{kind}"));
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

fn render(r: &mut Renderer, f: &Frame) -> (RenderedImage, Vec<R79MaterialUpload>) {
    r79_start_material_uploads();
    let img = r.render_to_rgba(f, SIZE, SIZE).unwrap();
    r.check_errors().unwrap();
    (img, r79_take_material_uploads())
}

fn stats(img: &RenderedImage, active: usize) {
    assert_eq!((img.width, img.height), (SIZE, SIZE));
    assert_eq!(img.stats.instances, active as u32);
    assert_eq!(img.stats.triangles, (active as u64) * 2);
    assert_eq!(img.stats.color_draws, u32::from(active != 0));
    assert_eq!(img.stats.shadow_draws, 0);
}

fn exact_table(bytes: &[u8], active: &[usize], tier1: bool, edit_one: bool, scatter: bool) {
    let rows = active.len().max(1);
    assert!(bytes.len() >= rows * ROW);
    if active.is_empty() {
        assert!(bytes[..ROW].iter().all(|&v| v == 0));
    } else {
        for (pos, &index) in active.iter().enumerate() {
            let row = &bytes[pos * ROW..(pos + 1) * ROW];
            for (k, v) in color(index, edit_one, scatter).into_iter().enumerate() {
                assert_eq!(
                    f32::from_le_bytes(row[k * 4..k * 4 + 4].try_into().unwrap()),
                    f32::from(v) / 255.0
                );
            }
            assert_eq!(
                f32::from_le_bytes(row[36..40].try_into().unwrap()),
                roughness(index)
            );
            // Existing unlit flag (bit 0) and no-receive-shadows bit (9).
            let f: [u8; 4] = row[96..100].try_into().unwrap();
            if tier1 {
                assert_eq!(f32::from_le_bytes(f), 513.0);
            } else {
                assert_eq!(u32::from_le_bytes(f), 513);
            }
        }
    }
    assert!(bytes[rows * ROW..].iter().all(|&v| v == 0));
}

fn storage_capacity(r: &Renderer) -> u64 {
    match &r.cache.frame_data {
        FrameDataStore::StorageBuffers(s) => s.materials.size(),
        FrameDataStore::DataTextures(_) => panic!("expected Full storage"),
    }
}

// Exact private trace-to-byte table replay, independent of renderer's future
// mirror implementation. The reference is fully invalidated before each call.
#[derive(Default)]
struct Replay {
    cap: u64,
    bytes: Vec<u8>,
}
impl Replay {
    fn write(&mut self, cap: u64, calls: &[R79MaterialUpload]) {
        if self.cap != cap {
            self.bytes = vec![0xcd; cap as usize];
            self.cap = cap;
            assert_eq!(calls.len(), 1, "new buffer must initialize active prefix");
            assert_eq!(calls[0].offset, 0);
        }
        for call in calls {
            assert_eq!(call.capacity, cap);
            assert_eq!(call.extent, [0, 0]);
            let start = call.offset as usize;
            assert!(start.is_multiple_of(ROW) && call.bytes.len().is_multiple_of(ROW));
            self.bytes[start..start + call.bytes.len()].copy_from_slice(&call.bytes);
        }
    }
}

/// The same for the texture that stands for the table on WebGL2.
#[derive(Default)]
struct TableReplay {
    cap: u64,
    bytes: Vec<u8>,
}
impl TableReplay {
    fn write(&mut self, calls: &[R79MaterialUpload], cap: u64) {
        if self.cap != cap {
            assert_eq!(calls.len(), 1, "a new texture must get all active rows");
            assert_eq!(calls[0].offset, 0);
            (self.cap, self.bytes) = (cap, vec![0xcd; cap as usize]);
        }
        for call in calls {
            assert_eq!(call.capacity, cap);
            let (start, texels) = (call.offset as usize, call.bytes.len() / 16);
            assert!(start.is_multiple_of(TABLE_ROW));
            let extent = [texels.min(2048), texels.div_ceil(2048)].map(|v| v as u32);
            assert_eq!(call.extent, extent);
            self.bytes[start..start + call.bytes.len()].copy_from_slice(&call.bytes);
        }
    }
}

/// The rectangles of a texture upload, each as it went to the queue, put together to the one run
/// of texels that they are: whole rows, and what is left of the last one.
fn joined(calls: &[R79MaterialUpload]) -> Vec<R79MaterialUpload> {
    let Some(first) = calls.first() else {
        return Vec::new();
    };
    assert!(calls.len() <= 2, "whole rows, and a last one");
    let (mut bytes, mut lines) = (Vec::new(), 0);
    for call in calls {
        let [width, height] = call.extent;
        assert_eq!(call.bytes.len(), (width * height * 16) as usize);
        assert_eq!(call.offset, first.offset + bytes.len() as u64, "no gap");
        assert_eq!(call.capacity, first.capacity);
        assert!(call.offset.is_multiple_of(TABLE_ROW as u64));
        lines += height;
        bytes.extend_from_slice(&call.bytes);
    }
    if let [whole, rest] = calls {
        assert_eq!((whole.extent[0], rest.extent[1]), (2048, 1));
        assert!(rest.extent[0] < 2048);
    }
    vec![R79MaterialUpload {
        offset: first.offset,
        capacity: first.capacity,
        extent: [first.extent[0], lines],
        bytes,
    }]
}

fn row_trace(
    mode: &str,
    phase: Phase,
    role: &str,
    cap: u64,
    calls: &[R79MaterialUpload],
    img: &RenderedImage,
) {
    assert!(calls.len() <= 1, "one material write per frame");
    let (offset, extent, raw) = calls.first().map_or((0, [0, 0], &[][..]), |c| {
        (c.offset, c.extent, c.bytes.as_slice())
    });
    if let Some(c) = calls.first() {
        assert_eq!(c.capacity, cap);
    }
    write_raw(mode, phase.name, role, "rgba", &img.rgba);
    write_raw(mode, phase.name, role, "upload", raw);
    println!(
        "R79_MATERIAL_UPLOAD_ROW mode={mode} phase={} role={role} materials={} calls={} offset={offset} bytes={} capacity={cap} extent={}x{} rgba_exact=true table_exact=true",
        phase.name,
        phase.active.max(1),
        calls.len(),
        raw.len(),
        extent[0],
        extent[1]
    );
}

fn portable_reject(r: &mut Renderer, f: &Frame, mode: &str) {
    let mut bad = f.clone();
    bad.clear[0] = f32::NAN;
    r79_start_material_uploads();
    assert!(matches!(
        r.render_to_rgba(&bad, SIZE, SIZE),
        Err(GpuError::Frame(_))
    ));
    assert!(r79_take_material_uploads().is_empty());
    r.check_errors().unwrap();
    println!("R79_MATERIAL_UPLOAD_PORTABLE mode={mode} typed_frame=true writes=0");
}

fn actual_backend_fault(r: &mut Renderer, mode: &str) {
    // Exact established R26 uncaptured malformed-WGSL validation method.
    r79_start_material_uploads();
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R79 consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
    assert!(r79_take_material_uploads().is_empty());
    println!(
        "R79_MATERIAL_UPLOAD_BACKEND mode={mode} real_callback=true consumed_once=true writes=0"
    );
}

#[test]
#[ignore = "requires native llvmpipe Vulkan Full1/Full4/Tier1"]
fn r79_actual_material_upload_dirty_rows() {
    let old = std::env::var_os("TRIA_R79_EXPECT_OLD_RED").is_some();
    let mut all_unresolved = 0;
    let mut raw = 0;
    for (mode, samples, tier1) in [("full1", 1, false), ("full4", 4, false), ("tier1", 1, true)] {
        let (mut f, mut draws) = fixture();
        let mut r = renderer(mode, samples, tier1, "candidate");
        let mut reference = renderer(mode, samples, tier1, "reference");
        let mut sim = Replay::default();
        let mut table = TableReplay::default();
        let mut edit_one = false;
        let mut scatter = false;
        let mut rotated = false;
        let mut unresolved = 0;
        let mut total_bytes = 0;
        let mut total_calls = 0;
        // What the queue was given, which for a texture can be two rectangles for one change.
        let mut queue_calls = [0, 0];
        let mut reference_bytes = 0;
        for phase in PHASES {
            match phase.name {
                "transform-only" => draws[10].set_model(model(10, -0.5)).unwrap(),
                "one-row-edit" => {
                    edit_one = true;
                    Arc::make_mut(&mut draws[512].material).base_color =
                        color(512, edit_one, scatter).map(|v| f32::from(v) / 255.0);
                }
                "scattered" => {
                    scatter = true;
                    for i in [0, 4095] {
                        Arc::make_mut(&mut draws[i].material).base_color =
                            color(i, edit_one, scatter).map(|v| f32::from(v) / 255.0);
                    }
                }
                "rotate" => rotated = true,
                "clear-cache" => r.clear_cache(),
                _ => {}
            }
            let mut active: Vec<usize> = (0..phase.active).collect();
            if rotated && !active.is_empty() {
                active.rotate_left(17);
            }
            f.draws = active.iter().map(|&i| draws[i].clone()).collect();
            if phase.name == "portable-recovery" {
                portable_reject(&mut r, &f, mode);
            }
            if phase.name == "backend-recovery" {
                actual_backend_fault(&mut r, mode);
            }
            let (img, calls) = render(&mut r, &f);
            reference.clear_cache();
            let (cold, ref_calls) = render(&mut reference, &f);
            queue_calls[0] += calls.len();
            queue_calls[1] += ref_calls.len();
            let (calls, ref_calls) = if tier1 {
                (joined(&calls), joined(&ref_calls))
            } else {
                (calls, ref_calls)
            };
            stats(&img, phase.active);
            stats(&cold, phase.active);
            let expected = expected_image(phase.active, edit_one, scatter);
            assert_eq!(img.rgba, expected);
            assert_eq!(cold.rgba, img.rgba);
            assert_eq!(ref_calls.len(), 1, "clear forces complete reference write");
            let ref_call = &ref_calls[0];
            let rows = phase.active.max(1);
            exact_table(&ref_call.bytes, &active, tier1, edit_one, scatter);
            // The WebGL2 table is a texture. The whole texture rows (2048 texels of 16 bytes)
            // around the changed records are written, so the wanted span is widened to them.
            let wanted_end = phase.wanted_offset + phase.wanted_rows * ROW;
            let (desired, desired_offset) = if tier1 {
                let top = phase.wanted_offset / TABLE_ROW * TABLE_ROW;
                (
                    if phase.wanted_rows == 0 {
                        0
                    } else {
                        wanted_end - top
                    },
                    top as u64,
                )
            } else {
                (phase.wanted_rows * ROW, phase.wanted_offset as u64)
            };
            let (cap, ref_cap) = if tier1 {
                assert_eq!((ref_call.offset, ref_call.bytes.len()), (0, rows * ROW));
                table.write(&calls, ref_call.capacity);
                assert_eq!(&table.bytes[..rows * ROW], ref_call.bytes);
                (table.cap, ref_call.capacity)
            } else {
                let cap = storage_capacity(&r);
                let ref_cap = storage_capacity(&reference);
                assert_eq!(ref_call.bytes.len(), rows * ROW);
                assert_eq!(ref_call.offset, 0);
                sim.write(cap, &calls);
                assert_eq!(&sim.bytes[..rows * ROW], ref_call.bytes);
                (cap, ref_cap)
            };
            assert_eq!(cap, ref_cap);
            let expected_capacity = if matches!(
                phase.name,
                "cold"
                    | "warm"
                    | "transform-only"
                    | "one-row-edit"
                    | "warm-edit"
                    | "shrink"
                    | "regrow"
            ) {
                262_144
            } else {
                1_048_576
            };
            assert_eq!(cap, expected_capacity);
            let bytes = calls.first().map_or(0, |x| x.bytes.len());
            let off = calls.first().map_or(0, |x| x.offset);
            assert!(calls.len() <= 1);
            // The texture is written up to the last changed texel, not to the end of its record.
            let desired = if tier1 && desired != 0 && desired - bytes.min(desired) < ROW {
                bytes
            } else {
                desired
            };
            let differs = bytes != desired
                || off != desired_offset
                || calls.len() != usize::from(desired != 0);
            unresolved += u32::from(differs);
            if old && !tier1 {
                assert_eq!((calls.len(), off, bytes), (1, 0, rows * ROW));
                assert_eq!(calls[0].bytes, ref_call.bytes);
            } else {
                assert_eq!(
                    (calls.len(), off, bytes),
                    (usize::from(desired != 0), desired_offset, desired)
                );
            }
            total_bytes += bytes;
            total_calls += calls.len();
            reference_bytes += ref_call.bytes.len();
            row_trace(mode, phase, "candidate", cap, &calls, &img);
            row_trace(mode, phase, "reference", ref_cap, &ref_calls, &cold);
            raw += 4;
        }
        if tier1 {
            assert_eq!(unresolved, 0);
            // Before the texture had a mirror, every one of the 17 phases wrote it whole and
            // padded: 10,486,000 bytes.
            assert_eq!(total_calls, 10);
            assert_eq!(reference_bytes, 10_383_600);
            assert_eq!(total_bytes, 6_254_432);
            assert_eq!(queue_calls, [14, 24]);
        } else {
            assert_eq!(unresolved, if old { 9 } else { 0 });
            assert_eq!(total_bytes, if old { 10_383_600 } else { 6_205_920 });
            assert_eq!(total_calls, if old { 17 } else { 10 });
            assert_eq!(reference_bytes, 10_383_600);
        }
        all_unresolved += unresolved;
        println!(
            "R79_MATERIAL_UPLOAD_MODE mode={mode} phases=17 unresolved={unresolved} calls={total_calls} queue_calls={queue_calls:?} bytes={total_bytes} reference_bytes={reference_bytes} raw=68"
        );
    }
    assert_eq!(raw, 204);
    println!(
        "R79_MATERIAL_UPLOAD_DONE phase={} targets=18 unresolved={all_unresolved} healthy=33 raw={raw}",
        if old { "legacy" } else { "desired" }
    );
    assert_eq!(
        all_unresolved, 0,
        "R79 redundant full-tier material upload capability"
    );
}
