//! Original native OBJ/MTL normal-domain and actual CPU/GLB interchange controls.
//! No external assets or cross-renderer pixel claim.
#![cfg(feature = "assets")]

use std::{path::Path, sync::Arc};
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, UvTransform},
    export::GlbExport,
    prelude::*,
    render::TextureTransform,
};

const SIZE: [u32; 2] = [81, 63];
const LIB: &str = "relief.mtl";
const IMG: &str = "../normal%20A  B.png?rev=2";
const OBJ: &str = "mtllib relief.mtl\no relief\nv -0.5 -0.5 .25\nv .5 -0.5 .25\nv .5 .5 .25\nv -0.5 .5 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Relief\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const POS: [[f32; 3]; 4] = [
    [-0.5, -0.5, 0.25],
    [0.5, -0.5, 0.25],
    [0.5, 0.5, 0.25],
    [-0.5, 0.5, 0.25],
];
const UV: [[f32; 2]; 4] = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
const IDX: [u32; 6] = [0, 1, 2, 0, 2, 3];
const BASE: [f32; 4] = [0.75, 0.5, 0.25, 1.];
const GLOW: [f32; 3] = [0.125, 0.25, 0.375];
const PATTERN: [u8; 16] = [
    230, 128, 255, 255, 128, 230, 255, 255, 25, 128, 255, 255, 128, 25, 255, 255,
];
const CONSTANT: [u8; 16] = [
    230, 200, 255, 255, 230, 200, 255, 255, 230, 200, 255, 255, 230, 200, 255, 255,
];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    options: &'static str,
    pixels: [u8; 16],
    scale: [f32; 2],
    offset: [f32; 2],
}
const CASES: [Case; 3] = [
    Case {
        name: "plain",
        options: "",
        pixels: PATTERN,
        scale: [1., 1.],
        offset: [0., 0.],
    },
    Case {
        name: "triplet",
        options: "-s 2 .5 1 -o .25 .625 0",
        pixels: PATTERN,
        scale: [2., 0.5],
        offset: [0.25, -0.125],
    },
    Case {
        name: "reflected",
        options: "-s -1 1 7 -o 1 0 -5",
        pixels: CONSTANT,
        scale: [-1., 1.],
        offset: [1., 0.],
    },
];
fn texture_transform(c: Case) -> TextureTransform {
    TextureTransform {
        offset: c.offset,
        scale: c.scale,
        rotation: 0.,
    }
}
fn authored_uv(c: Case) -> UvTransform {
    UvTransform {
        set: 0,
        offset: c.offset,
        scale: c.scale,
        rotation: 0.,
    }
}
fn parse(c: Case, selected: bool, resolved: bool) -> (Asset, Vec<String>) {
    let line = if selected {
        format!("norm {} {IMG}", c.options)
    } else {
        String::new()
    };
    let mtl = format!("newmtl Relief\nKd .75 .5 .25\nKe .125 .25 .375\nPm .125\nPr .625\n{line}\n");
    let png = tria::render::encode_png(2, 2, &c.pixels).unwrap();
    write_raw("source.obj", OBJ.as_bytes());
    if selected && resolved {
        write_raw(&format!("{}-source.mtl", c.name), mtl.as_bytes());
        write_raw(&format!("{}-source.png", c.name), &png);
    }
    let mut calls = Vec::new();
    let asset = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        match uri {
            LIB => Some(mtl.as_bytes()),
            IMG if resolved => Some(png.as_slice()),
            IMG => None,
            _ => panic!("R68 unexpected facade resolver URI {uri:?}"),
        }
    })
    .unwrap();
    let primitive = &asset.meshes[0].primitives[0];
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    assert_eq!(asset.materials.len(), 1);
    assert_eq!(primitive.mesh.indices(), IDX);
    assert_eq!(primitive.mesh.vertices().len(), 4);
    for (v, (p, uv)) in primitive
        .mesh
        .vertices()
        .iter()
        .zip(POS.into_iter().zip(UV))
    {
        assert_eq!(v.position.to_array(), p);
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, uv);
    }
    assert!(primitive.mesh.tangents().is_none());
    let m = &asset.materials[0];
    assert_eq!(m.base_color, BASE);
    assert_eq!(m.emissive, GLOW);
    assert_eq!(m.normal_scale, 1.);
    assert_eq!(m.metallic, 0.125);
    assert_eq!(m.roughness, 0.625);
    assert!(m.base_color_texture.is_none() && m.emissive_texture.is_none());
    (asset, calls)
}
fn expected_mesh(normal: Vec3) -> MeshData {
    let vertices = POS
        .into_iter()
        .zip(UV)
        .map(|(position, uv)| Vertex {
            position: Vec3::from_array(position),
            normal,
            uv,
        })
        .collect();
    MeshData::from_vertices_with_topology(vertices, IDX.to_vec(), Topology::TriangleList).unwrap()
}
fn direct(c: Case, mapped: bool, diagnostic: bool, normal: Vec3) -> Stage {
    let mut stage = Stage::default();
    let g = stage.meshes.insert(expected_mesh(normal));
    let m = stage.materials.insert(Material {
        base_color: BASE,
        emissive: GLOW,
        metallic: 0.125,
        roughness: 0.625,
        normal_texture: mapped.then(|| {
            Arc::new(
                Texture::new(2, 2, c.pixels.to_vec())
                    .unwrap()
                    .with_color_space(ColorSpace::Linear)
                    .with_address_modes(AddressMode::Repeat, AddressMode::Repeat),
            )
        }),
        normal_uv: if mapped {
            texture_transform(c)
        } else {
            TextureTransform::default()
        },
        shading_model: if diagnostic {
            ShadingModel::Normal
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    });
    let id = stage.scene.add_root(Node::new("relief")).unwrap();
    stage.attach(id, g, m).unwrap();
    stage
}
fn material(model: &Imported) -> &Material {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    model.stage.materials.get(b.material).unwrap()
}
fn diagnostic(model: &mut Imported) {
    let b = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    let mut m = material(model).clone();
    m.shading_model = ShadingModel::Normal;
    model.stage.materials.replace(b.material, m).unwrap();
}
fn render(stage: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.18; 3];
    f.sun.direction = Vec3::new(0.65, 0.15, 1.).try_normalize().unwrap();
    f.sun.color = [0.8; 3];
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.directionals.clear();
    f.lights.points.clear();
    f.lights.spots.clear();
    f.lights.rects.clear();
    f.lights.point_shadows.clear();
    f.lights.spot_shadows.clear();
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}
fn coverage(im: &SoftwareFramebuffer) -> usize {
    im.depth().iter().filter(|&&z| z < 1.).count()
}
fn diff(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn center(im: &SoftwareFramebuffer) -> [u8; 4] {
    let i = (SIZE[1] / 2 * SIZE[0] + SIZE[0] / 2) as usize;
    assert!(im.depth()[i] < 1.);
    im.pixels()[i]
}
fn write_raw(name: &str, data: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R68_NORM_RAW") {
        let path = Path::new(&dir);
        std::fs::create_dir_all(path).unwrap();
        std::fs::write(path.join(name), data).unwrap();
    }
}
fn capture(name: &str, im: &SoftwareFramebuffer) {
    let rgba: Vec<_> = im.pixels().iter().flatten().copied().collect();
    let depth: Vec<_> = im.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
    write_raw(&format!("{name}.rgba"), &rgba);
    write_raw(&format!("{name}.depth"), &depth);
}
fn color_metadata(model: &Imported, c: Case) {
    let m = material(model);
    assert_eq!(m.base_color, BASE);
    assert_eq!(m.emissive, GLOW);
    assert_eq!(m.normal_scale, 1.);
    assert_eq!(m.normal_uv, texture_transform(c));
    let normal = m.normal_texture.as_ref().unwrap();
    assert_eq!(normal.rgba(), &c.pixels);
    assert_eq!(normal.color_space(), ColorSpace::Linear);
    assert_eq!(normal.filter(), TextureFilter::Linear);
    assert_eq!(normal.address_modes(), [AddressMode::Repeat; 2]);
    assert!(!normal.uses_secondary_uv());
}
fn glb(stage: &Stage, name: &str) -> Vec<u8> {
    let b = GlbExport::new(stage).to_bytes().unwrap();
    write_raw(name, &b);
    b
}

