//! Native authored-camera activation, using independent live transforms and images.
#![cfg(feature = "assets")]

use tria::{
    Imported, ImportedCamera,
    assets::{self, AssetError, GltfCamera, GltfCameraProjection, Limits, ParsedGltf},
    export::GlbExport,
    prelude::*,
};

fn parse(bytes: &[u8]) -> ParsedGltf {
    assets::load_gltf_with_sampler_filters(bytes, Limits::default(), |uri| {
        panic!("unexpected external resource {uri}")
    })
    .unwrap()
}

const POSES: &[u8] = br#"{
    "asset":{"version":"2.0"},
    "cameras":[
        {"type":"perspective","perspective":{"aspectRatio":1.5,"yfov":1,"znear":0.125,"zfar":64}},
        {"type":"orthographic","orthographic":{"xmag":2,"ymag":1,"znear":0,"zfar":20}},
        {"type":"perspective","perspective":{"yfov":0.8,"znear":0.05}},
        {"type":"perspective","perspective":{"yfov":1,"znear":0.25,"zfar":50}},
        {"type":"orthographic","orthographic":{"xmag":-2,"ymag":1,"znear":0,"zfar":10}},
        {"type":"perspective","perspective":{"yfov":4,"znear":1,"zfar":20}}
    ],
    "nodes":[
        {"name":"Parent","translation":[3,4,5],"rotation":[0,0.70710678,0,0.70710678],"scale":[2,3,4],"children":[1]},
        {"camera":0,"translation":[0,0,1],"scale":[0.5,1,0.5]},
        {"camera":1,"translation":[0,0,5],"rotation":[0,0,0.70710678,0.70710678]},
        {"camera":2},{"camera":3},{"camera":4},{"camera":5}
    ],
    "scenes":[{"nodes":[0,2,3,4,5,6]}]
}"#;

fn approx(a: f32, b: f32) {
    assert!((a - b).abs() < 2e-5, "{a} != {b}");
}
fn position(a: Vec3, b: Vec3) {
    for (a, b) in a.to_array().into_iter().zip(b.to_array()) {
        approx(a, b);
    }
}
fn matrix(a: Mat4, b: Mat4) {
    for (a, b) in a.elements.into_iter().zip(b.elements) {
        approx(a, b);
    }
}
fn perspective(camera: ImportedCamera) -> PerspectiveCamera {
    let ImportedCamera::Perspective(camera) = camera else {
        panic!("expected perspective")
    };
    camera
}
fn orthographic(camera: ImportedCamera) -> OrthographicCamera {
    let ImportedCamera::Orthographic(camera) = camera else {
        panic!("expected orthographic")
    };
    camera
}
fn resolve(
    parsed: &ParsedGltf,
    model: &Imported,
    source_node: usize,
    viewport: f32,
) -> Result<ImportedCamera, AssetError> {
    let binding = parsed
        .camera_bindings()
        .iter()
        .find(|binding| binding.source_node == source_node)
        .unwrap();
    ImportedCamera::from_gltf(
        &parsed.cameras()[binding.camera_index],
        &model.stage.scene,
        model.nodes[binding.source_node].unwrap(),
        viewport,
    )
}

#[test]
fn nested_camera_omits_scale_but_keeps_world_position() {
    let parsed = parse(POSES);
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    let camera = perspective(resolve(&parsed, &model, 1, 2.).unwrap());
    position(camera.eye(), Vec3::new(7., 4., 5.));
    position(camera.target() - camera.eye(), -Vec3::X);
    position(camera.up(), Vec3::Y);
    assert_eq!(camera.aspect(), 1.5);
    assert_eq!(camera.clip_distances(), [0.125, 64.]);
    let p = camera.projection_matrix().unwrap();
    let f = 1. / 0.5_f32.tan();
    approx(p.elements[0], f / 1.5);
    approx(p.elements[5], f);
    approx(p.transform_point(Vec3::new(0., 0., -0.125)).unwrap().z, 0.);
    approx(p.transform_point(Vec3::new(0., 0., -64.)).unwrap().z, 1.);
    let ray = camera.ray_from_ndc(0., 0.).unwrap();
    position(ray.origin(), Vec3::new(6.875, 4., 5.));
    position(ray.direction(), -Vec3::X);
}

