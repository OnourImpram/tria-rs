//! Native explicit orthographic GLB authoring. Self-authored camera/triangle
//! fixtures; target views remain snapshots, not original camera hierarchy.
#![cfg(feature = "assets")]

use tria::{
    Imported, ImportedCamera,
    assets::{self, GltfCameraProjection, Limits, ParsedGltf},
    export::GlbExport,
    prelude::*,
};

const HALF: f32 = std::f32::consts::FRAC_1_SQRT_2;
const CASES: [(f32, f32, f32); 4] = [
    (2., 1.25, 0.125),
    (2., 1.25, 0.),
    (-2., 1.25, 0.125),
    (2., -1.25, 0.125),
];
const SIZE: [u32; 2] = [113, 79];

fn fixture(xmag: f32, ymag: f32, near: f32) -> Vec<u8> {
    let bin = [-0.65_f32, -0.4, 0., 0.75, -0.5, 0., -0.1, 0.7, 0.]
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    let mut json = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_unlit"],
"buffers":[{{"byteLength":36}}],"bufferViews":[{{"buffer":0,"byteLength":36,"target":34962}}],"accessors":[{{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.65,-0.5,0],"max":[0.75,0.7,0]}}],
"materials":[{{"pbrMetallicRoughness":{{"baseColorFactor":[0.9,0.125,0.3,1]}},"doubleSided":true,"extensions":{{"KHR_materials_unlit":{{}}}}}}],
"meshes":[{{"primitives":[{{"attributes":{{"POSITION":0}},"material":0}}]}}],
"cameras":[{{"name":"Rolled source view","type":"orthographic","orthographic":{{"xmag":{xmag:?},"ymag":{ymag:?},"znear":{near:?},"zfar":20}}}}],
"nodes":[{{"name":"Triangle","mesh":0}},{{"name":"Camera source pose","camera":0,"translation":[0,0,4],"rotation":[0,0,{HALF:?},{HALF:?}]}}],
"scenes":[{{"nodes":[0,1]}}],"scene":0}}"#
    )
    .into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let total = 28 + json.len() + bin.len();
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend((total as u32).to_le_bytes());
    glb.extend((json.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend((bin.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    assert_eq!(glb.len(), total);
    glb
}
fn parse(bytes: &[u8]) -> ParsedGltf {
    assets::load_gltf_with_sampler_filters(bytes, Limits::default(), |_| {
        panic!("self-contained fixture")
    })
    .unwrap()
}
fn imported_one_camera(parsed: &ParsedGltf, model: &Imported) -> ImportedCamera {
    assert_eq!(parsed.cameras().len(), 1);
    assert_eq!(parsed.camera_bindings().len(), 1);
    let binding = parsed.camera_bindings()[0];
    assert_eq!(binding.camera_index, 0);
    ImportedCamera::from_gltf(
        &parsed.cameras()[0],
        &model.stage.scene,
        model.nodes[binding.source_node].unwrap(),
        SIZE[0] as f32 / SIZE[1] as f32,
    )
    .unwrap()
}
fn camera(parsed: &ParsedGltf, model: &Imported) -> OrthographicCamera {
    let ImportedCamera::Orthographic(camera) = imported_one_camera(parsed, model) else {
        panic!("expected orthographic camera")
    };
    camera
}
fn vector_near(a: Vec3, b: Vec3) {
    assert!((a - b).length() < 2e-5, "{a:?} != {b:?}");
}
fn matrix_near(a: Mat4, b: Mat4) {
    for (x, y) in a.elements.into_iter().zip(b.elements) {
        assert!((x - y).abs() < 2e-5, "{x} != {y}");
    }
}
fn check_camera(c: OrthographicCamera, xmag: f32, ymag: f32, near: f32) {
    assert_eq!(c.bounds(), [-xmag, xmag, -ymag, ymag]);
    assert_eq!(c.clip_distances(), [near, 20.]);
    vector_near(c.eye(), Vec3::Z * 4.);
    vector_near(c.target() - c.eye(), -Vec3::Z);
    vector_near(c.up(), -Vec3::X);
    let p = c.projection_matrix().unwrap();
    vector_near(
        p.transform_point(Vec3::new(xmag, ymag, -20.)).unwrap(),
        Vec3::ONE,
    );
    vector_near(
        p.transform_point(Vec3::new(-xmag, -ymag, -near)).unwrap(),
        Vec3::new(-1., -1., 0.),
    );
    let ray = c.ray_from_ndc(0.25, -0.5).unwrap();
    vector_near(ray.origin(), Vec3::new(0.5 * ymag, 0.25 * xmag, 4. - near));
    vector_near(ray.direction(), -Vec3::Z);
}
fn capture(model: &Imported, c: OrthographicCamera) -> SoftwareFramebuffer {
    let mut frame = model
        .stage
        .extract_with_camera(
            c.view_matrix().unwrap(),
            c.projection_matrix().unwrap(),
            c.eye(),
            true,
        )
        .unwrap();
    frame.clear = [0.; 4];
    frame.post_process.tone_map = ToneMapMode::Linear;
    assert_eq!(frame.draws.len(), 1);
    let hit = frame.pick(c.ray_from_ndc(0., 0.).unwrap()).unwrap();
    assert_eq!(model.stage.scene.node(hit.node).unwrap().name(), "Triangle");
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&frame, 1).unwrap();
    assert!(fb.depth().iter().filter(|&&z| z < 1.).count() > 100);
    fb
}

#[test]
fn r53_prior_authored_orthographic_activates_but_stage_only_export_omits_camera() {
    for (i, (xmag, ymag, near)) in CASES.into_iter().enumerate() {
        let source = fixture(xmag, ymag, near);
        let p = parse(&source);
        let m = Imported::from_parsed_gltf(&p).unwrap();
        let c = camera(&p, &m);
        check_camera(c, xmag, ymag, near);
        let before = capture(&m, c);
        let legacy = GlbExport::new(&m.stage).to_bytes().unwrap();
        let legacy_p = parse(&legacy);
        // Documented old stage-only behavior; the stage has no camera
        // ownership. The new API must remain opt-in, not guess a camera.
        assert!(legacy_p.cameras().is_empty());
        assert!(legacy_p.camera_bindings().is_empty());
        let legacy_m = Imported::from_parsed_gltf(&legacy_p).unwrap();
        let after = capture(&legacy_m, c);
        assert_eq!(before.pixels(), after.pixels());
        assert_eq!(before.depth(), after.depth());
        if i == 0
            && let Some(dir) = std::env::var_os("TRIA_R53_WITNESS_DIR")
        {
            let dir = std::path::PathBuf::from(dir);
            std::fs::write(dir.join("authored-ortho.glb"), source).unwrap();
            std::fs::write(dir.join("legacy-omits-ortho.glb"), legacy).unwrap();
        }
        println!(
            "R53_ORTHO/source case={i} active=true stage_only_camera_count=0 render_diff=0 covered={}",
            before.depth().iter().filter(|&&z| z < 1.).count()
        );
    }
}
#[test]
fn r53_prior_explicit_perspective_export_keeps_existing_type_and_pose() {
    let p = parse(&fixture(2., 1.25, 0.125));
    let model = Imported::from_parsed_gltf(&p).unwrap();
    let camera =
        PerspectiveCamera::new(Vec3::Z * 4., Vec3::ZERO, -Vec3::X, 0.8, 1.2, 0.1, 17.).unwrap();
    let bytes = GlbExport::new(&model.stage)
        .camera(camera)
        .to_bytes()
        .unwrap();
    let p = parse(&bytes);
    assert_eq!(
        p.cameras()[0].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: Some(1.2),
            yfov: 0.8,
            znear: 0.1,
            zfar: Some(17.),
        }
    );
    let m = Imported::from_parsed_gltf(&p).unwrap();
    let ImportedCamera::Perspective(back) = imported_one_camera(&p, &m) else {
        panic!("perspective export changed type")
    };
    matrix_near(
        back.projection_matrix().unwrap(),
        camera.projection_matrix().unwrap(),
    );
    matrix_near(back.view_matrix().unwrap(), camera.view_matrix().unwrap());
    if let Some(dir) = std::env::var_os("TRIA_R53_WITNESS_DIR") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::write(dir.join("perspective-current.glb"), bytes).unwrap();
    }
    println!("R53_ORTHO/perspective legacy_explicit=true camera_count=1 pose=true");
}

