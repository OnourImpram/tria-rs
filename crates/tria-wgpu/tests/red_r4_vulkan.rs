//! Red-team GPU readback oracle. Run on a real adapter or software Vulkan.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria::prelude::*;
use tria_wgpu::{Options, Renderer};
#[test]
#[ignore = "requires a GPU or software adapter"]
fn strict_depth_and_repeat_nearest_readback() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut report = Vec::new();
        for (z, u) in [(0.5, 0.25), (1., 0.25), (0.5, -1e-8), (0.5, 1e-8)] {
            let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
            f.clear = [0., 0., 0., 1.];
            let v = [[-0.92, -0.63], [0.85, -0.41], [0.13, 0.91]].map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z),
                normal: Vec3::Z,
                uv: [u, 0.5],
            });
            let tex = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255])
                .unwrap()
                .with_filter(TextureFilter::Nearest);
            let node = Scene::new().add_root(Node::new("fixture")).unwrap();
            f.draws.push(
                Draw::new(
                    node,
                    Arc::new(MeshData::from_vertices(v.to_vec(), vec![0, 1, 2]).unwrap()),
                    Arc::new(Material {
                        texture: Some(Arc::new(tex)),
                        unlit: true,
                        double_sided: true,
                        ..Default::default()
                    }),
                    Mat4::IDENTITY,
                )
                .unwrap(),
            );
            let mut im = SoftwareFramebuffer::new(53, 37).unwrap();
            im.render_with_workers(&f, 1).unwrap();
            let rgba = gpu.render_to_rgba(&f, 53, 37).unwrap().rgba;
            let cpu_count = im
                .pixels()
                .iter()
                .filter(|p| p[0] > 200 || p[1] > 200)
                .count();
            let (pixels, remainder) = rgba.as_chunks::<4>();
            assert!(remainder.is_empty());
            let gpu_count = pixels.iter().filter(|p| p[0] > 200 || p[1] > 200).count();
            let i = 18 * 53 + 26;
            let cpu = im.pixels()[i];
            let dev: [u8; 4] = rgba[4 * i..4 * i + 4].try_into().unwrap();
            report.push((cpu_count, gpu_count, cpu, dev));
            eprintln!(
                "{} z={z} u={u} cpu={cpu_count} gpu={gpu_count} center cpu={cpu:?} gpu={dev:?}",
                gpu.backend_label()
            );
        }
        assert!(report[0].1 > 100 && report[0].2 == [255, 0, 0, 255] && report[0].3 == report[0].2);
        assert_eq!(
            report[1].1, 0,
            "strict LESS GPU adapter must not draw constant z/w=1"
        );
        assert_eq!(
            report[1].0, report[1].1,
            "far-plane CPU coverage differs from GPU"
        );
        assert_eq!(report[1].2, [0, 0, 0, 255]);
        assert_eq!(report[1].3, [0, 0, 0, 255]);
        assert_eq!(report[2].2, [0, 255, 0, 255]);
        assert_eq!(report[2].3, [0, 255, 0, 255]);
        assert_eq!(report[3].2, [255, 0, 0, 255]);
        assert_eq!(report[3].3, [255, 0, 0, 255]);
        assert_eq!(report[0].0, report[2].0);
        assert_eq!(report[0].1, report[2].1);
    }
}
