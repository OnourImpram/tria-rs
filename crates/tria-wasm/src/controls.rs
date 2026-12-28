//! Camera pose, framing and the orbit controls that the page drives with pointer events.
use tria::camera::{CameraError, OrthographicCamera, PanMode, PerspectiveCamera, PointerControls};
use tria::geometry::Ray;
use tria::math::{Mat4, Vec3};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, finite, positive};

/// Choices of the page, kept to start again after the camera was set directly.
#[derive(Clone, Copy)]
struct Settings {
    smoothing: f32,
    auto_rotate: f32,
    ground: bool,
    distance: [f32; 2],
    elevation: [f32; 2],
}

/// Orbit controls in use.
pub(crate) struct Controls {
    settings: Settings,
    pointer: PointerControls,
}

fn start(settings: Settings, camera: &PerspectiveCamera) -> Result<Controls> {
    if camera.up().try_normalize() != Some(Vec3::Y) {
        return Err(Failure(
            "orbit controls require a +Y-up camera; end orbit before choosing a different up direction".into(),
        ));
    }
    let mut pointer = PointerControls::new(camera).map_err(|_: CameraError| {
        Failure("camera controls need a view that is not straight up or down".into())
    })?;
    let [min, max] = settings.distance;
    pointer.set_distance_limits(min, max).map_err(|_| {
        format!("distance limits are {min} and {max}, expected 0 < minDistance <= maxDistance")
    })?;
    let [min, max] = settings.elevation;
    pointer.set_elevation_limits(min, max).map_err(|_| {
        format!("elevation limits are {min} and {max}, expected minElevation <= maxElevation")
    })?;
    pointer.smoothing = settings.smoothing;
    pointer.auto_rotate = settings.auto_rotate;
    pointer.pan_mode = if settings.ground {
        PanMode::Ground
    } else {
        PanMode::Screen
    };
    Ok(Controls { settings, pointer })
}

impl TriaEngine {
    /// Render/pick matrices of the active projection. The old perspective path
    /// keeps exactly its previous matrix construction and error behavior.
    pub(crate) fn active_camera_matrices(&self) -> Result<(Mat4, Mat4, Vec3)> {
        if let Some(camera) = self.orthographic_camera {
            Ok((
                camera.view_matrix()?,
                camera.projection_matrix()?,
                camera.eye(),
            ))
        } else {
            Ok((
                self.camera.view_matrix()?,
                self.camera.projection_matrix()?,
                self.camera.eye(),
            ))
        }
    }

    pub(crate) fn active_camera_eye(&self) -> Vec3 {
        self.orthographic_camera
            .map_or(self.camera.eye(), |camera| camera.eye())
    }

    pub(crate) fn active_view_projection(&self) -> Result<Mat4> {
        Ok(if let Some(camera) = self.orthographic_camera {
            camera.view_projection_matrix()?
        } else {
            self.camera.view_projection_matrix()?
        })
    }

    pub(crate) fn active_camera_ray(&self, x: f32, y: f32) -> Result<Ray> {
        Ok(if let Some(camera) = self.orthographic_camera {
            camera.ray_from_ndc(x, y)?
        } else {
            self.camera.ray_from_ndc(x, y)?
        })
    }

    /// Projection-kind changes are discontinuities, not ordinary camera motion.
    pub(crate) fn reset_camera_projection_history(&mut self) {
        self.stage.reset_temporal_history();
        #[cfg(all(target_arch = "wasm32", feature = "gpu"))]
        {
            self.temporal_identity = std::sync::Arc::new(());
        }
    }

    pub(crate) fn with_export_camera<'a>(
        &self,
        glb: tria::export::GlbExport<'a>,
        include: bool,
    ) -> tria::export::GlbExport<'a> {
        if !include {
            glb
        } else if let Some(camera) = self.orthographic_camera {
            glb.orthographic_camera(camera)
        } else {
            glb.camera(self.camera)
        }
    }
}

