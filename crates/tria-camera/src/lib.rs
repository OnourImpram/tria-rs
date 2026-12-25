//! Camera models with explicit right-handed and WebGPU depth conventions.

mod controls;
mod controls_arcball;
mod controls_extra;
mod controls_pointer;
mod multiview;

pub use controls::OrbitControls;
pub use controls_arcball::ArcballControls;
pub use controls_extra::{CameraRig, CameraShake, FlyControls};
pub use controls_pointer::{PanMode, PointerControls, TrackballControls};
pub use multiview::{CameraView, CubeCamera, CubeFace, StereoCamera, StereoEye};
use tria_geometry::Ray;
use tria_math::{Mat4, Vec3};

/// Camera configuration error.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CameraError {
    /// Projection parameters are invalid.
    InvalidProjection,
    /// Eye, target and up do not define a stable view frame.
    InvalidView,
    /// Non-finite input, zero viewport dimensions or an invalid sub-viewport.
    InvalidViewport,
}

impl std::fmt::Display for CameraError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::InvalidView => "invalid camera pose: eye and target must differ, up must not be parallel to the view direction, and every value must be finite",
            Self::InvalidProjection => "invalid projection: use 0 < fov_y < PI in radians, aspect = width / height > 0 and 0 < near < far; stereo separation must be finite and nonnegative, convergence positive and finite or unspecified",
            Self::InvalidViewport => "invalid viewport: width and height must be above 0 and coordinates finite",
        })
    }
}

impl std::error::Error for CameraError {}

/// Converts top-left-origin screen coordinates to normalized device coordinates.
/// The viewport edges map to ±1. Add 0.5 to integer pixel indices for pixel centers.
pub fn screen_to_ndc(x: f32, y: f32, width: u32, height: u32) -> Result<[f32; 2], CameraError> {
    if width == 0 || height == 0 {
        return Err(CameraError::InvalidViewport);
    }
    let ndc = [
        (x / width as f32) * 2.0 - 1.0,
        1.0 - (y / height as f32) * 2.0,
    ];
    ndc.iter()
        .all(|v| v.is_finite())
        .then_some(ndc)
        .ok_or(CameraError::InvalidViewport)
}

fn unproject_ray(view: Mat4, projection: Mat4, x: f32, y: f32) -> Result<Ray, CameraError> {
    if !x.is_finite() || !y.is_finite() {
        return Err(CameraError::InvalidViewport);
    }
    let projection_inverse = projection.inverse().ok_or(CameraError::InvalidProjection)?;
    let view_inverse = view.inverse().ok_or(CameraError::InvalidView)?;
    let point = |z| {
        projection_inverse
            .transform_point(Vec3::new(x, y, z))
            .ok_or(CameraError::InvalidProjection)
    };
    let near = point(0.0)?;
    // Unproject halfway in NDC. This avoids the cancellation at z=1 for
    // large far-to-near ratios. Subtract in view space before translating.
    let direction = view_inverse.transform_vector(point(0.5)? - near);
    let origin = view_inverse
        .transform_point(near)
        .ok_or(CameraError::InvalidView)?;
    Ray::new(origin, direction).ok_or(CameraError::InvalidView)
}

fn compose(projection: Mat4, view: Mat4) -> Result<Mat4, CameraError> {
    let matrix = projection.mul_mat4(view);
    matrix
        .is_finite()
        .then_some(matrix)
        .ok_or(CameraError::InvalidProjection)
}

/// Perspective camera using a right-handed view and WebGPU [0, 1] depth.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PerspectiveCamera {
    eye: Vec3,
    target: Vec3,
    up: Vec3,
    fov_y: f32,
    aspect: f32,
    near: f32,
    far: f32,
}

impl PerspectiveCamera {
    /// Creates a perspective camera.
    pub fn new(
        eye: Vec3,
        target: Vec3,
        up: Vec3,
        fov_y: f32,
        aspect: f32,
        near: f32,
        far: f32,
    ) -> Result<Self, CameraError> {
        Mat4::perspective_rh_zo(fov_y, aspect, near, far).ok_or(CameraError::InvalidProjection)?;
        Mat4::look_at_rh(eye, target, up).ok_or(CameraError::InvalidView)?;

        Ok(Self {
            eye,
            target,
            up,
            fov_y,
            aspect,
            near,
            far,
        })
    }

    /// View matrix.
    pub fn view_matrix(self) -> Result<Mat4, CameraError> {
        Mat4::look_at_rh(self.eye, self.target, self.up).ok_or(CameraError::InvalidView)
    }

    /// Projection matrix.
    pub fn projection_matrix(self) -> Result<Mat4, CameraError> {
        Mat4::perspective_rh_zo(self.fov_y, self.aspect, self.near, self.far)
            .ok_or(CameraError::InvalidProjection)
    }

    /// Projection multiplied by view.
    pub fn view_projection_matrix(self) -> Result<Mat4, CameraError> {
        compose(self.projection_matrix()?, self.view_matrix()?)
    }

    /// Changes the pose atomically. Invalid frames leave the prior pose intact.
    pub fn set_view(&mut self, eye: Vec3, target: Vec3, up: Vec3) -> Result<(), CameraError> {
        Mat4::look_at_rh(eye, target, up).ok_or(CameraError::InvalidView)?;
        self.eye = eye;
        self.target = target;
        self.up = up;
        Ok(())
    }

