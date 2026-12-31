//! R98 independent authored fixtures and analytic attachment witnesses.
//! Public legacy and desired targets share every expectation in this module.
use super::render_api;
#[path = "dense.rs"]
pub(crate) mod dense;
use super::render_api::{
    CsmSettings, DirectionalLight, Frame, FrameError, LineStyle, Material, PointStyle,
    ShadingModel, SizeUnit, SkinPalette, SoftwareFramebuffer,
};
use dense::{
    GRID_TRIANGLES, GRID_VERTICES, SIZE, camera, dense_frame, draw, grid, material, vertex,
};
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Ray, Topology};
use tria_math::{Mat4, Vec3};
use tria_scene::Scene;

pub const CASES: [&str; 13] = [
    "ortho-six",
    "persp-six",
    "all-culled",
    "boundary-uncertain",
    "perspective-cross",
    "unreferenced-bounds",
    "posed",
    "styled",
    "transparent",
    "outline-global",
    "shadow-global",
    "jitter-global",
    "lit",
];
pub const ERRORS: [&str; 3] = ["early-transform", "late-transform", "invalid-camera"];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const SENTINEL: [u8; 4] = [37, 19, 71, 43];
const BAD_DEPTH: u32 = 0x7fc0_2345;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Counts {
    pub considered_draws: usize,
    pub retained_draws: usize,
    pub culled_draws: usize,
    pub culled_vertices: usize,
    pub culled_triangles: usize,
    // Successful main color ScreenMesh input and output counts. No shadow or
    // outline secondary prep, no per-band triangle iterations or timing claim.
    pub prepared_draws: usize,
    pub prepared_vertices: usize,
    pub prepared_corners: usize,
}
fn counts(
    considered: usize,
    culled: usize,
    skipped_vertices: usize,
    skipped_triangles: usize,
    prepared_vertices: usize,
    prepared_corners: usize,
) -> Counts {
    Counts {
        considered_draws: considered,
        retained_draws: considered - culled,
        culled_draws: culled,
        culled_vertices: skipped_vertices,
        culled_triangles: skipped_triangles,
        prepared_draws: considered - culled,
        prepared_vertices,
        prepared_corners,
    }
}
fn plain(considered: usize, culled: usize, prepared_vertices: usize) -> Counts {
    counts(
        considered,
        culled,
        culled * GRID_VERTICES,
        culled * GRID_TRIANGLES,
        prepared_vertices,
        prepared_vertices,
    )
}
pub fn expected(case: &str) -> Counts {
    match case {
        "ortho-six" | "persp-six" => plain(26, 24, 2 * GRID_VERTICES),
        "all-culled" => plain(6, 6, 0),
        "boundary-uncertain" => plain(7, 1, 6 * GRID_VERTICES + 4),
        "perspective-cross" => plain(1, 0, GRID_VERTICES),
        "unreferenced-bounds" => plain(3, 0, 3 * GRID_VERTICES + 2),
        "posed" => plain(2, 0, 2 * GRID_VERTICES),
        "styled" => counts(2, 0, 0, 0, 2048, 12),
        "transparent" | "outline-global" | "shadow-global" | "jitter-global" => {
            plain(2, 0, 2 * GRID_VERTICES)
        }
        "lit" => plain(2, 1, GRID_VERTICES),
        _ => unreachable!("unknown R98 case {case}"),
    }
}
pub fn inventory(case: &str, f: &Frame) -> (usize, usize) {
    let e = expected(case);
    let eligible = f.draws.iter().filter(|d| {
        d.layer_mask & f.layer_mask != 0
            && !d.mesh.indices().is_empty()
            && !d.material.fully_masked()
    });
    let (draws, vertices) = eligible.fold((0, 0), |(n, v), d| (n + 1, v + d.mesh.vertices().len()));
    assert_eq!(draws, e.considered_draws);
    assert_eq!(vertices, e.prepared_vertices + e.culled_vertices);
    assert_eq!(e.retained_draws + e.culled_draws, e.considered_draws);
    assert_eq!(e.prepared_draws, e.retained_draws);
    assert_eq!(e.culled_triangles, e.culled_draws * GRID_TRIANGLES);
    assert_eq!(
        e.prepared_corners,
        if case == "styled" {
            12
        } else {
            e.prepared_vertices
        }
    );
    (draws, vertices)
}
fn small_quad() -> MeshData {
    let points = [
        [-0.5, -0.5, 0.],
        [0.5, -0.5, 0.],
        [0.5, 0.5, 0.],
        [-0.5, 0.5, 0.],
    ];
    MeshData::from_vertices(
        points.map(|p| vertex(Vec3::from_array(p))).to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}
fn disjoint_mesh() -> MeshData {
    let src = grid();
    let mut vertices = Vec::with_capacity(2 * GRID_VERTICES);
    let mut indices = Vec::with_capacity(2 * GRID_TRIANGLES * 3);
    for dx in [-4., 4.] {
        let base = vertices.len() as u32;
        vertices.extend(
            src.vertices()
                .iter()
                .map(|v| vertex(v.position + Vec3::new(dx, 0., 0.))),
        );
        indices.extend(src.indices().iter().map(|i| base + i));
    }
    MeshData::from_vertices(vertices, indices).unwrap()
}
fn shifted_grid(dx: f32) -> MeshData {
    let src = grid();
    MeshData::from_vertices(
        src.vertices()
            .iter()
            .map(|v| vertex(v.position + Vec3::new(dx, 0., 0.)))
            .collect(),
        src.indices().to_vec(),
    )
    .unwrap()
}
fn styled_mesh(topology: Topology, point: bool) -> MeshData {
    // More than the proposed dense threshold, with all original centers
    // outside the frustum. Only indexed centers are expanded into quads.
    let x = if point { -1.0625 } else { 1.0625 };
    let mut vertices = vec![vertex(Vec3::new(x, 0., 0.)); 1024];
    let indices = if point {
        vec![0]
    } else {
        vertices[0].position.y = -0.25;
        vertices[1].position.y = 0.25;
        vec![0, 1]
    };
    MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap()
}
fn two_plain(
    f: &mut Frame,
    scene: &mut Scene,
    mesh: &Arc<MeshData>,
    red: &Arc<Material>,
    blue: &Arc<Material>,
) {
    f.draws.push(draw(scene, mesh, red, Mat4::IDENTITY));
    f.draws.push(draw(
        scene,
        mesh,
        blue,
        Mat4::from_translation(Vec3::X * 4.),
    ));
}

pub fn chart(case: &str) -> Frame {
    if case == "ortho-six" || case == "persp-six" {
        return dense_frame(case == "persp-six");
    }
    let mut f = camera(case == "perspective-cross");
    let mut scene = Scene::new();
    let mesh = Arc::new(grid());
    let red = material([1., 0., 0.]);
    let blue = material([0., 0., 1.]);
    match case {
        "all-culled" => {
            for delta in [
                Vec3::X * -4.,
                Vec3::X * 4.,
                Vec3::Y * -4.,
                Vec3::Y * 4.,
                Vec3::Z * 3.,
                Vec3::Z * -4.,
            ] {
                f.draws
                    .push(draw(&mut scene, &mesh, &red, Mat4::from_translation(delta)));
            }
        }
        "boundary-uncertain" => {
            f.draws.push(draw(&mut scene, &mesh, &red, Mat4::IDENTITY));
            // Exact touching and one ULP beyond left; neither may be omitted.
            for x in [-1.5_f32, f32::from_bits((-1.5_f32).to_bits() + 1)] {
                f.draws.push(draw(
                    &mut scene,
                    &mesh,
                    &blue,
                    Mat4::from_translation(Vec3::X * x),
                ));
            }
            // Earlier-plane interpolation can perturb a subsequent far
            // distance near zero. The whole bound must conservatively retain.
            let mut m = Mat4::from_scale(Vec3::new(0.75, 1., 1.));
            m.elements[12] = -1.125;
            m.elements[14] = f32::from_bits((-2.0_f32).to_bits() + 128);
            f.draws.push(draw(&mut scene, &mesh, &blue, m));
            // No single plane excludes this disconnected union's AABB.
            f.draws.push(draw(
                &mut scene,
                &Arc::new(disjoint_mesh()),
                &blue,
                Mat4::IDENTITY,
            ));
            // Explicit shear, rotation of basis and positive nonuniform scale;
            // a large same-plane margin still permits a conservative skip.
            let m = Mat4::from_cols([
                0., 2., 0., 0., -0.5, 0.25, 0., 0., 0., 0., 1., 0., 4., 0., 0., 1.,
            ]);
            f.draws.push(draw(&mut scene, &mesh, &blue, m));
            // Small offscreen meshes retain the original path.
            f.draws.push(draw(
                &mut scene,
                &Arc::new(small_quad()),
                &blue,
                Mat4::from_translation(Vec3::X * -4.),
            ));
        }
        "perspective-cross" => {
            // Same indexed chart crosses the near plane and the eye.
            // On visible part x_ndc is [1/4,1/3], with center row inside.
            let mut m = Mat4::from_scale(Vec3::new(2., 1., 1.));
            m.elements[2] = -4.;
            m.elements[14] = 3.;
            f.draws.push(draw(&mut scene, &mesh, &red, m));
        }
        "unreferenced-bounds" => {
            f.draws.push(draw(&mut scene, &mesh, &red, Mat4::IDENTITY));
            // A cached local all-vertex box must include each unreferenced
            // position. In one draw it spans the view, in the other it
            // exceeds the bounded arithmetic profile. Both ordinary renders
            // are valid (only the indexed triangles are outside).
            for x in [16., -1_048_576.] {
                let mut verts = mesh.vertices().to_vec();
                verts.push(vertex(Vec3::new(x, 0., 0.)));
                let m = Arc::new(MeshData::from_vertices(verts, mesh.indices().to_vec()).unwrap());
                f.draws.push(draw(
                    &mut scene,
                    &m,
                    &blue,
                    Mat4::from_translation(Vec3::X * -4.),
                ));
            }
        }
        "posed" => {
            let mut morph = shifted_grid(4.);
            morph
                .set_morph_targets(vec![MorphTarget {
                    position_deltas: vec![[-4., 0., 0.]; GRID_VERTICES],
                    ..Default::default()
                }])
                .unwrap();
            let mut m = draw(
                &mut scene,
                &Arc::new(morph),
                &red,
                Mat4::from_translation(Vec3::X * -0.5),
            );
            m.morph_weights = vec![1.];
            f.draws.push(m);
            let skin = shifted_grid(4.)
                .with_skinning(
                    vec![[0; 4]; GRID_VERTICES],
                    vec![[1., 0., 0., 0.]; GRID_VERTICES],
                )
                .unwrap();
            f.skin_palettes
                .push(SkinPalette::new(vec![Mat4::from_translation(
                    Vec3::X * -4.,
                )]));
            f.draws.push(
                draw(
                    &mut scene,
                    &Arc::new(skin),
                    &blue,
                    Mat4::from_translation(Vec3::X * 0.5),
                )
                .with_skin(0),
            );
        }
        "styled" => {
            let line = Arc::new(Material {
                line: Some(LineStyle {
                    width: 8.,
                    ..Default::default()
                }),
                ..(*red).clone()
            });
            let point = Arc::new(Material {
                point: Some(PointStyle {
                    size: [8.; 2],
                    units: SizeUnit::Pixels,
                    ..Default::default()
                }),
                ..(*blue).clone()
            });
            f.draws.push(draw(
                &mut scene,
                &Arc::new(styled_mesh(Topology::LineList, false)),
                &line,
                Mat4::IDENTITY,
            ));
            f.draws.push(draw(
                &mut scene,
                &Arc::new(styled_mesh(Topology::PointList, true)),
                &point,
                Mat4::IDENTITY,
            ));
        }
        "transparent" => {
            two_plain(&mut f, &mut scene, &mesh, &red, &blue);
            f.draws[1].material = Arc::new(Material {
                base_color: [0., 0., 1., 0.5],
                blend: true,
                ..(*blue).clone()
            });
        }
        "outline-global" => {
            two_plain(&mut f, &mut scene, &mesh, &red, &blue);
            f.draws[0].selected = true;
            f.post_process.outline_width = 2.;
        }
        "shadow-global" => {
            two_plain(&mut f, &mut scene, &mesh, &red, &blue);
            f.csm = Some(CsmSettings {
                cascade_count: 1,
                resolution: 16,
                max_distance: 6.,
                ..Default::default()
            });
            f.shadow_casters.push(f.draws[1].clone());
        }
        "jitter-global" => {
            two_plain(&mut f, &mut scene, &mesh, &red, &blue);
            f.apply_subpixel_jitter([1. / 128., 0.]).unwrap();
        }
        "lit" => {
            let lit = Arc::new(Material {
                base_color: [1., 0., 0., 1.],
                shading_model: ShadingModel::Standard,
                roughness: 1.,
                specular: 0.,
                ..Default::default()
            });
            f.lights.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color: [1.; 3],
                intensity: core::f32::consts::PI,
            });
            two_plain(&mut f, &mut scene, &mesh, &lit, &blue);
        }
        _ => unreachable!("unknown R98 case {case}"),
    }
    f.validate().unwrap();
    f
}

