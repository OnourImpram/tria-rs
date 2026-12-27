//! Proposed additive, finite represented sample multi-plane clip-volume API.
mod r76_section_volume_support;
use r76_section_volume_support as s;
use s::Shape;
use std::sync::Arc;
use tria_geometry::{MeshData, Topology};
use tria_math::Vec3;
use tria_render::{
    CpuClipKeep, CpuDrawClipVolume, CpuWorldClipPlane, CpuWorldClipVolumeError, Frame,
    SoftwareFramebuffer,
};

fn plane(normal: Vec3, constant: f32) -> CpuWorldClipPlane {
    CpuWorldClipPlane { normal, constant }
}
fn volume(
    draw_index: usize,
    planes: &[CpuWorldClipPlane],
    keep: CpuClipKeep,
) -> CpuDrawClipVolume<'_> {
    CpuDrawClipVolume {
        draw_index,
        planes,
        keep,
    }
}
fn render(frame: &Frame, requests: &[CpuDrawClipVolume<'_>], worker: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(64, 64).unwrap();
    target
        .render_with_world_clip_volumes(frame, requests, worker)
        .unwrap();
    target
}
fn saved(name: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(name, worker, target);
    println!("R76_SECTION_DESIRED case={name} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawClipVolume<'_>],
    expected: CpuWorldClipVolumeError,
    worker: usize,
) {
    frame.validate().unwrap();
    let mut target = s::sentinel();
    assert_eq!(
        target
            .render_with_world_clip_volumes(frame, requests, worker)
            .unwrap_err(),
        expected
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R76_SECTION_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

#[test]
fn r76_desired_multi_plane_volume_and_atomic_admission() {
    use CpuClipKeep::{All, Any};
    use CpuWorldClipVolumeError as E;
    let x = plane(Vec3::X, 0.);
    let y = plane(Vec3::Y, 0.);
    let diagonal = plane(Vec3::new(-1., -1., 0.), 17. / 64.);
    // Deliberately inclusive dyadic on-center diagonal has the same pixel
    // set as the non-boundary 17/64 authored triangle on this exact grid.
    let boundary = plane(Vec3::new(-1., -1., 0.), 0.25);
    let coplanar = plane(Vec3::Z, 2.);
    let excluded = plane(Vec3::X, -5.);
    let excluded_y = plane(Vec3::Y, -5.);
    let in_x = plane(Vec3::X, 1.);
    let in_y = plane(Vec3::Y, 1.);
    let in_z = plane(-Vec3::Z, 0.);
    let shifted_x = plane(Vec3::X, -0.25);
    let xy = [x, y];
    let reverse = [y, x];
    let scaled = [plane(Vec3::X * 2., 0.), plane(Vec3::Y * 3., 0.)];
    let xyz = [x, y, diagonal];
    let xyz_boundary = [x, y, boundary];
    let included_plane = [x, y, coplanar];
    let repeated_plane = [x, y, x];
    let exact_six = [x, y, in_x, in_y, in_z, coplanar];
    let reject_all = [x, y, excluded];
    let reject_any = [excluded, excluded_y];
    let shifted = [shifted_x, y];
    let one = [x];

    for worker in [1, 4] {
        let full = s::chart(Shape::Full, false, false);
        let pick_before = full
            .pick_pixel([20, 24], s::SIZE)
            .unwrap()
            .map(|hit| (hit.draw, hit.depth));
        assert_eq!(pick_before, Some((s::DRAW, 0.25)));
        let target = render(&full, &[], worker);
        s::check_chart(&target, Shape::Full, false, false);
        s::exact(&target, &s::ordinary(&full, worker));
        saved("desired-empty-requests", worker, &target);

        for (name, planes, keep, shape) in [
            ("desired-one", one.as_slice(), All, Shape::Right),
            ("desired-all", xy.as_slice(), All, Shape::All),
            ("desired-any", xy.as_slice(), Any, Shape::Any),
            ("desired-three", xyz.as_slice(), All, Shape::Three),
            (
                "desired-boundary",
                xyz_boundary.as_slice(),
                All,
                Shape::Three,
            ),
            ("desired-reversed", reverse.as_slice(), All, Shape::All),
            ("desired-scaled", scaled.as_slice(), All, Shape::All),
            (
                "desired-coplanar",
                included_plane.as_slice(),
                All,
                Shape::All,
            ),
            (
                "desired-idempotent",
                repeated_plane.as_slice(),
                All,
                Shape::All,
            ),
            ("desired-six", exact_six.as_slice(), All, Shape::All),
            (
                "desired-reject-all",
                reject_all.as_slice(),
                All,
                Shape::Empty,
            ),
            (
                "desired-reject-any",
                reject_any.as_slice(),
                Any,
                Shape::Empty,
            ),
        ] {
            let target = render(&full, &[volume(s::DRAW, planes, keep)], worker);
            s::check_chart(&target, shape, false, false);
            // Manual triangle intentionally has no diagonal center boundary;
            // both explicit plane constants select its exact same 36 pixels.
            s::exact(
                &target,
                &s::ordinary(&s::chart(shape, false, false), worker),
            );
            if name == "desired-one" {
                s::exact(&target, &s::single(&full, s::DRAW, false, worker));
            }
            saved(name, worker, &target);
        }
        assert_eq!(
            full.pick_pixel([20, 24], s::SIZE)
                .unwrap()
                .map(|hit| (hit.draw, hit.depth)),
            pick_before
        );

        let sf = s::chart(Shape::Full, false, true);
        let target = render(&sf, &[volume(s::DRAW, &shifted, All)], worker);
        s::check_chart(&target, Shape::All, false, true);
        s::exact(
            &target,
            &s::ordinary(&s::chart(Shape::All, false, true), worker),
        );
        saved("desired-shifted", worker, &target);

        let sel = s::chart(Shape::Full, true, false);
        let target = render(&sel, &[volume(s::DRAW, &xy, All)], worker);
        s::check_chart(&target, Shape::All, true, false);
        s::exact(
            &target,
            &s::ordinary(&s::chart(Shape::All, true, false), worker),
        );
        saved("desired-selected", worker, &target);

        let vf = s::varying_frame();
        let prior = s::ordinary(&vf, worker);
        for (name, keep, shape) in [
            ("desired-varying-all", All, Shape::All),
            ("desired-varying-any", Any, Shape::Any),
        ] {
            let target = render(&vf, &[volume(s::VARYING_DRAW, &xy, keep)], worker);
            s::check_varying(&target, &prior, shape);
            saved(name, worker, &target);
        }

        // Valid first bindings are deliberately paired with later invalid
        // entries. Admission must be complete before either attachment changes.
        let seven = [x; 7];
        reject(
            "invalid-empty",
            &full,
            &[volume(s::DRAW, &[], All)],
            E::PlaneCount {
                draw_index: s::DRAW,
                count: 0,
            },
            worker,
        );
        reject(
            "invalid-seven",
            &full,
            &[volume(s::DRAW, &seven, All)],
            E::PlaneCount {
                draw_index: s::DRAW,
                count: 7,
            },
            worker,
        );
        reject(
            "invalid-duplicate",
            &full,
            &[volume(s::DRAW, &xy, All), volume(s::DRAW, &reverse, Any)],
            E::DuplicateDraw {
                draw_index: s::DRAW,
            },
            worker,
        );
        reject(
            "invalid-index",
            &full,
            &[volume(9, &xy, All)],
            E::InvalidDraw { draw_index: 9 },
            worker,
        );
        for (name, bad) in [
            ("invalid-zero", plane(Vec3::ZERO, 0.)),
            ("invalid-nan-normal", plane(Vec3::new(f32::NAN, 0., 0.), 0.)),
            (
                "invalid-infinite-normal",
                plane(Vec3::new(f32::INFINITY, 0., 0.), 0.),
            ),
            ("invalid-nan-constant", plane(Vec3::X, f32::NAN)),
            ("invalid-infinite-constant", plane(Vec3::X, f32::INFINITY)),
        ] {
            let bad_set = [x, bad];
            reject(
                name,
                &full,
                &[volume(s::DRAW, &bad_set, All)],
                E::InvalidPlane {
                    draw_index: s::DRAW,
                    plane_index: 1,
                },
                worker,
            );
        }
        for (name, topology, count) in [
            ("invalid-line", Topology::LineList, 2),
            ("invalid-point", Topology::PointList, 1),
        ] {
            let mut wrong = full.clone();
            let vertices = wrong.draws[s::DRAW].mesh.vertices()[..count].to_vec();
            wrong.draws[s::DRAW].mesh = Arc::new(
                MeshData::from_vertices_with_topology(
                    vertices,
                    (0..count as u32).collect(),
                    topology,
                )
                .unwrap(),
            );
            reject(
                name,
                &wrong,
                &[volume(s::DRAW, &xy, All)],
                E::UnsupportedTopology {
                    draw_index: s::DRAW,
                },
                worker,
            );
        }
        // Limit check must precede per-binding duplicate/traversal processing.
        let excess: Vec<_> = (0..257).map(|_| volume(s::DRAW, &xy, All)).collect();
        reject(
            "invalid-budget",
            &full,
            &excess,
            E::TooManyVolumes { count: 257 },
            worker,
        );
        let later = [y, plane(Vec3::ZERO, 0.)];
        reject(
            "invalid-valid-first",
            &full,
            &[volume(1, &xy, Any), volume(s::DRAW, &later, All)],
            E::InvalidPlane {
                draw_index: s::DRAW,
                plane_index: 1,
            },
            worker,
        );
    }
    println!("R76_SECTION_DESIRED_TERMINAL images=60 raw_buffers=120 denials=26");
}
