//! Picks a node with the pointer and moves it in a plane.
use tria_geometry::{Ray, Topology};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, FrameError, Pick, Stage};
use tria_scene::{NodeId, Scene, SceneError};

/// Plane in which [`DragControls`] moves a node.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum DragPlane {
    /// Faces the camera, so the node follows the pointer in every direction.
    #[default]
    View,
    /// Level, so the node keeps its height, for furniture and pieces on a board.
    Ground,
}

/// Moves nodes with the pointer. The point where a node was taken stays under it.
///
/// Rays come from `ray_from_ndc` of either camera. Parents may be moved, turned and scaled.
///
/// ```
/// use tria_camera::PerspectiveCamera;
/// use tria_extras::DragControls;
/// use tria_geometry::MeshData;
/// use tria_math::Vec3;
/// use tria_render::{Material, Stage};
/// use tria_scene::Node;
/// let mut stage = Stage::default();
/// let mesh = stage.meshes.insert(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
/// let material = stage.materials.insert(Material::default());
/// let ball = stage.scene.add_root(Node::new("box")).unwrap();
/// stage.attach(ball, mesh, material).unwrap();
/// let camera =
///     PerspectiveCamera::new(Vec3::Z * 5.0, Vec3::ZERO, Vec3::Y, 0.9, 1.6, 0.1, 100.0).unwrap();
///
/// let mut drag = DragControls::default();
/// // Pointer pressed: takes what is under it.
/// let looking = camera.target() - camera.eye();
/// let pressed = camera.ray_from_ndc(0.0, 0.0).unwrap();
/// assert_eq!(drag.press(&stage, pressed, looking).unwrap(), Some(ball));
/// // Pointer moved.
/// let moved = camera.ray_from_ndc(0.5, 0.0).unwrap();
/// assert!(drag.drag(&mut stage.scene, moved).unwrap());
/// assert!(stage.scene.node(ball).unwrap().transform().translation().x > 1.0);
/// // Pointer released.
/// assert_eq!(drag.release(), Some(ball));
/// ```
#[derive(Clone, Debug, Default, PartialEq)]
pub struct DragControls {
    /// Plane of the next drag.
    pub plane: DragPlane,
    held: Option<Held>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
struct Held {
    node: NodeId,
    normal: Vec3,
    /// Where the node was taken.
    point: Vec3,
    /// From there to the origin of the node.
    offset: Vec3,
}

impl DragControls {
    /// Takes the nearest node that the ray meets, and returns it. Back faces that are not
    /// drawn, hidden nodes, lines and points let the ray pass.
    ///
    /// `looking` is the direction of view, target minus eye. Transparent surfaces count.
    pub fn press(
        &mut self,
        stage: &Stage,
        ray: Ray,
        looking: Vec3,
    ) -> Result<Option<NodeId>, FrameError> {
        self.held = None;
        let Some(hit) = first_drawn(stage, ray)? else {
            return Ok(None);
        };
        self.grab(&stage.scene, hit.node, hit.position, looking)
            .map_err(|_| FrameError::Transform(hit.node))?;
        Ok(Some(hit.node))
    }

    /// Takes `node` at a world position `point`. Use it after a pick of your own, or to move a
    /// parent when one of its children is hit.
    pub fn grab(
        &mut self,
        scene: &Scene,
        node: NodeId,
        point: Vec3,
        looking: Vec3,
    ) -> Result<(), SceneError> {
        let normal = match self.plane {
            DragPlane::View => looking.try_normalize(),
            DragPlane::Ground => Some(Vec3::Y),
        };
        let origin = scene.world_matrix(node)?.transform_point(Vec3::ZERO);
        let (Some(normal), Some(origin), true) = (normal, origin, point.is_finite()) else {
            return Err(SceneError::InvalidTransform);
        };
        self.held = Some(Held {
            node,
            normal,
            point,
            offset: origin - point,
        });
        Ok(())
    }

    /// Node that is being moved.
    #[must_use]
    pub fn held(&self) -> Option<NodeId> {
        self.held.map(|held| held.node)
    }

