//! Lights with ids, shadows of their own and an optional node to follow.
use tria::assets::{Limits, decode_hdr};
use tria::math::{Quat, Vec3};
#[cfg(feature = "assets")]
use tria::render::Sun;
use tria::render::{
    CsmSettings, DirectionalLight, HemisphereLight, IblData, LightShadow, LightingRig, PointLight,
    RectAreaLight, SpotLight,
};
use tria::scene::{NodeId, Scene};
use tria::serialize::SceneDocument;
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, direction, finite, nonnegative, positive};

// The Web entry keeps a lower decoded-image ceiling than native asset import:
// an IBL map owns RGB f32 texels and the CPU may retain recent maps in its cube cache.
const HDR_MAX_DIMENSION: u32 = 4096;
const HDR_MAX_PIXELS: u64 = 4 * 1024 * 1024;
const HDR_MAX_ENCODED_BYTES: usize = 32 * 1024 * 1024;
// The existing GPU IBL texture can store binary16 radiance. Reject nonfinite or
// unrepresentable input instead of introducing an infinite specular texel.
const HDR_MAX_RADIANCE: f32 = 65_504.0;

fn prepare_hdr_environment(
    width: u32,
    height: u32,
    data: Vec<f32>,
    intensity: f32,
) -> Result<IblData> {
    nonnegative("HDR environment intensity", &[intensity])?;
    let pixels = u64::from(width) * u64::from(height);
    if width == 0
        || height == 0
        || width > HDR_MAX_DIMENSION
        || height > HDR_MAX_DIMENSION
        || pixels > HDR_MAX_PIXELS
    {
        return Err(Failure(
            "HDR environment requires positive dimensions at most 4096 and 4 Mi pixels".into(),
        ));
    }
    if data.len() as u64 != pixels * 3 {
        return Err(Failure(
            "HDR environment expects exactly width * height * 3 RGB values".into(),
        ));
    }
    let mut peak = 0.0_f32;
    for &value in &data {
        if !(0.0..=HDR_MAX_RADIANCE).contains(&value) {
            return Err(Failure(
                "HDR environment radiance must be finite and in 0..=65504".into(),
            ));
        }
        peak = peak.max(value);
    }
    let max_product = f64::from(f32::MAX);
    let intensity64 = f64::from(intensity);
    if f64::from(peak) * intensity64 > max_product {
        return Err(Failure(
            "HDR environment intensity would overflow radiance".into(),
        ));
    }
    let ibl = IblData::from_equirectangular_hdr(width, height, data, intensity)?;
    ibl.validate()?;
    // Bound the absolute SH evaluation before multiplying by intensity. Each
    // unit-normal basis term is at most 1.1 in magnitude. This is not a promise
    // against clipping or saturation from other lights and surface effects.
    for channel in 0..3 {
        let sum: f64 = ibl
            .sh9
            .sh_coefficients
            .iter()
            .map(|band| f64::from(band[channel]).abs())
            .sum();
        if sum * 1.1 * intensity64 > max_product {
            return Err(Failure(
                "HDR environment intensity would overflow irradiance".into(),
            ));
        }
    }
    Ok(ibl)
}

/// Which light of the rig an id belongs to, and the node it follows.
struct Lamp {
    id: u32,
    node: Option<NodeId>,
}

/// A regular light's node-resolved pose, shared by drawing, export and detach reads.
struct LightPose {
    position: Vec3,
    forward: Vec3,
    axes: [Vec3; 3],
}

trait NodeFollowingLight {
    fn follow(&mut self, pose: LightPose);
}

impl NodeFollowingLight for DirectionalLight {
    fn follow(&mut self, pose: LightPose) {
        self.direction = pose.forward * -1.0;
    }
}

impl NodeFollowingLight for PointLight {
    fn follow(&mut self, pose: LightPose) {
        self.position = pose.position;
    }
}

