//! Existing caller-owned packed OBJ must deny proper crossings before adoption.
use super::r74_obj_sidecars_controls::{
    OBJ, analytic, direct, engine, image, sidecars, state, texture_data,
};
use super::*;
use std::fmt::Write as _;

const BAD: &[u8] = b"v 0 0 0\nv 1 1 0\nv 0 1 0\nv 1 0 0\nv 2 3 0\nf 1 2 3 4 5\n";
const LATE: &[u8] = b"mtllib palette.mtl\no Before\nv 0 0 0\nv 2 0 0\nv 0 1 0\nusemtl Ink\nf 1 2 3\no Cross\nv 0 0 0\nv 1 1 0\nv 0 1 0\nv 1 0 0\nv 2 3 0\nvt 0 0\nvt 0.25 0.25\nvt 0.5 0.5\nvt 0.75 0.75\nvt 1 1\nvn 0 0 1\nf -5/-5/1 -4/-4/1 \\\n -3/-3/1 -2/-2/1 -1/-1/1\n";
const MTL: &[u8] = b"newmtl Ink\nKd 0.25 0.5 0.75\nmap_Kd ./tile name.tga\n";
const TGA: &[u8] = &[
    0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 24, 32, 16, 32, 64,
];
const ORDER: [u32; 9] = [4, 0, 1, 1, 2, 3, 1, 3, 4];

fn packed_load(
    e: &mut TriaEngine,
    source: &[u8],
    files: &[(&str, Vec<u8>)],
    name: &str,
) -> Result<u32> {
    let mut names = Vec::new();
    let mut no = vec![0];
    let mut data = Vec::new();
    let mut eo = vec![0];
    for (key, bytes) in files {
        names.extend(key.as_bytes());
        no.push(names.len() as u32);
        data.extend(bytes);
        eo.push(data.len() as u32);
    }
    e.load_obj(source, &names, &no, &data, &eo, name)
}

fn seeded() -> TriaEngine {
    let mut e = engine(None);
    let m = packed_load(&mut e, OBJ.as_bytes(), &sidecars(), "Retained").unwrap();
    let root = e.model_root(m).unwrap();
    assert_eq!(e.model_material_names(m).unwrap(), ["Painted", "Plain"]);
    let plate = e.find_nodes(Some("Plate".into()), Some(root)).unwrap()[0];
    let id = *e.nodes.get(plate).unwrap();
    let b = e.stage.node_bindings(id)[0];
    texture_data(e.stage.materials.get(b.material).unwrap());
    e
}

fn hex(bytes: &[u8]) -> String {
    let mut out = String::new();
    for b in bytes {
        write!(out, "{b:02x}").unwrap();
    }
    out
}

type Identity = (u32, u32, Vec<u32>, Vec<u32>, Vec<u32>);

fn next(e: &mut TriaEngine) -> Identity {
    let m = packed_load(e, OBJ.as_bytes(), &sidecars(), "Next").unwrap();
    let root = e.model_root(m).unwrap();
    let model = e.models.get(m).unwrap();
    (
        m,
        root,
        model.geometries.clone(),
        model.materials.clone(),
        model.textures.clone(),
    )
}

#[test]
fn r85_obj_raw_crossing_rejects_before_adoption() {
    let mut denied = 0;
    for (name, source, node_name, line) in [("plain", BAD, "OBJ", 6), ("late", LATE, "Cross", 20)] {
        let mut e = seeded();
        let mut reference = seeded();
        let before_image = image(&mut e);
        let before = state(&e);
        assert_eq!(image(&mut reference), before_image);
        assert_eq!(state(&reference), before);
        let files = [
            ("palette.mtl", MTL.to_vec()),
            ("./tile name.tga", TGA.to_vec()),
        ];
        match packed_load(&mut e, source, &files, "Bad") {
            Err(error) => {
                assert_eq!(
                    error.0,
                    format!("Wavefront line {line}: self-intersecting polygon")
                );
                assert_eq!(state(&e), before);
                assert_eq!(image(&mut e), before_image);
                let next_ids = next(&mut e);
                assert_eq!(next_ids, next(&mut reference));
                assert_eq!(state(&e), state(&reference));
                denied += 1;
                println!(
                    "R85_OBJ_RAW {name} outcome=denied line={line} atomic=true next_ids={next_ids:?} before_glb={}",
                    hex(&before.1)
                );
            }
            Ok(model) => {
                let root = e.model_root(model).unwrap();
                let nodes = e.find_nodes(Some(node_name.into()), Some(root)).unwrap();
                assert_eq!(nodes.len(), 1);
                let geometry = e.node_geometries(nodes[0]).unwrap();
                assert_eq!(geometry.len(), 1);
                let handle = e.geometries.get(geometry[0]).unwrap().handle;
                let m = e.stage.meshes.get(handle).unwrap();
                assert_eq!(m.indices(), &ORDER);
                assert_ne!(state(&e), before);
                println!(
                    "R85_OBJ_RAW {name} outcome=accepted model={model} root={root} node={} geometry={} indices={:?} before_glb={} after_glb={}",
                    nodes[0],
                    geometry[0],
                    m.indices(),
                    hex(&before.1),
                    hex(&state(&e).1)
                );
            }
        }
    }
    assert_eq!(denied, 2, "R85_OBJ_CROSSING_REQUIRED raw");
}

#[test]
fn r85_obj_raw_healthy_prior_sidecar_and_owner() {
    let files = sidecars();
    let (asset, requests) = direct(&files);
    analytic(&asset, &requests);
    let imported = Imported::from_asset_with_texture_budget(&asset, 64 << 20).unwrap();
    let mut e = engine(None);
    let mut source = OBJ.as_bytes().to_vec();
    let mut files = sidecars();
    let m = packed_load(&mut e, &source, &files, "Retained").unwrap();
    assert_eq!(e.model_material_names(m).unwrap(), ["Painted", "Plain"]);
    let mut reference = engine(Some(imported.stage));
    let frame = image(&mut e);
    assert_eq!(frame, image(&mut reference));
    let before = state(&e);
    source.fill(0);
    for (_, b) in &mut files {
        b.fill(0);
    }
    assert_eq!(image(&mut e), frame);
    assert_eq!(state(&e), before);
    // The exact existing valid sidecar control is independent of the new denial.
    println!(
        "R85_OBJ_RAW healthy sidecars=6 owned=true rgba={} glb={}",
        hex(&frame.0),
        hex(&before.1)
    );
}
