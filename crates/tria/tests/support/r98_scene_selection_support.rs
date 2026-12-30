//! Shared immutable data and same-host exact static stage witness.
#[allow(dead_code)]
#[path = "r98_scene_selection_data.rs"]
mod data;
pub use data::*;
use tria::{
    Imported,
    assets::{self, Limits, ParsedGltf},
    export::GlbExport,
    prelude::*,
};

pub const SIZE: [u32; 2] = [64, 64];
pub fn parse(bytes: &[u8]) -> ParsedGltf {
    assets::load_gltf_with_sampler_filters(bytes, Limits::default(), |uri| {
        sidecar(uri).map(std::borrow::Cow::Owned)
    })
    .unwrap()
}
pub fn verify_asset(p: &ParsedGltf) {
    let a = p.asset();
    assert_eq!(a.default_scene, Some(1));
    assert_eq!(
        a.scenes.iter().map(|s| s.name.as_str()).collect::<Vec<_>>(),
        ["repeat", "repeat", ""]
    );
    for (i, s) in a.scenes.iter().enumerate() {
        assert_eq!(s.roots, ROOTS[i]);
    }
    assert_eq!(
        a.nodes.iter().map(|n| n.name.as_str()).collect::<Vec<_>>(),
        NAMES
    );
}
pub fn check_layout(i: &Imported, order: &[usize], roots: &[usize]) {
    let scene = &i.stage.scene;
    assert_eq!(i.nodes.len(), NAMES.len());
    assert_eq!(scene.len(), order.len());
    let got = scene.world_nodes().unwrap();
    assert_eq!(
        got.iter().map(|w| w.id).collect::<Vec<_>>(),
        order
            .iter()
            .map(|&s| i.nodes[s].unwrap())
            .collect::<Vec<_>>()
    );
    assert_eq!(
        scene.roots(),
        roots
            .iter()
            .map(|&s| i.nodes[s].unwrap())
            .collect::<Vec<_>>()
    );
    for (s, id) in i.nodes.iter().enumerate() {
        assert_eq!(id.is_some(), order.contains(&s));
        let Some(id) = *id else { continue };
        let n = scene.node(id).unwrap();
        assert_eq!(n.name(), NAMES[s]);
        assert_eq!(n.parent(), PARENTS[s].map(|p| i.nodes[p].unwrap()));
        assert_eq!(n.transform().translation().to_array(), LOCAL[s]);
        assert_eq!(&scene.world_matrix(id).unwrap().elements[12..15], &WORLD[s]);
        let binds = i.stage.node_bindings(id);
        assert_eq!(binds.len(), usize::from(MESH[s].is_some()));
        if let Some(mesh) = MESH[s] {
            let m = i.stage.meshes.get(binds[0].mesh).unwrap();
            assert_eq!(
                m.vertices()
                    .iter()
                    .map(|v| v.position.to_array())
                    .collect::<Vec<_>>(),
                POSITIONS
            );
            assert_eq!(
                m.vertices()
                    .iter()
                    .map(|v| v.normal.to_array())
                    .collect::<Vec<_>>(),
                NORMALS
            );
            assert_eq!(m.vertices().iter().map(|v| v.uv).collect::<Vec<_>>(), UV);
            assert_eq!(m.indices(), [0, 1, 2]);
            let material = i.stage.materials.get(binds[0].material).unwrap();
            assert!(material.unlit && !material.blend);
            assert_eq!(
                material.base_color,
                RGBA[mesh].map(|v| f32::from(v) / 255.0)
            );
            if mesh == 0 {
                assert_eq!(
                    material.texture.as_ref().unwrap().rgba(),
                    [255, 255, 255, 255]
                );
            }
        }
    }
    if let Some(shared) = i.nodes[2] {
        for s in [5, 6] {
            if let Some(other) = i.nodes[s] {
                let a = i.stage.node_bindings(shared)[0];
                let b = i.stage.node_bindings(other)[0];
                assert_eq!(a.mesh, b.mesh);
                assert_eq!(a.material, b.material);
            }
        }
    }
}
pub fn frame(i: &Imported) -> SoftwareFramebuffer {
    let mut f = i
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2.0, false)
        .unwrap();
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&f, 1).unwrap();
    im
}
pub fn compare(i: &Imported, ordinal: usize, label: &str) -> u64 {
    check_layout(i, ORDERS[ordinal], ROOTS[ordinal]);
    // Independent single authored scene wire from the separate oracle, not modifying the parsed Asset.
    let reference = Imported::glb(&glb(&format!("glb_ref{ordinal}"))).unwrap();
    check_layout(&reference, ORDERS[ordinal], ROOTS[ordinal]);
    let f = frame(i);
    let g = frame(&reference);
    assert_eq!(f.pixels(), g.pixels());
    assert_eq!(f.depth(), g.depth());
    for (s, mesh) in MESH.into_iter().enumerate() {
        let Some(mesh) = mesh else { continue };
        let [x, y, _] = WORLD[s];
        let px = ((x + 1.0) * 0.5 * SIZE[0] as f32) as usize;
        let py = ((1.0 - y) * 0.5 * SIZE[1] as f32) as usize;
        let at = py * SIZE[0] as usize + px;
        if ORDERS[ordinal].contains(&s) {
            assert_eq!(f.pixels()[at], RGBA[mesh]);
            assert!(f.depth()[at] < 1.0);
        } else {
            assert_eq!(f.pixels()[at], [0, 0, 0, 255]);
        }
    }
    // Exact same-host export, not official exporter or source-container parity.
    let a = GlbExport::new(&i.stage).to_bytes().unwrap();
    let b = GlbExport::new(&reference.stage).to_bytes().unwrap();
    assert_eq!(a, b);
    let pixels = f.pixels().as_flattened();
    let depth: Vec<u8> = f.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
    for (field, bytes) in [
        ("rgba", pixels),
        ("depth", depth.as_slice()),
        ("glb", a.as_slice()),
    ] {
        println!(
            "R98_SCENE_CORE_BYTES {label} {ordinal} {field} {}",
            hex(bytes)
        );
    }
    println!(
        "R98_SCENE_CORE {label} ordinal={ordinal} nodes={} rgba={:016x} depth={:016x} glb={:016x} bytes={}",
        i.stage.scene.len(),
        fnv(pixels),
        fnv(&depth),
        fnv(&a),
        a.len()
    );
    fnv(pixels)
}
