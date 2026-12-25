//! R50 same-binary test-only benchmark and exact CPU raster controls.
use super::*;
use std::{hint::black_box, sync::Arc, time::Instant};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_scene::{Node, Scene};

const BLACK: [u8; 4] = [0, 0, 0, 255];

// Baseline evidence had two historical routes; the specialized route is
// now also the public default. Keep the flag for timing-receipt provenance.
const PROTOTYPE_ACTIVE: bool = true;

fn eligible(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && m.is_unlit()
        && m.alpha_cutoff.is_none()
        && !m.transparent()
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
}

struct Case {
    name: &'static str,
    frame: Frame,
    expected_eligible: usize,
}

fn base() -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.4; 3];
    f
}

fn material(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    }
}

fn mesh(positions: &[[f32; 3]], indices: Vec<u32>, colored: bool) -> MeshData {
    let mut m = MeshData::from_vertices(
        positions
            .iter()
            .enumerate()
            .map(|(i, &p)| Vertex {
                position: Vec3::from_array(p),
                normal: Vec3::Z,
                uv: [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]][i % 4],
            })
            .collect(),
        indices,
    )
    .unwrap();
    if colored {
        let colors = [
            [-0.125, 0.2, 0.8, -0.25],
            [1.25, 0.8, 0.25, 0.0],
            [0.125, 1.1, 0.5, 0.75],
            [0.9, 0.3, -0.125, 1.25],
        ];
        m.set_colors(Some((0..positions.len()).map(|i| colors[i % 4]).collect()))
            .unwrap();
    }
    m
}

fn quad(half: f32, z: f32, colored: bool) -> MeshData {
    mesh(
        &[
            [-half, -half, z],
            [half, -half, z],
            [half, half, z],
            [-half, half, z],
        ],
        vec![0, 1, 2, 0, 2, 3],
        colored,
    )
}

fn add(f: &mut Frame, s: &mut Scene, mesh: Arc<MeshData>, m: Arc<Material>, model: Mat4) -> usize {
    let node = s.add_root(Node::new("surface")).unwrap();
    let i = f.draws.len();
    f.draws.push(Draw::new(node, mesh, m, model).unwrap());
    i
}

fn fill() -> Case {
    let mut f = base();
    add(
        &mut f,
        &mut Scene::new(),
        Arc::new(quad(1.0, 0.4, true)),
        Arc::new(material([0.6, 0.85, 0.7, 1.0])),
        Mat4::IDENTITY,
    );
    Case {
        name: "fill",
        frame: f,
        expected_eligible: 1,
    }
}

fn plain() -> Case {
    let mut f = base();
    add(
        &mut f,
        &mut Scene::new(),
        Arc::new(quad(0.78, 0.5, false)),
        Arc::new(Material {
            shading_model: ShadingModel::Unlit,
            base_color: [0.25, 0.55, 0.85, 1.0],
            ..Default::default()
        }),
        Mat4::IDENTITY,
    );
    Case {
        name: "plain",
        frame: f,
        expected_eligible: 1,
    }
}

fn clipped() -> Case {
    let p = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 10.0).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    add(
        &mut f,
        &mut Scene::new(),
        Arc::new(mesh(
            &[[-2.0, -0.7, -1.0], [1.3, -0.6, -2.0], [0.0, 0.9, -0.05]],
            vec![0, 1, 2],
            true,
        )),
        Arc::new(Material {
            double_sided: true,
            ..material([0.55, 0.9, 0.75, 1.0])
        }),
        Mat4::IDENTITY,
    );
    Case {
        name: "clipped",
        frame: f,
        expected_eligible: 1,
    }
}

fn posed() -> Case {
    let mut f = base();
    f.skin_palettes.push(crate::SkinPalette {
        matrices: vec![Mat4::from_translation(Vec3::new(0.125, 0.0, 0.0))],
    });
    let m = quad(0.55, 0.5, true)
        .with_skinning(vec![[0; 4]; 4], vec![[1.0, 0.0, 0.0, 0.0]; 4])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.0, 0.25, 0.0]; 4],
            ..Default::default()
        }])
        .unwrap();
    let i = add(
        &mut f,
        &mut Scene::new(),
        Arc::new(m),
        Arc::new(material([0.6, 0.8, 0.95, 1.0])),
        Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)),
    );
    f.draws[i].skin_index = Some(0);
    f.draws[i].morph_weights = vec![0.5];
    Case {
        name: "posed_reflected",
        frame: f,
        expected_eligible: 1,
    }
}