#[test]
fn rolled_orthographic_camera_has_authored_bounds_and_parallel_rays() {
    let parsed = parse(POSES);
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    let camera = orthographic(resolve(&parsed, &model, 2, 0.5).unwrap());
    position(camera.eye(), Vec3::Z * 5.);
    position(camera.target() - camera.eye(), -Vec3::Z);
    position(camera.up(), -Vec3::X);
    assert_eq!(camera.bounds(), [-2., 2., -1., 1.]);
    assert_eq!(camera.clip_distances(), [0., 20.]);
    let projection = camera.projection_matrix().unwrap();
    position(
        projection.transform_point(Vec3::new(2., 1., -20.)).unwrap(),
        Vec3::ONE,
    );
    position(
        projection.transform_point(Vec3::new(-2., -1., 0.)).unwrap(),
        Vec3::new(-1., -1., 0.),
    );
    let a = camera.ray_from_ndc(0., 0.).unwrap();
    let b = camera.ray_from_ndc(1., 1.).unwrap();
    position(a.origin(), Vec3::Z * 5.);
    position(b.origin(), Vec3::new(-1., 2., 5.));
    position(a.direction(), b.direction());
    position(a.direction(), -Vec3::Z);
}

#[test]
fn implicit_aspect_and_unsupported_metadata_are_explicit() {
    let parsed = parse(POSES);
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    for viewport in [0.5, 2.] {
        assert_eq!(
            perspective(resolve(&parsed, &model, 1, viewport).unwrap()).aspect(),
            1.5
        );
        assert_eq!(
            perspective(resolve(&parsed, &model, 4, viewport).unwrap()).aspect(),
            viewport
        );
    }
    assert!(matches!(
        resolve(&parsed, &model, 3, 1.),
        Err(AssetError::Unsupported(_))
    ));
    assert!(matches!(
        resolve(&parsed, &model, 6, 1.),
        Err(AssetError::Unsupported(_))
    ));
    assert_eq!(
        parsed.cameras()[2].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: None,
            yfov: 0.8,
            znear: 0.05,
            zfar: None
        }
    );
    let reversed = orthographic(resolve(&parsed, &model, 5, 1.).unwrap());
    assert_eq!(reversed.bounds(), [2., -2., -1., 1.]);
    assert!(reversed.projection_matrix().unwrap().elements[0] < 0.);
    for bad in [0., -1., f32::NAN, f32::INFINITY] {
        assert!(matches!(
            resolve(&parsed, &model, 4, bad),
            Err(AssetError::Invalid(_))
        ));
    }
}

#[test]
fn live_camera_pose_changes_and_removed_node_does_not_retarget() {
    let parsed = parse(POSES);
    let mut model = Imported::from_parsed_gltf(&parsed).unwrap();
    let parent = model.nodes[0].unwrap();
    let node = model.nodes[1].unwrap();
    model
        .stage
        .scene
        .node_mut(parent)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(4., 6., 8.));
    let shifted = perspective(resolve(&parsed, &model, 1, 1.).unwrap());
    position(shifted.eye(), Vec3::new(8., 6., 8.));
    model.stage.scene.reparent(node, None).unwrap();
    let detached = perspective(resolve(&parsed, &model, 1, 1.).unwrap());
    position(detached.eye(), Vec3::Z);
    position(detached.target() - detached.eye(), -Vec3::Z);
    model.stage.scene.remove_subtree(node).unwrap();
    model
        .stage
        .scene
        .add_root(Node::new("unrelated replacement"))
        .unwrap();
    assert!(matches!(
        resolve(&parsed, &model, 1, 1.),
        Err(AssetError::Invalid(_))
    ));
}

#[test]
fn singular_sheared_pose_does_not_invent_a_camera_rotation() {
    let parsed = parse(POSES);
    let mut model = Imported::from_parsed_gltf(&parsed).unwrap();
    let node = model.nodes[1].unwrap();
    model
        .stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_rotation(Quat::from_axis_angle(Vec3::Y, 0.5).unwrap());
    assert!(matches!(
        resolve(&parsed, &model, 1, 1.),
        Err(AssetError::Unsupported(_))
    ));
    model
        .stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_rotation(Quat::IDENTITY);
    model
        .stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::new(0., 1., 1.));
    assert!(matches!(
        resolve(&parsed, &model, 1, 1.),
        Err(AssetError::Unsupported(_))
    ));
    // Existing TRS convention removes a negative-X reflection.
    model
        .stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::new(-1., 1., 1.));
    let camera = perspective(resolve(&parsed, &model, 1, 1.).unwrap());
    position(camera.target() - camera.eye(), -Vec3::X);
}

