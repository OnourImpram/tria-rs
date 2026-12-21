//! A portable 3D toolkit. The authoring scene is decoupled from each immutable frame.
//!
//! ```
//! use tria::prelude::*;
//! let mut stage = Stage::default();
//! let id = stage.scene.add_root(Node::new("copper")).unwrap();
//! let mesh = stage.meshes.insert(MeshData::uv_sphere(1., 32, 16).unwrap());
//! let mat = stage.materials.insert(Material {base_color: [0.8, 0.3, 0.09, 1.],
//!     metallic: 0.75, ..Default::default()});
//! stage.attach(id, mesh, mat).unwrap();
//! let eye = Vec3::Z * 4.;
//! let camera = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 1., 1., 0.1, 100.).unwrap();
//! let frame = stage.frame(camera.view_projection_matrix().unwrap(), eye).unwrap();
//! let mut surface = SoftwareFramebuffer::new(128, 128).unwrap();
//! surface.render(&frame).unwrap();
//! assert!(surface.depth()[64 * 128 + 64] < 1.);
//! ```
pub use tria_animation as animation;
#[cfg(feature = "assets")]
pub use tria_assets as assets;
pub use tria_camera as camera;
pub use tria_geometry as geometry;
pub use tria_math as math;
pub use tria_render as render;
#[cfg(feature = "particles")]
pub use tria_particles as particles;
pub use tria_scene as scene;
#[cfg(feature = "lod")]
pub use tria_lod as lod;
#[cfg(feature = "physics")]
pub use tria_physics as physics;
#[cfg(feature = "shader")]
pub use tria_shader as shader;
#[cfg(feature = "shadows")]
pub use tria_shadows as shadows;
#[cfg(feature = "splats")]
pub use tria_splats as splats;
#[cfg(feature = "assets")]
mod import;
#[cfg(feature = "assets")]
mod motion;
#[cfg(feature = "assets")]
pub use import::{ImportError, Imported};
#[cfg(feature = "assets")]
pub use motion::Motion;

/// Common types for applications. Format-specific APIs remain under `tria::assets`.
pub mod prelude {
    #[cfg(feature = "assets")]
    pub use crate::{Imported, Motion};
    pub use crate::{
        animation::{Clip, Mixer, Playback, Skin, Track},
        camera::{CameraRig, CameraShake, FlyControls, OrbitControls, OrthographicCamera, PerspectiveCamera},
        geometry::{Aabb, MeshData, Ray, Vertex},
        math::{Color, Euler, EulerOrder, Mat3, Mat4, Quat, Vec2, Vec3, Vec4},
        render::{
            AddressMode, Draw, Effect, EffectChain, Frame, FrameError, Material,
            SoftwareFramebuffer, Stage, Sun, Texture, render_batch,
        },
        scene::{Node, NodeId, Scene, Transform},
    };
}