impl NodeFollowingLight for SpotLight {
    fn follow(&mut self, pose: LightPose) {
        (self.position, self.direction) = (pose.position, pose.forward);
    }
}

impl NodeFollowingLight for RectAreaLight {
    fn follow(&mut self, pose: LightPose) {
        self.position = pose.position;
        let [x, y, z] = pose.axes;
        if let Some(turn) = Quat::from_basis(x, y, z) {
            self.orientation = turn;
        }
    }
}

fn resolve_lamp(scene: &Scene, lamp: &Lamp, light: &mut impl NodeFollowingLight) -> Result<()> {
    let Some(node) = lamp.node else { return Ok(()) };
    let world = scene.world_matrix(node)?;
    let axis = |v: Vec3| world.transform_vector(v).try_normalize();
    // A node without extent keeps the last pose, just as it does on a draw.
    let axes = match (axis(Vec3::X), axis(Vec3::Y), axis(Vec3::Z)) {
        (Some(x), Some(y), Some(z)) => [x, y, z],
        _ => return Ok(()),
    };
    let position = world.transform_point(Vec3::ZERO).ok_or("no position")?;
    light.follow(LightPose {
        position,
        forward: axes[2] * -1.0,
        axes,
    });
    Ok(())
}

fn resolved_copy<L: NodeFollowingLight>(scene: &Scene, lamp: &Lamp, mut light: L) -> Result<L> {
    resolve_lamp(scene, lamp, &mut light)?;
    Ok(light)
}

/// Ids of the lights in a [`LightingRig`], list by list in the same order.
#[derive(Default)]
pub(crate) struct LightIds {
    next: u32,
    directionals: Vec<Lamp>,
    points: Vec<Lamp>,
    spots: Vec<Lamp>,
    rects: Vec<Lamp>,
    // There is a single shadow-casting sun. The most recently loaded model
    // with a directional light owns it until that light's node goes away.
    #[cfg(feature = "assets")]
    model_suns: Vec<(NodeId, Sun)>,
    #[cfg(feature = "assets")]
    sun_before_models: Option<Sun>,
}

#[derive(Clone, Copy, PartialEq)]
enum Kind {
    Directional,
    Point,
    Spot,
    Rect,
}

impl LightIds {
    fn add(&mut self, kind: Kind) -> u32 {
        let id = self.next;
        self.next += 1;
        self.list(kind).push(Lamp { id, node: None });
        id
    }

    fn list(&mut self, kind: Kind) -> &mut Vec<Lamp> {
        match kind {
            Kind::Directional => &mut self.directionals,
            Kind::Point => &mut self.points,
            Kind::Spot => &mut self.spots,
            Kind::Rect => &mut self.rects,
        }
    }

    fn lists(&self) -> [(Kind, &Vec<Lamp>); 4] {
        [
            (Kind::Directional, &self.directionals),
            (Kind::Point, &self.points),
            (Kind::Spot, &self.spots),
            (Kind::Rect, &self.rects),
        ]
    }

    fn all(&self) -> impl Iterator<Item = &Lamp> {
        self.lists().into_iter().flat_map(|(_, list)| list)
    }

    fn find(&self, id: u32) -> Result<(Kind, usize)> {
        self.lists()
            .into_iter()
            .find_map(|(kind, list)| {
                let index = list.iter().position(|lamp| lamp.id == id)?;
                Some((kind, index))
            })
            .ok_or_else(|| {
                Failure(format!(
                    "`lightId` is {id}, but this engine has no such light. It was removed, or the \
                 id belongs to another engine or an earlier scene"
                ))
            })
    }

    /// Gives an id to every light of a rig that came from a file.
    pub(crate) fn adopt(&mut self, rig: &LightingRig) {
        #[cfg(feature = "assets")]
        self.clear_model_suns();
        for (kind, count) in [
            (Kind::Directional, rig.directionals.len()),
            (Kind::Point, rig.points.len()),
            (Kind::Spot, rig.spots.len()),
            (Kind::Rect, rig.rects.len()),
        ] {
            self.list(kind).clear();
            for _ in 0..count {
                self.add(kind);
            }
        }
    }

