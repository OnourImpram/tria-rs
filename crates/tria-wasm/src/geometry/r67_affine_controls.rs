use super::*;
use std::sync::Arc;
use tria::math::Mat4;

pub(super) const SOURCE: [f32; 9] = [-0.5, -0.5, 0., 0.5, -0.5, 0., -0.5, 0.5, 0.5];
pub(super) const BAKED: [f32; 9] = [2., -0.25, -0.25, 0., -0.25, -0.25, 2., 0.25, 0.75];
pub(super) const REFLECT: [f32; 16] = [
    -2., 0., 0., 0., 0., 0.5, 0., 0., 0., 0., 2., 0., 1., 0., -0.25, 1.,
];
pub(super) const TRANSLATE: [f32; 16] = [
    1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0.5, 0.25, -0.5, 1.,
];
pub(super) const ROTATE: [f32; 16] = [
    0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
];
pub(super) const ROTATED: [f32; 9] = [0.5, -0.5, 0., 0.5, 0.5, 0., -0.5, -0.5, 0.5];
pub(super) const UV: [f32; 6] = [0.25, 0.75, 0.75, 0.25, 0.5, 0.5];
pub(super) const UV1: [f32; 6] = [0., 1., 1., 1., 0., 0.];
pub(super) const ORIGINAL_UV0: [[f32; 2]; 3] = [[0.125, 0.875], [0.875, 0.875], [0.125, 0.125]];
pub(super) const COLORS: [f32; 12] = [1., 0., 0., 1., 0., 1., 0., 0.75, 0., 0., 1., 0.5];

pub(super) fn literal_normal(reflected: bool) -> Vec3 {
    let factor = 1.0 / 5.0_f32.sqrt();
    if reflected {
        Vec3::new(0., -2. * factor, factor)
    } else {
        Vec3::new(0., -factor, 2. * factor)
    }
}
pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}
pub(super) fn mesh(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}
pub(super) fn replace(e: &mut TriaEngine, id: u32, m: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, m).is_some());
}
pub(super) fn authored(e: &mut TriaEngine, smooth: bool) -> u32 {
    let id = e
        .create_geometry(
            SOURCE.to_vec(),
            Some(vec![0, 1, 2]),
            (!smooth).then(|| literal_normal(false).to_array().repeat(3)),
            Some(UV.to_vec()),
            Some(UV1.to_vec()),
            Some(COLORS.to_vec()),
            Some([1., 0., 0., 1.].repeat(3)),
            None,
        )
        .unwrap();
    let mut src = mesh(e, id).as_ref().clone();
    src.set_source_uv0(Some(ORIGINAL_UV0.to_vec())).unwrap();
    replace(e, id, src);
    id
}
pub(super) fn same_streams(source: &MeshData, out: &MeshData) {
    assert_eq!(source.topology(), out.topology());
    assert_eq!(source.vertices().len(), out.vertices().len());
    for (a, b) in source.vertices().iter().zip(out.vertices()) {
        assert_eq!(a.uv, b.uv);
    }
    assert_eq!(source.uv1(), out.uv1());
    assert_eq!(source.source_uv0(), out.source_uv0());
    assert_eq!(source.colors(), out.colors());
    assert_eq!(source.joints(), out.joints());
    assert_eq!(source.weights(), out.weights());
    assert_eq!(source.morph_targets(), out.morph_targets());
}
pub(super) fn literal_bake(out: &MeshData) {
    assert_eq!(out.topology(), Topology::TriangleList);
    assert_eq!(out.vertices().len(), 3);
    assert_eq!(out.indices(), &[0, 2, 1]);
    for (v, p) in out.vertices().iter().zip(BAKED.as_chunks::<3>().0) {
        assert_eq!(v.position.to_array(), *p);
        assert!((v.normal - literal_normal(true)).length() < 2e-6);
    }
    assert_eq!(out.tangents().unwrap(), &[[-1., 0., 0., -1.]; 3]);
    let bounds = out.bounds().unwrap();
    assert_eq!(bounds.min().to_array(), [0., -0.25, -0.25]);
    assert_eq!(bounds.max().to_array(), [2., 0.25, 0.75]);
    let [a, b, c] = [0, 2, 1].map(|i| out.vertices()[i].position);
    assert!((b - a).cross(c - a).dot(literal_normal(true)) > 0.);
}
pub(super) fn literal_rotate(out: &MeshData) {
    assert_eq!(out.indices(), &[0, 1, 2]);
    let factor = 1.0 / 5.0_f32.sqrt();
    for (v, p) in out.vertices().iter().zip(ROTATED.as_chunks::<3>().0) {
        assert_eq!(v.position.to_array(), *p);
        assert!((v.normal - Vec3::new(factor, 0., 2. * factor)).length() < 2e-6);
    }
    assert_eq!(out.tangents().unwrap(), &[[0., 1., 0., 1.]; 3]);
}
#[test]
fn r67_affine_legacy_control() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false);
    let source = mesh(&e, a);
    let original = source.as_ref().clone();
    let baked = source.transformed(Mat4::from_cols(REFLECT)).unwrap();
    literal_bake(&baked);
    same_streams(&source, &baked);
    let translated = source.transformed(Mat4::from_cols(TRANSLATE)).unwrap();
    assert_eq!(translated.indices(), source.indices());
    for (v, p) in translated.vertices().iter().zip(SOURCE.as_chunks::<3>().0) {
        assert_eq!(v.position.to_array(), [p[0] + 0.5, p[1] + 0.25, p[2] - 0.5]);
        assert!((v.normal - literal_normal(false)).length() < 2e-6);
    }
    assert_eq!(translated.tangents(), source.tangents());
    same_streams(&source, &translated);
    let rotated = source.transformed(Mat4::from_cols(ROTATE)).unwrap();
    literal_rotate(&rotated);
    same_streams(&source, &rotated);
    let copy = e.clone_geometry(a).unwrap();
    let merged = e.merge_compatible_geometries(&[a], 3, 3).unwrap();
    assert_eq!(mesh(&e, copy).as_ref(), &original);
    assert_eq!(mesh(&e, merged).as_ref(), &original);
    e.remove_geometry(copy).unwrap();
    e.remove_geometry(merged).unwrap();
    assert_eq!(mesh(&e, a).as_ref(), &original);
    assert!(Arc::ptr_eq(&source, &mesh(&e, a)));
    println!(
        "R67_RAW_GEOMETRY_AFFINE_CONTROL native_literal=true reflection=true rotation=true normals_tangents=true all_streams=true hidden_uv0=true legacy_clone_merge=true source_exact=true"
    );
}
