//! Independent authored-pixel oracle for the CPU depth-of-field reduction.
use std::{path::PathBuf, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

#[derive(Clone, Copy)]
enum Shape {
    Column,
    Row,
    Pixel,
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    width: u32,
    height: u32,
    shape: Shape,
    odd: bool,
}

const CASES: [Case; 5] = [
    Case {
        name: "odd-column",
        width: 65,
        height: 128,
        shape: Shape::Column,
        odd: true,
    },
    Case {
        name: "odd-row",
        width: 128,
        height: 65,
        shape: Shape::Row,
        odd: true,
    },
    Case {
        name: "both-odd-pixel",
        width: 65,
        height: 65,
        shape: Shape::Pixel,
        odd: true,
    },
    Case {
        name: "even-column",
        width: 64,
        height: 128,
        shape: Shape::Column,
        odd: false,
    },
    Case {
        name: "even-row",
        width: 128,
        height: 64,
        shape: Shape::Row,
        odd: false,
    },
];

#[derive(Clone, Copy)]
enum Lens {
    Off,
    Zero,
    Blur,
}

fn quad(frame: &mut Frame, scene: &mut Scene, case: Case, rect: [u32; 4], z: f32, red: f32) {
    let [left, top, right, bottom] = rect;
    let x = |p: u32| p as f32 - case.width as f32 * 0.5;
    let y = |p: u32| case.height as f32 * 0.5 - p as f32;
    let positions = [
        [x(left), y(bottom)],
        [x(right), y(bottom)],
        [x(right), y(top)],
        [x(left), y(top)],
    ];
    let vertices = positions.map(|[x, y]| Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [0.; 2],
    });
    let mesh = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    let material = Material {
        base_color: [red, 0., 0., 1.],
        unlit: true,
        double_sided: true,
        ..Default::default()
    };
    let node = scene
        .add_root(Node::new("authored pixel footprint"))
        .unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
}

fn render(case: Case, reference: bool, lens: Lens, workers: usize) -> SoftwareFramebuffer {
    let w = case.width as f32 * 0.5;
    let h = case.height as f32 * 0.5;
    let projection = Mat4::orthographic_rh_zo(-w, w, -h, h, 0., 16.).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    frame.post_process.dof_enabled = !matches!(lens, Lens::Off);
    frame.post_process.dof_focus_distance = 8.;
    frame.post_process.dof_aperture = if matches!(lens, Lens::Blur) {
        0.0625
    } else {
        0.
    };
    frame.post_process.dof_max_blur = 0.0625;
    let mut scene = Scene::new();
    quad(
        &mut frame,
        &mut scene,
        case,
        [0, 0, case.width, case.height],
        -12.,
        0.,
    );
    let indices: &[u32] = if reference { &[31, 33] } else { &[32] };
    match case.shape {
        Shape::Column => {
            for &x in indices {
                quad(
                    &mut frame,
                    &mut scene,
                    case,
                    [x, 0, x + 1, case.height],
                    -2.,
                    1.,
                );
            }
        }
        Shape::Row => {
            for &y in indices {
                quad(
                    &mut frame,
                    &mut scene,
                    case,
                    [0, y, case.width, y + 1],
                    -2.,
                    1.,
                );
            }
        }
        Shape::Pixel => {
            for &y in indices {
                for &x in indices {
                    quad(&mut frame, &mut scene, case, [x, y, x + 1, y + 1], -2., 1.);
                }
            }
        }
    }
    let mut image = SoftwareFramebuffer::new(case.width, case.height).unwrap();
    image.render_with_workers(&frame, workers).unwrap();
    image
}

fn inside(case: Case, index: usize, reference: bool) -> bool {
    let x = index as u32 % case.width;
    let y = index as u32 / case.width;
    let hit = |p| {
        if reference {
            p == 31 || p == 33
        } else {
            p == 32
        }
    };
    match case.shape {
        Shape::Column => hit(x),
        Shape::Row => hit(y),
        Shape::Pixel => hit(x) && hit(y),
    }
}

fn outside_union(case: Case, index: usize) -> bool {
    let x = index as u32 % case.width;
    let y = index as u32 / case.width;
    let range = 31..=33;
    match case.shape {
        Shape::Column => !range.contains(&x),
        Shape::Row => !range.contains(&y),
        Shape::Pixel => !(range.contains(&x) && range.contains(&y)),
    }
}

fn check_geometry(case: Case, image: &SoftwareFramebuffer, reference: bool, sharp: bool) {
    assert_eq!([image.width(), image.height()], [case.width, case.height]);
    let n = (case.width * case.height) as usize;
    assert_eq!(image.pixels().len(), n);
    assert_eq!(image.depth().len(), n);
    for (i, (p, &z)) in image.pixels().iter().zip(image.depth()).enumerate() {
        // Independent pixel-center rectangle mask and exact z/16 depth.
        let covered = inside(case, i, reference);
        let want_depth: f32 = if covered { 0.125 } else { 0.75 };
        assert_eq!(z.to_bits(), want_depth.to_bits(), "{} pixel {i}", case.name);
        assert_eq!(p[1..], [0, 0, 255], "{} pixel {i}", case.name);
        if sharp {
            assert_eq!(*p, [if covered { 255 } else { 0 }, 0, 0, 255]);
        }
    }
}

