//! Proposed additive native CPU lightmap API, missing on the old contract.
#[path = "r63_baked_lightmap_support/mod.rs"]
mod support;
use std::sync::Arc;
use tria_geometry::{MeshData, Topology, Vertex};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuBakedLightmap, CpuBakedLightmapError,
    CpuBakedLightmapUv, Frame, Material, ShadingModel, SoftwareFramebuffer, Texture, TextureFilter,
    TextureTransform,
};

fn binding(request: support::Request<'_>) -> CpuBakedLightmap<'_> {
    CpuBakedLightmap {
        draw_index: request.draw_index,
        source: request.source,
        uv: match request.chart {
            support::Chart::Primary => CpuBakedLightmapUv::Primary,
            support::Chart::Secondary | support::Chart::Swapped => {
                CpuBakedLightmapUv::Complementary
            }
        },
        transform: request.transform,
        intensity: request.intensity,
    }
}

fn invoke(
    fb: &mut SoftwareFramebuffer,
    frame: &Frame,
    requests: &[CpuBakedLightmap<'_>],
    workers: usize,
) -> Result<(), CpuBakedLightmapError> {
    fb.render_with_baked_lightmaps(frame, requests, workers)
}

fn error_tag(e: CpuBakedLightmapError) -> (&'static str, usize) {
    match e {
        CpuBakedLightmapError::InvalidDraw { draw_index } => ("InvalidDraw", draw_index),
        CpuBakedLightmapError::DuplicateDraw { draw_index } => ("DuplicateDraw", draw_index),
        CpuBakedLightmapError::MissingSecondaryUv { draw_index } => {
            ("MissingSecondaryUv", draw_index)
        }
        CpuBakedLightmapError::UnsupportedSource { draw_index } => {
            ("UnsupportedSource", draw_index)
        }
        CpuBakedLightmapError::UnsupportedSurface { draw_index } => {
            ("UnsupportedSurface", draw_index)
        }
        CpuBakedLightmapError::InvalidIntensity { draw_index } => ("InvalidIntensity", draw_index),
        CpuBakedLightmapError::InvalidTransform { draw_index } => ("InvalidTransform", draw_index),
        unexpected => panic!("unexpected baked lightmap error {unexpected:?}"),
    }
}

fn record_atomic(label: &str, fb: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R63_LIGHTMAP_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let b: Vec<u8> = fb.pixels().iter().flatten().copied().collect();
        let d: Vec<u8> = fb.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("invalid-{label}.rgba")), b).unwrap();
        std::fs::write(dir.join(format!("invalid-{label}.depth-f32le")), d).unwrap();
    }
}