#[wasm_bindgen]
impl TriaEngine {
    /// `[eye, target, fov y, near, far]` of the retained perspective camera, 9 numbers.
    /// Use `orthographic_camera_bounds_values` to query the active orthographic setup.
    #[must_use]
    pub fn camera_values(&self) -> Vec<f32> {
        let mut all = self.camera.eye().to_array().to_vec();
        all.extend(self.camera.target().to_array());
        all.push(self.camera.fov_y());
        all.extend(self.camera.clip_distances());
        all
    }

    /// Owned column-major world-to-view, view-to-clip and combined matrices
    /// of the active unjittered camera (48 floats). An empty region selects
    /// the full viewport; otherwise pass [x, y, width, height] in top-left
    /// physical pixels. The native sub-view validates bounds and represented
    /// projection without changing pose, clip depth, scene or render history.
    pub fn camera_view_matrices(&self, region: &[u32]) -> Result<Vec<f32>> {
        crate::check_viewport(self.width, self.height)?;
        let full = if let Some(camera) = self.orthographic_camera {
            camera.snapshot()?
        } else {
            self.camera.snapshot()?
        };
        let view = match region {
            [] => full,
            &[x, y, width, height] => {
                full.sub_view([self.width, self.height], [x, y], [width, height])?
            }
            _ => {
                return Err(
                    "expected an empty region or four physical viewport coordinates".into(),
                );
            }
        };
        Ok([
            view.view_matrix().elements,
            view.projection_matrix().elements,
            view.view_projection_matrix().elements,
        ]
        .concat())
    }

    /// The authored world-up vector of the active camera.
    #[must_use]
    pub fn camera_up(&self) -> Vec<f32> {
        self.orthographic_camera
            .map_or(self.camera.up(), |camera| camera.up())
            .to_array()
            .to_vec()
    }

    /// Activates an explicitly authored symmetric orthographic camera.
    /// Magnifications are positive half-extents; resize does not change them.
    /// End orbit first. Projected Gaussian splat batches require perspective.
    /// Every failed validation preserves the active projection and scene.
    #[allow(clippy::too_many_arguments)]
    pub fn set_orthographic_camera(
        &mut self,
        eye: &[f32],
        target: &[f32],
        up: &[f32],
        x_mag: f32,
        y_mag: f32,
        near: f32,
        far: f32,
    ) -> Result<()> {
        if self.controls.is_some() {
            return Err("end orbit controls before adopting an orthographic camera".into());
        }
        if !self.stage.splat_batches.is_empty() {
            return Err("projected Gaussian splat batches require a perspective camera".into());
        }
        let vector = |name: &str, v: &[f32]| -> Result<Vec3> {
            let &[x, y, z] = v else {
                return Err(Failure(format!("expected three `{name}` values")));
            };
            finite(name, v)?;
            Ok(Vec3::new(x, y, z))
        };
        positive("xMag", &[x_mag])?;
        positive("yMag", &[y_mag])?;
        let camera = OrthographicCamera::new(
            vector("eye", eye)?,
            vector("target", target)?,
            vector("up", up)?,
            -x_mag,
            x_mag,
            -y_mag,
            y_mag,
            near,
            far,
        )?;
        // Admit only a finite complete view-projection before changing state.
        camera.snapshot()?;
        let switched = self.orthographic_camera.replace(camera).is_none();
        if switched {
            self.reset_camera_projection_history();
        }
        Ok(())
    }

