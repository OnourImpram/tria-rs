//! Machine-readable answers to "what is in this picture, and why not more?".
//!
//! [`inspect`] reports every node with its place on screen, the share of the image it
//! fills after occlusion, and the reason it is missing when it is. Findings name common
//! mistakes, such as an object behind the camera, and give the values that fix them. The
//! JSON form lets a tool or coding agent check a scene without looking at an image.
//!
//! A node counts as visible when the CPU renderer draws at least one pixel of it. To find
//! out, the scene is drawn with one flat color per node, so culled back faces, lines,
//! points, cut-out textures and skinned poses are treated as in the real picture.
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
    collections::{HashMap, hash_map::Entry},
    fmt::{self, Write as _},
    sync::Arc,
};

use tria_camera::{CameraError, OrthographicCamera, PerspectiveCamera};
use tria_geometry::{Aabb, MeshData, Topology};
use tria_math::{Color, Mat4, Vec3};
use tria_render::{
    Draw, Frame, FrameError, Material, SizeUnit, SoftwareFramebuffer, Stage, Texture,
};
use tria_scene::{NodeId, NodeMap};

use crate::{app::AppError, json::write_json_str};

/// Whether a node appears in the image, and if not, why.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NodeStatus {
    /// Part of the node is seen.
    Visible,
    /// Inside the view, but nothing of it is seen: covered, very small, or edge-on.
    Covered,
    /// Shows the camera nothing but its back faces, which are not drawn unless the material
    /// is `double_sided`.
    FacingAway,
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
            Self::FacingAway => "facing_away",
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
    /// World-space box, rest pose for skinned meshes. Widths and sizes in world units count,
    /// those in pixels do not.
    pub bounds: Option<Aabb>,
    /// `[left, top, right, bottom]` in pixels, clipped to the image. `None` when no part
    /// of the box is in view.
    pub screen: Option<[f32; 4]>,
    /// Share of the pixels that show the node, from 0 to 1. What lies behind a transparent
    /// surface counts too, so the shares can add up to more than 1. Where transparent nodes
    /// overlap, the pixel counts for the nearest one.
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

/// Camera for [`inspect`], which takes both kinds as they are.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum InspectCamera {
    /// Distant objects look smaller.
    Perspective(PerspectiveCamera),
    /// Size does not depend on the distance.
    Orthographic(OrthographicCamera),
}

impl From<PerspectiveCamera> for InspectCamera {
    fn from(camera: PerspectiveCamera) -> Self {
        Self::Perspective(camera)
    }
}

impl From<OrthographicCamera> for InspectCamera {
    fn from(camera: OrthographicCamera) -> Self {
        Self::Orthographic(camera)
    }
}

impl InspectCamera {
    fn view_projection(self) -> Result<Mat4, CameraError> {
        match self {
            Self::Perspective(c) => c.view_projection_matrix(),
            Self::Orthographic(c) => c.view_projection_matrix(),
        }
    }

    /// Eye, target and up.
    fn view(self) -> [Vec3; 3] {
        match self {
            Self::Perspective(c) => [c.eye(), c.target(), c.up()],
            Self::Orthographic(c) => [c.eye(), c.target(), c.up()],
        }
    }
}

