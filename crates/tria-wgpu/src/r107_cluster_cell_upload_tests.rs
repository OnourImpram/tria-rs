//! R107 frozen actual clustered-light cell queue packet witness (test only).
use super::*;
use crate::RenderedImage;
use crate::cache::{R87ClusterUpload, r87_start_cluster_uploads, r87_take_cluster_uploads};
use std::{cell::Cell, path::PathBuf};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, NodeShadows, PointLight, ToneMapMode};
use tria_scene::{Node, Scene};

const W: u32 = 64;
const H: u32 = 64;
const CELLS: u32 = 16 * 9 * 16;
const ABORT: &str = "R107 one-shot abort after actual cell upload";
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];

#[derive(Clone, Copy)]
struct Phase {
    name: &'static str,
    count: u32,
    green: bool,
    jitter: u32,
    camera: u32,
    focal: u32,
    cell_write: bool,
    index_write: bool,
}
const PHASES: [Phase; 25] = [
    Phase {
        name: "cold-empty",
        count: 0,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "repeat-empty",
        count: 0,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "warm",
        count: 2,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "repeat",
        count: 2,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "recolor",
        count: 2,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "jitter-on",
        count: 2,
        green: true,
        jitter: 1,
        camera: 0,
        focal: 1,
        cell_write: true,
        index_write: false,
    },
    Phase {
        name: "jitter-change",
        count: 2,
        green: true,
        jitter: 2,
        camera: 0,
        focal: 1,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "camera-query",
        count: 2,
        green: true,
        jitter: 2,
        camera: 1,
        focal: 1,
        cell_write: true,
        index_write: false,
    },
    Phase {
        name: "camera-repeat",
        count: 2,
        green: true,
        jitter: 2,
        camera: 1,
        focal: 1,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "projection-query",
        count: 2,
        green: true,
        jitter: 2,
        camera: 1,
        focal: 2,
        cell_write: true,
        index_write: false,
    },
    Phase {
        name: "jitter-reset",
        count: 2,
        green: true,
        jitter: 0,
        camera: 1,
        focal: 2,
        cell_write: true,
        index_write: false,
    },
    Phase {
        name: "camera-no-query",
        count: 2,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "cull-dim",
        count: 1,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "repeat-cull",
        count: 1,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "clear",
        count: 1,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "typed-abort",
        count: 2,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "typed-recovery",
        count: 2,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "typed-repeat",
        count: 2,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "backend-abort",
        count: 1,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "backend-recovery",
        count: 1,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "portable-recovery",
        count: 1,
        green: true,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "shrink-empty",
        count: 0,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "repeat-shrink",
        count: 0,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 2,
        cell_write: false,
        index_write: false,
    },
    Phase {
        name: "regrow",
        count: 2,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: true,
        index_write: true,
    },
    Phase {
        name: "final-repeat",
        count: 2,
        green: false,
        jitter: 0,
        camera: 0,
        focal: 1,
        cell_write: false,
        index_write: false,
    },
];
const TIER: [usize; 12] = [0, 1, 2, 3, 4, 5, 6, 7, 9, 12, 21, 23];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Fault {
    None,
    Typed,
    Backend,
}
thread_local! { static FAULT:Cell<Fault>=const{Cell::new(Fault::None)}; }
pub(super) fn after_cache_update(r: &mut Renderer) -> Result<(), GpuError> {
    match FAULT.with(|v| v.replace(Fault::None)) {
        Fault::None => Ok(()),
        Fault::Typed => Err(GpuError::InvalidFrame(ABORT)),
        Fault::Backend => {
            let _invalid = r
                .device()
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("R107 actual consumed fault after cell write"),
                    source: wgpu::ShaderSource::Wgsl("invalid WGSL !!!".into()),
                });
            let _ = r.device().poll(wgpu::Maintain::Wait);
            r.check_frame_errors().map(|_| ())
        }
    }
}
fn authored(p: Phase) -> Frame {
    // Exact dyadic canonical RH ZO perspective, near=1 far=9, f=1 or 2.
    let f0 = p.focal as f32;
    let x = p.camera as f32 * 0.25;
    let projection = Mat4::from_cols([
        f0, 0., 0., 0., 0., f0, 0., 0., 0., 0., -1.125, -1., 0., 0., -1.125, 0.,
    ]);
    let view = Mat4::from_translation(Vec3::new(x, 0., 0.));
    let mut f = Frame::new_with_camera(view, projection, Vec3::new(-x, 0., 0.));
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    let mesh = Arc::new(
        MeshData::from_vertices(
            [[-8., -8.], [8., -8.], [8., 8.], [-8., 8.]]
                .into_iter()
                .map(|[x, y]| Vertex {
                    position: Vec3::new(x, y, -4.),
                    normal: Vec3::Z,
                    uv: [0.; 2],
                })
                .collect(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    );
    let mut scene = Scene::new();
    let node = scene
        .add_root(Node::new("R107 fullscreen lit cell witness"))
        .unwrap();
    f.draws.push(
        Draw::new(
            node,
            mesh,
            Arc::new(Material {
                base_color: [1.; 4],
                metallic: 0.,
                specular: 0.,
                ior: 1.,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        }),
    );
    if p.count != 0 {
        f.lights.points = (0..2)
            .map(|i| {
                let bright = i == 1;
                let omitted = i == 0 && p.count == 1;
                PointLight {
                    position: Vec3::new(0., 0., if omitted { -1000. } else { -1. }),
                    color: if bright {
                        if p.green { [0., 1., 0.] } else { [1., 0., 0.] }
                    } else {
                        [0.; 3]
                    },
                    intensity: if bright { 1024. } else { 0. },
                    range: if omitted { 1. } else { 128. },
                }
            })
            .collect();
    }
    if p.jitter != 0 {
        f.apply_subpixel_jitter(if p.jitter == 1 {
            [0.0625, 0.]
        } else {
            [-0.03125, 0.015625]
        })
        .unwrap();
    }
    f.validate().unwrap();
    f
}
// Independently closed form: broad light spheres cover all 2304 cells; the
// dark light is either fully present or beyond far=9 and only bright ID1 remains.
// Stable query rows are explicit represented unjittered clip rows, not Prepared.
fn words(dst: &mut Vec<u8>, values: impl IntoIterator<Item = u32>, tier: bool) {
    for n in values {
        dst.extend(if tier {
            (n as f32).to_le_bytes()
        } else {
            n.to_le_bytes()
        });
    }
}
fn floats(dst: &mut Vec<u8>, values: impl IntoIterator<Item = f32>) {
    for n in values {
        dst.extend(n.to_le_bytes());
    }
}
fn packets(p: Phase, tier: bool) -> [Vec<u8>; 3] {
    let (mut lights, mut cells, mut indices) = (Vec::new(), Vec::new(), Vec::new());
    if p.count == 0 {
        lights.resize(64, 0);
        cells.resize(if tier { 16 } else { 8 }, 0);
        indices.resize(if tier { 16 } else { 4 }, 0);
        return [lights, cells, indices];
    }
    for i in 0..2 {
        let bright = i == 1;
        let omitted = i == 0 && p.count == 1;
        let c = if bright {
            if p.green { [0., 1., 0.] } else { [1., 0., 0.] }
        } else {
            [0.; 3]
        };
        floats(
            &mut lights,
            [
                0.,
                0.,
                if omitted { -1000. } else { -1. },
                1.,
                c[0],
                c[1],
                c[2],
                if bright { 1024. } else { 0. },
                0.,
                -1.,
                0.,
                if omitted { 1. } else { 128. },
                1.,
                0.,
                0.,
                0.,
            ],
        );
    }
    for i in 0..CELLS {
        words(&mut cells, [i * p.count, p.count], tier);
        words(&mut indices, (2 - p.count)..2, tier);
    }
    if p.jitter != 0 {
        let f = p.focal as f32;
        let x = p.camera as f32 * 0.25;
        floats(
            &mut cells,
            [f, 0., 0., f * x, 0., f, 0., 0., 0., 0., -1., 0.],
        );
    }
    [lights, cells, indices]
}
fn renderer(mode: &str, role: &str, samples: u32, tier: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    let a = r.adapter_info();
    assert_eq!(
        (a.backend, a.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(a.name.to_lowercase().contains("llvmpipe"));
    assert_eq!(
        r.tier(),
        if tier {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), TextureFormat::Rgba16Float);
    assert_eq!(r.format(), TextureFormat::Rgba8UnormSrgb);
    println!("R107_CELL_ADAPTER mode={mode} role={role} tier1={tier} samples={samples} {a:?}");
    r
}
fn observed(
    r: &mut Renderer,
    f: &Frame,
) -> (Result<RenderedImage, GpuError>, Vec<R87ClusterUpload>) {
    r87_start_cluster_uploads();
    let result = r.render_to_rgba(f, W, H);
    (result, r87_take_cluster_uploads())
}
fn image_check(im: &RenderedImage, p: Phase) {
    assert_eq!((im.width, im.height), (W, H));
    assert_eq!(
        (
            im.stats.instances,
            im.stats.triangles,
            im.stats.color_draws,
            im.stats.shadow_draws
        ),
        (1, 2, 1, 0)
    );
    let pixel = if p.count == 0 {
        BLACK
    } else if p.green {
        GREEN
    } else {
        RED
    };
    assert_eq!(
        im.rgba,
        pixel.repeat((W * H) as usize),
        "analytic lit frame {}",
        p.name
    );
}
fn raw(mode: &str, phase: &str, role: &str, kind: &str, bytes: &[u8]) {
    let dir = PathBuf::from(std::env::var_os("TRIA_R107_CLUSTER_CELL_RAW").expect("raw directory"));
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join(format!("{mode}-{phase}-{role}.{kind}"));
    assert!(!path.exists());
    std::fs::write(path, bytes).unwrap();
}
#[derive(Default)]
struct Replay {
    cell: Vec<u8>,
    index: Vec<u8>,
    grown: bool,
}
// Keep the frozen witness inputs explicit: mode, phase, role, tier and history.
#[allow(clippy::too_many_arguments)]
fn record(
    mode: &str,
    p: Phase,
    role: &str,
    tier: bool,
    old: bool,
    calls: &[R87ClusterUpload],
    im: Option<&RenderedImage>,
    replay: &mut Replay,
) -> (usize, usize) {
    let reference = role == "reference";
    let want_cell = old || tier || reference || p.cell_write;
    let want_index = tier || reference || p.index_write;
    let expected = packets(p, tier);
    replay.grown |= p.count != 0;
    let mut names = vec!["lights"];
    if want_cell {
        names.push("cells");
    }
    if want_index {
        names.push("indices");
    }
    assert_eq!(
        calls.iter().map(|c| c.slot).collect::<Vec<_>>(),
        names,
        "queue order {mode}/{}",
        p.name
    );
    let mut sizes = [0; 3];
    let mut caps = [0; 3];
    for (i, slot) in ["lights", "cells", "indices"].into_iter().enumerate() {
        let c = calls.iter().find(|x| x.slot == slot);
        let empty = vec![];
        let bytes = if let Some(c) = c {
            assert_eq!(c.offset, 0);
            assert_eq!(
                c.bytes, expected[i],
                "actual {mode}/{} {slot} bytes",
                p.name
            );
            let cap = if i == 0 {
                if tier { 256 } else { 1024 }
            } else if replay.grown {
                32768
            } else if tier {
                256
            } else {
                1024
            };
            assert_eq!(c.capacity, cap);
            assert_eq!(
                c.extent,
                if tier {
                    [(c.bytes.len() / 16) as u32, 1]
                } else {
                    [0, 0]
                }
            );
            sizes[i] = c.bytes.len();
            caps[i] = c.capacity;
            if i == 1 {
                replay.cell.clone_from(&c.bytes);
            }
            if i == 2 {
                replay.index.clone_from(&c.bytes);
            }
            &c.bytes
        } else {
            &empty
        };
        raw(mode, p.name, role, slot, bytes);
    }
    assert_eq!(
        replay.cell, expected[1],
        "active cell packet from actual writes"
    );
    assert_eq!(
        replay.index, expected[2],
        "active index packet from actual writes"
    );
    if let Some(im) = im {
        image_check(im, p);
        raw(mode, p.name, role, "rgba", &im.rgba);
    }
    println!(
        "R107_CELL_ROW mode={mode} phase={} role={role} cell_calls={} cell_bytes={} cell_capacity={} index_calls={} index_bytes={} index_capacity={} lights_bytes={} lights_capacity={} image={} exact=true",
        p.name,
        usize::from(want_cell),
        sizes[1],
        caps[1],
        usize::from(want_index),
        sizes[2],
        caps[2],
        sizes[0],
        caps[0],
        im.is_some()
    );
    (usize::from(want_cell), sizes[1])
}
fn actual_mode(mode: &str, samples: u32, old: bool) {
    let mut r = renderer(mode, "candidate", samples, false);
    let mut cold = renderer(mode, "reference", samples, false);
    let mut live = Replay::default();
    let mut reference = Replay::default();
    let (mut writes, mut bytes, mut red) = (0, 0, 0);
    for p in PHASES {
        let f = authored(p);
        if p.name == "clear" {
            r.clear_cache();
        }
        if p.name == "portable-recovery" {
            let mut bad = f.clone();
            bad.clear[0] = f32::NAN;
            let (result, c) = observed(&mut r, &bad);
            assert!(matches!(result, Err(GpuError::Frame(_))));
            assert!(c.is_empty());
            r.check_errors().unwrap();
            for slot in ["lights", "cells", "indices"] {
                raw(mode, "portable-denial", "candidate", slot, &[]);
            }
            println!("R107_CELL_PORTABLE mode={mode} typed_frame=true writes=0");
        }
        let fault = match p.name {
            "typed-abort" => Fault::Typed,
            "backend-abort" => Fault::Backend,
            _ => Fault::None,
        };
        if fault != Fault::None {
            FAULT.with(|v| assert!(v.replace(fault) == Fault::None));
        }
        let (result, c) = observed(&mut r, &f);
        let im = if fault == Fault::None {
            Some(result.unwrap())
        } else {
            assert!(if fault == Fault::Typed {
                matches!(result, Err(GpuError::InvalidFrame(ABORT)))
            } else {
                matches!(result, Err(GpuError::Backend(_)))
            });
            assert!(FAULT.with(Cell::get) == Fault::None);
            println!(
                "R107_CELL_ABORT mode={mode} phase={} typed={} backend={} consumed_once=true",
                p.name,
                fault == Fault::Typed,
                fault == Fault::Backend
            );
            None
        };
        r.check_errors().unwrap();
        cold.clear_cache();
        let (res, cref) = observed(&mut cold, &f);
        let cim = res.unwrap();
        cold.check_errors().unwrap();
        if let Some(im) = &im {
            assert_eq!(im.rgba, cim.rgba, "candidate vs cold {}", p.name);
        }
        let (n, len) = record(mode, p, "candidate", false, old, &c, im.as_ref(), &mut live);
        record(
            mode,
            p,
            "reference",
            false,
            old,
            &cref,
            Some(&cim),
            &mut reference,
        );
        writes += n;
        bytes += len;
        red += usize::from(n != usize::from(p.cell_write));
    }
    assert_eq!(
        (writes, bytes, red),
        if old {
            (25, 387344, 11)
        } else {
            (14, 221344, 0)
        }
    );
    println!(
        "R107_CELL_MODE mode={mode} phases=25 calls={writes} bytes={bytes} reference_bytes=387344 red={red} raw=201"
    );
}
#[test]
#[ignore = "requires actual native software Vulkan Full1 and negotiated Full4"]
fn r107_actual_cluster_cell_uploads() {
    let old = std::env::var_os("TRIA_R107_EXPECT_OLD_RED").is_some();
    actual_mode("full1", 1, old);
    actual_mode("full4", 4, old);
    let mut r = renderer("tier1", "control", 1, true);
    let mut replay = Replay::default();
    for idx in TIER {
        let p = PHASES[idx];
        let f = authored(p);
        let (res, c) = observed(&mut r, &f);
        let im = res.unwrap();
        r.check_errors().unwrap();
        record("tier1", p, "control", true, old, &c, Some(&im), &mut replay);
    }
    println!(
        "R107_CELL_DONE phase={} targets=22 red={} raw=450",
        if old { "legacy" } else { "desired" },
        if old { 22 } else { 0 }
    );
}
