//! R113 authored glTF 2.0.1 retained base tangent handedness and literal round trips.
#![cfg(feature = "assets")]

use assets::{Asset, AssetError, Limits};
use tria::{
    ImportError, Imported, assets,
    export::GlbExport,
    prelude::{Material, Stage},
};

const CORPUS: &str = include_str!("r113-tangent-handedness.tsv");
const REQUIRED: &str = "R113_TANGENT_SIGN_REQUIRED";

struct Row<'a> {
    name: &'a str,
    group: &'a str,
    desired: &'a str,
    old: &'a str,
    exported: &'a str,
    morph: bool,
    json: Vec<u8>,
    bin: Vec<u8>,
    glb: Vec<u8>,
}

fn unhex(s: &str) -> Vec<u8> {
    let (pairs, tail) = s.as_bytes().as_chunks::<2>();
    assert!(tail.is_empty());
    pairs
        .iter()
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}

fn rows() -> Vec<Row<'static>> {
    let mut lines = CORPUS.lines();
    assert_eq!(
        lines.next().unwrap(),
        "case\tgroup\tdesired\told\texport\tmorph\tjson\tbin\tglb"
    );
    let out: Vec<_> = lines
        .map(|line| {
            let words: Vec<_> = line.split('\t').collect();
            let [name, group, desired, old, exported, morph, json, bin, glb] = words.as_slice()
            else {
                panic!("literal row arity");
            };
            Row {
                name,
                group,
                desired,
                old,
                exported,
                morph: *morph == "morph",
                json: unhex(json),
                bin: unhex(bin),
                glb: unhex(glb),
            }
        })
        .collect();
    assert_eq!(out.len(), 37);
    out
}

fn fnv(data: &[u8]) -> u64 {
    data.iter().fold(0xcbf29ce484222325_u64, |h, b| {
        (h ^ u64::from(*b)).wrapping_mul(0x100000001b3)
    })
}

fn mesh_w(asset: &Asset, morph: bool) -> String {
    assert_eq!(asset.meshes.len(), 1);
    let primitive = &asset.meshes[0].primitives[0];
    assert_eq!(primitive.mesh.vertices().len(), 3);
    let mesh = &primitive.mesh;
    if morph {
        assert_eq!(mesh.morph_targets().len(), 1);
        assert_eq!(mesh.morph_targets()[0].tangent_deltas, [[0., 0.25, 0.]; 3]);
    } else {
        assert!(mesh.morph_targets().is_empty());
    }
    let Some(tangents) = mesh.tangents() else {
        return "ok:-".into();
    };
    assert_eq!(tangents.len(), 3);
    let words: Vec<_> = tangents
        .iter()
        .map(|t| {
            assert_eq!(&t[..3], &[1., 0., 0.]);
            format!("{:08x}", t[3].to_bits())
        })
        .collect();
    format!("ok:{}", words.join(","))
}

// Match the existing shape_key_reexport example: an authoring stage uses
// unbaked source primitives and authored node weights, not Imported's baked
// CPU-deformed render meshes. Preserve the exact original morph oracle.
fn authoring_roundtrip(asset: &Asset) {
    let instance = asset.instantiate().unwrap();
    let nodes = instance.nodes.clone();
    let mut stage = Stage::new(instance.scene);
    let material = stage.materials.insert(Material::default());
    for (id, index) in instance.bindings {
        let source = nodes.iter().position(|x| *x == Some(id)).unwrap();
        let mesh = &asset.meshes[index];
        for p in &mesh.primitives {
            let handle = stage.meshes.insert(p.mesh.clone());
            stage.attach(id, handle, material).unwrap();
        }
        let weights = asset.nodes[source]
            .weights
            .clone()
            .unwrap_or_else(|| mesh.weights.clone());
        assert_eq!(weights, [0.5]);
        stage.set_node_morph_weights(id, weights);
    }
    let wire = GlbExport::new(&stage).to_bytes().unwrap();
    let back = assets::load_glb(&wire).unwrap();
    assert_eq!(mesh_w(&back, true), "ok:bf800000,bf800000,bf800000");
    assert_eq!(back.nodes[0].weights.as_deref(), Some(&[0.5][..]));
}

