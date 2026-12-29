//! Desired explicit view-depth fog with whole-target and typed atomic checks.
mod r95_view_depth_fog_support;
use r95_view_depth_fog_support as s;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Topology};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CpuDrawViewDepthFog as Req, CpuViewDepthFogError as E, CpuViewDepthFogProfile as P,
    Fog, Frame, FrameError, Material, PointLight, ShadingModel, SkinPalette, SoftwareFramebuffer,
    Texture, ToneMapMode,
};

fn request(index: usize, p: s::Profile) -> Req {
    Req {
        draw_index: index,
        profile: match p {
            s::Profile::Smoothstep { color, near, far } => P::Smoothstep { color, near, far },
            s::Profile::Exp2 { color, density } => P::Exp2 { color, density },
        },
    }
}
fn render(f: &Frame, reqs: &[Req], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_view_depth_fog(f, reqs, w).unwrap();
    t
}
const LEFT: usize = 32 * 64 + 8;
const RIGHT: usize = 32 * 64 + 36;
#[test]
fn r95_desired_view_depth_fog_complete_panels() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let reqs = c
                .requests
                .iter()
                .map(|&(i, p)| request(i, p))
                .collect::<Vec<_>>();
            let pointers = c
                .frame
                .draws
                .iter()
                .map(|d| (d.mesh.clone(), d.material.clone()))
                .collect::<Vec<_>>();
            let bounds = c.frame.triangle_world_bounds().unwrap();
            let picked =
                [[8, 32], [36, 32]].map(|p| c.frame.pick_pixel(p, s::SIZE).unwrap().unwrap());
            assert_eq!(picked[0].draw, 1);
            assert_eq!(picked[1].draw, 2);
            let old = s::ordinary(&c.frame, w);
            let actual = render(&c.frame, &reqs, w);
            s::check(case, &actual, &c.requests);
            s::assert_depth(&actual, &old);
            s::exact(&actual, &render(&c.frame, &reqs, 1));
            if s::has_baked(case) {
                s::exact(&actual, &s::ordinary(&s::baked(case, &c), w));
            }
            if matches!(case, "hidden" | "smooth-below" | "smooth-near") {
                s::exact(&actual, &old);
            }
            if matches!(case, "ortho-equal-depth" | "perspective-equal-depth") {
                assert_eq!(actual.pixels()[LEFT], actual.pixels()[RIGHT]);
                assert_ne!(old.pixels()[LEFT], old.pixels()[RIGHT]);
            }
            if matches!(
                case,
                "zero-density" | "negative-zero-density" | "replace-near"
            ) {
                assert_eq!(actual.pixels()[LEFT], [99, 188, 137, 255]);
                assert_ne!(actual.pixels()[LEFT], old.pixels()[LEFT]);
                assert_eq!(actual.pixels()[RIGHT], old.pixels()[RIGHT]);
            }
            assert_eq!(c.frame.triangle_world_bounds().unwrap(), bounds);
            assert_eq!(
                c.frame.pick_pixel([8, 32], s::SIZE).unwrap().unwrap(),
                picked[0]
            );
            assert_eq!(
                c.frame.pick_pixel([36, 32], s::SIZE).unwrap().unwrap(),
                picked[1]
            );
            assert!(
                c.frame
                    .draws
                    .iter()
                    .zip(&pointers)
                    .all(|(d, (m, mat))| Arc::ptr_eq(&d.mesh, m) && Arc::ptr_eq(&d.material, mat))
            );
            s::record(&format!("desired-{case}"), w, &actual);
            println!("R95_FOG_DESIRED case={case} workers={w} fog_depth_queries=exact");
        }
        let c = s::chart("smooth-mid");
        let old = s::ordinary(&c.frame, w);
        let empty = render(&c.frame, &[], w);
        s::exact(&empty, &old);
        s::record("desired-empty", w, &empty);
        println!("R95_FOG_DESIRED case=empty workers={w} fog_depth_queries=exact");
    }
    let observed = |case| {
        let c = s::chart(case);
        let r = c
            .requests
            .iter()
            .map(|&(i, p)| request(i, p))
            .collect::<Vec<_>>();
        render(&c.frame, &r, 1)
    };
    let mid = observed("smooth-mid");
    assert_eq!(mid.pixels()[LEFT], [162, 162, 162, 255]);
    assert_eq!(
        observed("smooth-quarter").pixels()[LEFT],
        [119, 180, 145, 255]
    );
    assert_eq!(
        observed("smooth-three-quarter").pixels()[LEFT],
        [205, 145, 180, 255]
    );
    assert_eq!(observed("exp2-mid").pixels()[LEFT], [153, 166, 159, 255]);
    assert_eq!(observed("hdr").pixels()[LEFT], [255, 162, 162, 255]);
    assert_eq!(
        observed("exp2-saturated").pixels()[LEFT],
        [225, 137, 188, 255]
    );
    s::exact(&mid, &observed("vertex-color"));
    s::exact(&mid, &observed("scaled-model"));
    s::exact(
        &observed("zero-density"),
        &observed("negative-zero-density"),
    );
    let c = s::chart("smooth-mid");
    let r = [request(s::INDEX, s::smooth())];
    s::exact(&mid, &render(&c.frame, &r, 0));
    s::exact(&mid, &render(&c.frame, &r, usize::MAX));
}
fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.clear([37, 19, 71, 43], f32::from_bits(0x7fc0_2345));
    t
}
fn deny(name: &str, f: &Frame, r: &[Req], error: E) {
    if let E::Frame(err) = &error {
        assert_eq!(&f.validate().unwrap_err(), err);
    } else {
        f.validate().unwrap();
    }
    for w in [1, 4] {
        let mut t = sentinel();
        let before = t.clone();
        assert_eq!(t.render_with_view_depth_fog(f, r, w).unwrap_err(), error);
        s::exact(&t, &before);
        println!("R95_FOG_DENIAL case={name} workers={w} typed=exact atomic=exact");
    }
}
fn material_edit(f: &Frame, edit: impl FnOnce(&mut Material)) -> Frame {
    let mut out = f.clone();
    edit(Arc::make_mut(&mut out.draws[s::INDEX].material));
    out
}
fn vertices(f: &Frame, edit: impl FnOnce(&mut [tria_geometry::Vertex])) -> Frame {
    let mut out = f.clone();
    let m = &f.draws[s::INDEX].mesh;
    let mut v = m.vertices().to_vec();
    edit(&mut v);
    out.draws[s::INDEX].mesh = Arc::new(MeshData::from_vertices(v, m.indices().to_vec()).unwrap());
    out
}
#[test]
fn r95_desired_view_depth_fog_atomic_denials() {
    let c = s::chart("smooth-mid");
    let f = &c.frame;
    let i = s::INDEX;
    let color = [0.75, 0.25, 0.5];
    let q = request(i, s::smooth());
    let smooth = |color, near, far| Req {
        draw_index: i,
        profile: P::Smoothstep { color, near, far },
    };
    let exp = |color, density| Req {
        draw_index: i,
        profile: P::Exp2 { color, density },
    };
    deny(
        "ordinal",
        f,
        &[Req {
            draw_index: usize::MAX,
            ..q
        }],
        E::InvalidDraw {
            draw_index: usize::MAX,
        },
    );
    deny("duplicate", f, &[q, q], E::DuplicateDraw { draw_index: i });
    deny("request-cap", f, &[q; 257], E::TooManyDraws { count: 257 });
    for (name, v) in [
        ("nan", f32::NAN),
        ("inf", f32::INFINITY),
        ("negative", -0.125),
        ("high", 1.125),
    ] {
        deny(
            &format!("smooth-color-{name}"),
            f,
            &[smooth([0.25, v, 0.5], 2., 6.)],
            E::InvalidColor { draw_index: i },
        );
        deny(
            &format!("exp-color-{name}"),
            f,
            &[exp([0.25, v, 0.5], 0.)],
            E::InvalidColor { draw_index: i },
        );
    }
    for (name, near, far) in [
        ("nan", f32::NAN, 6.),
        ("inf", 2., f32::INFINITY),
        ("negative", -1., 6.),
        ("equal", 2., 2.),
        ("reversed", 6., 2.),
        ("high", 2., 65537.),
    ] {
        deny(
            &format!("range-{name}"),
            f,
            &[smooth(color, near, far)],
            E::InvalidRange { draw_index: i },
        );
    }
    for (name, v) in [
        ("nan", f32::NAN),
        ("inf", f32::INFINITY),
        ("negative", -0.125),
        ("high", 16.125),
    ] {
        deny(
            &format!("density-{name}"),
            f,
            &[exp(color, v)],
            E::InvalidDensity { draw_index: i },
        );
    }
    let tex = Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear),
    );
    for name in [
        "physical",
        "toon",
        "normal",
        "blend",
        "alpha",
        "alpha-mask",
        "double-sided",
        "transmission",
        "coat",
        "sheen",
        "iridescence",
        "anisotropy",
        "base-map",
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
            "normal" => m.shading_model = ShadingModel::Normal,
            "blend" => m.blend = true,
            "alpha" => m.base_color[3] = 0.5,
            "alpha-mask" => m.alpha_cutoff = Some(0.5),
            "double-sided" => m.double_sided = true,
            "transmission" => m.transmission = 0.5,
            "coat" => m.clearcoat = 0.5,
            "sheen" => m.sheen_color = [0.25; 3],
            "iridescence" => m.iridescence = 0.5,
            "anisotropy" => m.anisotropy = 0.5,
            "base-map" => m.texture = Some(tex.clone()),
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
        deny(name, &bad, &[q], E::UnsupportedSurface { draw_index: i });
    }
    let mut bad = f.clone();
    bad.draws[i]
        .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
        .unwrap();
    deny(
        "reflected",
        &bad,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i].selected = true;
    deny(
        "selected",
        &bad,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i].shadows.cast = true;
    deny(
        "caster",
        &bad,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let m = &f.draws[i].mesh;
    let mut bad = f.clone();
    bad.draws[i].mesh = Arc::new(
        MeshData::from_vertices_with_topology(
            m.vertices().to_vec(),
            vec![0, 1],
            Topology::LineList,
        )
        .unwrap(),
    );
    deny("lines", &bad, &[q], E::UnsupportedSurface { draw_index: i });
    let mut bad = f.clone();
    Arc::make_mut(&mut bad.draws[i].mesh)
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]; 4],
            ..Default::default()
        }])
        .unwrap();
    deny("morph", &bad, &[q], E::UnsupportedSurface { draw_index: i });
    let mut bad = f.clone();
    bad.draws[i].mesh = Arc::new(
        (**m)
            .clone()
            .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
            .unwrap(),
    );
    deny(
        "skin-stream",
        &bad,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    bad.skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    bad.draws[i].skin_index = Some(0);
    deny(
        "active-skin",
        &bad,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    Arc::make_mut(&mut bad.draws[i].mesh)
        .set_colors(Some(vec![[1., 1., 1., 0.5]; 4]))
        .unwrap();
    deny(
        "vertex-alpha",
        &bad,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let bad = vertices(f, |v| v[0].position.z = -0.5);
    deny(
        "near-clipped",
        &bad,
        &[q],
        E::InvalidDepth {
            draw_index: i,
            vertex_index: 0,
        },
    );
    let bad = vertices(f, |v| v[0].position.z = -10.);
    deny(
        "far-clipped",
        &bad,
        &[q],
        E::InvalidDepth {
            draw_index: i,
            vertex_index: 0,
        },
    );
    let bad = vertices(f, |v| v[0].position.z = 1.);
    deny(
        "behind-camera",
        &bad,
        &[q],
        E::InvalidDepth {
            draw_index: i,
            vertex_index: 0,
        },
    );
    for name in [
        "ambient",
        "point",
        "shadow-pass",
        "exposure",
        "tone-map",
        "taa",
        "jitter",
        "combined-only",
        "incoherent-eye",
        "global-nan",
        "global-reversed",
        "global-negative",
        "global-high",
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
            "exposure" => bad.post_process.exposure = 2.,
            "tone-map" => bad.post_process.tone_map = ToneMapMode::Reinhard,
            "taa" => bad.post_process.taa_enabled = true,
            "jitter" => bad.apply_subpixel_jitter([0.01, 0.]).unwrap(),
            "combined-only" => {
                bad.projection = Mat4::IDENTITY;
                bad.unjittered_projection = Mat4::IDENTITY;
            }
            "incoherent-eye" => bad.eye = Vec3::X,
            "global-nan" => {
                bad.lights.fog = Fog::Exp2 {
                    color: [f32::NAN; 3],
                    density: 0.,
                }
            }
            "global-reversed" => {
                bad.lights.fog = Fog::Linear {
                    color,
                    near: 6.,
                    far: 2.,
                }
            }
            "global-negative" => {
                bad.lights.fog = Fog::Exp {
                    color,
                    density: -0.125,
                }
            }
            "global-high" => {
                bad.lights.fog = Fog::Exp2 {
                    color,
                    density: 16.125,
                }
            }
            _ => unreachable!(),
        }
        deny(name, &bad, &[q], E::UnsupportedFrame);
    }
    let mut bad = f.clone();
    bad.eye.x = f32::NAN;
    deny(
        "frame-first",
        &bad,
        &[Req {
            draw_index: usize::MAX,
            ..q
        }],
        E::Frame(FrameError::InvalidCamera),
    );
    let bad = Req {
        draw_index: 0,
        ..exp(color, f32::NAN)
    };
    deny(
        "hidden-invalid",
        f,
        &[bad],
        E::InvalidDensity { draw_index: 0 },
    );
    deny(
        "late-invalid",
        f,
        &[q, bad],
        E::InvalidDensity { draw_index: 0 },
    );
    for w in [1, 4] {
        s::record("atomic-sentinel", w, &sentinel());
        println!("R95_FOG_ATOMIC workers={w} target=exact");
    }
}
