//! Desired raw ABI tests, compiled only after separate old native controls run.
use super::r69_stl_controls::*;
use super::*;
use tria::geometry::parse_stl;

const CAP: usize = 8 * 1024 * 1024;

fn import(engine: &mut TriaEngine, bytes: &[u8]) -> Result<u32> {
    engine.import_stl(bytes)
}

#[test]
fn r69_stl_raw_literal_streams_resource_ownership() {
    let mut e = owner();
    let before = state(&e);
    let data = binary("complete");
    let id = import(&mut e, &data).unwrap();
    let second = import(&mut e, &data).unwrap();
    let after = state(&e);
    assert_eq!((after.0, after.1), (before.0 + 2, before.1 + 2));
    assert_eq!(
        (after.2, after.3, after.4, &after.5),
        (before.2, before.3, before.4, &before.5)
    );
    assert_ne!(id, second);
    assert_ne!(
        e.geometries.get(id).unwrap().handle,
        e.geometries.get(second).unwrap().handle
    );
    assert!(!e.geometries.get(id).unwrap().smooth);
    assert!(!e.geometries.get(second).unwrap().smooth);
    let original = mesh(&e, id);
    assert_eq!(original.as_ref(), &parse_stl(&data).unwrap());
    literal(&original, true);
    assert_eq!(mesh(&e, second).as_ref(), original.as_ref());

    let mut oracle = owner();
    let literal_id = direct(&mut oracle);
    bind(&mut oracle, literal_id);
    let expected = frame(&mut oracle);
    let node = bind(&mut e, id);
    assert_eq!(frame(&mut e), expected);
    let changed = COLORED_POS
        .into_iter()
        .flat_map(|p| [p[0] + 0.125, p[1], p[2]])
        .collect();
    e.update_geometry(
        second,
        Some(changed),
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
    let updated = mesh(&e, second);
    assert_ne!(updated.vertices(), original.vertices());
    for (v, old) in updated.vertices().iter().zip(original.vertices()) {
        assert_eq!(v.normal, old.normal);
        assert_eq!(v.uv, old.uv);
    }
    assert_eq!(updated.colors(), original.colors());
    assert_eq!(frame(&mut e), expected);
    assert!(e.remove_geometry(id).is_err());
    e.remove_geometry(second).unwrap();
    e.remove_node(node).unwrap();
    e.remove_geometry(id).unwrap();
    assert_eq!(e.geometries.len(), before.0);
    for bytes in [binary("none"), binary("partial"), ASCII.to_vec()] {
        let id = import(&mut e, &bytes).unwrap();
        assert_eq!(mesh(&e, id).as_ref(), &parse_stl(&bytes).unwrap());
        e.remove_geometry(id).unwrap();
    }
    println!(
        "R69_STL_NATIVE_DESIRED case=streams forms=4 literal=true parser_exact=true geometry_only=true rgba_depth_exact=true independent_update=true fixed_normals=true release=true"
    );
}

#[test]
fn r69_stl_raw_limits_and_atomic_denials() {
    let mut e = owner();
    let initial = direct(&mut e);
    let before = state(&e);
    let old_mesh = mesh(&e, initial);
    for (_, bad) in bad_files() {
        let want = parse_stl(&bad).unwrap_err().to_string();
        let error = import(&mut e, &bad).unwrap_err();
        assert_eq!(error.0, want);
        assert_eq!(state(&e), before);
        assert_eq!(mesh(&e, initial).as_ref(), old_mesh.as_ref());
    }
    // A padded tiny valid binary STL, never a gigantic facet count or vertex array.
    let mut padded = binary("complete");
    padded.resize(CAP, 0);
    let exact = import(&mut e, &padded).unwrap();
    assert_eq!(exact, initial + 1);
    literal(&mesh(&e, exact), true);
    let admitted = state(&e);
    padded.push(0);
    let error = import(&mut e, &padded).unwrap_err().0;
    assert!(error.contains("STL source byte limit"), "{error}");
    assert_eq!(state(&e), admitted);
    let next = import(&mut e, ASCII).unwrap();
    assert_eq!(next, exact + 1);
    assert_eq!(mesh(&e, next).as_ref(), &parse_stl(ASCII).unwrap());
    e.remove_geometry(next).unwrap();
    e.remove_geometry(exact).unwrap();
    assert_eq!(state(&e), before);
    println!(
        "R69_STL_NATIVE_DESIRED case=limits malformed=5 bytes_exact=8388608 one_over=true error_exact=true atomic=true no_id_consumed=true"
    );
}
