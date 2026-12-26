//! R59 test-only: genuine custom shader pipeline history retention.
//! Actual source/state inventory, real native shader program handles and
//! matched complete independent parameter-shader readbacks. No timing or
//! physical GPU memory claim.
use super::{Options, RenderTier, Renderer};
use crate::cache::CustomPipelineState;
use std::path::PathBuf;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Fog, Frame, Material, ShaderHandle, ShadingModel, Stage, ToneMapMode,
};
use tria_scene::Node;
use wgpu::{Backend, DeviceType, TextureFormat};

const CHURN: usize = 80;
const INACTIVE: usize = 32;
const SMALL: [u32; 2] = [64, 64];
const GRID: [u32; 2] = [160, 100];
const PARAM: &str = r#"
struct CustomParams { params: array<vec4<f32>, 4>, };
@group(1) @binding(0) var<uniform> u_params: CustomParams;
@fragment fn fs_main() -> @location(0) vec4<f32> { return u_params.params[0]; }
"#;

fn color(i: usize) -> [f32; 4] {
    let n = i + 1;
    [
        ((n % 5) as f32) / 4.,
        (((n / 5) % 5) as f32) / 4.,
        (((n / 25) % 5) as f32) / 4.,
        1.,
    ]
}
fn literal(i: usize) -> String {
    let c = color(i);
    format!(
        "@fragment fn fs_main() -> @location(0) vec4<f32> {{ return vec4<f32>({:.2}, {:.2}, {:.2}, 1.00); }}",
        c[0], c[1], c[2]
    )
}
fn parameter_source(i: usize) -> CustomShaderSource {
    let mut params = [0.; 16];
    params[..4].copy_from_slice(&color(i));
    CustomShaderSource::new("independent reference", PARAM).with_uniform_params(params)
}
fn subject_source(i: usize) -> CustomShaderSource {
    CustomShaderSource::new("edited shader", literal(i))
}
fn ideal(i: usize) -> [u8; 4] {
    let c = color(i);
    c.map(|v| {
        let x = f64::from(v);
        let y = if x <= 0.0031308 {
            12.92 * x
        } else {
            1.055 * x.powf(1. / 2.4) - 0.055
        };
        (255. * y.clamp(0., 1.)).round() as u8
    })
}
fn check_probe(actual: [u8; 4], i: usize) {
    let want = ideal(i);
    assert_ne!(
        actual,
        [0, 0, 0, 255],
        "positive independent authored color {i}"
    );
    for c in 0..4 {
        assert!((i16::from(actual[c]) - i16::from(want[c])).abs() <= 1);
        if want[c] == 0 || want[c] == 255 {
            assert_eq!(actual[c], want[c]);
        }
    }
}
fn pixel(image: &[u8], size: [u32; 2], x: u32, y: u32) -> [u8; 4] {
    let start = ((y * size[0] + x) * 4) as usize;
    image[start..start + 4].try_into().unwrap()
}
fn renderer(force_tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1,
        sample_count: 1,
        ..Default::default()
    }))
    .unwrap();
    assert_eq!(r.adapter_info().backend, Backend::Vulkan);
    assert_eq!(r.adapter_info().device_type, DeviceType::Cpu);
    assert_eq!(r.sample_count(), 1);
    assert_eq!(r.hdr_format(), TextureFormat::Rgba16Float);
    assert_eq!(
        r.tier(),
        if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    r
}
fn variant(r: &Renderer, transparent: bool, double_sided: bool) -> CustomPipelineState {
    CustomPipelineState {
        transparent,
        double_sided,
        sample_count: r.sample_count(),
        format: r.hdr_format(),
    }
}
fn contains(r: &Renderer, i: usize, transparent: bool, double: bool) -> bool {
    r.cache
        .r59_test_has_pipeline(&literal(i), variant(r, transparent, double))
}
fn inventory(r: &Renderer) -> (usize, usize, usize) {
    let v = r.cache.r59_test_pipeline_inventory();
    assert_eq!(v.1, r.custom_pipeline_count());
    assert_eq!(
        v.2,
        v.0 * literal(0).len(),
        "exact actual resident source bytes"
    );
    v
}
fn snapshot(stage: &Stage) -> Frame {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 20.).unwrap();
    let mut f = stage.extract_with_camera(view, proj, eye, false).unwrap();
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.fog = Fog::None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.validate().unwrap();
    f
}
struct Tile {
    index: usize,
    probe: [u32; 2],
    x: f32,
    y: f32,
    transparent: bool,
    double: bool,
}
fn single(i: usize) -> [Tile; 1] {
    [Tile {
        index: i,
        probe: [32, 32],
        x: 0.,
        y: 0.,
        transparent: false,
        double: true,
    }]
}
fn grid() -> Vec<Tile> {
    (0..40)
        .map(|i| Tile {
            index: 40 + i,
            probe: [(i as u32 % 8) * 20 + 10, (i as u32 / 8) * 20 + 10],
            x: -1. + (i % 8) as f32 * 0.25 + 0.125,
            y: 1. - (i / 8) as f32 * 0.4 - 0.2,
            transparent: false,
            double: true,
        })
        .collect()
}
fn states() -> Vec<Tile> {
    (0..4)
        .map(|i| Tile {
            index: 79,
            probe: [i as u32 % 2 * 32 + 16, i as u32 / 2 * 32 + 16],
            x: if i % 2 == 0 { -0.5 } else { 0.5 },
            y: if i / 2 == 0 { 0.5 } else { -0.5 },
            transparent: i >= 2,
            double: i % 2 == 1,
        })
        .collect()
}
fn stage(tiles: &[Tile], dims: [f32; 2], reference: bool) -> (Stage, Vec<ShaderHandle>) {
    let mut stage = Stage::default();
    let mesh = stage
        .meshes
        .insert(MeshData::plane(dims[0], dims[1]).unwrap());
    let mut handles = Vec::new();
    for tile in tiles {
        let shader = if reference {
            parameter_source(tile.index)
        } else {
            subject_source(tile.index)
        };
        let shader = stage.register_shader(shader);
        let mut node = Node::new("custom program witness");
        node.transform_mut()
            .set_translation(Vec3::new(tile.x, tile.y, 0.));
        let node = stage.scene.add_root(node).unwrap();
        let material = stage.materials.insert(Material {
            shading_model: ShadingModel::CustomShader(shader),
            double_sided: tile.double,
            blend: tile.transparent,
            ..Default::default()
        });
        stage.attach(node, mesh, material).unwrap();
        handles.push(shader);
    }
    (stage, handles)
}
fn raw(name: &str, b: &[u8]) {
    if let Some(p) = std::env::var_os("TRIA_R59_CUSTOM_RAW") {
        let path = PathBuf::from(p);
        std::fs::create_dir_all(&path).unwrap();
        std::fs::write(path.join(name), b).unwrap();
    }
}
fn pair(
    r: &mut Renderer,
    reference: &mut Renderer,
    case: (usize, &str),
    frames: (&Frame, &Frame),
    size: [u32; 2],
    tiles: &[Tile],
    active: usize,
) -> Vec<u8> {
    let (mode, name) = case;
    let (f, rf) = frames;
    let a = r.render_to_rgba(f, size[0], size[1]).unwrap();
    let b = reference.render_to_rgba(rf, size[0], size[1]).unwrap();
    assert_eq!(
        (a.width, a.height, b.width, b.height),
        (size[0], size[1], size[0], size[1])
    );
    assert_eq!(a.rgba.len(), size[0] as usize * size[1] as usize * 4);
    assert!(a.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    for actual in [&a.stats, &b.stats] {
        assert_eq!(
            (
                actual.instances,
                actual.triangles,
                actual.color_draws,
                actual.shadow_draws
            ),
            (
                tiles.len() as u32,
                2 * tiles.len() as u64,
                tiles.len() as u32,
                0
            )
        );
    }
    assert_eq!(
        a.rgba, b.rgba,
        "full independent parameter program reference {name}"
    );
    assert_eq!(pixel(&a.rgba, size, 1, 1), [0, 0, 0, 255]);
    for t in tiles {
        check_probe(pixel(&a.rgba, size, t.probe[0], t.probe[1]), t.index);
    }
    r.check_errors().unwrap();
    reference.check_errors().unwrap();
    let (sources, variants, source_bytes) = inventory(r);
    let reference_variants = if matches!(name, "states4" | "after-invalid" | "after-clear") {
        4
    } else {
        1
    };
    assert_eq!(reference.custom_pipeline_count(), reference_variants);
    assert!(variants >= active);
    for t in tiles {
        assert!(contains(r, t.index, t.transparent, t.double));
    }
    raw(&format!("mode{mode}-{name}-subject.rgba"), &a.rgba);
    raw(&format!("mode{mode}-{name}-reference.rgba"), &b.rgba);
    println!(
        "R59_SHADER_ROW mode={mode} case={name} width={} height={} draws={} triangles={} active={active} sources={sources} variants={variants} source_bytes={source_bytes} reference_variants={reference_variants} probes={} fence=true full_exact=true",
        size[0],
        size[1],
        tiles.len(),
        2 * tiles.len(),
        tiles.len()
    );
    a.rgba
}

#[test]
fn r59_literal_colors_are_unique_and_nonzero() {
    let mut texts = std::collections::HashSet::new();
    let mut probes = std::collections::HashSet::new();
    let len = literal(0).len();
    for i in 0..CHURN {
        assert!(texts.insert(literal(i)));
        assert!(probes.insert(ideal(i)));
        assert_ne!(ideal(i), [0, 0, 0, 255]);
        assert_eq!(literal(i).len(), len);
    }
}

#[test]
#[ignore = "requires genuine native software Vulkan shader pipeline cache"]
fn r59_actual_custom_pipeline_inactive_history_is_bounded() {
    r59_literal_colors_are_unique_and_nonzero();
    let mut red_modes = 0;
    let mut row_count = 0;
    for (mode, force) in [false, true].into_iter().enumerate() {
        let mut r = renderer(force);
        let mut reference = renderer(force);
        assert_eq!(r.adapter_info().name, reference.adapter_info().name);
        assert_eq!(
            r.adapter_info().driver_info,
            reference.adapter_info().driver_info
        );
        assert_eq!(r.adapter_info().vendor, reference.adapter_info().vendor);
        assert_eq!(r.adapter_info().device, reference.adapter_info().device);
        println!(
            "R59_SHADER_ADAPTER mode={mode} tier={:?} samples=1 {:?}",
            r.tier(),
            r.adapter_info()
        );
        let (mut s, handles) = stage(&single(0), [0.85, 0.85], false);
        let (mut rs, rh) = stage(&single(0), [0.85, 0.85], true);
        let h = handles[0];
        let first_frame = snapshot(&s);
        let initial_hash = first_frame.custom_shaders[&h].hash;
        let mut first_image = None;
        let mut old = true;
        let mut bounded = true;
        for i in 0..CHURN {
            let mut next = s.custom_shaders.get(h).unwrap().as_ref().clone();
            next.wgsl = literal(i);
            assert_eq!(next.hash, initial_hash);
            next.validate().unwrap();
            s.custom_shaders.replace(h, next).unwrap();
            rs.custom_shaders
                .replace(rh[0], parameter_source(i))
                .unwrap();
            let f = snapshot(&s);
            let rf = snapshot(&rs);
            let a = pair(
                &mut r,
                &mut reference,
                (mode, &format!("churn-{i:02}")),
                (&f, &rf),
                SMALL,
                &single(i),
                1,
            );
            row_count += 1;
            if i == 0 {
                first_image = Some(a);
            }
            let (n, c, _) = inventory(&r);
            old &= n == i + 1 && c == i + 1;
            bounded &= n == (i + 1).min(INACTIVE + 1) && c == n;
        }
        assert_ne!(
            old, bounded,
            "exact old growth or bounded candidate, never a mixed witness"
        );
        red_modes += usize::from(old);
        let first_image = first_image.unwrap();
        assert_eq!(first_frame.custom_shaders[&h].wgsl, literal(0));
        // One actual handle retained across params/labels; no fake compile counter.
        let st = variant(&r, false, true);
        let program = literal(79);
        let before = r.cache.custom_pipeline(&program, st).clone();
        let mut meta = s.custom_shaders.get(h).unwrap().as_ref().clone();
        meta.label = "metadata only".into();
        meta.hash ^= 1;
        meta.uniform_params = [0.5; 16];
        s.custom_shaders.replace(h, meta).unwrap();
        let inv = inventory(&r);
        pair(
            &mut r,
            &mut reference,
            (mode, "warm-meta"),
            (&snapshot(&s), &snapshot(&rs)),
            SMALL,
            &single(79),
            1,
        );
        row_count += 1;
        assert_eq!(r.cache.custom_pipeline(&program, st), &before);
        assert_eq!(inventory(&r), inv);
        drop(before);
        let recent = literal(78);
        let handle = r.cache.custom_pipeline(&recent, st).clone();
        s.custom_shaders.replace(h, subject_source(78)).unwrap();
        rs.custom_shaders
            .replace(rh[0], parameter_source(78))
            .unwrap();
        pair(
            &mut r,
            &mut reference,
            (mode, "warm-recent"),
            (&snapshot(&s), &snapshot(&rs)),
            SMALL,
            &single(78),
            1,
        );
        row_count += 1;
        assert_eq!(r.cache.custom_pipeline(&recent, st), &handle);
        assert_eq!(inventory(&r), inv);
        drop(handle);
        let initial_present = contains(&r, 0, false, true);
        assert_eq!(initial_present, old);
        rs.custom_shaders
            .replace(rh[0], parameter_source(0))
            .unwrap();
        let a = pair(
            &mut r,
            &mut reference,
            (mode, "initial-reopen"),
            (&first_frame, &snapshot(&rs)),
            SMALL,
            &single(0),
            1,
        );
        row_count += 1;
        assert_eq!(a, first_image);
        assert!(contains(&r, 0, false, true));
        assert_eq!(inventory(&r).1, if old { CHURN } else { INACTIVE + 1 });
        println!(
            "R59_SHADER_WARM mode={mode} metadata_same_handle=true recent_same_handle=true initial_before={initial_present} initial_full_exact=true"
        );
        let tile = grid();
        let (many, _) = stage(&tile, [0.19, 0.30], false);
        let (rmany, _) = stage(&tile, [0.19, 0.30], true);
        pair(
            &mut r,
            &mut reference,
            (mode, "grid40"),
            (&snapshot(&many), &snapshot(&rmany)),
            GRID,
            &tile,
            40,
        );
        row_count += 1;
        let n = inventory(&r).1;
        if old {
            assert_eq!(n, CHURN);
        } else {
            assert!((40..=40 + INACTIVE).contains(&n));
        }
        let empty = Stage::default();
        pair(
            &mut r,
            &mut reference,
            (mode, "empty"),
            (&snapshot(&empty), &snapshot(&empty)),
            SMALL,
            &[],
            0,
        );
        row_count += 1;
        let n = inventory(&r).1;
        if old {
            assert_eq!(n, CHURN);
        } else {
            assert!(n <= INACTIVE);
        }
        let initial_after_empty = contains(&r, 0, false, true);
        assert_eq!(initial_after_empty, old);
        let a = pair(
            &mut r,
            &mut reference,
            (mode, "after-empty-reopen"),
            (&first_frame, &snapshot(&rs)),
            SMALL,
            &single(0),
            1,
        );
        row_count += 1;
        assert_eq!(a, first_image);
        println!(
            "R59_SHADER_ACTIVE mode={mode} grid=40 active_all_present=true empty_initial_before_reopen={initial_after_empty} reopen_full_exact=true"
        );
        let tile = states();
        let (stg, _) = stage(&tile, [0.6, 0.6], false);
        let (rstg, _) = stage(&tile, [0.6, 0.6], true);
        let frame = snapshot(&stg);
        let ref_frame = snapshot(&rstg);
        let a = pair(
            &mut r,
            &mut reference,
            (mode, "states4"),
            (&frame, &ref_frame),
            SMALL,
            &tile,
            4,
        );
        row_count += 1;
        let prog = literal(79);
        let keys = [
            variant(&r, false, false),
            variant(&r, false, true),
            variant(&r, true, false),
            variant(&r, true, true),
        ];
        let pipelines = keys.map(|k| r.cache.custom_pipeline(&prog, k).clone());
        for (i, p) in pipelines.iter().enumerate() {
            assert!(pipelines[..i].iter().all(|q| q != p));
        }
        let inv = inventory(&r);
        if old {
            assert_eq!(inv.1, CHURN + 3);
        } else {
            assert!((4..=4 + INACTIVE).contains(&inv.1));
        }
        // Real portable preflight failures; not fake device-loss or invalid shader code.
        assert!(r.render_to_rgba(&frame, 0, SMALL[1]).is_err());
        assert_eq!(inventory(&r), inv);
        let mut invalid = frame.clone();
        let key = *invalid.custom_shaders.keys().next().unwrap();
        let mut source = invalid.custom_shaders[&key].as_ref().clone();
        source.uniform_params[0] = f32::NAN;
        invalid
            .custom_shaders
            .insert(key, std::sync::Arc::new(source));
        assert!(invalid.validate().is_err());
        assert!(r.render_to_rgba(&invalid, SMALL[0], SMALL[1]).is_err());
        assert_eq!(inventory(&r), inv);
        let b = pair(
            &mut r,
            &mut reference,
            (mode, "after-invalid"),
            (&frame, &ref_frame),
            SMALL,
            &tile,
            4,
        );
        row_count += 1;
        assert_eq!(a, b);
        for (k, p) in keys.into_iter().zip(pipelines.iter()) {
            assert_eq!(r.cache.custom_pipeline(&prog, k), p);
        }
        drop(pipelines);
        println!(
            "R59_SHADER_VARIANTS mode={mode} four_distinct_handles=true invalid_extent_preserved=true invalid_params_preserved=true after_invalid_full_exact=true"
        );
        r.clear_cache();
        assert_eq!(inventory(&r), (0, 0, 0));
        let a = pair(
            &mut r,
            &mut reference,
            (mode, "after-clear"),
            (&first_frame, &snapshot(&rs)),
            SMALL,
            &single(0),
            1,
        );
        row_count += 1;
        assert_eq!(a, first_image);
        assert_eq!(inventory(&r).1, 1);
        println!(
            "R59_SHADER_CASE mode={mode} classification={} churn={CHURN} inactive_limit={INACTIVE} controls_complete=true",
            if old {
                "confirmed_guarded_red"
            } else {
                "no_gap_observed"
            }
        );
    }
    assert_eq!(row_count, 178);
    println!(
        "R59_SHADER_DONE pairs={row_count} raw_files={} red_modes={red_modes} full_actual=true",
        2 * row_count
    );
    assert_eq!(
        red_modes, 0,
        "R59 custom shader inactive pipeline history must remain bounded"
    );
}

const R60_GOOD: usize = INACTIVE + 1;
const R60_BAD: usize = 40;

fn r60_missing_entry(i: usize) -> String {
    // Same 94-byte valid fragment program, but an independently unique
    // fragment entry name of the same length as the required fs_main.
    literal(0).replace("fs_main", &format!("bad_{i:03}"))
}

fn r60_raw(name: &str, bytes: &[u8]) {
    if let Some(path) = std::env::var_os("TRIA_R60_CUSTOM_RAW") {
        let path = PathBuf::from(path);
        std::fs::create_dir_all(&path).unwrap();
        std::fs::write(path.join(name), bytes).unwrap();
    }
}

fn r60_render_pair(
    r: &mut Renderer,
    reference: &mut Renderer,
    frames: (&Frame, &Frame),
    case: (usize, &str, usize),
) -> Vec<u8> {
    let (mode, phase, i) = case;
    let a = r.render_to_rgba(frames.0, SMALL[0], SMALL[1]).unwrap();
    let b = reference
        .render_to_rgba(frames.1, SMALL[0], SMALL[1])
        .unwrap();
    for img in [&a, &b] {
        assert_eq!([img.width, img.height], SMALL);
        assert_eq!(img.rgba.len(), (SMALL[0] * SMALL[1] * 4) as usize);
        assert!(img.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
        assert_eq!(
            (
                img.stats.instances,
                img.stats.triangles,
                img.stats.color_draws,
                img.stats.shadow_draws
            ),
            (1, 2, 1, 0)
        );
    }
    assert_eq!(a.rgba, b.rgba);
    assert_eq!(pixel(&a.rgba, SMALL, 1, 1), [0, 0, 0, 255]);
    check_probe(pixel(&a.rgba, SMALL, 32, 32), i);
    r.check_errors().unwrap();
    reference.check_errors().unwrap();
    r.check_device_loss().unwrap();
    reference.check_device_loss().unwrap();
    assert_eq!(reference.custom_pipeline_count(), 1);
    r60_raw(&format!("mode{mode}-{phase}-{i:02}-subject.rgba"), &a.rgba);
    r60_raw(
        &format!("mode{mode}-{phase}-{i:02}-reference.rgba"),
        &b.rgba,
    );
    let (sources, variants, source_bytes) = inventory(r);
    println!(
        "R60_CUSTOM_VALID mode={mode} phase={phase} index={i} sources={sources} variants={variants} source_bytes={source_bytes} rgba_exact=true positive=true fence=true"
    );
    a.rgba
}

fn r60_prior_handles(r: &Renderer, handles: &[wgpu::RenderPipeline]) {
    assert_eq!(handles.len(), R60_GOOD);
    let state = variant(r, false, true);
    for (i, expected) in handles.iter().enumerate() {
        assert!(contains(r, i, false, true));
        assert_eq!(r.cache.custom_pipeline(&literal(i), state), expected);
    }
}

fn r60_portable_rejections(r: &mut Renderer, frame: &Frame, handles: &[wgpu::RenderPipeline]) {
    use super::GpuError;
    let before = inventory(r);
    assert!(matches!(
        r.render_to_rgba(frame, 0, SMALL[1]),
        Err(GpuError::Size { .. })
    ));
    assert_eq!(inventory(r), before);
    r60_prior_handles(r, handles);
    let mut invalid = frame.clone();
    let key = *invalid.custom_shaders.keys().next().unwrap();
    let mut source = invalid.custom_shaders[&key].as_ref().clone();
    source.uniform_params[0] = f32::NAN;
    invalid
        .custom_shaders
        .insert(key, std::sync::Arc::new(source));
    assert!(invalid.validate().is_err());
    assert!(matches!(
        r.render_to_rgba(&invalid, SMALL[0], SMALL[1]),
        Err(GpuError::Frame(_))
    ));
    assert_eq!(inventory(r), before);
    r60_prior_handles(r, handles);
    r.check_errors().unwrap();
    r.check_device_loss().unwrap();
}

// The actual failed render API must not become a cumulative pipeline-cache
// history sink. No fabricated fault callback or private cache mutation is used.
#[test]
#[ignore = "requires genuine native software Vulkan rejected pipeline validation"]
fn r60_actual_failed_custom_programs_do_not_accumulate() {
    use super::GpuError;
    let mut bad_texts = std::collections::HashSet::new();
    for i in 0..R60_BAD {
        let text = r60_missing_entry(i);
        assert_eq!(text.len(), literal(0).len());
        assert!(bad_texts.insert(text.clone()));
        let module = naga::front::wgsl::parse_str(&text).unwrap();
        naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::empty(),
        )
        .validate(&module)
        .unwrap();
        assert_eq!(module.entry_points.len(), 1);
        assert_eq!(module.entry_points[0].name, format!("bad_{i:03}"));
        assert_eq!(module.entry_points[0].stage, naga::ShaderStage::Fragment);
    }

    let mut red_modes = 0;
    for (mode, force) in [false, true].into_iter().enumerate() {
        let mut r = renderer(force);
        let mut reference = renderer(force);
        assert_eq!(r.adapter_info().name, reference.adapter_info().name);
        assert_eq!(
            r.adapter_info().driver_info,
            reference.adapter_info().driver_info
        );
        assert_eq!(r.adapter_info().vendor, reference.adapter_info().vendor);
        assert_eq!(r.adapter_info().device, reference.adapter_info().device);
        println!(
            "R60_CUSTOM_ADAPTER mode={mode} tier={:?} samples=1 {:?}",
            r.tier(),
            r.adapter_info()
        );
        let (mut live, sh) = stage(&single(0), [0.85, 0.85], false);
        let (mut ref_stage, ref_sh) = stage(&single(0), [0.85, 0.85], true);
        let mut frames = Vec::new();
        let mut refs = Vec::new();
        let mut seed_images = Vec::new();
        for i in 0..R60_GOOD {
            live.custom_shaders
                .replace(sh[0], subject_source(i))
                .unwrap();
            ref_stage
                .custom_shaders
                .replace(ref_sh[0], parameter_source(i))
                .unwrap();
            frames.push(snapshot(&live));
            refs.push(snapshot(&ref_stage));
            seed_images.push(r60_render_pair(
                &mut r,
                &mut reference,
                (&frames[i], &refs[i]),
                (mode, "seed", i),
            ));
            assert_eq!(
                inventory(&r),
                (i + 1, i + 1, (i + 1) * literal(0).len())
            );
        }
        let state = variant(&r, false, true);
        let handles: Vec<_> = (0..R60_GOOD)
            .map(|i| r.cache.custom_pipeline(&literal(i), state).clone())
            .collect();
        r60_portable_rejections(&mut r, &frames[0], &handles);
        println!(
            "R60_CUSTOM_PREFLIGHT mode={mode} phase=before prior={R60_GOOD} extent=true invalid_params=true cache_exact=true handles_exact=true"
        );

        let mut old = true;
        let mut bounded = true;
        // The subject performs NO successful render in this entire sequence.
        // Every missing program must reach real pipeline creation and fail
        // from its own label/fragment-entry validation, not a stale fault.
        for i in 0..R60_BAD {
            r.check_errors().unwrap();
            r.check_device_loss().unwrap();
            let text = r60_missing_entry(i);
            let label = format!("R60 absent-fragment-{i:02}");
            let source = CustomShaderSource::new(label.as_str(), text.clone());
            source.validate().unwrap();
            live.custom_shaders.replace(sh[0], source).unwrap();
            let bad_frame = snapshot(&live);
            bad_frame.validate().unwrap();
            assert_eq!(bad_frame.custom_shaders[&sh[0]].wgsl, text);
            let message = match r.render_to_rgba(&bad_frame, SMALL[0], SMALL[1]) {
                Err(GpuError::Backend(message)) => message,
                Err(other) => panic!("inconclusive unexpected error: {other:?}"),
                Ok(_) => panic!("missing fragment entry unexpectedly rendered"),
            };
            let expected = format!(
                "Validation Error\n\nCaused by:\n  In Device::create_render_pipeline, label = '{label}'\n    Error matching ShaderStages(FRAGMENT) shader requirements against the pipeline\n      Unable to find entry point 'fs_main'"
            );
            assert_eq!(
                message.trim_end(),
                expected,
                "exact current backend rejection"
            );
            let _ = r.device().poll(wgpu::Maintain::Wait);
            r.check_errors().unwrap();
            r.check_device_loss().unwrap();
            r60_prior_handles(&r, &handles);
            let resident: Vec<_> = (0..=i)
                .filter(|j| {
                    r.cache
                        .r59_test_has_pipeline(&r60_missing_entry(*j), state)
                })
                .collect();
            let (sources, variants, source_bytes) = inventory(&r);
            assert_eq!(sources, R60_GOOD + resident.len());
            assert_eq!(variants, sources);
            old &= resident.len() == i + 1;
            bounded &= resident.iter().all(|j| *j == i);
            r60_raw(&format!("mode{mode}-reject-{i:02}.txt"), message.as_bytes());
            println!(
                "R60_CUSTOM_REJECT mode={mode} index={i} sources={sources} variants={variants} source_bytes={source_bytes} prior={R60_GOOD} pending={} current_present={} backend_exact=true portable_valid=true healthy=true handles_exact=true",
                resident.len(),
                resident.last() == Some(&i)
            );
        }

        r60_portable_rejections(&mut r, &frames[0], &handles);
        println!(
            "R60_CUSTOM_PREFLIGHT mode={mode} phase=after prior={R60_GOOD} extent=true invalid_params=true cache_exact=true handles_exact=true"
        );
        assert_ne!(old, bounded, "inconclusive mixed failure retention policy");
        red_modes += usize::from(old);

        // Reopen every original trustworthy program, with exact real handles
        // and complete same-backend outputs. Failed cache rows must disappear
        // on the first new trustworthy submission, not poison the old program.
        for i in 0..R60_GOOD {
            let image = r60_render_pair(
                &mut r,
                &mut reference,
                (&frames[i], &refs[i]),
                (mode, "recover", i),
            );
            assert_eq!(image, seed_images[i]);
            assert_eq!(
                inventory(&r),
                (R60_GOOD, R60_GOOD, R60_GOOD * literal(0).len())
            );
            r60_prior_handles(&r, &handles);
            assert!(
                (0..R60_BAD).all(|j| !r
                    .cache
                    .r59_test_has_pipeline(&r60_missing_entry(j), state))
            );
        }
        println!(
            "R60_CUSTOM_CASE mode={mode} classification={} rejected={R60_BAD} prior={R60_GOOD} recovery_full_exact=true all_old_handles_exact=true",
            if old { "confirmed_guarded_red" } else { "no_gap_observed" }
        );
    }
    println!(
        "R60_CUSTOM_DONE valid_pairs=132 rgba=264 diagnostics=80 red_modes={red_modes} complete=true"
    );
    assert_eq!(
        red_modes, 0,
        "R60 custom shader rejected pipeline history must not accumulate"
    );
}
