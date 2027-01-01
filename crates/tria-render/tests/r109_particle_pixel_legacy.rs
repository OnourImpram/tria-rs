//! Actual old supported contract: particles render but existing NodeId mesh
//! pickers intentionally omit them. This is a capability gap, not a defect.
mod r109_particle_pixel_support;
use r109_particle_pixel_support::{CASES, Case, SIZE, hit_bytes};
use tria_render::{FrameError, SoftwareFramebuffer};

#[test]
fn r109_particle_visible_coverage_and_legacy_picking_scope() {
    let out = std::env::var_os("TRIA_R109_PARTICLE_RAW").map(std::path::PathBuf::from);
    for case in CASES {
        let frame = case.frame();
        let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
        image.render_with_workers(&frame, 1).unwrap();
        let mut parallel = image.clone();
        parallel.render_with_workers(&frame, 4).unwrap();
        assert_eq!(image, parallel);
        parallel.render_with_workers(&frame, 16).unwrap();
        assert_eq!(image, parallel);
        let prepared = frame.pixel_picker(SIZE).unwrap();
        let mut expected = Vec::new();
        let mut hit_count = 0;
        let mut current_mesh_hits = 0;
        for y in 0..SIZE[1] {
            for x in 0..SIZE[0] {
                let i = (y * SIZE[0] + x) as usize;
                let (rgba, h) = case.oracle(x, y);
                assert_eq!(image.pixels()[i], rgba, "{} ({x},{y})", case.name());
                let depth: f32 = if case == Case::Blocked { 0.125 } else { 1.0 };
                assert_eq!(image.depth()[i].to_bits(), depth.to_bits());
                expected.extend(hit_bytes(h));
                hit_count += usize::from(h.is_some());
                let current = frame.pick_pixel([x, y], SIZE).unwrap();
                assert_eq!(prepared.pick_pixel([x, y]).unwrap(), current);
                if case == Case::Blocked {
                    let mesh = current.unwrap();
                    assert_eq!(mesh.draw, 0);
                    assert_eq!(mesh.depth.to_bits(), 0.125f32.to_bits());
                    current_mesh_hits += 1;
                } else {
                    assert_eq!(current, None);
                }
                assert_eq!(frame.pick_raw_point_pixel([x, y], SIZE).unwrap(), None);
            }
        }
        println!(
            "R109_PARTICLE_LEGACY case={} analytic_coverage={} mesh_hits={} raw_point_hits=0 workers_exact=true",
            case.name(),
            hit_count,
            current_mesh_hits
        );
        if let Some(root) = &out {
            std::fs::write(root.join(format!("{}.rgba", case.name())), image.rgba8()).unwrap();
            let depth: Vec<_> = image
                .depth()
                .iter()
                .flat_map(|d| d.to_bits().to_le_bytes())
                .collect();
            std::fs::write(root.join(format!("{}.depth-f32le", case.name())), depth).unwrap();
            // This file is an independently authored expected query table,
            // not an observed result from a non-existent old API.
            std::fs::write(root.join(format!("{}.oracle-picks", case.name())), expected).unwrap();
        }
    }
    println!("R109_PARTICLE_LEGACY_DONE cases=11 existing_api_preserved=true");
}

#[test]
fn r109_particle_legacy_invalid_query_controls() {
    let f = Case::Textured.frame();
    assert_eq!(f.pick_pixel([64, 32], SIZE).unwrap(), None);
    assert_eq!(f.pick_raw_point_pixel([32, 64], SIZE).unwrap(), None);
    for size in [[0, 64], [64, 0], [4097, 4096]] {
        assert!(matches!(f.pick_pixel([0, 0], size), Err(FrameError::Size)));
        assert!(matches!(f.pixel_picker(size), Err(FrameError::Size)));
    }
    let mut invalid = f;
    invalid.eye.x = f32::NAN;
    assert!(matches!(
        invalid.pick_pixel([64, 64], SIZE),
        Err(FrameError::InvalidCamera)
    ));
    // Supporting a new particle API must not replace raw-point/ray identity.
    use std::sync::Arc;
    use tria_geometry::{MeshData, Ray, Vertex};
    use tria_math::{Mat4, Vec3};
    use tria_render::{Draw, Material, RawRayPickSettings, RawRayPrimitive};
    use tria_scene::{Node, Scene};
    let mut f = Case::Textured.frame();
    let mut scene = Scene::new();
    let node = scene.add_root(Node::new("raw point control")).unwrap();
    let mesh = MeshData::from_points(
        vec![Vertex {
            position: Vec3::Z * 0.25,
            normal: Vec3::Z,
            uv: [0.25, 0.75],
        }],
        vec![0, 0],
    )
    .unwrap();
    f.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material::default()),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    let point = f.pick_raw_point_pixel([32, 32], SIZE).unwrap().unwrap();
    assert_eq!(
        (point.node, point.draw, point.occurrence, point.vertex),
        (node, 0, 0, 0)
    );
    assert_eq!(point.position, Vec3::Z * 0.25);
    assert_eq!(point.uv, [0.25, 0.75]);
    let ray = Ray::new(Vec3::ZERO, Vec3::Z).unwrap();
    let hit = f
        .pick_raw_ray(ray, RawRayPickSettings::new(0.0, 0.0, 1.0).unwrap())
        .unwrap()
        .unwrap();
    assert_eq!(hit.node, node);
    assert_eq!(
        hit.primitive,
        RawRayPrimitive::Point {
            occurrence: 0,
            vertex: 0
        }
    );
    assert_eq!(hit.ray_distance, 0.25);
    assert_eq!(hit.separation, 0.0);
    println!(
        "R109_PARTICLE_LEGACY_INVALID outside=2 bad_size=6 invalid_camera=1 raw_point=1 raw_ray=1"
    );
}
