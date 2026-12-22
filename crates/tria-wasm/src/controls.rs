//! Camera pose, framing and the orbit controls that the page drives with pointer events.
use tria::camera::{CameraError, PanMode, PerspectiveCamera, PointerControls};
use tria::math::Vec3;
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

#[wasm_bindgen]
impl TriaEngine {
    /// `[eye, target, fov y, near, far]` of the camera, 9 numbers.
    #[must_use]
    pub fn camera_values(&self) -> Vec<f32> {
        let mut all = self.camera.eye().to_array().to_vec();
        all.extend(self.camera.target().to_array());
        all.push(self.camera.fov_y());
        all.extend(self.camera.clip_distances());
        all
    }

    /// Moves the camera along its view direction until a node, or the scene, fits into the
    /// picture, `margin` times as far as needed. Returns false if there is no mesh.
    pub fn fit_camera(&mut self, id: Option<u32>, margin: f32) -> Result<bool> {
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
        self.camera = PerspectiveCamera::new(
            center + back * distance,
            center,
            camera.up(),
            camera.fov_y(),
            camera.aspect(),
            distance * 0.01,
            distance * 20.0,
        )?;
        self.restart_controls()?;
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
        crate::nonnegative("smoothing", &[smoothing])?;
        finite("autoRotate", &[auto_rotate])?;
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
