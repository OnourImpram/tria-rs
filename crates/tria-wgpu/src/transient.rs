//! Real `tria_render::RenderGraph` physical transient texture pool with lifetime-based slot aliasing.
use std::collections::HashMap;

use tria_render::{CompiledGraph, PassId, RenderGraph, RenderGraphError, RenderPass, ResourceId};
use wgpu::{Device, Texture, TextureFormat, TextureUsages, TextureView};

/// Physical descriptor class used to alias non-overlapping transient render-graph attachments.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct TextureClassDesc {
    pub width: u32,
    pub height: u32,
    pub format: TextureFormat,
    pub sample_count: u32,
    pub array_layers: u32,
    pub sampled: bool,
}

impl TextureClassDesc {
    fn class_id(self) -> u64 {
        // Deterministic 64-bit FNV-1a over physical dimensions, format, samples, layers, and usage.
        let mut h: u64 = 0xcbf2_9ce4_8422_2325;
        for v in [
            u64::from(self.width),
            u64::from(self.height),
            format_tag(self.format),
            u64::from(self.sample_count),
            u64::from(self.array_layers),
            u64::from(self.sampled),
        ] {
            for b in v.to_le_bytes() {
                h ^= u64::from(b);
                h = h.wrapping_mul(0x0100_0000_01b3);
            }
        }
        h
    }
}

fn format_tag(format: TextureFormat) -> u64 {
    match format {
        TextureFormat::Rgba16Float => 1,
        TextureFormat::Depth32Float => 2,
        TextureFormat::Rgba8UnormSrgb => 3,
        TextureFormat::Rgba8Unorm => 4,
        TextureFormat::Bgra8UnormSrgb => 5,
        TextureFormat::Bgra8Unorm => 6,
        TextureFormat::R8Unorm => 7,
        _ => 99,
    }
}

/// Configuration key for a compiled multi-pass frame graph and its physical transient pool.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct GraphKey {
    pub width: u32,
    pub height: u32,
    pub sample_count: u32,
    pub shadow_res: u32,
    pub shadows_enabled: bool,
    pub ssao_enabled: bool,
    pub bloom_enabled: bool,
    pub fxaa_enabled: bool,
}

/// Compiled `RenderGraph` pass IDs and logical transient resource handles for a complete frame.
pub(crate) struct FrameGraphPlan {
    pub compiled: CompiledGraph,
    pub key: GraphKey,
    pub logical_transients: usize,
    // Passes
    pub pass_csm: Option<PassId>,
    pub pass_scene: PassId,
    pub pass_ssao: Option<PassId>,
    pub pass_ssao_blur: Option<PassId>,
    pub pass_bloom_down: Vec<PassId>,
    pub pass_bloom_up: Vec<PassId>,
    pub pass_post: PassId,
    pub pass_fxaa: Option<PassId>,
    // Logical transient resources (mapped to physical aliased slots via `compiled.lifetime(res)`)
    pub res_shadow_array: Option<ResourceId>,
    pub res_hdr_msaa: Option<ResourceId>,
    pub res_depth: ResourceId,
    pub res_hdr_color: ResourceId,
    pub res_ssao_raw: Option<ResourceId>,
    pub res_ssao_blur: Option<ResourceId>,
    pub res_bloom_mips: Vec<ResourceId>,
    pub res_ldr_pre_fxaa: Option<ResourceId>,
    pub slot_descs: Vec<TextureClassDesc>,
}

