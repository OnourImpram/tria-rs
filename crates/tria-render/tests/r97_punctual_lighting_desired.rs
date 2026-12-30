//! Explicit punctual-light profile: complete independent references and atomic typed admission.
mod r97_punctual_lighting_support;
use r97_punctual_lighting_support as s;
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CpuPunctualLight as L, CpuPunctualLightingError as E, Fog, Frame, FrameError, HemisphereLight,
    LightShadow, Material, RectAreaLight, ShadingModel, SoftwareFramebuffer, Texture, ToneMapMode,
};

fn selected(c: &s::Chart) -> Vec<L> {
    c.config
        .requests
        .iter()
        .map(|x| match *x {
            s::Chosen::Point(i) => L::Point(i),
            s::Chosen::Spot(i) => L::Spot(i),
        })
        .collect()
}
fn render(frame: &Frame, requests: &[L], workers: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_punctual_lighting(frame, requests, workers)
        .unwrap();
    t
}

#[test]
fn r97_desired_punctual_lighting_complete_panels() {
    for workers in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let requests = selected(&c);
            let pointers: Vec<_> = c
                .frame
                .draws
                .iter()
                .map(|d| (d.mesh.clone(), d.material.clone()))
                .collect();
            let point_lights = c.frame.lights.points.clone();
            let spot_lights = c.frame.lights.spots.clone();
            let direct = c.frame.lights.directionals.clone();
            let bounds = c.frame.triangle_world_bounds().unwrap();
            let probes = [[30, 30], [32, 32], [33, 33], [49, 32], [63, 63]];
            let before = probes.map(|p| c.frame.pick_pixel(p, s::SIZE).unwrap());
            if case == "point-half" {
                assert_eq!(before[1].unwrap().draw, s::INDEX);
                assert_eq!(before[3].unwrap().draw, 2);
                assert!(before[4].is_none());
            }
            let old = s::ordinary(&c.frame, workers);
            let actual = render(&c.frame, &requests, workers);
            let reference = s::ordinary(&s::baked(&c, &c.config.requests), workers);
            s::check(&c, &actual, &c.config.requests);
            s::exact(&actual, &reference);
            s::assert_depth(&actual, &old);
            assert_eq!(old.pixels() != actual.pixels(), s::changed(case), "{case}");
            s::exact(&actual, &render(&c.frame, &requests, 1));
            let mut reversed = requests.clone();
            reversed.reverse();
            s::exact(&actual, &render(&c.frame, &reversed, workers));
            assert_eq!(c.frame.lights.points, point_lights);
            assert_eq!(c.frame.lights.spots, spot_lights);
            assert_eq!(c.frame.lights.directionals, direct);
            assert_eq!(c.frame.triangle_world_bounds().unwrap(), bounds);
            assert_eq!(
                probes.map(|p| c.frame.pick_pixel(p, s::SIZE).unwrap()),
                before
            );
            assert!(
                c.frame
                    .draws
                    .iter()
                    .zip(&pointers)
                    .all(|(d, (mesh, mat))| Arc::ptr_eq(&d.mesh, mesh)
                        && Arc::ptr_eq(&d.material, mat))
            );
            if case == "cap" {
                assert_eq!(requests.len(), 64);
                s::exact(&actual, &render(&c.frame, &[L::Point(63)], workers));
            }
            s::record(&format!("desired-{case}"), workers, &actual);
            println!(
                "R97_PUNCTUAL_DESIRED case={case} workers={workers} light_color_depth_queries=exact"
            );
        }
        let populated = s::chart("mixed");
        let empty = render(&populated.frame, &[], workers);
        s::exact(&empty, &s::ordinary(&populated.frame, workers));
        s::record("desired-empty-mixed", workers, &empty);
        println!(
            "R97_PUNCTUAL_DESIRED case=empty-mixed workers={workers} light_color_depth_queries=exact"
        );
    }
    // Literal high-margin axis samples independent of either implementation.
    let axis = |case: &str| {
        let c = s::chart(case);
        render(&c.frame, &selected(&c), 1).pixels()[32 * 64 + 32]
    };
    assert_eq!(axis("point-floor-near"), [117, 73, 102, 255]);
    assert_eq!(axis("point-floor-far"), [117, 73, 102, 255]);
    assert_eq!(axis("point-above-floor"), [95, 58, 83, 255]);
    assert_eq!(axis("point-tiny-range"), [75, 45, 65, 255]);
    assert_eq!(axis("point-unbounded"), [84, 51, 73, 255]);
    assert_eq!(axis("point-unbounded-negative-zero"), [84, 51, 73, 255]);
    assert_eq!(axis("spot-quarter"), [52, 30, 45, 255]);
    assert_eq!(axis("spot-half"), [94, 58, 82, 255]);
    assert_eq!(axis("spot-three-quarter"), [120, 75, 105, 255]);
    assert_eq!(axis("spot-outside"), [0, 0, 0, 255]);
    assert_eq!(axis("point-cutoff"), [0, 0, 0, 255]);
    let c = s::chart("point-half");
    let reference = render(&c.frame, &selected(&c), 1);
    s::exact(&reference, &render(&c.frame, &selected(&c), 0));
    s::exact(&reference, &render(&c.frame, &selected(&c), usize::MAX));
}

