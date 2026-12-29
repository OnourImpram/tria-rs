//! Explicit mapped geometry, immutable ownership, complete typed negative controls.
mod r93_displacement_support;
use r93_displacement_support as s;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Topology};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDisplacementMapError as E,
    CpuDisplacementMapUv as Uv, CpuDrawDisplacementMap as Req, Frame, FrameError, SkinPalette,
    Texture, TextureFilter, TextureTransform,
};

fn request(c: &s::Chart, i: usize) -> Req<'_> {
    Req {
        draw_index: i,
        source: &c.source,
        uv: if c.complementary {
            Uv::Complementary
        } else {
            Uv::Primary
        },
        transform: c.transform,
        scale: c.scale,
        bias: c.bias,
    }
}
fn deny(n: &str, f: &Frame, reqs: &[Req<'_>], e: E) {
    if let E::Frame(err) = &e {
        assert_eq!(&f.validate().unwrap_err(), err);
    } else {
        f.validate().unwrap();
    }
    let before = s::draw_geometry(f);
    let pointers = f
        .draws
        .iter()
        .map(|d| (d.mesh.clone(), d.material.clone()))
        .collect::<Vec<_>>();
    assert_eq!(f.with_displacement_maps(reqs).unwrap_err(), e);
    assert_eq!(s::draw_geometry(f), before);
    assert!(
        f.draws
            .iter()
            .zip(&pointers)
            .all(|(d, (m, mat))| Arc::ptr_eq(m, &d.mesh) && Arc::ptr_eq(mat, &d.material))
    );
    println!("R93_DISPLACEMENT_DENIAL case={n} typed=exact atomic=exact");
}
fn replace_vertices(f: &Frame, edit: impl FnOnce(&mut Vec<tria_geometry::Vertex>)) -> Frame {
    let mut out = f.clone();
    let m = &f.draws[s::INDEX].mesh;
    let mut v = m.vertices().to_vec();
    edit(&mut v);
    out.draws[s::INDEX].mesh = Arc::new(MeshData::from_vertices(v, m.indices().to_vec()).unwrap());
    out
}
#[test]
fn r93_desired_displaced_snapshot_and_queries() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            s::source_reference(&c);
            let before = s::draw_geometry(&c.frame);
            let source_bytes = c.source.rgba().to_vec();
            let source_ptr = c.source.rgba().as_ptr();
            let reqs = c
                .selected
                .iter()
                .map(|&i| request(&c, i))
                .collect::<Vec<_>>();
            let actual = c.frame.with_displacement_maps(&reqs).unwrap();
            s::check_geometry(&actual, &c.baked);
            assert_eq!(s::draw_geometry(&c.frame), before);
            assert_eq!(c.source.rgba(), source_bytes);
            assert_eq!(c.source.rgba().as_ptr(), source_ptr);
            for (i, (a, b)) in actual.draws.iter().zip(&c.frame.draws).enumerate() {
                let moved = c.selected.contains(&i) && c.distances.iter().any(|&d| d != 0.);
                assert_eq!(Arc::ptr_eq(&a.mesh, &b.mesh), !moved);
                assert!(Arc::ptr_eq(&a.material, &b.material));
            }
            let a = s::ordinary(&actual, w);
            let old = s::ordinary(&c.frame, w);
            s::exact(&a, &s::ordinary(&c.baked, w));
            s::exact(&a, &s::ordinary(&actual, 1));
            s::exact(&old, &s::ordinary(&c.frame, 1));
            if case == "front" {
                s::front_witness(&c.frame, &old, false);
                s::front_witness(&actual, &a, true);
                // Result owns its new geometry independently of the caller's source.
                let owned = {
                    let temporary = c.source.clone();
                    c.frame
                        .with_displacement_maps(&[Req {
                            source: &temporary,
                            ..request(&c, s::INDEX)
                        }])
                        .unwrap()
                };
                s::check_geometry(&actual, &owned);
            }
            s::record(&format!("desired-{case}"), w, &actual, &a);
            println!(
                "R93_DISPLACEMENT_DESIRED case={case} workers={w} geometry_pixels_queries=exact"
            );
        }
        let c = s::chart("front");
        let empty = c.frame.with_displacement_maps(&[]).unwrap();
        s::check_geometry(&empty, &c.frame);
        assert!(
            empty
                .draws
                .iter()
                .zip(&c.frame.draws)
                .all(|(x, y)| Arc::ptr_eq(&x.mesh, &y.mesh))
        );
        s::record("desired-empty", w, &empty, &s::ordinary(&empty, w));
        println!("R93_DISPLACEMENT_DESIRED case=empty workers={w} geometry_pixels_queries=exact");
    }
}
#[test]
fn r93_desired_displacement_atomic_denials() {
    let c = s::chart("front");
    let f = &c.frame;
    let i = s::INDEX;
    let req = || request(&c, i);
    let good = s::ordinary(f, 1);
    let entry = s::draw_geometry(f);
    deny(
        "ordinal",
        f,
        &[Req {
            draw_index: usize::MAX,
            ..req()
        }],
        E::InvalidDraw {
            draw_index: usize::MAX,
        },
    );
    deny(
        "duplicate",
        f,
        &[req(), req()],
        E::DuplicateDraw { draw_index: i },
    );
    deny(
        "request-cap",
        f,
        &[req(); 257],
        E::TooManyDraws { count: 257 },
    );
    deny(
        "missing-secondary",
        f,
        &[Req {
            uv: Uv::Complementary,
            ..req()
        }],
        E::MissingSecondaryUv { draw_index: i },
    );
    for (n, v) in [
        ("nan", f32::NAN),
        ("inf", f32::INFINITY),
        ("negative-inf", f32::NEG_INFINITY),
        ("high", 16.01),
        ("low", -16.01),
    ] {
        deny(
            &format!("scale-{n}"),
            f,
            &[Req { scale: v, ..req() }],
            E::InvalidScale { draw_index: i },
        );
        deny(
            &format!("bias-{n}"),
            f,
            &[Req { bias: v, ..req() }],
            E::InvalidBias { draw_index: i },
        );
    }
    for (n, transform) in [
        (
            "nan-rotation",
            TextureTransform {
                rotation: f32::NAN,
                ..Default::default()
            },
        ),
        (
            "inf-offset",
            TextureTransform {
                offset: [f32::INFINITY, 0.],
                ..Default::default()
            },
        ),
        (
            "huge-scale",
            TextureTransform {
                scale: [f32::MAX, 1.],
                ..Default::default()
            },
        ),
        (
            "huge-offset",
            TextureTransform {
                offset: [f32::MAX, 0.],
                ..Default::default()
            },
        ),
    ] {
        deny(
            n,
            f,
            &[Req { transform, ..req() }],
            E::InvalidTransform { draw_index: i },
        );
    }
    let huge_uv = replace_vertices(f, |v| v[0].uv[0] = f32::MAX);
    deny(
        "huge-uv",
        &huge_uv,
        &[req()],
        E::InvalidTransform { draw_index: i },
    );
    for (n, src) in [
        ("srgb", c.source.clone().with_color_space(ColorSpace::Srgb)),
        (
            "linear-filter",
            c.source.clone().with_filter(TextureFilter::Linear),
        ),
        ("mip-chain", c.source.clone().with_mipmaps()),
        (
            "cpu-mip",
            c.source
                .clone()
                .with_mipmaps()
                .with_cpu_nearest_mip_sampling(true),
        ),
        (
            "compressed",
            Texture::from_compressed(
                4,
                4,
                CompressedFormat::Bc7RgbaUnorm,
                vec![CompressedMip {
                    width: 4,
                    height: 4,
                    data: vec![0; 16],
                }],
            )
            .unwrap()
            .with_filter(TextureFilter::Nearest),
        ),
        (
            "large-source",
            Texture::new(1025, 1024, vec![255; 1025 * 1024 * 4])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        ),
    ] {
        deny(
            n,
            f,
            &[Req {
                source: &src,
                ..req()
            }],
            E::UnsupportedSource { draw_index: i },
        );
    }
    let zero_normal = replace_vertices(f, |v| v[0].normal = Vec3::ZERO);
    deny(
        "zero-normal",
        &zero_normal,
        &[req()],
        E::InvalidNormal {
            draw_index: i,
            vertex_index: 0,
        },
    );
    let unreferenced = replace_vertices(f, |v| {
        let mut q = v[0];
        q.normal = Vec3::ZERO;
        v.push(q);
    });
    deny(
        "unreferenced-zero-normal",
        &unreferenced,
        &[req()],
        E::InvalidNormal {
            draw_index: i,
            vertex_index: 4,
        },
    );
    let huge_position = replace_vertices(f, |v| v[0].position.x = 1_048_577.);
    deny(
        "large-position",
        &huge_position,
        &[req()],
        E::InvalidPosition {
            draw_index: i,
            vertex_index: 0,
        },
    );
    let overflow_position = replace_vertices(f, |v| {
        v[0].position.x = 1_048_576.;
        v[0].normal = Vec3::X;
    });
    deny(
        "output-position",
        &overflow_position,
        &[req()],
        E::InvalidPosition {
            draw_index: i,
            vertex_index: 0,
        },
    );
    let mut lines = f.clone();
    lines.draws[i].mesh = Arc::new(
        MeshData::from_vertices_with_topology(
            f.draws[i].mesh.vertices().to_vec(),
            vec![0, 1],
            Topology::LineList,
        )
        .unwrap(),
    );
    deny(
        "lines",
        &lines,
        &[req()],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut reflected = f.clone();
    reflected.draws[i]
        .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
        .unwrap();
    deny(
        "reflected",
        &reflected,
        &[req()],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut blend = f.clone();
    Arc::make_mut(&mut blend.draws[i].material).blend = true;
    deny(
        "blend",
        &blend,
        &[req()],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut morph = f.clone();
    Arc::make_mut(&mut morph.draws[i].mesh)
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]; 4],
            ..Default::default()
        }])
        .unwrap();
    deny(
        "morph",
        &morph,
        &[req()],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut joints = f.clone();
    joints.draws[i].mesh = Arc::new(
        (*f.draws[i].mesh)
            .clone()
            .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
            .unwrap(),
    );
    deny(
        "skin-streams",
        &joints,
        &[req()],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut skin = f.clone();
    skin.skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    skin.draws[i].skin_index = Some(0);
    deny("active-skin", &skin, &[req()], E::UnsupportedFrame);
    let mut shadow = f.clone();
    shadow.shadow_casters.push(f.draws[i].clone());
    deny("shadow-only", &shadow, &[req()], E::UnsupportedFrame);
    let mut caster_bounds = f.clone();
    caster_bounds.caster_bounds = f.triangle_world_bounds().unwrap();
    deny(
        "caster-bounds",
        &caster_bounds,
        &[req()],
        E::UnsupportedFrame,
    );
    let mut post = f.clone();
    post.post_process.taa_enabled = true;
    deny("taa", &post, &[req()], E::UnsupportedFrame);
    let mut outline = f.clone();
    outline.draws[i].selected = true;
    outline.post_process.outline_width = 2.;
    deny("outline", &outline, &[req()], E::UnsupportedFrame);
    let mut giant = f.clone();
    giant.draws.resize(4097, f.draws[0].clone());
    deny("frame-cap", &giant, &[req()], E::BudgetExceeded);
    let large_vertices = replace_vertices(f, |v| v.resize(262_145, v[0]));
    deny("vertex-cap", &large_vertices, &[req()], E::BudgetExceeded);
    let mut large_indices = f.clone();
    let m = &f.draws[i].mesh;
    large_indices.draws[i].mesh = Arc::new(
        MeshData::from_vertices(m.vertices().to_vec(), [0, 1, 2].repeat(262_145)).unwrap(),
    );
    deny("index-cap", &large_indices, &[req()], E::BudgetExceeded);
    let mut many = f.clone();
    many.draws.resize(5, f.draws[0].clone());
    let max_source = Texture::new(1024, 1024, vec![255; 1024 * 1024 * 4])
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest);
    let maps = (0..5)
        .map(|j| Req {
            draw_index: j,
            source: &max_source,
            scale: 0.,
            bias: 0.,
            ..req()
        })
        .collect::<Vec<_>>();
    deny("total-source-cap", &many, &maps, E::BudgetExceeded);
    let mut invalid_camera = f.clone();
    invalid_camera.eye.x = f32::NAN;
    deny(
        "frame-first",
        &invalid_camera,
        &[Req {
            draw_index: usize::MAX,
            ..req()
        }],
        E::Frame(FrameError::InvalidCamera),
    );
    let bad_src = c.source.clone().with_color_space(ColorSpace::Srgb);
    deny(
        "hidden-zero",
        &c.frame,
        &[Req {
            draw_index: 0,
            source: &bad_src,
            scale: 0.,
            bias: 0.,
            ..req()
        }],
        E::UnsupportedSource { draw_index: 0 },
    );
    deny(
        "late-invalid",
        &c.frame,
        &[
            req(),
            Req {
                draw_index: 0,
                source: &bad_src,
                ..req()
            },
        ],
        E::UnsupportedSource { draw_index: 0 },
    );
    assert_eq!(s::draw_geometry(f), entry);
    for w in [1, 4] {
        let after = s::ordinary(f, w);
        s::exact(&after, &good);
        s::front_witness(f, &after, false);
        s::record("atomic-after", w, f, &after);
        println!("R93_DISPLACEMENT_ATOMIC workers={w} source_geometry_pixels=exact");
    }
}