// Imported immediately refreshes CPU-deformed mesh data: the .5 weight
// applies the .25 Y tangent delta, preserving W and discarding morph targets.
// Stage snapshot export then normalizes that already baked tangent direction.
fn baked_snapshot(imported: &Imported, reloaded: &Asset) -> String {
    let node = imported.nodes[0].unwrap();
    let bindings = imported.stage.node_bindings(node);
    assert_eq!(bindings.len(), 1);
    let mesh = imported.stage.meshes.get(bindings[0].mesh).unwrap();
    assert!(mesh.morph_targets().is_empty());
    assert_eq!(mesh.tangents().unwrap(), &[[1.0, 0.125, 0.0, -1.0]; 3]);
    assert_eq!(reloaded.meshes.len(), 1);
    let mesh = &reloaded.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.vertices().len(), 3);
    assert!(mesh.morph_targets().is_empty());
    let tangents = mesh.tangents().unwrap();
    assert_eq!(tangents.len(), 3);
    let denom = 65.0_f64.sqrt();
    let reference = [(8.0 / denom) as f32, (1.0 / denom) as f32];
    for t in tangents {
        assert!((t[0] - reference[0]).abs() <= 2e-7);
        assert!((t[1] - reference[1]).abs() <= 2e-7);
        assert_eq!(t[2].to_bits(), 0);
        assert_eq!(t[3].to_bits(), (-1.0_f32).to_bits());
    }
    "ok:bf800000,bf800000,bf800000".into()
}

fn asset_outcome(result: Result<Asset, AssetError>, morph: bool) -> String {
    match result {
        Ok(asset) => {
            let got = mesh_w(&asset, morph);
            if morph {
                authoring_roundtrip(&asset);
            }
            got
        }
        Err(AssetError::Invalid(reason)) => format!("deny:{reason}"),
        Err(other) => panic!("wrong typed asset failure: {other}"),
    }
}

fn facade_outcome(result: Result<Imported, ImportError>, morph: bool) -> String {
    match result {
        Ok(imported) => {
            let wire = GlbExport::new(&imported.stage).to_bytes().unwrap();
            let back = assets::load_glb(&wire).unwrap();
            if morph {
                baked_snapshot(&imported, &back)
            } else {
                mesh_w(&back, false)
            }
        }
        Err(ImportError::Asset(AssetError::Invalid(reason))) => format!("deny:{reason}"),
        Err(other) => panic!("wrong typed facade failure: {other}"),
    }
}

fn observe(row: &Row<'_>) -> (String, String) {
    let mut reads = 0;
    let parsed = assets::load_gltf_with(&row.json, Limits::default(), |uri| {
        assert_eq!(uri, "tangent.bin");
        reads += 1;
        Some(row.bin.as_slice())
    });
    assert_eq!(reads, 1, "{}", row.name);
    let a = asset_outcome(parsed, row.morph);
    assert_eq!(a, asset_outcome(assets::load_glb(&row.glb), row.morph));
    let mut facade_reads = 0;
    let facade = Imported::gltf(std::str::from_utf8(&row.json).unwrap(), |uri| {
        assert_eq!(uri, "tangent.bin");
        facade_reads += 1;
        Some(row.bin.clone())
    });
    assert_eq!(facade_reads, 1, "{}", row.name);
    let export = facade_outcome(facade, row.morph);
    assert_eq!(export, facade_outcome(Imported::glb(&row.glb), row.morph));
    assert!(a == row.desired || a == row.old, "{}: {a}", row.name);
    if a.starts_with("deny:") {
        assert_eq!(export, a, "{}", row.name);
    } else {
        assert_eq!(export, row.exported, "{}", row.name);
    }
    (a, export)
}

fn group(name: &str, count: usize) {
    let selected: Vec<_> = rows().into_iter().filter(|row| row.group == name).collect();
    assert_eq!(selected.len(), count);
    let mut divergences = 0;
    for row in selected {
        let (got, exported) = observe(&row);
        println!(
            "R113_TANGENT_NATIVE {}\t{}\t{}\t{:016x}\t{}\t{}",
            row.name,
            row.group,
            row.glb.len(),
            fnv(&row.glb),
            got,
            exported
        );
        divergences += usize::from(got != row.desired);
    }
    assert_eq!(divergences, 0, "{REQUIRED}");
}

#[test]
fn r113_tangent_handedness_controls() {
    group("healthy", 16);
}

#[test]
fn r113_tangent_handedness_prior_denials() {
    group("deny", 7);
}

#[test]
fn r113_tangent_handedness_required() {
    group("target", 14);
}
