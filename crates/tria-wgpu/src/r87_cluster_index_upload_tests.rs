//! Actual immutable-cluster packet write witness. Test-only, no public counter.
use super::*;
use crate::cache::{R87ClusterUpload, r87_start_cluster_uploads, r87_take_cluster_uploads};
use std::path::PathBuf;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, NodeShadows, PointLight, ToneMapMode};
use tria_scene::{Node, Scene};

const CELLS: u32 = 16 * 9 * 16;
const LIGHTS: u32 = 128;
const CAP: u64 = 2_097_152;
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];

#[derive(Clone, Copy)]
struct Phase {
    name: &'static str,
    first: u32,
    empty: bool,
    green: bool,
    jitter: bool,
    size: [u32; 2],
    fresh_index: bool,
}
const BASE: Phase = Phase {
    name: "cold",
    first: 0,
    empty: false,
    green: false,
    jitter: false,
    size: [64, 64],
    fresh_index: true,
};
const GREEN_PHASE: Phase = Phase {
    name: "recolor",
    green: true,
    fresh_index: false,
    ..BASE
};
const CULL: Phase = Phase {
    name: "cull-zero",
    first: 1,
    fresh_index: true,
    ..GREEN_PHASE
};
const RESTORE: Phase = Phase {
    name: "restore-membership",
    fresh_index: true,
    ..GREEN_PHASE
};
const RESIZE: Phase = Phase {
    name: "resize",
    size: [96, 64],
    fresh_index: false,
    ..RESTORE
};
const PHASES: [Phase; 13] = [
    BASE,
    Phase {
        name: "repeat",
        fresh_index: false,
        ..BASE
    },
    GREEN_PHASE,
    Phase {
        name: "jitter",
        jitter: true,
        ..GREEN_PHASE
    },
    CULL,
    Phase {
        name: "repeat-cull",
        fresh_index: false,
        ..CULL
    },
    RESTORE,
    Phase {
        name: "empty",
        empty: true,
        green: false,
        ..RESTORE
    },
    Phase {
        name: "restore-lights",
        ..RESTORE
    },
    RESIZE,
    Phase {
        name: "clear-cache",
        fresh_index: true,
        ..RESIZE
    },
    Phase {
        name: "consumed-backend",
        fresh_index: true,
        ..RESIZE
    },
    Phase {
        name: "warm-after-fault-and-portable-denial",
        ..RESIZE
    },
];

fn fixture() -> Frame {
    // Literal finite symmetric RH ZO perspective f=1, near=1/far=9;
    // an oversized sheet covers every sample even for the dyadic jitter.
    let projection = Mat4::from_cols([
        1., 0., 0., 0., 0., 1., 0., 0., 0., 0., -1.125, -1., 0., 0., -1.125, 0.,
    ]);
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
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
        .add_root(Node::new("R87 full-screen lit membership witness"))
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
    f.validate().unwrap();
    f
}

fn authored(f: &Frame, phase: Phase) -> Frame {
    let mut f = f.clone();
    if !phase.empty {
        f.lights.points = (0..LIGHTS)
            .map(|i| {
                let bright = i == LIGHTS - 1;
                let omitted = phase.first == 1 && i == 0;
                PointLight {
                    position: Vec3::new(0., 0., if omitted { -1000. } else { -1. }),
                    color: if bright {
                        if phase.green {
                            [0., 1., 0.]
                        } else {
                            [1., 0., 0.]
                        }
                    } else {
                        [0.; 3]
                    },
                    intensity: if bright { 1024. } else { 0. },
                    range: if omitted { 1. } else { 128. },
                }
            })
            .collect();
    }
    if phase.jitter {
        f.apply_subpixel_jitter([0.0625, 0.]).unwrap();
    }
    f.validate().unwrap();
    f
}

fn append_words(dst: &mut Vec<u8>, values: impl IntoIterator<Item = u32>, tier1: bool) {
    for v in values {
        dst.extend(if tier1 {
            (v as f32).to_le_bytes()
        } else {
            v.to_le_bytes()
        });
    }
}
fn append_floats(dst: &mut Vec<u8>, values: impl IntoIterator<Item = f32>) {
    for v in values {
        dst.extend(v.to_le_bytes());
    }
}

