//! Machine-readable answers to "what is in this picture, and why not more?".
//!
//! [`inspect`] reports every node with its place on screen, the share of the image it
//! fills after occlusion, and the reason it is missing when it is. Findings name common
//! mistakes, such as an object behind the camera, and give the values that fix them. The
//! JSON form lets a tool or coding agent check a scene without looking at an image.
//!
//! ```
//! use tria::{inspect::inspect, serialize::SceneDocument};
//! let scene = r#"{"camera": {"eye": [0, 0, 5], "target": [0, 0, 9]},
//!                 "nodes": [{"name": "ball", "primitive": "sphere"}]}"#;
//! let (stage, camera) = SceneDocument::from_json(scene).unwrap().into_stage().unwrap();
//! let report = inspect(&stage, camera, 640, 360).unwrap();
//! assert_eq!(report.nodes[0].status.name(), "behind_camera");
//! assert_eq!(report.findings[0].code, "nothing_visible");
//! ```
use std::{
    collections::HashMap,
    fmt::{self, Write as _},
};

use tria_camera::PerspectiveCamera;
use tria_geometry::{Aabb, Topology};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, SoftwareFramebuffer, Stage};
use tria_scene::NodeId;

use crate::{app::AppError, json::write_json_str};

/// Whether a node appears in the image, and if not, why.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NodeStatus {
    /// Part of the node is seen.
    Visible,
    /// Inside the view, but nothing of it is seen: covered, very small, or edge-on.
    Covered,
    /// Closer to the eye than the near plane, or behind it.
    BehindCamera,
    /// Farther than the far plane.
    TooFar,
    /// Outside the left edge.
    OffLeft,
    /// Outside the right edge.
    OffRight,
    /// Outside the top edge.
    OffTop,
    /// Outside the bottom edge.
    OffBottom,
    /// The node or a parent is set invisible, or its layer is masked out.
    Hidden,
    /// Scaled to 0 on at least one axis by itself or a parent, so it is not drawn.
    Collapsed,
    /// Has no geometry of its own.
    Group,
}

impl NodeStatus {
    /// Stable identifier used in JSON.
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Visible => "visible",
            Self::Covered => "covered",
            Self::BehindCamera => "behind_camera",
            Self::TooFar => "too_far",
            Self::OffLeft => "off_left",
            Self::OffRight => "off_right",
            Self::OffTop => "off_top",
            Self::OffBottom => "off_bottom",
            Self::Hidden => "hidden",
            Self::Collapsed => "collapsed",
            Self::Group => "group",
        }
    }
}

/// One node of the scene as the camera sees it.
#[derive(Clone, Debug, PartialEq)]
pub struct NodeReport {
    /// Position in depth-first order, which equals the index in a scene document.
    pub index: usize,
    /// Identifier within the running program.
    pub id: NodeId,
    /// Node name.
    pub name: String,
    /// Visibility and its reason.
    pub status: NodeStatus,
    /// Triangles attached to the node.
    pub triangles: usize,
    /// World-space box, rest pose for skinned meshes.
    pub bounds: Option<Aabb>,
    /// `[left, top, right, bottom]` in pixels, clipped to the image. `None` when no part
    /// of the box is in view.
    pub screen: Option<[f32; 4]>,
    /// Share of the image the node fills, after occlusion, from 0 to 1. Sampled on a
    /// grid of rays that treats transparent surfaces as solid.
    pub coverage: f32,
}

/// A likely mistake with a concrete remedy.
#[derive(Clone, Debug, PartialEq)]
pub struct Finding {
    /// Stable identifier.
    pub code: &'static str,
    /// Index into [`SceneReport::nodes`] when one node is concerned.
    pub node: Option<usize>,
    /// What is wrong and how to fix it.
    pub message: String,
}

/// Result of [`inspect`].
#[derive(Clone, Debug, PartialEq)]
pub struct SceneReport {
    /// Image width in pixels.
    pub width: u32,
    /// Image height in pixels.
    pub height: u32,
    /// Nodes in depth-first order.
    pub nodes: Vec<NodeReport>,
    /// Problems, most important first.
    pub findings: Vec<Finding>,
    /// Share of the image that shows the background.
    pub background: f32,
}

/// Brightness summary of a rendered image.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ImageReport {
    /// Mean display luminance from 0 to 1.
    pub mean: f32,
    /// Darkest and brightest display luminance.
    pub range: [f32; 2],
    /// Share of pixels with a channel at 255.
    pub clipped: f32,
}