    /// Lights that follow one of `nodes`.
    pub(crate) fn following(&self, nodes: &[NodeId]) -> Vec<u32> {
        self.all()
            .filter(|lamp| lamp.node.is_some_and(|node| nodes.contains(&node)))
            .map(|lamp| lamp.id)
            .collect()
    }

    /// Whether any light follows a node.
    fn moves(&self) -> bool {
        #[cfg(feature = "assets")]
        if !self.model_suns.is_empty() {
            return true;
        }
        self.all().any(|lamp| lamp.node.is_some())
    }

    /// Resolve node-following lights into a live rig or a copied scene document.
    /// Both callers must observe the same placement and collapsed-basis rules.
    fn resolve_regular_poses(
        &self,
        scene: &Scene,
        directionals: &mut [DirectionalLight],
        points: &mut [PointLight],
        spots: &mut [SpotLight],
        rects: &mut [RectAreaLight],
    ) -> Result<()> {
        for (lamp, light) in self.directionals.iter().zip(directionals) {
            resolve_lamp(scene, lamp, light)?;
        }
        for (lamp, light) in self.points.iter().zip(points) {
            resolve_lamp(scene, lamp, light)?;
        }
        for (lamp, light) in self.spots.iter().zip(spots) {
            resolve_lamp(scene, lamp, light)?;
        }
        for (lamp, light) in self.rects.iter().zip(rects) {
            resolve_lamp(scene, lamp, light)?;
        }
        Ok(())
    }

    /// An explicit setSun / clearSun (or import) supersedes imported suns.
    #[cfg(feature = "assets")]
    pub(crate) fn clear_model_suns(&mut self) {
        self.model_suns.clear();
        self.sun_before_models = None;
    }
}

/// Numbers of a light, checked as they are read.
struct Numbers<'a>(&'a [f32]);

impl Numbers<'_> {
    fn take<const N: usize>(&mut self) -> Result<[f32; N]> {
        let (head, tail) = self
            .0
            .split_first_chunk::<N>()
            .ok_or("too few numbers for a light")?;
        self.0 = tail;
        Ok(*head)
    }

    fn position(&mut self) -> Result<Vec3> {
        let position = self.take::<3>()?;
        finite("position", &position)?;
        Ok(Vec3::from_array(position))
    }

    fn color_and_intensity(&mut self) -> Result<([f32; 3], f32)> {
        let color = self.take::<3>()?;
        nonnegative("color", &color)?;
        let [intensity] = self.take()?;
        nonnegative("intensity", &[intensity])?;
        Ok((color, intensity))
    }

    fn above_zero(&mut self, name: &str) -> Result<f32> {
        let value = self.take::<1>()?;
        positive(name, &value)?;
        Ok(value[0])
    }
}

fn directional(values: &[f32]) -> Result<DirectionalLight> {
    let mut values = Numbers(values);
    let [x, y, z] = values.take()?;
    let direction = direction("light direction", x, y, z)?;
    let (color, intensity) = values.color_and_intensity()?;
    Ok(DirectionalLight {
        direction,
        color,
        intensity,
    })
}

fn point(values: &[f32]) -> Result<PointLight> {
    let mut values = Numbers(values);
    let position = values.position()?;
    let (color, intensity) = values.color_and_intensity()?;
    Ok(PointLight {
        position,
        color,
        intensity,
        range: values.above_zero("range")?,
    })
}

