//! A fully masked draw is invisible, not removed from its authored snapshot.
use std::sync::Arc;
use tria_geometry::{MeshData, Topology};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer};
use tria_scene::{Node, Scene};

fn draw(mesh: MeshData, cutoff: Option<f32>, z: f32, rgba: [f32; 4]) -> Draw {
    let id = Scene::new().add_root(Node::new("quad")).unwrap();
    Draw::new(
        id,
        Arc::new(mesh),
        Arc::new(Material {
            alpha_cutoff: cutoff,
            base_color: rgba,
            unlit: true,
            double_sided: true,
            ..Default::default()
        }),
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
}

fn render(frame: &Frame) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(31, 23).unwrap();
    fb.render(frame).unwrap();
    fb
}

#[test]
fn finite_nonnegative_cutoff_is_valid_and_threshold_one_is_not_whole_mask() {
    for cutoff in [
        None,
        Some(0.0),
        Some(0.5),
        Some(1.0),
        Some(1.0_f32.next_up()),
        Some(f32::MAX),
    ] {
        let material = Material {
            alpha_cutoff: cutoff,
            ..Default::default()
        };
        material.validate().unwrap();
        assert_eq!(material.fully_masked(), cutoff.is_some_and(|c| c > 1.0));
    }
    for cutoff in [-0.01, f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
        let material = Material {
            alpha_cutoff: Some(cutoff),
            ..Default::default()
        };
        assert!(material.validate().is_err());
    }
}

#[test]
fn fully_masked_triangle_lines_points_do_not_write_pixels_depth_outline_or_shadow_bounds() {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0.; 4];
    frame.post_process.outline_width = 3.0;
    let plane = MeshData::plane(1.8, 1.8).unwrap();
    let vertices = plane.vertices().to_vec();
    frame
        .draws
        .push(draw(plane.clone(), None, 0.8, [0., 1., 0., 1.]));
    let baseline = render(&frame);
    let bounds = frame.shadow_bounds();
    assert!(baseline.pixels().contains(&[0, 255, 0, 255]));
    for cutoff in [1.0_f32.next_up(), 2.0] {
        let hidden = |mesh| draw(mesh, Some(cutoff), 0.1, [1., 0., 0., 1.]).with_selected(true);
        let mut masked = frame.clone();
        masked.draws.push(hidden(plane.clone()));
        for (topology, indices) in [
            (Topology::LineList, vec![0, 1]),
            (Topology::PointList, vec![0]),
        ] {
            masked.draws.push(hidden(
                MeshData::from_vertices_with_topology(vertices.clone(), indices, topology).unwrap(),
            ));
        }
        let mut caster = hidden(plane.clone());
        caster
            .set_model(Mat4::from_translation(Vec3::new(90., 0., 0.4)))
            .unwrap();
        masked.shadow_casters.push(caster);
        assert_eq!(masked.draws.len(), 4, "snapshots retain geometry");
        assert!(!masked.has_outline());
        assert_eq!(masked.shadow_bounds(), bounds);
        assert_eq!(render(&masked), baseline);
    }
}
