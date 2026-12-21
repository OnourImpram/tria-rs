//! CSV samples for scene traversal and frame extraction. Use a release build.
use std::{hint::black_box, time::Instant};
use tria::prelude::*;
fn timed<T>(workload: &str, n: usize, iterations: usize, mut f: impl FnMut() -> T) {
    for _ in 0..5 {
        black_box(f());
    }
    for run in 0..15 {
        let t = Instant::now();
        for _ in 0..iterations {
            black_box(f());
        }
        println!(
            "{workload},{n},{run},{iterations},{}",
            t.elapsed().as_nanos() / iterations as u128
        )
    }
}
fn main() {
    println!("workload,instances,run,iterations,ns_per_iteration");
    for n in [100, 1000, 10000] {
        let mut scene = Stage::default();
        let geometry = scene
            .meshes
            .insert(MeshData::cuboid(0.25, 0.25, 0.25).unwrap());
        let material = scene.materials.insert(Material::default());
        for i in 0..n {
            let mut obj = Node::new("box");
            obj.transform_mut().set_translation(Vec3::new(
                (i % 100) as f32 - 50.,
                (i / 100) as f32 - 50.,
                -20.,
            ));
            let id = scene.scene.add_root(obj).unwrap();
            scene.attach(id, geometry, material).unwrap();
        }
        let vp = Mat4::perspective_rh_zo(1.2, 1.5, 0.1, 100.).unwrap();
        timed("traverse", n, 20000 / n, || {
            let mut sum = 0.;
            scene
                .scene
                .visit_world(|n, _| sum += n.world.elements[12])
                .unwrap();
            sum
        });
        timed("cull_extract", n, 20000 / n, || {
            scene.frame(vp, Vec3::ZERO).unwrap()
        });
    }
}
