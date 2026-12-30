//! Explicit indexed flat shading: whole targets, exact old/analytic joins and typed atomic admission.
mod r96_flat_shading_support;
use r96_flat_shading_support as s;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuFlatShadingError as E, Fog, Frame, FrameError,
    Material, PickPrimitive, PointLight, ShadingModel, SkinPalette, SoftwareFramebuffer, Texture,
    TextureFilter, ToneMapMode,
};

fn render(f: &Frame, requests: &[usize], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_flat_shading(f, requests, w).unwrap();
    t
}
#[test]
fn r96_desired_indexed_flat_shading_complete_panels() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let pointers: Vec<_> = c
                .frame
                .draws
                .iter()
                .map(|d| (d.mesh.clone(), d.material.clone()))
                .collect();
            let bounds = c.frame.triangle_world_bounds().unwrap();
            let probes = [
                [8, 24],
                [16, 32],
                [31, 32],
                [32, 32],
                [48, 32],
                [55, 47],
                [63, 63],
            ];
            let before = probes.map(|p| c.frame.pick_pixel(p, s::SIZE).unwrap());
            if case == "normal-wedge" {
                assert_eq!(before[1].unwrap().draw, s::INDEX);
                assert_eq!(before[1].unwrap().primitive, PickPrimitive::Triangle(1));
                assert_eq!(before[4].unwrap().primitive, PickPrimitive::Triangle(2));
            }
            let old = s::ordinary(&c.frame, w);
            let actual = render(&c.frame, &c.requests, w);
            let reference = s::ordinary(&s::baked(case, &c), w);
            s::check(case, &actual, &c.requests);
            s::assert_depth(&actual, &old);
            s::exact(&actual, &reference);
            assert_eq!(old.pixels() != actual.pixels(), s::changed(case), "{case}");
            s::exact(&actual, &render(&c.frame, &c.requests, 1));
            assert_eq!(c.frame.triangle_world_bounds().unwrap(), bounds);
            assert_eq!(
                probes.map(|p| c.frame.pick_pixel(p, s::SIZE).unwrap()),
                before
            );
            assert!(
                c.frame.draws.iter().zip(&pointers).all(|(d, (m, mat))| {
                    Arc::ptr_eq(&d.mesh, m) && Arc::ptr_eq(&d.material, mat)
                })
            );
            if case == "shared-one" {
                assert_eq!(actual.pixels()[32 * 64 + 42], [128, 128, 255, 255]);
                assert_ne!(actual.pixels()[32 * 64 + 8], old.pixels()[32 * 64 + 8]);
            }
            if case == "shared-both" {
                s::exact(&actual, &render(&c.frame, &[s::INDEX, 2], w));
            }
            if case == "cap" {
                assert_eq!(c.requests.len(), 256);
                s::exact(&actual, &render(&c.frame, &[s::INDEX], w));
            }
            s::record(&format!("desired-{case}"), w, &actual);
            println!("R96_FLAT_DESIRED case={case} workers={w} face_color_depth_queries=exact");
        }
        let c = s::chart("normal-wedge");
        let empty = render(&c.frame, &[], w);
        s::exact(&empty, &s::ordinary(&c.frame, w));
        s::record("desired-empty", w, &empty);
        println!("R96_FLAT_DESIRED case=empty workers={w} face_color_depth_queries=exact");
    }
    let c = s::chart("normal-wedge");
    let actual = render(&c.frame, &c.requests, 1);
    assert_eq!(actual.pixels()[32 * 64 + 16], [57, 128, 234, 255]);
    assert_eq!(actual.pixels()[32 * 64 + 48], [198, 128, 234, 255]);
    let lit = s::chart("lit-wedge");
    let t = render(&lit.frame, &lit.requests, 1);
    assert_eq!(t.pixels()[32 * 64 + 16], [92, 65, 45, 255]);
    assert_eq!(t.pixels()[32 * 64 + 48], [153, 111, 80, 255]);
    s::exact(&actual, &render(&c.frame, &c.requests, 0));
    s::exact(&actual, &render(&c.frame, &c.requests, usize::MAX));
}

fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.clear([37, 19, 71, 43], f32::from_bits(0x7fc0_2345));
    t
}
fn deny(name: &str, f: &Frame, requests: &[usize], error: E) {
    if let E::Frame(err) = &error {
        assert_eq!(&f.validate().unwrap_err(), err);
    } else {
        f.validate().unwrap();
    }
    let populated = s::ordinary(&s::chart("normal-wedge").frame, 1);
    for w in [1, 4] {
        for mut t in [sentinel(), populated.clone()] {
            let before = t.clone();
            assert_eq!(
                t.render_with_flat_shading(f, requests, w).unwrap_err(),
                error,
                "{name}"
            );
            s::exact(&t, &before);
        }
        println!("R96_FLAT_DENIAL case={name} workers={w} typed=exact atomic_two_targets=exact");
    }
}
fn material_edit(f: &Frame, edit: impl FnOnce(&mut Material)) -> Frame {
    let mut out = f.clone();
    edit(Arc::make_mut(&mut out.draws[s::INDEX].material));
    out
}
fn vertices(f: &Frame, edit: impl FnOnce(&mut [Vertex])) -> Frame {
    let mut out = f.clone();
    let src = &f.draws[s::INDEX].mesh;
    let mut v = src.vertices().to_vec();
    edit(&mut v);
    let mut m = MeshData::from_vertices(v, src.indices().to_vec()).unwrap();
    if let Some(cs) = src.colors() {
        m.set_colors(Some(cs.to_vec())).unwrap();
    }
    out.draws[s::INDEX].mesh = Arc::new(m);
    out
}
fn repeated_selected(f: &Frame, mesh: MeshData) -> (Frame, Vec<usize>) {
    let mut out = f.clone();
    let mut draw = out.draws[0].clone();
    draw.mesh = Arc::new(mesh);
    out.draws = vec![draw; 256];
    (out, (0..256).collect())
}
#[test]
fn r96_desired_indexed_flat_shading_atomic_denials() {
    let c = s::chart("normal-wedge");
    let f = &c.frame;
    let i = s::INDEX;
    let req = [i];
    deny(
        "ordinal",
        f,
        &[usize::MAX],
        E::InvalidDraw {
            draw_index: usize::MAX,
        },
    );
    deny("duplicate", f, &[i, i], E::DuplicateDraw { draw_index: i });
    deny("request-cap", f, &[i; 257], E::TooManyDraws { count: 257 });
    // Small shared source, large aggregate selected occurrence counts. Hidden
    // original ordinals still count. No enormous distinct allocation is needed.
    let src = &f.draws[i].mesh;
    let mut big = src.vertices().to_vec();
    big.resize(4097, big[0]);
    let (large, r) = repeated_selected(
        f,
        MeshData::from_vertices(big, src.indices().to_vec()).unwrap(),
    );
    deny(
        "vertex-cap",
        &large,
        &r,
        E::TooManyVertices { count: 256 * 4097 },
    );
    let indices = [0, 1, 2].repeat(4097);
    let (large, r) = repeated_selected(
        f,
        MeshData::from_vertices(src.vertices().to_vec(), indices).unwrap(),
    );
    deny(
        "index-cap",
        &large,
        &r,
        E::TooManyIndices {
            count: 256 * 4097 * 3,
        },
    );
    let tex = Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear),
    );
    for name in [
        "physical",
        "toon",
        "unlit",
        "legacy-unlit",
        "depth",
        "blend",
        "alpha",
        "mask",
        "transmission",
        "coat",
        "sheen",
        "iridescence",
        "anisotropy",
        "normal-map",
        "mr-map",
        "ao-map",
        "emission-map",
        "matcap",
        "radiance",
    ] {
        let bad = material_edit(f, |m| match name {
            "physical" => m.shading_model = ShadingModel::Physical,
            "toon" => m.shading_model = ShadingModel::Toon { steps: 4 },
            "unlit" => m.shading_model = ShadingModel::Unlit,
            "legacy-unlit" => m.unlit = true,
            "depth" => m.shading_model = ShadingModel::Depth,
            "blend" => m.blend = true,
            "alpha" => m.base_color[3] = 0.5,
            "mask" => m.alpha_cutoff = Some(0.5),
            "transmission" => m.transmission = 0.5,
            "coat" => m.clearcoat = 0.5,
            "sheen" => m.sheen_color = [0.25; 3],
            "iridescence" => m.iridescence = 0.5,
            "anisotropy" => m.anisotropy = 0.5,
            "normal-map" => m.normal_texture = Some(tex.clone()),
            "mr-map" => m.metallic_roughness_texture = Some(tex.clone()),
            "ao-map" => m.occlusion_texture = Some(tex.clone()),
            "emission-map" => m.emissive_texture = Some(tex.clone()),
            "matcap" => m.matcap_texture = Some(tex.clone()),
            "radiance" => {
                m.shading_model = ShadingModel::Standard;
                m.emissive = [65.; 3];
            }
            _ => unreachable!(),
        });
        deny(name, &bad, &req, E::UnsupportedSurface { draw_index: i });
    }
    for name in [
        "filter",
        "alpha-texel",
        "stored-mip",
        "active-mip",
        "compressed",
    ] {
        let source = match name {
            "filter" => Texture::new(1, 1, vec![255; 4]).unwrap(),
            "alpha-texel" => Texture::new(1, 1, vec![255, 255, 255, 128])
                .unwrap()
                .with_filter(TextureFilter::Nearest),
            "stored-mip" => Texture::new(2, 2, vec![255; 16])
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_mipmaps(),
            "active-mip" => Texture::new(2, 2, vec![255; 16])
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_cpu_nearest_mip_sampling(true),
            "compressed" => Texture::from_compressed(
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
            _ => unreachable!(),
        };
        let bad = material_edit(f, |m| {
            m.shading_model = ShadingModel::Standard;
            m.texture = Some(Arc::new(source));
        });
        deny(name, &bad, &req, E::UnsupportedTexture { draw_index: i });
    }
    let tc = s::chart("texture-linear");
    let bad = material_edit(&tc.frame, |m| m.base_color_uv.offset[0] = 65537.);
    deny(
        "chart-transform",
        &bad,
        &req,
        E::InvalidTransform { draw_index: i },
    );
    let bad = vertices(&tc.frame, |v| v[0].uv[0] = 65537.);
    deny(
        "chart-uv",
        &bad,
        &req,
        E::InvalidTransform { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i]
        .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
        .unwrap();
    deny(
        "reflected",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i].selected = true;
    deny(
        "selected",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i].shadows.cast = true;
    deny(
        "caster",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i].mesh = Arc::new(
        MeshData::from_vertices_with_topology(
            src.vertices().to_vec(),
            vec![0, 1],
            Topology::LineList,
        )
        .unwrap(),
    );
    deny("lines", &bad, &req, E::UnsupportedSurface { draw_index: i });
    let mut bad = f.clone();
    Arc::make_mut(&mut bad.draws[i].mesh)
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]; 6],
            ..Default::default()
        }])
        .unwrap();
    deny("morph", &bad, &req, E::UnsupportedSurface { draw_index: i });
    let mut bad = f.clone();
    bad.draws[i].mesh = Arc::new(
        (**src)
            .clone()
            .with_skinning(vec![[0; 4]; 6], vec![[1., 0., 0., 0.]; 6])
            .unwrap(),
    );
    deny(
        "skin-stream",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    bad.skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    bad.draws[i].skin_index = Some(0);
    deny(
        "active-skin",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    Arc::make_mut(&mut bad.draws[i].mesh)
        .set_colors(Some(vec![[1., 1., 1., 0.5]; 6]))
        .unwrap();
    deny(
        "vertex-alpha",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    let bad = vertices(f, |v| v[1].position = v[0].position);
    deny(
        "first-degenerate",
        &bad,
        &req,
        E::InvalidTriangle {
            draw_index: i,
            triangle_index: 0,
        },
    );
    let bad = vertices(f, |v| v[3].position = v[2].position);
    deny(
        "second-degenerate",
        &bad,
        &req,
        E::InvalidTriangle {
            draw_index: i,
            triangle_index: 1,
        },
    );
    let pc = s::chart("perspective-wedge");
    let bad = vertices(&pc.frame, |v| {
        for p in v {
            p.position.x = 0.;
        }
    });
    deny(
        "eye-on-plane",
        &bad,
        &req,
        E::InvalidTriangle {
            draw_index: i,
            triangle_index: 0,
        },
    );
    for (name, p) in [
        ("world-bound", Vec3::new(65537., -0.5, -4.)),
        ("near-outside", Vec3::new(-0.75, -0.5, -0.5)),
        ("far-outside", Vec3::new(-0.75, -0.5, -10.)),
        ("behind-eye", Vec3::new(-0.75, -0.5, 1.)),
    ] {
        let bad = vertices(f, |v| v[0].position = p);
        deny(
            name,
            &bad,
            &req,
            E::InvalidVertex {
                draw_index: i,
                vertex_index: 0,
            },
        );
    }
    for name in [
        "ambient",
        "point",
        "shadow-pass",
        "fog",
        "exposure",
        "tone-map",
        "taa",
        "jitter",
        "combined-only",
        "incoherent-eye",
    ] {
        let mut bad = f.clone();
        match name {
            "ambient" => bad.ambient = [0.25; 3],
            "point" => bad.lights.points.push(PointLight {
                position: Vec3::Z,
                color: [1.; 3],
                intensity: 1.,
                range: 4.,
            }),
            "shadow-pass" => bad.shadow_casters.push(f.draws[i].clone()),
            "fog" => {
                bad.lights.fog = Fog::Linear {
                    color: [0.25; 3],
                    near: 0.,
                    far: 4.,
                }
            }
            "exposure" => bad.post_process.exposure = 2.,
            "tone-map" => bad.post_process.tone_map = ToneMapMode::Reinhard,
            "taa" => bad.post_process.taa_enabled = true,
            "jitter" => bad.apply_subpixel_jitter([0.01, 0.]).unwrap(),
            "combined-only" => {
                bad.projection = Mat4::IDENTITY;
                bad.unjittered_projection = Mat4::IDENTITY;
            }
            "incoherent-eye" => bad.eye = Vec3::X,
            _ => unreachable!(),
        }
        deny(name, &bad, &req, E::UnsupportedFrame);
    }
    let mut bad = f.clone();
    bad.eye.x = f32::NAN;
    deny(
        "frame-first",
        &bad,
        &[usize::MAX],
        E::Frame(FrameError::InvalidCamera),
    );
    let mut bad = f.clone();
    Arc::make_mut(&mut bad.draws[0].material).unlit = true;
    deny(
        "hidden-invalid",
        &bad,
        &[0],
        E::UnsupportedSurface { draw_index: 0 },
    );
    deny(
        "late-invalid",
        &bad,
        &[i, 0],
        E::UnsupportedSurface { draw_index: 0 },
    );
    for w in [1, 4] {
        s::record("atomic-sentinel", w, &sentinel());
        s::record("atomic-populated", w, &s::ordinary(f, w));
        println!("R96_FLAT_ATOMIC workers={w} sentinel_and_populated=exact");
    }
}
