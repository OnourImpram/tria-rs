//! Desired explicit classic direct-lighting, original ordinal selection and atomic denials.
mod r94_classic_direct_support;
use r94_classic_direct_support as s;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Topology};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CpuClassicDirectError as E, CpuClassicDirectProfile as P,
    CpuDrawClassicDirectLighting as Req, DirectionalLight, Frame, FrameError, Material, PointLight,
    ShadingModel, SkinPalette, SoftwareFramebuffer, Sun, Texture, ToneMapMode,
};

fn request(index: usize, p: s::Classic) -> Req {
    Req {
        draw_index: index,
        profile: match p {
            s::Classic::Lambert => P::Lambert,
            s::Classic::Phong {
                color,
                shininess,
                strength,
            } => P::BlinnPhong {
                specular_color: color,
                shininess,
                specular_strength: strength,
            },
        },
    }
}

fn render(f: &Frame, reqs: &[Req], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_classic_direct_lighting(f, reqs, w).unwrap();
    t
}
fn left_eq(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    for y in 24..40 {
        assert_eq!(
            &a.pixels()[y * 64 + 8..y * 64 + 24],
            &b.pixels()[y * 64 + 8..y * 64 + 24]
        );
    }
}

#[test]
fn r94_desired_classic_direct_complete_panels() {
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
            let before = c.frame.triangle_world_bounds().unwrap();
            let picked =
                [[16, 32], [48, 32]].map(|p| c.frame.pick_pixel(p, s::SIZE).unwrap().unwrap());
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
            if matches!(case, "hidden" | "backlit" | "horizon" | "no-light") {
                s::exact(&actual, &old);
            }
            assert_eq!(c.frame.triangle_world_bounds().unwrap(), before);
            assert_eq!(
                c.frame.pick_pixel([16, 32], s::SIZE).unwrap().unwrap(),
                picked[0]
            );
            assert_eq!(
                c.frame.pick_pixel([48, 32], s::SIZE).unwrap().unwrap(),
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
            println!("R94_CLASSIC_DESIRED case={case} workers={w} lighting_depth_queries=exact");
        }
        let c = s::chart("front-phong");
        let old = s::ordinary(&c.frame, w);
        let empty = render(&c.frame, &[], w);
        s::exact(&empty, &old);
        s::record("desired-empty", w, &empty);
        println!("R94_CLASSIC_DESIRED case=empty workers={w} lighting_depth_queries=exact");
    }
    let observed = |case| {
        let c = s::chart(case);
        let requests = c
            .requests
            .iter()
            .map(|&(i, p)| request(i, p))
            .collect::<Vec<_>>();
        render(&c.frame, &requests, 1)
    };
    let front = observed("front-phong");
    assert_eq!(front.pixels()[32 * 64 + 16], [72, 72, 48, 255]);
    let lambert = observed("lambert");
    assert_eq!(lambert.pixels()[32 * 64 + 16], [56, 56, 15, 255]);
    s::exact(&lambert, &observed("zero-strength"));
    s::exact(&lambert, &observed("signed-zero"));
    s::exact(&front, &observed("vertex-color"));
    left_eq(&front, &observed("ignored-pbr"));
    let tilted = observed("tilted");
    assert_eq!(tilted.pixels(), observed("rotated").pixels());
    assert_eq!(tilted.pixels(), observed("nonuniform").pixels());
    assert_ne!(
        observed("zero-f0-grazing").pixels(),
        observed("grazing-lambert").pixels()
    );
    assert_ne!(
        observed("exponent-one").pixels(),
        observed("exponent-128").pixels()
    );
    assert_ne!(
        observed("tail-eight").pixels(),
        observed("tail-128").pixels()
    );
    let c = s::chart("front-phong");
    let reqs = c
        .requests
        .iter()
        .map(|&(i, p)| request(i, p))
        .collect::<Vec<_>>();
    s::exact(&front, &render(&c.frame, &reqs, 0));
    s::exact(&front, &render(&c.frame, &reqs, usize::MAX));
}
fn sentinel() -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.clear([37, 19, 71, 43], f32::from_bits(0x7fc0_2345));
    t
}
fn deny(name: &str, f: &Frame, reqs: &[Req], error: E) {
    if let E::Frame(err) = &error {
        assert_eq!(&f.validate().unwrap_err(), err);
    } else {
        f.validate().unwrap();
    }
    for w in [1, 4] {
        let mut t = sentinel();
        let before = t.clone();
        assert_eq!(
            t.render_with_classic_direct_lighting(f, reqs, w)
                .unwrap_err(),
            error
        );
        s::exact(&t, &before);
        println!("R94_CLASSIC_DENIAL case={name} workers={w} typed=exact atomic=exact");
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
fn r94_desired_classic_direct_atomic_denials() {
    let c = s::chart("front-phong");
    let f = &c.frame;
    let i = s::INDEX;
    let q = Req {
        draw_index: i,
        profile: P::Lambert,
    };
    let phong = |specular_color, shininess, specular_strength| Req {
        draw_index: i,
        profile: P::BlinnPhong {
            specular_color,
            shininess,
            specular_strength,
        },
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
    for (name, value) in [
        ("nan", f32::NAN),
        ("inf", f32::INFINITY),
        ("negative", -0.125),
        ("high", 1.125),
    ] {
        deny(
            &format!("color-{name}"),
            f,
            &[phong([0.25, value, 0.5], 8., 1.)],
            E::InvalidSpecularColor { draw_index: i },
        );
        deny(
            &format!("strength-{name}"),
            f,
            &[phong([0.25; 3], 8., value)],
            E::InvalidSpecularStrength { draw_index: i },
        );
    }
    for (name, value) in [
        ("nan", f32::NAN),
        ("inf", f32::INFINITY),
        ("negative", -1.),
        ("zero", 0.),
        ("below", 0.5),
        ("high", 129.),
    ] {
        deny(
            &format!("shininess-{name}"),
            f,
            &[phong([0.25; 3], value, 0.)],
            E::InvalidShininess { draw_index: i },
        );
    }
    let tex = Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear),
    );
    for name in [
        "physical",
        "unlit",
        "metallic",
        "blend",
        "alpha-mask",
        "double-sided",
        "transmission",
        "clearcoat",
        "anisotropy",
        "sheen",
        "iridescence",
        "emission",
        "base-map",
        "normal-map",
        "mr-map",
        "ao-map",
        "emission-map",
        "matcap",
    ] {
        let bad = material_edit(f, |m| match name {
            "physical" => m.shading_model = ShadingModel::Physical,
            "unlit" => m.unlit = true,
            "metallic" => m.metallic = 0.125,
            "blend" => m.blend = true,
            "alpha-mask" => m.alpha_cutoff = Some(0.5),
            "double-sided" => m.double_sided = true,
            "transmission" => m.transmission = 0.5,
            "clearcoat" => m.clearcoat = 0.5,
            "anisotropy" => m.anisotropy = 0.5,
            "sheen" => m.sheen_color = [0.25; 3],
            "iridescence" => m.iridescence = 0.5,
            "emission" => m.emissive = [0.25; 3],
            "base-map" => m.texture = Some(tex.clone()),
            "normal-map" => m.normal_texture = Some(tex.clone()),
            "mr-map" => m.metallic_roughness_texture = Some(tex.clone()),
            "ao-map" => m.occlusion_texture = Some(tex.clone()),
            "emission-map" => m.emissive_texture = Some(tex.clone()),
            "matcap" => m.matcap_texture = Some(tex.clone()),
            _ => unreachable!(),
        });
        deny(name, &bad, &[q], E::UnsupportedSurface { draw_index: i });
    }
    let mut reflected = f.clone();
    reflected.draws[i]
        .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
        .unwrap();
    deny(
        "reflected",
        &reflected,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut selected = f.clone();
    selected.draws[i].selected = true;
    deny(
        "selected",
        &selected,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut caster = f.clone();
    caster.draws[i].shadows.cast = true;
    deny(
        "caster",
        &caster,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let m = &f.draws[i].mesh;
    let mut lines = f.clone();
    lines.draws[i].mesh = Arc::new(
        MeshData::from_vertices_with_topology(
            m.vertices().to_vec(),
            vec![0, 1],
            Topology::LineList,
        )
        .unwrap(),
    );
    deny(
        "lines",
        &lines,
        &[q],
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
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut skin = f.clone();
    skin.draws[i].mesh = Arc::new(
        (**m)
            .clone()
            .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
            .unwrap(),
    );
    deny(
        "skin-stream",
        &skin,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    skin.skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    skin.draws[i].skin_index = Some(0);
    deny(
        "active-skin",
        &skin,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut alpha = f.clone();
    Arc::make_mut(&mut alpha.draws[i].mesh)
        .set_colors(Some(vec![[1., 1., 1., 0.5]; 4]))
        .unwrap();
    deny(
        "vertex-alpha",
        &alpha,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let zero = vertices(f, |v| v[0].normal = Vec3::ZERO);
    deny(
        "zero-normal",
        &zero,
        &[q],
        E::InvalidNormal {
            draw_index: i,
            vertex_index: 0,
        },
    );
    let opposed = vertices(f, |v| v[0].normal = -Vec3::Z);
    deny(
        "opposed-normal-chart",
        &opposed,
        &[q],
        E::UnsupportedSurface { draw_index: i },
    );
    let mut ambient = f.clone();
    ambient.ambient = [0.125; 3];
    deny("ambient", &ambient, &[q], E::UnsupportedFrame);
    let mut point = f.clone();
    point.lights.points.push(PointLight {
        position: Vec3::Z,
        color: [1.; 3],
        intensity: 1.,
        range: 4.,
    });
    deny("point", &point, &[q], E::UnsupportedFrame);
    let mut count = f.clone();
    count.lights.directionals = vec![DirectionalLight::default(); 5];
    deny("light-count", &count, &[q], E::UnsupportedFrame);
    let mut radiance = f.clone();
    radiance.lights.directionals[0].color = [65.; 3];
    deny("radiance", &radiance, &[q], E::UnsupportedFrame);
    let mut sun = f.clone();
    sun.sun = Sun {
        direction: Vec3::Z,
        color: [65.; 3],
    };
    sun.lights.sun = Some(Sun {
        direction: Vec3::Z,
        color: [0.; 3],
    });
    deny("sun-radiance", &sun, &[q], E::UnsupportedFrame);
    let mut shadow = f.clone();
    shadow.shadow_casters.push(f.draws[i].clone());
    deny("shadow-pass", &shadow, &[q], E::UnsupportedFrame);
    let mut post = f.clone();
    post.post_process.taa_enabled = true;
    deny("taa", &post, &[q], E::UnsupportedFrame);
    let mut tone = f.clone();
    tone.post_process.tone_map = ToneMapMode::Reinhard;
    deny("tone-map", &tone, &[q], E::UnsupportedFrame);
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
    deny(
        "hidden-invalid",
        f,
        &[Req {
            draw_index: 0,
            ..phong([0.25; 3], 0., 0.)
        }],
        E::InvalidShininess { draw_index: 0 },
    );
    deny(
        "late-invalid",
        f,
        &[
            q,
            Req {
                draw_index: 0,
                ..phong([f32::NAN; 3], 8., 0.)
            },
        ],
        E::InvalidSpecularColor { draw_index: 0 },
    );
    for w in [1, 4] {
        s::record("atomic-sentinel", w, &sentinel());
        println!("R94_CLASSIC_ATOMIC workers={w} target=exact");
    }
}
