//! Cross-crate integration tests for Tria.rs v0.4.0.

use tria::camera::{CameraRig, FlyControls, PerspectiveCamera};
use tria::geometry::{
    Aabb, capsule, compute_smooth_normals, compute_tangents, cone, icosahedron, merge_meshes,
    torus, torus_knot, tube_along_curve,
};
use tria::math::{CatmullRomCurve3, CatmullRomType, Color, Euler, EulerOrder, Mat3, Quat, Vec3};
#[cfg(feature = "particles")]
use tria::particles::presets as particle_presets;
use tria::render::{Fog, LightingRig, PbrSurface, PointLight, SpotLight, shade_pbr_surface};
use tria::scene::{LayerMask, Node, Scene, SceneQueryIndex, SceneSnapshot, Transform};
#[cfg(feature = "shader")]
use tria::shader::{
    PbrSurfaceOutput, ShaderError, ShaderGraph, ShaderNode, presets as shader_presets,
};

#[test]
fn euler_quat_mat3_roundtrip_stays_within_tolerance() {
    let euler = Euler::new(0.45, -0.72, 0.31, EulerOrder::XYZ);
    let q = euler.to_quat();
    let m3 = Mat3::from_quat(q).unwrap();
    let p = Vec3::new(1.5, -2.25, 0.75);
    let p_q = q.rotate_vec3(p).unwrap();
    let p_m = m3.mul_vec3(p);
    assert!((p_q - p_m).length() < 1e-5);
}

#[test]
fn color_srgb_roundtrip_and_filmic_tonemapping_monotonic() {
    let hex = Color::from_hex(0xE89B2C);
    let srgb = hex.to_srgb();
    assert!((srgb[0] * 255.0 - 0xE8 as f32).abs() <= 1.0);
    assert!((srgb[1] * 255.0 - 0x9B as f32).abs() <= 1.0);
    assert!((srgb[2] * 255.0 - 0x2C as f32).abs() <= 1.0);

    let low = Color::rgb(0.2, 0.2, 0.2).aces_filmic_tonemap();
    let mid = Color::rgb(1.5, 1.5, 1.5).aces_filmic_tonemap();
    let high = Color::rgb(8.0, 8.0, 8.0).aces_filmic_tonemap();
    assert!(low.r < mid.r && mid.r < high.r && high.r <= 1.0);
}

#[test]
fn advanced_primitives_and_tbn_orthogonality() {
    let t = torus(2.0, 0.5, 12, 16).unwrap();
    let tk = torus_knot(1.2, 0.25, 32, 8, 2, 3).unwrap();
    let ico = icosahedron(1.0, 2).unwrap();
    let cn = cone(0.8, 1.8, 12).unwrap();
    let cap = capsule(0.4, 1.0, 4, 10).unwrap();
    let spline = CatmullRomCurve3::new(
        vec![
            Vec3::new(0.0, 0.0, 0.0),
            Vec3::new(1.0, 1.2, 0.5),
            Vec3::new(2.0, 0.3, 1.5),
            Vec3::new(3.0, 1.5, 2.0),
        ],
        false,
        CatmullRomType::Centripetal,
    )
    .unwrap();
    let tube = tube_along_curve(&spline, 16, 0.12, 8).unwrap();

    let merged = merge_meshes(&[&t, &tk, &ico, &cn, &cap, &tube]).unwrap();
    let smoothed = compute_smooth_normals(&merged).unwrap();
    let tangents = compute_tangents(&smoothed);
    assert_eq!(tangents.len(), smoothed.vertices().len());
    for (v, tan) in smoothed.vertices().iter().zip(tangents.iter()) {
        assert!((tan.truncate().length() - 1.0).abs() < 1e-4);
        assert!(tan.truncate().dot(v.normal).abs() < 1e-4);
    }
}

#[cfg(feature = "shader")]
#[test]
fn shader_graph_compiles_presets_and_rejects_type_errors() {
    for (graph, out) in [
        shader_presets::hologram(),
        shader_presets::marble(),
        shader_presets::toon(),
        shader_presets::water(),
    ] {
        let compiled = graph.compile_wgsl(out).unwrap();
        assert!(compiled.wgsl.contains("fn fs_main"));
    }

    let mut bad = ShaderGraph::new();
    let f = bad.add_node(ShaderNode::ConstFloat(1.0));
    let v3 = bad.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
    assert!(matches!(
        bad.compile_wgsl(PbrSurfaceOutput {
            base_color: f,
            metallic: f,
            roughness: f,
            emissive: v3,
            alpha: f,
        }),
        Err(ShaderError::TypeMismatch { .. })
    ));
}

