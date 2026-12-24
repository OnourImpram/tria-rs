//! Actual CPU color/depth regressions: a MASK includes the authored vertex
//! alpha in directional, spot and point shadow maps, with a strict cutoff.
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    CsmSettings, Draw, Frame, LightShadow, Material, PointLight, SoftwareFramebuffer, SpotLight,
    Stage, Texture,
};
use tria_scene::{Node, Scene};
fn mesh(vertex: Option<f32>, size: f32) -> MeshData {
    let mut m = MeshData::plane(size, size).unwrap();
    if let Some(a) = vertex {
        m.set_colors(Some(vec![[1., 1., 1., a]; m.vertices().len()]))
            .unwrap();
    }
    m
}
fn gradient_mesh(size: f32) -> MeshData {
    let mut m = MeshData::plane(size, size).unwrap();
    let colors = m
        .vertices()
        .iter()
        .map(|v| [1., 1., 1., v.position.x / size + 0.5])
        .collect();
    m.set_colors(Some(colors)).unwrap();
    m
}
fn mat(factor: f32, cutoff: f32, texture: Option<u8>) -> Material {
    Material {
        unlit: true,
        base_color: [1., 1., 1., factor],
        alpha_cutoff: Some(cutoff),
        double_sided: true,
        texture: texture
            .map(|a| Arc::new(Texture::new(2, 2, [255, 255, 255, a].repeat(4)).unwrap())),
        ..Default::default()
    }
}
fn draw(mesh: MeshData, mat: Material, z: f32) -> Draw {
    Draw::new(
        Scene::new().add_root(Node::new("shadow alpha")).unwrap(),
        Arc::new(mesh),
        Arc::new(mat),
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
}
fn directional(caster: MeshData, material: Material) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.);
    f.clear = [0., 0., 0., 1.];
    f.sun.direction = Vec3::new(1., 0., -1.).try_normalize().unwrap();
    f.sun.color = [5.; 3];
    f.ambient = [0.06; 3];
    f.csm = Some(CsmSettings {
        resolution: 256,
        cascade_count: 1,
        ..Default::default()
    });
    f.draws.push(draw(
        MeshData::plane(2., 2.).unwrap(),
        Material::default(),
        0.75,
    ));
    f.draws.push(draw(caster, material, 0.25));
    f
}
fn local(caster: MeshData, material: Material, point: bool) -> Frame {
    let mut s = Stage::default();
    s.lights.sun = None;
    s.csm = Some(CsmSettings {
        resolution: 256,
        ..Default::default()
    });
    let add = |stage: &mut Stage, m: MeshData, material: Material, at: Vec3| {
        let mesh = stage.meshes.insert(m);
        let material = stage.materials.insert(material);
        let mut n = Node::new("shadow alpha");
        n.transform_mut().set_translation(at);
        let id = stage.scene.add_root(n).unwrap();
        stage.attach(id, mesh, material).unwrap();
    };
    add(
        &mut s,
        MeshData::cuboid(12., 1., 12.).unwrap(),
        Material {
            roughness: 1.,
            ..Default::default()
        },
        Vec3::Y * (-0.5),
    );
    let down = Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap();
    add(
        &mut s,
        caster.transformed(Mat4::from_quat(down).unwrap()).unwrap(),
        material,
        Vec3::Y * 3.,
    );
    if point {
        s.lights.points.push(PointLight {
            position: Vec3::Y * 6.,
            color: [1.; 3],
            intensity: 60.,
            range: 20.,
        });
        s.lights.point_shadows.push(LightShadow {
            light: 0,
            ..Default::default()
        });
    } else {
        s.lights.spots.push(SpotLight {
            position: Vec3::Y * 6.,
            direction: -Vec3::Y,
            color: [1.; 3],
            intensity: 60.,
            range: 20.,
            inner_angle: 0.6,
            outer_angle: 0.7,
        });
        s.lights.spot_shadows.push(LightShadow {
            light: 0,
            ..Default::default()
        });
    }
    let eye = Vec3::Y * 20.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, -Vec3::Z).unwrap();
    let projection = Mat4::orthographic_rh_zo(-5., 5., -5., 5., 0.1, 40.).unwrap();
    let mut f = s.extract_with_camera(view, projection, eye, true).unwrap();
    f.ambient = [0.; 3];
    f
}
fn frame(mode: &str, caster: MeshData, material: Material) -> Frame {
    if mode == "directional" {
        directional(caster, material)
    } else {
        local(caster, material, mode == "point")
    }
}
fn picture(f: &Frame, size: u32) -> SoftwareFramebuffer {
    let mut im = SoftwareFramebuffer::new(size, size).unwrap();
    im.render_with_workers(f, 1).unwrap();
    im
}
#[test]
fn constant_vertex_alpha_matches_material_factor_in_all_cpu_shadow_maps() {
    let mut wrong = Vec::new();
    let mixed_alpha = 0.25_f32 * (128.0 / 255.0);
    for mode in ["directional", "spot", "point"] {
        let side = if mode == "directional" { 0.34 } else { 2. };
        for (vertex, factor, texture, cutoff) in [
            (0., 1., None, 0.5),
            (0.25, 1., None, 0.5),
            (0.5, 1., None, 0.5),
            (0.5, 1., None, 0.5_f32.next_up()),
            (1., 1., None, 1.),
            (0.5, 0.5, Some(128), mixed_alpha),
            (0.5, 0.5, Some(128), mixed_alpha.next_up()),
        ] {
            let actual_frame = frame(mode, mesh(Some(vertex), side), mat(factor, cutoff, texture));
            let expected_frame = frame(
                mode,
                mesh(None, side),
                mat(factor * vertex, cutoff, texture),
            );
            let (size, shade, lit, center) = if mode == "directional" {
                (128, [32, 64], [96, 64], [64, 64])
            } else {
                (160, [104, 80], [132, 80], [80, 80])
            };
            let actual = picture(&actual_frame, size);
            let expected = picture(&expected_frame, size);
            let sample = |image: &SoftwareFramebuffer, [x, y]: [u32; 2]| {
                image.pixels()[(y * size + x) as usize]
            };
            let diff = actual
                .pixels()
                .iter()
                .zip(expected.pixels())
                .filter(|(a, b)| a != b)
                .count();
            let depth_eq = actual.depth() == expected.depth();
            let row = format!(
                "{mode} vertex={vertex:?} factor={factor:?} texture={texture:?} cutoff={cutoff:?}: shade actual/expected={}/{}, lit={}/{}, center actual/expected={:?}/{:?}; differing_pixels={diff}, depth_exact={depth_eq}",
                sample(&actual, shade)[0],
                sample(&expected, shade)[0],
                sample(&actual, lit)[0],
                sample(&expected, lit)[0],
                sample(&actual, center),
                sample(&expected, center)
            );
            println!("{row}");
            assert!(depth_eq, "main color mask/depth must be equivalent");
            let authored_alpha = factor * vertex * texture.map_or(1., |a| f32::from(a) / 255.);
            if authored_alpha >= cutoff {
                assert!(
                    sample(&expected, lit)[0] > sample(&expected, shade)[0].saturating_add(30),
                    "meaningful opaque/equality shadow control"
                );
            } else {
                assert!(
                    sample(&expected, shade)[0] > 100,
                    "reference really lets light through"
                );
            }
            if diff != 0 {
                wrong.push(row);
            }
        }
    }
    assert!(wrong.is_empty(), "COLOR_0 ghost shadows: {wrong:#?}");
}