fn spot(values: &[f32]) -> Result<SpotLight> {
    let mut values = Numbers(values);
    let position = values.position()?;
    let [x, y, z] = values.take()?;
    let direction = direction("spot direction", x, y, z)?;
    let (color, intensity) = values.color_and_intensity()?;
    let range = values.above_zero("range")?;
    let [inner_angle] = values.take()?;
    nonnegative("innerAngle", &[inner_angle])?;
    let outer_angle = values.above_zero("outerAngle")?;
    if inner_angle > outer_angle || outer_angle > std::f32::consts::PI {
        return Err(Failure(format!(
            "spot angles are {inner_angle} and {outer_angle}, expected half-angles in radians \
             with inner <= outer <= PI"
        )));
    }
    Ok(SpotLight {
        position,
        direction,
        color,
        intensity,
        range,
        inner_angle,
        outer_angle,
    })
}

fn rect(values: &[f32]) -> Result<RectAreaLight> {
    let mut values = Numbers(values);
    let position = values.position()?;
    let [x, y, z, w] = values.take()?;
    let orientation = Quat::new(w, x, y, z)
        .try_normalize()
        .ok_or("`rotation` is not a finite [x, y, z, w] that is not zero")?;
    let (color, intensity) = values.color_and_intensity()?;
    Ok(RectAreaLight {
        position,
        orientation,
        color,
        intensity,
        width: values.above_zero("width")?,
        height: values.above_zero("height")?,
    })
}

fn directional_numbers(light: &DirectionalLight) -> Vec<f32> {
    let mut all = light.direction.to_array().to_vec();
    all.extend(light.color);
    all.push(light.intensity);
    all
}

fn point_numbers(light: &PointLight) -> Vec<f32> {
    let mut all = light.position.to_array().to_vec();
    all.extend(light.color);
    all.extend([light.intensity, light.range]);
    all
}

fn spot_numbers(light: &SpotLight) -> Vec<f32> {
    let mut all = light.position.to_array().to_vec();
    all.extend(light.direction.to_array());
    all.extend(light.color);
    all.extend([
        light.intensity,
        light.range,
        light.inner_angle,
        light.outer_angle,
    ]);
    all
}

fn rect_numbers(light: &RectAreaLight) -> Vec<f32> {
    let q = light.orientation;
    let mut all = light.position.to_array().to_vec();
    all.extend([q.x, q.y, q.z, q.w]);
    all.extend(light.color);
    all.extend([light.intensity, light.width, light.height]);
    all
}

/// Drops the shadow of a removed light and moves the others along with their lights.
fn forget_shadow(shadows: &mut Vec<LightShadow>, index: usize) {
    shadows.retain(|shadow| shadow.light != index);
    for shadow in shadows {
        if shadow.light > index {
            shadow.light -= 1;
        }
    }
}

#[wasm_bindgen]
impl TriaEngine {
    /// Adds a `"directional"`, `"point"`, `"spot"` or `"rect"` light and returns its id.
    ///
    /// Directional lights take the direction towards them, color and intensity. Points take position, color, intensity and range. Spots take position, direction, color,
    /// intensity, range, inner and outer angle. Rectangles take position, rotation as
    /// `[x, y, z, w]`, color, intensity, width and height.
    pub fn add_light(&mut self, kind: &str, values: &[f32]) -> Result<u32> {
        let rig = &mut self.stage.lights;
        let kind = match kind {
            "directional" => {
                rig.directionals.push(directional(values)?);
                Kind::Directional
            }
            "point" => {
                rig.points.push(point(values)?);
                Kind::Point
            }
            "spot" => {
                rig.spots.push(spot(values)?);
                Kind::Spot
            }
            "rect" => {
                rig.rects.push(rect(values)?);
                Kind::Rect
            }
            _ => return Err(Failure(format!("unknown kind of light `{kind}`"))),
        };
        Ok(self.lights.add(kind))
    }

    /// Kind of a light: `"directional"`, `"point"`, `"spot"` or `"rect"`.
    pub fn light_kind(&self, id: u32) -> Result<String> {
        let name = match self.lights.find(id)?.0 {
            Kind::Directional => "directional",
            Kind::Point => "point",
            Kind::Spot => "spot",
            Kind::Rect => "rect",
        };
        Ok(name.to_string())
    }