    /// Unbounded world-space ray starting on the near plane at the specified
    /// NDC position. Positive Y is up. Coordinates outside the viewport are allowed.
    pub fn ray_from_ndc(self, x: f32, y: f32) -> Result<Ray, CameraError> {
        unproject_ray(self.view_matrix()?, self.projection_matrix()?, x, y)
    }

    /// Camera look-at target.
    #[must_use]
    pub const fn target(&self) -> Vec3 {
        self.target
    }

    /// User-specified up direction.
    #[must_use]
    pub const fn up(&self) -> Vec3 {
        self.up
    }

    /// Near and far clipping distances in view space.
    #[must_use]
    pub const fn clip_distances(&self) -> [f32; 2] {
        [self.near, self.far]
    }

    /// Vertical field of view in radians.
    #[must_use]
    pub const fn fov_y(&self) -> f32 {
        self.fov_y
    }

    /// Horizontal to vertical aspect ratio.
    #[must_use]
    pub const fn aspect(&self) -> f32 {
        self.aspect
    }

    /// Updates aspect ratio after validating it.
    pub fn set_aspect(&mut self, aspect: f32) -> Result<(), CameraError> {
        Mat4::perspective_rh_zo(self.fov_y, aspect, self.near, self.far)
            .ok_or(CameraError::InvalidProjection)?;
        self.aspect = aspect;
        Ok(())
    }

    /// Camera eye position.
    #[must_use]
    pub const fn eye(&self) -> Vec3 {
        self.eye
    }
}

/// Orthographic camera using a right-handed view and WebGPU [0, 1] depth.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct OrthographicCamera {
    eye: Vec3,
    target: Vec3,
    up: Vec3,
    left: f32,
    right: f32,
    bottom: f32,
    top: f32,
    near: f32,
    far: f32,
}

impl OrthographicCamera {
    /// Camera eye position.
    #[must_use]
    pub const fn eye(&self) -> Vec3 {
        self.eye
    }

    /// Left, right, bottom and top clipping coordinates in view space.
    #[must_use]
    pub const fn bounds(&self) -> [f32; 4] {
        [self.left, self.right, self.bottom, self.top]
    }

    /// Changes the pose atomically. Invalid frames leave the prior pose intact.
    pub fn set_view(&mut self, eye: Vec3, target: Vec3, up: Vec3) -> Result<(), CameraError> {
        Mat4::look_at_rh(eye, target, up).ok_or(CameraError::InvalidView)?;
        self.eye = eye;
        self.target = target;
        self.up = up;
        Ok(())
    }

    /// Unbounded world-space ray starting on the near plane at the specified
    /// NDC position. Positive Y is up. Coordinates outside the viewport are allowed.
    pub fn ray_from_ndc(self, x: f32, y: f32) -> Result<Ray, CameraError> {
        unproject_ray(self.view_matrix()?, self.projection_matrix()?, x, y)
    }

    /// Camera look-at target.
    #[must_use]
    pub const fn target(&self) -> Vec3 {
        self.target
    }

    /// User-specified up direction.
    #[must_use]
    pub const fn up(&self) -> Vec3 {
        self.up
    }

    /// Near and far clipping distances in view space.
    #[must_use]
    pub const fn clip_distances(&self) -> [f32; 2] {
        [self.near, self.far]
    }

    /// Creates an orthographic camera.
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        eye: Vec3,
        target: Vec3,
        up: Vec3,
        left: f32,
        right: f32,
        bottom: f32,
        top: f32,
        near: f32,
        far: f32,
    ) -> Result<Self, CameraError> {
        Mat4::orthographic_rh_zo(left, right, bottom, top, near, far)
            .ok_or(CameraError::InvalidProjection)?;
        Mat4::look_at_rh(eye, target, up).ok_or(CameraError::InvalidView)?;

        Ok(Self {
            eye,
            target,
            up,
            left,
            right,
            bottom,
            top,
            near,
            far,
        })
    }

    /// View matrix.
    pub fn view_matrix(self) -> Result<Mat4, CameraError> {
        Mat4::look_at_rh(self.eye, self.target, self.up).ok_or(CameraError::InvalidView)
    }

    /// Projection matrix.
    pub fn projection_matrix(self) -> Result<Mat4, CameraError> {
        Mat4::orthographic_rh_zo(
            self.left,
            self.right,
            self.bottom,
            self.top,
            self.near,
            self.far,
        )
        .ok_or(CameraError::InvalidProjection)
    }

    /// Projection multiplied by view.
    pub fn view_projection_matrix(self) -> Result<Mat4, CameraError> {
        compose(self.projection_matrix()?, self.view_matrix()?)
    }
}

#[cfg(test)]
mod tests {
    use super::{CameraError, PerspectiveCamera};
    use tria_math::Vec3;

    #[test]
    fn creates_valid_view_projection() {
        let camera = PerspectiveCamera::new(
            Vec3::new(0.0, 0.0, 5.0),
            Vec3::ZERO,
            Vec3::Y,
            1.0,
            16.0 / 9.0,
            0.1,
            100.0,
        )
        .unwrap();

        assert!(camera.view_projection_matrix().is_ok());
    }

    #[test]
    fn rejects_invalid_aspect() {
        let result = PerspectiveCamera::new(
            Vec3::new(0.0, 0.0, 5.0),
            Vec3::ZERO,
            Vec3::Y,
            1.0,
            0.0,
            0.1,
            100.0,
        );

        assert_eq!(result, Err(CameraError::InvalidProjection));
    }
}