fn deny(name: &str, f: &Frame, requests: &[L], error: E) {
    if let E::Frame(expected) = &error {
        assert_eq!(&f.validate().unwrap_err(), expected);
    } else {
        f.validate().unwrap();
    }
    for workers in [1, 4] {
        let populated = s::ordinary(&s::chart("point-half").frame, workers);
        for mut t in [s::sentinel(), populated] {
            let before = t.clone();
            assert_eq!(
                t.render_with_punctual_lighting(f, requests, workers)
                    .unwrap_err(),
                error,
                "{name}"
            );
            s::exact(&t, &before);
        }
        println!(
            "R97_PUNCTUAL_DENIAL case={name} workers={workers} typed=exact atomic_two_targets=exact"
        );
    }
}
fn edit_material(f: &Frame, i: usize, edit: impl FnOnce(&mut Material)) -> Frame {
    let mut out = f.clone();
    edit(Arc::make_mut(&mut out.draws[i].material));
    out
}
fn edit_vertex(f: &Frame, i: usize, edit: impl FnOnce(&mut [Vertex])) -> Frame {
    let mut out = f.clone();
    let src = &f.draws[i].mesh;
    let mut verts = src.vertices().to_vec();
    edit(&mut verts);
    out.draws[i].mesh = Arc::new(MeshData::from_vertices(verts, src.indices().to_vec()).unwrap());
    out
}
fn with_repeated_hidden(f: &Frame, mesh: MeshData) -> Frame {
    let mut out = f.clone();
    let mut d = out.draws[0].clone();
    d.mesh = Arc::new(mesh);
    out.draws = vec![d; 256];
    out
}
#[test]
fn r97_desired_punctual_lighting_atomic_denials() {
    let c = s::chart("mixed");
    let f = &c.frame;
    let p = L::Point(0);
    let s0 = L::Spot(0);
    let req = [p, s0];
    deny(
        "point-ordinal",
        f,
        &[L::Point(usize::MAX)],
        E::InvalidLight {
            light: L::Point(usize::MAX),
        },
    );
    deny(
        "spot-ordinal",
        f,
        &[L::Spot(usize::MAX)],
        E::InvalidLight {
            light: L::Spot(usize::MAX),
        },
    );
    deny(
        "point-duplicate",
        f,
        &[p, s0, p],
        E::DuplicateLight { light: p },
    );
    deny(
        "spot-duplicate",
        f,
        &[s0, p, s0],
        E::DuplicateLight { light: s0 },
    );
    deny("request-cap", f, &[p; 65], E::TooManyRequests { count: 65 });
    let mut bad = f.clone();
    bad.lights.points.resize(64, bad.lights.points[0]);
    deny("rig-point-cap", &bad, &req, E::TooManyLights { count: 66 });
    let mut bad = f.clone();
    bad.lights.spots.resize(62, bad.lights.spots[0]);
    deny("rig-spot-cap", &bad, &req, E::TooManyLights { count: 65 });
    for (name, value) in [
        ("negative-range", -1.),
        ("nan-range", f32::NAN),
        ("infinite-range", f32::INFINITY),
        ("bounded-range", 65537.),
    ] {
        let mut bad = f.clone();
        bad.lights.points[0].range = value;
        deny(
            &format!("point-{name}"),
            &bad,
            &req,
            E::InvalidRange { light: p },
        );
        let mut bad = f.clone();
        bad.lights.spots[0].range = value;
        deny(
            &format!("spot-{name}"),
            &bad,
            &req,
            E::InvalidRange { light: s0 },
        );
    }
    for (name, position) in [
        ("nan-position", Vec3::new(f32::NAN, 0., 0.)),
        ("inf-position", Vec3::new(0., f32::INFINITY, 0.)),
        ("bounded-position", Vec3::new(0., 0., 65537.)),
    ] {
        let mut bad = f.clone();
        bad.lights.points[0].position = position;
        deny(
            &format!("point-{name}"),
            &bad,
            &req,
            E::InvalidLightPosition { light: p },
        );
        let mut bad = f.clone();
        bad.lights.spots[0].position = position;
        deny(
            &format!("spot-{name}"),
            &bad,
            &req,
            E::InvalidLightPosition { light: s0 },
        );
    }
    for (name, color, intensity) in [
        ("negative-color", [-1., 1., 1.], 1.),
        ("nan-color", [1., f32::NAN, 1.], 1.),
        ("inf-color", [1., 1., f32::INFINITY], 1.),
        ("negative-intensity", [1.; 3], -1.),
        ("nan-intensity", [1.; 3], f32::NAN),
        ("inf-intensity", [1.; 3], f32::INFINITY),
        ("radiance-bound", [2.; 3], 33.),
        ("radiance-overflow", [f32::MAX; 3], f32::MAX),
    ] {
        let mut bad = f.clone();
        bad.lights.points[0].color = color;
        bad.lights.points[0].intensity = intensity;
        deny(
            &format!("point-{name}"),
            &bad,
            &req,
            E::InvalidLightRadiance { light: p },
        );
        let mut bad = f.clone();
        bad.lights.spots[0].color = color;
        bad.lights.spots[0].intensity = intensity;
        deny(
            &format!("spot-{name}"),
            &bad,
            &req,
            E::InvalidLightRadiance { light: s0 },
        );
    }
    for (name, direction) in [
        ("zero-direction", Vec3::ZERO),
        ("nan-direction", Vec3::new(f32::NAN, 0., 0.)),
        ("inf-direction", Vec3::new(0., f32::INFINITY, 0.)),
        ("bounded-direction", Vec3::new(0., 0., 65537.)),
    ] {
        let mut bad = f.clone();
        bad.lights.spots[0].direction = direction;
        deny(name, &bad, &req, E::InvalidSpotDirection { light: s0 });
    }
    for (name, inner, outer) in [
        ("negative-inner", -0.1, 1.),
        ("negative-outer", -0.2, -0.1),
        ("equal-cone", 0.5, 0.5),
        ("reverse-cone", 0.75, 0.5),
        ("too-wide-cone", 0.25, 1.6),
        ("narrow-cosine-interval", 0., 0.001),
        ("nan-inner", f32::NAN, 0.75),
        ("inf-outer", 0.25, f32::INFINITY),
    ] {
        let mut bad = f.clone();
        bad.lights.spots[0].inner_angle = inner;
        bad.lights.spots[0].outer_angle = outer;
        deny(name, &bad, &req, E::InvalidSpotCone { light: s0 });
    }
    // A bad later requested record and a malformed unbound authored local
    // source both fail before either framebuffer attachment changes.
    let mut bad = f.clone();
    bad.lights.spots[1].range = f32::NAN;
    deny(
        "late-selected",
        &bad,
        &[p, L::Spot(1)],
        E::InvalidRange { light: L::Spot(1) },
    );
    let mut bad = f.clone();
    bad.lights.points[1].intensity = f32::NAN;
    deny(
        "unbound-malformed",
        &bad,
        &req,
        E::InvalidLightRadiance { light: L::Point(1) },
    );

    let i = s::INDEX;
    let src = &f.draws[i].mesh;
    let mut bad = f.clone();
    bad.draws = vec![f.draws[0].clone(); 257];
    deny("draw-cap", &bad, &req, E::TooManyDraws { count: 257 });
    let mut v = src.vertices().to_vec();
    v.resize(4097, v[0]);
    let bad = with_repeated_hidden(
        f,
        MeshData::from_vertices(v, src.indices().to_vec()).unwrap(),
    );
    deny(
        "vertex-cap",
        &bad,
        &req,
        E::TooManyVertices { count: 256 * 4097 },
    );
    let bad = with_repeated_hidden(
        f,
        MeshData::from_vertices(src.vertices().to_vec(), [0, 1, 2].repeat(4097)).unwrap(),
    );
    deny(
        "index-cap",
        &bad,
        &req,
        E::TooManyIndices {
            count: 256 * 4097 * 3,
        },
    );
    let texture = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    for name in [
        "physical",
        "toon",
        "normal",
        "depth",
        "blend",
        "alpha",
        "mask",
        "transmission",
        "coat",
        "sheen",
        "iridescence",
        "anisotropy",
        "base-texture",
        "normal-texture",
        "mr-texture",
        "ao-texture",
        "emission-texture",
        "matcap",
        "emissive-bound",
    ] {
        let bad = edit_material(f, i, |m| match name {
            "physical" => m.shading_model = ShadingModel::Physical,
            "toon" => m.shading_model = ShadingModel::Toon { steps: 4 },
            "normal" => m.shading_model = ShadingModel::Normal,
            "depth" => m.shading_model = ShadingModel::Depth,
            "blend" => m.blend = true,
            "alpha" => m.base_color[3] = 0.5,
            "mask" => m.alpha_cutoff = Some(0.5),
            "transmission" => m.transmission = 0.5,
            "coat" => m.clearcoat = 0.5,
            "sheen" => m.sheen_color = [0.25; 3],
            "iridescence" => m.iridescence = 0.5,
            "anisotropy" => m.anisotropy = 0.5,
            "base-texture" => m.texture = Some(texture.clone()),
            "normal-texture" => m.normal_texture = Some(texture.clone()),
            "mr-texture" => m.metallic_roughness_texture = Some(texture.clone()),
            "ao-texture" => m.occlusion_texture = Some(texture.clone()),
            "emission-texture" => m.emissive_texture = Some(texture.clone()),
            "matcap" => m.matcap_texture = Some(texture.clone()),
            "emissive-bound" => m.emissive = [65.; 3],
            _ => unreachable!(),
        });
        deny(name, &bad, &req, E::UnsupportedSurface { draw_index: i });
    }
    let mut bad = f.clone();
    bad.draws[i]
        .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
        .unwrap();
    deny(
        "reflected-model",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    let mut bad = f.clone();
    bad.draws[i].morph_weights = vec![0.];
    deny(
        "morph-state",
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
    let bad = edit_material(f, 0, |m| m.shading_model = ShadingModel::Physical);
    deny(
        "hidden-unsupported",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: 0 },
    );
    let mut bad = f.clone();
    Arc::make_mut(&mut bad.draws[i].mesh)
        .set_colors(Some(vec![[1., 1., 1., 0.5]; 4]))
        .unwrap();
    deny(
        "vertex-alpha",
        &bad,
        &req,
        E::UnsupportedSurface { draw_index: i },
    );
    for (name, v) in [
        ("world-bound", Vec3::new(65537., 0., 0.)),
        ("near-outside", Vec3::new(0., 0., 3.)),
        ("far-outside", Vec3::new(0., 0., -3.)),
        ("behind-eye", Vec3::new(0., 0., 5.)),
    ] {
        let bad = edit_vertex(f, i, |vertices| vertices[0].position = v);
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
    for (name, v) in [
        ("zero-normal", Vec3::ZERO),
        ("normal-bound", Vec3::new(0., 0., 65537.)),
    ] {
        let bad = edit_vertex(f, i, |vertices| vertices[0].normal = v);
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
        "hemisphere",
        "rect",
        "fog",
        "tone-map",
        "exposure",
        "taa",
        "bloom",
        "jitter",
        "incoherent-eye",
        "point-shadow",
        "spot-shadow",
        "shadow-pass",
    ] {
        let mut bad = f.clone();
        match name {
            "ambient" => bad.ambient = [0.25; 3],
            "hemisphere" => {
                bad.lights.hemisphere = Some(HemisphereLight {
                    sky_color: [1.; 3],
                    ground_color: [0.25; 3],
                    intensity: 1.,
                })
            }
            "rect" => bad.lights.rects.push(RectAreaLight::default()),
            "fog" => {
                bad.lights.fog = Fog::Exp {
                    color: [0.25; 3],
                    density: 0.25,
                }
            }
            "tone-map" => bad.post_process.tone_map = ToneMapMode::Reinhard,
            "exposure" => bad.post_process.exposure = 2.,
            "taa" => bad.post_process.taa_enabled = true,
            "bloom" => bad.post_process.bloom_enabled = true,
            "jitter" => bad.apply_subpixel_jitter([0.01, 0.]).unwrap(),
            "incoherent-eye" => bad.eye = Vec3::X,
            "point-shadow" => bad.lights.point_shadows.push(LightShadow {
                light: 0,
                ..Default::default()
            }),
            "spot-shadow" => bad.lights.spot_shadows.push(LightShadow {
                light: 0,
                ..Default::default()
            }),
            "shadow-pass" => bad.shadow_casters.push(f.draws[i].clone()),
            _ => unreachable!(),
        }
        deny(name, &bad, &req, E::UnsupportedFrame);
    }
    let mut bad = f.clone();
    bad.eye.x = f32::NAN;
    deny(
        "frame-first",
        &bad,
        &[L::Point(usize::MAX)],
        E::Frame(FrameError::InvalidCamera),
    );

    // Capture the same two untouched whole attachments at the end, after one
    // genuine typed rejection, rather than calling the old no-API controls typed.
    for workers in [1, 4] {
        let mut sentinel = s::sentinel();
        let mut populated = s::ordinary(&s::chart("point-half").frame, workers);
        for t in [&mut sentinel, &mut populated] {
            let before = t.clone();
            assert_eq!(
                t.render_with_punctual_lighting(f, &[p, p], workers)
                    .unwrap_err(),
                E::DuplicateLight { light: p }
            );
            s::exact(t, &before);
        }
        s::record("desired-atomic-sentinel", workers, &sentinel);
        s::record("desired-atomic-populated", workers, &populated);
        println!("R97_PUNCTUAL_ATOMIC workers={workers} raw_two_targets=exact");
    }
}
