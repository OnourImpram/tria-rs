//! Independently authored material-factor reference on each actual native GPU tier.
#![cfg(not(target_arch = "wasm32"))]

use tria::{export::GlbExport, prelude::*};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: [u32; 2] = [101, 65];
const POS: [[f32; 3]; 3] = [[-0.2, -0.35, 0.25], [0.2, -0.35, 0.25], [0., 0.35, 0.25]];
const XS: [f32; 3] = [-0.65, 0., 0.65];
const TINTS: [[f32; 3]; 3] = [[1., 0., 0.], [0., 1., 0.], [1.; 3]];
const BASE: [f32; 4] = [0.75, 0.5, 0.875, 1.];

fn imported() -> Imported {
    let json = r#"{"asset":{"version":"2.0"},"extensionsUsed":["EXT_mesh_gpu_instancing","KHR_materials_unlit"],
 "extensionsRequired":["EXT_mesh_gpu_instancing"],"buffers":[{"uri":"tiny.bin","byteLength":144}],
 "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},
 {"buffer":0,"byteOffset":72,"byteLength":36},{"buffer":0,"byteOffset":108,"byteLength":36}],
 "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.2,-0.35,0.25],"max":[0.2,0.35,0.25]},
 {"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},
 {"bufferView":2,"componentType":5126,"count":3,"type":"VEC3"},
 {"bufferView":3,"componentType":5126,"count":3,"type":"VEC3"}],
 "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[0.75,0.5,0.875,1]},
 "extensions":{"KHR_materials_unlit":{}}}],
 "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"material":0}]}],
 "nodes":[{"mesh":0,"extensions":{"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":2,"_COLOR_0":3}}}}],
 "scenes":[{"nodes":[0]}]}"#;
    let wire = POS
        .into_iter()
        .chain([[0., 0., 1.]; 3])
        .chain(XS.map(|x| [x, 0., 0.]))
        .chain(TINTS)
        .flatten()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    assert_eq!(wire.len(), 144);
    Imported::gltf(json, |uri| (uri == "tiny.bin").then(|| wire.clone())).unwrap()
}

fn reference(tinted: bool) -> Stage {
    let mut stage = Stage::default();
    let mesh = MeshData::from_vertices_with_topology(
        POS.map(|p| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .to_vec(),
        vec![0, 1, 2],
        Topology::TriangleList,
    )
    .unwrap();
    let geometry = stage.meshes.insert(mesh);
    for (x, tint) in XS.into_iter().zip(TINTS) {
        let c = if tinted { tint } else { [1.; 3] };
        let material = stage.materials.insert(Material {
            base_color: [BASE[0] * c[0], BASE[1] * c[1], BASE[2] * c[2], BASE[3]],
            unlit: true,
            ..Default::default()
        });
        let mut n = Node::new("");
        n.transform_mut().set_translation(Vec3::new(x, 0., 0.));
        let n = stage.scene.add_root(n).unwrap();
        stage.attach(n, geometry, material).unwrap();
    }
    stage
}

fn frame(stage: &Stage) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn diff(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    assert_eq!(a.len(), (SIZE[0] * SIZE[1] * 4) as usize);
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn centers(a: &[u8]) -> [[u8; 4]; 3] {
    XS.map(|x| {
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let i = ((SIZE[1] / 2 * SIZE[0] + px as u32) * 4) as usize;
        a[i..i + 4].try_into().unwrap()
    })
}

#[test]
#[ignore = "requires actual native WebGPU adapter"]
fn r48_gpu_instance_rgb_matches_independent_material_reference() {
    let model = imported();
    let back = Imported::glb(&GlbExport::new(&model.stage).to_bytes().unwrap()).unwrap();
    let wanted = reference(true);
    let white = reference(false);
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: 1,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        if std::env::var_os("TRIA_R48_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
        }
        assert_eq!(gpu.sample_count(), 1);
        let tier = gpu.tier();
        println!("R48_COLOR_GPU_ADAPTER {tier:?} {:?}", gpu.adapter_info());
        assert_eq!(
            tier,
            if force_tier1 {
                RenderTier::WebGl2Downlevel
            } else {
                RenderTier::WebGpuFull
            }
        );
        let mut draw = |s| {
            gpu.render_to_rgba(&frame(s), SIZE[0], SIZE[1])
                .unwrap()
                .rgba
        };
        let expected = draw(&wanted);
        let old = draw(&white);
        let effect = diff(&old, &expected);
        assert!(effect > 200);
        let c = centers(&expected);
        assert!(c[0][0] > 200 && c[0][1] == 0 && c[0][2] == 0 && c[0][3] == 255);
        assert!(c[1][1] > 160 && c[1][0] == 0 && c[1][2] == 0 && c[1][3] == 255);
        assert!(c[2][0] > 200 && c[2][1] > 160 && c[2][2] > 200 && c[2][3] == 255);
        let actual = draw(&model.stage);
        let reimport = draw(&back.stage);
        let d = diff(&actual, &expected);
        let r = diff(&reimport, &expected);
        println!(
            "R48_COLOR_GPU {tier:?} effect={effect} desired_diff={d} roundtrip_diff={r} centers={:?}",
            centers(&actual)
        );
        assert_eq!(d, 0);
        assert_eq!(r, 0);
    }
}
