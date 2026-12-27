//! A target that counts its rows from the bottom, such as the framebuffer of a WebGL canvas.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Material, PostProcessConfig, ToneMapMode};
use tria_scene::{Node, Scene};

const WIDTH: u32 = 83;
const HEIGHT: u32 = 61;

/// One bright tilted sheet off the center, so that no symmetry hides a wrong row.
fn picture(post_process: PostProcessConfig, selected: bool) -> Frame {
    let eye = Vec3::new(0.4, 0.7, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, WIDTH as f32 / HEIGHT as f32, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.05, 0.1, 0.2, 1.0];
    frame.post_process = post_process;
    let mesh = MeshData::plane(1.2, 0.8).unwrap();
    let colors = [
        [1.8, 0.2, 0.1, 1.0],
        [0.2, 1.4, 0.3, 1.0],
        [0.1, 0.3, 1.0, 1.0],
        [0.7; 4],
    ];
    let colors = (0..mesh.vertices().len()).map(|i| colors[i % 4]).collect();
    let id = Scene::new().add_root(Node::new("sheet")).unwrap();
    let place = Mat4::from_translation(Vec3::new(0.3, 0.45, 0.0));
    let unlit = Material {
        unlit: true,
        ..Material::default()
    };
    let mut draw = Draw::new(
        id,
        Arc::new(mesh.with_colors(colors).unwrap()),
        Arc::new(unlit),
        place,
    )
    .unwrap();
    draw.selected = selected;
    frame.draws.push(draw);
    frame
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_target_that_counts_from_the_bottom_gets_the_same_picture_turned_over() {
    let plain = PostProcessConfig {
        tone_map: ToneMapMode::Linear,
        ..PostProcessConfig::default()
    };
    let cases = [
        ("plain", plain.clone(), false),
        ("outline", plain.clone(), true),
        (
            "tone, vignette, colors apart and bloom",
            PostProcessConfig {
                tone_map: ToneMapMode::Aces,
                vignette: 0.9,
                chromatic_aberration: 1.0,
                bloom_enabled: true,
                bloom_intensity: 0.6,
                ..plain.clone()
            },
            false,
        ),
        (
            "grain",
            PostProcessConfig {
                film_grain: 0.8,
                ..plain.clone()
            },
            false,
        ),
        (
            "smooth edges",
            PostProcessConfig {
                fxaa_enabled: true,
                ..plain
            },
            true,
        ),
    ];
    for tier in [RenderTier::WebGpuFull, RenderTier::WebGl2Downlevel] {
        for format in [TextureFormat::Rgba8Unorm, TextureFormat::Rgba8UnormSrgb] {
            let options = Options {
                force_tier1: tier == RenderTier::WebGl2Downlevel,
                ..Options::default()
            };
            let mut renderer =
                pollster::block_on(Renderer::headless_with_format(options, format)).unwrap();
            for (name, post, selected) in &cases {
                let frame = picture(post.clone(), *selected);
                let upright = renderer.render_to_rgba(&frame, WIDTH, HEIGHT).unwrap();
                renderer.target_upside_down = true;
                let turned = renderer.render_to_rgba(&frame, WIDTH, HEIGHT).unwrap();
                renderer.target_upside_down = false;
                let row = WIDTH as usize * 4;
                let worst = upright
                    .rgba
                    .chunks(row)
                    .zip(turned.rgba.chunks(row).rev())
                    .flat_map(|(a, b)| a.iter().zip(b).map(|(a, b)| a.abs_diff(*b)))
                    .max();
                assert!(worst <= Some(1), "{name} on {tier:?} {format:?}: {worst:?}");
                assert_ne!(upright.rgba, turned.rgba, "{name}: the picture has no top");
            }
        }
    }
}
