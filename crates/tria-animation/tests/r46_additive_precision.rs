//! A represented tiny endpoint must survive cancellation of a much larger
//! captured rest vector when the overlay has full weight.

use tria_animation::{Clip, Interpolation, Layer, Mixer, Playback, Property, Sample, Track};
use tria_math::Vec3;
use tria_scene::{Node, Scene};

#[test]
fn full_weight_vector_overlay_retains_tiny_sample_across_extreme_rest() {
    let tiny = f32::from_bits(1);
    let max = f32::MAX;
    for sign in [-1.0, 1.0] {
        let mut scene = Scene::new();
        let mut node = Node::new("endpoint");
        node.transform_mut()
            .set_translation(Vec3::new(sign * max, -sign * max, 17.0));
        let id = scene.add_root(node).unwrap();
        let value = Vec3::new(sign * tiny, -sign * tiny, 17.0);
        let clip = Clip::new(
            "tiny",
            vec![Track::translation(id, vec![0.], vec![value], Interpolation::Step).unwrap()],
        )
        .unwrap();
        let mixer = Mixer::new(&scene, &[&clip]).unwrap();
        let layer = Layer {
            clip: &clip,
            time: 0.,
            playback: Playback::Once,
            weight: 1.,
        };
        let pose = mixer.sample_with_additive(&[], &[layer]).unwrap();
        let Some(Sample::Translation(actual)) = pose.get(id, Property::Translation) else {
            panic!("missing translation");
        };
        assert_eq!(
            actual.to_array().map(f32::to_bits),
            value.to_array().map(f32::to_bits)
        );
        mixer
            .apply_with_additive(&mut scene, &[], &[layer])
            .unwrap();
        assert_eq!(
            scene
                .node(id)
                .unwrap()
                .transform()
                .translation()
                .to_array()
                .map(f32::to_bits),
            value.to_array().map(f32::to_bits)
        );
    }
    println!("R46_ADDITIVE_RESIDUAL signed_min_subnormal=4 exact=4");
}
