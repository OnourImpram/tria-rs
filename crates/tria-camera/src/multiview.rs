//! Multi-view camera rigs without dependencies on rendering or device APIs.

use crate::{CameraError, PerspectiveCamera, compose, unproject_ray};
use tria_geometry::Ray;
use tria_math::{Mat4, Vec3};

/// A validated camera snapshot for one render or pick operation.
///
/// Pass the separate view and projection matrices and the eye position to a
/// stage's camera-aware frame extraction. Both cube and stereo rigs return
/// this type; it uses the same right-handed, [0, 1] depth convention as
/// [PerspectiveCamera]. Rays start at the near plane.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CameraView {
    eye: Vec3,
    view: Mat4,
    projection: Mat4,
    view_projection: Mat4,
}

impl CameraView {
    fn new(eye: Vec3, view: Mat4, projection: Mat4) -> Result<Self, CameraError> {
        if !eye.is_finite() || !view.is_affine() {
            return Err(CameraError::InvalidView);
        }
        Ok(Self {
            eye,
            view,
            projection,
            view_projection: compose(projection, view)?,
        })
    }

    /// Camera eye in world coordinates.
    #[must_use]
    pub const fn eye(self) -> Vec3 {
        self.eye
    }

    /// World-to-view matrix.
    #[must_use]
    pub const fn view_matrix(self) -> Mat4 {
        self.view
    }

    /// View-to-clip matrix.
    #[must_use]
    pub const fn projection_matrix(self) -> Mat4 {
        self.projection
    }

    /// Projection multiplied by view.
    #[must_use]
    pub const fn view_projection_matrix(self) -> Mat4 {
        self.view_projection
    }

    /// World-space ray starting at the near plane, with positive NDC Y up.
    /// Coordinates outside the viewport are allowed.
    pub fn ray_from_ndc(self, x: f32, y: f32) -> Result<Ray, CameraError> {
        unproject_ray(self.view, self.projection, x, y)
    }
}

/// World-axis face of a cube, in conventional cubemap layer order.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum CubeFace {
    /// Along +X.
    PositiveX,
    /// Along -X.
    NegativeX,
    /// Along +Y.
    PositiveY,
    /// Along -Y.
    NegativeY,
    /// Along +Z.
    PositiveZ,
    /// Along -Z.
    NegativeZ,
}

impl CubeFace {
    /// Layer order +X, -X, +Y, -Y, +Z, -Z.
    pub const ALL: [Self; 6] = [
        Self::PositiveX,
        Self::NegativeX,
        Self::PositiveY,
        Self::NegativeY,
        Self::PositiveZ,
        Self::NegativeZ,
    ];

    /// Index in [Self::ALL] and [CubeCamera::faces].
    #[must_use]
    pub const fn index(self) -> usize {
        self as usize
    }

    /// Unit direction of the camera's optical axis.
    #[must_use]
    pub fn forward(self) -> Vec3 {
        match self {
            Self::PositiveX => Vec3::X,
            Self::NegativeX => -Vec3::X,
            Self::PositiveY => Vec3::Y,
            Self::NegativeY => -Vec3::Y,
            Self::PositiveZ => Vec3::Z,
            Self::NegativeZ => -Vec3::Z,
        }
    }

    /// Unit up direction of this right-handed capture view.
    ///
    /// With positive NDC Y up and image rows ordered top-to-bottom, the six
    /// captures can be mapped to standard major-axis cubemap coordinates by
    /// vertically flipping each image. The Y flip is not done by this rig.
    #[must_use]
    pub fn up(self) -> Vec3 {
        match self {
            Self::PositiveY => Vec3::Z,
            Self::NegativeY => -Vec3::Z,
            _ => -Vec3::Y,
        }
    }
}

/// Six square perspective cameras with 90° fields of view at a shared eye.
///
/// Each face has a right-handed view and the layer order of [CubeFace::ALL].
/// This is a mathematical capture rig: it does not allocate render targets,
/// write cube textures, filter reflections or manage an environment map.
/// When using rendered top-left-origin images as cube texture faces, flip
/// rows as documented by [CubeFace::up].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CubeCamera {
    eye: Vec3,
    near: f32,
    far: f32,
    faces: [CameraView; 6],
}

impl CubeCamera {
    /// Constructs six views with the given world-space eye and positive near
    /// and far clipping distances. Rejects non-finite positions or invalid clips.
    pub fn new(eye: Vec3, near: f32, far: f32) -> Result<Self, CameraError> {
        let projection = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, near, far)
            .ok_or(CameraError::InvalidProjection)?;
        let camera = |face: CubeFace| {
            let forward = face.forward();
            let up = face.up();
            let side = forward.cross(up);
            // Build the rigid view directly from axes; eye + forward can
            // round back to eye when world coordinates become large.
            let view = Mat4::from_cols([
                side.x,
                up.x,
                -forward.x,
                0.0,
                side.y,
                up.y,
                -forward.y,
                0.0,
                side.z,
                up.z,
                -forward.z,
                0.0,
                -side.dot(eye),
                -up.dot(eye),
                forward.dot(eye),
                1.0,
            ]);
            CameraView::new(eye, view, projection)
        };
        Ok(Self {
            eye,
            near,
            far,
            faces: [
                camera(CubeFace::PositiveX)?,
                camera(CubeFace::NegativeX)?,
                camera(CubeFace::PositiveY)?,
                camera(CubeFace::NegativeY)?,
                camera(CubeFace::PositiveZ)?,
                camera(CubeFace::NegativeZ)?,
            ],
        })
    }

    /// Position shared by the six capture views.
    #[must_use]
    pub const fn eye(&self) -> Vec3 {
        self.eye
    }

    /// Near and far clip distances of each face.
    #[must_use]
    pub const fn clip_distances(&self) -> [f32; 2] {
        [self.near, self.far]
    }

    /// Changes all six views atomically, retaining the previous views on error.
    pub fn set_eye(&mut self, eye: Vec3) -> Result<(), CameraError> {
        *self = Self::new(eye, self.near, self.far)?;
        Ok(())
    }

    /// Changes near and far clip distances atomically.
    pub fn set_clip_distances(&mut self, near: f32, far: f32) -> Result<(), CameraError> {
        *self = Self::new(self.eye, near, far)?;
        Ok(())
    }

    /// Validated capture view of one face.
    #[must_use]
    pub const fn face(&self, face: CubeFace) -> CameraView {
        self.faces[face.index()]
    }

    /// Six validated views ordered according to [CubeFace::ALL].
    #[must_use]
    pub const fn faces(&self) -> [CameraView; 6] {
        self.faces
    }
}