impl FrameGraphPlan {
    pub fn build(key: GraphKey) -> Result<Self, RenderGraphError> {
        let mut graph = RenderGraph::new();
        let mut class_map = HashMap::<u64, TextureClassDesc>::new();
        let mut logical_transients = 0usize;

        let mut add_transient = |graph: &mut RenderGraph,
                                 name: &str,
                                 desc: TextureClassDesc|
         -> Result<ResourceId, RenderGraphError> {
            let cid = desc.class_id();
            class_map.insert(cid, desc);
            logical_transients += 1;
            graph.transient(name, cid)
        };

        let presentation = graph.add_resource("presentation")?;

        let res_shadow_array = if key.shadows_enabled {
            Some(add_transient(
                &mut graph,
                "csm_shadow_array",
                TextureClassDesc {
                    width: key.shadow_res.max(16),
                    height: key.shadow_res.max(16),
                    format: TextureFormat::Depth32Float,
                    sample_count: 1,
                    array_layers: 4,
                    sampled: true,
                },
            )?)
        } else {
            None
        };

        let res_depth = add_transient(
            &mut graph,
            "scene_depth",
            TextureClassDesc {
                width: key.width,
                height: key.height,
                format: TextureFormat::Depth32Float,
                sample_count: key.sample_count,
                array_layers: 1,
                sampled: true,
            },
        )?;

        let res_hdr_msaa = if key.sample_count > 1 {
            Some(add_transient(
                &mut graph,
                "hdr_msaa",
                TextureClassDesc {
                    width: key.width,
                    height: key.height,
                    format: TextureFormat::Rgba16Float,
                    sample_count: key.sample_count,
                    array_layers: 1,
                    sampled: false,
                },
            )?)
        } else {
            None
        };

        let full_hdr_desc = TextureClassDesc {
            width: key.width,
            height: key.height,
            format: TextureFormat::Rgba16Float,
            sample_count: 1,
            array_layers: 1,
            sampled: true,
        };
        let res_hdr_color = add_transient(&mut graph, "hdr_color", full_hdr_desc)?;

        // Pass 1: 4-Cascade CSM shadow map pass
        let pass_csm = if let Some(shadow_res) = res_shadow_array {
            Some(graph.add_pass(RenderPass::new("csm_shadow").writes(shadow_res))?)
        } else {
            None
        };

        // Pass 2-6: Forward Clustered PBR + Custom Shaders + Splats + Particles + Lines
        let mut scene_pass = RenderPass::new("scene_hdr")
            .writes(res_hdr_color)
            .writes(res_depth);
        if let Some(msaa) = res_hdr_msaa {
            scene_pass = scene_pass.writes(msaa);
        }
        if let Some(shadow_res) = res_shadow_array {
            scene_pass = scene_pass.reads(shadow_res);
        }
        let pass_scene = graph.add_pass(scene_pass)?;

        // Pass 7a: SSAO + SSAO blur (half resolution, Rgba16Float)
        let half_w = (key.width / 2).max(1);
        let half_h = (key.height / 2).max(1);
        let half_hdr_desc = TextureClassDesc {
            width: half_w,
            height: half_h,
            format: TextureFormat::Rgba16Float,
            sample_count: 1,
            array_layers: 1,
            sampled: true,
        };

        let (pass_ssao, pass_ssao_blur, res_ssao_raw, res_ssao_blur) = if key.ssao_enabled {
            let raw = add_transient(&mut graph, "ssao_raw", half_hdr_desc)?;
            let blurred = add_transient(&mut graph, "ssao_blur", half_hdr_desc)?;
            let p_raw = graph.add_pass(
                RenderPass::new("ssao")
                    .after(pass_scene)
                    .reads(res_depth)
                    .writes(raw),
            )?;
            let p_blur = graph.add_pass(
                RenderPass::new("ssao_blur")
                    .after(p_raw)
                    .reads(raw)
                    .writes(blurred),
            )?;
            (Some(p_raw), Some(p_blur), Some(raw), Some(blurred))
        } else {
            (None, None, None, None)
        };

        // Pass 7b: Bloom 4-level mip pyramid.
        // Crucially, `bloom_mip_0` shares `half_hdr_desc` with `ssao_raw`, and because
        // `bloom_down_0` runs after `ssao_blur` (where `ssao_raw`'s lifetime ends),
        // `CompiledGraph` physically aliases `bloom_mip_0` onto `ssao_raw`'s GPU texture slot!
        let mut res_bloom_mips = Vec::new();
        let mut pass_bloom_down = Vec::new();
        let mut pass_bloom_up = Vec::new();
        if key.bloom_enabled {
            let mut mw = half_w;
            let mut mh = half_h;
            for level in 0..4usize {
                let desc = TextureClassDesc {
                    width: mw,
                    height: mh,
                    format: TextureFormat::Rgba16Float,
                    sample_count: 1,
                    array_layers: 1,
                    sampled: true,
                };
                res_bloom_mips.push(add_transient(&mut graph, &format!("bloom_mip_{level}"), desc)?);
                mw = (mw / 2).max(1);
                mh = (mh / 2).max(1);
            }
            let mut prev_pass = pass_ssao_blur.unwrap_or(pass_scene);
            for level in 0..res_bloom_mips.len() {
                let src = if level == 0 {
                    res_hdr_color
                } else {
                    res_bloom_mips[level - 1]
                };
                let dst = res_bloom_mips[level];
                let p = graph.add_pass(
                    RenderPass::new(format!("bloom_down_{level}"))
                        .after(prev_pass)
                        .reads(src)
                        .writes(dst),
                )?;
                pass_bloom_down.push(p);
                prev_pass = p;
            }
            for level in (0..res_bloom_mips.len() - 1).rev() {
                let src = res_bloom_mips[level + 1];
                let dst = res_bloom_mips[level];
                let p = graph.add_pass(
                    RenderPass::new(format!("bloom_up_{level}"))
                        .after(prev_pass)
                        .reads(src)
                        .read_writes(dst),
                )?;
                pass_bloom_up.push(p);
                prev_pass = p;
            }
        }

        // Pass 7c & 7d: Post composite -> optional FXAA -> presentation
        let (pass_post, pass_fxaa, res_ldr_pre_fxaa) = if key.fxaa_enabled {
            let ldr = add_transient(&mut graph, "ldr_pre_fxaa", full_hdr_desc)?;
            let mut p_post = RenderPass::new("post_composite")
                .reads(res_hdr_color)
                .writes(ldr);
            if let Some(ao) = res_ssao_blur {
                p_post = p_post.reads(ao);
            }
            if let Some(&b0) = res_bloom_mips.first() {
                p_post = p_post.reads(b0);
            }
            if let Some(&last_up) = pass_bloom_up.last() {
                p_post = p_post.after(last_up);
            }
            let p_post_id = graph.add_pass(p_post)?;
            let p_fxaa_id = graph.add_pass(
                RenderPass::new("fxaa")
                    .after(p_post_id)
                    .reads(ldr)
                    .writes(presentation),
            )?;
            (p_post_id, Some(p_fxaa_id), Some(ldr))
        } else {
            let mut p_post = RenderPass::new("post_composite")
                .reads(res_hdr_color)
                .writes(presentation);
            if let Some(ao) = res_ssao_blur {
                p_post = p_post.reads(ao);
            }
            if let Some(&b0) = res_bloom_mips.first() {
                p_post = p_post.reads(b0);
            }
            if let Some(&last_up) = pass_bloom_up.last() {
                p_post = p_post.after(last_up);
            }
            let p_post_id = graph.add_pass(p_post)?;
            (p_post_id, None, None)
        };

        let compiled = graph.compile()?;
        let mut slot_descs = vec![full_hdr_desc; compiled.scratch_slots()];
        let all_res = [
            res_shadow_array,
            res_hdr_msaa,
            Some(res_depth),
            Some(res_hdr_color),
            res_ssao_raw,
            res_ssao_blur,
            res_ldr_pre_fxaa,
        ]
        .into_iter()
        .flatten()
        .chain(res_bloom_mips.iter().copied());

        for res in all_res {
            if let Some(lt) = compiled.lifetime(res)
                && let Some(&desc) = class_map.get(&lt.class)
            {
                slot_descs[lt.slot] = desc;
            }
        }

        Ok(Self {
            compiled,
            key,
            logical_transients,
            pass_csm,
            pass_scene,
            pass_ssao,
            pass_ssao_blur,
            pass_bloom_down,
            pass_bloom_up,
            pass_post,
            pass_fxaa,
            res_shadow_array,
            res_hdr_msaa,
            res_depth,
            res_hdr_color,
            res_ssao_raw,
            res_ssao_blur,
            res_bloom_mips,
            res_ldr_pre_fxaa,
            slot_descs,
        })
    }
}