/// Explains how `camera` sees `stage` at the given image size.
///
/// Fails with the same errors as rendering would, so a successful report also means the
/// scene renders. Takes about as long as [`SoftwareFramebuffer::render`] or less.
pub fn inspect(
    stage: &Stage,
    camera: impl Into<InspectCamera>,
    width: u32,
    height: u32,
) -> Result<SceneReport, AppError> {
    let camera = camera.into();
    if width == 0 || height == 0 {
        return Err(AppError::InvalidConfig("viewport dimensions must be > 0"));
    }
    let vp = camera.view_projection()?;
    // Validate everything, including objects the camera cannot see.
    let frame = stage.extract(vp, camera.view()[0], false)?;
    frame.validate()?;
    let mut slots = NodeMap::default();
    stage.scene.visit_world(|item, _| {
        slots.insert(item.id, slots.len());
    })?;
    let survey = Survey::new(stage, camera, [width, height], &slots, true)?;

    let mut parts: HashMap<NodeId, Part> = HashMap::new();
    for draw in &frame.draws {
        let part = parts.entry(draw.node).or_default();
        part.triangles += draw.mesh.triangle_count();
        let mut world = draw.mesh.bounds().and_then(|b| b.transformed(draw.model));
        if let Some((reach, SizeUnit::World)) = draw.spread() {
            let reach = Vec3::new(reach, reach, reach);
            world = world.map(|b| Aabb::new(b.min() - reach, b.max() + reach).unwrap_or(b));
        }
        let shown = frame.flat_triangles(draw, vp, [width, height]);
        match shown.filter(|corners| !corners.is_empty()) {
            Some(corners) => part.shown.extend(corners.iter().map(|v| v.clip)),
            None => part.solid = join(part.solid, world),
        }
        part.bounds = join(part.bounds, world);
    }

    let mut nodes = Vec::with_capacity(stage.scene.len());
    stage.scene.visit_world(|item, node| {
        let has_geometry = !stage.node_bindings(item.id).is_empty();
        let part = parts.get(&item.id);
        let bounds = part.and_then(|p| p.bounds);
        let corners = part.map_or_else(Vec::new, |p| p.corners(vp));
        let seen = survey.coverage[nodes.len()];
        let screen = bounds.and_then(|_| screen_box(&corners, width, height));
        let status = match bounds {
            _ if !has_geometry => NodeStatus::Group,
            None if item.visible && item.world.inverse().is_none() => NodeStatus::Collapsed,
            None => NodeStatus::Hidden,
            Some(_) if seen > 0.0 => NodeStatus::Visible,
            Some(_) if survey.facing_away[nodes.len()] => NodeStatus::FacingAway,
            Some(_) => outside(&corners).unwrap_or(NodeStatus::Covered),
        };
        nodes.push(NodeReport {
            index: nodes.len(),
            id: item.id,
            name: node.name().to_owned(),
            status,
            triangles: part.map_or(0, |p| p.triangles),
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
        background: survey.background,
    };
    report.findings = findings(&report, stage, &frame, camera, &slots)?;
    Ok(report)
}

/// What the draws of one node have in common.
#[derive(Default)]
struct Part {
    triangles: usize,
    /// World box of everything.
    bounds: Option<Aabb>,
    /// World box of the draws that `shown` does not hold.
    solid: Option<Aabb>,
    /// Corners in clip space of wide lines, sized points and sprites.
    shown: Vec<[f32; 4]>,
}

impl Part {
    /// Points in clip space that everything lies between.
    fn corners(&self, vp: Mat4) -> Vec<[f32; 4]> {
        let solid = self.solid.iter().flat_map(|b| clip(*b, vp));
        solid.chain(self.shown.iter().copied()).collect()
    }
}

fn join(a: Option<Aabb>, b: Option<Aabb>) -> Option<Aabb> {
    match (a, b) {
        (Some(a), Some(b)) => Some(a.union(b)),
        (a, b) => a.or(b),
    }
}

/// Which nodes the renderer draws, by position in depth-first order.
struct Survey {
    coverage: Vec<f32>,
    /// Would appear if back faces were drawn.
    facing_away: Vec<bool>,
    background: f32,
}

/// Transparent layers that are looked through one after the other.
const LAYERS: usize = 8;

impl Survey {
    fn new(
        stage: &Stage,
        camera: InspectCamera,
        size: [u32; 2],
        slots: &NodeMap<usize>,
        explain: bool,
    ) -> Result<Self, AppError> {
        // The draws of the real picture, in its order.
        let frame = stage.frame(camera.view_projection()?, camera.view()[0])?;
        let mut painter = Painter::new(&frame, size, slots)?;
        let paint = |painter: &mut Painter<'_>, transparent| {
            let draws = frame.draws.iter();
            let draws = draws.filter(|d| d.material.transparent() == transparent);
            draws
                .map(|d| painter.paint(d, d.material.double_sided))
                .collect::<Result<Vec<_>, _>>()
        };
        let solid = paint(&mut painter, false)?;
        painter.render(solid.clone())?;
        let opaque: Vec<Option<usize>> = painter.nodes().collect();
        let mut pixels = vec![0_u32; slots.len()];
        for node in opaque.iter().flatten() {
            pixels[*node] += 1;
        }

        // Glass hides nothing behind it, so take off one layer at a time.
        let mut empty = opaque.iter().filter(|node| node.is_none()).count();
        let glass = paint(&mut painter, true)?;
        let mut first = true;
        painter.peel(&solid, glass, |wanted, shown| {
            let mut uncovered = 0;
            for (node, behind) in shown.zip(&opaque) {
                match node {
                    Some(node) if wanted[node] && *behind != Some(node) => pixels[node] += 1,
                    None => uncovered += 1,
                    _ => {}
                }
            }
            if std::mem::take(&mut first) {
                empty = uncovered;
            }
        })?;

        let mut facing_away = vec![false; slots.len()];
        if explain {
            let missing = frame.draws.iter().filter(|d| {
                !d.material.double_sided
                    && d.mesh.topology() == Topology::TriangleList
                    && slots.get(&d.node).is_some_and(|node| pixels[*node] == 0)
            });
            let turned = missing.map(|d| painter.paint(d, true));
            let turned = turned.collect::<Result<Vec<_>, _>>()?;
            painter.peel(&solid, turned, |wanted, shown| {
                for node in shown.flatten().filter(|node| wanted[*node]) {
                    facing_away[node] = true;
                }
            })?;
        }
        let total = opaque.len() as f32;
        Ok(Self {
            coverage: pixels.iter().map(|n| *n as f32 / total).collect(),
            facing_away,
            background: empty as f32 / total,
        })
    }
}

/// Draws nodes in flat colors that spell their position in depth-first order.
struct Painter<'a> {
    pass: Frame,
    image: SoftwareFramebuffer,
    slots: &'a NodeMap<usize>,
    /// Meshes without colors, by address and whether their alpha stays.
    meshes: HashMap<(*const MeshData, bool), Arc<MeshData>>,
    /// White images with the alpha of the original.
    masks: HashMap<*const Texture, Arc<Texture>>,
}

impl<'a> Painter<'a> {
    fn new(
        frame: &Frame,
        [width, height]: [u32; 2],
        slots: &'a NodeMap<usize>,
    ) -> Result<Self, AppError> {
        // Three color bytes tell the nodes apart, and 0 is the background.
        if slots.len() >= 1 << 24 {
            return Err(AppError::InvalidConfig("more than 16777214 nodes"));
        }
        let mut pass = Frame::new(frame.view_projection, frame.eye);
        pass.clear = [0.0, 0.0, 0.0, 1.0];
        pass.skin_palettes = frame.skin_palettes.clone();
        // Larger than any image the renderer makes: a smaller one of the same shape tells enough.
        let image = SoftwareFramebuffer::new(width, height).or_else(|| {
            let shrink = (f64::from(width) * f64::from(height) / f64::from(1 << 20)).sqrt();
            let side = |n: u32| (f64::from(n) / shrink).clamp(1.0, 1048576.0) as u32;
            SoftwareFramebuffer::new(side(width), side(height))
        });
        Ok(Self {
            pass,
            image: image.ok_or(FrameError::Size)?,
            slots,
            meshes: HashMap::new(),
            masks: HashMap::new(),
        })
    }

    /// The same draw as a solid, flat surface. Holes from `alpha_cutoff` stay.
    fn paint(&mut self, draw: &Draw, double_sided: bool) -> Result<Draw, AppError> {
        let node = self.slots.get(&draw.node).copied();
        let node = node.ok_or(FrameError::StaleResource(draw.node))?;
        let material = &draw.material;
        // Lines and points of one pixel have no holes.
        let solid = draw.mesh.topology() == Topology::TriangleList;
        let cutoff = material
            .alpha_cutoff
            .filter(|_| solid || draw.spread().is_some());
        let mut out = draw.clone();
        if let Some(colors) = draw.mesh.colors() {
            let key = (Arc::as_ptr(&draw.mesh), cutoff.is_some());
            out.mesh = match self.meshes.entry(key) {
                Entry::Occupied(plain) => plain.get().clone(),
                Entry::Vacant(place) => {
                    let alpha = |c: &[f32; 4]| [1.0, 1.0, 1.0, c[3]];
                    let colors = cutoff.map(|_| colors.iter().map(alpha).collect());
                    let mut plain = MeshData::clone(&draw.mesh);
                    plain
                        .set_colors(colors)
                        .map_err(|_| AppError::InvalidConfig("invalid vertex colors"))?;
                    place.insert(Arc::new(plain)).clone()
                }
            };
        }
        let texture = match &material.texture {
            Some(texture) if cutoff.is_some() && texture.compressed_data().is_none() => {
                Some(match self.masks.entry(Arc::as_ptr(texture)) {
                    Entry::Occupied(mask) => mask.get().clone(),
                    Entry::Vacant(place) => {
                        let mut white = texture.rgba().to_vec();
                        for texel in white.as_chunks_mut::<4>().0 {
                            texel[..3].fill(255);
                        }
                        let [u, v] = texture.address_modes();
                        let mask = Texture::new(texture.width(), texture.height(), white)?;
                        place
                            .insert(Arc::new(mask.with_address_modes(u, v)))
                            .clone()
                    }
                })
            }
            _ => None,
        };
        let [r, g, b, _] = Color::from_hex(node as u32 + 1).to_array();
        out.material = Arc::new(Material {
            base_color: [r, g, b, cutoff.map_or(1.0, |_| material.base_color[3])],
            unlit: true,
            texture,
            alpha_cutoff: cutoff,
            base_color_uv: material.base_color_uv,
            double_sided,
            line: material.line,
            point: material.point,
            ..Material::default()
        });
        Ok(out)
    }

    fn render(&mut self, draws: Vec<Draw>) -> Result<(), FrameError> {
        self.pass.draws = draws;
        self.image.render(&self.pass)
    }

    /// The node at every pixel.
    fn nodes(&self) -> impl Iterator<Item = Option<usize>> {
        let count = self.slots.len();
        self.image.pixels().iter().map(move |[r, g, b, _]| {
            let color = u32::from_be_bytes([0, *r, *g, *b]) as usize;
            color.checked_sub(1).filter(|node| *node < count)
        })
    }

    /// Draws `rest` in front of or behind `solid`, takes off what is seen and starts again until
    /// nothing new appears. `look` gets the nodes still wanted and the node at every pixel.
    fn peel(
        &mut self,
        solid: &[Draw],
        mut rest: Vec<Draw>,
        mut look: impl FnMut(&[bool], &mut dyn Iterator<Item = Option<usize>>),
    ) -> Result<(), FrameError> {
        let slots = self.slots;
        for _ in 0..LAYERS {
            if rest.is_empty() {
                break;
            }
            let mut wanted = vec![false; slots.len()];
            for draw in &rest {
                wanted[slots[&draw.node]] = true;
            }
            self.render(solid.iter().chain(&rest).cloned().collect())?;
            look(&wanted, &mut self.nodes());
            for node in self.nodes().flatten() {
                wanted[node] = false;
            }
            let before = rest.len();
            rest.retain(|draw| wanted[slots[&draw.node]]);
            if rest.len() == before {
                break;
            }
        }
        Ok(())
    }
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

/// The plane that separates all points from the view, if one does.
fn outside(points: &[[f32; 4]]) -> Option<NodeStatus> {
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

fn screen_box(points: &[[f32; 4]], width: u32, height: u32) -> Option<[f32; 4]> {
    if outside(points).is_some() {
        return None;
    }
    let (w, h) = (width as f32, height as f32);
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
    camera: InspectCamera,
    slots: &NodeMap<usize>,
) -> Result<Vec<Finding>, AppError> {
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
            let hint = framing(report, stage, all, camera, slots)?;
            add(
                "nothing_visible",
                None,
                format!("the camera sees none of the objects. {hint}"),
            );
        }
        Some(_) => {}
    }
    let [eye, ..] = camera.view();
    let vp = camera.view_projection()?;
    for node in &report.nodes {
        let (NodeStatus::FacingAway, Some(bounds)) = (node.status, node.bounds) else {
            continue;
        };
        let inside = clip(bounds, vp).iter().any(|c| c[2] < 0.0);
        let advice = if inside {
            "the camera is inside or too close, and faces are not drawn from within. Move the \
             camera away, or set `double_sided` in the material"
        } else {
            "it turns its back to the camera, and back faces are not drawn. Turn it by 180 \
             degrees, or set `double_sided` in the material"
        };
        add(
            "facing_away",
            Some(node.index),
            format!("`{}` is not visible: {advice}", node.name),
        );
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
                    list(center, 1e-3)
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
        let Some(node) = slots.get(&draw.node).map(|slot| &report.nodes[*slot]) else {
            continue;
        };
        let holds_eye = node.bounds.is_some_and(|b| b.contains(eye));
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
        let alpha = draw.material.base_color[3];
        if let Some(cutoff) = draw.material.alpha_cutoff.filter(|c| alpha < *c) {
            add(
                "fully_transparent",
                Some(node.index),
                format!(
                    "`{}` has alpha {alpha} in base_color[3], below its alpha_cutoff {cutoff}, so \
                     nothing of it is drawn",
                    node.name
                ),
            );
        }
    }
    // Light does not reach lines and points.
    let shaded = |d: &Draw| d.mesh.topology() == Topology::TriangleList && !d.material.is_unlit();
    let lit = frame.draws.iter().any(shaded);
    let rig = &stage.lights;
    if lit
        && rig.sun.is_none()
        && rig.directionals.is_empty()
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
    Ok(out)
}

/// A sentence with a camera that holds everything. Each view is tried before it is
/// recommended, from the current direction first, because back faces and thin shapes can be
/// invisible from there.
fn framing(
    report: &SceneReport,
    stage: &Stage,
    bounds: Aabb,
    camera: InspectCamera,
    slots: &NodeMap<usize>,
) -> Result<String, AppError> {
    let [eye, target, _] = camera.view();
    let away = (eye - target).try_normalize().unwrap_or(Vec3::Z);
    let mut directions = vec![away, -away];
    for i in 0..27_usize {
        let axis = |n: usize| (n % 3) as f32 - 1.0;
        directions.extend(Vec3::new(axis(i), axis(i / 3), axis(i / 9)).try_normalize());
    }
    let total = report.nodes.iter().filter(|n| n.bounds.is_some()).count();
    let (mut best, mut most) = (None, 0);
    for (i, direction) in directions.into_iter().enumerate() {
        if i > 1 && most > 0 {
            break;
        }
        let Some((view, text)) = look_at(bounds, camera, direction) else {
            continue;
        };
        let survey = Survey::new(stage, view, [report.width, report.height], slots, false);
        // A size that numbers cannot express is no reason to fail the whole report.
        let shown = survey.map_or(0, |s| s.coverage.iter().filter(|c| **c > 0.0).count());
        if shown > most {
            (best, most) = (Some(text), shown);
        }
        if shown == total {
            break;
        }
    }
    Ok(match best {
        Some(text) if most == total => format!("This view shows all of them: {text}"),
        Some(text) => {
            format!("This view holds all of them and shows {most} of {total}: {text}")
        }
        None => {
            let (center, size) = (bounds.center(), bounds.half_extents() * 2.0);
            let step = size.length() * 1e-3;
            format!(
                "They are around {} in a box of size {}, too small, too large or too thin to be \
                 seen from outside",
                list(center, step),
                list(size, step)
            )
        }
    })
}

/// `camera` moved to look at the box from `direction`, and the numbers that make it. The clip
/// planes stay as they are unless they would cut the box.
fn look_at(b: Aabb, camera: InspectCamera, direction: Vec3) -> Option<(InspectCamera, String)> {
    let center = b.center();
    let [x, y, z] = center.to_array().map(f32::abs);
    // A single point has no size, and far from the origin small steps get lost.
    let mut radius = b.half_extents().length();
    if radius == 0.0 {
        radius = 1e-3;
    }
    let radius = radius.max(x.max(y).max(z) * 1e-5) * 1.01;
    // Three decimals are plenty for a scene in meters, a tiny one needs more.
    let step = radius * 1e-3;
    let target = center.to_array().map(|v| rounded(v, step));
    let place = |distance: f32| {
        let eye = center + direction * distance;
        eye.to_array().map(|v| rounded(v, step))
    };
    let planes = |distance: f32, near: f32, far: f32| {
        let (front, back) = (distance - radius, distance + radius);
        if near <= front && far >= back {
            return ([near, far], String::new());
        }
        let near = rounded(front * 0.5, front * 0.01);
        let far = rounded(back * 2.0, back * 0.01);
        ([near, far], format!(", near {near}, far {far}"))
    };
    let [_, _, up] = camera.view();
    match camera {
        InspectCamera::Perspective(c) => {
            let half = c.fov_y() * 0.5;
            let narrow = half.min((half.tan() * c.aspect()).atan());
            // At very wide angles the sphere would touch the eye.
            let distance = (radius / narrow.sin()).max(radius * 1.05);
            let [near, far] = c.clip_distances();
            let ([near, far], text) = planes(distance, near, far);
            let eye = place(distance);
            let view = PerspectiveCamera::new(
                Vec3::from_array(eye),
                Vec3::from_array(target),
                up,
                c.fov_y(),
                c.aspect(),
                near,
                far,
            );
            let text = format!("eye {}, target {}{text}", array(eye), array(target));
            Some((view.ok()?.into(), text))
        }
        InspectCamera::Orthographic(c) => {
            let [left, right, bottom, top] = c.bounds();
            let aspect = ((right - left) / (top - bottom)).abs();
            let half = rounded(radius * (1.0 / aspect).max(1.0), step);
            let wide = rounded(radius * aspect.max(1.0), step);
            let distance = radius * 2.0;
            let [near, far] = c.clip_distances();
            let ([near, far], text) = planes(distance, near, far);
            let eye = place(distance);
            let view = OrthographicCamera::new(
                Vec3::from_array(eye),
                Vec3::from_array(target),
                up,
                -wide,
                wide,
                -half,
                half,
                near,
                far,
            );
            let text = format!(
                "eye {}, target {}, left {}, right {wide}, bottom {}, top {half}{text}",
                array(eye),
                array(target),
                -wide,
                -half
            );
            Some((view.ok()?.into(), text))
        }
    }
}

/// `value` with three decimals, or more when `step` is smaller. Adding zero turns -0 into 0.
fn rounded(value: f32, step: f32) -> f32 {
    let digits = (-f64::from(step).log10()).ceil().clamp(3.0, 60.0);
    let scale = 10_f64.powf(digits);
    let short = (f64::from(value) * scale).round() / scale;
    if short.is_finite() {
        short as f32 + 0.0
    } else {
        value
    }
}

fn array([x, y, z]: [f32; 3]) -> String {
    format!("[{x}, {y}, {z}]")
}

fn list(v: Vec3, step: f32) -> String {
    array(v.to_array().map(|v| rounded(v, step)))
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
    fn lines_and_sprites_count_with_their_size() {
        // 160 by 90 pixels show 16 by 9 units at the origin.
        let scene = r#"{"camera":{"eye":[0,0,10],"fov_y":0.84570785,"aspect":1.7777778},
            "materials":[
                {"line":{"width":9}},
                {"point":{"size":[2,1]}},
                {"point":{"size":[20,10],"units":"pixels"},"base_color":[1,1,1,0.5]},
                {"point":{"size":[4,4],"anchor":[1,0.5]}}],
            "meshes":[{"topology":"lines","positions":[-1,3,0,1,3,0]}],
            "nodes":[
                {"name":"line","mesh":0,"material":0},
                {"name":"sprite","primitive":"point","material":1},
                {"name":"marker","primitive":"point","material":2,"translation":[4,0,0]},
                {"name":"edge","primitive":"point","material":3,"translation":[9,-2,0]},
                {"name":"behind sprite","primitive":"point","material":1,"translation":[0,0,-0.1]},
                {"name":"left","primitive":"point","material":3,"translation":[-9,0,0]},
                {"name":"behind","primitive":"point","material":2,"translation":[0,0,30]}]}"#;
        let (stage, camera) = SceneDocument::from_json(scene)
            .unwrap()
            .into_stage()
            .unwrap();
        let report = inspect(&stage, camera, 160, 90).unwrap();
        let pixels: Vec<_> = report.nodes.iter().map(|n| n.coverage * 14400.0).collect();
        let expected = [20.0 * 9.0, 200.0, 200.0, 30.0 * 40.0, 0.0, 0.0, 0.0];
        for (pixels, expected) in pixels.iter().zip(expected) {
            assert!((pixels - expected).abs() < 0.5, "{report}");
        }
        let (_, status) = outcome(&report);
        assert_eq!(status[..4], ["visible"; 4]);
        assert_eq!(status[4..], ["covered", "off_left", "behind_camera"]);
        // The box in the image is that of the picture, not of the point.
        let screen = report.nodes[2].screen.unwrap();
        for (found, expected) in screen.into_iter().zip([110.0, 40.0, 130.0, 50.0]) {
            assert!((found - expected).abs() < 1e-3, "{screen:?}");
        }
        // Light does not reach them, so none is missing.
        let mut dark = stage;
        dark.lights = Default::default();
        dark.lights.sun = None;
        let report = inspect(&dark, camera, 160, 90).unwrap();
        assert!(report.findings.iter().all(|f| f.code != "ambient_only"));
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

    /// Codes and nodes of the findings, and the status of every node.
    fn outcome(report: &SceneReport) -> (Vec<(&str, Option<usize>)>, Vec<&str>) {
        let findings = report.findings.iter().map(|f| (f.code, f.node));
        let status = report.nodes.iter().map(|n| n.status.name());
        (findings.collect(), status.collect())
    }

    #[test]
    fn a_plane_seen_from_behind_is_reported_until_the_advice_is_followed() {
        let sign = |more: &str| {
            format!(
                r#"{{"camera":{{"eye":[0,0,-5]}},"materials":[{{}},{{"double_sided":true}}],
                    "nodes":[{{"name":"ball","primitive":"sphere","translation":[2,0,0]}},
                             {{"name":"sign","primitive":"plane"{more}}}]}}"#
            )
        };
        let behind = report(&sign(""));
        let found = vec![("facing_away", Some(1))];
        assert_eq!(outcome(&behind), (found, vec!["visible", "facing_away"]));
        let message = &behind.findings[0].message;
        assert!(message.contains("180 degrees"), "{message}");
        assert!(message.contains("`double_sided`"), "{message}");
        // Each advice works, and a mirrored node shows both sides as in the renderers.
        for fix in [
            r#","rotation":[0,1,0,0]"#,
            r#","material":1"#,
            r#","scale":[-1,1,1]"#,
        ] {
            let fixed = report(&sign(fix));
            assert_eq!(outcome(&fixed), (vec![], vec!["visible"; 2]), "{fix}");
        }
        // Behind the ball it is hidden either way, so turning it is no advice.
        let hidden = report(&sign(r#","translation":[2.6,0,1.5],"scale":[0.1,0.1,0.1]"#));
        let found = vec![("node_covered", Some(1))];
        assert_eq!(outcome(&hidden), (found, vec!["visible", "covered"]));
        // From inside a room a turn does not help.
        let room = report(r#"{"camera":{"eye":[0,0,0.3]},"nodes":[{"primitive":"box"}]}"#);
        assert_eq!(outcome(&room).1, ["facing_away"]);
        assert!(room.findings[1].message.contains("camera is inside"));
    }

    #[test]
    fn the_view_for_a_large_scene_brings_its_own_clip_planes() {
        let nodes = r#""nodes":[{"name":"big","primitive":"box","scale":[500,500,500],
                                 "translation":[0,0,-2000]}]"#;
        let first = report(&format!(
            r#"{{"camera":{{"eye":[0,0,3],"far":100}},{nodes}}}"#
        ));
        let hint = &first.findings[0].message;
        let (view, planes) = hint.split_once(", near ").unwrap();
        let (near, far) = planes.split_once(", far ").unwrap();
        let (eye, target) = view
            .split_once("eye ")
            .unwrap()
            .1
            .split_once(", target ")
            .unwrap();
        let second = report(&format!(
            r#"{{"camera":{{"eye":{eye},"target":{target},"near":{near},"far":{far}}},{nodes}}}"#
        ));
        assert_eq!(outcome(&second), (vec![], vec!["visible"]));
    }

    #[test]
    fn lines_and_points_count_as_drawn() {
        let cube = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
        let corners = cube.vertices().to_vec();
        let count = corners.len() as u32;
        for mesh in [
            cube.wireframe().unwrap(),
            MeshData::from_points(corners, (0..count).collect()).unwrap(),
        ] {
            let mut stage = Stage::default();
            let mesh = stage.meshes.insert(mesh);
            let material = stage.materials.insert(Material::default());
            let node = stage
                .scene
                .add_root(tria_scene::Node::new("frame"))
                .unwrap();
            stage.attach(node, mesh, material).unwrap();
            let camera = OrthographicCamera::new(
                Vec3::new(1.0, 2.0, 3.0),
                Vec3::ZERO,
                Vec3::Y,
                -1.6,
                1.6,
                -0.9,
                0.9,
                0.1,
                10.0,
            );
            let report = inspect(&stage, camera.unwrap(), 320, 180).unwrap();
            assert_eq!(report.nodes[0].status, NodeStatus::Visible);
            assert!(report.findings.is_empty(), "{report}");
        }
    }

    #[test]
    fn glass_does_not_hide_what_is_behind_it() {
        let scene = r#"{"camera":{"eye":[0,0,6]},"materials":[{"base_color":[1,1,1,0.3]}],
            "nodes":[{"name":"near pane","primitive":"plane","material":0,"translation":[0,0,3]},
                     {"name":"far pane","primitive":"plane","material":0,"translation":[0,0,2]},
                     {"name":"ball","primitive":"sphere"}]}"#;
        let report = report(scene);
        assert_eq!(outcome(&report), (vec![], vec!["visible"; 3]));
        let pane = report.nodes[0].coverage + report.background;
        assert!((pane - 1.0).abs() < 1e-6, "{report}");
    }

    #[test]
    fn flat_colors_spell_every_node_number() {
        // Each of the three bytes has to survive the way to the image.
        for byte in 0..=255_u32 {
            let hex = byte << 16 | byte << 8 | byte;
            let [r, g, b, _] = Color::from_hex(hex).to_srgb();
            let back = [r, g, b].map(|c| (c * 255.0).round() as u32);
            assert_eq!(back, [byte; 3]);
        }
        let node = |i: usize| {
            let (x, y) = (i % 40, i / 40);
            let shape = r#""primitive":"plane","scale":[0.5,0.5,1]"#;
            format!(r#"{{"name":"{i}",{shape},"translation":[{x},{y},0]}}"#)
        };
        let nodes: Vec<String> = (0..1000).map(node).collect();
        let camera = r#"{"eye":[19.5,12,45],"target":[19.5,12,0]}"#;
        let nodes = nodes.join(",");
        let report = report(&format!(r#"{{"camera":{camera},"nodes":[{nodes}]}}"#));
        // About 5 pixels wide each, so none may lose more than a row and a column.
        let seen = report.nodes.iter().map(|n| n.coverage);
        assert!(seen.clone().fold(1.0, f32::min) > 0.5 * seen.fold(0.0, f32::max));
    }

    #[test]
    fn time_grows_with_the_number_of_nodes_and_not_with_its_square() {
        let mut stage = Stage::default();
        let mesh = stage.meshes.insert(MeshData::plane(1.0, 1.0).unwrap());
        let material = stage.materials.insert(Material::default());
        for i in 0..100_000 {
            let mut node = tria_scene::Node::new(format!("{i}"));
            let place = Vec3::new((i % 100) as f32, (i / 100) as f32, 0.0);
            node.transform_mut().set_translation(place);
            let node = stage.scene.add_root(node).unwrap();
            stage.attach(node, mesh, material).unwrap();
        }
        let camera =
            PerspectiveCamera::new(Vec3::Z * 9.0, Vec3::ZERO, Vec3::Y, 0.8, 1.6, 0.1, 99.0);
        let start = std::time::Instant::now();
        let report = inspect(&stage, camera.unwrap(), 32, 20).unwrap();
        // Comparing every node with every other took about a minute, this takes a second.
        assert!(start.elapsed().as_secs() < 20, "{:?}", start.elapsed());
        assert_eq!(report.nodes.len(), 100_000);
    }
}