/// Which eye a stereo view represents, relative to the central camera.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StereoEye {
    /// Eye displaced along the central camera's negative right axis.
    Left,
    /// Eye displaced along the central camera's positive right axis.
    Right,
}

/// Two perspective cameras with parallel view axes and optional off-axis convergence.
///
/// The stereo rig derives per-eye projections from a center camera. Equal
/// image positions occur on the entire convergence plane, and corresponding
/// points have the same vertical position at every depth (no toe-in). With
/// no convergence distance, the symmetric frusta converge only at infinity.
/// Aspect ratio is per eye, not the combined side-by-side viewport. This type
/// provides camera math, not WebXR sessions, headset optics or presentation.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StereoCamera {
    center: PerspectiveCamera,
    eye_separation: f32,
    convergence_distance: Option<f32>,
    views: [CameraView; 2],
}

impl StereoCamera {
    /// Derives two eye views. Separation is finite and nonnegative; zero
    /// creates identical views. Convergence is a positive finite distance from
    /// the midpoint along the center forward axis, or None for infinity.
    ///
    /// The convergence plane may be outside the clip range. Invalid optical
    /// parameters or unrepresentable matrices return InvalidProjection;
    /// a baseline distorted by more than one percent in the represented eye
    /// positions or view matrices returns InvalidView.
    pub fn new(
        center: PerspectiveCamera,
        eye_separation: f32,
        convergence_distance: Option<f32>,
    ) -> Result<Self, CameraError> {
        let half = eye_separation * 0.5;
        if !eye_separation.is_finite()
            || eye_separation < 0.0
            || convergence_distance.is_some_and(|distance| !distance.is_finite() || distance <= 0.0)
        {
            return Err(CameraError::InvalidProjection);
        }
        if eye_separation > 0.0 && half == 0.0 {
            return Err(CameraError::InvalidView);
        }

        let view = center.view_matrix()?;
        let projection = center.projection_matrix()?;
        let side = Vec3::new(view.elements[0], view.elements[4], view.elements[8]);
        let stereo_eye = |offset| {
            let mut view = view;
            let eye = center.eye() + side * offset;
            let initial_translation = view.elements[12];
            // Displace the camera along +X in its own frame, without toe-in.
            view.elements[12] -= offset;
            let represented_offset = initial_translation - view.elements[12];
            if offset != 0.0 {
                // Refuse a baseline that is effectively a different camera
                // separation because its world position or matrix rounded to
                // a larger or smaller representable step.
                let tolerance = offset.abs() * 0.01;
                let expected = side * offset;
                let actual = eye - center.eye();
                if !eye.is_finite()
                    || eye == center.eye()
                    || (represented_offset - offset).abs() > tolerance
                    || (actual - expected).length() > tolerance
                {
                    return Err(CameraError::InvalidView);
                }
            }
            let mut projection = projection;
            // x_NDC = p00 * x_view / depth - p02. At the midpoint on
            // the convergence plane, x_view = -offset, so this shear
            // intentionally cancels the binocular disparity.
            if let Some(distance) = convergence_distance {
                projection.elements[8] = (-f64::from(projection.elements[0])
                    * f64::from(represented_offset)
                    / f64::from(distance)) as f32;
            }
            CameraView::new(eye, view, projection)
        };
        Ok(Self {
            center,
            eye_separation,
            convergence_distance,
            views: [stereo_eye(-half)?, stereo_eye(half)?],
        })
    }

    /// Perspective camera from which both views were derived.
    #[must_use]
    pub const fn center(&self) -> PerspectiveCamera {
        self.center
    }

    /// Distance between the eyes in world units.
    #[must_use]
    pub const fn eye_separation(&self) -> f32 {
        self.eye_separation
    }

    /// Distance to zero disparity, with None indicating infinity.
    #[must_use]
    pub const fn convergence_distance(&self) -> Option<f32> {
        self.convergence_distance
    }

    /// Atomically replaces the center camera and updates both views.
    pub fn set_center(&mut self, center: PerspectiveCamera) -> Result<(), CameraError> {
        *self = Self::new(center, self.eye_separation, self.convergence_distance)?;
        Ok(())
    }

    /// Atomically updates separation and convergence, retaining the prior
    /// settings on error.
    pub fn set_parameters(
        &mut self,
        separation: f32,
        convergence_distance: Option<f32>,
    ) -> Result<(), CameraError> {
        *self = Self::new(self.center, separation, convergence_distance)?;
        Ok(())
    }

    /// The selected eye's view.
    #[must_use]
    pub const fn eye(&self, eye: StereoEye) -> CameraView {
        match eye {
            StereoEye::Left => self.views[0],
            StereoEye::Right => self.views[1],
        }
    }

    /// Both views, ordered left then right.
    #[must_use]
    pub const fn views(&self) -> [CameraView; 2] {
        self.views
    }
}