#[test]
fn r53_desired_explicit_orthographic_export_roundtrips_pose_bounds_rays_and_pixels() {
    for (i, (xmag, ymag, near)) in CASES.into_iter().enumerate() {
        let source = fixture(xmag, ymag, near);
        let p = parse(&source);
        let m = Imported::from_parsed_gltf(&p).unwrap();
        let c = camera(&p, &m);
        check_camera(c, xmag, ymag, near);
        let before = capture(&m, c);
        let bytes = GlbExport::new(&m.stage)
            .orthographic_camera(c)
            .to_bytes()
            .unwrap();
        let parsed = parse(&bytes);
        assert_eq!(parsed.cameras().len(), 1);
        assert_eq!(
            parsed.cameras()[0].projection,
            GltfCameraProjection::Orthographic {
                xmag,
                ymag,
                znear: near,
                zfar: 20.,
            }
        );
        let back = Imported::from_parsed_gltf(&parsed).unwrap();
        let back_camera = camera(&parsed, &back);
        check_camera(back_camera, xmag, ymag, near);
        matrix_near(c.view_matrix().unwrap(), back_camera.view_matrix().unwrap());
        assert_eq!(
            c.projection_matrix().unwrap(),
            back_camera.projection_matrix().unwrap()
        );
        let after = capture(&back, back_camera);
        assert_eq!(before.pixels(), after.pixels());
        assert_eq!(before.depth(), after.depth());
        if i == 0
            && let Some(dir) = std::env::var_os("TRIA_R53_WITNESS_DIR")
        {
            let dir = std::path::PathBuf::from(dir);
            std::fs::write(dir.join("exported-ortho.glb"), bytes).unwrap();
        }
        println!(
            "R53_ORTHO/desired case={i} camera_count=1 pose=true projection_exact=true pick=true pixels_diff=0 depth_diff=0"
        );
    }
}

