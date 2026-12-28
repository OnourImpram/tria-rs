//! What is seen through glass, on both tiers with one sample and with four.
use super::*;
use crate::RenderedImage;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, IblData, Material, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 128;

/// Every way a frame with glass is drawn.
fn ways() -> Vec<(String, Renderer)> {
    ways_to(TextureFormat::Rgba8UnormSrgb)
}

fn ways_to(format: TextureFormat) -> Vec<(String, Renderer)> {
    let mut ways = Vec::new();
    for (tier1, samples) in [(false, 1), (false, 4), (true, 1), (true, 4)] {
        let options = Options {
            force_tier1: tier1,
            sample_count: samples,
            ..Default::default()
        };
        let made = Renderer::headless_with_format(options, format);
        let mut gpu = pollster::block_on(made).unwrap();
        gpu.smooth_edges = tier1 && samples == 4;
        assert_eq!(gpu.sample_count(), samples);
        ways.push((format!("tier 1: {tier1}, samples: {samples}"), gpu));
    }
    ways
}

fn look() -> Frame {
    look_across(0.9)
}

fn look_across(angle: f32) -> Frame {
    let eye = Vec3::new(0.0, 0.0, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(angle, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.0; 3];
    frame.sun.color = [0.0; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn add(frame: &mut Frame, at: [f32; 3], size: [f32; 3], scale: f32, material: Material) {
    let id = Scene::new().add_root(Node::new("Box")).unwrap();
    let model = Mat4::from_translation(Vec3::new(at[0], at[1], at[2]))
        * Mat4::from_scale(Vec3::new(scale, scale, scale));
    let mesh = Arc::new(MeshData::cuboid(size[0], size[1], size[2]).unwrap());
    frame
        .draws
        .push(Draw::new(id, mesh, Arc::new(material), model).unwrap());
}

fn paint(color: [f32; 3]) -> Material {
    Material {
        base_color: [color[0], color[1], color[2], 1.0],
        unlit: true,
        ..Default::default()
    }
}

fn glass() -> Material {
    Material {
        base_color: [1.0; 4],
        roughness: 0.0,
        transmission: 1.0,
        ..Default::default()
    }
}

/// A wall one unit behind the middle, blue on the left and yellow on the right.
fn walls() -> Frame {
    let mut frame = look();
    add(
        &mut frame,
        [-2.0, 0.0, -1.5],
        [4.0, 6.0, 1.0],
        1.0,
        paint([0.0, 0.0, 0.8]),
    );
    add(
        &mut frame,
        [2.0, 0.0, -1.5],
        [4.0, 6.0, 1.0],
        1.0,
        paint([0.8, 0.8, 0.0]),
    );
    frame
}

/// The wall, and a pane from a third to two thirds of the picture.
fn pane(material: Material) -> Frame {
    let mut frame = walls();
    add(&mut frame, [0.0, 0.0, 0.0], [1.2, 1.2, 0.2], 1.0, material);
    frame
}

fn draw(gpu: &mut Renderer, frame: &Frame) -> RenderedImage {
    gpu.set_glass(true);
    gpu.render_to_rgba(frame, SIZE, SIZE).unwrap()
}

fn at(image: &RenderedImage, x: u32, y: u32) -> [u8; 4] {
    let i = (y * SIZE + x) as usize * 4;
    image.rgba[i..i + 4].try_into().unwrap()
}

/// The first yellow pixel in the middle row.
fn border(image: &RenderedImage) -> u32 {
    (0..SIZE)
        .find(|&x| at(image, x, SIZE / 2)[0] > at(image, x, SIZE / 2)[2])
        .unwrap()
}

fn near(a: [u8; 4], b: [u8; 4], by: u8) -> bool {
    a.iter().zip(b).all(|(a, b)| a.abs_diff(b) <= by)
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_clear_pane_shows_what_is_behind_it() {
    for (way, mut gpu) in ways() {
        let bare = draw(&mut gpu, &walls());
        assert!(gpu.glass.is_none(), "{way}: a copy without glass");
        // Without a change of direction there is no reflection either.
        let clear = draw(
            &mut gpu,
            &pane(Material {
                ior: 1.0,
                thickness: 0.5,
                ..glass()
            }),
        );
        for (i, (a, b)) in bare.rgba.iter().zip(&clear.rgba).enumerate() {
            assert!(a.abs_diff(*b) <= 1, "{way}: byte {i}, {a} and {b}");
        }
        // Glass of a real index sends four percent back, here into the dark.
        let real = draw(&mut gpu, &pane(glass()));
        let (before, after) = (at(&bare, 40, 64)[2], at(&real, 60, 64)[2]);
        assert!(
            after < before && before - after <= 6,
            "{way}: {before} and {after}"
        );
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn glass_bends_by_its_thickness_and_its_size() {
    for (way, mut gpu) in ways() {
        let mut seen = |frame: &Frame| border(&draw(&mut gpu, frame));
        let straight = seen(&walls());
        assert!(straight.abs_diff(SIZE / 2) <= 1, "{way}: {straight}");
        // Looking at a pane beside the middle, the ray turns towards its normal, so the border
        // of the wall behind moves outward.
        let beside = |thickness: f32, scale: f32| {
            let mut frame = look_across(1.6);
            for (x, color) in [(2.8 - 4.0, [0.0, 0.0, 0.8]), (2.8 + 4.0, [0.8, 0.8, 0.0])] {
                add(
                    &mut frame,
                    [x, 0.0, -1.5],
                    [8.0, 9.0, 1.0],
                    1.0,
                    paint(color),
                );
            }
            let size = [6.0 / scale, 6.0 / scale, 0.2 / scale];
            let material = Material {
                thickness,
                ..glass()
            };
            add(&mut frame, [0.0; 3], size, scale, material);
            frame
        };
        let borders =
            [(0.0, 1.0), (0.6, 1.0), (0.3, 2.0), (1.2, 1.0)].map(|(t, s)| seen(&beside(t, s)));
        // The place that is read is where the ray leaves the glass, as seen from the eye.
        let expected = |thickness: f32| {
            let wall = |x: f32| {
                let (y, z) = (0.0, 2.9_f32);
                let sin = x / (x * x + y + z * z).sqrt();
                let inside = sin / 1.5;
                let way = [
                    inside * thickness,
                    (1.0 - inside * inside).sqrt() * thickness,
                ];
                (x + way[0]) / (z + way[1])
            };
            // The pixel whose exit lies on the border of the wall.
            let border = 2.8 / 4.0;
            let half = 0.8_f32.tan();
            (0..SIZE)
                .find(|&px| {
                    let ndc = (px as f32 + 0.5) / SIZE as f32 * 2.0 - 1.0;
                    ndc > 0.0 && wall(ndc * half * 2.9) >= border
                })
                .unwrap()
        };
        println!(
            "{way}: {borders:?}, {} {} {}",
            expected(0.0),
            expected(0.6),
            expected(1.2)
        );
        assert_eq!(
            borders[1], borders[2],
            "{way}: twice the size is twice the depth"
        );
        assert!(borders[3] > borders[0] + 2, "{way}: {borders:?}");
        for (seen, thickness) in [(borders[0], 0.0), (borders[1], 0.6), (borders[3], 1.2)] {
            assert!(
                seen.abs_diff(expected(thickness)) <= 1,
                "{way}: {seen} at {thickness}"
            );
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn rough_glass_blurs_and_more_so_the_rougher() {
    for (way, mut gpu) in ways() {
        // How much of the middle row of the pane is neither of the two colors.
        let mut mixed = |roughness: f32| {
            let image = draw(
                &mut gpu,
                &pane(Material {
                    roughness,
                    ..glass()
                }),
            );
            let row: Vec<_> = (46..82).map(|x| at(&image, x, 64)).collect();
            assert!(
                row.windows(2).all(|p| p[1][0] + 1 >= p[0][0]),
                "{way}: not smooth"
            );
            row.iter().filter(|p| p[0] > 30 && p[2] > 30).count()
        };
        let counts = [0.0, 0.3, 0.6, 0.9].map(&mut mixed);
        println!("{way}: {counts:?}");
        assert!(counts[0] <= 1, "{way}: {counts:?}");
        assert!(
            counts.is_sorted() && counts[3] > counts[1] + 6,
            "{way}: {counts:?}"
        );
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn glass_takes_its_color_from_the_way_through_it() {
    let linear = |byte: u8| {
        let v = f32::from(byte) / 255.0;
        if v <= 0.04045 {
            v / 12.92
        } else {
            ((v + 0.055) / 1.055).powf(2.4)
        }
    };
    for (way, mut gpu) in ways() {
        let mut seen = |thickness: f32, scale: f32, base_color: [f32; 4]| {
            let mut frame = look();
            add(
                &mut frame,
                [0.0, 0.0, -1.5],
                [9.0, 9.0, 1.0],
                1.0,
                paint([1.0; 3]),
            );
            let size = [1.2 / scale, 1.2 / scale, 0.2 / scale];
            let material = Material {
                base_color,
                thickness,
                attenuation_color: [0.25, 0.64, 1.0],
                attenuation_distance: 0.5,
                ior: 1.0,
                ..glass()
            };
            add(&mut frame, [0.0; 3], size, scale, material);
            at(&draw(&mut gpu, &frame), 64, 64).map(linear)
        };
        for (thickness, scale, base, wanted) in [
            (0.0, 1.0, [1.0; 4], [1.0, 1.0, 1.0]),
            (0.5, 1.0, [1.0; 4], [0.25, 0.64, 1.0]),
            (1.0, 1.0, [1.0; 4], [0.0625, 0.4096, 1.0]),
            (0.5, 2.0, [1.0; 4], [0.0625, 0.4096, 1.0]),
            (0.5, 1.0, [1.0, 0.5, 0.5, 1.0], [0.25, 0.32, 0.5]),
        ] {
            let color = seen(thickness, scale, base);
            for (a, b) in color.iter().zip(wanted) {
                assert!((a - b).abs() < 0.012, "{way}: {color:?} for {wanted:?}");
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn glass_shows_the_veils_behind_it_and_covers_itself() {
    let veil = |z: f32, frame: &mut Frame| {
        let material = Material {
            base_color: [1.0, 0.0, 0.0, 0.5],
            unlit: true,
            blend: true,
            ..Default::default()
        };
        add(frame, [0.0, 0.0, z], [1.0, 1.0, 0.1], 1.0, material);
    };
    let clear = Material {
        ior: 1.0,
        ..glass()
    };
    for (way, mut gpu) in ways() {
        for z in [-0.5, 0.5] {
            let mut without = walls();
            veil(z, &mut without);
            let mut with = pane(clear.clone());
            veil(z, &mut with);
            let [a, b] = [&without, &with].map(|frame| at(&draw(&mut gpu, frame), 50, 64));
            assert!(
                a[0] > 90 && near(a, b, 1),
                "{way}, veil at {z}: {a:?} and {b:?}"
            );
        }
        // The nearer of two panes in one draw order or the other, dark blue before red.
        for swap in [false, true] {
            let mut frame = walls();
            let mut panes = [(0.3, [1.0, 0.0, 0.0, 1.0]), (0.6, [0.0, 0.0, 1.0, 1.0])];
            if swap {
                panes.reverse();
            }
            for (z, base_color) in panes {
                let material = Material {
                    base_color,
                    ..clear.clone()
                };
                add(&mut frame, [0.0, 0.0, z], [1.0, 1.0, 0.1], 1.0, material);
            }
            let color = at(&draw(&mut gpu, &frame), 50, 64);
            assert!(color[0] <= 1 && color[2] > 200, "{way}: {color:?}");
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_veil_as_before_unless_it_is_asked_for() {
    for (way, mut gpu) in ways() {
        let frame = pane(Material {
            thickness: 0.5,
            roughness: 0.4,
            ..glass()
        });
        let veil = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        let other = pane(Material {
            roughness: 0.4,
            ..glass()
        });
        assert_eq!(
            veil.rgba,
            gpu.render_to_rgba(&other, SIZE, SIZE).unwrap().rgba,
            "{way}"
        );
        let seen = draw(&mut gpu, &frame);
        assert_ne!(veil.rgba, seen.rgba, "{way}");
        // Another size and back, and off again.
        gpu.render_to_rgba(&frame, 40, 90).unwrap();
        gpu.render_to_rgba(&frame, 1, 1).unwrap();
        assert_eq!(seen.rgba, draw(&mut gpu, &frame).rgba, "{way}");
        gpu.set_glass(false);
        assert_eq!(
            veil.rgba,
            gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba,
            "{way}"
        );
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn the_page_is_seen_through_glass() {
    for (way, mut gpu) in ways_to(TextureFormat::Rgba8Unorm) {
        gpu.on_page = true;
        let mut frame = look();
        frame.clear = [0.0; 4];
        let color = [0.2, 0.9, 0.4, 1.0];
        add(
            &mut frame,
            [0.0; 3],
            [1.2, 1.2, 0.2],
            1.0,
            Material {
                base_color: color,
                ..glass()
            },
        );
        let image = draw(&mut gpu, &frame);
        let [ground, glass] = [at(&image, 2, 2), at(&image, 64, 64)];
        println!("{way}: {ground:?} {glass:?}");
        assert_eq!(ground, [0; 4], "{way}");
        assert!(glass[3] > 60 && glass[3] < 200, "{way}: {glass:?}");
        assert!(
            glass[1] > glass[0] && glass[1] > glass[2] && glass[1] <= glass[3],
            "{way}"
        );
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn glass_mirrors_the_environment_without_the_table() {
    for (way, mut gpu) in ways() {
        for roughness in [0.0, 0.4, 0.9] {
            let mut frame = look();
            frame.environment = Some(IblData::procedural_studio(1.0));
            let material = Material {
                base_color: [0.6, 0.5, 0.4, 1.0],
                transmission: 0.002,
                clearcoat: 0.5,
                roughness,
                ..Default::default()
            };
            add(&mut frame, [0.3, -0.2, 0.0], [1.2, 1.2, 1.2], 1.0, material);
            gpu.set_glass(false);
            let table = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
            let fitted = draw(&mut gpu, &frame);
            let most = table
                .rgba
                .iter()
                .zip(&fitted.rgba)
                .map(|(a, b)| a.abs_diff(*b))
                .max();
            println!("{way}, roughness {roughness}: {most:?}");
            assert!(most.unwrap() <= 4, "{way}, roughness {roughness}: {most:?}");
        }
    }
}

/// wgpu gives a pipeline of WebGL2 sixteen textures and stops the program at one more.
#[test]
fn webgl2_has_a_place_for_every_texture_of_the_lit_shader() {
    let source = crate::compose_pbr_wgsl(crate::RenderTier::WebGl2Downlevel);
    assert_eq!(source.matches(": texture_").count(), 16);
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn what_is_drawn_after_glass_keeps_its_reflections() {
    let blended = Material {
        base_color: [0.6, 0.5, 0.4, 0.7],
        metallic: 0.8,
        roughness: 0.4,
        blend: true,
        ..Default::default()
    };
    for (way, mut gpu) in ways() {
        let mut both = walls();
        both.environment = Some(IblData::procedural_studio(1.0));
        let mut alone = both.clone();
        add(&mut both, [-0.7, 0.0, 0.0], [0.8, 0.8, 0.1], 1.0, glass());
        for frame in [&mut both, &mut alone] {
            add(
                frame,
                [0.7, 0.0, 0.3],
                [0.8, 0.8, 0.1],
                1.0,
                blended.clone(),
            );
        }
        // And glass after that again.
        add(&mut both, [-0.7, 0.9, 0.4], [0.5, 0.3, 0.1], 1.0, glass());
        let (both, alone) = (draw(&mut gpu, &both), draw(&mut gpu, &alone));
        for y in 0..SIZE {
            for x in SIZE / 2 + 4..SIZE {
                assert_eq!(at(&both, x, y), at(&alone, x, y), "{way}: {x}, {y}");
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn glass_that_covers_nothing_hides_nothing() {
    for (way, mut gpu) in ways() {
        let gone = Material {
            // Only the picture on it says so. A color without opacity is not drawn at all.
            texture: Some(Arc::new(
                tria_render::Texture::new(1, 1, vec![255, 255, 255, 0]).unwrap(),
            )),
            blend: true,
            ..glass()
        };
        let mut with = walls();
        let mut without = walls();
        // Its middle is further away than that of the pane behind its front, which is drawn later.
        add(&mut with, [0.0, 0.0, -0.4], [1.2, 1.2, 1.0], 1.0, gone);
        for frame in [&mut with, &mut without] {
            let mut later = paint([0.9, 0.1, 0.1]);
            later.base_color[3] = 0.5;
            later.blend = true;
            add(frame, [0.0, 0.0, -0.2], [0.8, 0.8, 0.1], 1.0, later);
        }
        assert_eq!(
            draw(&mut gpu, &with).rgba,
            draw(&mut gpu, &without).rgba,
            "{way}"
        );
    }
}
