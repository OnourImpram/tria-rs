
#[test]
fn detached_light_current_pose_raw_sequence() {
    let mut pictures = Vec::new();
    for draw_before_detach in [false, true] {
        let mut e = engine();
        e.clear_sun();
        e.set_ambient(0., 0., 0.).unwrap();
        let material = e.set_material(None, "baseColor,roughness,metallic", &[1.,1.,1.,1.,1.,0.]).unwrap();
        let sphere = e.primitive_geometry("sphere").unwrap();
        e.add_node("sphere", None, Some(sphere), Some(material), &STILL, true).unwrap();
        let node = e.add_node("lamp", None, None, None, &at([0.,0.,3.]), true).unwrap();
        let id = e.add_light("point", &[0.,0.,0.,1.,1.,1.,10.,4.]).unwrap();
        e.attach_light(id, Some(node)).unwrap();
        let bright = e.render_cpu().unwrap();
        e.set_node_position(node, 10., 0., 3.).unwrap();
        if draw_before_detach { e.render_cpu().unwrap(); }
        // Prior SDK's omitted-field base reads stored, not current, values.
        let values = e.light_values(id).unwrap();
        e.set_light(id, &values).unwrap();
        e.attach_light(id, None).unwrap();
        e.remove_node(node).unwrap();
        let doc = SceneDocument::from_json(&e.export_scene_json().unwrap()).unwrap();
        assert_eq!(doc.points[0].position, Vec3::new(10.,0.,3.));
        assert_eq!(e.light_ids(), [id]);
        let dark = e.render_cpu().unwrap();
        assert!(dark != bright);
        pictures.push(dark);
    }
    assert!(pictures[0] == pictures[1], "draw ordering must not change the detached light");
}
