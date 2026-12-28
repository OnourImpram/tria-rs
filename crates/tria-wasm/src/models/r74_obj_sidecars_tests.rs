//! Desired raw static model adoption. Isolated declaration for the old E0599.
use super::r74_obj_sidecars_controls::*;
use super::*;

#[derive(Clone)]
struct Packed {
    names: Vec<u8>,
    no: Vec<u32>,
    data: Vec<u8>,
    bytes: Vec<u32>,
}
impl Packed {
    fn from(files: &[(&str, Vec<u8>)]) -> Self {
        let mut p = Self {
            names: Vec::new(),
            no: vec![0],
            data: Vec::new(),
            bytes: vec![0],
        };
        for (name, b) in files {
            p.names.extend(name.as_bytes());
            p.no.push(p.names.len() as u32);
            p.data.extend(b);
            p.bytes.push(p.data.len() as u32);
        }
        p
    }
}
fn load(e: &mut TriaEngine, source: &[u8], p: &Packed, name: &str) -> Result<u32> {
    e.load_obj(source, &p.names, &p.no, &p.data, &p.bytes, name)
}
fn find(e: &TriaEngine, root: u32, name: &str) -> u32 {
    let found = e.find_nodes(Some(name.into()), Some(root)).unwrap();
    assert_eq!(found.len(), 1);
    found[0]
}
#[test]
fn r74_obj_native_adopt_matches_direct_cpu_geometry_and_glb() {
    let files = sidecars();
    let (asset, requests) = direct(&files);
    analytic(&asset, &requests);
    let imported = Imported::from_asset_with_texture_budget(&asset, 64 << 20).unwrap();
    let mut e = engine(None);
    let mut packed = Packed::from(&files);
    let mut source = OBJ.as_bytes().to_vec();
    let light_ids = e.light_ids();
    let m = load(&mut e, &source, &packed, "Caller OBJ").unwrap();
    let root = e.model_root(m).unwrap();
    assert_eq!(e.node_name(root).unwrap(), "Caller OBJ");
    assert_eq!(e.model_material_names(m).unwrap(), ["Painted", "Plain"]);
    assert_eq!(e.model_warnings(m).unwrap(), imported.warnings);
    assert!(e.model_clips(m).unwrap().is_empty());
    assert!(e.model_durations(m).unwrap().is_empty());
    assert_eq!(e.light_ids(), light_ids);
    let model = e.models.get(m).unwrap();
    assert_eq!(model.source.geometries.len(), 3);
    assert_eq!(model.source.materials.len(), 2);
    assert_eq!(model.source.textures.len(), 3);
    for (i, name) in NAMES.into_iter().enumerate() {
        let id = find(&e, root, name);
        assert_eq!(e.node_parent(id).unwrap(), Some(root));
        let n = *e.nodes.get(id).unwrap();
        let live = e.stage.node_bindings(n)[0];
        let direct_n = imported.nodes[i].unwrap();
        let expected = imported.stage.node_bindings(direct_n)[0];
        assert_eq!(
            e.stage.meshes.get(live.mesh).unwrap().as_ref(),
            imported.stage.meshes.get(expected.mesh).unwrap().as_ref()
        );
        let actual = e.stage.materials.get(live.material).unwrap();
        let reference = imported.stage.materials.get(expected.material).unwrap();
        assert_eq!(actual.base_color, reference.base_color);
        assert_eq!(actual.emissive, reference.emissive);
        assert_eq!(actual.base_color_uv, reference.base_color_uv);
        assert_eq!(actual.emissive_uv, reference.emissive_uv);
        assert_eq!(actual.normal_uv, reference.normal_uv);
        if i == 0 {
            texture_data(actual);
        }
    }
    let mut reference = engine(Some(imported.stage));
    let expected = image(&mut reference);
    assert_eq!(image(&mut e), expected);
    let glb = e.export_scene_glb(false).unwrap();
    let direct_glb = reference.export_scene_glb(false).unwrap();
    let parsed = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
    let direct_parsed =
        load_gltf_with_sampler_filters(&direct_glb, Limits::default(), |_| None).unwrap();
    for name in NAMES {
        let mesh = |a: &Asset| {
            a.nodes
                .iter()
                .find(|n| n.name == name)
                .unwrap()
                .mesh
                .unwrap()
        };
        assert_eq!(
            parsed.asset().meshes[mesh(parsed.asset())].primitives[0].mesh,
            direct_parsed.asset().meshes[mesh(direct_parsed.asset())].primitives[0].mesh
        );
    }
    let left = Imported::from_parsed_gltf(&parsed).unwrap();
    let right = Imported::from_parsed_gltf(&direct_parsed).unwrap();
    assert_eq!(
        image(&mut engine(Some(left.stage))),
        image(&mut engine(Some(right.stage)))
    );
    // No borrowed source or sidecar bytes retained after this synchronous call.
    source.fill(0);
    packed.data.fill(0);
    packed.names.fill(0);
    assert_eq!(image(&mut e), expected);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    println!(
        "R74_OBJ_NATIVE corrected=adopt rgba={:016x} depth_count={} textures=3 geometry=3 full_cpu=true glb=true owned=true",
        fingerprint(&expected.0),
        expected.1.iter().filter(|&&z| z < 1.).count()
    );
}
#[test]
fn r74_obj_native_transport_rejects_atomically() {
    let mut e = engine(None);
    let good = Packed::from(&sidecars());
    let baseline = state(&e);
    let mut bad = Vec::new();
    let mut p = good.clone();
    p.no[0] = 1;
    bad.push(p);
    let mut p = good.clone();
    p.no[1] = u32::MAX;
    bad.push(p);
    let mut p = good.clone();
    p.no.pop();
    bad.push(p);
    let mut p = good.clone();
    p.bytes[0] = 1;
    bad.push(p);
    let mut p = good.clone();
    p.bytes[1] = u32::MAX;
    bad.push(p);
    let mut p = good.clone();
    *p.bytes.last_mut().unwrap() -= 1;
    bad.push(p);
    let mut p = good.clone();
    p.names[0] = 0xff;
    bad.push(p);
    let mut p = good.clone();
    p.names[0] = 0;
    bad.push(p);
    bad.push(Packed::from(&[("same", vec![1]), ("same", vec![2])]));
    bad.push(Packed::from(&[("", vec![0])]));
    let names: Vec<String> = (0..257).map(|i| format!("key{i}")).collect();
    let entries: Vec<_> = names.iter().map(|s| (s.as_str(), Vec::new())).collect();
    bad.push(Packed::from(&entries));
    let long = "x".repeat(4097);
    bad.push(Packed::from(&[(long.as_str(), vec![])]));
    let aggregate: Vec<String> = (0..17)
        .map(|i| format!("{i:02}{}", "q".repeat(4094)))
        .collect();
    let entries: Vec<_> = aggregate.iter().map(|s| (s.as_str(), Vec::new())).collect();
    bad.push(Packed::from(&entries));
    let mut missing = sidecars();
    missing.retain(|(n, _)| *n != "./tile image.tga");
    bad.push(Packed::from(&missing));
    let mut invalid = sidecars();
    invalid[0].1 = vec![0xff];
    bad.push(Packed::from(&invalid));
    for (i, p) in bad.iter().enumerate() {
        assert!(
            load(&mut e, OBJ.as_bytes(), p, "bad").is_err(),
            "invalid packed case {i}"
        );
        assert_eq!(state(&e), baseline);
    }
    for source in [&[0xff][..], b"v 0 0 0\np 2\n".as_slice(), b"".as_slice()] {
        assert!(load(&mut e, source, &good, "bad").is_err());
        assert_eq!(state(&e), baseline);
    }
    let over = vec![b' '; (16 << 20) + 1];
    assert!(load(&mut e, &over, &good, "bad").is_err());
    assert_eq!(state(&e), baseline);
    let oversized = Packed::from(&[("unused", vec![0; (32 << 20) + 1])]);
    assert!(load(&mut e, OBJ.as_bytes(), &oversized, "bad").is_err());
    assert_eq!(state(&e), baseline);
    // Empty supplied bytes differ from absent bytes, even with zero payload.
    let point = b"mtllib empty.mtl\nv 0 0 0\np 1\n";
    let present = Packed::from(&[("empty.mtl", Vec::new())]);
    let m = load(&mut e, point, &present, "empty").unwrap();
    assert!(e.model_warnings(m).unwrap().is_empty());
    e.remove_node(e.model_root(m).unwrap()).unwrap();
    let absent = Packed::from(&[]);
    let m = load(&mut e, point, &absent, "absent").unwrap();
    assert_eq!(
        e.model_warnings(m).unwrap(),
        ["unresolved material library: empty.mtl"]
    );
    e.remove_node(e.model_root(m).unwrap()).unwrap();
    assert_eq!(state(&e), baseline);
    // Still able to adopt after every rejected document.
    let m = load(&mut e, OBJ.as_bytes(), &good, "ok").unwrap();
    assert!(e.model_root(m).is_ok());
    println!(
        "R74_OBJ_NATIVE corrected=denials packed=15 source=3 byte_caps=2 atomic=true empty_distinct=true after_valid=true"
    );
}
#[test]
fn r74_obj_native_model_retirement_preserves_external_references() {
    let mut e = engine(None);
    let initial = state(&e).0;
    let p = Packed::from(&sidecars());
    let m = load(&mut e, OBJ.as_bytes(), &p, "owned").unwrap();
    let root = e.model_root(m).unwrap();
    let plate = find(&e, root, "Plate");
    let g = e.node_geometries(plate).unwrap()[0];
    let mat = e.node_materials(plate).unwrap()[0];
    let ids = e.models.get(m).unwrap().source.textures.clone();
    let survivor = e
        .add_node("outside", None, Some(g), Some(mat), &TRS, true)
        .unwrap();
    e.remove_node(root).unwrap();
    assert!(e.model_root(m).is_err() && e.node_name(plate).is_err());
    assert_eq!(e.node_geometries(survivor).unwrap(), [g]);
    assert_eq!(e.node_materials(survivor).unwrap(), [mat]);
    for &id in &ids {
        assert_eq!(e.texture_size(id).unwrap(), [2, 2]);
        assert!(e.remove_texture(id).is_err());
    }
    e.remove_node(survivor).unwrap();
    e.remove_geometry(g).unwrap();
    e.remove_material(mat).unwrap();
    for id in ids {
        e.remove_texture(id).unwrap();
        assert!(e.texture_size(id).is_err());
    }
    assert_eq!(state(&e).0, initial);
    let again = load(&mut e, OBJ.as_bytes(), &p, "again").unwrap();
    assert_ne!(again, m);
    assert!(e.model_root(m).is_err());
    println!(
        "R74_OBJ_NATIVE corrected=lifetime external=true retired=true old_model_stale=true new_independent=true"
    );
}