#[test]
fn finite_authored_cameras_render_and_pick_exact_reference_geometry() {
    let vertices = [-0.75_f32, -0.75, 0., 0.75, -0.75, 0., 0., 0.75, 0.];
    let bank = vertices
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    let source = br#"{
      "asset":{"version":"2.0"},
      "buffers":[{"uri":"geometry.bin","byteLength":36}],
      "bufferViews":[{"buffer":0,"byteLength":36}],
      "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3"}],
      "materials":[{"extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}}],
      "extensionsUsed":["KHR_materials_unlit"],
      "meshes":[{"primitives":[{"attributes":{"POSITION":0},"material":0}]}],
      "cameras":[
        {"type":"perspective","perspective":{"yfov":1,"aspectRatio":1,"znear":0.1,"zfar":10}},
        {"type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":0,"zfar":10}}
      ],
      "nodes":[{"mesh":0},{"camera":0,"translation":[0,0,3]},{"camera":1,"translation":[0,0,3]}],
      "scenes":[{"nodes":[0,1,2]}]
    }"#;
    let parsed = assets::load_gltf_with_sampler_filters(source, Limits::default(), |uri| {
        (uri == "geometry.bin").then_some(std::borrow::Cow::Borrowed(bank.as_slice()))
    })
    .unwrap();
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    let eye = Vec3::Z * 3.;
    let p = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 1., 1., 0.1, 10.).unwrap();
    let o = OrthographicCamera::new(eye, Vec3::ZERO, Vec3::Y, -1., 1., -1., 1., 0., 10.).unwrap();
    let render = |view, projection, ray| {
        let frame = model
            .stage
            .extract_with_camera(view, projection, eye, true)
            .unwrap();
        assert_eq!(frame.draws.len(), 1);
        assert_eq!(frame.pick(ray).unwrap().node, model.nodes[0].unwrap());
        let mut fb = SoftwareFramebuffer::new(65, 65).unwrap();
        fb.render(&frame).unwrap();
        assert!(fb.depth()[32 * 65 + 32] < 1.);
        assert!(fb.pixels()[32 * 65 + 32][0] > fb.pixels()[32 * 65 + 32][1]);
        fb
    };
    let imported_p = perspective(resolve(&parsed, &model, 1, 1.).unwrap());
    let imported_o = orthographic(resolve(&parsed, &model, 2, 1.).unwrap());
    let actual_p = render(
        imported_p.view_matrix().unwrap(),
        imported_p.projection_matrix().unwrap(),
        imported_p.ray_from_ndc(0., 0.).unwrap(),
    );
    let expected_p = render(
        p.view_matrix().unwrap(),
        p.projection_matrix().unwrap(),
        p.ray_from_ndc(0., 0.).unwrap(),
    );
    let actual_o = render(
        imported_o.view_matrix().unwrap(),
        imported_o.projection_matrix().unwrap(),
        imported_o.ray_from_ndc(0., 0.).unwrap(),
    );
    let expected_o = render(
        o.view_matrix().unwrap(),
        o.projection_matrix().unwrap(),
        o.ray_from_ndc(0., 0.).unwrap(),
    );
    assert_eq!(actual_p.pixels(), expected_p.pixels());
    assert_eq!(actual_p.depth(), expected_p.depth());
    assert_eq!(actual_o.pixels(), expected_o.pixels());
    assert_eq!(actual_o.depth(), expected_o.depth());
    assert_ne!(actual_p.pixels(), actual_o.pixels());
}