#[test]
fn r68_prior_plain_cpu_and_independent_normal_axes() {
    let (asset, calls) = parse(CASES[0], false, true);
    assert_eq!(calls, [LIB]);
    assert!(asset.textures.is_empty());
    let model = Imported::from_asset(&asset).unwrap();
    let actual = render(&model.stage, 1);
    let plain = render(&direct(CASES[0], false, false, Vec3::Z), 1);
    assert!(coverage(&plain) > 1000);
    assert_eq!(diff(&actual, &plain), 0);
    let raw = glb(&model.stage, "prior-plain.glb");
    let reopened = Imported::glb(&raw).unwrap();
    assert_eq!(diff(&actual, &render(&reopened.stage, 1)), 0);
    capture("prior-plain", &actual);

    // A constant image isolates the derivative axes. For an authored OBJ UV
    // square the tangent is +X and upward map axis +Y after converting V.
    // Mirroring U reverses only X. Independently compute the unit directions
    // from the exact original linear bytes, not through texture sampling.
    let constant_plain = Case {
        pixels: CONSTANT,
        ..CASES[0]
    };
    let reflected = CASES[2];
    let direction =
        [CONSTANT[0], CONSTANT[1], CONSTANT[2]].map(|k| 2.0 * f64::from(k) / 255.0 - 1.0);
    let n = direction.iter().map(|v| v * v).sum::<f64>().sqrt();
    let direction = direction.map(|v| v / n);
    for (label, c, sign) in [
        ("identity", constant_plain, 1.),
        ("reflected", reflected, -1.),
    ] {
        let manual = render(&direct(c, true, true, Vec3::Z), 1);
        let baked = Vec3::new(
            (direction[0] * sign) as f32,
            direction[1] as f32,
            direction[2] as f32,
        );
        let independent = render(&direct(c, false, true, baked), 1);
        assert_eq!(manual.depth(), independent.depth());
        let p = center(&manual);
        let q = center(&independent);
        assert!(p.into_iter().zip(q).all(|(a, b)| a.abs_diff(b) <= 2));
        assert!(p[1] > 145);
        if sign > 0. {
            assert!(p[0] > 165);
        } else {
            assert!(p[0] < 90);
        }
        capture(&format!("prior-axis-{label}-mapped"), &manual);
        capture(&format!("prior-axis-{label}-baked"), &independent);
        println!(
            "R68_NORM_AXIS case={label} linear=true analytic_center=true depth_exact=true rgba={p:?}"
        );
    }
    println!(
        "R68_NORM_CPU_PRIOR coverage={} plain_exact=true glb_exact=true",
        coverage(&plain)
    );
}