fn layers() -> Case {
    let mut f = base();
    let mut s = Scene::new();
    let q = Arc::new(quad(0.8, 0.4, false));
    add(
        &mut f,
        &mut s,
        q.clone(),
        Arc::new(material([1.0, 0.0, 0.0, 1.0])),
        Mat4::IDENTITY,
    );
    // Equal opaque depth: this blue draw must not overwrite the first red.
    add(
        &mut f,
        &mut s,
        q.clone(),
        Arc::new(material([0.0, 0.0, 1.0, 1.0])),
        Mat4::IDENTITY,
    );
    // Lower depth and a partial coverage mask exercise the generic fallback.
    add(
        &mut f,
        &mut s,
        Arc::new(quad(0.45, 0.2, true)),
        Arc::new(Material {
            alpha_cutoff: Some(0.5),
            ..material([0.0, 1.0, 0.0, 1.0])
        }),
        Mat4::IDENTITY,
    );
    // A broad, later blend in front; depth is intentionally not written.
    add(
        &mut f,
        &mut s,
        Arc::new(quad(0.25, 0.1, false)),
        Arc::new(Material {
            blend: true,
            ..material([0.9, 0.9, 0.9, 0.5])
        }),
        Mat4::IDENTITY,
    );
    Case {
        name: "depth_tie_mask_blend",
        frame: f,
        expected_eligible: 2,
    }
}

fn fallback() -> Case {
    let mut f = base();
    let mut s = Scene::new();
    let q = Arc::new(quad(0.26, 0.4, false));
    let tex = Arc::new(Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 255, 128]).unwrap());
    let mats = [
        Material {
            base_color: [0.6, 0.7, 0.8, 1.0],
            ..Default::default()
        },
        Material {
            texture: Some(tex.clone()),
            ..material([1.0; 4])
        },
        Material {
            alpha_cutoff: Some(0.0),
            ..material([0.8, 0.3, 0.2, 1.0])
        },
        Material {
            blend: true,
            ..material([0.2, 0.9, 0.3, 0.5])
        },
        Material {
            transmission: 0.5,
            ..material([0.8, 0.6, 0.2, 1.0])
        },
        Material {
            normal_texture: Some(tex),
            normal_scale: 0.0,
            ..material([0.6, 0.4, 0.9, 1.0])
        },
    ];
    for (i, m) in mats.into_iter().enumerate() {
        let x = (i % 3) as f32 * 0.65 - 0.65;
        let y = (i / 3) as f32 * 0.65 - 0.325;
        add(
            &mut f,
            &mut s,
            q.clone(),
            Arc::new(m),
            Mat4::from_translation(Vec3::new(x, y, 0.0)),
        );
    }
    // Styled point/sprite is also unlit but is not mesh triangle shading.
    let point = Arc::new(
        MeshData::from_vertices_with_topology(
            vec![Vertex {
                position: Vec3::new(0.0, 0.85, 0.2),
                normal: Vec3::Z,
                uv: [0.0; 2],
            }],
            vec![0],
            Topology::PointList,
        )
        .unwrap(),
    );
    add(
        &mut f,
        &mut s,
        point,
        Arc::new(Material {
            point: Some(crate::PointStyle {
                size: [8.0; 2],
                units: crate::SizeUnit::Pixels,
                ..Default::default()
            }),
            ..material([1.0, 1.0, 0.0, 1.0])
        }),
        Mat4::IDENTITY,
    );
    Case {
        name: "generic_fallbacks",
        frame: f,
        expected_eligible: 0,
    }
}

fn many() -> Case {
    let mut f = base();
    let mut s = Scene::new();
    let q = Arc::new(quad(0.026, 0.5, true));
    let m = Arc::new(material([0.7, 0.85, 0.6, 1.0]));
    for y in 0..32 {
        for x in 0..32 {
            let at = Vec3::new(
                (x as f32 + 0.5) / 16.0 - 1.0,
                (y as f32 + 0.5) / 16.0 - 1.0,
                0.0,
            );
            add(
                &mut f,
                &mut s,
                q.clone(),
                m.clone(),
                Mat4::from_translation(at),
            );
        }
    }
    Case {
        name: "many_glyphs",
        frame: f,
        expected_eligible: 1024,
    }
}

fn mixed() -> Case {
    let mut c = fill();
    c.name = "mixed_lit";
    let q = Arc::new(quad(0.65, 0.2, false));
    add(
        &mut c.frame,
        &mut Scene::new(),
        q,
        Arc::new(Material {
            base_color: [0.5, 0.7, 0.9, 1.0],
            ..Default::default()
        }),
        Mat4::IDENTITY,
    );
    c
}