#[test]
fn r53_desired_off_center_bounds_fail_and_explicit_camera_selection_stays_single() {
    let p = parse(&fixture(2., 1.25, 0.125));
    let m = Imported::from_parsed_gltf(&p).unwrap();
    let symmetric = camera(&p, &m);
    let native = |left, right, bottom, top| {
        OrthographicCamera::new(
            Vec3::Z * 4.,
            Vec3::ZERO,
            Vec3::Y,
            left,
            right,
            bottom,
            top,
            0.,
            20.,
        )
        .unwrap()
    };
    for c in [native(-2., 1.75, -1., 1.), native(-2., 2., -1.25, 1.)] {
        assert!(
            c.projection_matrix().is_ok(),
            "valid native asymmetric camera"
        );
        assert!(matches!(
            GlbExport::new(&m.stage).orthographic_camera(c).to_bytes(),
            Err(tria::export::ExportError::Invalid { node, field: "bounds", .. }) if node == "camera"
        ));
    }
    let perspective =
        PerspectiveCamera::new(Vec3::Z * 4., Vec3::ZERO, Vec3::Y, 0.8, 1.2, 0.1, 17.).unwrap();
    let ortho_last = GlbExport::new(&m.stage)
        .camera(perspective)
        .orthographic_camera(symmetric)
        .to_bytes()
        .unwrap();
    let pers_last = GlbExport::new(&m.stage)
        .orthographic_camera(symmetric)
        .camera(perspective)
        .to_bytes()
        .unwrap();
    let ortho = parse(&ortho_last);
    let pers = parse(&pers_last);
    assert_eq!(ortho.cameras().len(), 1);
    assert_eq!(pers.cameras().len(), 1);
    assert!(matches!(
        ortho.cameras()[0].projection,
        GltfCameraProjection::Orthographic { .. }
    ));
    assert!(matches!(
        pers.cameras()[0].projection,
        GltfCameraProjection::Perspective { .. }
    ));
    assert_eq!(ortho.camera_bindings().len(), 1);
    assert_eq!(pers.camera_bindings().len(), 1);
    println!(
        "R53_ORTHO/limits asymmetric_rejected=2 last_explicit_selection=true single_binding=true"
    );
}
