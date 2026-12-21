//! CPU-side validation and packing. No command is submitted until preparation succeeds.
use std::{collections::HashMap, ops::Range, sync::Arc};

use bytemuck::{Pod, Zeroable};
use tria_geometry::Aabb;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame};

use crate::{GpuError, Stats};

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct Globals {
    view_projection: [f32; 16],
    sun_projection: [f32; 16],
    eye: [f32; 4],
    sun: [f32; 4],
    radiance: [f32; 4],
    ambient: [f32; 4],
    settings: [f32; 4],
}

fn padded([x, y, z]: [f32; 3]) -> [f32; 4] {
    [x, y, z, 0.0]
}

// Ten vec4 attributes fit in a single instance stream, without a uniform
// alignment gap or one bind group per node. Keep locations in sync with WGSL.
#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct Instance {
    model: [f32; 16],
    normal: [f32; 12],
    base: [f32; 4],
    parameters: [f32; 4],
    emission: [f32; 4],
}

impl From<&Draw> for Instance {
    fn from(draw: &Draw) -> Self {
        let material = &draw.material;
        let mut normal = [0.0; 12];
        normal.copy_from_slice(&draw.normal.elements[..12]);
        Self {
            model: draw.model.elements,
            normal,
            base: material.base_color,
            parameters: [
                material.metallic,
                material.roughness,
                u8::from(material.unlit) as f32,
                material.alpha_cutoff.unwrap_or(-1.0),
            ],
            emission: padded(material.emissive),
        }
    }
}

/// A weak cache entry keeps the allocation identity alive even after all of its
/// strong references die. Texture key zero names the permanent white fallback.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct Key {
    pub mesh: usize,
    pub texture: usize,
}

impl From<&Draw> for Key {
    fn from(draw: &Draw) -> Self {
        Self {
            mesh: Arc::as_ptr(&draw.mesh) as usize,
            texture: draw
                .material
                .texture
                .as_ref()
                .map_or(0, |t| Arc::as_ptr(t) as usize),
        }
    }
}

pub(crate) struct Batch {
    pub key: Key,
    pub range: Range<u32>,
    pub transparent: bool,
}

pub(crate) struct Prepared {
    pub globals: Globals,
    pub instances: Vec<Instance>,
    pub batches: Vec<Batch>,
    pub stats: Stats,
}

impl Prepared {
    pub fn new(frame: &Frame, shadow_size: u32) -> Result<Self, GpuError> {
        frame.validate().map_err(GpuError::Frame)?;
        let sun = frame
            .sun
            .direction
            .try_normalize()
            .ok_or(GpuError::InvalidFrame("invalid sun direction"))?;
        let mut bounds: Option<Aabb> = None;
        let mut opaque = Vec::<(Key, Vec<Instance>)>::new();
        let mut groups = HashMap::<Key, usize>::new();
        let mut alpha = Vec::new();
        let mut stats = Stats::default();
        u32::try_from(frame.draws.len())
            .map_err(|_| GpuError::InvalidFrame("instance count exceeds u32"))?;
        for draw in &frame.draws {
            if draw.mesh.indices().is_empty() {
                continue;
            }
            let material = &draw.material;
            let world = draw
                .mesh
                .bounds()
                .and_then(|b| b.transformed(draw.model))
                .ok_or(GpuError::InvalidFrame("invalid world bounds"))?;
            let key = Key::from(draw);
            if material.transparent() {
                // Stable sort preserves extraction order at equal distances.
                alpha.push((
                    (world.center() - frame.eye).length(),
                    key,
                    Instance::from(draw),
                ));
            } else {
                bounds = Some(bounds.map_or(world, |b| b.union(world)));
                let group = groups.entry(key).or_insert_with(|| {
                    opaque.push((key, Vec::new()));
                    opaque.len() - 1
                });
                opaque[*group].1.push(Instance::from(draw));
            }
            stats.instances += 1;
            stats.triangles += draw.mesh.triangle_count() as u64;
        }
        let mut instances = Vec::with_capacity(stats.instances as usize);
        let mut batches = Vec::with_capacity(opaque.len() + alpha.len());
        for (key, group) in opaque {
            let start = instances.len() as u32;
            instances.extend(group);
            batches.push(Batch {
                key,
                range: start..instances.len() as u32,
                transparent: false,
            });
        }
        stats.shadow_draws = if shadow_size > 0 {
            batches.len() as u32
        } else {
            0
        };
        alpha.sort_by(|a, b| b.0.total_cmp(&a.0));
        for (_, key, instance) in alpha {
            let start = instances.len() as u32;
            instances.push(instance);
            batches.push(Batch {
                key,
                range: start..start + 1,
                transparent: true,
            });
        }
        stats.color_draws = batches.len() as u32;

        let (sun_projection, step) = match (bounds, shadow_size) {
            (Some(b), size) if size > 0 => (shadow_projection(b, sun)?, 1.0 / size as f32),
            _ => (Mat4::IDENTITY, 0.0),
        };
        let globals = Globals {
            view_projection: frame.view_projection.elements,
            sun_projection: sun_projection.elements,
            eye: padded(frame.eye.to_array()),
            sun: padded(sun.to_array()),
            radiance: padded(frame.sun.color),
            ambient: padded(frame.ambient),
            settings: [step, 0.0, 0.0, 0.0],
        };
        Ok(Self {
            globals,
            instances,
            batches,
            stats,
        })
    }
}

fn shadow_projection(bounds: Aabb, sun: Vec3) -> Result<Mat4, GpuError> {
    let center = bounds.center();
    let radius = (bounds.half_extents().length() * 1.04).max(0.001);
    // Avoid a parallel up vector when the sun is overhead.
    let up = if sun.y.abs() > 0.98 { Vec3::X } else { Vec3::Y };
    let error = || GpuError::InvalidFrame("cannot fit the directional shadow camera");
    let view = Mat4::look_at_rh(center + sun * (2.0 * radius), center, up).ok_or_else(error)?;
    let projection = Mat4::orthographic_rh_zo(-radius, radius, -radius, radius, 0.0, 4.0 * radius)
        .ok_or_else(error)?;
    let matrix = projection.mul_mat4(view);
    matrix.is_finite().then_some(matrix).ok_or_else(error)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn overhead_and_oblique_suns_cover_every_corner() {
        let bounds = Aabb::new(Vec3::new(-2.0, -3.0, -1.0), Vec3::new(7.0, 4.0, 2.0)).unwrap();
        for sun in [Vec3::Y, -Vec3::Y, Vec3::ONE.try_normalize().unwrap()] {
            let camera = shadow_projection(bounds, sun).unwrap();
            for x in [-2.0, 7.0] {
                for y in [-3.0, 4.0] {
                    for z in [-1.0, 2.0] {
                        let p = camera.transform_point(Vec3::new(x, y, z)).unwrap();
                        assert!(p.x.abs() <= 1.0 && p.y.abs() <= 1.0 && (0.0..=1.0).contains(&p.z));
                    }
                }
            }
        }
    }

    #[test]
    fn packed_sizes_match_shader() {
        assert_eq!(size_of::<Globals>(), 208);
        assert_eq!(size_of::<Instance>(), 160);
    }
}