fn shadow_selection() -> Case {
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 20.0).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.05; 3];
    f.sun = crate::Sun {
        direction: Vec3::new(0.8, 0.2, 1.0),
        color: [2.0; 3],
    };
    f.lights.sun = Some(f.sun);
    f.csm = Some(CsmSettings {
        resolution: 128,
        cascade_count: 1,
        max_distance: 10.0,
        ..Default::default()
    });
    let mut s = Scene::new();
    add(
        &mut f,
        &mut s,
        Arc::new(quad(1.8, 0.0, false)),
        Arc::new(Material {
            base_color: [0.8, 0.8, 0.8, 1.0],
            roughness: 1.0,
            ..Default::default()
        }),
        Mat4::IDENTITY,
    );
    let i = add(
        &mut f,
        &mut s,
        Arc::new(quad(0.38, 0.75, false)),
        Arc::new(material([0.9, 0.1, 0.15, 1.0])),
        Mat4::IDENTITY,
    );
    f.draws[i].selected = true;
    assert!(f.has_outline());
    Case {
        name: "shadow_selection",
        frame: f,
        expected_eligible: 1,
    }
}

fn shadow_selection_witness(case: &Case, size: [u32; 2]) {
    let enabled = render::<false>(case, size, 1);
    let mut no_outline = Case {
        name: "shadow_only",
        frame: case.frame.clone(),
        expected_eligible: 1,
    };
    for draw in &mut no_outline.frame.draws {
        draw.selected = false;
    }
    let shadow_only = render::<false>(&no_outline, size, 1);
    let mut no_shadow = no_outline;
    no_shadow.frame.csm = None;
    let no_effects = render::<false>(&no_shadow, size, 1);
    let diffs = |a: &SoftwareFramebuffer, b: &SoftwareFramebuffer| {
        a.pixels()
            .iter()
            .zip(b.pixels())
            .filter(|(a, b)| a != b)
            .count()
    };
    let selection = diffs(&enabled, &shadow_only);
    let shadows = diffs(&shadow_only, &no_effects);
    assert!(
        selection > 8 && shadows > 8,
        "nonvacuous selection={selection}, shadows={shadows}"
    );
    assert_eq!(enabled.depth(), shadow_only.depth());
    assert_eq!(shadow_only.depth(), no_effects.depth());
    println!(
        "R50_CPU_UNLIT_EFFECTS selection_diff={selection} shadow_diff={shadows} depth_exact=true"
    );
}

fn digest(fb: &SoftwareFramebuffer) -> (usize, u64, u64) {
    let mut rgba = 0xcbf29ce484222325_u64;
    let mut dep = rgba;
    let mut coverage = 0;
    for &v in fb.rgba8() {
        rgba = (rgba ^ u64::from(v)).wrapping_mul(0x100000001b3);
    }
    for &v in fb.depth() {
        dep = (dep ^ u64::from(v.to_bits())).wrapping_mul(0x100000001b3);
        coverage += usize::from(v < 1.0);
    }
    (coverage, rgba, dep)
}

fn render<const ROUTE: bool>(case: &Case, size: [u32; 2], workers: usize) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    fb.render_with_workers_impl::<ROUTE>(&case.frame, workers)
        .unwrap();
    fb
}

fn check(case: &Case, size: [u32; 2], workers: usize) -> (usize, u64, u64) {
    for draw in &case.frame.draws {
        assert_eq!(
            plain_unlit_triangle(draw),
            eligible(draw),
            "actual predicate {}",
            case.name
        );
    }
    let n = case.frame.draws.iter().filter(|d| eligible(d)).count();
    assert_eq!(n, case.expected_eligible, "eligibility {}", case.name);
    let a = render::<false>(case, size, workers);
    let b = render::<true>(case, size, workers);
    let mut public = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    public.render_with_workers(&case.frame, workers).unwrap();
    assert_eq!(public, a, "public default exact {} {workers}", case.name);
    let result = digest(&a);
    assert!(
        result.0 > 8 && a.pixels().iter().any(|&p| p != BLACK),
        "nonblank {}",
        case.name
    );
    assert_eq!(a.pixels(), b.pixels(), "RGBA {} {workers}", case.name);
    assert_eq!(a.depth(), b.depth(), "depth {} {workers}", case.name);
    let normal = render::<false>(case, size, 1);
    assert_eq!(a, normal, "worker determinism {} {workers}", case.name);
    println!(
        "R50_CPU_UNLIT_CONTROL case={} workers={workers} size={}x{} eligible={n} draws={} tris={} coverage={} rgba={:016x} depth={:016x} exact=true prototype={PROTOTYPE_ACTIVE}",
        case.name,
        size[0],
        size[1],
        case.frame.draws.len(),
        case.frame
            .draws
            .iter()
            .map(|d| d.mesh.triangle_count())
            .sum::<usize>(),
        result.0,
        result.1,
        result.2
    );
    println!(
        "R50_CPU_UNLIT_PUBLIC case={} workers={workers} size={}x{} exact=true",
        case.name, size[0], size[1]
    );
    result
}

