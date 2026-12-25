//! Test-first: a nonuniform model's rounded inverse translation must not
//! shift the geometric ray off a finite, visibly rendered triangle.
use std::sync::Arc;

use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, Pick, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 65;
const UV: [f32; 2] = [0.5, 0.5];
const BARY: [f32; 3] = [0.25, 0.25, 0.5];

struct Case {
    name: &'static str,
    target: bool,
    model: Mat4,
    local_x: f32,
    half: f32,
    ray_x: f32,
}

fn scaled(
    name: &'static str,
    target: bool,
    t: f32,
    sx: f32,
    local_x: f32,
    half: f32,
    ray_x: f32,
) -> Case {
    Case {
        name,
        target,
        model: Mat4::from_translation(Vec3::new(t, 0.0, 0.0))
            .mul_mat4(Mat4::from_scale(Vec3::new(sx, 1.0, 1.0))),
        local_x,
        half,
        ray_x,
    }
}

fn cases() -> [Case; 9] {
    [
        // The f32 inverse gives x=+/-0.25 instead of 0. The rendered
        // world-space triangle still has a two-unit width, not a collapsed
        // or sub-ULP hit, and its center is strictly interior.
        scaled(
            "right_center",
            true,
            10_000_000.0,
            3.0,
            0.0,
            0.2,
            10_000_000.0,
        ),
        scaled(
            "left_center",
            true,
            -10_000_000.0,
            3.0,
            0.0,
            0.2,
            -10_000_000.0,
        ),
        // A nonzero relative ray origin and a non-binary contraction;
        // independently rounded baked vertices remain nondegenerate.
        scaled(
            "right_offset",
            true,
            1_000_000.0,
            0.1,
            -2.5,
            0.625,
            999_999.75,
        ),
        scaled(
            "left_offset",
            true,
            -1_000_000.0,
            0.1,
            2.5,
            0.625,
            -999_999.75,
        ),
        scaled("identity", false, 0.0, 1.0, 0.0, 0.2, 0.0),
        scaled("scale_only", false, 0.0, 3.0, 0.0, 0.2, 0.0),
        scaled(
            "translated_unit",
            false,
            10_000_000.0,
            1.0,
            0.0,
            1.0,
            10_000_000.0,
        ),
        scaled(
            "translated_binary",
            false,
            -10_000_000.0,
            2.0,
            0.0,
            0.4,
            -10_000_000.0,
        ),
        Case {
            name: "rotated_nonuniform",
            target: false,
            // A proper exact quarter-turn with nonuniform X/Y scale.
            model: Mat4::from_cols([
                0.0, 3.0, 0.0, 0.0, -2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 8.0, 0.0, 0.0, 1.0,
            ]),
            local_x: 0.0,
            half: 0.2,
            ray_x: 8.0,
        },
    ]
}

fn make_mesh(case: &Case) -> (Arc<MeshData>, Arc<MeshData>) {
    let vertices = [
        Vertex {
            position: Vec3::new(case.local_x - case.half, -1.0, 0.0),
            normal: Vec3::Z,
            uv: [0.0, 0.0],
        },
        Vertex {
            position: Vec3::new(case.local_x + case.half, -1.0, 0.0),
            normal: Vec3::Z,
            uv: [1.0, 0.0],
        },
        Vertex {
            position: Vec3::new(case.local_x, 1.0, 0.0),
            normal: Vec3::Z,
            uv: [0.5, 1.0],
        },
    ];
    // Independent f64 forward transform of represented f32 inputs, then
    // record the actual f32 world vertices. The chosen fixtures have no
    // discrepancy between this rounding and the renderer's forward path.
    let m = case.model.elements.map(f64::from);
    let world = vertices.map(|v| {
        let p = v.position.to_array().map(f64::from);
        let c = std::array::from_fn::<_, 3, _>(|i| {
            (m[i] * p[0] + m[4 + i] * p[1] + m[8 + i] * p[2] + m[12 + i]) as f32
        });
        let position = Vec3::new(c[0], c[1], c[2]);
        assert_eq!(case.model.transform_point(v.position), Some(position));
        Vertex { position, ..v }
    });
    let rel = world.map(|v| {
        [
            f64::from(v.position.x) - f64::from(case.ray_x),
            f64::from(v.position.y),
        ]
    });
    let cross = |a: [f64; 2], b: [f64; 2]| a[0] * b[1] - a[1] * b[0];
    let edge = [
        cross(rel[1], rel[2]),
        cross(rel[2], rel[0]),
        cross(rel[0], rel[1]),
    ];
    let area = edge.iter().sum::<f64>();
    assert!(area > 0.2 && edge.iter().all(|&e| e > 0.0));
    assert_eq!(
        edge.map(|e| (e / area) as f32),
        BARY,
        "independent center barycentrics"
    );
    assert!(world.iter().all(|v| v.position.z == 0.0));
    (
        Arc::new(MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2]).unwrap()),
        Arc::new(MeshData::from_vertices(world.to_vec(), vec![0, 1, 2]).unwrap()),
    )
}

fn frame(eye: Vec3, mesh: Arc<MeshData>, model: Mat4) -> Frame {
    let view = Mat4::look_at_rh(eye, Vec3::new(eye.x, 0.0, 0.0), Vec3::Y).unwrap();
    let proj = Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, 0.1, 10.0).unwrap();
    let mut f = Frame::new_with_camera(view, proj, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    let node = Scene::new().add_root(Node::new("receiver")).unwrap();
    f.draws.push(
        Draw::new(
            node,
            mesh,
            Arc::new(Material {
                base_color: [1.0, 0.0, 0.0, 1.0],
                unlit: true,
                ..Default::default()
            }),
            model,
        )
        .unwrap(),
    );
    f.validate().unwrap();
    f
}