    /// Authored attachment and shadow ownership of one regular light, without
    /// resolving its world pose, drawing, or changing the rig.
    ///
    /// The owned packet is `[node_present, node_id, shadow_present, near, bias]`.
    /// Presence flags are exactly 0 or 1; absent payload fields are +0. Node
    /// numbers (including 0) retain all u32 bits. Authored shadow settings are
    /// widened from f32 without the projection-time near clamp or bias offset.
    pub fn light_binding(&self, id: u32) -> Result<Vec<f64>> {
        let (kind, index) = self.lights.find(id)?;
        // Resolve the public ID through the current kind-local ordinal, not
        // through shadow insertion order or the numerically unrelated ID.
        let rig = &self.stage.lights;
        let (lamps, count, shadows): (&[Lamp], usize, &[LightShadow]) = match kind {
            Kind::Directional => (&self.lights.directionals, rig.directionals.len(), &[]),
            Kind::Point => (&self.lights.points, rig.points.len(), &rig.point_shadows),
            Kind::Spot => (&self.lights.spots, rig.spots.len(), &rig.spot_shadows),
            Kind::Rect => (&self.lights.rects, rig.rects.len(), &[]),
        };
        if lamps.len() != count
            || self
                .lights
                .all()
                .filter(|lamp| lamp.id == id)
                .nth(1)
                .is_some()
        {
            return Err("inconsistent regular light binding registry".into());
        }
        let lamp = lamps.get(index).ok_or("missing regular light binding")?;
        let mut packet = vec![0.0; 5];
        if let Some(node) = lamp.node {
            let number = self
                .node_numbers
                .get(&node)
                .copied()
                .ok_or("missing registered light binding node")?;
            if self.nodes.get(number).ok().copied() != Some(node)
                || self.stage.scene.node(node).is_none()
            {
                return Err("inconsistent registered light binding node".into());
            }
            packet[0] = 1.0;
            packet[1] = f64::from(number);
        }
        if shadows.iter().any(|shadow| shadow.light >= count) {
            return Err("inconsistent light binding shadow ordinal".into());
        }
        let mut selected = shadows.iter().filter(|shadow| shadow.light == index);
        if let Some(shadow) = selected.next() {
            if selected.next().is_some()
                || !shadow.near.is_finite()
                || shadow.near <= 0.0
                || !shadow.bias.is_finite()
                || shadow.bias < 0.0
            {
                return Err("invalid authored light binding shadow".into());
            }
            packet[2] = 1.0;
            packet[3] = f64::from(shadow.near);
            packet[4] = f64::from(shadow.bias);
        }
        Ok(packet)
    }

    /// Numbers of a light in the order that `add_light` takes.
    pub fn light_values(&self, id: u32) -> Result<Vec<f32>> {
        let rig = &self.stage.lights;
        Ok(match self.lights.find(id)? {
            (Kind::Directional, i) => directional_numbers(&rig.directionals[i]),
            (Kind::Point, i) => point_numbers(&rig.points[i]),
            (Kind::Spot, i) => spot_numbers(&rig.spots[i]),
            (Kind::Rect, i) => rect_numbers(&rig.rects[i]),
        })
    }

    /// Numbers of one light at its current node-resolved pose, without drawing
    /// or changing the live rig. The regular `light_values` remain the stored
    /// values for edits and rollback. Only this light's node is resolved.
    pub fn light_resolved_values(&self, id: u32) -> Result<Vec<f32>> {
        let scene = &self.stage.scene;
        let rig = &self.stage.lights;
        Ok(match self.lights.find(id)? {
            (Kind::Directional, i) => directional_numbers(&resolved_copy(
                scene,
                &self.lights.directionals[i],
                rig.directionals[i],
            )?),
            (Kind::Point, i) => point_numbers(&resolved_copy(
                scene,
                &self.lights.points[i],
                rig.points[i],
            )?),
            (Kind::Spot, i) => {
                spot_numbers(&resolved_copy(scene, &self.lights.spots[i], rig.spots[i])?)
            }
            (Kind::Rect, i) => {
                rect_numbers(&resolved_copy(scene, &self.lights.rects[i], rig.rects[i])?)
            }
        })
    }