#[test]
fn r68_desired_normal_cpu_and_glb_exchange() {
    let mut accepted = 0;
    for c in CASES {
        let (asset, calls) = parse(c, true, true);
        let m = &asset.materials[0];
        let old = calls == [LIB]
            && m.normal_texture.is_none()
            && asset.textures.is_empty()
            && m.uv.normal == UvTransform::default();
        let green = calls == [LIB, IMG]
            && m.normal_texture == Some(0)
            && asset.textures.len() == 1
            && m.uv.normal == authored_uv(c);
        assert!(old ^ green, "R68 facade normal slot unexpected");
        let mut live = Imported::from_asset(&asset).unwrap();
        let direct_mapped = direct(c, true, false, Vec3::Z);
        let independent = render(&direct_mapped, 1);
        let no_normal = render(&direct(c, false, false, Vec3::Z), 1);
        let actual = render(&live.stage, 1);
        let cov = coverage(&independent);
        let effect = diff(&independent, &no_normal);
        assert!(
            cov > 1000 && effect > 500,
            "R68 real normal-map effect required"
        );
        let desired_diff = diff(&actual, &independent);
        let plain_diff = diff(&actual, &no_normal);
        assert!(
            old && desired_diff == effect && plain_diff == 0
                || green && desired_diff == 0 && plain_diff == effect,
            "R68 unexpected CPU pixels"
        );
        assert_eq!(diff(&actual, &render(&live.stage, 4)), 0);
        if green {
            color_metadata(&live, c);
        } else {
            assert!(material(&live).normal_texture.is_none());
        }
        capture(&format!("{}-actual", c.name), &actual);
        capture(&format!("{}-reference", c.name), &independent);
        capture(&format!("{}-no-normal", c.name), &no_normal);

        let actual_glb = glb(&live.stage, &format!("{}-actual.glb", c.name));
        let ref_glb = glb(&direct_mapped, &format!("{}-reference.glb", c.name));
        let parsed =
            assets::load_gltf_with_sampler_filters(&actual_glb, Limits::default(), |_| None)
                .unwrap();
        let mat = &parsed.asset().materials[0];
        assert_eq!(mat.normal_scale, 1.);
        if green {
            assert_eq!(mat.uv.normal, authored_uv(c));
            assert_eq!(
                parsed
                    .asset()
                    .decode_texture(mat.normal_texture.unwrap())
                    .unwrap()
                    .pixels,
                c.pixels
            );
        } else {
            assert!(mat.normal_texture.is_none());
        }
        let reopened = Imported::from_parsed_gltf(&parsed).unwrap();
        let ref_reopened = Imported::glb(&ref_glb).unwrap();
        assert_eq!(diff(&actual, &render(&reopened.stage, 1)), 0);
        color_metadata(&ref_reopened, c);
        assert_eq!(diff(&independent, &render(&ref_reopened.stage, 1)), 0);
        // Expose the actual imported texture orientation independently of light.
        diagnostic(&mut live);
        let normal = render(&live.stage, 1);
        let mapped_normal = render(&direct(c, true, true, Vec3::Z), 1);
        let flat_normal = render(&direct(c, false, true, Vec3::Z), 1);
        let normal_effect = diff(&mapped_normal, &flat_normal);
        assert!(normal_effect > 500);
        assert_eq!(
            diff(&normal, if green { &mapped_normal } else { &flat_normal }),
            0
        );
        capture(&format!("{}-normal-actual", c.name), &normal);
        capture(&format!("{}-normal-reference", c.name), &mapped_normal);
        capture(&format!("{}-normal-flat", c.name), &flat_normal);
        accepted += usize::from(green);
        println!(
            "R68_NORM_CPU case={} old={old} selected={green} coverage={cov} effect={effect} desired_diff={desired_diff} plain_diff={plain_diff} normal_effect={normal_effect} workers_exact=true glb_exact=true",
            c.name
        );
    }
    assert_eq!(
        accepted, 3,
        "R68 explicit normal image must reach the native CPU and ordinary GLB"
    );
}

