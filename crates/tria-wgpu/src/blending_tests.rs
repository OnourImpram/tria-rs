//! Surfaces that add to the picture or filter it, on both tiers with one sample and with four, and
//! beside the CPU renderer.
use super::*;
use crate::RenderedImage;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Blending, Draw, Fog, LineStyle, Material, PointStyle, SizeUnit, SoftwareFramebuffer,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const ALL: [Blending; 3] = [Blending::Normal, Blending::Add, Blending::Multiply];
const WALL: [f32; 3] = [0.2, 0.4, 0.1];

fn ways() -> Vec<(String, Renderer)> {
    let made = [(false, 1), (false, 4), (true, 1), (true, 4)];
    made.map(|(tier1, samples)| {
        let options = Options {
            force_tier1: tier1,
            sample_count: samples,
            ..Default::default()
        };
        let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
        gpu.smooth_edges = tier1 && samples == 4;
        (format!("tier 1: {tier1}, samples: {samples}"), gpu)
    })
    .into()
}

/// A wall behind the middle of the picture.
fn wall() -> Frame {
    let eye = Vec3::new(0.0, 0.0, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.0; 3];
    frame.sun.color = [0.0; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let paint = Material {
        base_color: [WALL[0], WALL[1], WALL[2], 1.0],
        unlit: true,
        ..Default::default()
    };
    add(
        &mut frame,
        -1.0,
        MeshData::cuboid(6.0, 6.0, 0.2).unwrap(),
        paint,
    );
    frame
}

fn add(frame: &mut Frame, z: f32, mesh: MeshData, material: Material) {
    let id = Scene::new().add_root(Node::new("Mesh")).unwrap();
    let model = Mat4::from_translation(Vec3::new(0.0, 0.0, z));
    let draw = Draw::new(id, Arc::new(mesh), Arc::new(material), model);
    frame.draws.push(draw.unwrap());
}

fn pane() -> MeshData {
    MeshData::cuboid(1.2, 1.2, 0.2).unwrap()
}

fn foil(blending: Blending, color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        blending,
        ..Default::default()
    }
}

fn software(frame: &Frame) -> RenderedImage {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    target.render(frame).unwrap();
    RenderedImage {
        width: SIZE,
        height: SIZE,
        rgba: target.rgba8().to_vec(),
        stats: Default::default(),
    }
}

fn middle(image: &RenderedImage) -> [u8; 4] {
    let i = ((SIZE / 2) * SIZE + SIZE / 2) as usize * 4;
    image.rgba[i..i + 4].try_into().unwrap()
}

fn srgb(linear: f32) -> u8 {
    let c = linear.clamp(0.0, 1.0);
    let coded = if c <= 0.003_130_8 {
        c * 12.92
    } else {
        1.055 * c.powf(1.0 / 2.4) - 0.055
    };
    (coded * 255.0).round() as u8
}

/// What the wall looks like behind a color.
fn mixed(blending: Blending, [r, g, b, a]: [f32; 4]) -> [u8; 4] {
    let color = [r, g, b];
    let out: [f32; 3] = std::array::from_fn(|k| match blending {
        Blending::Normal => color[k] * a + WALL[k] * (1.0 - a),
        Blending::Add => color[k] * a + WALL[k],
        Blending::Multiply => WALL[k] * (1.0 - a + color[k] * a),
    });
    let [r, g, b] = out.map(srgb);
    [r, g, b, 255]
}

fn near(a: [u8; 4], b: [u8; 4], by: u8) -> bool {
    a.iter().zip(b).all(|(x, y)| x.abs_diff(y) <= by)
}

fn everywhere(a: &RenderedImage, b: &RenderedImage) -> u8 {
    let apart = a.rgba.iter().zip(&b.rgba).map(|(x, y)| x.abs_diff(*y));
    apart.max().unwrap()
}