/// Summarizes an image, which catches black, flat and overexposed renders.
#[must_use]
pub fn inspect_image(image: &SoftwareFramebuffer) -> ImageReport {
    let (mut sum, mut low, mut high, mut clipped) = (0.0_f64, 1.0_f32, 0.0_f32, 0_usize);
    for [r, g, b, _] in image.pixels() {
        let luma =
            (0.2126 * f32::from(*r) + 0.7152 * f32::from(*g) + 0.0722 * f32::from(*b)) / 255.0;
        sum += f64::from(luma);
        low = low.min(luma);
        high = high.max(luma);
        clipped += usize::from([r, g, b].into_iter().any(|c| *c == 255));
    }
    let count = image.pixels().len();
    ImageReport {
        mean: (sum / count as f64) as f32,
        range: [low, high],
        clipped: clipped as f32 / count as f32,
    }
}

/// Explains how `camera` sees `stage` at the given image size.
///
/// Fails with the same errors as rendering would, so a successful report also means the
/// scene renders.
pub fn inspect(
    stage: &Stage,
    camera: PerspectiveCamera,
    width: u32,
    height: u32,
) -> Result<SceneReport, AppError> {
    if width == 0 || height == 0 {
        return Err(AppError::InvalidConfig("viewport dimensions must be > 0"));
    }
    let vp = camera.view_projection_matrix()?;
    // Validate everything, including objects the camera cannot see.
    let frame = stage.extract(vp, camera.eye(), false)?;
    let (coverage, background) = sample_coverage(&frame, camera, width, height)?;

    let mut parts: HashMap<NodeId, (usize, Option<Aabb>)> = HashMap::new();
    for draw in &frame.draws {
        let entry = parts.entry(draw.node).or_default();
        entry.0 += draw.mesh.triangle_count();
        let world = draw.mesh.bounds().and_then(|b| b.transformed(draw.model));
        entry.1 = match (entry.1, world) {
            (Some(a), Some(b)) => Some(a.union(b)),
            (a, b) => a.or(b),
        };
    }

    let mut nodes = Vec::with_capacity(stage.scene.len());
    stage.scene.visit_world(|item, node| {
        let has_geometry = !stage.node_bindings(item.id).is_empty();
        let part = parts.get(&item.id);
        let bounds = part.and_then(|p| p.1);
        let seen = coverage.get(&item.id).copied().unwrap_or(0.0);
        let screen = bounds.and_then(|b| screen_box(b, vp, width, height));
        let status = match bounds {
            _ if !has_geometry => NodeStatus::Group,
            None if item.visible && item.world.inverse().is_none() => NodeStatus::Collapsed,
            None => NodeStatus::Hidden,
            Some(_) if seen > 0.0 => NodeStatus::Visible,
            Some(b) => outside(b, vp).unwrap_or(NodeStatus::Covered),
        };
        nodes.push(NodeReport {
            index: nodes.len(),
            id: item.id,
            name: node.name().to_owned(),
            status,
            triangles: part.map_or(0, |p| p.0),
            bounds,
            screen,
            coverage: seen,
        });
    })?;
    let mut report = SceneReport {
        width,
        height,
        nodes,
        findings: Vec::new(),
        background,
    };
    report.findings = findings(&report, stage, &frame, camera);
    Ok(report)
}

fn sample_coverage(
    frame: &Frame,
    camera: PerspectiveCamera,
    width: u32,
    height: u32,
) -> Result<(HashMap<NodeId, f32>, f32), AppError> {
    // About 9,000 rays keep the aspect ratio and resolve objects of a few pixels.
    let step = (f64::from(width) * f64::from(height) / 9216.0)
        .sqrt()
        .max(1.0) as f32;
    let columns = (width as f32 / step).round().max(1.0) as u32;
    let rows = (height as f32 / step).round().max(1.0) as u32;
    let picker = frame.picker()?;
    let [_, far] = camera.clip_distances();
    let forward = (camera.target() - camera.eye())
        .try_normalize()
        .unwrap_or(Vec3::Z);
    let mut hits: HashMap<NodeId, u32> = HashMap::new();
    let mut empty = 0;
    for y in 0..rows {
        for x in 0..columns {
            let ndc_x = (x as f32 + 0.5) / columns as f32 * 2.0 - 1.0;
            let ndc_y = 1.0 - (y as f32 + 0.5) / rows as f32 * 2.0;
            let hit = picker
                .pick(camera.ray_from_ndc(ndc_x, ndc_y)?)
                .filter(|hit| (hit.position - camera.eye()).dot(forward) <= far);
            match hit {
                Some(hit) => *hits.entry(hit.node).or_default() += 1,
                None => empty += 1,
            }
        }
    }
    let total = (rows * columns) as f32;
    let shares = hits.into_iter().map(|(n, c)| (n, c as f32 / total));
    Ok((shares.collect(), empty as f32 / total))
}

