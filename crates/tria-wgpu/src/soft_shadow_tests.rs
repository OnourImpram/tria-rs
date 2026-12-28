//! The edges of the shadows of a sun with a width, on both tiers and beside the CPU renderer.
use super::*;
use crate::RenderedImage;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{CsmSettings, Draw, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 256;
/// Of the ground that the picture shows, from side to side.
const ACROSS: f32 = 3.0;
/// How high the camera is, below every roof.
const EYE: f32 = 1.4;

/// The ground from above, a sun straight over it, and half a roof at a height.
///
/// The camera looks past the roof, which is above it.
fn ground(height: f32, softness: f32, slant: f32) -> Frame {
    let eye = Vec3::new(0.0, EYE, 0.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Z).unwrap();
    let angle = 2.0 * (ACROSS / 2.0 / EYE).atan();
    let projection = Mat4::perspective_rh_zo(angle, 1.0, 0.1, 30.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.0; 3];
    frame.sun.color = [1.0; 3];
    frame.sun.direction = Vec3::new(slant, 1.0, 0.0).try_normalize().unwrap();
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.csm = Some(CsmSettings {
        cascade_count: 1,
        resolution: 512,
        max_distance: 1.6,
        softness,
        ..Default::default()
    });
    let white = Arc::new(Material {
        base_color: [1.0; 4],
        roughness: 1.0,
        specular: 0.0,
        ..Default::default()
    });
    for (size, at) in [
        ([20.0, 0.2, 20.0], Vec3::new(0.0, -0.1, 0.0)),
        (
            [10.0, 0.05, 20.0],
            Vec3::new(5.0 + slant * height, height, 0.0),
        ),
    ] {
        let id = Scene::new().add_root(Node::new("Box")).unwrap();
        let mesh = Arc::new(MeshData::cuboid(size[0], size[1], size[2]).unwrap());
        let model = Mat4::from_translation(at);
        frame
            .draws
            .push(Draw::new(id, mesh, white.clone(), model).unwrap());
    }
    frame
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

/// Light along the middle row, as a share of that without the roof.
fn row(image: &RenderedImage, bare: &RenderedImage) -> Vec<f32> {
    let light = |image: &RenderedImage, x: u32| {
        let coded = f32::from(image.rgba[((SIZE / 2 * SIZE + x) * 4 + 1) as usize]) / 255.0;
        if coded <= 0.04045 {
            coded / 12.92
        } else {
            ((coded + 0.055) / 1.055).powf(2.4)
        }
    };
    (0..SIZE)
        .map(|x| light(image, x) / light(bare, x))
        .collect()
}

fn without_roof(frame: &Frame) -> Frame {
    let mut bare = frame.clone();
    bare.draws.pop();
    bare
}

/// The width of the edge in units of the ground, from the share of light it takes.
///
/// The edge of a round sun has a slope of `4 / (pi * width)` in its middle.
fn width(image: &RenderedImage, bare: &RenderedImage) -> f32 {
    let row = row(image, bare);
    let unit = ACROSS / SIZE as f32;
    let inside = row.iter().filter(|v| (0.25..0.75).contains(*v)).count();
    // A quarter to three quarters of a disc: 0.404 of its width.
    inside as f32 * unit / 0.404
}

fn renderers() -> Vec<(&'static str, Renderer)> {
    [("tier 0", false), ("tier 1", true)]
        .map(|(name, tier1)| {
            let options = Options {
                force_tier1: tier1,
                sample_count: 1,
                ..Default::default()
            };
            let gpu = pollster::block_on(Renderer::headless(options)).unwrap();
            (name, gpu)
        })
        .into()
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn an_edge_is_as_wide_as_the_sun_times_the_distance() {
    let mut gpus = renderers();
    for slant in [0.0, 0.5] {
        for (height, softness) in [(1.5, 0.2), (3.0, 0.2), (3.0, 0.4), (5.0, 0.2)] {
            let frame = ground(height, softness, slant);
            // On the ground, and along the way of the light, which is longer on a slant.
            let way = height * (1.0_f32 + slant * slant).sqrt();
            let want = softness * way * (1.0_f32 + slant * slant).sqrt();
            let bare = without_roof(&frame);
            let mut images = vec![("CPU", software(&frame), software(&bare))];
            for (name, gpu) in &mut gpus {
                let mut draw = |frame| gpu.render_to_rgba(frame, SIZE, SIZE).unwrap();
                images.push((name, draw(&frame), draw(&bare)));
            }
            for (name, image, bare) in &images {
                let got = width(image, bare);
                println!(
                    "{name} slant {slant} height {height} softness {softness}: {got:.3} of {want:.3}"
                );
                assert!(
                    (got - want).abs() < 0.15 * want + 0.06,
                    "{name}: {got} for {want}"
                );
            }
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_soft_edge_rises_without_steps_and_its_surface_does_not_shade_itself() {
    for (name, mut gpu) in renderers() {
        for slant in [0.0, 1.0] {
            let frame = ground(4.0, 0.3, slant);
            let mut draw = |frame: &Frame| gpu.render_to_rgba(frame, SIZE, SIZE).unwrap();
            let bare = draw(&without_roof(&frame));
            let light = row(&draw(&frame), &bare);
            let leaps = light.windows(2).map(|v| (v[1] - v[0]).abs());
            let leap = leaps.fold(0.0, f32::max);
            println!("{name} slant {slant}: {leap}");
            assert!(leap < 0.09, "{name} slant {slant}: {leap}");
            // The ground alone is as bright as under a sharp sun, which shades nothing here.
            let mut sharp = without_roof(&frame);
            sharp.csm.as_mut().unwrap().softness = 0.0;
            let darkest = row(&bare, &draw(&sharp)).into_iter().fold(1.0, f32::min);
            assert!(darkest > 0.97, "{name} slant {slant}: {darkest}");
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn no_softness_is_the_picture_of_before() {
    for (name, mut gpu) in renderers() {
        let mut frame = ground(3.0, 0.0, 0.3);
        let sharp = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        let bare = gpu.render_to_rgba(&without_roof(&frame), SIZE, SIZE);
        let edge = width(&sharp, &bare.unwrap());
        assert!(edge < 0.12, "{name}: {edge}");
        frame.csm.as_mut().unwrap().softness = 0.3;
        let soft = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_ne!(sharp.rgba, soft.rgba);
        frame.csm.as_mut().unwrap().softness = 0.0;
        let again = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_eq!(sharp.rgba, again.rgba, "{name}");
    }
}
