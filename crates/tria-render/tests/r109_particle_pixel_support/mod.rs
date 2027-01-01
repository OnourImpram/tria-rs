//! Literal scene and pixel-coverage oracle, shared by old capability witness
//! and future additive API contract. Never calls renderer projection/sampling.
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, Draw, Frame, Material, ParticleBatch, ParticleInstance, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
pub const BLACK: [u8; 4] = [0, 0, 0, 255];
pub const RED: [u8; 4] = [255, 0, 0, 255];
pub const BLUE: [u8; 4] = [0, 0, 255, 255];

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hit {
    pub batch: usize,
    pub instance: usize,
    pub position: Vec3,
    pub depth: f32,
    pub uv: [f32; 2],
    pub alpha: f32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Radial,
    Textured,
    Hole,
    Perspective,
    Orthographic,
    NearTie,
    Cutoff,
    AboveCutoff,
    ZeroSize,
    Far,
    Blocked,
}

pub const CASES: [Case; 11] = [
    Case::Radial,
    Case::Textured,
    Case::Hole,
    Case::Perspective,
    Case::Orthographic,
    Case::NearTie,
    Case::Cutoff,
    Case::AboveCutoff,
    Case::ZeroSize,
    Case::Far,
    Case::Blocked,
];

impl Case {
    pub fn name(self) -> &'static str {
        match self {
            Self::Radial => "radial",
            Self::Textured => "textured",
            Self::Hole => "hole",
            Self::Perspective => "perspective",
            Self::Orthographic => "orthographic",
            Self::NearTie => "near-tie",
            Self::Cutoff => "cutoff",
            Self::AboveCutoff => "above-cutoff",
            Self::ZeroSize => "zero-size",
            Self::Far => "far",
            Self::Blocked => "blocked",
        }
    }

    fn center(self) -> Vec3 {
        match self {
            Self::Perspective => Vec3::new(1.0 / 32.0, -1.0 / 32.0, -2.0),
            Self::Orthographic => Vec3::new(1.0 / 64.0, -1.0 / 64.0, -2.0),
            Self::Far => Vec3::new(1.0 / 64.0, -1.0 / 64.0, 1.0),
            Self::NearTie => Vec3::new(1.0 / 64.0, -1.0 / 64.0, 0.25),
            _ => Vec3::new(1.0 / 64.0, -1.0 / 64.0, 0.5),
        }
    }

    pub fn frame(self) -> Frame {
        let mut f = match self {
            Self::Perspective => {
                let mut p =
                    Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 1.0, 3.0).unwrap();
                p.elements[0] = 1.0;
                p.elements[5] = 1.0;
                Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO)
            }
            Self::Orthographic => Frame::new_with_camera(
                Mat4::IDENTITY,
                Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap(),
                Vec3::ZERO,
            ),
            _ => Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0),
        };
        f.clear = [0.0, 0.0, 0.0, 1.0];
        f.post_process.tone_map = ToneMapMode::Linear;
        let solid = || Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
        let texture = match self {
            Self::Radial => None,
            Self::Hole => Some(Arc::new(
                Texture::new(
                    2,
                    2,
                    vec![
                        255, 255, 255, 255, 255, 255, 255, 0, 255, 255, 255, 255, 255, 255, 255,
                        255,
                    ],
                )
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
            )),
            _ => Some(solid()),
        };
        let size = match self {
            Self::Perspective => 0.125,
            Self::ZeroSize => 0.0,
            _ => 0.0625,
        };
        let (r, alpha) = match self {
            // Finite HDR color is admitted. Amplification makes the cutoff
            // successor observable in RGBA8 without changing coverage alpha.
            Self::Cutoff => (10_000.0, f32::from_bits(0x38d1_b717)),
            Self::AboveCutoff => (10_000.0, f32::from_bits(0x38d1_b718)),
            _ => (1.0, 1.0),
        };
        let c = self.center();
        let particle = ParticleInstance {
            position_size: [c.x, c.y, c.z, size],
            color: [r, 0.0, 0.0, alpha],
        };
        if self == Self::NearTie {
            let mut far = particle;
            far.position_size[2] = 0.75;
            f.particle_batches.push(ParticleBatch {
                instances: vec![far, particle, particle].into(),
                additive: false,
                texture: Some(solid()),
            });
            f.particle_batches.push(ParticleBatch {
                instances: vec![particle].into(),
                additive: false,
                texture: Some(solid()),
            });
        } else {
            f.particle_batches.push(ParticleBatch {
                instances: vec![particle].into(),
                additive: self == Self::Perspective,
                texture,
            });
        }
        if self == Self::Blocked {
            let mut scene = Scene::new();
            let n = scene.add_root(Node::new("opaque blocker")).unwrap();
            f.draws.push(
                Draw::new(
                    n,
                    Arc::new(MeshData::plane(2.0, 2.0).unwrap()),
                    Arc::new(Material {
                        unlit: true,
                        base_color: [0.0, 0.0, 1.0, 1.0],
                        double_sided: true,
                        ..Default::default()
                    }),
                    Mat4::from_translation(Vec3::Z * 0.125),
                )
                .unwrap(),
            );
            f.sort();
        }
        f
    }

    /// Explicit analytic coverage at the dyadic screen center (32.5,32.5)
    /// with radius two. No renderer helpers enter this expected result.
    pub fn oracle(self, x: u32, y: u32) -> ([u8; 4], Option<Hit>) {
        if matches!(self, Self::Cutoff | Self::ZeroSize | Self::Far) {
            return (BLACK, None);
        }
        let base = if self == Self::Blocked { BLUE } else { BLACK };
        let depth = match self {
            Self::Perspective => 0.75,
            Self::NearTie => 0.25,
            _ => 0.5,
        };
        let (red, alpha) = if self == Self::Radial {
            match x.abs_diff(32).pow(2) + y.abs_diff(32).pow(2) {
                0 => (255, 1.0),
                1 => (198, 0.5625),
                2 => (137, 0.25),
                _ => return (base, None),
            }
        } else {
            if !(30..34).contains(&x)
                || !(30..34).contains(&y)
                || (self == Self::Hole && x >= 32 && y < 32)
            {
                return (base, None);
            }
            (
                255,
                if self == Self::AboveCutoff {
                    f32::from_bits(0x38d1_b718)
                } else {
                    1.0
                },
            )
        };
        let hit = Hit {
            batch: 0,
            instance: usize::from(self == Self::NearTie),
            position: self.center(),
            depth,
            uv: [(x as f32 - 30.0) * 0.25, (y as f32 - 30.0) * 0.25],
            alpha,
        };
        let rgba = if self == Self::Blocked {
            BLUE
        } else if red == 255 {
            RED
        } else {
            [red, 0, 0, 255]
        };
        (rgba, Some(hit))
    }
}

pub fn hit_bytes(hit: Option<Hit>) -> [u8; 37] {
    let mut bytes = [0u8; 37];
    if let Some(h) = hit {
        bytes[0] = 1;
        for (i, value) in [
            h.batch as u32,
            h.instance as u32,
            h.position.x.to_bits(),
            h.position.y.to_bits(),
            h.position.z.to_bits(),
            h.depth.to_bits(),
            h.uv[0].to_bits(),
            h.uv[1].to_bits(),
            h.alpha.to_bits(),
        ]
        .into_iter()
        .enumerate()
        {
            bytes[1 + i * 4..5 + i * 4].copy_from_slice(&value.to_le_bytes());
        }
    }
    bytes
}