#[cfg(feature = "particles")]
#[test]
fn particle_system_is_bitwise_deterministic() {
    let mut a = particle_presets::sparks(Vec3::ZERO, 2026);
    let mut b = particle_presets::sparks(Vec3::ZERO, 2026);
    for _ in 0..90 {
        a.step(1.0 / 60.0);
        b.step(1.0 / 60.0);
    }
    assert_eq!(a.active_count(), b.active_count());
    assert!(a.active_count() > 10);
    for (pa, pb) in a.particles().iter().zip(b.particles().iter()) {
        assert_eq!(pa.position.x.to_bits(), pb.position.x.to_bits());
        assert_eq!(pa.position.y.to_bits(), pb.position.y.to_bits());
        assert_eq!(pa.position.z.to_bits(), pb.position.z.to_bits());
    }
}

#[test]
fn multi_light_pbr_fog_and_scene_query_diff_work_end_to_end() {
    let mut rig = LightingRig::default();
    rig.points.push(PointLight {
        position: Vec3::new(1.5, 2.5, 1.5),
        color: [1.0, 0.78, 0.45],
        intensity: 8.0,
        range: 14.0,
    });
    rig.spots.push(SpotLight {
        position: Vec3::new(-2.0, 4.0, 2.0),
        direction: Vec3::new(0.4, -1.0, -0.4),
        color: [0.7, 0.85, 1.0],
        intensity: 6.0,
        range: 16.0,
        inner_angle: 0.25,
        outer_angle: 0.7,
    });
    rig.fog = Fog::Exp2 {
        color: [0.04, 0.05, 0.06],
        density: 0.05,
    };

    let surf = PbrSurface {
        base_color: [0.85, 0.45, 0.2],
        metallic: 0.6,
        roughness: 0.28,
        clearcoat: 0.4,
        clearcoat_roughness: 0.1,
        emissive: [0.0, 0.0, 0.0],
    };
    let lit = shade_pbr_surface(&rig, &surf, Vec3::ZERO, Vec3::Y, Vec3::new(0.0, 1.5, 4.0));
    assert!(lit.iter().all(|c| c.is_finite() && *c >= 0.0));

    let mut scene = Scene::new();
    let hero = scene.add_root(Node::new("hero")).unwrap();
    let mut index = SceneQueryIndex::new();
    index.add_tag(hero, "pbr");
    assert_eq!(
        index.query_nodes(&scene, LayerMask::DEFAULT, Some("pbr")),
        vec![hero]
    );
    let s1 = SceneSnapshot::capture(&scene);
    *scene.node_mut(hero).unwrap().transform_mut() =
        Transform::new(Vec3::new(0.0, 1.0, 0.0), Quat::IDENTITY, Vec3::ONE);
    let s2 = SceneSnapshot::capture(&scene);
    assert_eq!(s1.diff(&s2).transformed, vec![hero.get()]);
}

#[test]
fn camera_rig_frames_aabb_and_fly_controls_move() {
    let cam = PerspectiveCamera::new(
        Vec3::new(0.0, 0.0, 5.0),
        Vec3::ZERO,
        Vec3::Y,
        1.0,
        16.0 / 9.0,
        0.1,
        200.0,
    )
    .unwrap();
    let mut rig = CameraRig::new(cam);
    let bounds = Aabb::new(Vec3::new(-3.0, -2.0, -3.0), Vec3::new(3.0, 4.0, 3.0)).unwrap();
    rig.frame_aabb(bounds, Vec3::new(1.0, 0.7, 1.0), 1.3)
        .unwrap();
    let vp = rig.camera.view_projection_matrix().unwrap();
    let projected = vp.transform_point(bounds.center()).unwrap();
    assert!(projected.x.abs() < 1e-4 && projected.y.abs() < 1e-4);

    let mut fly = FlyControls::new(Vec3::new(0.0, 2.0, 6.0), 5.0);
    fly.translate_local(1.0, 0.0, 0.0, 0.5);
    assert!(fly.position.z < 6.0);
}