#[test]
fn varying_vertex_alpha_preserves_the_shadow_hole_on_only_one_side() {
    for mode in ["directional", "spot", "point"] {
        let (size, side, left, right) = if mode == "directional" {
            (128, 0.34, [26, 64], [38, 64])
        } else {
            (160, 2., [56, 80], [104, 80])
        };
        let gradient = picture(&frame(mode, gradient_mesh(side), mat(1., 0.5, None)), size);
        let open = picture(&frame(mode, mesh(None, side), mat(0., 0.5, None)), size);
        let opaque = picture(&frame(mode, mesh(None, side), mat(1., 0.5, None)), size);
        let pixel =
            |im: &SoftwareFramebuffer, [x, y]: [u32; 2]| im.pixels()[(y * size + x) as usize][0];
        let (left_lit, right_lit) = (pixel(&gradient, left), pixel(&gradient, right));
        println!(
            "{mode} gradient left/right={left_lit}/{right_lit}; open={}/{}, opaque={}/{}",
            pixel(&open, left),
            pixel(&open, right),
            pixel(&opaque, left),
            pixel(&opaque, right)
        );
        assert_eq!(left_lit, pixel(&open, left), "left hole transmits light");
        assert_eq!(
            right_lit,
            pixel(&opaque, right),
            "right opaque region casts shadow"
        );
        assert!(left_lit > pixel(&opaque, left).saturating_add(30));
        assert!(pixel(&open, right) > right_lit.saturating_add(30));
    }
}
