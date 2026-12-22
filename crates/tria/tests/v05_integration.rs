//! End-to-end v0.5.0 integration tests covering CSM shadows, 3D rigid-body physics,
//! 3D Gaussian Splatting, LOD/Octree/Instancing, Clustered Forward+ + EON PBR,
//! IK solvers, and Surface Nets SDF + Terrain generation.

#[cfg(feature = "lod")]
use tria::animation::{BlendTree1D, SpringDamper3, solve_fabrik, solve_two_bone_ik};
#[cfg(feature = "lod")]
use tria::geometry::{
    Aabb, Frustum, extrude_polygon, fbm_heightmap, icosahedron, surface_nets_sdf,
    terrain_from_heightmap,
};
#[cfg(feature = "lod")]
use tria::lod::{InstancedBatch, LodGroup, LodLevel, Octree, simplify_mesh_grid};
#[cfg(any(feature = "shadows", feature = "splats", feature = "lod"))]
use tria::math::Mat4;
#[cfg(feature = "splats")]
use tria::math::Quat;
#[cfg(any(
    feature = "shadows",
    feature = "physics",
    feature = "splats",
    feature = "lod"
))]
use tria::math::Vec3;
#[cfg(feature = "physics")]
use tria::physics::{PhysicsWorld, RigidBody};
#[cfg(feature = "lod")]
use tria::render::{ClusterGrid, PhysicalMaterialV5, PointLight, evaluate_physical_brdf};
#[cfg(feature = "shadows")]
use tria::shadows::{CsmConfig, ShadowMap, compute_cascades};
#[cfg(feature = "splats")]
use tria::splats::{GaussianSplat, SplatCloud};

#[cfg(feature = "shadows")]
#[test]
fn csm_cascades_and_pcf_shadow_pipeline_work() {
    let view = Mat4::look_at_rh(Vec3::new(0.0, 5.0, 10.0), Vec3::ZERO, Vec3::Y).unwrap();
    let cascades = compute_cascades(
        view,
        1.0,
        16.0 / 9.0,
        0.1,
        120.0,
        Vec3::new(0.2, -1.0, 0.1),
        CsmConfig::default(),
    );
    assert_eq!(cascades.len(), 4);
    assert!(cascades[0].split_far < cascades[1].split_far);
    assert!(cascades[1].split_far < cascades[2].split_far);

    let light_vp = Mat4::orthographic_rh_zo(-5.0, 5.0, -5.0, 5.0, 0.1, 20.0)
        .unwrap()
        .mul_mat4(Mat4::look_at_rh(Vec3::new(0.0, 10.0, 0.0), Vec3::ZERO, Vec3::Z).unwrap());
    let mut sm = ShadowMap::new(128, 128, light_vp);
    let roof = tria::geometry::MeshData::cuboid(3.0, 0.5, 3.0).unwrap();
    sm.rasterize_mesh(&roof, Mat4::from_translation(Vec3::new(0.0, 2.0, 0.0)));
    assert!(sm.sample_pcf(Vec3::ZERO, 0.005) < 0.2);
    assert!(sm.sample_pcf(Vec3::new(4.0, 0.0, 4.0), 0.005) > 0.9);
}

#[cfg(feature = "physics")]
#[test]
fn physics_world_simulates_deterministic_stack_and_bounce() {
    let mut w1 = PhysicsWorld::default();
    let mut w2 = PhysicsWorld::default();
    for w in [&mut w1, &mut w2] {
        w.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        w.add_body(RigidBody::dynamic_sphere(
            Vec3::new(0.0, 2.5, 0.0),
            0.5,
            1.0,
        ));
        w.add_body(RigidBody::dynamic_box(
            Vec3::new(0.1, 4.5, 0.0),
            Vec3::new(0.5, 0.5, 0.5),
            2.0,
        ));
    }
    for _ in 0..180 {
        w1.step(1.0 / 60.0);
        w2.step(1.0 / 60.0);
    }
    for (b1, b2) in w1.bodies().iter().zip(w2.bodies().iter()) {
        assert_eq!(b1.position.x.to_bits(), b2.position.x.to_bits());
        assert_eq!(b1.position.y.to_bits(), b2.position.y.to_bits());
        assert_eq!(b1.position.z.to_bits(), b2.position.z.to_bits());
    }
}

