//! Planes that cut meshes open, on both tiers and beside the CPU renderer.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClipCaps, ClipPlane, CsmSettings, Draw, LineStyle, Material, PointStyle, ShadingModel,
    SizeUnit, SoftwareFramebuffer, Texture,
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

/// A solid with a hole and a smaller one within it, a mirrored one, and a sheet seen from behind.
fn solids(caps: Option<ClipCaps>) -> Frame {
    let mut frame = spheres();
    frame.draws.clear();
    frame.sun.direction = Vec3::new(0.3, 0.5, 1.0).try_normalize().unwrap();
    let mut add = |mesh: MeshData, color: [f32; 3], model: Mat4, double_sided: bool| {
        let id = Scene::new().add_root(Node::new("Solid")).unwrap();
        let [r, g, b] = color;
        let material = Material {
            base_color: [r, g, b, 1.0],
            roughness: 0.8,
            double_sided,
            texture: Some(Arc::new(
                Texture::new(2, 1, vec![255, 255, 255, 255, 90, 90, 90, 255]).unwrap(),
            )),
            ..Default::default()
        };
        let draw = Draw::new(id, Arc::new(mesh), Arc::new(material), model);
        frame.draws.push(draw.unwrap());
    };
    let at = |x, y, z| Mat4::from_translation(Vec3::new(x, y, z));
    let ball = |radius| MeshData::uv_sphere(radius, 64, 48).unwrap();
    add(ball(0.9), [0.9, 0.3, 0.2], at(-0.9, 0.6, 0.0), false);
    add(ball(0.5), [0.2, 0.7, 0.9], at(-0.9, 0.6, 0.0), false);
    let mirror = Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0));
    let ring = tria_geometry::torus(0.6, 0.25, 64, 32).unwrap();
    add(
        ring,
        [0.3, 0.9, 0.3],
        at(1.0, 0.5, 0.0).mul_mat4(mirror),
        false,
    );
    let sheet = MeshData::cuboid(1.2, 0.6, 0.01).unwrap();
    add(sheet, [0.8, 0.8, 0.2], at(0.0, -1.2, 0.0), true);
    frame.clip_planes = vec![plane(0.0, 0.0, -2.0, 0.2)];
    frame.clip_caps = caps;
    frame
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_cut_through_a_solid_is_filled() {
    for (name, mut gpu) in renderers() {
        let mut draw = |frame: &Frame| gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
        let open = draw(&solids(None));
        for (i, caps) in [ClipCaps::Material, ClipCaps::Color([0.7, 0.1, 0.8])]
            .into_iter()
            .enumerate()
        {
            for parallel in [false, true] {
                let mut frame = solids(Some(caps));
                if parallel {
                    let eye = Vec3::new(1.0, 1.5, 5.0);
                    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
                    let box_ = Mat4::orthographic_rh_zo(-2.2, 2.2, -2.2, 2.2, 0.1, 30.0).unwrap();
                    let draws = std::mem::take(&mut frame.draws);
                    let planes = std::mem::take(&mut frame.clip_planes);
                    frame = Frame::new_with_camera(view, box_, eye);
                    (frame.draws, frame.clip_planes) = (draws, planes);
                    frame.clip_caps = Some(caps);
                }
                let filled = draw(&frame);
                let wrong = apart(&filled, &software(&frame));
                println!("{name}, caps {i}, parallel {parallel}: {wrong} pixels beside the CPU");
                assert!(wrong < 60, "{name}: {wrong}");
                assert!(parallel || apart(&filled, &open) > 2000, "{name}");
            }
        }
        // The cut is a plane: one light, one normal, so one color but for the highlight.
        let mut frame = solids(Some(ClipCaps::Color([0.7, 0.1, 0.8])));
        frame.draws.truncate(1);
        for draw in &mut frame.draws {
            let mut material = Material::clone(&draw.material);
            material.roughness = 1.0;
            material.specular = 0.0;
            draw.material = Arc::new(material);
        }
        let flat = draw(&frame);
        let mut counts = std::collections::HashMap::new();
        for pixel in flat.as_chunks::<4>().0 {
            *counts.entry(*pixel).or_insert(0) += 1;
        }
        let ground = flat[..4].try_into().unwrap();
        counts.remove::<[u8; 4]>(&ground);
        assert!(counts.values().max().unwrap() > &1500, "{name}: {counts:?}");
        // Nothing is cut, so nothing changes, inside of the solid or outside.
        let mut whole = solids(Some(ClipCaps::Material));
        whole.clip_planes = vec![plane(0.0, 0.0, -1.0, 9.0)];
        let mut plain = whole.clone();
        plain.clip_caps = None;
        plain.clip_planes.clear();
        assert_eq!(apart(&draw(&whole), &draw(&plain)), 0, "{name}");
        let within = Vec3::new(-0.9, 0.6, 0.7);
        for frame in [&mut whole, &mut plain] {
            let view = Mat4::look_at_rh(within, Vec3::new(1.0, 0.5, 0.0), Vec3::Y).unwrap();
            let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 30.0).unwrap();
            let (draws, planes, caps) = (
                frame.draws.clone(),
                frame.clip_planes.clone(),
                frame.clip_caps,
            );
            *frame = Frame::new_with_camera(view, projection, within);
            (frame.draws, frame.clip_planes, frame.clip_caps) = (draws, planes, caps);
        }
        assert_eq!(
            apart(&draw(&whole), &draw(&plain)),
            0,
            "{name}, from within"
        );
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn planes_cut_shadows_when_asked() {
    for (name, mut gpu) in renderers() {
        let mut draw = |frame: &Frame| gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
        let mut frame = spheres();
        let ground = MeshData::cuboid(12.0, 0.1, 12.0).unwrap();
        let id = Scene::new().add_root(Node::new("Ground")).unwrap();
        let model = Mat4::from_translation(Vec3::new(0.0, -2.0, 0.0));
        let material = Arc::new(Material::default());
        let floor = Draw::new(id, Arc::new(ground), material, model).unwrap();
        // Before the ball that is seen through.
        frame.draws.insert(0, floor);
        // The CPU has maps of 512 texels at most.
        frame.csm = Some(CsmSettings {
            resolution: 512,
            max_distance: 12.0,
            ..Default::default()
        });
        frame.clip_shadows = true;
        // Everything above the ground is cut away, and its shadow with it.
        frame.clip_planes = vec![plane(0.0, -1.0, 0.0, -1.9)];
        let mut bare = frame.clone();
        bare.draws.truncate(1);
        assert_eq!(draw(&frame), draw(&bare), "{name}");
        assert_eq!(software(&frame), software(&bare), "{name}");
        // Half of each.
        frame.clip_planes = vec![plane(0.0, 0.0, -1.0, 0.1)];
        let half = draw(&frame);
        let beside = apart(&half, &software(&frame));
        frame.clip_shadows = false;
        let whole = draw(&frame);
        println!(
            "{name}: {beside} beside the CPU, {} with whole shadows",
            apart(&half, &whole)
        );
        // Balls in their own shadow, where the two maps have their texels elsewhere.
        assert!(beside * 2 < apart(&half, &whole), "{name}");
    }
}

/// Lines and points of one pixel, wide lines and sprites, on a plane that goes through the eye. So
/// one half of the picture is that of the whole, and the other half is empty.
#[test]
#[ignore = "requires WebGPU adapter"]
fn planes_cut_lines_points_and_sprites() {
    use tria_geometry::{Topology, Vertex};
    let eye = Vec3::new(0.0, 0.0, 5.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 30.0).unwrap();
    let mesh = |topology| {
        let vertices = (0..64).map(|i| {
            let turn = i as f32 * 2.4;
            let far = 0.2 + 0.025 * i as f32;
            Vertex {
                position: Vec3::new(turn.cos() * far, turn.sin() * far, (i % 5) as f32 * 0.3),
                normal: Vec3::Z,
                uv: [0.0, 0.0],
            }
        });
        let mesh =
            MeshData::from_vertices_with_topology(vertices.collect(), (0..64).collect(), topology);
        Arc::new(mesh.unwrap())
    };
    let (lines, points) = (mesh(Topology::LineList), mesh(Topology::PointList));
    let wide = |units, width| LineStyle {
        width,
        units,
        ..Default::default()
    };
    let sprite = PointStyle {
        size: [0.5, 0.3],
        rotation: 0.4,
        ..Default::default()
    };
    let kinds = [
        ("line", lines.clone(), None, None),
        ("point", points.clone(), None, None),
        (
            "wide line",
            lines.clone(),
            Some(wide(SizeUnit::Pixels, 7.0)),
            None,
        ),
        (
            "line in the world",
            lines,
            Some(wide(SizeUnit::World, 0.1)),
            None,
        ),
        ("sprite", points, None, Some(sprite)),
    ];
    let mut gpus = renderers();
    for (kind, mesh, line, point) in kinds {
        for blend in [false, true] {
            let mut frame = Frame::new_with_camera(view, projection, eye);
            frame.clear = [0.0, 0.0, 0.0, 1.0];
            let material = Material {
                base_color: [0.9, 0.6, 0.2, if blend { 0.5 } else { 1.0 }],
                unlit: true,
                blend,
                line,
                point,
                ..Default::default()
            };
            let id = Scene::new().add_root(Node::new("Lines")).unwrap();
            let draw = Draw::new(id, mesh.clone(), Arc::new(material), Mat4::IDENTITY);
            frame.draws.push(draw.unwrap());
            let mut cut = frame.clone();
            // The second cuts nothing here.
            cut.clip_planes = vec![plane(2.0, 0.0, 0.0, 0.0), plane(0.0, 0.0, 1.0, 9.0)];
            let check = |way: &str, draw: &mut dyn FnMut(&Frame) -> Vec<u8>| {
                let (whole, cut) = (draw(&frame), draw(&cut));
                let half = SIZE as usize / 2;
                let (mut wrong, mut seen) = (0, 0);
                let pixels = whole.as_chunks::<4>().0.iter().zip(cut.as_chunks::<4>().0);
                for (i, (whole, cut)) in pixels.enumerate() {
                    let x = i % SIZE as usize;
                    // The pixels beside the plane, where a line may end in either.
                    if x + 1 == half || x == half {
                        continue;
                    }
                    let wanted = if x > half { *whole } else { [0, 0, 0, 255] };
                    let near = cut.iter().zip(wanted).all(|(a, b)| a.abs_diff(b) <= 1);
                    wrong += usize::from(!near);
                    seen += usize::from(x > half && whole[0] > 0);
                }
                // An edge that begins at the plane is rounded anew, which may flip a pixel on it.
                assert!(
                    wrong * 500 <= seen && seen > 25,
                    "{kind}, {way}, blend {blend}: {wrong} of {seen}"
                );
            };
            check("software", &mut |frame| software(frame));
            for (name, gpu) in &mut gpus {
                check(name, &mut |frame| {
                    gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba
                });
            }
        }
    }
}
