//! Rays hit what clipping planes leave of a mesh, and the fill of a cut: at every pixel that a
//! picture shows.
use std::sync::Arc;
use tria_geometry::{MeshData, Ray, torus};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClipCaps, ClipPlane, Draw, Frame, Material, RawRayPickSettings, ShadingModel,
    SoftwareFramebuffer,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 96;

fn scene(planes: &[[f32; 4]], caps: bool, double_sided: bool) -> Frame {
    let eye = Vec3::new(1.4, 1.1, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 30.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    let mirror = Mat4::from_scale(Vec3::new(1.0, -1.0, 1.0));
    let at = |x, y, z| Mat4::from_translation(Vec3::new(x, y, z));
    // They share no space, as real parts do not.
    let parts = [
        (
            torus(0.9, 0.3, 48, 24).unwrap(),
            at(0.0, 0.3, 0.0),
            [1.0, 0.0, 0.0],
        ),
        (
            torus(0.35, 0.15, 48, 24).unwrap(),
            at(0.0, 0.3, 0.05).mul_mat4(mirror),
            [0.0, 1.0, 0.0],
        ),
        (
            MeshData::cuboid(0.4, 1.8, 0.4).unwrap(),
            at(-1.45, 0.0, -0.2),
            [0.0, 0.0, 1.0],
        ),
    ];
    for (mesh, model, [r, g, b]) in parts {
        let id = Scene::new().add_root(Node::new("Part")).unwrap();
        let material = Material {
            base_color: [r, g, b, 1.0],
            shading_model: ShadingModel::Unlit,
            double_sided,
            ..Default::default()
        };
        let draw = Draw::new(id, Arc::new(mesh), Arc::new(material), model);
        frame.draws.push(draw.unwrap());
    }
    frame.clip_planes = planes
        .iter()
        .map(|&[x, y, z, constant]| ClipPlane {
            normal: Vec3::new(x, y, z),
            constant,
        })
        .collect();
    frame.clip_caps = caps.then_some(ClipCaps::Material);
    frame
}

#[test]
fn a_ray_hits_what_the_picture_shows() {
    let cuts: [&[[f32; 4]]; 4] = [
        &[],
        &[[0.0, 0.0, -2.0, 0.3]],
        &[[-0.3, 0.0, -1.0, 0.2], [0.0, -1.0, 0.2, 0.45]],
        &[[0.0, 0.0, 1.0, -9.0]],
    ];
    for planes in cuts {
        for (caps, double_sided) in [(false, true), (true, false)] {
            let frame = scene(planes, caps, double_sided);
            let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
            target.render(&frame).unwrap();
            let back = frame.view_projection.inverse().unwrap();
            let picker = frame.picker().unwrap();
            let (mut wrong, mut seen) = (0, 0);
            let pixels = frame.pixel_picker([SIZE; 2]).unwrap();
            for (i, pixel) in target.rgba8().as_chunks::<4>().0.iter().enumerate() {
                let ndc = |v: usize| (v as f32 + 0.5) / SIZE as f32 * 2.0 - 1.0;
                let (x, y) = (ndc(i % SIZE as usize), -ndc(i / SIZE as usize));
                let far = back.transform_point(Vec3::new(x, y, 1.0)).unwrap();
                let ray = Ray::new(frame.eye, far - frame.eye).unwrap();
                let hit = frame.pick(ray);
                let other = picker.pick(ray);
                assert_eq!(hit.map(|h| h.draw), other.map(|h| h.draw));
                let nearest = picker.pick_draw_hits(ray).first().map(|h| h.draw);
                assert_eq!(hit.map(|h| h.draw), nearest);
                let shown = pixel[..3].iter().position(|c| *c > 100);
                seen += usize::from(shown.is_some());
                wrong += usize::from(shown != hit.map(|h| h.draw));
                // The one that knows pixels alone does not know what fills a cut.
                if !caps {
                    let pixel = [i as u32 % SIZE, i as u32 / SIZE];
                    let hit = frame.pick_pixel(pixel, [SIZE; 2]).unwrap();
                    let other = pixels.pick_pixel(pixel).unwrap();
                    assert_eq!(hit.map(|h| h.draw), other.map(|h| h.draw));
                    assert_eq!(hit.map(|h| h.draw), shown, "{planes:?}: {pixel:?}");
                }
                let Some(hit) = hit else { continue };
                assert!((ray.at(hit.distance) - hit.position).length() < 1e-4);
                for plane in &frame.clip_planes {
                    assert!(plane.normal.dot(hit.position) + plane.constant > -1e-4);
                }
            }
            println!("{planes:?}, caps {caps}: {wrong} of {seen}");
            assert!(
                wrong <= seen / 200,
                "{planes:?}, caps {caps}: {wrong} of {seen}"
            );
            assert!(planes == [[0.0, 0.0, 1.0, -9.0]] || seen > 500);
        }
    }
}

#[test]
fn a_filled_cut_is_hit_where_the_ray_enters_it() {
    let planes = [[0.0, 0.0, -1.0, 0.1]];
    let ray = Ray::new(Vec3::new(-1.45, 0.2, 4.0), -Vec3::Z).unwrap();
    let hit = scene(&planes, true, false).pick(ray).unwrap();
    assert_eq!(hit.draw, 2);
    // The box begins at 0, in front of the plane, so the ray meets its own side first.
    assert!((hit.position.z - 0.0).abs() < 1e-5, "{hit:?}");
    let planes = [[0.0, 0.0, -1.0, -0.15]];
    let filled = scene(&planes, true, false).pick(ray).unwrap();
    assert!((filled.position.z + 0.15).abs() < 1e-5 && (filled.distance - 4.15).abs() < 1e-5);
    // Without the fill the far side is.
    let open = scene(&planes, false, true).pick(ray).unwrap();
    assert!((open.position.z + 0.4).abs() < 1e-5, "{open:?}");
}

/// Lines and points of one pixel: a ray and a pixel meet nothing that a plane has cut away.
#[test]
fn cut_lines_and_points_are_not_hit() {
    use tria_geometry::Vertex;
    let vertex = |x: f32| Vertex {
        position: Vec3::new(x, 0.0, 0.0),
        normal: Vec3::Z,
        uv: [x, 0.0],
    };
    let ends = vec![vertex(-1.0), vertex(1.0)];
    let line = MeshData::from_lines(ends.clone(), vec![0, 1]).unwrap();
    let points = MeshData::from_points(ends, vec![0, 1]).unwrap();
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 30.0).unwrap();
    for (mesh, is_line) in [(line, true), (points, false)] {
        let mut frame = Frame::new_with_camera(view, projection, eye);
        let id = Scene::new().add_root(Node::new("Thin")).unwrap();
        let draw = Draw::new(id, Arc::new(mesh), Arc::default(), Mat4::IDENTITY);
        frame.draws.push(draw.unwrap());
        for cut in [false, true] {
            if cut {
                frame.clip_planes = vec![ClipPlane {
                    normal: Vec3::new(2.0, 0.0, 0.0),
                    constant: -0.5,
                }];
            }
            let hit = |x: f32| {
                let ray = Ray::new(eye, Vec3::new(x, 0.0, 0.0) - eye).unwrap();
                let settings = RawRayPickSettings::new(0.05, 0.0, 100.0).unwrap();
                frame.pick_raw_ray(ray, settings).unwrap()
            };
            assert_eq!(hit(-1.0).is_some(), !cut);
            let right = hit(1.0).unwrap();
            assert!((right.position.x - 1.0).abs() < 1e-5);
            if is_line {
                assert_eq!(hit(0.15).is_some(), !cut);
                let hit = hit(0.5).unwrap();
                assert!((hit.position.x - 0.5).abs() < 1e-5 && (hit.uv[0] - 0.5).abs() < 1e-5);
                assert!((hit.segment_fraction.unwrap() - 0.75).abs() < 1e-5);
            } else {
                let side = |right: bool| {
                    let mut all = (0..SIZE * SIZE).map(|i| [i % SIZE, i / SIZE]);
                    all.any(|p| {
                        (p[0] >= SIZE / 2) == right
                            && frame.pick_raw_point_pixel(p, [SIZE; 2]).unwrap().is_some()
                    })
                };
                assert_eq!([side(false), side(true)], [!cut, true]);
            }
        }
    }
}