    /// Activates an explicitly authored orthographic camera at its fixed eye.
    /// Ordered finite view-space bounds may be asymmetric and survive resize.
    /// End orbit first; projected Gaussian splat batches require perspective.
    /// An invalid pose, projection or viewport ray leaves the previous camera intact.
    #[allow(clippy::too_many_arguments)]
    pub fn set_orthographic_camera_bounds(
        &mut self,
        eye: &[f32],
        target: &[f32],
        up: &[f32],
        left: f32,
        right: f32,
        bottom: f32,
        top: f32,
        near: f32,
        far: f32,
    ) -> Result<()> {
        if self.controls.is_some() {
            return Err("end orbit controls before adopting an orthographic camera".into());
        }
        if !self.stage.splat_batches.is_empty() {
            return Err("projected Gaussian splat batches require a perspective camera".into());
        }
        finite(
            "orthographic bounds",
            &[left, right, bottom, top, near, far],
        )?;
        if left >= right || bottom >= top || near < 0.0 || far <= near {
            return Err(
                "orthographic bounds require left < right, bottom < top and 0 <= near < far".into(),
            );
        }
        let vector = |name: &str, v: &[f32]| -> Result<Vec3> {
            let &[x, y, z] = v else {
                return Err(Failure(format!("expected three `{name}` values")));
            };
            finite(name, v)?;
            Ok(Vec3::new(x, y, z))
        };
        let camera = OrthographicCamera::new(
            vector("eye", eye)?,
            vector("target", target)?,
            vector("up", up)?,
            left,
            right,
            bottom,
            top,
            near,
            far,
        )?;
        // A finite matrix alone can still have an unrepresentable inverse or
        // world-space ray. Check the authored viewport before committing.
        let view = camera.snapshot()?;
        for (x, y) in [
            (0.0, 0.0),
            (-1.0, -1.0),
            (-1.0, 1.0),
            (1.0, -1.0),
            (1.0, 1.0),
        ] {
            view.ray_from_ndc(x, y)?;
        }
        let switched = self.orthographic_camera.replace(camera).is_none();
        if switched {
            self.reset_camera_projection_history();
        }
        Ok(())
    }

    /// Owned `[eye3, target3, up3, left, right, bottom, top, near, far]`
    /// of the active orthographic camera (symmetric or not), empty for perspective.
    #[must_use]
    pub fn orthographic_camera_bounds_values(&self) -> Vec<f32> {
        let Some(camera) = self.orthographic_camera else {
            return Vec::new();
        };
        let mut all = camera.eye().to_array().to_vec();
        all.extend(camera.target().to_array());
        all.extend(camera.up().to_array());
        all.extend(camera.bounds());
        all.extend(camera.clip_distances());
        all
    }

    /// Owned `[eye3, target3, up3, xMag, yMag, near, far]` of the active
    /// orthographic camera, or an empty list for perspective. Magnifications
    /// are half-extents only; use `orthographic_camera_bounds_values` to
    /// distinguish asymmetric bounds without losing their authored offsets.
    #[must_use]
    pub fn orthographic_camera_values(&self) -> Vec<f32> {
        let Some(camera) = self.orthographic_camera else {
            return Vec::new();
        };
        let mut all = camera.eye().to_array().to_vec();
        all.extend(camera.target().to_array());
        all.extend(camera.up().to_array());
        let [left, right, bottom, top] = camera.bounds();
        let half_extent = |lo, hi| ((f64::from(hi) - f64::from(lo)) * 0.5) as f32;
        all.extend([half_extent(left, right), half_extent(bottom, top)]);
        all.extend(camera.clip_distances());
        all
    }

    /// Returns `[origin x, y, z, unit direction x, y, z]` of the unbounded
    /// camera ray through NDC (positive Y is up), starting on the near plane.
    pub fn camera_ray(&self, ndc_x: f32, ndc_y: f32) -> Result<Vec<f32>> {
        let ray = self.active_camera_ray(ndc_x, ndc_y)?;
        let mut values = ray.origin().to_array().to_vec();
        values.extend(ray.direction().to_array());
        Ok(values)
    }

    /// Whether the native pointer controls are still active after a scene import.
    #[must_use]
    pub fn camera_controls_active(&self) -> bool {
        self.controls.is_some()
    }

    /// Moves the camera along its view direction until a node, or the scene, fits into the
    /// picture, `margin` times as far as needed. Returns false if there is no mesh.
    pub fn fit_camera(&mut self, id: Option<u32>, margin: f32) -> Result<bool> {
        if self.orthographic_camera.is_some() {
            return Err("fit requires a perspective camera, not an orthographic camera".into());
        }
        positive("margin", &[margin])?;
        self.pose_skins()?;
        let Some(bounds) = self.bounds(id)? else {
            return Ok(false);
        };
        let center = bounds.center();
        let radius = bounds.half_extents().length().max(1e-4);
        let camera = self.camera;
        let half = camera.fov_y() * 0.5;
        let narrow = half.min((half.tan() * camera.aspect()).atan());
        let distance = radius / narrow.sin() * margin;
        let back = (camera.eye() - camera.target())
            .try_normalize()
            .unwrap_or(Vec3::Z);
        // The planes leave room to orbit and to zoom out.
        let next = PerspectiveCamera::new(
            center + back * distance,
            center,
            camera.up(),
            camera.fov_y(),
            camera.aspect(),
            distance * 0.01,
            distance * 20.0,
        )?;
        let old = std::mem::replace(&mut self.camera, next);
        self.restart_controls().inspect_err(|_| self.camera = old)?;
        Ok(true)
    }