    /// Moves the node so that the point where it was taken lies on the ray. Returns `false`
    /// when nothing is held or the ray does not meet the plane, as above the horizon.
    pub fn drag(&self, scene: &mut Scene, ray: Ray) -> Result<bool, SceneError> {
        let Some(held) = self.held else {
            return Ok(false);
        };
        let distance = (held.point - ray.origin()).dot(held.normal);
        let distance = distance / ray.direction().dot(held.normal);
        let place = ray.at(distance) + held.offset;
        if !distance.is_finite() || distance < 0.0 || !place.is_finite() {
            return Ok(false);
        }
        let parent = scene.node(held.node).ok_or(SceneError::MissingNode)?;
        let parent = match parent.parent() {
            Some(parent) => scene.world_matrix(parent)?,
            None => Mat4::IDENTITY,
        };
        let local = parent.inverse().and_then(|m| m.transform_point(place));
        let local = local.ok_or(SceneError::InvalidTransform)?;
        let mut node = scene.node_mut(held.node).ok_or(SceneError::MissingNode)?;
        node.transform_mut().set_translation(local);
        Ok(true)
    }

    /// Lets go and returns what was held.
    pub fn release(&mut self) -> Option<NodeId> {
        self.held.take().map(|held| held.node)
    }
}

/// Nearest hit on a face that the renderers draw.
fn first_drawn(stage: &Stage, mut ray: Ray) -> Result<Option<Pick>, FrameError> {
    let mut frame = stage.extract(Mat4::IDENTITY, ray.origin(), false)?;
    // The same rule as in the renderers: a mirrored model shows both sides.
    let both_sides = |draw: &Draw| {
        let [x, y, z] = [Vec3::X, Vec3::Y, Vec3::Z].map(|v| draw.model.transform_vector(v));
        draw.material.double_sided || x.cross(y).dot(z) < 0.0
    };
    frame
        .draws
        .retain(|draw| draw.mesh.topology() == Topology::TriangleList);
    let picker = frame.picker()?;
    // Each step passes at least one face, so this ends long before the limit.
    for _ in 0..4096 {
        let Some(hit) = picker.pick(ray) else {
            return Ok(None);
        };
        let draw = &frame.draws[hit.draw];
        let corner = |i: usize| {
            let index = draw.mesh.indices()[hit.triangle * 3 + i] as usize;
            draw.mesh.vertices()[index].position
        };
        let [a, b, c] = [corner(0), corner(1), corner(2)];
        let [ab, ac] = [b - a, c - a].map(|edge| draw.model.transform_vector(edge));
        if both_sides(draw) || ab.cross(ac).dot(ray.direction()) < 0.0 {
            return Ok(Some(hit));
        }
        // Behind this face, by more than the rounding of its position.
        let [x, y, z] = hit.position.to_array().map(f32::abs);
        let skip = (x.max(y).max(z) + hit.distance) * 1e-6;
        let next = Ray::new(ray.at(hit.distance + skip.max(1e-6)), ray.direction());
        ray = next.ok_or(FrameError::InvalidCamera)?;
    }
    Ok(None)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_camera::{OrthographicCamera, PerspectiveCamera};
    use tria_geometry::MeshData;
    use tria_math::Quat;
    use tria_render::Material;
    use tria_scene::{Node, Transform};

    /// A small box under a turned, mirrored and unevenly scaled parent.
    fn stage() -> (Stage, NodeId, NodeId) {
        let mut stage = Stage::default();
        let mut parent = Node::new("parent");
        *parent.transform_mut() = Transform::new(
            Vec3::new(1.0, -2.0, 0.5),
            Quat::from_axis_angle(Vec3::new(1.0, 2.0, -0.5), 1.1).unwrap(),
            Vec3::new(2.0, -0.5, 3.0),
        );
        let parent = stage.scene.add_root(parent).unwrap();
        let mut child = Node::new("box");
        child
            .transform_mut()
            .set_translation(Vec3::new(0.3, 0.8, -0.2));
        let child = stage.scene.add_child(parent, child).unwrap();
        let mesh = MeshData::cuboid(0.6, 0.6, 0.6).unwrap();
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(Material::default());
        stage.attach(child, mesh, material).unwrap();
        (stage, parent, child)
    }

    fn origin(stage: &Stage, node: NodeId) -> Vec3 {
        let world = stage.scene.world_matrix(node).unwrap();
        world.transform_point(Vec3::ZERO).unwrap()
    }

    #[test]
    fn the_point_taken_stays_under_the_pointer_below_a_scaled_parent() {
        for plane in [DragPlane::View, DragPlane::Ground] {
            let (mut stage, parent, child) = stage();
            let start = origin(&stage, child);
            let eye = start + Vec3::new(2.0, 5.0, 6.0);
            let camera = PerspectiveCamera::new(eye, start, Vec3::Y, 0.8, 1.5, 0.1, 100.0).unwrap();
            let fixed = *stage.scene.node(parent).unwrap().transform();
            let mut drag = DragControls {
                plane,
                ..Default::default()
            };
            let from = camera.ray_from_ndc(0.02, 0.03).unwrap();
            let taken = drag.press(&stage, from, start - eye).unwrap();
            assert_eq!((taken, drag.held()), (Some(child), Some(child)));
            let hit = first_drawn(&stage, from).unwrap().unwrap().position;
            for cursor in [[0.5, 0.4], [-0.6, -0.7], [0.3, 0.2]] {
                let ray = camera.ray_from_ndc(cursor[0], cursor[1]).unwrap();
                assert!(drag.drag(&mut stage.scene, ray).unwrap());
                let step = origin(&stage, child) - start;
                let matrix = camera.view_projection_matrix().unwrap();
                let seen = matrix.transform_point(hit + step).unwrap();
                assert!((seen.x - cursor[0]).hypot(seen.y - cursor[1]) < 1e-3);
                let off = match plane {
                    DragPlane::View => step.dot((start - eye).try_normalize().unwrap()),
                    DragPlane::Ground => step.y,
                };
                assert!(off.abs() < 1e-4, "{plane:?} {step:?}");
            }
            // Back where it was taken, nothing is lost.
            drag.drag(&mut stage.scene, from).unwrap();
            assert!((origin(&stage, child) - start).length() < 1e-4);
            assert_eq!(*stage.scene.node(parent).unwrap().transform(), fixed);
            assert_eq!(drag.release(), Some(child));
            assert!(!drag.drag(&mut stage.scene, from).unwrap());
        }
    }

    #[test]
    fn a_ray_passes_faces_that_are_not_drawn() {
        let (mut stage, _, child) = stage();
        let start = origin(&stage, child);
        let mesh = stage.meshes.insert(MeshData::plane(4.0, 4.0).unwrap());
        let wall = |double_sided| Material {
            double_sided,
            ..Default::default()
        };
        let materials = [false, true].map(|sides| stage.materials.insert(wall(sides)));
        let camera = OrthographicCamera::new(
            start - Vec3::Z * 5.0,
            start,
            Vec3::Y,
            -2.0,
            2.0,
            -2.0,
            2.0,
            0.1,
            10.0,
        )
        .unwrap();
        let ray = camera.ray_from_ndc(0.0, 0.0).unwrap();
        // Ten planes in front that show their back, then one that shows both sides.
        let mut last = None;
        for i in 0..11 {
            let mut node = Node::new("wall");
            let place = start - Vec3::Z * (4.0 - 0.1 * i as f32);
            node.transform_mut().set_translation(place);
            let node = stage.scene.add_root(node).unwrap();
            let sides = materials[usize::from(i == 10)];
            if i == 10 {
                let hit = DragControls::default().press(&stage, ray, Vec3::Z);
                assert_eq!(hit.unwrap(), Some(child));
            }
            stage.attach(node, mesh, sides).unwrap();
            last = Some(node);
        }
        let mut drag = DragControls::default();
        assert_eq!(drag.press(&stage, ray, Vec3::Z).unwrap(), last);
        let aside = camera.ray_from_ndc(3.0, 0.0).unwrap();
        assert_eq!(drag.press(&stage, aside, Vec3::Z).unwrap(), None);
        assert_eq!(drag.held(), None);
    }

    #[test]
    fn a_parent_can_be_moved_and_bad_input_changes_nothing() {
        let (mut stage, parent, child) = stage();
        let mut drag = DragControls {
            plane: DragPlane::Ground,
            ..Default::default()
        };
        let point = origin(&stage, child);
        drag.grab(&stage.scene, parent, point, Vec3::ZERO).unwrap();
        let ray = |to: Vec3| Ray::new(point + Vec3::Y * 3.0, to).unwrap();
        assert!(
            drag.drag(&mut stage.scene, ray(-Vec3::Y + Vec3::X))
                .unwrap()
        );
        assert!((origin(&stage, child) - point - Vec3::X * 3.0).length() < 1e-4);
        let before = *stage.scene.node(parent).unwrap().transform();
        for up in [Vec3::Y, Vec3::X] {
            assert!(!drag.drag(&mut stage.scene, ray(up)).unwrap());
        }
        assert_eq!(*stage.scene.node(parent).unwrap().transform(), before);
        stage.scene.remove_subtree(parent).unwrap();
        let gone = drag.drag(&mut stage.scene, ray(-Vec3::Y));
        assert_eq!(gone, Err(SceneError::MissingNode));
        let free = DragControls::default().grab(&stage.scene, parent, point, Vec3::Z);
        assert_eq!(free, Err(SceneError::MissingNode));
    }
}
