// Existing authored texture identities and material lifetime only. No prospective API.
use super::*;

pub(super) const SLOTS: &str =
    "texture,normalTexture,metallicRoughnessTexture,occlusionTexture,emissiveTexture,matcapTexture";
pub(super) const RED: [u8; 4] = [255, 0, 0, 255];
pub(super) const GREEN: [u8; 4] = [0, 255, 0, 255];
pub(super) const W: usize = 96;
pub(super) const H: usize = 72;
pub(super) const INITIAL: [[f64; 6]; 5] = [
    [0.; 6],
    [0.; 6],
    [0., -1., -1., -1., -1., -1.],
    [1., -1., -1., -1., -1., -1.],
    [2., -1., -1., -1., -1., -1.],
];

pub(super) fn image_id(e: &mut TriaEngine) -> u32 {
    e.create_texture_with_filter(1, 1, RED.to_vec(), "linear", "clamp", "clamp", "nearest")
        .unwrap()
}
pub(super) fn view(e: &TriaEngine, id: u32) -> Arc<Texture> {
    Arc::clone(e.textures.get(id).unwrap())
}
pub(super) fn material(e: &TriaEngine, id: u32) -> Arc<Material> {
    Arc::clone(
        e.stage
            .materials
            .get(*e.materials.get(id).unwrap())
            .unwrap(),
    )
}
pub(super) fn slots(e: &TriaEngine, id: u32) -> Vec<f64> {
    e.material_values(id, SLOTS).unwrap()
}
pub(super) fn raw_pixels(e: &TriaEngine, id: u32) -> Vec<u8> {
    e.texture_pixel_snapshot(id, 4).unwrap()
}
pub(super) struct Fixture {
    pub e: TriaEngine,
    pub a: u32,
    pub b: u32,
    pub hidden: u32,
}
pub(super) fn panel(e: &mut TriaEngine, g: u32, m: u32, name: &str, x: f32, visible: bool) -> u32 {
    e.add_node(
        name,
        None,
        Some(g),
        Some(m),
        &[x, 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        visible,
    )
    .unwrap()
}
pub(super) fn fixture() -> Fixture {
    let mut e = TriaEngine::new(W as u32, H as u32).unwrap();
    e.set_camera_with_up(
        &[0., 0., 8.],
        &[0.; 3],
        &[0., 1., 0.],
        std::f32::consts::FRAC_PI_2,
        0.25,
        32.,
    )
    .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let t = image_id(&mut e);
    let clone = e.clone_texture(t).unwrap();
    let other = image_id(&mut e);
    let unused = image_id(&mut e);
    assert_eq!([t, clone, other, unused], [0, 1, 2, 3]);
    let a = view(&e, t);
    let b = view(&e, clone);
    assert!(!Arc::ptr_eq(&a, &b));
    assert!(std::ptr::eq(a.rgba().as_ptr(), b.rgba().as_ptr()));
    assert!(!Arc::ptr_eq(&a, &view(&e, other)));
    let m0 = e.set_material(None, SLOTS, &[0.; 6]).unwrap();
    let m1 = e.clone_material(m0).unwrap();
    assert_ne!(e.materials.get(m0).unwrap(), e.materials.get(m1).unwrap());
    assert!(Arc::ptr_eq(&material(&e, m0), &material(&e, m1)));
    let m2 = e.set_material(None, "unlit,texture", &[1., 0.]).unwrap();
    let m3 = e.set_material(None, "unlit,texture", &[1., 1.]).unwrap();
    let removed = e.set_material(None, "", &[]).unwrap();
    let m5 = e.set_material(None, "texture", &[2.]).unwrap();
    assert_eq!([m0, m1, m2, m3, removed, m5], [0, 1, 2, 3, 4, 5]);
    e.remove_material(removed).unwrap();
    let g = e
        .create_geometry(
            vec![
                -1.25, -1.25, 0., 1.25, -1.25, 0., 1.25, 1.25, 0., -1.25, 1.25, 0.,
            ],
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            Some([0.5, 0.5].repeat(4)),
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let a = panel(&mut e, g, m2, "left", -4., true);
    let b = panel(&mut e, g, m2, "right", 4., true);
    let hidden = panel(&mut e, g, m3, "hidden", 0., false);
    assert_eq!([a, b, hidden], [0, 1, 2]);
    Fixture { e, a, b, hidden }
}
pub(super) fn material_ids(e: &TriaEngine) -> Vec<u32> {
    let mut ids = e.materials.iter().map(|(id, _)| id).collect::<Vec<_>>();
    ids.sort_unstable();
    ids
}
pub(super) fn assert_existing(e: &TriaEngine) {
    assert_eq!(material_ids(e), [0, 1, 2, 3, 5]);
    for (id, want) in [0, 1, 2, 3, 5].into_iter().zip(INITIAL) {
        assert_eq!(slots(e, id), want);
    }
    for (id, count) in [3, 1, 1, 0].into_iter().enumerate() {
        assert_eq!(e.texture_users(id as u32).unwrap(), count);
        assert_eq!(raw_pixels(e, id as u32), pixel_packet(RED, 1));
    }
    assert_eq!(e.node_materials(0).unwrap(), [2]);
    assert_eq!(e.node_materials(1).unwrap(), [2]);
    assert_eq!(e.node_materials(2).unwrap(), [3]);
    assert!(!e.node_visible(2).unwrap());
}
pub(super) fn pixel_packet(color: [u8; 4], space: u32) -> Vec<u8> {
    [1, 1, space, 2, 2, 1, 0_u32]
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .chain(color)
        .collect()
}
pub(super) fn expected(color: [u8; 4]) -> Vec<u8> {
    // Eye distance 8, fovY pi/2, h=72: 4.5 pixels/world.
    // Squares of half-span 1.25 cover pixel centers strictly within ±5.625.
    // Visible x centers 30 and 66, y center 36; no half-pixel boundary tie.
    let mut b = [0, 0, 0, 255].repeat(W * H);
    for left in [24, 60] {
        for y in 30..42 {
            for x in left..left + 12 {
                let i = (y * W + x) * 4;
                b[i..i + 4].copy_from_slice(&color);
            }
        }
    }
    b
}
pub(super) fn image(f: &mut Fixture, color: [u8; 4]) -> Vec<u8> {
    assert_eq!(
        f.e.pick_pixel(30, 36).unwrap().first().copied(),
        Some(f64::from(f.a))
    );
    assert_eq!(
        f.e.pick_pixel(66, 36).unwrap().first().copied(),
        Some(f64::from(f.b))
    );
    assert!(f.e.pick_pixel(48, 36).unwrap().is_empty());
    assert!(!f.e.node_visible(f.hidden).unwrap());
    let actual = f.e.render_cpu().unwrap();
    assert_eq!(actual, expected(color));
    actual
}
#[derive(Debug, PartialEq)]
pub(super) struct State {
    pub json: String,
    glb: Vec<u8>,
    telemetry: String,
    materials: Vec<Vec<f64>>,
    textures: Vec<Vec<u8>>,
}
pub(super) fn state(e: &TriaEngine) -> State {
    let m = material_ids(e).into_iter().map(|id| slots(e, id)).collect();
    let mut t = e.textures.iter().map(|(id, _)| id).collect::<Vec<_>>();
    t.sort_unstable();
    State {
        json: e.export_scene_json().unwrap(),
        glb: e.export_scene_glb(false).unwrap(),
        telemetry: e.telemetry_json(),
        materials: m,
        textures: t.into_iter().map(|id| raw_pixels(e, id)).collect(),
    }
}
pub(super) fn rebind(e: &mut TriaEngine) {
    assert_eq!(
        e.set_material(
            Some(1),
            "texture,normalTexture,occlusionTexture",
            &[1., -1., -1.]
        )
        .unwrap(),
        1
    );
    assert_eq!(slots(e, 1), [1., -1., 0., -1., 0., 0.]);
}
pub(super) fn release_data(e: &mut TriaEngine) {
    e.set_material(
        Some(1),
        "metallicRoughnessTexture,emissiveTexture,matcapTexture",
        &[-1.; 3],
    )
    .unwrap();
    assert_eq!(slots(e, 1), [1., -1., -1., -1., -1., -1.]);
}
#[test]
fn r94_texture_material_uses_native_existing_lifetime_controls() {
    let mut f = fixture();
    assert_existing(&f.e);
    let before = image(&mut f, RED);
    let s = state(&f.e);
    let a = view(&f.e, 0);
    let m = material(&f.e, 0);
    assert_eq!(
        f.e.remove_texture(0).unwrap_err().0,
        "texture 0 is still used by 3 materials, so remove or change those first"
    );
    assert!(
        f.e.set_texture_color_space(0, "srgb")
            .unwrap_err()
            .0
            .contains("must stay linear")
    );
    assert_eq!(state(&f.e), s);
    assert!(Arc::ptr_eq(&a, &view(&f.e, 0)) && Arc::ptr_eq(&m, &material(&f.e, 0)));
    println!(
        "R94_TEXTURE_USES_NATIVE CONTROL_SLOTS {:?}",
        INITIAL.map(|x| x.map(|v| v as i32))
    );
    println!("R94_TEXTURE_USES_NATIVE CONTROL_RGBA {before:?}");
    rebind(&mut f.e);
    assert_eq!(f.e.texture_users(0).unwrap(), 3);
    assert_eq!(f.e.texture_users(1).unwrap(), 2);
    f.e.remove_material(0).unwrap();
    assert_eq!(f.e.texture_users(0).unwrap(), 2);
    let peer = view(&f.e, 1);
    f.e.update_texture(0, 1, 1, GREEN.to_vec()).unwrap();
    assert_eq!(raw_pixels(&f.e, 0), pixel_packet(GREEN, 1));
    assert!(Arc::ptr_eq(&peer, &view(&f.e, 1)));
    assert_eq!(raw_pixels(&f.e, 1), pixel_packet(RED, 1));
    assert_eq!(image(&mut f, GREEN), expected(GREEN));
    release_data(&mut f.e);
    f.e.set_texture_color_space(0, "srgb").unwrap();
    assert_eq!(f.e.texture_users(0).unwrap(), 1);
    assert_eq!(raw_pixels(&f.e, 0), pixel_packet(GREEN, 0));
    assert!(f.e.remove_texture(0).is_err());
    f.e.remove_node(f.a).unwrap();
    f.e.remove_node(f.b).unwrap();
    f.e.remove_material(2).unwrap();
    f.e.remove_texture(0).unwrap();
    assert!(f.e.texture_size(0).is_err());
    assert_eq!(image_id(&mut f.e), 4);
    println!(
        "R94_TEXTURE_USES_NATIVE CONTROL six_slots=true sparse_ids=true unbound_and_hidden=true multi_node_one_material=true outer_arc_not_texels=true old_remove_and_retag=true old_rebind_release=true exact_rgba=true no_query_mutation=true"
    );
}