fn corners(b: Aabb) -> [Vec3; 8] {
    let (lo, hi) = (b.min(), b.max());
    std::array::from_fn(|i| {
        Vec3::new(
            if i & 1 == 0 { lo.x } else { hi.x },
            if i & 2 == 0 { lo.y } else { hi.y },
            if i & 4 == 0 { lo.z } else { hi.z },
        )
    })
}

fn clip(b: Aabb, vp: Mat4) -> [[f32; 4]; 8] {
    corners(b).map(|p| vp.transform_vec4([p.x, p.y, p.z, 1.0]))
}

/// The plane that separates the box from the view, if one does.
fn outside(b: Aabb, vp: Mat4) -> Option<NodeStatus> {
    let points = clip(b, vp);
    let all = |test: fn(&[f32; 4]) -> bool| points.iter().all(test);
    if all(|c| c[2] < 0.0) {
        Some(NodeStatus::BehindCamera)
    } else if all(|c| c[2] > c[3]) {
        Some(NodeStatus::TooFar)
    } else if all(|c| c[0] < -c[3]) {
        Some(NodeStatus::OffLeft)
    } else if all(|c| c[0] > c[3]) {
        Some(NodeStatus::OffRight)
    } else if all(|c| c[1] > c[3]) {
        Some(NodeStatus::OffTop)
    } else if all(|c| c[1] < -c[3]) {
        Some(NodeStatus::OffBottom)
    } else {
        None
    }
}

fn screen_box(b: Aabb, vp: Mat4, width: u32, height: u32) -> Option<[f32; 4]> {
    if outside(b, vp).is_some() {
        return None;
    }
    let (w, h) = (width as f32, height as f32);
    let points = clip(b, vp);
    // A box that reaches behind the eye can cover any part of the image.
    if points.iter().any(|c| c[3] <= 0.0) {
        return Some([0.0, 0.0, w, h]);
    }
    let mut out = [f32::INFINITY, f32::INFINITY, 0.0, 0.0];
    for [x, y, _, depth] in points {
        let px = (x / depth * 0.5 + 0.5) * w;
        let py = (0.5 - y / depth * 0.5) * h;
        out = [
            out[0].min(px),
            out[1].min(py),
            out[2].max(px),
            out[3].max(py),
        ];
    }
    Some([
        out[0].max(0.0),
        out[1].max(0.0),
        out[2].min(w),
        out[3].min(h),
    ])
}

fn findings(
    report: &SceneReport,
    stage: &Stage,
    frame: &Frame,
    camera: PerspectiveCamera,
) -> Vec<Finding> {
    let mut out = Vec::new();
    let mut add = |code, node, message| {
        out.push(Finding {
            code,
            node,
            message,
        });
    };
    let drawn = |n: &&NodeReport| n.bounds.is_some();
    let everything = report
        .nodes
        .iter()
        .filter_map(|n| n.bounds)
        .reduce(Aabb::union);
    let any_visible = report.nodes.iter().any(|n| n.status == NodeStatus::Visible);
    match everything {
        None => add(
            "no_geometry",
            None,
            "nothing to draw: attach a mesh and material to a visible node, or set `primitive` \
             in the scene document"
                .into(),
        ),
        Some(all) if !any_visible => {
            let [eye, target] = framing(all, camera);
            add(
                "nothing_visible",
                None,
                format!(
                    "the camera sees none of the objects. This view shows all of them: eye {}, \
                     target {}",
                    list(eye),
                    list(target)
                ),
            );
        }
        Some(_) => {}
    }
    if any_visible {
        for node in report.nodes.iter().filter(drawn) {
            let place = match node.status {
                NodeStatus::BehindCamera => "behind the camera",
                NodeStatus::TooFar => "beyond the far plane",
                NodeStatus::OffLeft => "left of the image",
                NodeStatus::OffRight => "right of the image",
                NodeStatus::OffTop => "above the image",
                NodeStatus::OffBottom => "below the image",
                _ => continue,
            };
            let center = node.bounds.map_or(Vec3::ZERO, Aabb::center);
            add(
                "node_out_of_view",
                Some(node.index),
                format!(
                    "`{}` is {place}, its center is at {}",
                    node.name,
                    list(center)
                ),
            );
        }
        for node in &report.nodes {
            if node.status == NodeStatus::Collapsed {
                add(
                    "node_collapsed",
                    Some(node.index),
                    format!(
                        "`{}` or a parent has a scale of 0 on an axis, so it is not drawn. Use a \
                         small number for a flat shape",
                        node.name
                    ),
                );
            }
            if node.status == NodeStatus::Covered {
                let tiny = node
                    .screen
                    .is_some_and(|[l, t, r, b]| (r - l) * (b - t) < 4.0);
                let reason = if tiny {
                    "covers less than 4 pixels, so enlarge it or move the camera closer"
                } else {
                    "is in view but hidden by other objects or edge-on"
                };
                add(
                    "node_covered",
                    Some(node.index),
                    format!("`{}` {reason}", node.name),
                );
            }
        }
    }
    for draw in &frame.draws {
        let Some(node) = report.nodes.iter().find(|n| n.id == draw.node) else {
            continue;
        };
        let holds_eye = node.bounds.is_some_and(|b| b.contains(camera.eye()));
        if holds_eye && draw.mesh.topology() == Topology::TriangleList && node.coverage > 0.5 {
            add(
                "camera_inside_node",
                Some(node.index),
                format!(
                    "the camera is inside the box of `{}`, which fills most of the image",
                    node.name
                ),
            );
        }
        if draw.material.transparent() && draw.material.base_color[3] == 0.0 {
            add(
                "fully_transparent",
                Some(node.index),
                format!("`{}` has alpha 0 in base_color[3]", node.name),
            );
        }
    }
    let lit = frame.draws.iter().any(|d| !d.material.is_unlit());
    let rig = &stage.lights;
    if lit
        && rig.sun.is_none()
        && rig.points.is_empty()
        && rig.spots.is_empty()
        && rig.rects.is_empty()
        && stage.environment.is_none()
    {
        add(
            "ambient_only",
            None,
            "no sun, point light, spot light or environment, so shapes look flat. Set \
             `lights.sun`, or `sun` in the scene document"
                .into(),
        );
    }
    let mut seen: HashMap<&str, usize> = HashMap::new();
    for node in &report.nodes {
        if let Some(first) = seen.insert(&node.name, node.index) {
            add(
                "duplicate_name",
                Some(node.index),
                format!("nodes {first} and {} are both `{}`", node.index, node.name),
            );
        }
    }
    out
}