/// Crossing the middle of the picture in every kind of mesh that no light reaches.
fn shapes(blending: Blending, color: [f32; 4]) -> Vec<(&'static str, MeshData, Material)> {
    let at = |x: f32, y: f32| Vertex {
        position: Vec3::new(x, y, 0.0),
        normal: Vec3::Z,
        uv: [0.0; 2],
    };
    let foil = foil(blending, color);
    let wide = Material {
        line: Some(LineStyle {
            width: 9.0,
            units: SizeUnit::Pixels,
            ..Default::default()
        }),
        ..foil.clone()
    };
    let sprite = Material {
        point: Some(PointStyle {
            size: [0.6; 2],
            units: SizeUnit::World,
            ..Default::default()
        }),
        ..foil.clone()
    };
    let line = MeshData::from_lines(vec![at(-0.5, 0.0), at(0.5, 0.0)], vec![0, 1]);
    let point = MeshData::from_points(vec![at(0.0, 0.0)], vec![0]);
    // Raw lines and points through the middles of the pixels.
    let step = 2.0 * 0.45_f32.tan() * 3.0 / SIZE as f32;
    let grid = |i: i32| (i as f32 + 0.5) * step;
    let rows: Vec<_> = (-8..8)
        .flat_map(|i| [at(-0.5, grid(i)), at(0.5, grid(i))])
        .collect();
    let count = rows.len() as u32;
    let rows = MeshData::from_lines(rows, (0..count).collect());
    let dots: Vec<_> = (-8..8)
        .flat_map(|y| (-8..8).map(move |x| (x, y)))
        .map(|(x, y)| at(grid(x), grid(y)))
        .collect();
    let count = dots.len() as u32;
    let dots = MeshData::from_points(dots, (0..count).collect());
    vec![
        ("mesh", pane(), foil.clone()),
        ("wide line", line.unwrap(), wide),
        ("sprite", point.unwrap(), sprite),
        ("raw line", rows.unwrap(), foil.clone()),
        ("raw point", dots.unwrap(), foil),
    ]
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn each_blending_is_its_formula_for_every_kind_of_mesh() {
    let color = [0.6, 0.25, 0.9, 0.5];
    let mut ways = ways();
    for blending in ALL {
        let want = mixed(blending, color);
        for (kind, mesh, material) in shapes(blending, color) {
            let mut frame = wall();
            add(&mut frame, 0.0, mesh, material);
            let cpu = middle(&software(&frame));
            assert!(
                near(cpu, want, 1),
                "{blending:?} {kind} CPU: {cpu:?} {want:?}"
            );
            for (way, gpu) in &mut ways {
                let image = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
                let got = middle(&image);
                // Four samples of a row of one-pixel lines are not all covered.
                if kind.starts_with("raw") && gpu.sample_count() > 1 {
                    let bare = mixed(Blending::Normal, [0.0; 4]);
                    assert!(
                        !near(got, bare, 8),
                        "{blending:?} {kind} {way}: nothing drawn"
                    );
                    continue;
                }
                assert!(
                    near(got, want, 1),
                    "{blending:?} {kind} {way}: {got:?} {want:?}"
                );
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn lit_surfaces_mix_alike_on_the_cpu_and_the_gpu_with_any_tone_curve() {
    let mut ways = ways();
    for tone_map in [ToneMapMode::Reinhard, ToneMapMode::Aces] {
        for blending in ALL {
            let mut frame = wall();
            frame.post_process.tone_map = tone_map;
            frame.ambient = [0.8; 3];
            frame.sun.color = [1.5; 3];
            let material = Material {
                base_color: [0.9, 0.5, 0.3, 0.6],
                blending,
                ..Default::default()
            };
            add(&mut frame, 0.0, pane(), material);
            let cpu = software(&frame);
            for (way, gpu) in &mut ways {
                let image = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
                let (a, b) = (middle(&image), middle(&cpu));
                assert!(
                    near(a, b, 2),
                    "{tone_map:?} {blending:?} {way}: {a:?} {b:?}"
                );
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_white_filter_and_black_light_leave_the_picture_as_it_is_in_fog_too() {
    let mut ways = ways();
    let fog = Fog::Linear {
        color: [0.5, 0.6, 0.7],
        near: 0.0,
        far: 5.0,
    };
    for fog in [Fog::None, fog] {
        for (blending, color) in [
            (Blending::Multiply, [1.0, 1.0, 1.0, 0.7]),
            (Blending::Add, [0.0, 0.0, 0.0, 1.0]),
        ] {
            let mut bare = wall();
            bare.lights.fog = fog;
            // Light shines on both, so that the fog reaches them.
            bare.draws[0].material = Arc::new(Material {
                emissive: WALL,
                ..Default::default()
            });
            let mut frame = bare.clone();
            // A filter shows its light, so white is what it gives off.
            let material = Material {
                base_color: [0.0, 0.0, 0.0, color[3]],
                specular: 0.0,
                emissive: [color[0], color[1], color[2]],
                blending,
                ..Default::default()
            };
            add(&mut frame, 0.0, pane(), material);
            let apart = everywhere(&software(&frame), &software(&bare));
            assert!(apart <= 1, "{blending:?} {fog:?} CPU: {apart}");
            for (way, gpu) in &mut ways {
                let with = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
                let without = gpu.render_to_rgba(&bare, SIZE, SIZE).unwrap();
                let apart = everywhere(&with, &without);
                assert!(apart <= 1, "{blending:?} {fog:?} {way}: {apart}");
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_mask_and_glass_keep_their_way() {
    for (way, mut gpu) in ways() {
        gpu.set_glass(true);
        let mut picture = |blending, change: fn(&mut Material)| {
            let mut frame = wall();
            let mut material = foil(blending, [0.6, 0.25, 0.9, 1.0]);
            change(&mut material);
            add(&mut frame, 0.0, pane(), material);
            middle(&gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap())
        };
        let mask: fn(&mut Material) = |m| m.alpha_cutoff = Some(0.5);
        assert_eq!(
            picture(Blending::Add, mask),
            picture(Blending::Normal, mask),
            "{way}"
        );
        // Light that is added is no glass: it shows its color over the wall, not a bent wall.
        let through: fn(&mut Material) = |m| {
            m.unlit = false;
            m.emissive = [0.3; 3];
            m.transmission = 1.0;
        };
        let glow = picture(Blending::Add, through);
        let wall = mixed(Blending::Normal, [0.0; 4]);
        assert!(
            (0..3).all(|k| glow[k] > wall[k]),
            "{way}: {glow:?} {wall:?}"
        );
    }
}