pub fn bad_frame(label: &str) -> (Frame, FrameError) {
    let mut f = camera(false);
    let mut scene = Scene::new();
    let mesh = Arc::new(grid());
    let red = material([1., 0., 0.]);
    let blue = material([0., 0., 1.]);
    f.draws.push(draw(&mut scene, &mesh, &red, Mat4::IDENTITY));
    if label == "invalid-camera" {
        f.eye.x = f32::NAN;
        assert_eq!(f.validate(), Err(FrameError::InvalidCamera));
        return (f, FrameError::InvalidCamera);
    }
    // Source is finite, indexed triangle list is valid; vertex4 is deliberately
    // unreferenced yet present in all-vertex bounds and the old ScreenMesh loop.
    let src = small_quad();
    let mut verts = src.vertices().to_vec();
    verts.push(vertex(Vec3::new(f32::MAX, 0., 0.)));
    let bad_mesh = Arc::new(MeshData::from_vertices(verts, src.indices().to_vec()).unwrap());
    let bad = draw(
        &mut scene,
        &bad_mesh,
        &blue,
        Mat4::from_scale(Vec3::new(2., 1., 1.)),
    );
    let error = FrameError::Transform(bad.node);
    assert!(
        bad.model
            .transform_point(bad.mesh.vertices()[4].position)
            .is_none()
    );
    if label == "early-transform" {
        f.draws.insert(0, bad);
    } else {
        assert_eq!(label, "late-transform");
        // Old main iterator takes the 32nd occurrence before exceeding
        // 131072. Preserve this original partition even after 31 skips.
        for _ in 0..31 {
            f.draws.push(draw(
                &mut scene,
                &mesh,
                &blue,
                Mat4::from_translation(Vec3::X * -4.),
            ));
        }
        assert_eq!(
            f.draws
                .iter()
                .map(|d| d.mesh.vertices().len())
                .sum::<usize>(),
            135200
        );
        f.draws.push(bad);
    }
    f.validate().unwrap();
    (f, error)
}

