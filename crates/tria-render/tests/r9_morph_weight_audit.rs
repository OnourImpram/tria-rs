//! The culling, reference raster, and picking paths must describe the same
//! morph geometry, even when a small valid weight has a large world delta.
use tria_geometry::{MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Material, SoftwareFramebuffer, Stage};
use tria_scene::Node;

const SIZE: [u32; 2] = [64, 64];

fn fixture(rest_x: f32, delta_x: f32, weight: f32) -> Stage {
    let mut stage = Stage::default();
    let id = stage.scene.add_root(Node::new("morph")).unwrap();
    let mesh = MeshData::from_vertices(
        [(-0.25, -0.25), (0.25, -0.25), (0., 0.25)]
            .map(|(x, y)| Vertex {
                position: Vec3::new(rest_x + x, y, 0.5),
                normal: Vec3::Z,
                uv: [x + 0.5, y + 0.5],
            })
            .to_vec(),
        vec![0, 1, 2],
    )
    .unwrap()
    .with_morph_targets(vec![MorphTarget {
        position_deltas: vec![[delta_x, 0., 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    let mesh = stage.meshes.insert(mesh);
    let mat = stage.materials.insert(Material {
        unlit: true,
        base_color: [1., 0., 0., 1.],
        ..Default::default()
    });
    stage.attach(id, mesh, mat).unwrap();
    stage.set_node_morph_weights(id, vec![weight]);
    stage
}

#[test]
fn small_finite_morph_weights_have_mathematically_correct_bounds_raster_and_picks() {
    let mut rejected = Vec::new();
    for (weight, delta) in [
        (0., 4e6),
        (0.5, 4.),
        (5e-7, 4e6),
        (1e-6, 2e6),
        (-5e-7, 4e6),
        (-1e-6, 2e6),
    ] {
        let shift = weight * delta;
        for (label, rest) in [("outgoing", 0.), ("incoming", -shift)] {
            let stage = fixture(rest, delta, weight);
            let expected = fixture(rest + shift, 0., 0.);
            let c = stage.extract(Mat4::IDENTITY, Vec3::Z, true).unwrap();
            let u = stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
            let r = expected.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
            let render = |frame| {
                let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
                im.render(frame).unwrap();
                im
            };
            let [ci, ui, ri] = [&c, &u, &r].map(render);
            let covered =
                |im: &SoftwareFramebuffer| im.depth().iter().filter(|&&d| d < 1.0).count();
            let picks = [&c, &u, &r].map(|f| f.pick_pixel([32, 32], SIZE).unwrap().is_some());
            let prepared = [&c, &u, &r].map(|f| {
                f.pixel_picker(SIZE)
                    .unwrap()
                    .pick_pixel([32, 32])
                    .unwrap()
                    .is_some()
            });
            let ray = Ray::new(Vec3::Z, -Vec3::Z).unwrap();
            let ray_picks = [&c, &u, &r].map(|f| {
                let direct = f.pick(ray).is_some();
                assert_eq!(f.picker().unwrap().pick(ray).is_some(), direct);
                direct
            });
            let identical = ci == ui
                && ui == ri
                && picks == [picks[2]; 3]
                && picks == prepared
                && ray_picks == picks;
            println!(
                "{label} weight={weight} delta={delta} shift={shift} cull_draws={} colored cull/full/reference={}/{}/{} center single/prepared={picks:?}/{prepared:?} exact={identical}",
                c.draws.len(),
                covered(&ci),
                covered(&ui),
                covered(&ri)
            );
            if !identical {
                rejected.push((label, weight));
            }
        }
    }
    assert!(rejected.is_empty(), "mismatched poses: {rejected:?}");
}

#[test]
fn small_morphs_move_casters_in_the_cpu_shadow_pass() {
    use std::sync::Arc;
    use tria_render::{CsmSettings, Draw, Frame};
    use tria_scene::Scene;

    let receiver = Arc::new(MeshData::plane(2., 2.).unwrap());
    let caster = MeshData::plane(0.34, 0.34).unwrap();
    let morph = Arc::new(
        caster
            .clone()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[1e6, 0., 0.]; caster.vertices().len()],
                ..Default::default()
            }])
            .unwrap(),
    );
    let make_caster = |mesh: Arc<MeshData>, w| {
        let node = Scene::new().add_root(Node::new("shadow caster")).unwrap();
        Draw::new(
            node,
            mesh,
            Arc::new(Material::default()),
            Mat4::from_translation(Vec3::Z * 0.25),
        )
        .unwrap()
        .with_morph_weights(vec![w])
    };
    let mut frame = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.);
    frame.sun.direction = Vec3::new(1., 0., -1.).try_normalize().unwrap();
    frame.sun.color = [5.; 3];
    frame.ambient = [0.06; 3];
    frame.csm = Some(CsmSettings {
        resolution: 256,
        ..Default::default()
    });
    frame.draws.push(
        Draw::new(
            Scene::new().add_root(Node::new("receiver")).unwrap(),
            receiver,
            Arc::new(Material::default()),
            Mat4::from_translation(Vec3::Z * 0.75),
        )
        .unwrap(),
    );
    let render = |f: &Frame| {
        let mut im = SoftwareFramebuffer::new(128, 128).unwrap();
        im.render(f).unwrap();
        im
    };
    let no_caster = render(&frame);
    frame.shadow_casters = vec![make_caster(morph.clone(), 0.)];
    let rest = render(&frame);
    assert_ne!(no_caster, rest, "control must cast a visible shadow");
    for w in [5e-7, -5e-7, 1e-6, -1e-6] {
        let baked = Arc::new(
            MeshData::from_vertices(
                caster
                    .vertices()
                    .iter()
                    .map(|v| Vertex {
                        position: v.position + Vec3::X * (1e6 * w),
                        ..*v
                    })
                    .collect(),
                caster.indices().to_vec(),
            )
            .unwrap(),
        );
        frame.shadow_casters = vec![make_caster(baked, 0.)];
        let expected = render(&frame);
        frame.shadow_casters = vec![make_caster(morph.clone(), w)];
        assert_ne!(expected, rest, "posed caster must move its shadow at {w}");
        assert_eq!(render(&frame), expected, "shadow-only deformation at {w}");
    }
}
