//! Real `tria_render::RenderGraph` physical transient texture pool with lifetime-based slot aliasing.
use std::collections::HashMap;

use tria_render::{CompiledGraph, PassId, RenderGraph, RenderGraphError, RenderPass, ResourceId};
use wgpu::{Device, Texture, TextureFormat, TextureUsages, TextureView};

use crate::effects::{EffectKey, EffectPlan};

/// Physical descriptor class used to alias non-overlapping transient render-graph attachments.
///
/// Class identity uses full structural equality (`Hash + Eq`) across format, dimensions,
/// mip count, sample count, array layers, and usage flags so distinct resource classes
/// can never silently alias onto the same physical GPU texture slot.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct TextureClassDesc {
    pub width: u32,
    pub height: u32,
    pub format: TextureFormat,
    pub sample_count: u32,
    pub array_layers: u32,
    pub mip_level_count: u32,
    pub dimension: wgpu::TextureDimension,
    pub usage: TextureUsages,
}

impl TextureClassDesc {
    pub(crate) fn d2(
        width: u32,
        height: u32,
        format: TextureFormat,
        sample_count: u32,
        array_layers: u32,
        sampled: bool,
    ) -> Self {
        let mut usage = TextureUsages::RENDER_ATTACHMENT;
        if sampled {
            usage |= TextureUsages::TEXTURE_BINDING;
        }
        Self {
            width,
            height,
            format,
            sample_count,
            array_layers,
            mip_level_count: 1,
            dimension: wgpu::TextureDimension::D2,
            usage,
        }
    }
}

/// Size of the shadow array. At least 4, so that adding cascades keeps the texture. The GL
/// backend turns a square array with a multiple of 6 layers into a cube map, which cannot be
/// bound as an array, so such counts get one spare layer.
fn shadow_array_layers(used: u32) -> u32 {
    let layers = used.max(4);
    layers + u32::from(layers.is_multiple_of(6))
}

/// Configuration key for a compiled multi-pass frame graph and its physical transient pool.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct GraphKey {
    pub width: u32,
    pub height: u32,
    pub sample_count: u32,
    pub hdr_format: TextureFormat,
    pub screen_refraction: bool,
    #[cfg(not(target_arch = "wasm32"))]
    pub depth_capture: bool,
    pub shadow_res: u32,
    pub shadows_enabled: bool,
    /// Maps in use: cascades, then point and spot light views.
    pub shadow_layers: u32,
    pub ssao_enabled: bool,
    pub ssr_enabled: bool,
    pub volumetric_fog_enabled: bool,
    pub taa_enabled: bool,
    pub bloom_enabled: bool,
    pub fxaa_enabled: bool,
    pub effects: EffectKey,
}

/// Compiled `RenderGraph` pass IDs and logical transient resource handles for a complete frame.
pub(crate) struct FrameGraphPlan {
    pub compiled: CompiledGraph,
    pub key: GraphKey,
    pub logical_transients: usize,
    pub hiz_mip_count: u32,
    // Passes
    pub pass_csm: Option<PassId>,
    pub pass_scene: PassId,
    #[cfg(not(target_arch = "wasm32"))]
    pub pass_depth_capture: Option<PassId>,
    pub pass_screen_snapshot: Option<PassId>,
    pub pass_screen_glass: Option<PassId>,
    pub pass_hiz: Option<PassId>,
    pub pass_ssr: Option<PassId>,
    pub pass_froxel_compute: Option<PassId>,
    pub pass_froxel_apply: Option<PassId>,
    pub pass_velocity: Option<PassId>,
    pub pass_taa: Option<PassId>,
    pub pass_ssao: Option<PassId>,
    pub pass_ssao_blur: Option<PassId>,
    pub pass_bloom_down: Vec<PassId>,
    pub pass_bloom_up: Vec<PassId>,
    pub pass_post: PassId,
    pub pass_fxaa: Option<PassId>,
    pub effects: EffectPlan,
    // Logical transient resources (mapped to physical aliased slots via `compiled.lifetime(res)`)
    pub res_shadow_array: Option<ResourceId>,
    pub res_hdr_msaa: Option<ResourceId>,
    pub res_depth: ResourceId,
    pub res_hdr_color: ResourceId,
    pub res_screen_color: Option<ResourceId>,
    pub res_screen_depth: Option<ResourceId>,
    pub res_hiz_depth: Option<ResourceId>,
    pub res_ssr_color: Option<ResourceId>,
    pub res_vol_color: Option<ResourceId>,
    pub res_velocity: Option<ResourceId>,
    pub res_ssao_raw: Option<ResourceId>,
    pub res_ssao_blur: Option<ResourceId>,
    pub res_bloom_mips: Vec<ResourceId>,
    pub res_ldr_pre_fxaa: Option<ResourceId>,
    pub slot_descs: Vec<TextureClassDesc>,
}