    /// Starts orbit controls at the current view. Angles are radians.
    #[allow(clippy::too_many_arguments)]
    pub fn start_controls(
        &mut self,
        smoothing: f32,
        auto_rotate: f32,
        ground: bool,
        min_distance: f32,
        max_distance: f32,
        min_elevation: f32,
        max_elevation: f32,
    ) -> Result<()> {
        if self.orthographic_camera.is_some() {
            return Err("orbit controls do not support an orthographic camera".into());
        }
        crate::nonnegative("smoothing", &[smoothing])?;
        finite("autoRotate", &[auto_rotate])?;
        // Positive infinity is the documented unbounded default. NaN must
        // not turn into that same bound through f32::min.
        if max_distance.is_nan() {
            return Err("`maxDistance` is NaN, expected a positive distance or infinity".into());
        }
        let settings = Settings {
            smoothing,
            auto_rotate,
            ground,
            distance: [min_distance, max_distance.min(f32::MAX)],
            elevation: [min_elevation, max_elevation],
        };
        self.controls = Some(start(settings, &self.camera)?);
        Ok(())
    }

    /// Ends orbit controls. The camera stays where it is.
    pub fn stop_controls(&mut self) {
        self.controls = None;
    }

    /// Follows a camera that was set directly.
    pub(crate) fn restart_controls(&mut self) -> Result<()> {
        if let Some(controls) = &self.controls {
            self.controls = Some(start(controls.settings, &self.camera)?);
        }
        Ok(())
    }

    /// Turns the view by a pointer movement in pixels of an element `height` pixels high.
    pub fn rotate_controls(&mut self, dx: f32, dy: f32, height: f32) -> Result<()> {
        if let Some(controls) = &mut self.controls {
            controls.pointer.rotate(dx, dy, height)?;
        }
        Ok(())
    }

    /// Slides the view by a pointer movement in pixels.
    pub fn pan_controls(&mut self, dx: f32, dy: f32, height: f32) -> Result<()> {
        if let Some(controls) = &mut self.controls {
            controls.pointer.pan(dx, dy, height, &self.camera)?;
        }
        Ok(())
    }

    /// Zooms by a factor, below 1 for closer, towards a point in normalized device coordinates.
    pub fn zoom_controls(&mut self, factor: f32, ndc_x: f32, ndc_y: f32) -> Result<()> {
        if let Some(controls) = &mut self.controls {
            let cursor = [ndc_x, ndc_y];
            controls.pointer.zoom(factor, cursor, &self.camera)?;
        }
        Ok(())
    }

    /// Advances animations and camera controls. Returns whether anything still moves.
    pub fn update(&mut self, dt: f32) -> Result<bool> {
        crate::nonnegative("dt", &[dt])?;
        let mut moving = false;
        #[cfg(feature = "assets")]
        {
            moving |= self.play_models(dt)?;
        }
        if let Some(controls) = &mut self.controls {
            moving |= controls.pointer.update(dt, &mut self.camera)?;
        }
        Ok(moving)
    }
}

#[cfg(test)]
mod r69_orthographic_controls;
#[cfg(test)]
mod r69_orthographic_tests;
#[cfg(test)]
mod r69_splat_camera_boundary;
#[cfg(test)]
mod r77_ortho_bounds_controls;
#[cfg(test)]
mod r77_ortho_bounds_tests;
#[cfg(test)]
mod r84_view_matrix_controls;
#[cfg(test)]
mod r84_view_matrix_tests;
