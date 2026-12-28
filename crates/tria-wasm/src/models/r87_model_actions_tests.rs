//! Desired bounded owned model-action snapshot; old compilation isolates this module.
use super::r87_model_actions_controls::*;
use super::*;

fn query(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<f64>> {
    e.model_action_snapshot(id, cap)
}

#[test]
fn r87_model_actions_native_packet_and_owned() {
    let (mut e, m, n) = fixture();
    drive(&mut e, m, n, |e, m, name, words| {
        let prior = state(e);
        let count = u32::try_from(words.len() / 10).unwrap();
        let mut actual = query(e, m, count).unwrap();
        bits_eq(&actual, words);
        bits_eq(&query(e, m, 4096).unwrap(), words);
        if count > 0 {
            assert!(query(e, m, count - 1).is_err());
        }
        assert_eq!(state(e), prior);
        println!("R87_ACTION_NATIVE_PACKET {name} packet={actual:?}");
        actual.fill(123.);
        bits_eq(&query(e, m, count).unwrap(), words);
        assert_eq!(state(e), prior);
    });
    assert_eq!(e.render_cpu().unwrap(), literal());
    println!(
        "R87_ACTION_NATIVE corrected=packet all21=true exact10_words=true cap_before_output=true ownership=true no_state_change=true frame_exact=true"
    );
}

#[test]
fn r87_model_actions_native_invalid_and_stale() {
    let (mut e, m, n) = fixture();
    assert_eq!(query(&e, m, 0).unwrap(), Vec::<f64>::new());
    assert!(query(&e, m, 4097).is_err());
    e.play_clip_at(m, 0, "repeat", 0., 0.25, 0.).unwrap();
    e.play_clip_at(m, 1, "once", 0., 0.5, 1.).unwrap();
    let prior = state(&e);
    for cap in [0, 1, 4097, u32::MAX] {
        assert!(query(&e, m, cap).is_err());
        assert_eq!(state(&e), prior);
    }
    assert!(query(&e, u32::MAX, 4096).is_err());
    let original = e.models.get(m).unwrap().actions.clone();
    // Private malformed-state admissions only. Public playback has no such
    // writes. Each negative must return an error before indexing/serialization.
    for kind in 0..8 {
        let mut bad = original.clone();
        match kind {
            0 => bad[0].clip = usize::MAX,
            1 => bad[0].clip = bad[1].clip,
            2 => bad[0].time = f64::NAN,
            3 => bad[0].time = 2.5,
            4 => bad[0].speed = f32::INFINITY,
            5 => bad[0].weight = -0.25,
            6 => bad[0].weight = 1.25,
            7 => bad[0].goal = 0.5,
            _ => unreachable!(),
        }
        e.models.get_mut(m).unwrap().actions = bad;
        assert!(query(&e, m, 4096).is_err(), "{kind}");
        e.models.get_mut(m).unwrap().actions = original.clone();
        assert_eq!(state(&e), prior);
    }
    // Private valid individually bounded weights can exceed one in total.
    // Do not promise this state is reachable through the public fade API.
    let mut blended = original.clone();
    blended[0].weight = 0.75;
    blended[1].weight = 0.75;
    let pose = e
        .models
        .get(m)
        .unwrap()
        .sample_pose(&e.stage.scene, &blended)
        .unwrap();
    e.commit_pose(m, blended, pose).unwrap();
    assert_eq!(e.node_local_to_world(n, &[0.; 3]).unwrap(), [0.5, 0.5, 0.]);
    let prior = state(&e);
    let packet = query(&e, m, 2).unwrap();
    assert_eq!([packet[6], packet[16]], [0.75, 0.75]);
    assert_eq!(packet[6] + packet[16], 1.5);
    assert_eq!(state(&e), prior);
    let other = e.load_glb(&wire(), "other model", false).unwrap();
    assert!(query(&e, other, 0).unwrap().is_empty());
    e.remove_node(e.model_root(m).unwrap()).unwrap();
    assert!(query(&e, m, 4096).is_err());
    assert!(query(&e, other, 0).unwrap().is_empty());
    assert_eq!(e.render_cpu().unwrap(), literal());
    println!(
        "R87_ACTION_NATIVE corrected=denials private_invalid=8 caps=4 missing=true stale=true independent_model=true raw_weights_not_effective=true frame_exact=true"
    );
}