fn mesh_exact(hit: MeshHit, position: Vec3) -> bool {
    hit.triangle == 0
        && hit.distance == 5.0
        && hit.position == position
        && hit.barycentric == BARY
        && hit.uv == UV
        && hit.normal == Vec3::Z
}

fn frame_exact(hit: Pick, frame: &Frame, position: Vec3) -> bool {
    hit.draw == 0
        && hit.triangle == 0
        && hit.node == frame.draws[0].node
        && hit.position == position
        && hit.distance == 5.0
        && hit.uv == UV
}

#[test]
fn r49_relative_ray_origin_matches_independent_baked_triangle_and_viewport() {
    let mut gaps = 0;
    for case in cases() {
        let (mesh, baked) = make_mesh(&case);
        let eye = Vec3::new(case.ray_x, 0.0, 5.0);
        let position = Vec3::new(case.ray_x, 0.0, 0.0);
        let ray = Ray::new(eye, -Vec3::Z).unwrap();
        let f = frame(eye, mesh.clone(), case.model);
        let reference = frame(eye, baked.clone(), Mat4::IDENTITY);
        assert!(mesh_exact(baked.intersect(ray).unwrap(), position));
        assert!(frame_exact(
            reference.pick(ray).unwrap(),
            &reference,
            position
        ));
        assert!(frame_exact(
            reference.picker().unwrap().pick(ray).unwrap(),
            &reference,
            position
        ));

        let mut actual_image = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        let mut reference_image = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        actual_image.render_with_workers(&f, 1).unwrap();
        reference_image.render_with_workers(&reference, 4).unwrap();
        let center = (SIZE * SIZE / 2) as usize;
        let coverage = actual_image
            .pixels()
            .iter()
            .filter(|&&p| p == [255, 0, 0, 255])
            .count();
        assert!(coverage > 8);
        assert_eq!(actual_image.pixels()[center], [255, 0, 0, 255]);
        assert!(actual_image.depth()[center] > 0.0 && actual_image.depth()[center] < 1.0);
        assert_eq!(
            actual_image.pixels(),
            reference_image.pixels(),
            "baked visual"
        );
        assert_eq!(actual_image.depth(), reference_image.depth(), "baked depth");
        let px = f.pick_pixel([32, 32], [SIZE; 2]).unwrap().unwrap();
        assert_eq!(px.position, position);
        assert_eq!(px.uv, UV);
        assert_eq!(
            f.pixel_picker([SIZE; 2])
                .unwrap()
                .pick_pixel([32, 32])
                .unwrap(),
            Some(px)
        );

        let frame_picker = f.picker().unwrap();
        let bvh = MeshBvh::new(&mesh);
        let m0 = mesh.intersect_world(ray, case.model);
        let m1 = bvh.intersect_world(ray, case.model);
        let a = f.pick(ray);
        let b = frame_picker.pick(ray);
        let fa = f.pick_filtered(ray, |index, draw| {
            index == 0 && draw.node == f.draws[0].node
        });
        let fb = frame_picker.pick_filtered(ray, |index, draw| {
            index == 0 && draw.node == f.draws[0].node
        });
        assert_eq!(a, fa);
        assert_eq!(b, fb);
        assert_eq!(f.pick_filtered(ray, |_, _| false), None);
        assert_eq!(frame_picker.pick_filtered(ray, |_, _| false), None);

        // A representable ray outside the entire geometry must remain a miss.
        let miss = Ray::new(eye + Vec3::X * 4.0, -Vec3::Z).unwrap();
        assert!(baked.intersect(miss).is_none());
        assert!(mesh.intersect_world(miss, case.model).is_none());
        assert!(bvh.intersect_world(miss, case.model).is_none());
        assert!(f.pick(miss).is_none() && frame_picker.pick(miss).is_none());

        let exact = [
            m0.is_some_and(|h| mesh_exact(h, position)),
            m1.is_some_and(|h| mesh_exact(h, position)),
            a.is_some_and(|h| frame_exact(h, &f, position)),
            b.is_some_and(|h| frame_exact(h, &f, position)),
            fa.is_some_and(|h| frame_exact(h, &f, position)),
            fb.is_some_and(|h| frame_exact(h, &f, position)),
        ];
        let matches = exact.iter().filter(|&&v| v).count();
        if case.target {
            // Only accept the predicted baseline all-six omission or the
            // complete desired result; partial/incorrect hits are a guard failure.
            assert!(
                matches == 6
                    || (matches == 0
                        && m0.is_none()
                        && m1.is_none()
                        && a.is_none()
                        && b.is_none()
                        && fa.is_none()
                        && fb.is_none()),
                "unexpected failure mode {}",
                case.name
            );
            gaps += usize::from(matches != 6);
        } else {
            assert_eq!(matches, 6, "positive control {}", case.name);
        }
        let inverse_x = case
            .model
            .inverse()
            .unwrap()
            .transform_point(eye)
            .unwrap()
            .x;
        println!(
            "R49_RELATIVE_RAY case={} target={} local_x={} rounded_inverse_x={} matched={matches}/6 coverage={coverage} rgba_exact=true depth_exact=true viewport_exact=true misses_exact=true filters_exact=true",
            case.name, case.target, case.local_x, inverse_x,
        );
    }
    println!("R49_RELATIVE_RAY_SUMMARY witnesses=4 controls=5 gaps={gaps}");
    assert_eq!(
        gaps, 0,
        "R49 rounded inverse translation omitted visible geometric rays"
    );
}