    /// Replaces the numbers of a light.
    pub fn set_light(&mut self, id: u32, values: &[f32]) -> Result<()> {
        let rig = &mut self.stage.lights;
        match self.lights.find(id)? {
            (Kind::Directional, i) => rig.directionals[i] = directional(values)?,
            (Kind::Point, i) => rig.points[i] = point(values)?,
            (Kind::Spot, i) => rig.spots[i] = spot(values)?,
            (Kind::Rect, i) => rig.rects[i] = rect(values)?,
        }
        Ok(())
    }

    /// Lets a light follow a node, or stand still again without one.
    /// Detaching keeps the stored values; callers that want the current world
    /// pose before a draw can obtain it with `light_resolved_values`.
    pub fn attach_light(&mut self, id: u32, node: Option<u32>) -> Result<()> {
        let node = node.map(|node| self.nodes.get(node).copied()).transpose()?;
        let (kind, index) = self.lights.find(id)?;
        self.lights.list(kind)[index].node = node;
        Ok(())
    }

    /// Turns the shadow of a point or spot light on or off.
    pub fn set_light_shadow(&mut self, id: u32, on: bool, near: f32, bias: f32) -> Result<()> {
        let (kind, light) = self.lights.find(id)?;
        let rig = &mut self.stage.lights;
        let (shadows, limit, name) = match kind {
            Kind::Point => (&mut rig.point_shadows, 2, "point"),
            Kind::Spot => (&mut rig.spot_shadows, 4, "spot"),
            Kind::Directional | Kind::Rect if !on => return Ok(()),
            Kind::Directional => {
                let message = "a directional light cannot cast a shadow, only the sun can";
                return Err(Failure(message.into()));
            }
            Kind::Rect => return Err(Failure("a rect light cannot cast a shadow".into())),
        };
        if !on {
            shadows.retain(|shadow| shadow.light != light);
            return Ok(());
        }
        positive("shadow.near", &[near])?;
        nonnegative("shadow.bias", &[bias])?;
        let settings = LightShadow { light, near, bias };
        if let Some(shadow) = shadows.iter_mut().find(|shadow| shadow.light == light) {
            *shadow = settings;
        } else if shadows.len() < limit {
            shadows.push(settings);
        } else {
            return Err(Failure(format!(
                "{limit} {name} lights cast shadows already, which is the limit"
            )));
        }
        Ok(())
    }

    /// Removes a light with its shadow.
    pub fn remove_light(&mut self, id: u32) -> Result<()> {
        let (kind, index) = self.lights.find(id)?;
        let rig = &mut self.stage.lights;
        match kind {
            Kind::Directional => {
                rig.directionals.remove(index);
            }
            Kind::Point => {
                rig.points.remove(index);
                forget_shadow(&mut rig.point_shadows, index);
            }
            Kind::Spot => {
                rig.spots.remove(index);
                forget_shadow(&mut rig.spot_shadows, index);
            }
            Kind::Rect => {
                rig.rects.remove(index);
            }
        }
        self.lights.list(kind).remove(index);
        Ok(())
    }

    /// Ids of all directional, point, spot and rect lights. The sun has none.
    #[must_use]
    pub fn light_ids(&self) -> Vec<u32> {
        let mut all: Vec<u32> = self.lights.all().map(|lamp| lamp.id).collect();
        all.sort_unstable();
        all
    }

    /// Turns the sun off.
    pub fn clear_sun(&mut self) {
        #[cfg(feature = "assets")]
        self.lights.clear_model_suns();
        self.stage.lights.sun = None;
    }

