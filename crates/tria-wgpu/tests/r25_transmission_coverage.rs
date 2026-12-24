//! Native adapter witness for distinct optical transmission and coverage alpha.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, LineStyle, Material, PointStyle, SizeUnit, Texture, TextureFilter};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

fn texture(alpha: u8) -> Arc<Texture> {
    Arc::new(
        Texture::new(1, 1, vec![200, 180, 160, alpha])
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    )
}

fn material(
    transmission: f32,
    blend: bool,
    factor_alpha: f32,
    cutoff: Option<f32>,
    texture_alpha: u8,
) -> Material {
    Material {
        base_color: [0.8, 0.8, 0.8, factor_alpha],
        metallic: 0.,
        roughness: 0.6,
        transmission,
        blend,
        alpha_cutoff: cutoff,
        texture: Some(texture(texture_alpha)),
        double_sided: true,
        ..Default::default()
    }
}

fn colors(mut mesh: MeshData, alphas: &[f32]) -> Arc<MeshData> {
    let colors = (0..mesh.vertices().len())
        .map(|i| [0.85, 0.4, 0.2, alphas[i % alphas.len()]])
        .collect();
    mesh.set_colors(Some(colors)).unwrap();
    Arc::new(mesh)
}

fn image(
    gpu: &mut Renderer,
    frame: &mut Frame,
    mesh: Arc<MeshData>,
    material: Material,
) -> Vec<u8> {
    frame.draws[0].mesh = mesh;
    frame.draws[0].material = Arc::new(material);
    gpu.render_to_rgba(frame, 81, 63).unwrap().rgba
}

#[test]
#[ignore = "requires WebGPU adapter with full and forced downlevel tiers"]
fn optical_transmission_has_no_implicit_alpha_coverage() {
    let base = MeshData::plane(1.5, 1.5).unwrap();
    let opaque = colors(base.clone(), &[1.]);
    let missing = colors(base.clone(), &[0.]);
    let varying = colors(base, &[0., 0.25, 0.5, 1.]);
    let node = Scene::new().add_root(Node::new("coverage")).unwrap();
    for (force_tier1, expected_tier) in [
        (false, RenderTier::WebGpuFull),
        (true, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), expected_tier);
        eprintln!("GPU R25 {:?}, adapter {:?}", gpu.tier(), gpu.adapter_info());
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
        frame.clear = [0.01, 0.02, 0.05, 0.];
        frame.sun.direction = Vec3::Z;
        frame.sun.color = [4.; 3];
        let clear = gpu.render_to_rgba(&frame, 81, 63).unwrap().rgba;
        assert!(clear.as_chunks::<4>().0.iter().all(|p| p[3] == 0));
        frame.draws.push(
            Draw::new(
                node,
                opaque.clone(),
                Arc::new(Material::default()),
                Mat4::from_translation(Vec3::Z * 0.25),
            )
            .unwrap(),
        );
        let mut references = Vec::new();
        for t in [0., 0.8] {
            let solid = image(
                &mut gpu,
                &mut frame,
                opaque.clone(),
                material(t, false, 1., None, 255),
            );
            assert!(solid.as_chunks::<4>().0.iter().any(|p| p[3] != 0));
            for (mesh, alpha) in [
                (missing.clone(), 255),
                (opaque.clone(), 0),
                (varying.clone(), 64),
            ] {
                let different_coverage = image(
                    &mut gpu,
                    &mut frame,
                    mesh,
                    material(t, false, 1., None, alpha),
                );
                assert!(
                    solid == different_coverage,
                    "{expected_tier:?}, transmission {t}, texel alpha {alpha}"
                );
            }
            let blend = image(
                &mut gpu,
                &mut frame,
                opaque.clone(),
                material(t, true, 1., None, 255),
            );
            for (mesh, alpha) in [
                (missing.clone(), 255),
                (opaque.clone(), 64),
                (varying.clone(), 255),
            ] {
                let low = image(
                    &mut gpu,
                    &mut frame,
                    mesh,
                    material(t, true, 1., None, alpha),
                );
                assert_ne!(blend, low, "BLEND still uses coverage");
            }
            for (mesh, factor, texel) in [
                (missing.clone(), 1., 255),
                (opaque.clone(), 0., 255),
                (opaque.clone(), 1., 0),
            ] {
                let zero = image(
                    &mut gpu,
                    &mut frame,
                    mesh,
                    material(t, true, factor, None, texel),
                );
                assert!(
                    zero == clear,
                    "{expected_tier:?}, zero BLEND coverage with transmission {t}"
                );
            }
            let tiny: Vec<_> = [0.0625, 0.125]
                .into_iter()
                .map(|a| {
                    let faded = image(
                        &mut gpu,
                        &mut frame,
                        colors(MeshData::plane(1.5, 1.5).unwrap(), &[a]),
                        material(t, true, 1., None, 255),
                    );
                    faded[(31 * 81 + 40) * 4 + 3]
                })
                .collect();
            assert_eq!(
                tiny,
                if t == 0. { [16, 32] } else { [5, 10] },
                "{expected_tier:?}"
            );
            let factor = image(
                &mut gpu,
                &mut frame,
                opaque.clone(),
                material(t, false, 0.25, None, 255),
            );
            assert_eq!(
                factor,
                image(
                    &mut gpu,
                    &mut frame,
                    opaque.clone(),
                    material(t, true, 0.25, None, 255)
                )
            );
            assert_ne!(factor, solid);
            let mask = image(
                &mut gpu,
                &mut frame,
                opaque.clone(),
                material(t, false, 1., Some(0.5), 255),
            );
            let holes = image(
                &mut gpu,
                &mut frame,
                missing.clone(),
                material(t, false, 1., Some(0.5), 255),
            );
            assert_ne!(mask, holes);
            assert!(holes.as_chunks::<4>().0.iter().all(|p| p[3] == 0));
            assert_eq!(
                holes,
                image(
                    &mut gpu,
                    &mut frame,
                    opaque.clone(),
                    material(t, false, 1., Some(0.5), 64)
                )
            );
            references.push(solid);
        }
        assert_ne!(references[0], references[1], "optical attenuation remains");
    }
}