/// Physical GPU texture allocation backing one aliased `RenderGraph` scratch slot.
pub(crate) struct PhysicalSlot {
    pub _texture: Texture,
    pub view: TextureView,
    pub layer_views: Vec<TextureView>,
    pub desc: TextureClassDesc,
}

/// Physical transient attachment pool owned by [`crate::Renderer`], allocated strictly
/// from `CompiledGraph::scratch_slots()` so non-overlapping passes share GPU VRAM.
pub(crate) struct TransientPool {
    pub plan: FrameGraphPlan,
    pub slots: Vec<PhysicalSlot>,
}

impl TransientPool {
    pub fn new(device: &Device, key: GraphKey) -> Result<Self, RenderGraphError> {
        let plan = FrameGraphPlan::build(key)?;
        let mut slots = Vec::with_capacity(plan.slot_descs.len());
        for (slot_idx, &desc) in plan.slot_descs.iter().enumerate() {
            let mut usage = TextureUsages::RENDER_ATTACHMENT;
            if desc.sampled {
                usage |= TextureUsages::TEXTURE_BINDING;
            }
            let texture = device.create_texture(&wgpu::TextureDescriptor {
                label: Some(&format!("Tria RG slot {slot_idx}")),
                size: wgpu::Extent3d {
                    width: desc.width,
                    height: desc.height,
                    depth_or_array_layers: desc.array_layers,
                },
                mip_level_count: 1,
                sample_count: desc.sample_count,
                dimension: wgpu::TextureDimension::D2,
                format: desc.format,
                usage,
                view_formats: &[],
            });
            let view = if desc.array_layers > 1 {
                texture.create_view(&wgpu::TextureViewDescriptor {
                    dimension: Some(wgpu::TextureViewDimension::D2Array),
                    base_array_layer: 0,
                    array_layer_count: Some(desc.array_layers),
                    ..Default::default()
                })
            } else {
                texture.create_view(&Default::default())
            };
            let mut layer_views = Vec::new();
            if desc.array_layers > 1 {
                for layer in 0..desc.array_layers {
                    layer_views.push(texture.create_view(&wgpu::TextureViewDescriptor {
                        dimension: Some(wgpu::TextureViewDimension::D2),
                        base_array_layer: layer,
                        array_layer_count: Some(1),
                        ..Default::default()
                    }));
                }
            }
            slots.push(PhysicalSlot {
                _texture: texture,
                view,
                layer_views,
                desc,
            });
        }
        Ok(Self { plan, slots })
    }