/// A view from the current direction that holds the whole box.
fn framing(b: Aabb, camera: PerspectiveCamera) -> [Vec3; 2] {
    let center = b.center();
    let radius = b.half_extents().length().max(1e-3);
    let half = camera.fov_y() * 0.5;
    let narrow = half.min((half.tan() * camera.aspect()).atan());
    let away = (camera.eye() - camera.target())
        .try_normalize()
        .unwrap_or(Vec3::Z);
    let [near, _] = camera.clip_distances();
    [center + away * (radius / narrow.sin() + near), center]
}

fn list(v: Vec3) -> String {
    // Three decimals are plenty for a camera hint. Adding zero turns -0 into 0.
    let round = |x: f32| (x * 1000.0).round() / 1000.0 + 0.0;
    format!("[{}, {}, {}]", round(v.x), round(v.y), round(v.z))
}

impl SceneReport {
    /// The report as one JSON object. Keys keep a fixed order.
    #[must_use]
    pub fn to_json(&self) -> String {
        let mut out = String::new();
        let numbers = |out: &mut String, values: &[f32]| {
            out.push('[');
            for (i, v) in values.iter().enumerate() {
                let _ = write!(out, "{}{}", if i > 0 { "," } else { "" }, v + 0.0);
            }
            out.push(']');
        };
        let _ = write!(
            out,
            "{{\"width\":{},\"height\":{},\"background\":{},\"findings\":[",
            self.width, self.height, self.background
        );
        for (i, f) in self.findings.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            let _ = write!(out, "{{\"code\":\"{}\",\"node\":", f.code);
            match f.node {
                Some(node) => {
                    let _ = write!(out, "{node}");
                }
                None => out.push_str("null"),
            }
            out.push_str(",\"message\":");
            write_json_str(&mut out, &f.message);
            out.push('}');
        }
        out.push_str("],\"nodes\":[");
        for (i, n) in self.nodes.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            let _ = write!(out, "{{\"index\":{},\"name\":", n.index);
            write_json_str(&mut out, &n.name);
            let _ = write!(
                out,
                ",\"status\":\"{}\",\"coverage\":{},\"triangles\":{},\"screen\":",
                n.status.name(),
                n.coverage,
                n.triangles
            );
            match n.screen {
                Some(rect) => numbers(&mut out, &rect),
                None => out.push_str("null"),
            }
            out.push_str(",\"bounds\":");
            match n.bounds {
                Some(b) => {
                    out.push_str("{\"min\":");
                    numbers(&mut out, &b.min().to_array());
                    out.push_str(",\"max\":");
                    numbers(&mut out, &b.max().to_array());
                    out.push('}');
                }
                None => out.push_str("null"),
            }
            out.push('}');
        }
        out.push_str("]}");
        out
    }
}