#[test]
fn r68_desired_stage_byte_cap_and_unresolved_error() {
    let (asset, calls) = parse(CASES[0], true, true);
    let old = calls == [LIB] && asset.textures.is_empty();
    let green = calls == [LIB, IMG] && asset.materials[0].normal_texture == Some(0);
    assert!(old ^ green);
    let exact = Imported::from_asset_with_texture_budget(&asset, 16).unwrap();
    if green {
        color_metadata(&exact, CASES[0]);
    }
    let short = Imported::from_asset_with_texture_budget(&asset, 15);
    let cap = (old && short.is_ok())
        || (green
            && matches!(
                &short,
                Err(ImportError::Asset(AssetError::Limit(
                    "decoded stage textures"
                )))
            ));
    assert!(cap);
    let (unresolved, calls) = parse(CASES[0], true, false);
    let missing = Imported::from_asset(&unresolved);
    assert!(
        old && calls == [LIB] && missing.is_ok()
            || green
                && calls == [LIB, IMG]
                && matches!(&missing, Err(ImportError::Asset(AssetError::MissingResource(name))) if name == IMG)
    );
    println!(
        "R68_NORM_STAGE_LIMIT old={old} selected={green} byte_boundary=true missing_boundary=true"
    );
    assert!(
        green,
        "R68 normal image must retain existing decoded-byte and missing-resource bounds"
    );
}