    pub fn slot(&self, res: ResourceId) -> &PhysicalSlot {
        let lt = self
            .plan
            .compiled
            .lifetime(res)
            .expect("transient resource must have a compiled lifetime");
        &self.slots[lt.slot]
    }

    pub fn view(&self, res: ResourceId) -> &TextureView {
        &self.slot(res).view
    }

    pub fn layer_view(&self, res: ResourceId, layer: usize) -> &TextureView {
        &self.slot(res).layer_views[layer]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn render_graph_physically_aliases_ssao_and_bloom_slots() {
        let plan = FrameGraphPlan::build(GraphKey {
            width: 512,
            height: 512,
            sample_count: 4,
            shadow_res: 512,
            shadows_enabled: true,
            ssao_enabled: true,
            bloom_enabled: true,
            fxaa_enabled: true,
        })
        .unwrap();
        let ssao_raw_slot = plan
            .compiled
            .lifetime(plan.res_ssao_raw.unwrap())
            .unwrap()
            .slot;
        let bloom_mip0_slot = plan.compiled.lifetime(plan.res_bloom_mips[0]).unwrap().slot;
        assert_eq!(
            ssao_raw_slot, bloom_mip0_slot,
            "ssao_raw and bloom_mip_0 must alias onto the same physical GPU texture slot"
        );
        assert!(
            plan.compiled.scratch_slots() < plan.logical_transients,
            "expected fewer physical slots ({}) than logical transients ({})",
            plan.compiled.scratch_slots(),
            plan.logical_transients
        );
    }
}