fn capture(case: Case, tag: &str, workers: usize, image: &SoftwareFramebuffer) {
    let name = format!("{}-{}-w{}", case.name, tag, workers);
    let red = image.pixels().iter().filter(|p| p[0] != 0).count();
    let sum: u64 = image.pixels().iter().map(|p| u64::from(p[0])).sum();
    let near = image
        .depth()
        .iter()
        .filter(|z| z.to_bits() == 0.125_f32.to_bits())
        .count();
    let outside = image
        .pixels()
        .iter()
        .enumerate()
        .filter(|(i, p)| outside_union(case, *i) && p[0] != 0)
        .count();
    if let Some(dir) = std::env::var_os("TRIA_R67_DOF_RAW_DIR") {
        let dir = PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let pixels: Vec<u8> = image.pixels().iter().flatten().copied().collect();
        let depth: Vec<u8> = image
            .depth()
            .iter()
            .flat_map(|z| z.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}.rgba")), pixels).unwrap();
        std::fs::write(dir.join(format!("{name}.depth.bin")), depth).unwrap();
    }
    println!(
        "R67_DOF capture {name} {}x{} red={red} sum={sum} near={near} outside={outside}",
        case.width, case.height
    );
}

fn equal_workers(first: &mut Option<SoftwareFramebuffer>, image: &SoftwareFramebuffer) {
    if let Some(first) = first {
        assert_eq!(&*first, image);
    } else {
        *first = Some(image.clone());
    }
}

pub fn exercise(desired: bool) {
    let (mut captures, mut pairs, mut gaps) = (0, 0, 0);
    for case in CASES {
        let (mut p1, mut p2, mut p3, mut p4, mut p5) = (None, None, None, None, None);
        for workers in [1, 4] {
            let plain = render(case, false, Lens::Off, workers);
            check_geometry(case, &plain, false, true);
            capture(case, "target-sharp", workers, &plain);
            equal_workers(&mut p1, &plain);
            let zero = render(case, false, Lens::Zero, workers);
            check_geometry(case, &zero, false, true);
            assert_eq!(plain, zero, "zero aperture is exact");
            capture(case, "target-zero", workers, &zero);
            equal_workers(&mut p2, &zero);
            captures += 2;
            if case.odd {
                let sharp_ref = render(case, true, Lens::Off, workers);
                check_geometry(case, &sharp_ref, true, true);
                capture(case, "reference-sharp", workers, &sharp_ref);
                equal_workers(&mut p3, &sharp_ref);
                let blurred_ref = render(case, true, Lens::Blur, workers);
                check_geometry(case, &blurred_ref, true, false);
                assert_ne!(
                    sharp_ref, blurred_ref,
                    "reference must be nonvacuously blurred"
                );
                let outside_red = blurred_ref
                    .pixels()
                    .iter()
                    .enumerate()
                    .filter(|(i, p)| outside_union(case, *i) && p[0] != 0)
                    .count();
                assert!(
                    outside_red > 0,
                    "authored reference must have a foreground halo"
                );
                capture(case, "reference-blur", workers, &blurred_ref);
                equal_workers(&mut p4, &blurred_ref);
                captures += 2;
                if desired {
                    let blurred = render(case, false, Lens::Blur, workers);
                    check_geometry(case, &blurred, false, false);
                    capture(case, "target-blur", workers, &blurred);
                    equal_workers(&mut p5, &blurred);
                    captures += 1;
                    let (mut diff, mut red) = (0, 0);
                    for (i, (a, b)) in blurred
                        .pixels()
                        .iter()
                        .zip(blurred_ref.pixels())
                        .enumerate()
                    {
                        if outside_union(case, i) && a != b {
                            diff += 1;
                        }
                        if inside(case, i, false) && a[0] != 0 {
                            red += 1;
                        }
                    }
                    // Both geometries put an identical nearest red contribution in
                    // each of the relevant half-image footprints. Outside the
                    // authored three-pixel union the sharp source is identical.
                    let gap = diff != 0 || red == 0;
                    pairs += 1;
                    gaps += usize::from(gap);
                    println!(
                        "R67_DOF pair {}-w{workers} outside_diff={diff} reference_outside_red={outside_red} target_near_red={red} gap={}",
                        case.name,
                        u8::from(gap)
                    );
                }
            } else {
                let blurred = render(case, false, Lens::Blur, workers);
                check_geometry(case, &blurred, false, false);
                assert_ne!(plain, blurred, "even control must really blur");
                assert!(
                    blurred
                        .pixels()
                        .iter()
                        .enumerate()
                        .any(|(i, p)| !inside(case, i, false) && p[0] != 0)
                );
                capture(case, "target-blur", workers, &blurred);
                equal_workers(&mut p3, &blurred);
                captures += 1;
            }
        }
    }
    println!(
        "R67_DOF terminal phase={} captures={captures} pairs={pairs} gaps={gaps}",
        if desired { "desired" } else { "legacy" }
    );
    assert_eq!(captures, if desired { 42 } else { 36 });
    assert_eq!(pairs, if desired { 6 } else { 0 });
    assert_eq!(gaps, 0, "R67_DOF odd footprint lost visible geometry");
}
