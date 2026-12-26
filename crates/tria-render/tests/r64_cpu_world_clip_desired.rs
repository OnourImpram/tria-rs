//! Proposed explicit additive native CPU triangle cutaway API.
mod r64_world_clip_support;
use r64_world_clip_support as support;
use std::sync::Arc;
use tria_geometry::{MeshData, Topology};
use tria_math::Vec3;
use tria_render::{CpuDrawClipPlane, CpuWorldClipError, Frame, SoftwareFramebuffer};

fn binding(request: support::Request) -> CpuDrawClipPlane {
    CpuDrawClipPlane {
        draw_index: request.draw_index,
        normal: request.normal,
        constant: request.constant,
    }
}
fn invoke(
    fb: &mut SoftwareFramebuffer,
    frame: &Frame,
    planes: &[CpuDrawClipPlane],
    workers: usize,
) -> Result<(), CpuWorldClipError> {
    fb.render_with_world_clipping(frame, planes, workers)
}
fn error_tag(e: CpuWorldClipError) -> (&'static str, usize) {
    match e {
        CpuWorldClipError::InvalidDraw { draw_index } => ("InvalidDraw", draw_index),
        CpuWorldClipError::DuplicateDraw { draw_index } => ("DuplicateDraw", draw_index),
        CpuWorldClipError::InvalidPlane { draw_index } => ("InvalidPlane", draw_index),
        CpuWorldClipError::UnsupportedTopology { draw_index } => {
            ("UnsupportedTopology", draw_index)
        }
        unexpected => panic!("unexpected world clipping error {unexpected:?}"),
    }
}
fn reject(name: &str, frame: &Frame, planes: &[CpuDrawClipPlane], reason: &str, draw: usize) {
    frame.validate().unwrap();
    let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
    fb.clear([11, 22, 33, 44], 0.375);
    let before = fb.clone();
    assert_eq!(
        error_tag(invoke(&mut fb, frame, planes, 4).unwrap_err()),
        (reason, draw),
        "{name}"
    );
    assert_eq!(fb, before, "{name} must preserve both planes");
    if let Some(dir) = std::env::var_os("TRIA_R64_WORLD_CLIP_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let b: Vec<u8> = fb.pixels().iter().flatten().copied().collect();
        let d: Vec<u8> = fb.depth().iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("invalid-{name}.rgba")), b).unwrap();
        std::fs::write(dir.join(format!("invalid-{name}.depth-f32le")), d).unwrap();
    }
    println!("R64_WORLD_CLIP_INVALID case={name} reason={reason} draw={draw} atomic=exact");
}
#[test]
fn r64_desired_world_cutaway_profile() {
    support::exercise(
        "desired",
        |frame, request, workers| {
            let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
            let planes: Vec<_> = request.into_iter().map(binding).collect();
            invoke(&mut fb, frame, &planes, workers).unwrap();
            fb
        },
        true,
    );
    let f = support::frame(support::CASES[0]);
    let r = support::request(support::CASES[0]).unwrap();
    let plane = || binding(r);
    let mut p = plane();
    p.draw_index = 99;
    reject("out-of-range", &f, &[p], "InvalidDraw", 99);
    reject("duplicate", &f, &[plane(), plane()], "DuplicateDraw", 2);
    for (name, normal, constant) in [
        ("zero-normal", Vec3::ZERO, 0.),
        ("nan-normal", Vec3::new(f32::NAN, 0., 0.), 0.),
        ("infinite-normal", Vec3::new(f32::INFINITY, 0., 0.), 0.),
        ("nan-constant", Vec3::X, f32::NAN),
        ("infinite-constant", Vec3::X, f32::INFINITY),
    ] {
        let mut p = plane();
        p.normal = normal;
        p.constant = constant;
        reject(name, &f, &[p], "InvalidPlane", 2);
    }
    for (name, topology, count) in [
        ("line-list", Topology::LineList, 2),
        ("point-list", Topology::PointList, 1),
    ] {
        let mut wrong = f.clone();
        let vertices = wrong.draws[2].mesh.vertices()[..count].to_vec();
        let indices = (0..count as u32).collect();
        wrong.draws[2].mesh =
            Arc::new(MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap());
        reject(name, &wrong, &[plane()], "UnsupportedTopology", 2);
    }
    println!("R64_WORLD_CLIP_INVALID_TERMINAL rows=9 atomic=exact");
}