#[test]
fn animated_camera_only_node_samples_current_motion() {
    let bank = [0_f32, 1., 0., 0., 3., 2., 0., 3.]
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    let source = br#"{
      "asset":{"version":"2.0"},
      "buffers":[{"uri":"animation.bin","byteLength":32}],
      "bufferViews":[{"buffer":0,"byteLength":8},{"buffer":0,"byteOffset":8,"byteLength":24}],
      "accessors":[{"bufferView":0,"componentType":5126,"count":2,"type":"SCALAR"},
                   {"bufferView":1,"componentType":5126,"count":2,"type":"VEC3"}],
      "cameras":[{"type":"perspective","perspective":{"yfov":1,"znear":0.1,"zfar":10}}],
      "nodes":[{"camera":0,"translation":[0,0,3]}],
      "animations":[{"samplers":[{"input":0,"output":1}],
                     "channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}],
      "scenes":[{"nodes":[0]}]
    }"#;
    let parsed = assets::load_gltf_with_sampler_filters(source, Limits::default(), |uri| {
        (uri == "animation.bin").then_some(std::borrow::Cow::Borrowed(bank.as_slice()))
    })
    .unwrap();
    let mut model = Imported::from_parsed_gltf(&parsed).unwrap();
    position(
        perspective(resolve(&parsed, &model, 0, 1.).unwrap()).eye(),
        Vec3::Z * 3.,
    );
    model
        .motion
        .sample(&mut model.stage, 0, 0.5, Playback::Once)
        .unwrap();
    position(
        perspective(resolve(&parsed, &model, 0, 1.).unwrap()).eye(),
        Vec3::new(1., 0., 3.),
    );
}

#[test]
fn existing_native_perspective_glb_export_round_trips_camera() {
    let original = PerspectiveCamera::new(
        Vec3::new(2., 3., 5.),
        Vec3::new(-1., 0.5, 0.),
        Vec3::new(0.75, 1., 0.),
        0.9,
        1.25,
        0.2,
        35.,
    )
    .unwrap();
    let stage = Stage::default();
    let bytes = GlbExport::new(&stage).camera(original).to_bytes().unwrap();
    let parsed = parse(&bytes);
    assert_eq!(parsed.cameras().len(), 1);
    assert_eq!(parsed.camera_bindings().len(), 1);
    let model = Imported::from_parsed_gltf(&parsed).unwrap();
    let source = parsed.camera_bindings()[0].source_node;
    let actual = perspective(resolve(&parsed, &model, source, 2.).unwrap());
    position(actual.eye(), original.eye());
    matrix(
        actual.view_matrix().unwrap(),
        original.view_matrix().unwrap(),
    );
    matrix(
        actual.projection_matrix().unwrap(),
        original.projection_matrix().unwrap(),
    );
}

#[test]
fn invalid_native_view_has_typed_error_not_partial_state() {
    let mut scene = Scene::new();
    let mut node = Node::new("too far for unit look-at target");
    node.transform_mut()
        .set_translation(Vec3::new(0., 0., 1e30));
    let id = scene.add_root(node).unwrap();
    let camera = GltfCamera {
        name: None,
        projection: GltfCameraProjection::Perspective {
            aspect_ratio: Some(1.),
            yfov: 1.,
            znear: 0.1,
            zfar: Some(10.),
        },
    };
    assert!(matches!(
        ImportedCamera::from_gltf(&camera, &scene, id, 1.),
        Err(AssetError::Invalid(_))
    ));
    assert_eq!(
        scene.node(id).unwrap().name(),
        "too far for unit look-at target"
    );
}

#[test]
fn large_translation_cannot_silently_rotate_camera_direction() {
    let parsed = parse(POSES);
    let definition = &parsed.cameras()[3];
    let mut scene = Scene::new();
    let mut node = Node::new("large camera");
    let eye = Vec3::new(16_777_216., 0., 0.);
    node.transform_mut().set_translation(eye);
    let id = scene.add_root(node).unwrap();
    // A huge translation alone is not an error when the unit target still
    // represents the authored direction exactly.
    let positive = perspective(ImportedCamera::from_gltf(definition, &scene, id, 1.).unwrap());
    assert_eq!(positive.eye(), eye);
    assert_eq!(positive.target() - positive.eye(), -Vec3::Z);

    let yaw = Quat::from_axis_angle(Vec3::Y, -std::f32::consts::PI / 6.).unwrap();
    scene
        .node_mut(id)
        .unwrap()
        .transform_mut()
        .set_rotation(yaw);
    let intended = yaw.rotate_vec3(-Vec3::Z).unwrap();
    approx(intended.x, 0.5);
    approx(intended.z, -3_f32.sqrt() / 2.);
    let rounded_target = eye + intended;
    // The previous conversion succeeds but loses the entire X component.
    let rounded = PerspectiveCamera::new(eye, rounded_target, Vec3::Y, 1., 1., 0.25, 50.).unwrap();
    assert_eq!(
        (rounded.target() - rounded.eye()).try_normalize(),
        Some(-Vec3::Z)
    );
    assert!(matches!(
        ImportedCamera::from_gltf(definition, &scene, id, 1.),
        Err(AssetError::Invalid("native camera direction precision"))
    ));
}