// glTF can also carry line and point primitives. Tria's flat paths don't
// model optical transmission; an optical-only material must not secretly
// turn on coverage alpha there either.
#[test]
#[ignore = "requires WebGPU adapter with full and forced downlevel tiers"]
fn flat_primitives_ignore_coverage_when_only_optical_transmission_is_enabled() {
    let vertex = |x| Vertex {
        position: Vec3::new(x, 0., 0.),
        normal: Vec3::Z,
        uv: [0.5, 0.5],
    };
    let line = MeshData::from_lines(vec![vertex(-0.75), vertex(0.75)], vec![0, 1]).unwrap();
    let point = MeshData::from_points(vec![vertex(0.)], vec![0]).unwrap();
    let node = Scene::new().add_root(Node::new("flat coverage")).unwrap();

    for (force_tier1, expected_tier) in [
        (false, RenderTier::WebGpuFull),
        (true, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), expected_tier);
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
        frame.clear = [0.01, 0.02, 0.05, 0.];
        frame.draws.push(
            Draw::new(
                node,
                colors(line.clone(), &[1.]),
                Arc::new(Material::default()),
                Mat4::from_translation(Vec3::Z * 0.25),
            )
            .unwrap(),
        );
        for (base, line_style, point_style) in [
            (&line, None, None),
            (
                &line,
                Some(LineStyle {
                    width: 8.,
                    ..Default::default()
                }),
                None,
            ),
            (&point, None, None),
            (
                &point,
                None,
                Some(PointStyle {
                    size: [24.; 2],
                    units: SizeUnit::Pixels,
                    ..Default::default()
                }),
            ),
        ] {
            for t in [0., 0.8] {
                let make = |blend, alpha| Material {
                    line: line_style,
                    point: point_style,
                    ..material(t, blend, 1., None, alpha)
                };
                let reference = image(
                    &mut gpu,
                    &mut frame,
                    colors(base.clone(), &[1.]),
                    make(false, 255),
                );
                assert!(reference.as_chunks::<4>().0.iter().any(|p| p[3] != 0));
                let ignored = image(
                    &mut gpu,
                    &mut frame,
                    colors(base.clone(), &[0.]),
                    make(false, 0),
                );
                assert!(
                    reference == ignored,
                    "{expected_tier:?}, transmission {t}, flat {}",
                    line_style.is_some() || point_style.is_some()
                );
                let blend = image(
                    &mut gpu,
                    &mut frame,
                    colors(base.clone(), &[0.]),
                    make(true, 0),
                );
                assert_ne!(reference, blend);
            }
        }
    }
}
