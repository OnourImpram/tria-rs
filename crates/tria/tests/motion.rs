//! glTF to animated vertices to retained frame to display.
#![cfg(feature = "assets")]
use tria::prelude::*;
const RIBBON: &[u8] = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
fn snapshot(m: &Imported) -> Frame {
    m.stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap()
}
#[test]
fn glb_pose_morph_skin_and_retention() {
    let mut m = Imported::glb(RIBBON).unwrap();
    let original = snapshot(&m);
    assert_eq!(m.motion.clips().next(), Some(("Lift and billow", 1.)));
    for (sec, kind, t) in [
        (1., Playback::Once, 1.),
        (0.5, Playback::Once, 0.5),
        (-0.75, Playback::Repeat, 0.25),
        (2., Playback::PingPong, 0.),
    ] {
        m.motion.sample(&mut m.stage, 0, sec, kind).unwrap();
        let frame = snapshot(&m);
        let v = frame.draws[0].mesh.vertices();
        assert_eq!(v[0].position, Vec3::new(-1., -0.5, 0.));
        assert_eq!(v[4].position, Vec3::new(0., 0.5 + 0.5 * t, t));
        assert_eq!(v[5].position, Vec3::new(1., 0.5 + t, 0.));
        assert_eq!(original.draws[0].mesh.vertices()[4].position.z, 0.);
        let mut buf = SoftwareFramebuffer::new(80, 80).unwrap();
        buf.render(&frame).unwrap();
        assert!(buf.depth().iter().filter(|&&d| d < 1.).count() > 1000);
    }
}
#[test]
fn stale_skin_target_rolls_back_transform() {
    let mut m = Imported::glb(RIBBON).unwrap();
    let joint = m.nodes[3].unwrap();
    m.stage.scene.remove_subtree(m.nodes[1].unwrap()).unwrap();
    let initial = *m.stage.scene.node(joint).unwrap().transform();
    assert!(
        m.motion
            .sample(&mut m.stage, 0, 0.75, Playback::Once)
            .is_err()
    );
    assert_eq!(*m.stage.scene.node(joint).unwrap().transform(), initial);
    assert!(
        m.motion
            .sample(&mut m.stage, 9, 1., Playback::Once)
            .is_err()
    );
}