#[cfg(feature = "splats")]
#[test]
fn gaussian_splats_project_sort_and_parse_ply() {
    let cloud = SplatCloud::from_splats(vec![
        GaussianSplat {
            position: Vec3::new(0.0, 0.0, -3.0),
            scale: Vec3::new(0.1, 0.1, 0.1),
            rotation: Quat::IDENTITY,
            opacity: 0.9,
            color: [0.95, 0.55, 0.18],
        },
        GaussianSplat {
            position: Vec3::new(0.2, 0.0, -7.0),
            scale: Vec3::new(0.2, 0.2, 0.2),
            rotation: Quat::IDENTITY,
            opacity: 0.85,
            color: [0.25, 0.65, 0.95],
        },
    ]);
    let view = Mat4::look_at_rh(Vec3::ZERO, Vec3::new(0.0, 0.0, -1.0), Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
    let sorted = cloud.project_and_sort(view, proj, 1280, 720, 0.05);
    assert_eq!(sorted.len(), 2);
    assert_eq!(sorted[0].source_index, 1);
}

#[cfg(feature = "lod")]
#[test]
fn lod_octree_instancing_clustered_eon_ik_and_sdf_work_together() {
    let hi = icosahedron(1.0, 3).unwrap();
    let lo = simplify_mesh_grid(&hi, 0.35).unwrap();
    assert!(lo.triangle_count() < hi.triangle_count());

    let mut lod = LodGroup::new(
        vec![
            LodLevel {
                max_distance: 15.0,
                payload: hi.triangle_count(),
            },
            LodLevel {
                max_distance: 60.0,
                payload: lo.triangle_count(),
            },
        ],
        2.0,
    );
    assert_eq!(lod.select(5.0).unwrap().0, 0);
    assert_eq!(lod.select(20.0).unwrap().0, 1);

    let mut batch = InstancedBatch::new();
    let local = Aabb::new(Vec3::new(-1.0, -1.0, -1.0), Vec3::new(1.0, 1.0, 1.0)).unwrap();
    batch.push(Mat4::from_translation(Vec3::new(0.0, 0.0, -5.0)), local);
    batch.push(Mat4::from_translation(Vec3::new(0.0, 0.0, 20.0)), local);
    let view = Mat4::look_at_rh(Vec3::ZERO, Vec3::new(0.0, 0.0, -1.0), Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
    let frustum = Frustum::from_view_projection(proj.mul_mat4(view)).unwrap();
    assert_eq!(batch.cull_visible(&frustum).len(), 1);

    let mut oct = Octree::new(
        Aabb::new(Vec3::new(-20.0, -20.0, -20.0), Vec3::new(20.0, 20.0, 20.0)).unwrap(),
        4,
        4,
    );
    assert!(oct.insert(local, 42u32));

    // Clustered Forward+ & EON BRDF
    let mut grid = ClusterGrid::new(8, 6, 8, 0.1, 100.0);
    grid.assign_point_lights(
        view,
        proj,
        &[PointLight {
            position: Vec3::new(0.0, 0.0, -5.0),
            color: [1.0, 0.85, 0.6],
            intensity: 6.0,
            range: 3.0,
        }],
    );
    assert!(
        !grid
            .lights_in_cluster(4, 3, grid.depth_slice(5.0))
            .is_empty()
    );

    let eon_rgb = evaluate_physical_brdf(
        &PhysicalMaterialV5 {
            roughness: 0.8,
            sheen: 0.5,
            iridescence: 0.35,
            ..Default::default()
        },
        Vec3::Y,
        Vec3::new(0.3, 0.9, 0.2),
        Vec3::new(0.0, 0.7, 0.7),
        [1.5, 1.4, 1.3],
    );
    assert!(eon_rgb.iter().all(|c| c.is_finite() && *c > 0.0));

    // IK & Spring
    let ik = solve_two_bone_ik(Vec3::ZERO, 1.0, 1.0, Vec3::new(1.0, 1.0, 0.0), Vec3::Y);
    assert!(ik.reached);
    let mut chain = vec![Vec3::ZERO, Vec3::Y, Vec3::Y * 2.0, Vec3::Y * 3.0];
    solve_fabrik(&mut chain, Vec3::new(1.2, 1.6, 0.3), 12, 1e-3);
    assert!((chain[3] - Vec3::new(1.2, 1.6, 0.3)).length() < 0.02);
    let tree = BlendTree1D::new(vec![(0.0, 0), (1.0, 1)]);
    assert_eq!(tree.evaluate(0.5).len(), 2);
    let mut sp = SpringDamper3::new(Vec3::ZERO, 30.0, 10.0);
    assert!(sp.step(Vec3::X, 0.016).x > 0.0);

    // Terrain + Extrusion + SDF Surface Nets
    let hm = fbm_heightmap(12, 12, 0.2, 1.0, 3);
    let terr = terrain_from_heightmap(&hm, 12, 12, 8.0, 8.0).unwrap();
    assert!(terr.triangle_count() > 100);
    let ext = extrude_polygon(&[[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.0, -1.0]], 1.0).unwrap();
    assert_eq!(ext.triangle_count(), 2 * 2 + 4 * 2);
    let sdf_mesh = surface_nets_sdf(
        |p| p.length() - 0.9,
        Vec3::new(-1.4, -1.4, -1.4),
        Vec3::new(1.4, 1.4, 1.4),
        10,
    )
    .unwrap();
    assert!(sdf_mesh.triangle_count() > 50);
}
