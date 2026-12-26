//! Independent static attachment oracle using the already-supported Stage bindings.
use super::*;
use tria::render::{ColorSpace, Texture};

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const STILL: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];
pub(super) const RED: [u8; 4] = [255, 0, 0, 255];
pub(super) const GREEN: [u8; 4] = [0, 255, 0, 255];
pub(super) const BLACK: [u8; 4] = [0, 0, 0, 255];

pub(super) fn triangle(e: &mut TriaEngine, x: f32, y: f32, secondary: bool) -> u32 {
    e.create_geometry(
        vec![
            x - 0.25,
            y - 0.1875,
            0.,
            x + 0.25,
            y - 0.1875,
            0.,
            x,
            y + 0.25,
            0.,
        ],
        None,
        None,
        Some(vec![0.25, 0.75, 0.75, 0.75, 0.5, 0.25]),
        secondary.then(|| [0.75, 0.25].repeat(3)),
        None,
        None,
        None,
    )
    .unwrap()
}
pub(super) fn material(e: &mut TriaEngine, rgb: [f64; 3]) -> u32 {
    e.set_material(None, "unlit,baseColor", &[1., rgb[0], rgb[1], rgb[2], 1.])
        .unwrap()
}
pub(super) fn node(
    e: &mut TriaEngine,
    name: &str,
    g: Option<u32>,
    m: Option<u32>,
    parent: Option<u32>,
    y: f32,
    visible: bool,
) -> u32 {
    let mut trs = STILL;
    trs[1] = y;
    e.add_node(name, parent, g, m, &trs, visible).unwrap()
}
pub(super) fn bind(e: &mut TriaEngine, n: u32, geometry: u32, material: u32) {
    e.stage
        .attach(
            *e.nodes.get(n).unwrap(),
            e.geometries.get(geometry).unwrap().handle,
            *e.materials.get(material).unwrap(),
        )
        .unwrap();
}

pub(super) struct Fixture {
    pub e: TriaEngine,
    pub group: u32,
    pub panel: u32,
    pub peer: u32,
    pub left: u32,
    pub right: u32,
    pub moved: u32,
    pub red: u32,
    pub green: u32,
}
pub(super) fn fixture(replaced: bool) -> Fixture {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let left = triangle(&mut e, -1., 0., false);
    let right = triangle(&mut e, 1., 0., false);
    let moved = triangle(&mut e, 1., 0.5, false);
    let red = material(&mut e, [1., 0., 0.]);
    let green = material(&mut e, [0., 1., 0.]);
    let group = node(&mut e, "group", None, None, None, 0., true);
    let panel = node(
        &mut e,
        "panel",
        Some(left),
        Some(red),
        Some(group),
        -0.75,
        true,
    );
    let peer = node(
        &mut e,
        "peer",
        Some(left),
        Some(red),
        Some(group),
        0.75,
        true,
    );
    bind(&mut e, panel, if replaced { moved } else { right }, green);
    bind(&mut e, peer, right, green);
    let n = *e.nodes.get(panel).unwrap();
    let mut parts = e.stage.node_bindings(n).to_vec();
    parts[0].layer_mask = 1;
    parts[1].layer_mask = 2;
    e.stage.restore_node_bindings(n, parts).unwrap();
    e.set_node_draw_layer_mask(peer, 1).unwrap();
    e.set_active_draw_layer_mask(3);
    e.set_node_shadows(panel, Some(false), Some(true)).unwrap();
    Fixture {
        e,
        group,
        panel,
        peer,
        left,
        right,
        moved,
        red,
        green,
    }
}
pub(super) fn parts(f: &Fixture, id: u32) -> Vec<NodeBinding> {
    f.e.stage
        .node_bindings(*f.e.nodes.get(id).unwrap())
        .to_vec()
}
pub(super) fn pixel(bytes: &[u8], x: usize, y: usize) -> [u8; 4] {
    let n = (y * W as usize + x) * 4;
    bytes[n..n + 4].try_into().unwrap()
}
pub(super) fn image(f: &mut Fixture, moved: bool) -> Vec<u8> {
    let bytes = f.e.render_cpu().unwrap();
    assert_eq!(bytes.len(), W as usize * H as usize * 4);
    let points = [
        (24, 54, RED, Some(f.panel)),
        (
            72,
            54,
            if moved { BLACK } else { GREEN },
            if moved { None } else { Some(f.panel) },
        ),
        (
            72,
            42,
            if moved { GREEN } else { BLACK },
            if moved { Some(f.panel) } else { None },
        ),
        (24, 18, RED, Some(f.peer)),
        (72, 18, GREEN, Some(f.peer)),
    ];
    for (x, y, color, owner) in points {
        assert_eq!(pixel(&bytes, x, y), color, "{x},{y}");
        let hit = f.e.pick_pixel(x as u32, y as u32).unwrap();
        assert_eq!(hit.first().copied(), owner.map(f64::from), "{x},{y}");
    }
    assert_eq!(
        f.e.world_bounds(Some(f.panel)).unwrap(),
        if moved {
            vec![-1.25, -0.9375, 0., 1.25, 0., 0.]
        } else {
            vec![-1.25, -0.9375, 0., 1.25, -0.5, 0.]
        }
    );
    assert_eq!(
        f.e.world_bounds(Some(f.peer)).unwrap(),
        vec![-1.25, 0.5625, 0., 1.25, 1., 0.]
    );
    bytes
}
pub(super) fn secondary_node(e: &mut TriaEngine) -> (u32, u32) {
    let t = e.textures.insert(std::sync::Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_secondary_uv(true),
    ));
    let m = e
        .set_material(None, "unlit,occlusionTexture", &[1., f64::from(t)])
        .unwrap();
    let g = triangle(e, 0., 0., true);
    let no_secondary = triangle(e, 0., 0., false);
    let mesh = e.geometries.get(no_secondary).unwrap().handle;
    assert!(
        e.stage
            .materials
            .get(*e.materials.get(m).unwrap())
            .unwrap()
            .validate_secondary_uv(e.stage.meshes.get(mesh).unwrap())
            .is_err()
    );
    let n = node(e, "complementary uv", Some(g), Some(m), None, 0., false);
    (n, no_secondary)
}

