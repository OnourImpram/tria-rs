//! Planes that cut meshes open, on both tiers and beside the CPU renderer.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClipPlane, CsmSettings, Draw, Material, ShadingModel, SoftwareFramebuffer, Texture,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 160;

fn plane(x: f32, y: f32, z: f32, constant: f32) -> ClipPlane {
    ClipPlane {
        normal: Vec3::new(x, y, z),
        constant,
    }
}

/// Four spheres: lit, without light, with a picture, and see-through.
fn spheres() -> Frame {
    let eye = Vec3::new(1.0, 1.5, 5.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 30.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.1, 0.1, 0.1, 1.0];
    let checks = [[255, 90, 30, 255], [30, 120, 255, 255]].concat();
    let material = |i: usize| Material {
        base_color: [0.9, 0.5, 0.3, if i == 3 { 0.6 } else { 1.0 }],
        double_sided: i != 1,
        blend: i == 3,
        texture: (i == 2).then(|| Arc::new(Texture::new(2, 1, checks.clone()).unwrap())),
        shading_model: if i == 1 {
            ShadingModel::Unlit
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    };
    let mesh = Arc::new(MeshData::uv_sphere(0.8, 48, 32).unwrap());
    for (i, at) in [(-1.0, 0.9), (1.0, 0.9), (-1.0, -0.9), (1.0, -0.9)]
        .into_iter()
        .enumerate()
    {
        let id = Scene::new().add_root(Node::new("Ball")).unwrap();
        let model = Mat4::from_translation(Vec3::new(at.0, at.1, 0.0));
        let draw = Draw::new(id, mesh.clone(), Arc::new(material(i)), model);
        frame.draws.push(draw.unwrap());
    }
    frame
}

fn software(frame: &Frame) -> Vec<u8> {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    target.render(frame).unwrap();
    target.rgba8().to_vec()
}

fn renderers() -> [(&'static str, Renderer); 2] {
    [("tier 0", false), ("tier 1", true)].map(|(name, force_tier1)| {
        let options = Options {
            force_tier1,
            sample_count: 1,
            ..Default::default()
        };
        let gpu = pollster::block_on(Renderer::headless(options)).unwrap();
        (name, gpu)
    })
}

/// Pixels that differ by more than two steps.
fn apart(a: &[u8], b: &[u8]) -> usize {
    let pixels = a.as_chunks::<4>().0.iter().zip(b.as_chunks::<4>().0);
    pixels
        .filter(|(a, b)| a.iter().zip(*b).any(|(a, b)| a.abs_diff(*b) > 2))
        .count()
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn planes_cut_the_same_on_every_way_to_draw() {
    let cuts = [
        vec![plane(0.0, 0.0, -1.0, 0.2)],
        vec![plane(0.0, 3.0, 0.0, 0.3), plane(1.0, 0.2, 0.1, 0.9)],
        // Nothing is left between these.
        vec![plane(1.0, 0.0, 0.0, -9.0), plane(-1.0, 0.0, 0.0, -9.0)],
    ];
    for (name, mut gpu) in renderers() {
        let mut frame = spheres();
        let mut draw = |frame: &Frame| gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
        let whole = draw(&frame);
        for (i, planes) in cuts.iter().enumerate() {
            frame.clip_planes.clone_from(planes);
            let cut = draw(&frame);
            assert!(apart(&cut, &whole) > 1000, "{name}, cut {i}");
            let wrong = apart(&cut, &software(&frame));
            println!("{name}, cut {i}: {wrong} pixels beside the CPU");
            assert!(wrong < 60, "{name}, cut {i}: {wrong}");
        }
        // The last cut leaves the ground alone.
        assert!(apart(&draw(&frame), &whole) > 5000);
        let empty = draw(&frame);
        assert!(empty.as_chunks::<4>().0.iter().all(|p| *p == empty[..4]));
        frame.clip_planes.clear();
        assert_eq!(draw(&frame), whole, "{name}");
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_cut_mesh_keeps_its_whole_shadow() {
    for (name, mut gpu) in renderers() {
        let mut frame = spheres();
        let ground = MeshData::cuboid(12.0, 0.1, 12.0).unwrap();
        let id = Scene::new().add_root(Node::new("Ground")).unwrap();
        let model = Mat4::from_translation(Vec3::new(0.0, -2.0, 0.0));
        let material = Arc::new(Material::default());
        let draw = Draw::new(id, Arc::new(ground), material, model).unwrap();
        frame.draws.push(draw);
        frame.csm = Some(CsmSettings::default());
        // Everything above the ground is cut away.
        frame.clip_planes = vec![plane(0.0, -1.0, 0.0, -1.9)];
        let image = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap().rgba;
        let mut bare = frame.clone();
        bare.draws.drain(..4);
        let bare = gpu.render_to_rgba(&bare, SIZE, SIZE).unwrap().rgba;
        assert!(apart(&image, &bare) > 200, "{name}");
        assert!(apart(&image, &software(&frame)) < 400, "{name}");
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn planes_that_say_nothing_are_refused() {
    let (_, mut gpu) = renderers().into_iter().next().unwrap();
    for planes in [
        vec![plane(0.0, 0.0, 0.0, 1.0)],
        vec![plane(f32::NAN, 0.0, 1.0, 1.0)],
        vec![plane(0.0, 1.0, 0.0, f32::INFINITY)],
        vec![plane(0.0, 1.0, 0.0, 1.0); 7],
    ] {
        let mut frame = spheres();
        frame.clip_planes = planes;
        assert!(gpu.render_to_rgba(&frame, SIZE, SIZE).is_err());
        let mut target = SoftwareFramebuffer::new(8, 8).unwrap();
        assert!(target.render(&frame).is_err());
    }
}