impl FrameGraphPlan {
    pub fn build(key: GraphKey) -> Result<Self, RenderGraphError> {
        let mut graph = RenderGraph::new();
        let mut class_ids = HashMap::<TextureClassDesc, u64>::new();
        let mut class_descs = Vec::<TextureClassDesc>::new();
        let mut logical_transients = 0usize;

        let mut add_transient = |graph: &mut RenderGraph,
                                 name: &str,
                                 desc: TextureClassDesc|
         -> Result<ResourceId, RenderGraphError> {
            let cid = match class_ids.get(&desc) {
                Some(&id) => id,
                None => {
                    let id = class_descs.len() as u64;
                    class_ids.insert(desc, id);
                    class_descs.push(desc);
                    id
                }
            };
            logical_transients += 1;
            graph.transient(name, cid)
        };

        let presentation = graph.add_resource("presentation")?;

        let res_shadow_array = if key.shadows_enabled {
            Some(add_transient(
                &mut graph,
                "csm_shadow_array",
                TextureClassDesc::d2(
                    key.shadow_res.max(16),
                    key.shadow_res.max(16),
                    TextureFormat::Depth32Float,
                    1,
                    shadow_array_layers(key.shadow_layers),
                    true,
                ),
            )?)
        } else {
            None
        };

        let need_hiz = key.ssr_enabled || key.volumetric_fog_enabled;
        let depth_sampled =
            key.ssao_enabled || need_hiz || key.taa_enabled || key.effects.read_depth();
        let mut depth_desc = TextureClassDesc::d2(
            key.width,
            key.height,
            TextureFormat::Depth32Float,
            key.sample_count,
            1,
            depth_sampled,
        );
        if key.screen_refraction {
            depth_desc.usage |= TextureUsages::COPY_SRC;
        }
        #[cfg(not(target_arch = "wasm32"))]
        if key.depth_capture {
            if key.sample_count == 4 {
                // Only an explicit minimum-depth resolve reads scene MSAA depth.
                depth_desc.usage |= TextureUsages::TEXTURE_BINDING;
            } else {
                depth_desc.usage |= TextureUsages::COPY_SRC;
            }
        }
        let res_depth = add_transient(&mut graph, "scene_depth", depth_desc)?;

        let res_hdr_msaa = if key.sample_count > 1 {
            Some(add_transient(
                &mut graph,
                "hdr_msaa",
                TextureClassDesc::d2(
                    key.width,
                    key.height,
                    key.hdr_format,
                    key.sample_count,
                    1,
                    false,
                ),
            )?)
        } else {
            None
        };

        let mut full_hdr_desc =
            TextureClassDesc::d2(key.width, key.height, key.hdr_format, 1, 1, true);
        if key.screen_refraction {
            full_hdr_desc.usage |= TextureUsages::COPY_SRC;
        }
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

        // Explicit caller-owned output is never a transient/aliased slot.
        #[cfg(not(target_arch = "wasm32"))]
        let pass_depth_capture = if key.depth_capture {
            let capture = graph.add_resource("opaque_depth_capture")?;
            Some(
                graph.add_pass(
                    RenderPass::new(if key.sample_count == 4 {
                        "opaque_depth_capture_min4"
                    } else {
                        "opaque_depth_capture_copy"
                    })
                        .after(pass_scene)
                        .reads(res_depth)
                        .writes(capture),
                )?,
            )
        } else {
            None
        };

        // Sole admitted optical draw follows an immutable opaque-only capture.
        let (pass_screen_snapshot, pass_screen_glass, res_screen_color, res_screen_depth) =
            if key.screen_refraction {
                let capture_usage = TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING;
                let color = add_transient(
                    &mut graph,
                    "screen_opaque_color",
                    TextureClassDesc {
                        usage: capture_usage,
                        ..full_hdr_desc
                    },
                )?;
                let depth = add_transient(
                    &mut graph,
                    "screen_opaque_depth",
                    TextureClassDesc {
                        usage: capture_usage,
                        ..depth_desc
                    },
                )?;
                let snapshot = graph.add_pass(
                    RenderPass::new("screen_opaque_snapshot")
                        .after(pass_scene)
                        .reads(res_hdr_color)
                        .reads(res_depth)
                        .writes(color)
                        .writes(depth),
                )?;
                let mut glass = RenderPass::new("screen_glass")
                    .after(snapshot)
                    .reads(color)
                    .reads(depth)
                    .read_writes(res_hdr_color)
                    .read_writes(res_depth);
                // The split optical pass still evaluates the ordinary shadow receiver.
                if let Some(shadow) = res_shadow_array {
                    glass = glass.reads(shadow);
                }
                let glass = graph.add_pass(glass)?;
                (Some(snapshot), Some(glass), Some(color), Some(depth))
            } else {
                (None, None, None, None)
            };

        // Track the active full-res HDR resource flowing into downstream stages
        let mut active_hdr_res = res_hdr_color;
        let mut last_hdr_pass = pass_screen_glass.unwrap_or(pass_scene);
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(capture) = pass_depth_capture {
            last_hdr_pass = capture;
        }

        // Pass 6.5a: Multi-mip R32Float Hi-Z Depth Pyramid (shared by SSR and Volumetric Fog)
        let max_dim = key.width.max(key.height).max(1);
        let hiz_mip_count = if need_hiz {
            ((max_dim as f32).log2().floor() as u32 + 1).clamp(1, 4)
        } else {
            1
        };
        let (pass_hiz, res_hiz_depth) = if need_hiz {
            let mut hiz_desc =
                TextureClassDesc::d2(key.width, key.height, TextureFormat::R32Float, 1, 1, true);
            hiz_desc.mip_level_count = hiz_mip_count;
            let hiz = add_transient(&mut graph, "hiz_depth", hiz_desc)?;
            let p_hiz = graph.add_pass(
                RenderPass::new("hiz_pyramid")
                    .after(pass_scene)
                    .reads(res_depth)
                    .writes(hiz),
            )?;
            (Some(p_hiz), Some(hiz))
        } else {
            (None, None)
        };

        // Pass 6.5b: Hi-Z Screen-Space Reflections (Tier 0)
        let (pass_ssr, res_ssr_color) = if key.ssr_enabled {
            let ssr_out = add_transient(&mut graph, "ssr_color", full_hdr_desc)?;
            let p_ssr = graph.add_pass(
                RenderPass::new("ssr")
                    .after(pass_hiz.unwrap_or(pass_scene))
                    .reads(active_hdr_res)
                    .reads(res_hiz_depth.unwrap())
                    .writes(ssr_out),
            )?;
            active_hdr_res = ssr_out;
            last_hdr_pass = p_ssr;
            (Some(p_ssr), Some(ssr_out))
        } else {
            (None, None)
        };

        // Pass 6.5c: 3D Volumetric Froxel Fog (Compute + Apply, persistent 3D ping-pong history)
        let (pass_froxel_compute, pass_froxel_apply, res_vol_color) = if key.volumetric_fog_enabled
        {
            let froxel_vol = graph.add_resource("froxel_volume")?;
            let vol_out = add_transient(&mut graph, "volumetric_color", full_hdr_desc)?;
            let p_comp = graph.add_pass(
                RenderPass::new("froxel_scatter")
                    .after(pass_scene)
                    .writes(froxel_vol),
            )?;
            let mut apply_pass = RenderPass::new("froxel_apply")
                .after(p_comp)
                .after(last_hdr_pass)
                .reads(active_hdr_res)
                .reads(froxel_vol)
                .writes(vol_out);
            if let Some(hiz) = res_hiz_depth {
                apply_pass = apply_pass.after(pass_hiz.unwrap()).reads(hiz);
            }
            let p_apply = graph.add_pass(apply_pass)?;
            active_hdr_res = vol_out;
            last_hdr_pass = p_apply;
            (Some(p_comp), Some(p_apply), Some(vol_out))
        } else {
            (None, None, None)
        };

        // Pass 6.5d: Velocity + YCoCg Variance-Clipped TAA (persistent HDR ping-pong history)
        let (pass_velocity, pass_taa, res_velocity) = if key.taa_enabled {
            let vel_desc =
                TextureClassDesc::d2(key.width, key.height, TextureFormat::Rg16Float, 1, 1, true);
            let vel = add_transient(&mut graph, "velocity_rg16f", vel_desc)?;
            let taa_hist = graph.add_resource("taa_history")?;
            let p_vel = graph.add_pass(
                RenderPass::new("velocity")
                    .after(pass_scene)
                    .reads(res_depth)
                    .writes(vel),
            )?;
            let p_taa = graph.add_pass(
                RenderPass::new("taa_resolve")
                    .after(p_vel)
                    .after(last_hdr_pass)
                    .reads(active_hdr_res)
                    .reads(vel)
                    .writes(taa_hist),
            )?;
            active_hdr_res = taa_hist;
            last_hdr_pass = p_taa;
            (Some(p_vel), Some(p_taa), Some(vel))
        } else {
            (None, None, None)
        };

        // Pass 7a: SSAO + SSAO blur (half resolution, active HDR/scene format)
        let half_w = (key.width / 2).max(1);
        let half_h = (key.height / 2).max(1);
        let half_hdr_desc = TextureClassDesc::d2(half_w, half_h, key.hdr_format, 1, 1, true);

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

        // Pass 7a2: Depth of field, camera motion blur and the mask of selected objects
        let effects = EffectPlan::build(
            &key,
            &mut graph,
            &mut add_transient,
            pass_scene,
            res_depth,
            res_ssao_blur,
            (&mut active_hdr_res, &mut last_hdr_pass),
        )?;
        let res_composite_ao = res_ssao_blur.filter(|_| !key.effects.lens);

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
                let desc = TextureClassDesc::d2(mw, mh, key.hdr_format, 1, 1, true);
                res_bloom_mips.push(add_transient(
                    &mut graph,
                    &format!("bloom_mip_{level}"),
                    desc,
                )?);
                mw = (mw / 2).max(1);
                mh = (mh / 2).max(1);
            }
            let mut prev_pass = pass_ssao_blur.unwrap_or(last_hdr_pass);
            for level in 0..res_bloom_mips.len() {
                let src = if level == 0 {
                    active_hdr_res
                } else {
                    res_bloom_mips[level - 1]
                };
                let dst = res_bloom_mips[level];
                let mut bp = RenderPass::new(format!("bloom_down_{level}"))
                    .after(prev_pass)
                    .reads(src)
                    .writes(dst);
                if level == 0 {
                    bp = bp.after(last_hdr_pass);
                }
                let p = graph.add_pass(bp)?;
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
                .after(last_hdr_pass)
                .reads(active_hdr_res)
                .writes(ldr);
            if let Some(ao) = res_composite_ao {
                p_post = p_post.reads(ao);
            }
            if let Some(outline) = effects.outline_view() {
                p_post = p_post.reads(outline);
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
                .after(last_hdr_pass)
                .reads(active_hdr_res)
                .writes(presentation);
            if let Some(ao) = res_composite_ao {
                p_post = p_post.reads(ao);
            }
            if let Some(outline) = effects.outline_view() {
                p_post = p_post.reads(outline);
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
            res_screen_color,
            res_screen_depth,
            res_hiz_depth,
            res_ssr_color,
            res_vol_color,
            res_velocity,
            res_ssao_raw,
            res_ssao_blur,
            res_ldr_pre_fxaa,
        ]
        .into_iter()
        .flatten()
        .chain(res_bloom_mips.iter().copied())
        .chain(effects.resources());

        for res in all_res {
            if let Some(lt) = compiled.lifetime(res)
                && let Some(&desc) = class_descs.get(lt.class as usize)
            {
                slot_descs[lt.slot] = desc;
            }
        }

        Ok(Self {
            compiled,
            key,
            logical_transients,
            hiz_mip_count,
            pass_csm,
            pass_scene,
            #[cfg(not(target_arch = "wasm32"))]
            pass_depth_capture,
            pass_screen_snapshot,
            pass_screen_glass,
            pass_hiz,
            pass_ssr,
            pass_froxel_compute,
            pass_froxel_apply,
            pass_velocity,
            pass_taa,
            pass_ssao,
            pass_ssao_blur,
            pass_bloom_down,
            pass_bloom_up,
            pass_post,
            pass_fxaa,
            effects,
            res_shadow_array,
            res_hdr_msaa,
            res_depth,
            res_hdr_color,
            res_screen_color,
            res_screen_depth,
            res_hiz_depth,
            res_ssr_color,
            res_vol_color,
            res_velocity,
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
    pub mip_views: Vec<TextureView>,
    pub desc: TextureClassDesc,
}

/// Persistent double-buffered history texture pair owned outside [`TransientPool`]
/// for cross-frame temporal passes (Wave B.3 TAA and 3D volumetric froxel reprojection).
pub(crate) struct PersistentPingPong {
    _textures: [Texture; 2],
    views: [TextureView; 2],
    read_idx: usize,
    valid: bool,
    desc: TextureClassDesc,
}

impl PersistentPingPong {
    pub fn new(device: &Device, label: &str, desc: TextureClassDesc) -> Self {
        let make = |suffix: &str| {
            let tex = device.create_texture(&wgpu::TextureDescriptor {
                label: Some(&format!("{label}_{suffix}")),
                size: wgpu::Extent3d {
                    width: desc.width,
                    height: desc.height,
                    depth_or_array_layers: desc.array_layers,
                },
                mip_level_count: desc.mip_level_count,
                sample_count: desc.sample_count,
                dimension: desc.dimension,
                format: desc.format,
                usage: desc.usage,
                view_formats: &[],
            });
            let view = match desc.dimension {
                wgpu::TextureDimension::D3 => tex.create_view(&wgpu::TextureViewDescriptor {
                    dimension: Some(wgpu::TextureViewDimension::D3),
                    ..Default::default()
                }),
                wgpu::TextureDimension::D2 if desc.array_layers > 1 => {
                    tex.create_view(&wgpu::TextureViewDescriptor {
                        dimension: Some(wgpu::TextureViewDimension::D2Array),
                        base_array_layer: 0,
                        array_layer_count: Some(desc.array_layers),
                        ..Default::default()
                    })
                }
                _ => tex.create_view(&Default::default()),
            };
            (tex, view)
        };
        let (t0, v0) = make("a");
        let (t1, v1) = make("b");
        Self {
            _textures: [t0, t1],
            views: [v0, v1],
            read_idx: 0,
            valid: false,
            desc,
        }
    }

    pub fn read_view(&self) -> &TextureView {
        &self.views[self.read_idx]
    }

    pub fn write_view(&self) -> &TextureView {
        &self.views[1 - self.read_idx]
    }

    pub fn swap(&mut self) {
        self.read_idx = 1 - self.read_idx;
    }

    pub fn is_valid(&self) -> bool {
        self.valid
    }

    pub fn invalidate(&mut self) {
        self.valid = false;
    }

    pub fn mark_valid(&mut self) {
        self.valid = true;
    }

    pub fn desc(&self) -> TextureClassDesc {
        self.desc
    }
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
            let texture = device.create_texture(&wgpu::TextureDescriptor {
                label: Some(&format!("Tria RG slot {slot_idx}")),
                size: wgpu::Extent3d {
                    width: desc.width,
                    height: desc.height,
                    depth_or_array_layers: desc.array_layers,
                },
                mip_level_count: desc.mip_level_count,
                sample_count: desc.sample_count,
                dimension: desc.dimension,
                format: desc.format,
                usage: desc.usage,
                view_formats: &[],
            });
            let view = match desc.dimension {
                wgpu::TextureDimension::D3 => texture.create_view(&wgpu::TextureViewDescriptor {
                    dimension: Some(wgpu::TextureViewDimension::D3),
                    ..Default::default()
                }),
                wgpu::TextureDimension::D2 if desc.array_layers > 1 => {
                    texture.create_view(&wgpu::TextureViewDescriptor {
                        dimension: Some(wgpu::TextureViewDimension::D2Array),
                        base_array_layer: 0,
                        array_layer_count: Some(desc.array_layers),
                        ..Default::default()
                    })
                }
                _ => texture.create_view(&Default::default()),
            };
            let mut layer_views = Vec::new();
            if desc.dimension == wgpu::TextureDimension::D2 && desc.array_layers > 1 {
                for layer in 0..desc.array_layers {
                    layer_views.push(texture.create_view(&wgpu::TextureViewDescriptor {
                        dimension: Some(wgpu::TextureViewDimension::D2),
                        base_array_layer: layer,
                        array_layer_count: Some(1),
                        ..Default::default()
                    }));
                }
            }
            let mut mip_views = Vec::new();
            if desc.mip_level_count > 1 {
                for mip in 0..desc.mip_level_count {
                    mip_views.push(texture.create_view(&wgpu::TextureViewDescriptor {
                        base_mip_level: mip,
                        mip_level_count: Some(1),
                        ..Default::default()
                    }));
                }
            }
            slots.push(PhysicalSlot {
                _texture: texture,
                view,
                layer_views,
                mip_views,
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

    pub fn mip_view(&self, res: ResourceId, mip: u32) -> &TextureView {
        let slot = self.slot(res);
        if slot.mip_views.is_empty() {
            debug_assert_eq!(mip, 0);
            &slot.view
        } else {
            &slot.mip_views[mip as usize]
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn screen_refraction_snapshots_and_shadow_lifetimes_are_distinct() {
        let key = GraphKey {
            width: 129,
            height: 97,
            sample_count: 1,
            hdr_format: TextureFormat::Rgba16Float,
            screen_refraction: true,
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: false,
            shadow_res: 128,
            shadows_enabled: true,
            shadow_layers: 4,
            ssao_enabled: false,
            ssr_enabled: false,
            volumetric_fog_enabled: false,
            taa_enabled: false,
            bloom_enabled: false,
            fxaa_enabled: false,
            effects: EffectKey::default(),
        };
        let plan = FrameGraphPlan::build(key).unwrap();
        assert_eq!(
            plan.compiled.ordered_names().collect::<Vec<_>>(),
            [
                "csm_shadow",
                "scene_hdr",
                "screen_opaque_snapshot",
                "screen_glass",
                "post_composite"
            ]
        );
        let glass_index = plan
            .compiled
            .order()
            .iter()
            .position(|&p| Some(p) == plan.pass_screen_glass)
            .unwrap();
        let resources = [
            plan.res_hdr_color,
            plan.res_depth,
            plan.res_screen_color.unwrap(),
            plan.res_screen_depth.unwrap(),
        ];
        let lifetimes = resources.map(|r| plan.compiled.lifetime(r).unwrap());
        let slots = lifetimes.map(|l| l.slot);
        for i in 0..slots.len() {
            for j in i + 1..slots.len() {
                assert_ne!(slots[i], slots[j]);
            }
        }
        for (i, slot) in slots.into_iter().enumerate() {
            let desc = plan.slot_descs[slot];
            assert_eq!(
                (
                    desc.width,
                    desc.height,
                    desc.sample_count,
                    desc.mip_level_count,
                    desc.array_layers
                ),
                (129, 97, 1, 1, 1)
            );
            assert_eq!(
                desc.format,
                if i % 2 == 0 {
                    TextureFormat::Rgba16Float
                } else {
                    TextureFormat::Depth32Float
                }
            );
            assert!(lifetimes[i].last >= glass_index);
            if i < 2 {
                assert!(
                    desc.usage
                        .contains(TextureUsages::RENDER_ATTACHMENT | TextureUsages::COPY_SRC)
                );
            } else {
                assert_eq!(
                    desc.usage,
                    TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING
                );
            }
        }
        assert!(
            plan.compiled
                .lifetime(plan.res_shadow_array.unwrap())
                .unwrap()
                .last
                >= glass_index
        );
        let old = FrameGraphPlan::build(GraphKey {
            screen_refraction: false,
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: false,
            ..key
        })
        .unwrap();
        assert_eq!(
            old.compiled.ordered_names().collect::<Vec<_>>(),
            ["csm_shadow", "scene_hdr", "post_composite"]
        );
        assert!(
            old.pass_screen_snapshot.is_none()
                && old.pass_screen_glass.is_none()
                && old.res_screen_color.is_none()
                && old.res_screen_depth.is_none()
        );
    }

    #[test]
    fn shadow_arrays_never_look_like_cube_maps() {
        assert_eq!([0, 1, 4, 5].map(shadow_array_layers), [4, 4, 4, 5]);
        assert_eq!(
            [6, 7, 12, 18, 20].map(shadow_array_layers),
            [7, 7, 13, 19, 20]
        );
    }

    #[test]
    fn render_graph_physically_aliases_ssao_and_bloom_slots() {
        let plan = FrameGraphPlan::build(GraphKey {
            width: 512,
            height: 512,
            sample_count: 4,
            hdr_format: TextureFormat::Rgba16Float,
            screen_refraction: false,
            #[cfg(not(target_arch = "wasm32"))]
            depth_capture: false,
            shadow_res: 512,
            shadows_enabled: true,
            shadow_layers: 4,
            ssao_enabled: true,
            ssr_enabled: false,
            volumetric_fog_enabled: false,
            taa_enabled: false,
            bloom_enabled: true,
            fxaa_enabled: true,
            effects: EffectKey::default(),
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

    #[test]
    fn unlisted_formats_never_alias_physical_slots() {
        let mut graph = RenderGraph::new();
        let mut class_ids = HashMap::<TextureClassDesc, u64>::new();
        let mut register = |graph: &mut RenderGraph, name: &str, desc: TextureClassDesc| {
            let next = class_ids.len() as u64;
            let cid = *class_ids.entry(desc).or_insert(next);
            graph.transient(name, cid).unwrap()
        };

        // Sequential non-overlapping lifetimes with identical dimensions:
        // previously all three fell into `_ => 99` and aliased onto slot 0.
        let rg16f = register(
            &mut graph,
            "velocity_rg16f",
            TextureClassDesc::d2(512, 512, TextureFormat::Rg16Float, 1, 1, true),
        );
        let r32f = register(
            &mut graph,
            "hiz_r32f",
            TextureClassDesc::d2(512, 512, TextureFormat::R32Float, 1, 1, true),
        );
        let rgba32f = register(
            &mut graph,
            "accum_rgba32f",
            TextureClassDesc::d2(512, 512, TextureFormat::Rgba32Float, 1, 1, true),
        );
        let out = graph.add_resource("out").unwrap();
        let p0 = graph.add_pass(RenderPass::new("p0").writes(rg16f)).unwrap();
        let p1 = graph
            .add_pass(RenderPass::new("p1").after(p0).reads(rg16f).writes(r32f))
            .unwrap();
        let p2 = graph
            .add_pass(RenderPass::new("p2").after(p1).reads(r32f).writes(rgba32f))
            .unwrap();
        graph
            .add_pass(RenderPass::new("p3").after(p2).reads(rgba32f).writes(out))
            .unwrap();

        let compiled = graph.compile().unwrap();
        let s0 = compiled.lifetime(rg16f).unwrap().slot;
        let s1 = compiled.lifetime(r32f).unwrap().slot;
        let s2 = compiled.lifetime(rgba32f).unwrap().slot;
        assert_eq!(class_ids.len(), 3);
        assert_ne!(s0, s1);
        assert_ne!(s1, s2);
        assert_ne!(s0, s2);
        assert_eq!(compiled.scratch_slots(), 3);
    }

    #[test]
    fn d3_and_multimip_descriptors_never_alias_d2_single_mip() {
        let mut graph = RenderGraph::new();
        let mut class_ids = HashMap::<TextureClassDesc, u64>::new();
        let mut register = |graph: &mut RenderGraph, name: &str, desc: TextureClassDesc| {
            let next = class_ids.len() as u64;
            let cid = *class_ids.entry(desc).or_insert(next);
            graph.transient(name, cid).unwrap()
        };

        let base_d2 = TextureClassDesc::d2(64, 64, TextureFormat::Rgba16Float, 1, 1, true);
        let mut multi_mip = base_d2;
        multi_mip.mip_level_count = 4;
        let mut froxel_d3 = base_d2;
        froxel_d3.dimension = wgpu::TextureDimension::D3;
        froxel_d3.array_layers = 16;
        froxel_d3.usage |= TextureUsages::STORAGE_BINDING;

        let r0 = register(&mut graph, "base_d2", base_d2);
        let r1 = register(&mut graph, "multi_mip_d2", multi_mip);
        let r2 = register(&mut graph, "froxel_d3", froxel_d3);
        let out = graph.add_resource("out").unwrap();
        let p0 = graph.add_pass(RenderPass::new("p0").writes(r0)).unwrap();
        let p1 = graph
            .add_pass(RenderPass::new("p1").after(p0).reads(r0).writes(r1))
            .unwrap();
        let p2 = graph
            .add_pass(RenderPass::new("p2").after(p1).reads(r1).writes(r2))
            .unwrap();
        graph
            .add_pass(RenderPass::new("p3").after(p2).reads(r2).writes(out))
            .unwrap();

        let compiled = graph.compile().unwrap();
        assert_eq!(compiled.scratch_slots(), 3);
        assert_ne!(
            compiled.lifetime(r0).unwrap().slot,
            compiled.lifetime(r1).unwrap().slot
        );
        assert_ne!(
            compiled.lifetime(r1).unwrap().slot,
            compiled.lifetime(r2).unwrap().slot
        );
    }
}
