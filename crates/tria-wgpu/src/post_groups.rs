//! Graph-lifetime cache of stable post-processing input bind groups.
use std::collections::HashMap;
use wgpu::{BindGroup, BindGroupLayout, Buffer, Sampler, TextureView};

use crate::{gpu_types_v4::PostUniformV4, pipeline::Pipelines};

#[derive(Clone, Hash, Eq, PartialEq)]
struct PostKey {
    layout: BindGroupLayout,
    uniform: Buffer,
    // The binding offset is always zero and the range is exactly one PostUniformV4.
    // Individual passes supply their per-frame dynamic offset separately.
    sampler: Sampler,
    views: [TextureView; 4],
}

#[derive(Clone, Hash, Eq, PartialEq)]
struct SsaoKey {
    layout: BindGroupLayout,
    uniform: Buffer,
    depth: TextureView,
    depth_binding: u32,
}

/// Only input views from the active transient pool, persistent TAA ping-pong pair,
/// or permanent fallbacks may be bound here. The render target never enters a key.
/// Clear the cache when rebuilding either the pool or the TAA pair.
#[derive(Default)]
pub(crate) struct PostBindGroups {
    post: HashMap<PostKey, BindGroup>,
    ssao: HashMap<SsaoKey, BindGroup>,
}

impl PostBindGroups {
    pub fn clear(&mut self) {
        self.post.clear();
        self.ssao.clear();
    }

    pub fn post(
        &mut self,
        device: &wgpu::Device,
        pipe: &Pipelines,
        views: [&TextureView; 4],
    ) -> BindGroup {
        let key = PostKey {
            layout: pipe.post_group_layout.clone(),
            uniform: pipe.post_buf.clone(),
            sampler: pipe.linear_clamp_sampler.clone(),
            views: views.map(|view| (*view).clone()),
        };
        self.post
            .entry(key)
            .or_insert_with(|| {
                let texture = |binding, view| wgpu::BindGroupEntry {
                    binding,
                    resource: wgpu::BindingResource::TextureView(view),
                };
                device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("Tria post pass inputs"),
                    layout: &pipe.post_group_layout,
                    entries: &[
                        wgpu::BindGroupEntry {
                            binding: 0,
                            resource: wgpu::BindingResource::Buffer(wgpu::BufferBinding {
                                buffer: &pipe.post_buf,
                                offset: 0,
                                size: wgpu::BufferSize::new(size_of::<PostUniformV4>() as u64),
                            }),
                        },
                        texture(1, views[0]),
                        texture(2, views[1]),
                        texture(3, views[2]),
                        wgpu::BindGroupEntry {
                            binding: 4,
                            resource: wgpu::BindingResource::Sampler(&pipe.linear_clamp_sampler),
                        },
                        texture(5, views[3]),
                    ],
                })
            })
            .clone()
    }

    pub fn ssao(
        &mut self,
        device: &wgpu::Device,
        layout: &BindGroupLayout,
        uniform: &Buffer,
        depth: &TextureView,
        depth_binding: u32,
    ) -> BindGroup {
        let key = SsaoKey {
            layout: layout.clone(),
            uniform: uniform.clone(),
            depth: depth.clone(),
            depth_binding,
        };
        self.ssao
            .entry(key)
            .or_insert_with(|| {
                device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("Tria SSAO depth bind group"),
                    layout,
                    entries: &[
                        wgpu::BindGroupEntry {
                            binding: 0,
                            resource: uniform.as_entire_binding(),
                        },
                        wgpu::BindGroupEntry {
                            binding: depth_binding,
                            resource: wgpu::BindingResource::TextureView(depth),
                        },
                    ],
                })
            })
            .clone()
    }

    #[cfg(test)]
    pub fn handles(
        &self,
    ) -> (
        std::collections::HashSet<BindGroup>,
        std::collections::HashSet<BindGroup>,
    ) {
        (
            self.post.values().cloned().collect(),
            self.ssao.values().cloned().collect(),
        )
    }
}