// Closed-form complete packet oracle independent of Prepared/ClusterGrid.
// Broad bounds cover every [16,9,16] cell. Only original light zero can be
// strictly beyond far. Retain bright index127; its absence is visible.
fn packets(phase: Phase, tier1: bool) -> [Vec<u8>; 3] {
    let mut lights = Vec::new();
    let mut cells = Vec::new();
    let mut indices = Vec::new();
    if phase.empty {
        lights.resize(64, 0);
        cells.resize(if tier1 { 16 } else { 8 }, 0);
        indices.resize(if tier1 { 16 } else { 4 }, 0);
        return [lights, cells, indices];
    }
    for i in 0..LIGHTS {
        let bright = i == LIGHTS - 1;
        let omitted = phase.first == 1 && i == 0;
        let color = if bright {
            if phase.green {
                [0., 1., 0.]
            } else {
                [1., 0., 0.]
            }
        } else {
            [0.; 3]
        };
        append_floats(
            &mut lights,
            [
                0.,
                0.,
                if omitted { -1000. } else { -1. },
                1.,
                color[0],
                color[1],
                color[2],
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
    let count = LIGHTS - phase.first;
    for cell in 0..CELLS {
        append_words(&mut cells, [cell * count, count], tier1);
        append_words(&mut indices, phase.first..LIGHTS, tier1);
    }
    if phase.jitter {
        // Existing R65 stable clip query, rows0,1,3 of the literal
        // unjittered view-projection. Both data tiers preserve these bits.
        append_floats(
            &mut cells,
            [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., -1., 0.],
        );
    }
    if tier1 {
        // Rgba32Float index texels, full 2048-wide uploaded rows; req_h=36.
        // The partial last row uses zero padding, not light indices.
        indices.resize(2048 * 36 * 16, 0);
    }
    [lights, cells, indices]
}

fn expected_extent(slot: usize, bytes: usize, phase: Phase, tier1: bool) -> [u32; 2] {
    if !tier1 {
        [0, 0]
    } else if slot == 2 && !phase.empty {
        [2048, 36]
    } else {
        [(bytes / 16) as u32, 1]
    }
}

fn raw(mode: &str, phase: &str, name: &str, bytes: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R87_CLUSTER_RAW") {
        let dir = PathBuf::from(root).join(mode);
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join(format!("{phase}-{name}"));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}

fn real_fault(r: &Renderer) {
    let _module = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R87 actual consumed diagnostic"),
            source: wgpu::ShaderSource::Wgsl("invalid WGSL !!!".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}

fn actual_mode(mode: &str, samples: u32, tier1: bool, old: bool) {
    let mut r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier1,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    let adapter = r.adapter_info();
    if std::env::var_os("TRIA_R87_CLUSTER_RAW").is_some() {
        assert_eq!(
            (adapter.backend, adapter.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(adapter.name.to_lowercase().contains("llvmpipe"));
    }
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), TextureFormat::Rgba16Float);
    assert_eq!(r.format(), TextureFormat::Rgba8UnormSrgb);
    println!("R87_ADAPTER mode={mode} samples={samples} info={adapter:?}");
    let template = fixture();
    let mut last_packet = Vec::new();
    let mut last_cells = Vec::new();
    let mut count = 0usize;
    let mut total = 0usize;
    let mut cell_count = 0usize;
    let mut cell_total = 0usize;
    for phase in PHASES {
        if phase.name == "clear-cache" {
            r.clear_cache();
        }
        if phase.name == "consumed-backend" {
            real_fault(&r);
            println!("R87_FAULT mode={mode} consumed_backend=true");
        }
        let f = authored(&template, phase);
        if phase.name == "warm-after-fault-and-portable-denial" {
            let mut bad = f.clone();
            bad.clear[0] = f32::NAN;
            r87_start_cluster_uploads();
            assert!(matches!(
                r.render_to_rgba(&bad, phase.size[0], phase.size[1]),
                Err(GpuError::Frame(_))
            ));
            assert!(r87_take_cluster_uploads().is_empty());
            println!("R87_PORTABLE mode={mode} typed_frame=true cluster_writes=0");
        }
        r87_start_cluster_uploads();
        let img = r.render_to_rgba(&f, phase.size[0], phase.size[1]).unwrap();
        let calls = r87_take_cluster_uploads();
        let expected_index = old || tier1 || phase.fresh_index;
        // R107 only changes the auxiliary full-tier cell packet policy.
        // The historical R87 index oracle and lit membership controls remain.
        let expected_cell = tier1
            || matches!(
                phase.name,
                "cold"
                    | "jitter"
                    | "cull-zero"
                    | "restore-membership"
                    | "empty"
                    | "restore-lights"
                    | "clear-cache"
                    | "consumed-backend"
            );
        let mut slots = vec!["lights"];
        if expected_cell {
            slots.push("cells");
        }
        if expected_index {
            slots.push("indices");
        }
        assert_eq!(
            calls.len(),
            1 + usize::from(expected_cell) + usize::from(expected_index),
            "{mode}/{}",
            phase.name
        );
        assert_eq!(
            (
                img.stats.instances,
                img.stats.triangles,
                img.stats.color_draws,
                img.stats.shadow_draws
            ),
            (1, 2, 1, 0)
        );
        assert_eq!([img.width, img.height], phase.size);
        let pixel = if phase.empty {
            BLACK
        } else if phase.green {
            GREEN
        } else {
            RED
        };
        assert_eq!(
            img.rgba,
            pixel.repeat((img.width * img.height) as usize),
            "{mode}/{} whole lit image",
            phase.name
        );
        raw(mode, phase.name, "color.rgba", &img.rgba);
        let expected = packets(phase, tier1);
        let mut emitted = [0usize; 3];
        let mut capacities = [0u64; 3];
        let mut extents = [[0u32; 2]; 3];
        for (i, call) in calls.iter().enumerate() {
            let R87ClusterUpload {
                slot,
                capacity,
                offset,
                extent,
                bytes,
            } = call;
            assert_eq!(*slot, slots[i]);
            let i = match *slot {
                "lights" => 0,
                "cells" => 1,
                "indices" => 2,
                _ => unreachable!(),
            };
            assert_eq!(*offset, 0);
            assert_eq!(
                bytes, &expected[i],
                "{mode}/{} {slot} whole queue packet",
                phase.name
            );
            assert_eq!(*extent, expected_extent(i, bytes.len(), phase, tier1));
            assert!(bytes.len() as u64 <= *capacity);
            assert_eq!(
                *capacity,
                [8192, 32768, CAP][i],
                "{mode}/{} {slot} actual allocation capacity",
                phase.name
            );
            emitted[i] = bytes.len();
            capacities[i] = *capacity;
            extents[i] = *extent;
            raw(mode, phase.name, &format!("{slot}.upload"), bytes);
            if i == 1 {
                last_cells.clone_from(bytes);
            }
            if i == 2 {
                last_packet.clone_from(bytes);
            }
        }
        if !expected_cell {
            raw(mode, phase.name, "cells.upload", &[]);
        }
        if !expected_index {
            raw(mode, phase.name, "indices.upload", &[]);
        }
        assert_eq!(
            last_cells, expected[1],
            "{mode}/{} complete active cell packet from actual queue writes",
            phase.name
        );
        cell_count += usize::from(expected_cell);
        cell_total += emitted[1];
        assert_eq!(
            last_packet, expected[2],
            "{mode}/{} simulated active prefix from actual queue writes",
            phase.name
        );
        count += usize::from(expected_index);
        total += emitted[2];
        println!(
            "R87_ROW mode={mode} phase={} w={} h={} first={} empty={} jitter={} green={} index_calls={} light_bytes={} cell_bytes={} index_bytes={} light_capacity={} cell_capacity={} index_capacity={} light_extent={}x{} cell_extent={}x{} index_extent={}x{} exact=true",
            phase.name,
            phase.size[0],
            phase.size[1],
            phase.first,
            phase.empty,
            phase.jitter,
            phase.green,
            usize::from(expected_index),
            emitted[0],
            emitted[1],
            emitted[2],
            capacities[0],
            capacities[1],
            capacities[2],
            extents[0][0],
            extents[0][1],
            extents[1][0],
            extents[1][1],
            extents[2][0],
            extents[2][1]
        );
    }
    let want = if tier1 {
        (13, 14_155_792)
    } else if old {
        (13, 14_137_348)
    } else {
        (7, 7_068_676)
    };
    assert_eq!((count, total), want);
    assert_eq!(
        (cell_count, cell_total),
        if tier1 { (13, 221248) } else { (8, 129080) }
    );
    println!(
        "R87_MODE_TERMINAL mode={mode} phases=13 raw=52 writes={count} bytes={total} fault=1 portable=1"
    );
    println!(
        "R107_R87_CELL_MODE mode={mode} cell_calls={cell_count} cell_bytes={cell_total} active_cell_packets_exact=true"
    );
}

#[test]
#[ignore = "requires native actual Full1/Full4 and forced Tier1 GPU"]
fn r87_actual_cluster_index_upload_reuse() {
    // Prove a real active light can disappear if a changed descriptor points
    // at the old repeated 128-index pattern. Independent integer cell proof.
    for z in 0..16u32 {
        assert!((0..9u32).any(|y| (z * 144 + y * 16).is_multiple_of(128)));
    }
    let old = std::env::var_os("TRIA_R87_CLUSTER_EXPECT_OLD_RED").is_some();
    for (mode, samples, tier1) in [("full1", 1, false), ("full4", 4, false), ("tier1", 1, true)] {
        actual_mode(mode, samples, tier1, old);
    }
    println!(
        "R87_TERMINAL old_baseline={old} phases=39 raw=156 active_index_packets_exact=true colors_exact=true"
    );
    assert!(
        !old,
        "R87 observed old redundant complete cluster-index writes after all exact healthy controls"
    );
}