impl fmt::Display for SceneReport {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        for n in &self.nodes {
            writeln!(
                f,
                "{:>3} {:<14} {:>5.1}% {:>8} tris  {}",
                n.index,
                n.status.name(),
                n.coverage * 100.0,
                n.triangles,
                n.name
            )?;
        }
        for finding in &self.findings {
            writeln!(f, "{}: {}", finding.code, finding.message)?;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::serialize::SceneDocument;

    fn report(scene: &str) -> SceneReport {
        let (stage, camera) = SceneDocument::from_json(scene)
            .unwrap()
            .into_stage()
            .unwrap();
        inspect(&stage, camera, 320, 180).unwrap()
    }

    #[test]
    fn every_status_is_reached_for_the_right_reason() {
        let scene = r#"{"camera":{"eye":[0,0,10],"target":[0,0,0],"far":50},"nodes":[
            {"name":"seen","primitive":"box"},
            {"name":"covered","primitive":"box","translation":[0,0,-3],"scale":[0.2,0.2,0.2]},
            {"name":"behind","primitive":"box","translation":[0,0,20]},
            {"name":"far","primitive":"box","translation":[0,0,-90]},
            {"name":"left","primitive":"box","translation":[-30,0,0]},
            {"name":"right","primitive":"box","translation":[30,0,0]},
            {"name":"top","primitive":"box","translation":[0,30,0]},
            {"name":"bottom","primitive":"box","translation":[0,-30,0]},
            {"name":"hidden","primitive":"box","visible":false},
            {"name":"group"}]}"#;
        let report = report(scene);
        let status: Vec<_> = report.nodes.iter().map(|n| n.status.name()).collect();
        assert_eq!(
            status,
            [
                "visible",
                "covered",
                "behind_camera",
                "too_far",
                "off_left",
                "off_right",
                "off_top",
                "off_bottom",
                "hidden",
                "group"
            ]
        );
        let share: f32 = report.nodes.iter().map(|n| n.coverage).sum();
        assert!((share + report.background - 1.0).abs() < 1e-4);
        let codes: Vec<_> = report.findings.iter().map(|f| (f.code, f.node)).collect();
        assert_eq!(codes[0], ("node_out_of_view", Some(2)));
        assert_eq!(codes[6], ("node_covered", Some(1)));
        crate::json::parse(&report.to_json()).unwrap();
    }

    #[test]
    fn suggested_camera_shows_everything() {
        let nodes = r#""nodes":[{"name":"a","primitive":"sphere","translation":[40,3,-7]},
                                {"name":"b","primitive":"box","translation":[46,1,-9]}]"#;
        let first = report(&format!("{{{nodes}}}"));
        assert_eq!(first.findings[0].code, "nothing_visible");
        let hint = &first.findings[0].message;
        let pick = |key: &str| {
            let from = hint.find(key).unwrap() + key.len();
            let to = hint[from..].find(']').unwrap() + from + 1;
            hint[from..to].to_owned()
        };
        let camera = format!(
            r#""camera":{{"eye":{},"target":{}}}"#,
            pick("eye "),
            pick("target ")
        );
        let second = report(&format!("{{{camera},{nodes}}}"));
        assert!(
            second.nodes.iter().all(|n| n.status == NodeStatus::Visible),
            "{second}"
        );
        assert!(second.findings.is_empty(), "{second}");
    }

    #[test]
    fn coverage_matches_rendered_pixels() {
        let scene = r#"{"camera":{"eye":[0,0,4]},"sun":null,"materials":[{"unlit":true}],
            "clear":[0,0,0,1],"nodes":[{"primitive":"box","material":0}]}"#;
        let (stage, camera) = SceneDocument::from_json(scene)
            .unwrap()
            .into_stage()
            .unwrap();
        let mut frame = stage
            .frame(camera.view_projection_matrix().unwrap(), camera.eye())
            .unwrap();
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        let mut image = SoftwareFramebuffer::new(320, 180).unwrap();
        image.render(&frame).unwrap();
        let drawn = image.pixels().iter().filter(|p| p[0] > 0).count() as f32 / (320.0 * 180.0);
        let report = inspect(&stage, camera, 320, 180).unwrap();
        assert!((report.nodes[0].coverage - drawn).abs() < 0.01);
        let stats = inspect_image(&image);
        assert_eq!(stats.range[0], 0.0);
        assert!((stats.clipped - drawn).abs() < 1e-6);
    }
}