pub fn target() -> SoftwareFramebuffer {
    SoftwareFramebuffer::new(SIZE, SIZE).unwrap()
}
pub fn sentinel() -> SoftwareFramebuffer {
    let mut t = target();
    t.clear(SENTINEL, f32::from_bits(BAD_DEPTH));
    t
}
pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}
fn rectangle(x: usize, y: usize, r: [usize; 4]) -> bool {
    x >= r[0] && x < r[2] && y >= r[1] && y < r[3]
}
pub fn check(case: &str, t: &SoftwareFramebuffer) {
    // Independent analytic whole-image checks for axis panels plus positive
    // witness on crossing/outline. Every case's complete actual old
    // attachments are retained; corrected uses literal whole equality.
    if case == "perspective-cross" {
        assert_eq!(t.pixels()[32 * 64 + 41], RED);
        assert!(t.depth()[32 * 64 + 41] > 0. && t.depth()[32 * 64 + 41] < 1.);
        assert_eq!(t.pixels()[32 * 64 + 32], BLACK);
        return;
    }
    if case == "outline-global" {
        assert_eq!(t.pixels()[32 * 64 + 32], RED);
        assert_eq!(t.depth()[32 * 64 + 32].to_bits(), 0.5_f32.to_bits());
        assert!(
            t.pixels().iter().any(|p| *p != BLACK && *p != RED),
            "actual outline is nonblank"
        );
        return;
    }
    for y in 0..64 {
        for x in 0..64 {
            let at = y * 64 + x;
            let (rgb, z) = match case {
                "all-culled" => (BLACK, 1.),
                "posed" if (16..48).contains(&y) => (if x < 32 { RED } else { BLUE }, 0.5),
                "styled" if rectangle(x, y, [62, 24, 64, 40]) => (RED, 0.5),
                "styled" if rectangle(x, y, [0, 28, 2, 36]) => (BLUE, 0.5),
                "styled" | "posed" => (BLACK, 1.),
                _ if rectangle(x, y, [16, 16, 48, 48]) => {
                    (RED, if case == "persp-six" { 0.75 } else { 0.5 })
                }
                _ => (BLACK, 1.),
            };
            assert_eq!(t.pixels()[at], rgb, "{case} pixel ({x},{y})");
            assert_eq!(
                t.depth()[at].to_bits(),
                f32::to_bits(z),
                "{case} depth ({x},{y})"
            );
        }
    }
}
pub fn check_error(label: &str, t: &SoftwareFramebuffer) {
    // Ordinary render_frame zeros depth before preparation and only commits
    // color after all batches. Frame validation failures precede that reset.
    for y in 0..64 {
        for x in 0..64 {
            let at = y * 64 + x;
            let z = if label == "invalid-camera" {
                BAD_DEPTH
            } else if label == "late-transform" && rectangle(x, y, [16, 16, 48, 48]) {
                0.5_f32.to_bits()
            } else {
                1.0_f32.to_bits()
            };
            assert_eq!(t.pixels()[at], SENTINEL, "{label} color");
            assert_eq!(t.depth()[at].to_bits(), z, "{label} depth ({x},{y})");
        }
    }
}
pub fn query(f: &Frame, case: &str) {
    if case != "ortho-six" && case != "persp-six" {
        return;
    }
    let x = if case == "persp-six" { -16. } else { -4. };
    let ray = Ray::new(Vec3::new(x, 0., 4.), -Vec3::Z).unwrap();
    let hit = f.pick_filtered(ray, |i, _| i == 1).unwrap();
    assert_eq!(hit.draw, 1);
    assert_eq!(hit.node, f.draws[1].node);
    assert_eq!(hit.position, Vec3::new(x, 0., 0.));
    let bounds = f
        .triangle_world_bounds_filtered(|i, _| i == 1)
        .unwrap()
        .unwrap();
    let h = if case == "persp-six" { 2. } else { 0.5 };
    assert_eq!(bounds.min(), Vec3::new(x - h, -h, 0.));
    assert_eq!(bounds.max(), Vec3::new(x + h, h, 0.));
}
pub fn unchanged(f: &Frame, original: &Frame) {
    assert_eq!(f.view_projection, original.view_projection);
    assert_eq!(f.view, original.view);
    assert_eq!(f.projection, original.projection);
    assert_eq!(f.eye, original.eye);
    assert_eq!(f.jitter_offset, original.jitter_offset);
    assert_eq!(f.draws.len(), original.draws.len());
    for (a, b) in f.draws.iter().zip(&original.draws) {
        assert_eq!(a.node, b.node);
        assert_eq!(a.model, b.model);
        assert_eq!(a.prev_model, b.prev_model);
        assert_eq!(a.normal, b.normal);
        assert_eq!(a.layer_mask, b.layer_mask);
        assert_eq!(a.skin_index, b.skin_index);
        assert_eq!(a.morph_weights, b.morph_weights);
        assert_eq!(a.selected, b.selected);
        assert!(Arc::ptr_eq(&a.mesh, &b.mesh));
        assert!(Arc::ptr_eq(&a.material, &b.material));
    }
}
pub fn record(name: &str, w: usize, t: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R98_STATIC_FRUSTUM_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = t.depth().iter().flat_map(|z| z.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{name}-w{w}.depth")), depth).unwrap();
        std::fs::write(dir.join(format!("{name}-w{w}.rgba")), t.rgba8()).unwrap();
    }
}