#[test]
fn r75_geometry_at_native_existing_controls() {
    let mut f = fixture(false);
    let before = image(&mut f, false);
    let mut expected = fixture(true);
    let expected_image = image(&mut expected, true);
    assert_ne!(before, expected_image);
    let panel = parts(&f, f.panel);
    let peer = parts(&f, f.peer);
    let mut replacement = panel.clone();
    replacement[1].mesh = f.e.geometries.get(f.moved).unwrap().handle;
    f.e.stage
        .restore_node_bindings(*f.e.nodes.get(f.panel).unwrap(), replacement)
        .unwrap();
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), [f.left, f.moved]);
    assert_eq!(f.e.node_materials(f.panel).unwrap(), [f.red, f.green]);
    assert_eq!(f.e.node_draw_layer_masks(f.panel).unwrap(), [1, 2]);
    assert_eq!(parts(&f, f.peer), peer);
    assert_eq!(image(&mut f, true), expected_image);
    f.e.stage
        .restore_node_bindings(*f.e.nodes.get(f.panel).unwrap(), panel.clone())
        .unwrap();
    f.e.set_node_material_at(f.panel, 1, f.red).unwrap();
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), [f.left, f.right]);
    f.e.set_node_material_at(f.panel, 1, f.green).unwrap();
    assert_eq!(parts(&f, f.panel), panel);
    assert_eq!(image(&mut f, false), before);
    assert!(f.e.remove_geometry(f.right).is_err());
    // Legacy replacement intentionally collapses the parts and resets their masks.
    f.e.set_node_mesh(f.panel, f.moved, f.green).unwrap();
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), [f.moved]);
    assert_eq!(f.e.node_materials(f.panel).unwrap(), [f.green]);
    assert_eq!(f.e.node_draw_layer_masks(f.panel).unwrap(), [u32::MAX]);
    assert_eq!(parts(&f, f.peer), peer);
    let _ = secondary_node(&mut f.e);
    println!(
        "R75_GEOMETRY_AT native_control=true independent_stage=true full_rgba=true exact_picks_bounds=true legacy_whole_mesh=true legacy_material_at=true peer_resource=true complementary_uv_validator=true"
    );
}