    /// Sets the light from sky and ground.
    #[allow(clippy::too_many_arguments)]
    pub fn set_hemisphere(
        &mut self,
        sky_r: f32,
        sky_g: f32,
        sky_b: f32,
        ground_r: f32,
        ground_g: f32,
        ground_b: f32,
        intensity: f32,
    ) -> Result<()> {
        let light = HemisphereLight {
            sky_color: [sky_r, sky_g, sky_b],
            ground_color: [ground_r, ground_g, ground_b],
            intensity,
        };
        nonnegative("skyColor", &light.sky_color)?;
        nonnegative("groundColor", &light.ground_color)?;
        nonnegative("intensity", &[intensity])?;
        self.stage.lights.hemisphere = Some(light);
        Ok(())
    }

    /// Turns the light from sky and ground off.
    pub fn clear_hemisphere(&mut self) {
        self.stage.lights.hemisphere = None;
    }

    /// Sets the light that reaches every surface from everywhere.
    pub fn set_ambient(&mut self, r: f32, g: f32, b: f32) -> Result<()> {
        nonnegative("ambient color", &[r, g, b])?;
        self.ambient = Some([r, g, b]);
        Ok(())
    }

    /// Adopts a Radiance RGBE HDR environment, with bounded native decoding and
    /// spherical harmonic preparation. Invalid input leaves the previous IBL intact.
    /// No frame is drawn. The encoded data is not retained.
    pub fn set_hdr_environment(&mut self, bytes: &[u8], intensity: f32) -> Result<()> {
        nonnegative("HDR environment intensity", &[intensity])?;
        let image = decode_hdr(
            bytes,
            Limits {
                max_buffer_bytes: HDR_MAX_ENCODED_BYTES,
                max_image_dimension: HDR_MAX_DIMENSION,
                max_image_pixels: HDR_MAX_PIXELS as usize,
                ..Limits::default()
            },
        )?;
        self.set_hdr_environment_pixels(image.width, image.height, image.data, intensity)
    }

    /// Adopts owned equirectangular linear RGB f32 pixels as the environment.
    /// Positive dimensions up to 4096, at most 4 Mi pixels, and exactly three
    /// finite nonnegative values up to 65504 per pixel are required. Failed
    /// validation or preparation leaves the previous IBL intact.
    pub fn set_hdr_environment_pixels(
        &mut self,
        width: u32,
        height: u32,
        data: Vec<f32>,
        intensity: f32,
    ) -> Result<()> {
        let ibl = prepare_hdr_environment(width, height, data, intensity)?;
        self.stage.environment = Some(ibl);
        Ok(())
    }

    /// Turns image based lighting off.
    pub fn clear_ibl(&mut self) {
        self.stage.environment = None;
    }

    /// Turns cascaded shadows of the sun on.
    pub fn set_csm(
        &mut self,
        cascades: u32,
        resolution: u32,
        max_distance: f32,
        lambda: f32,
        depth_bias: f32,
        normal_bias: f32,
    ) -> Result<()> {
        let csm = CsmSettings {
            cascade_count: cascades as usize,
            resolution,
            max_distance,
            lambda,
            depth_bias,
            normal_bias,
        };
        csm.validate()?;
        self.stage.csm = Some(csm);
        Ok(())
    }

    /// Turns cascaded shadows off.
    pub fn clear_csm(&mut self) {
        self.stage.csm = None;
    }

    #[cfg(feature = "assets")]
    pub(crate) fn push_directional(&mut self, light: DirectionalLight) -> u32 {
        self.stage.lights.directionals.push(light);
        self.lights.add(Kind::Directional)
    }

    #[cfg(feature = "assets")]
    pub(crate) fn push_point(&mut self, light: PointLight) -> u32 {
        self.stage.lights.points.push(light);
        self.lights.add(Kind::Point)
    }