fn reject(name: &str, frame: &Frame, requests: &[CpuBakedLightmap<'_>], tag: &str, draw: usize) {
    // All fixtures are otherwise valid portable frames. This request, not a
    // preexisting invalid frame, must be rejected before normal rendering.
    frame.validate().unwrap();
    let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
    fb.clear([11, 22, 33, 44], 0.375);
    let before = fb.clone();
    let error = invoke(&mut fb, frame, requests, 4).unwrap_err();
    assert_eq!(error_tag(error), (tag, draw), "{name}");
    assert_eq!(fb, before, "{name} must preserve the framebuffer");
    record_atomic(name, &fb);
    println!("R63_LIGHTMAP_INVALID case={name} reason={tag} draw={draw} atomic=exact");
}

fn change_material(frame: &Frame, change: impl FnOnce(&mut Material)) -> Frame {
    let mut out = frame.clone();
    let mut material = (*out.draws[1].material).clone();
    change(&mut material);
    out.draws[1].material = Arc::new(material);
    out
}

#[test]
fn r63_desired_baked_lightmap_profile() {
    support::exercise(
        "desired",
        |frame, request, workers| {
            let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
            let requests: Vec<_> = request.into_iter().map(binding).collect();
            invoke(&mut fb, frame, &requests, workers).unwrap();
            fb
        },
        true,
    );

    let f = support::frame(support::CASES[0]);
    let tex = support::source(support::CASES[0]);
    let req = support::request(support::CASES[0], &tex).unwrap();
    let request = || binding(req);
    let mut r = request();
    r.draw_index = 99;
    reject("out-of-range", &f, &[r], "InvalidDraw", 99);
    reject("duplicate", &f, &[request(), request()], "DuplicateDraw", 1);
    let mut r = request();
    r.uv = CpuBakedLightmapUv::Complementary;
    reject("missing-secondary", &f, &[r], "MissingSecondaryUv", 1);

    let srgb = tex.clone().with_color_space(ColorSpace::Srgb);
    let mut r = request();
    r.source = &srgb;
    reject("srgb", &f, &[r], "UnsupportedSource", 1);
    let compressed = Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; 16],
        }],
    )
    .unwrap();
    let mut r = request();
    r.source = &compressed;
    reject("compressed", &f, &[r], "UnsupportedSource", 1);
    for (name, intensity) in [
        ("intensity-nan", f32::NAN),
        ("intensity-negative", -1.),
        ("intensity-high", 65.),
    ] {
        let mut r = request();
        r.intensity = intensity;
        reject(name, &f, &[r], "InvalidIntensity", 1);
    }
    let mut r = request();
    r.transform.rotation = f32::NAN;
    reject("rotation-nan", &f, &[r], "InvalidTransform", 1);

    // Finite authored UV and transform can still produce infinite products:
    // sx=2*MAX, then inf*0 in the rotation. Both filter paths must reject
    // before rendering; do not rely on texture wrapping to repair NaNs.
    let mut overflow = f.clone();
    let geom = &overflow.draws[1].mesh;
    let vertices = geom
        .vertices()
        .iter()
        .map(|v| Vertex { uv: [2., 0.], ..*v })
        .collect();
    overflow.draws[1].mesh =
        Arc::new(MeshData::from_vertices(vertices, geom.indices().to_vec()).unwrap());
    let linear = tex.clone().with_filter(TextureFilter::Linear);
    for (name, source) in [("overflow-nearest", &tex), ("overflow-linear", &linear)] {
        let mut r = request();
        r.source = source;
        r.transform = TextureTransform {
            scale: [f32::MAX, 1.],
            ..Default::default()
        };
        reject(name, &overflow, &[r], "InvalidTransform", 1);
    }

    let variants = [
        ("legacy-unlit", change_material(&f, |m| m.unlit = true)),
        (
            "explicit-unlit",
            change_material(&f, |m| m.shading_model = ShadingModel::Unlit),
        ),
        ("blend", change_material(&f, |m| m.blend = true)),
        ("base-alpha", change_material(&f, |m| m.base_color[3] = 0.5)),
        (
            "transmission",
            change_material(&f, |m| m.transmission = 0.5),
        ),
        ("clearcoat", change_material(&f, |m| m.clearcoat = 0.5)),
        (
            "sheen",
            change_material(&f, |m| m.sheen_color = [0.5, 0., 0.]),
        ),
        ("iridescence", change_material(&f, |m| m.iridescence = 0.5)),
        ("anisotropy", change_material(&f, |m| m.anisotropy = 0.5)),
        (
            "physical",
            change_material(&f, |m| m.shading_model = ShadingModel::Physical),
        ),
    ];
    for (name, frame) in variants {
        reject(name, &frame, &[request()], "UnsupportedSurface", 1);
    }
    let mut points = f.clone();
    points.draws[1].mesh = Arc::new(
        MeshData::from_vertices_with_topology(
            vec![points.draws[1].mesh.vertices()[0]],
            vec![0],
            Topology::PointList,
        )
        .unwrap(),
    );
    reject("point-list", &points, &[request()], "UnsupportedSurface", 1);
    println!("R63_LIGHTMAP_INVALID_TERMINAL rows=22 atomic=exact");
}
