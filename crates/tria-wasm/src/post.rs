//! Image effects as named numbers.
use std::slice::from_mut as one;

use tria::render::{PostProcessConfig, ToneMapMode};
use wasm_bindgen::prelude::*;

use crate::{Result, TriaEngine, materials::rejected};

/// In the order of `TONE_MAPS` in `packages/tria-web/src/engine.ts`.
const TONE_MAPS: [ToneMapMode; 6] = [
    ToneMapMode::Reinhard,
    ToneMapMode::Aces,
    ToneMapMode::AgX,
    ToneMapMode::Cineon,
    ToneMapMode::Neutral,
    ToneMapMode::Linear,
];

enum Slot<'a> {
    Numbers(&'a mut [f32]),
    Flag(&'a mut bool),
    ToneMap(&'a mut ToneMapMode),
}

/// The field with the name that JavaScript uses. Names every field of [`PostProcessConfig`],
/// so a new one cannot be forgotten here.
fn slot<'a>(config: &'a mut PostProcessConfig, name: &str) -> Option<Slot<'a>> {
    let PostProcessConfig {
        bloom_enabled,
        bloom_threshold,
        bloom_intensity,
        ssao_enabled,
        ssao_radius,
        ssao_bias,
        ssao_intensity,
        exposure,
        vignette,
        chromatic_aberration,
        tone_map,
        fxaa_enabled,
        taa_enabled,
        taa_blend,
        ssr_enabled,
        ssr_intensity,
        ssr_max_distance,
        volumetric_fog_enabled,
        volumetric_fog_density,
        volumetric_fog_anisotropy,
        dof_enabled,
        dof_focus_distance,
        dof_aperture,
        dof_max_blur,
        motion_blur_enabled,
        motion_blur_shutter,
        film_grain,
        outline_width,
        outline_color,
        outline_hidden_color,
    } = config;
    Some(match name {
        "bloomEnabled" => Slot::Flag(bloom_enabled),
        "bloomThreshold" => Slot::Numbers(one(bloom_threshold)),
        "bloomIntensity" => Slot::Numbers(one(bloom_intensity)),
        "ssaoEnabled" => Slot::Flag(ssao_enabled),
        "ssaoRadius" => Slot::Numbers(one(ssao_radius)),
        "ssaoBias" => Slot::Numbers(one(ssao_bias)),
        "ssaoIntensity" => Slot::Numbers(one(ssao_intensity)),
        "exposure" => Slot::Numbers(one(exposure)),
        "vignette" => Slot::Numbers(one(vignette)),
        "chromaticAberration" => Slot::Numbers(one(chromatic_aberration)),
        "toneMap" => Slot::ToneMap(tone_map),
        "fxaaEnabled" => Slot::Flag(fxaa_enabled),
        "taaEnabled" => Slot::Flag(taa_enabled),
        "taaBlend" => Slot::Numbers(one(taa_blend)),
        "ssrEnabled" => Slot::Flag(ssr_enabled),
        "ssrIntensity" => Slot::Numbers(one(ssr_intensity)),
        "ssrMaxDistance" => Slot::Numbers(one(ssr_max_distance)),
        "volumetricFogEnabled" => Slot::Flag(volumetric_fog_enabled),
        "volumetricFogDensity" => Slot::Numbers(one(volumetric_fog_density)),
        "volumetricFogAnisotropy" => Slot::Numbers(one(volumetric_fog_anisotropy)),
        "dofEnabled" => Slot::Flag(dof_enabled),
        "dofFocusDistance" => Slot::Numbers(one(dof_focus_distance)),
        "dofAperture" => Slot::Numbers(one(dof_aperture)),
        "dofMaxBlur" => Slot::Numbers(one(dof_max_blur)),
        "motionBlurEnabled" => Slot::Flag(motion_blur_enabled),
        "motionBlurShutter" => Slot::Numbers(one(motion_blur_shutter)),
        "filmGrain" => Slot::Numbers(one(film_grain)),
        "outlineWidth" => Slot::Numbers(one(outline_width)),
        "outlineColor" => Slot::Numbers(outline_color),
        "outlineHiddenColor" => Slot::Numbers(outline_hidden_color),
        _ => return None,
    })
}

#[wasm_bindgen]
impl TriaEngine {
    /// Changes the named image effects, all of them or, on an error, none.
    ///
    /// `names` is separated by commas and `values` holds the numbers of each in turn.
    pub fn set_post_process(&mut self, names: &str, values: &[f64]) -> Result<()> {
        let mut config = self.stage.post_process;
        let mut rest = values.iter();
        for name in names.split(',').filter(|name| !name.is_empty()) {
            let slot = slot(&mut config, name)
                .ok_or_else(|| format!("unknown image effect option `{name}`"))?;
            let mut next = || rest.next().ok_or_else(|| format!("`{name}` needs a value"));
            match slot {
                Slot::Numbers(all) => {
                    for number in all {
                        *number = *next()? as f32;
                    }
                }
                Slot::Flag(flag) => *flag = *next()? != 0.0,
                Slot::ToneMap(mode) => {
                    let index = *next()?;
                    *mode = *TONE_MAPS
                        .get(index as usize)
                        .ok_or_else(|| format!("`{name}` has no mode {index}"))?;
                }
            }
        }
        config.validate().map_err(rejected)?;
        self.stage.post_process = config;
        Ok(())
    }

    /// Numbers of the named image effects, in the form that `set_post_process` takes.
    pub fn post_process_values(&self, names: &str) -> Result<Vec<f64>> {
        let mut config = self.stage.post_process;
        let mut values = Vec::new();
        for name in names.split(',') {
            match slot(&mut config, name)
                .ok_or_else(|| format!("unknown image effect option `{name}`"))?
            {
                Slot::Numbers(all) => values.extend(all.iter().map(|v| f64::from(*v))),
                Slot::Flag(flag) => values.push(f64::from(u8::from(*flag))),
                Slot::ToneMap(mode) => {
                    let index = TONE_MAPS.iter().position(|known| known == mode);
                    values.push(index.map_or(-1.0, |i| i as f64));
                }
            }
        }
        Ok(values)
    }

    /// Selects a node with everything below it, or takes it out of the selection. Selected
    /// nodes get an outline.
    pub fn set_node_selected(&mut self, id: u32, selected: bool) -> Result<()> {
        let node = *self.nodes.get(id)?;
        Ok(self.stage.set_node_selected(node, selected)?)
    }
}
