//! A canvas over a page: what covers a part of a pixel mixes with the page as a browser mixes.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Draw, Material, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 96;

fn canvas() -> Renderer {
    let options = Options {
        sample_count: 4,
        ..Default::default()
    };
    let format = TextureFormat::Rgba8Unorm;
    let mut gpu = pollster::block_on(Renderer::headless_with_format(options, format)).unwrap();
    gpu.on_page = true;
    gpu
}

/// A tilted sheet of one color.
fn sheet(clear: [f32; 4], tone_map: ToneMapMode) -> Frame {
    let eye = Vec3::Z * 3.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = clear;
    frame.post_process.tone_map = tone_map;
    let paint = Material {
        base_color: [0.9, 0.4, 0.05, 1.0],
        unlit: true,
        ..Default::default()
    };
    let id = Scene::new().add_root(Node::new("Sheet")).unwrap();
    let mesh = Arc::new(MeshData::plane(1.4, 1.1).unwrap());
    let turn = Mat4::from_quat(Quat::from_axis_angle(Vec3::Z, 0.4).unwrap()).unwrap();
    frame
        .draws
        .push(Draw::new(id, mesh, Arc::new(paint), turn).unwrap());
    frame
}

fn draw(gpu: &mut Renderer, frame: &Frame) -> Vec<[u8; 4]> {
    let picture = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
    picture.as_chunks::<4>().0.to_vec()
}

fn middle(picture: &[[u8; 4]]) -> [u8; 4] {
    picture[(SIZE * SIZE / 2 + SIZE / 2) as usize]
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn an_edge_over_the_page_has_the_color_of_its_surface() {
    let mut gpu = canvas();
    for tone_map in [
        ToneMapMode::Linear,
        ToneMapMode::Aces,
        ToneMapMode::Reinhard,
    ] {
        for fxaa in [false, true] {
            let mut solid = sheet([0.0, 0.0, 0.0, 1.0], tone_map);
            let mut open = sheet([0.7, 0.2, 0.9, 0.0], tone_map);
            solid.post_process.fxaa_enabled = fxaa;
            open.post_process.fxaa_enabled = fxaa;
            let surface = middle(&draw(&mut gpu, &solid));
            let picture = draw(&mut gpu, &open);
            assert_eq!(middle(&picture), surface);
            // The color of a ground that nobody sees does not matter.
            assert_eq!(picture[0], [0; 4]);
            let mut edges = 0;
            for pixel in &picture {
                edges += u32::from(!matches!(pixel[3], 0 | 255));
                for (c, whole) in pixel.iter().zip(surface) {
                    let wanted = f32::from(whole) * f32::from(pixel[3]) / 255.0;
                    assert!(
                        (f32::from(*c) - wanted).abs() <= 1.5,
                        "{pixel:?} {surface:?}"
                    );
                }
            }
            assert!(edges > 60, "{edges}");
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_ground_half_seen_through_is_multiplied_by_its_opacity() {
    let mut gpu = canvas();
    let mut frame = sheet([0.5, 0.2, 0.0, 0.5], ToneMapMode::Linear);
    frame.post_process.film_grain = 0.0;
    // 0.5 is 188 and 0.2 is 124 once encoded.
    let ground = draw(&mut gpu, &frame)[0];
    assert!(
        ground
            .iter()
            .zip([94_u8, 62, 0, 128])
            .all(|(a, b)| a.abs_diff(b) <= 1),
        "{ground:?}"
    );
    // Everywhere else the picture stays as it was.
    gpu.on_page = false;
    let before = draw(&mut gpu, &frame)[0];
    assert!(
        before
            .iter()
            .zip([188_u8, 124, 0, 128])
            .all(|(a, b)| a.abs_diff(b) <= 1),
        "{before:?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_glow_reaches_over_the_page_without_a_dark_rim() {
    let mut gpu = canvas();
    let mut frame = sheet([0.0; 4], ToneMapMode::Aces);
    frame.post_process.bloom_enabled = true;
    frame.post_process.bloom_threshold = 0.3;
    frame.post_process.bloom_intensity = 0.8;
    frame.post_process.film_grain = 0.2;
    let picture = draw(&mut gpu, &frame);
    let row = &picture[(SIZE * SIZE / 2) as usize..][..SIZE as usize / 2];
    let glow = row.iter().filter(|p| p[3] == 0 && p[0] > 8).count();
    assert!(glow > 4, "{glow}");
    // Over a black page the red only grows towards the sheet, but for the grain.
    assert!(
        row.windows(2)
            .all(|p| p[1][0].saturating_add(24) >= p[0][0]),
        "{row:?}"
    );
}
