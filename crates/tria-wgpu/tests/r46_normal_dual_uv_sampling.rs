//! Complementary normal-map UV selects both the map sample and derivative
//! tangent frame; authored tangents still take precedence. Actual same-adapter
//! references; no physical GPU, other engine or cross-backend pixel claim.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Frame, Material, ShadingModel, Stage, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::Node;
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: [u32; 2] = [81, 63];
const POS: [[f32; 3]; 4] = [
    [-0.75, -0.75, 0.25],
    [0.75, -0.75, 0.25],
    [0.75, 0.75, 0.25],
    [-0.75, 0.75, 0.25],
];
const MAIN: [[f32; 2]; 4] = [[0., 0.], [1., 0.], [1., 1.], [0., 1.]];
const BUMP: [u8; 4] = [230, 128, 205, 255];
const PATTERN: [u8; 8] = [230, 204, 205, 255, 48, 75, 220, 255];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy, Debug)]
enum Kind {
    Rotated,
    Reflected,
    Transform,
    Authored(f32, f32),
    Clipped,
}

impl Kind {
    fn coords(self) -> ([[f32; 2]; 4], [[f32; 2]; 4]) {
        if matches!(self, Self::Authored(..)) {
            return ([[0.25, 0.5]; 4], [[0.75, 0.5]; 4]);
        }
        let alt = if matches!(self, Self::Reflected) {
            MAIN.map(|[u, v]| [1. - u, v])
        } else {
            MAIN.map(|[u, v]| [v, 1. - u])
        };
        (MAIN, alt)
    }
    fn xform(self) -> TextureTransform {
        if matches!(self, Self::Transform | Self::Clipped) {
            TextureTransform {
                offset: [0.125, 0.25],
                scale: [2., 0.5],
                rotation: std::f32::consts::FRAC_PI_2,
            }
        } else {
            TextureTransform::default()
        }
    }
    fn vp(self) -> Mat4 {
        if matches!(self, Self::Clipped) {
            Mat4::from_cols([
                1., 0., 0., 0.9, 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
            ])
        } else {
            Mat4::IDENTITY
        }
    }
}

fn tex(p: &[u8], color: ColorSpace, selected: bool) -> Arc<Texture> {
    Arc::new(
        Texture::new((p.len() / 4) as u32, 1, p.to_vec())
            .unwrap()
            .with_color_space(color)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
            .with_secondary_uv(selected),
    )
}
fn stage(kind: Kind, primary_set: usize, alternate: bool, reference: bool) -> Stage {
    let (primary, other) = kind.coords();
    // The explicit single-stream reference never has a complementary
    // selector; only the primary UVs change and the base texel is white.
    let current = if reference && alternate {
        other
    } else {
        primary
    };
    let v = POS
        .into_iter()
        .zip(current)
        .map(|(p, uv)| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::Z,
            uv,
        })
        .collect();
    let mut mesh =
        MeshData::from_vertices_with_topology(v, vec![0, 1, 2, 0, 2, 3], Topology::TriangleList)
            .unwrap();
    let (normal_scale, data): (f32, &[u8]) = if let Kind::Authored(sign, scale) = kind {
        mesh.set_tangents(Some(vec![[1., 0., 0., sign]; 4]))
            .unwrap();
        (scale, &PATTERN)
    } else {
        (1., &BUMP)
    };
    if !reference {
        if primary_set == 1 {
            mesh.set_uv1(Some(primary.to_vec())).unwrap();
            mesh.set_source_uv0(Some(other.to_vec())).unwrap();
        } else {
            mesh.set_uv1(Some(other.to_vec())).unwrap();
        }
    }
    let m = Material {
        texture: Some(tex(&[255; 4], ColorSpace::Srgb, false)),
        normal_texture: Some(tex(data, ColorSpace::Linear, alternate && !reference)),
        normal_uv: kind.xform(),
        normal_scale,
        shading_model: ShadingModel::Normal,
        ..Default::default()
    };
    let mut s = Stage::default();
    let g = s.meshes.insert(mesh);
    let m = s.materials.insert(m);
    let n = s.scene.add_root(Node::new("NormalQuad")).unwrap();
    s.attach(n, g, m).unwrap();
    s
}
fn frame(s: &Stage, kind: Kind) -> Frame {
    let mut f = s.extract(kind.vp(), Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn diff(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), (SIZE[0] * SIZE[1] * 4) as usize);
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn coverage(a: &[u8]) -> usize {
    a.as_chunks::<4>().0.iter().filter(|p| p[3] != 0).count()
}
fn center(a: &[u8]) -> [u8; 4] {
    let i = ((SIZE[1] / 2 * SIZE[0] + SIZE[0] / 2) * 4) as usize;
    a[i..i + 4].try_into().unwrap()
}

#[test]
#[ignore = "requires native WebGPU adapter"]
fn r46_gpu_desired_normal_map_selected_uv_and_tangent_basis() {
    let mut exact = true;
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R46_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R46_NORM_GPU_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mut render = |s: &Stage, k| {
            gpu.render_to_rgba(&frame(s, k), SIZE[0], SIZE[1])
                .unwrap()
                .rgba
        };
        for kind in [
            Kind::Rotated,
            Kind::Reflected,
            Kind::Transform,
            Kind::Authored(1., 1.),
            Kind::Authored(-1., 1.),
            Kind::Authored(1., -1.),
            Kind::Authored(-1., -1.),
            Kind::Clipped,
        ] {
            let ordinary = render(&stage(kind, 0, false, true), kind);
            let wanted = render(&stage(kind, 0, true, true), kind);
            let effect = diff(&ordinary, &wanted);
            assert!(effect > 1000 && coverage(&wanted) > 1000);
            let p = center(&ordinary);
            let w = center(&wanted);
            match kind {
                Kind::Rotated => assert!(p[0] > p[1] + 50 && w[1] > w[0] + 50),
                Kind::Reflected => assert!(p[0] > p[1] + 50 && w[0] < 90 && w[1] > 100),
                Kind::Transform => {
                    let rotated = render(&stage(Kind::Rotated, 0, true, true), Kind::Rotated);
                    assert!(diff(&rotated, &wanted) > 1000);
                }
                Kind::Authored(sign, scale) => {
                    let other = Kind::Authored(-sign, scale);
                    let flipped = render(&stage(other, 0, true, true), other);
                    assert!(diff(&flipped, &wanted) > 1000);
                }
                Kind::Clipped => {}
            }
            for primary in [0, 1] {
                let control = render(&stage(kind, primary, false, false), kind);
                assert_eq!(
                    diff(&control, &ordinary),
                    0,
                    "ordinary normal map reference"
                );
                let actual = render(&stage(kind, primary, true, false), kind);
                let desired_diff = diff(&actual, &wanted);
                let old_equal = diff(&actual, &ordinary) == 0;
                println!(
                    "R46_NORM_GPU/case {tier:?} samples={samples} kind={kind:?} primary={primary} desired_diff={desired_diff} old_equal={old_equal} effect={effect} coverage={} primary_center={p:?} wanted_center={w:?}",
                    coverage(&actual)
                );
                exact &= desired_diff == 0 && !old_equal;
            }
        }
        // Zero normal strength is invariant to UV and tangent sign.
        let zero = Kind::Authored(-1., 0.);
        let a = render(&stage(zero, 0, true, false), zero);
        let b = render(&stage(zero, 0, false, true), zero);
        assert_eq!(diff(&a, &b), 0);
        println!("R46_NORM_GPU/positive zero_scale {tier:?} samples={samples}");
    }
    assert!(
        exact,
        "R46 desired actual GPU complementary normal UV and basis"
    );
}
