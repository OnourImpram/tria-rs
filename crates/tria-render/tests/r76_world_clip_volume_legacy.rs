//! Old one-plane semantics and independent authored multi-plane geometry.
mod r76_section_volume_support;
use r76_section_volume_support as s;
use s::Shape;
use tria_render::CpuWorldClipError;

fn saved(name: &str, worker: usize, target: &tria_render::SoftwareFramebuffer) {
    s::record(name, worker, target);
    println!("R76_SECTION_LEGACY case={name} workers={worker} attachments=exact");
}

#[test]
fn r76_legacy_single_plane_and_authored_volume_references() {
    for worker in [1, 4] {
        for shape in [
            Shape::Full,
            Shape::Right,
            Shape::All,
            Shape::Any,
            Shape::Three,
            Shape::Empty,
        ] {
            let manual = s::ordinary(&s::chart(shape, false, false), worker);
            s::check_chart(&manual, shape, false, false);
            saved(
                &format!("legacy-{}-ref", s::shape_name(shape)),
                worker,
                &manual,
            );
        }
        let full = s::chart(Shape::Full, false, false);
        assert_eq!(
            full.pick_pixel([20, 24], s::SIZE)
                .unwrap()
                .map(|hit| (hit.draw, hit.depth)),
            Some((s::DRAW, 0.25))
        );
        let single = s::single(&full, s::DRAW, false, worker);
        s::check_chart(&single, Shape::Right, false, false);
        s::exact(
            &single,
            &s::ordinary(&s::chart(Shape::Right, false, false), worker),
        );
        saved("legacy-single", worker, &single);

        for shape in [Shape::Right, Shape::All] {
            let target = s::ordinary(&s::chart(shape, true, false), worker);
            s::check_chart(&target, shape, true, false);
            saved(
                &format!("legacy-selected-{}-ref", s::shape_name(shape)),
                worker,
                &target,
            );
        }
        let sel = s::single(&s::chart(Shape::Full, true, false), s::DRAW, false, worker);
        s::check_chart(&sel, Shape::Right, true, false);
        s::exact(
            &sel,
            &s::ordinary(&s::chart(Shape::Right, true, false), worker),
        );
        saved("legacy-selected-single", worker, &sel);

        let shifted = s::ordinary(&s::chart(Shape::All, false, true), worker);
        s::check_chart(&shifted, Shape::All, false, true);
        saved("legacy-shifted-all-ref", worker, &shifted);
        let shifted_single = s::single(&s::chart(Shape::Full, false, true), s::DRAW, true, worker);
        s::check_chart(&shifted_single, Shape::Right, false, true);
        saved("legacy-shifted-single", worker, &shifted_single);

        let vf = s::varying_frame();
        let old = s::ordinary(&vf, worker);
        s::check_varying(&old, &old, Shape::Full);
        saved("legacy-varying-full", worker, &old);
        let cut = s::single(&vf, s::VARYING_DRAW, false, worker);
        s::check_varying(&cut, &old, Shape::Right);
        saved("legacy-varying-single", worker, &cut);

        let mut target = s::sentinel();
        let plane = s::old_plane(s::DRAW, false);
        assert_eq!(
            target
                .render_with_world_clipping(&full, &[plane, plane], worker)
                .unwrap_err(),
            CpuWorldClipError::DuplicateDraw {
                draw_index: s::DRAW
            }
        );
        s::unchanged(&target);
        saved("legacy-duplicate", worker, &target);
        println!("R76_SECTION_LEGACY_DUPLICATE workers={worker} typed=DuplicateDraw atomic=exact");
    }
    println!("R76_SECTION_LEGACY_TERMINAL images=30 raw_buffers=60");
}