    #[cfg(feature = "assets")]
    pub(crate) fn push_spot(&mut self, light: SpotLight) -> u32 {
        self.stage.lights.spots.push(light);
        self.lights.add(Kind::Spot)
    }

    /// Remember the previous (possibly absent) sun and bind the model's
    /// first directional light to its own source node.
    #[cfg(feature = "assets")]
    pub(crate) fn add_model_sun(&mut self, node: NodeId, sun: Sun) {
        if self.lights.model_suns.is_empty() {
            self.lights.sun_before_models = self.stage.lights.sun;
        }
        self.lights.model_suns.push((node, sun));
        self.stage.lights.sun = Some(sun);
    }

    /// Removing the active sun restores the newest still-live model sun, or
    /// the earlier explicit scene sun. Rollback of a failed import uses this
    /// same path. Removing a model whose light was reparented keeps the light.
    #[cfg(feature = "assets")]
    pub(crate) fn remove_model_suns(&mut self, retired: &[NodeId]) {
        let before = self.lights.model_suns.len();
        self.lights
            .model_suns
            .retain(|(node, _)| !retired.contains(node));
        if self.lights.model_suns.len() == before {
            return;
        }
        if let Some((_, sun)) = self.lights.model_suns.last() {
            self.stage.lights.sun = Some(*sun);
            self.refresh_model_sun();
        } else {
            self.stage.lights.sun = self.lights.sun_before_models.take();
        }
    }

    #[cfg(feature = "assets")]
    pub(crate) fn current_model_sun(&self) -> Option<Sun> {
        let &(node, mut sun) = self.lights.model_suns.last()?;
        // The light looks along local -Z, while the sun direction points
        // towards the light (+Z). Keep the last direction if collapsed.
        if let Some(direction) = self
            .stage
            .scene
            .world_matrix(node)
            .ok()
            .and_then(|world| world.transform_vector(Vec3::Z).try_normalize())
        {
            sun.direction = direction;
        }
        Some(sun)
    }

    #[cfg(feature = "assets")]
    fn refresh_model_sun(&mut self) {
        if let Some(sun) = self.current_model_sun() {
            if let Some((_, active)) = self.lights.model_suns.last_mut() {
                *active = sun;
            }
            self.stage.lights.sun = Some(sun);
        }
    }

    /// Resolves attached regular lights into the document's own copies, without
    /// rendering or changing the live rig (including its last-drawn pose).
    pub(crate) fn resolve_document_lights(&self, doc: &mut SceneDocument) -> Result<()> {
        self.lights.resolve_regular_poses(
            &self.stage.scene,
            &mut doc.directionals,
            &mut doc.points,
            &mut doc.spots,
            &mut doc.rects,
        )
    }

    /// Copies the current world-resolved lights without advancing the live rig.
    pub(crate) fn resolved_export_lights(&self) -> Result<LightingRig> {
        let mut rig = self.stage.lights.clone();
        self.lights.resolve_regular_poses(
            &self.stage.scene,
            &mut rig.directionals,
            &mut rig.points,
            &mut rig.spots,
            &mut rig.rects,
        )?;
        #[cfg(feature = "assets")]
        if let Some(sun) = self.current_model_sun() {
            rig.sun = Some(sun);
        }
        Ok(rig)
    }

    /// Puts every light that follows a node where the node is now.
    pub(crate) fn move_lights(&mut self) -> Result<()> {
        if !self.lights.moves() {
            return Ok(());
        }
        let scene = &self.stage.scene;
        let rig = &mut self.stage.lights;
        self.lights.resolve_regular_poses(
            scene,
            &mut rig.directionals,
            &mut rig.points,
            &mut rig.spots,
            &mut rig.rects,
        )?;
        #[cfg(feature = "assets")]
        self.refresh_model_sun();
        Ok(())
    }
}

#[cfg(test)]
mod r54_hdr_environment_tests;