#[test]
fn r50_cpu_unlit_predicate_rejects_nonopaque_and_each_map_slot() {
    let case = plain();
    let mut draw = case.frame.draws[0].clone();
    let material = (*draw.material).clone();
    let tex = Arc::new(Texture::new(1, 1, vec![128, 192, 255, 255]).unwrap());
    assert!(plain_unlit_triangle(&draw));
    for m in [
        Material {
            texture: Some(tex.clone()),
            ..material.clone()
        },
        Material {
            normal_texture: Some(tex.clone()),
            ..material.clone()
        },
        Material {
            metallic_roughness_texture: Some(tex.clone()),
            ..material.clone()
        },
        Material {
            occlusion_texture: Some(tex.clone()),
            ..material.clone()
        },
        Material {
            emissive_texture: Some(tex.clone()),
            ..material.clone()
        },
        Material {
            matcap_texture: Some(tex),
            ..material.clone()
        },
        Material {
            alpha_cutoff: Some(0.0),
            ..material.clone()
        },
        Material {
            alpha_cutoff: Some(0.5),
            ..material.clone()
        },
        Material {
            base_color: [0.9, 0.8, 0.7, 0.5],
            ..material.clone()
        },
        Material {
            blend: true,
            ..material.clone()
        },
        Material {
            transmission: 0.5,
            ..material.clone()
        },
        Material {
            shading_model: ShadingModel::Standard,
            ..material.clone()
        },
    ] {
        draw.material = Arc::new(m);
        assert!(!plain_unlit_triangle(&draw));
    }
    println!("R50_CPU_UNLIT_PREDICATE eligible=1 excluded=12");
}

#[test]
fn r50_cpu_unlit_same_path_controls() {
    for case in [
        fill(),
        plain(),
        clipped(),
        posed(),
        layers(),
        fallback(),
        many(),
        mixed(),
        shadow_selection(),
    ] {
        for workers in [1, 4] {
            check(&case, [129, 73], workers);
        }
        if case.name == "shadow_selection" {
            shadow_selection_witness(&case, [129, 73]);
        }
    }
}

fn time_batch<const ROUTE: bool>(
    fb: &mut SoftwareFramebuffer,
    case: &Case,
    reps: u32,
    d: (usize, u64, u64),
) -> u128 {
    let start = Instant::now();
    for _ in 0..reps {
        fb.render_with_workers_impl::<ROUTE>(black_box(&case.frame), 1)
            .unwrap();
        black_box(fb.pixels());
    }
    let ns = start.elapsed().as_nanos() / u128::from(reps);
    assert_eq!(digest(fb), d, "timed image {}", case.name);
    ns
}

#[test]
#[ignore = "opt-in native release timing; no timing assertion"]
fn r50_cpu_unlit_full_render_paired() {
    for (case, size, reps) in [
        (fill(), [320, 180], 8),
        (fill(), [640, 360], 4),
        (fill(), [1024, 576], 2),
        (many(), [640, 360], 3),
        (mixed(), [640, 360], 2),
        (fallback(), [640, 360], 3),
    ] {
        let d = check(&case, size, 1);
        let mut a = render::<false>(&case, size, 1);
        let mut b = render::<true>(&case, size, 1);
        for _ in 0..2 {
            time_batch::<false>(&mut a, &case, 1, d);
            time_batch::<true>(&mut b, &case, 1, d);
        }
        for block in 0..12 {
            let order = if block % 2 == 0 {
                [false, true, true, false]
            } else {
                [true, false, false, true]
            };
            for (slot, route) in order.into_iter().enumerate() {
                let ns = if route {
                    time_batch::<true>(&mut b, &case, reps, d)
                } else {
                    time_batch::<false>(&mut a, &case, reps, d)
                };
                println!(
                    "R50_CPU_UNLIT_TIMING case={} size={}x{} block={block} slot={slot} route={} reps={reps} ns={ns} prototype={PROTOTYPE_ACTIVE}",
                    case.name,
                    size[0],
                    size[1],
                    if route { "candidate" } else { "generic" }
                );
            }
        }
    }
}
