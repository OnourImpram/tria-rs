use super::*;
use tria_wgpu::{Options, Presenter, wgpu};
use wasm_bindgen::prelude::*;
use web_sys::HtmlCanvasElement;

fn js(e: impl std::fmt::Display) -> JsValue {
    JsValue::from_str(&e.to_string())
}

/// Interactive WASM controller bridged directly to `apps/studio/index.html`.
#[wasm_bindgen]
pub struct Studio {
    exhibit: Exhibit,
    last: Option<(Frame, PerspectiveCamera)>,
    pixels: Option<SoftwareFramebuffer>,
    triangles: usize,
    draws: usize,
    instances: usize,
    resident_meshes: usize,
    resident_textures: usize,
}

#[wasm_bindgen]
impl Studio {
    /// Construct Studio on any of the 10 built-in showcase scenes (`0..10`).
    #[wasm_bindgen(constructor)]
    pub fn new(mode: u32) -> std::result::Result<Studio, JsValue> {
        Ok(Self {
            exhibit: Exhibit::new(mode).map_err(js)?,
            last: None,
            pixels: None,
            triangles: 0,
            draws: 0,
            instances: 0,
            resident_meshes: 0,
            resident_textures: 0,
        })
    }

    /// Load a local `.glb`, `.gltf`, `.obj`, `.ply` (3DGS), `.hdr` (Radiance), or `.exr` (OpenEXR) file.
    ///
    /// Returns a status string (warnings or confirmation message). `.hdr`/`.exr` updates IBL on
    /// the current scene in place and returns `"HDR:<w>x<h>"`.
    pub fn load(&mut self, name: &str, data: &[u8]) -> std::result::Result<String, JsValue> {
        let lower = name.to_ascii_lowercase();
        if lower.ends_with(".hdr")
            || lower.ends_with(".exr")
            || data.starts_with(b"#?RADIANCE")
            || data.starts_with(b"#?RGBE")
            || (data.len() >= 4 && &data[..4] == b"\x76\x2f\x31\x01")
        {
            let (w, h) = self.exhibit.load_hdr(data).map_err(js)?;
            return Ok(format!("HDR:{w}x{h}"));
        }
        let fresh = if lower.ends_with(".ttf") || lower.ends_with(".otf") {
            Exhibit::load_font_text(data, "TRIA.RS", name).map_err(js)?
        } else if lower.ends_with(".ply")
            || data.starts_with(b"ply\n")
            || data.starts_with(b"ply\r\n")
        {
            Exhibit::load_ply(data, name).map_err(js)?
        } else {
            Exhibit::load(data).map_err(js)?
        };
        let warnings = fresh.warnings.join(" · ");
        self.exhibit = fresh;
        self.last = None;
        Ok(warnings)
    }

    /// Replace the scene with one local JSON glTF and its exact named binary companion.
    /// If parsing fails, retain the current scene, selection, history and rendered frame.
    pub fn load_gltf_pair(
        &mut self,
        name: &str,
        data: &[u8],
        companion_name: &str,
        companion: &[u8],
    ) -> std::result::Result<String, JsValue> {
        if !name.to_ascii_lowercase().ends_with(".gltf") {
            return Err(js("Choose exactly one .gltf and one .bin companion."));
        }
        let fresh = Exhibit::load_gltf_pair(data, companion_name, companion).map_err(js)?;
        let warnings = fresh.warnings.join(" · ");
        self.exhibit = fresh;
        self.last = None;
        Ok(warnings)
    }

    /// Replace the scene with one local JSON glTF, its exact named binary
    /// companion and exact named PNG. No current scene is changed on failure.
    pub fn load_gltf_trio(
        &mut self,
        name: &str,
        data: &[u8],
        bin_name: &str,
        bin: &[u8],
        png_name: &str,
        png: &[u8],
    ) -> std::result::Result<String, JsValue> {
        if !Exhibit::plain_local_trio_name(name, ".gltf") {
            return Err(js("Choose a plain local .gltf filename."));
        }
        let fresh = Exhibit::load_gltf_trio(data, bin_name, bin, png_name, png).map_err(js)?;
        let warnings = fresh.warnings.join(" · ");
        self.exhibit = fresh;
        self.last = None;
        Ok(warnings)
    }

    /// Advance simulation and extract a validated [`Frame`] for the viewport size.
    #[allow(clippy::too_many_arguments)]
    pub fn update(
        &mut self,
        width: u32,
        height: u32,
        t: f32,
        yaw: f32,
        pitch: f32,
        zoom: f32,
        light: f32,
    ) -> std::result::Result<(), JsValue> {
        let pair = self
            .exhibit
            .frame_sized(width, height, t, yaw, pitch, zoom, light)
            .map_err(js)?;
        self.triangles = pair.0.draws.iter().map(|d| d.mesh.triangle_count()).sum();
        self.instances = pair.0.draws.len();
        self.draws = self.instances;
        self.last = Some(pair);
        Ok(())
    }

    /// Configure full HDR post-processing (applies to BOTH WebGPU and CPU backends).
    #[allow(clippy::too_many_arguments)]
    pub fn set_post_process(
        &mut self,
        exposure: f32,
        bloom_enabled: bool,
        bloom_intensity: f32,
        ssao_enabled: bool,
        tone_map_mode: u32,
        fxaa_enabled: bool,
        vignette: f32,
    ) -> std::result::Result<(), JsValue> {
        let tone_map = match tone_map_mode {
            0 => ToneMapMode::Aces,
            1 => ToneMapMode::AgX,
            2 => ToneMapMode::Reinhard,
            _ => ToneMapMode::Linear,
        };
        let mut cfg = self.exhibit.settings.post;
        cfg.exposure = exposure.clamp(0.1, 4.0);
        cfg.bloom_enabled = bloom_enabled;
        cfg.bloom_intensity = bloom_intensity.clamp(0.0, 2.5);
        cfg.ssao_enabled = ssao_enabled;
        cfg.tone_map = tone_map;
        cfg.fxaa_enabled = fxaa_enabled;
        cfg.vignette = vignette.clamp(0.0, 1.0);
        self.exhibit.set_post_process(cfg).map_err(js)
    }

    /// Configure Tier 0 Wave B.3 advanced GPU passes (TAA, Hi-Z SSR, 3D Volumetric Froxel Fog).
    pub fn set_advanced_post(
        &mut self,
        taa_enabled: bool,
        ssr_enabled: bool,
        volumetric_fog_enabled: bool,
    ) -> std::result::Result<(), JsValue> {
        let mut cfg = self.exhibit.settings.post;
        cfg.taa_enabled = taa_enabled;
        cfg.ssr_enabled = ssr_enabled;
        cfg.volumetric_fog_enabled = volumetric_fog_enabled;
        self.exhibit.set_post_process(cfg).map_err(js)
    }

    /// Whether the active scene exposes live 3D spatial audio emitters.
    pub fn has_audio(&self) -> bool {
        self.exhibit.has_audio()
    }

    /// Mix `frames` stereo f32 PCM samples `[L0, R0, ...]` for the WebAudio `AudioWorklet` bridge.
    pub fn mix_audio_stereo(&mut self, frames: u32, sample_rate: u32) -> Vec<f32> {
        self.exhibit.mix_audio_stereo(frames as usize, sample_rate)
    }

    /// Update sun elevation (radians) and IBL intensity multiplier.
    pub fn set_lighting(&mut self, elevation: f32, ibl_intensity: f32) {
        self.exhibit.settings.sun_elevation = elevation.clamp(0.15, 1.48);
        self.exhibit.set_ibl_intensity(ibl_intensity);
    }

    /// Authoritative Studio-only local HDR/EXR source readback.
    pub fn local_ibl_state_json(&self) -> String {
        match self.exhibit.local_ibl_dimensions() {
            Some((width, height)) => {
                format!(r#"{{"custom":true,"width":{width},"height":{height}}}"#)
            }
            None => r#"{"custom":false,"width":null,"height":null}"#.to_owned(),
        }
    }

    /// Restore the original native lighting without replacing or editing the scene.
    pub fn restore_local_ibl(&mut self) -> bool {
        self.exhibit.restore_local_ibl()
    }

    /// Apply or clear interactive PBR material inspector overrides.
    pub fn set_material_override(
        &mut self,
        active: bool,
        roughness: f32,
        metallic: f32,
        clearcoat: f32,
        sheen: f32,
        iridescence: f32,
    ) {
        self.exhibit.set_material_override(MaterialOverride {
            active,
            roughness,
            metallic,
            clearcoat,
            sheen,
            iridescence,
        });
    }

    /// Select active glTF animation clip index.
    pub fn set_clip(&mut self, clip_index: usize) {
        self.exhibit.set_clip(clip_index);
    }

    /// Studio-only current local imported animation preview policy (JSON, or null).
    pub fn clip_preview_state_json(&self) -> String {
        self.exhibit.clip_preview_state_json()
    }

    /// Change a local active clip preview policy without seeking, editing the
    /// authored animation, or adding an undo command. Denials and no-ops are atomic.
    pub fn set_clip_preview_policy(
        &mut self,
        clip: f64,
        expected: &str,
        next: &str,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&clip) || clip.fract() != 0.0 {
            return Err(js(
                "Animation clip index must be a non-negative safe integer",
            ));
        }
        Ok(self
            .exhibit
            .set_clip_preview_policy(clip as u64, expected, next))
    }

    /// Drop a new dynamic rigid body in Scene 5 (`0=Sphere`, `1=Box`, `2=Capsule`).
    pub fn drop_physics_body(&mut self, kind: u32) -> std::result::Result<usize, JsValue> {
        self.exhibit.drop_physics_body(kind).map_err(js)
    }

    /// Switch active `tria-shader` preset (`0..7`) & uniform param in Scene 7.
    pub fn set_shader_preset(
        &mut self,
        preset: u32,
        param0: f32,
    ) -> std::result::Result<(), JsValue> {
        self.exhibit.set_shader_preset(preset, param0).map_err(js)
    }

    /// Real generated WGSL text for the active `tria-shader` preset in Scene 7.
    pub fn shader_wgsl(&self) -> String {
        self.exhibit.shader_wgsl().to_owned()
    }

    /// JSON metadata for the active `tria-shader` preset.
    pub fn shader_info_json(&self) -> String {
        self.exhibit.shader_info_json()
    }

    /// Canonical deterministic RFC 8259 JSON representation of the active `tria-shader` graph.
    pub fn shader_graph_json(&self) -> String {
        self.exhibit.shader_graph_json().to_owned()
    }

    /// Transactionally validate and hot-reload a JSON shader graph in Scene 7.
    pub fn load_shader_graph_json(
        &mut self,
        json: &str,
        param0: f32,
    ) -> std::result::Result<(), JsValue> {
        self.exhibit
            .load_shader_graph_json(json, param0)
            .map_err(js)
    }

    /// Configure 3D transform gizmo mode (`0=Translate`, `1=Rotate`, `2=Scale`).
    pub fn set_gizmo_mode(&mut self, mode: u32) {
        let m = match mode {
            1 => tria_extras::GizmoMode::Rotate,
            2 => tria_extras::GizmoMode::Scale,
            _ => tria_extras::GizmoMode::Translate,
        };
        self.exhibit.set_gizmo_mode(m);
    }

    /// Configure 3D transform gizmo space (`0=World`, `1=Local`).
    pub fn set_gizmo_space(&mut self, space: u32) {
        let s = match space {
            1 => tria_extras::GizmoSpace::Local,
            _ => tria_extras::GizmoSpace::World,
        };
        self.exhibit.set_gizmo_space(s);
    }

    /// Toggle 3D transform gizmo overlay visibility for the selected node.
    pub fn set_gizmo_visible(&mut self, visible: bool) {
        self.exhibit.set_gizmo_visible(visible);
    }

    /// Read native Studio gizmo mode, requested/effective axes, visibility, and target.
    pub fn gizmo_state_json(&self) -> String {
        self.exhibit.gizmo_state_json()
    }

    /// Pointer down on NDC `(x, y)`: returns `true` if a gizmo handle captured the drag.
    pub fn gizmo_pointer_down(&mut self, x: f32, y: f32) -> std::result::Result<bool, JsValue> {
        let Some((_, cam)) = self.last.as_ref() else {
            return Ok(false);
        };
        self.exhibit.gizmo_pointer_down(*cam, x, y).map_err(js)
    }

    /// Pointer move on NDC `(x, y)`: returns `true` while actively dragging a gizmo handle.
    pub fn gizmo_pointer_move(&mut self, x: f32, y: f32) -> std::result::Result<bool, JsValue> {
        let Some((_, cam)) = self.last.as_ref() else {
            return Ok(false);
        };
        self.exhibit.gizmo_pointer_move(*cam, x, y).map_err(js)
    }

    /// Complete an active gizmo drag and commit one atomic undo command.
    pub fn gizmo_pointer_up(&mut self) -> bool {
        self.exhibit.gizmo_pointer_up()
    }

    /// Cancel an active static local GLB gizmo drag without changing edit history.
    pub fn gizmo_pointer_cancel(&mut self) -> bool {
        self.exhibit.gizmo_pointer_cancel()
    }

    /// Soft-delete the currently selected node (recoverable via `undo()`).
    pub fn delete_selected(&mut self) -> std::result::Result<bool, JsValue> {
        self.exhibit.delete_selected().map_err(js)
    }

    /// Undo the latest Stage edit.
    pub fn undo(&mut self) -> std::result::Result<bool, JsValue> {
        self.exhibit.undo().map_err(js)
    }

    /// Redo the latest undone Stage edit.
    pub fn redo(&mut self) -> std::result::Result<bool, JsValue> {
        self.exhibit.redo().map_err(js)
    }

    /// Whether undo is available for the active scene.
    pub fn can_undo(&self) -> bool {
        self.exhibit.can_undo()
    }

    /// Whether redo is available for the active scene.
    pub fn can_redo(&self) -> bool {
        self.exhibit.can_redo()
    }

    /// Read the active scene's committed history counts and next categories.
    pub fn edit_history_preview_json(&self) -> String {
        self.exhibit.edit_history_preview_json()
    }

    /// Switch deterministic particle preset (`0..6`) and seed in Scene 8.
    pub fn set_particle_preset(&mut self, preset: u32, seed: u32) {
        self.exhibit.set_particle_preset(preset, u64::from(seed));
    }

    /// Switch QEM LOD mode (`0=Auto`, `1=LOD0`, `2=LOD1`, `3=LOD2`) in Scene 9.
    pub fn set_lod_mode(&mut self, mode: u32) {
        self.exhibit.set_lod_mode(mode);
    }

    /// Toggle `tria-extras` debug LineList helpers in Scene 9.
    pub fn set_debug_helpers(&mut self, visible: bool) {
        self.exhibit.set_debug_helpers(visible);
    }

    /// JSON metadata for QEM LOD counts & visibility in Scene 9.
    pub fn lod_info_json(&self) -> String {
        self.exhibit.lod_info_json()
    }

    /// Render the latest frame on the real Rust CPU `SoftwareFramebuffer` and return RGBA8 bytes.
    pub fn cpu(&mut self, width: u32, height: u32) -> std::result::Result<Vec<u8>, JsValue> {
        let (f, _) = self.last.as_ref().ok_or_else(|| js("No frame"))?;
        if self
            .pixels
            .as_ref()
            .is_none_or(|s| s.width() != width || s.height() != height)
        {
            self.pixels = SoftwareFramebuffer::new(width, height);
        }
        let buf = self
            .pixels
            .as_mut()
            .ok_or_else(|| js("Invalid dimensions"))?;
        buf.render(f).map_err(js)?;
        self.resident_meshes = self.exhibit.stage().meshes.len();
        self.resident_textures = self.exhibit.stage().textures.len();
        Ok(buf.rgba8().to_vec())
    }

    /// Raycast pick a node in normalized device coordinates `[-1, 1]`.
    pub fn pick(&mut self, x: f32, y: f32) -> std::result::Result<String, JsValue> {
        let (f, c) = self.last.as_ref().ok_or_else(|| js("No frame"))?;
        self.exhibit.select(f, *c, x, y).map_err(js)
    }

    /// Select a node directly from the scene hierarchy tree by raw `NodeId` (`0` clears selection).
    pub fn select_node(&mut self, raw_id: f64) -> String {
        let id = if raw_id.is_finite() && raw_id > 0.0 {
            raw_id as u64
        } else {
            0
        };
        self.exhibit.select_node_raw(id)
    }

    /// Studio hierarchy selection accepts all exact non-negative safe integers,
    /// including zero. Invalid numeric identifiers do not change selection.
    pub fn select_hierarchy_node(&mut self, raw_id: f64) -> std::result::Result<String, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js("Hierarchy node ID must be a non-negative safe integer"));
        }
        Ok(self.exhibit.select_hierarchy_node_raw(raw_id as u64))
    }

    /// Studio-only authoritative selected static local translation, or null.
    pub fn selected_local_translation_json(&self) -> String {
        self.exhibit.selected_local_translation_json()
    }

    /// Apply one finite represented local translation to the exact selected
    /// static local GLB node. Invalid IDs, stale targets and no-ops do not edit.
    pub fn apply_selected_local_translation(
        &mut self,
        raw_id: f64,
        x: f64,
        y: f64,
        z: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Local translation node ID must be a non-negative safe integer",
            ));
        }
        if ![x, y, z].into_iter().all(f64::is_finite) {
            return Err(js("Local translation requires three finite numbers"));
        }
        let translation = Vec3::new(x as f32, y as f32, z as f32);
        if !translation.is_finite() {
            return Err(js("Local translation exceeds the finite f32 range"));
        }
        self.exhibit
            .apply_selected_local_translation(raw_id as u64, translation)
            .map_err(js)
    }

    /// Studio-only authoritative selected positive static local scale, or null.
    pub fn selected_local_scale_json(&self) -> String {
        self.exhibit.selected_local_scale_json()
    }

    /// Apply one positive parent-local scale to the exact selected static GLB
    /// node and represented prior scale. Reject malformed original numbers
    /// before narrowing, and non-positive or non-finite represented values.
    #[allow(clippy::too_many_arguments)]
    pub fn apply_selected_local_scale(
        &mut self,
        raw_id: f64,
        expected_x: f64,
        expected_y: f64,
        expected_z: f64,
        x: f64,
        y: f64,
        z: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Local scale node ID must be a non-negative safe integer",
            ));
        }
        let represented = |values: [f64; 3]| -> std::result::Result<Vec3, JsValue> {
            if !values
                .into_iter()
                .all(|value| value.is_finite() && value > 0.0)
            {
                return Err(js("Local scale requires three finite positive numbers"));
            }
            let [x, y, z] = values.map(|value| value as f32);
            if ![x, y, z]
                .into_iter()
                .all(|value| value.is_finite() && value > 0.0)
            {
                return Err(js(
                    "Local scale must remain finite and positive in the f32 range",
                ));
            }
            Ok(Vec3::new(x, y, z))
        };
        let expected = represented([expected_x, expected_y, expected_z])?;
        let scale = represented([x, y, z])?;
        self.exhibit
            .apply_selected_local_scale(raw_id as u64, expected, scale)
            .map_err(js)
    }

    /// Studio-only authoritative selected local quaternion in glTF XYZW
    /// order, or null outside the eligible static local GLB scope.
    pub fn selected_local_rotation_json(&self) -> String {
        self.exhibit.selected_local_rotation_json()
    }

    /// Compare the exact represented prior orientation and apply one authored
    /// local unit quaternion. Reject invalid original f64 inputs before f32
    /// narrowing. Equivalent antipodal orientations are not history edits.
    #[allow(clippy::too_many_arguments)]
    pub fn apply_selected_local_rotation(
        &mut self,
        raw_id: f64,
        expected_x: f64,
        expected_y: f64,
        expected_z: f64,
        expected_w: f64,
        x: f64,
        y: f64,
        z: f64,
        w: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Local rotation node ID must be a non-negative safe integer",
            ));
        }
        let represented = |values: [f64; 4]| -> std::result::Result<Quat, JsValue> {
            if !Exhibit::local_rotation_values_are_unit(values) {
                return Err(js(
                    "Local rotation requires four finite unit quaternion components (XYZW)",
                ));
            }
            let [x, y, z, w] = values.map(|value| value as f32);
            let rotation = Quat::new(w, x, y, z);
            if !Exhibit::local_rotation_is_unit(rotation) {
                return Err(js(
                    "Local rotation quaternion must remain unit in the f32 range",
                ));
            }
            Ok(rotation)
        };
        let expected = represented([expected_x, expected_y, expected_z, expected_w])?;
        let rotation = represented([x, y, z, w])?;
        self.exhibit
            .apply_selected_local_rotation(raw_id as u64, expected, rotation)
            .map_err(js)
    }

    /// Studio-only imported and current represented local TRS, or null.
    pub fn selected_imported_transform_json(&self) -> String {
        self.exhibit.selected_imported_transform_json()
    }

    /// Restore the exact selected node's imported local TRS. The caller
    /// supplies only an exact f64 compare token for the current transform.
    #[allow(clippy::too_many_arguments)]
    pub fn restore_selected_imported_transform(
        &mut self,
        raw_id: f64,
        tx: f64,
        ty: f64,
        tz: f64,
        qx: f64,
        qy: f64,
        qz: f64,
        qw: f64,
        sx: f64,
        sy: f64,
        sz: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Imported transform node ID must be a non-negative safe integer",
            ));
        }
        let largest = f64::from(f32::MAX);
        if ![tx, ty, tz]
            .into_iter()
            .all(|v| v.is_finite() && v.abs() <= largest)
            || !Exhibit::local_rotation_values_are_unit([qx, qy, qz, qw])
            || ![sx, sy, sz]
                .into_iter()
                .all(|v| v.is_finite() && v > 0.0 && v <= largest && (v as f32) > 0.0)
        {
            return Err(js(
                "Imported transform requires finite represented translation, unit quaternion and positive scale",
            ));
        }
        // Do not narrow the expected token: an f64 value which rounds to the
        // current f32 is still stale if it differs from its exact promotion.
        self.exhibit
            .restore_selected_imported_transform(
                raw_id as u64,
                [tx, ty, tz, qx, qy, qz, qw, sx, sy, sz],
            )
            .map_err(js)
    }

    /// Studio-only selected static local node name draft source, or null.
    pub fn selected_local_name_json(&self) -> String {
        self.exhibit.selected_local_name_json()
    }

    /// Apply one nonblank, bounded UTF-8 name to the exact selected native
    /// node. Invalid IDs, unsupported/stale targets and no-ops do not edit.
    pub fn apply_selected_local_name(
        &mut self,
        raw_id: f64,
        name: &str,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js("Name edit node ID must be a non-negative safe integer"));
        }
        self.exhibit
            .apply_selected_local_name(raw_id as u64, name)
            .map_err(js)
    }

    /// Studio-only authored local and inherited selected-node visibility,
    /// or null for an unsupported scene or absent/tombstoned selection.
    pub fn selected_local_visibility_json(&self) -> String {
        self.exhibit.selected_local_visibility_json()
    }

    /// Apply one undoable local visibility edit to the exact selected node.
    /// The prior local flag must still match; no descendant is rewritten.
    pub fn apply_selected_local_visibility(
        &mut self,
        raw_id: f64,
        expected: bool,
        visible: bool,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Local visibility node ID must be a non-negative safe integer",
            ));
        }
        self.exhibit
            .apply_selected_local_visibility(raw_id as u64, expected, visible)
            .map_err(js)
    }

    /// Studio-only selected authored Standard roughness draft source, or null.
    pub fn selected_authored_roughness_json(&self) -> String {
        self.exhibit.selected_authored_roughness_json()
    }

    /// Apply one bounded roughness to the exact selected material and expected
    /// represented prior value. Validate the original f64 interval before
    /// conversion so rounding cannot admit an out-of-range request.
    pub fn apply_selected_authored_roughness(
        &mut self,
        raw_id: f64,
        expected: f64,
        roughness: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Roughness edit node ID must be a non-negative safe integer",
            ));
        }
        if !(0.0..=1.0).contains(&expected) || !(0.0..=1.0).contains(&roughness) {
            return Err(js(
                "Authored roughness must be finite and between zero and one",
            ));
        }
        self.exhibit
            .apply_selected_authored_roughness(raw_id as u64, expected as f32, roughness as f32)
            .map_err(js)
    }

    /// Studio-only exact selected authored linear RGB draft source, or null.
    pub fn selected_authored_base_color_json(&self) -> String {
        self.exhibit.selected_authored_base_color_json()
    }

    /// Compare the original expected linear RGB and apply one material edit.
    /// Reject malformed original numbers before any f32 narrowing.
    #[allow(clippy::too_many_arguments)]
    pub fn apply_selected_authored_base_color(
        &mut self,
        raw_id: f64,
        expected_r: f64,
        expected_g: f64,
        expected_b: f64,
        r: f64,
        g: f64,
        b: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Base color edit node ID must be a non-negative safe integer",
            ));
        }
        let expected = [expected_r, expected_g, expected_b];
        let rgb = [r, g, b];
        if !expected
            .into_iter()
            .chain(rgb)
            .all(|v| (0.0..=1.0).contains(&v))
        {
            return Err(js(
                "Authored linear RGB must be finite and between zero and one",
            ));
        }
        self.exhibit
            .apply_selected_authored_base_color(raw_id as u64, expected, rgb)
            .map_err(js)
    }

    /// Studio-only exact selected authored metallic draft source, or null.
    pub fn selected_authored_metallic_json(&self) -> String {
        self.exhibit.selected_authored_metallic_json()
    }

    /// Compare the original expected metallic factor and apply one material edit.
    /// Reject malformed original numbers before any f32 narrowing.
    pub fn apply_selected_authored_metallic(
        &mut self,
        raw_id: f64,
        expected: f64,
        metallic: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Metallic edit node ID must be a non-negative safe integer",
            ));
        }
        if !(0.0..=1.0).contains(&expected) || !(0.0..=1.0).contains(&metallic) {
            return Err(js(
                "Authored metallic must be finite and between zero and one",
            ));
        }
        self.exhibit
            .apply_selected_authored_metallic(raw_id as u64, expected, metallic)
            .map_err(js)
    }

    /// Authoritative selected direct static mesh and camera-frame state.
    pub fn frame_selection_state_json(&self) -> String {
        self.exhibit.frame_selection_state_json()
    }

    /// Frame only the exact selected process-local mesh. Invalid or stale
    /// identifiers do not change the camera, scene, selection or history.
    pub fn frame_selected_local_mesh(&mut self, raw_id: f64) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Frame selection node ID must be a non-negative safe integer",
            ));
        }
        Ok(self.exhibit.frame_selected_local_mesh(raw_id as u64))
    }

    /// Authoritative selected meshless static group's camera-frame state.
    pub fn frame_group_selection_state_json(&self) -> String {
        self.exhibit.frame_group_selection_state_json()
    }

    /// Frame only the exact selected meshless static local group. Check the
    /// original browser number before conversion; invalid or stale IDs are inert.
    pub fn frame_selected_local_group(
        &mut self,
        raw_id: f64,
    ) -> std::result::Result<bool, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Frame group node ID must be a non-negative safe integer",
            ));
        }
        Ok(self.exhibit.frame_selected_local_group(raw_id as u64))
    }

    /// Restore the native camera focus/distance saved by the last frame action.
    pub fn restore_previous_view(&mut self) -> bool {
        self.exhibit.restore_previous_view()
    }

    /// Explicitly clear Studio selection without using a node ID as a sentinel.
    pub fn clear_selection(&mut self) {
        self.exhibit.clear_hierarchy_selection();
    }

    /// Currently selected node name.
    pub fn selected_name(&self) -> String {
        self.exhibit.selected_name()
    }

    /// Legacy selected raw NodeId as `f64` (`0` when none or when ID zero is selected).
    pub fn selected_id(&self) -> f64 {
        self.exhibit.selected_raw_id() as f64
    }

    /// Scene hierarchy tree as JSON array.
    pub fn scene_tree_json(&self) -> String {
        self.exhibit.scene_tree_json()
    }

    /// Read-only exact live hierarchy parent identities, in native preorder.
    pub fn scene_tree_parents_json(&self) -> String {
        self.exhibit.scene_tree_parents_json()
    }

    /// Animation clip list as JSON array.
    pub fn clips_json(&self) -> String {
        self.exhibit.clips_json()
    }

    /// Export canonical static Scene JSON via `tria::serialize::SceneDocument`.
    pub fn export_scene_json(&self) -> std::result::Result<String, JsValue> {
        self.exhibit.export_scene_json().map_err(js)
    }

    /// Studio-only export packet with canonical JSON and the native omission report.
    pub fn export_scene_json_packet(&self) -> std::result::Result<String, JsValue> {
        self.exhibit.export_scene_json_packet().map_err(js)
    }

    /// Studio-only eligibility for a supported visible local static GLB.
    pub fn can_export_static_glb(&self) -> bool {
        self.exhibit.can_export_static_glb()
    }

    /// Studio-only read-only preflight token for the existing whole GLB writer.
    pub fn static_glb_export_readiness(&self) -> String {
        match self.exhibit.static_glb_export_readiness() {
            StaticGlbExportReadiness::UnsupportedSource => "unsupported_source",
            StaticGlbExportReadiness::InvalidHierarchy => "invalid_hierarchy",
            StaticGlbExportReadiness::MissingBinding => "missing_binding",
            StaticGlbExportReadiness::UnsupportedDraw => "unsupported_draw",
            StaticGlbExportReadiness::NoVisibleMeshes => "no_visible_meshes",
            StaticGlbExportReadiness::Ready => "ready",
        }
        .to_owned()
    }

    /// Studio-only static GLB binary download; refuses unsupported scenes.
    pub fn export_static_glb(&self) -> std::result::Result<Vec<u8>, JsValue> {
        self.exhibit.export_static_glb().map_err(js)
    }

    /// Studio-only eligibility for the selected visible static local branch.
    pub fn selected_branch_export_state_json(&self) -> String {
        self.exhibit.selected_branch_export_state_json()
    }

    /// Studio-only selected branch GLB. Validate the original browser number
    /// before narrowing to a process-local identifier.
    pub fn export_selected_static_branch_glb(
        &self,
        raw_id: f64,
    ) -> std::result::Result<Vec<u8>, JsValue> {
        if !(0.0..=9_007_199_254_740_991.0).contains(&raw_id) || raw_id.fract() != 0.0 {
            return Err(js(
                "Selected branch node ID must be a non-negative safe integer",
            ));
        }
        self.exhibit
            .export_selected_static_branch_glb(raw_id as u64)
            .map_err(js)
    }

    /// Return structured JSON telemetry covering GPU/CPU counts and all subsystems.
    pub fn telemetry_json(&self) -> String {
        let t = self.exhibit.telemetry();
        format!(
            r#"{{"triangles":{},"draws":{},"instances":{},"residentMeshes":{},"residentTextures":{},"physicsBodies":{},"sleepingBodies":{},"splatCount":{},"particleCount":{},"lightCount":{},"visibleLods":{},"lodSwaps":{},"csmCascades":{}}}"#,
            self.triangles,
            self.draws,
            self.instances,
            self.resident_meshes,
            self.resident_textures,
            t.physics_bodies,
            t.sleeping_bodies,
            t.splat_count,
            t.particle_count,
            t.light_count,
            t.visible_lods,
            t.lod_swaps,
            t.csm_cascades
        )
    }

    /// Triangle count submitted in the latest frame.
    pub fn triangles(&self) -> usize {
        self.triangles
    }
    /// Color draw call count submitted in the latest frame.
    pub fn draws(&self) -> usize {
        self.draws
    }
    /// Instance count submitted in the latest frame.
    pub fn instances(&self) -> usize {
        self.instances
    }
}

/// Real WebGPU / WebGL2 canvas presenter powered by `tria-wgpu` 7-pass pipeline.
#[wasm_bindgen]
pub struct GpuCanvas {
    presenter: Presenter<'static>,
    size: (u32, u32),
}

#[wasm_bindgen]
impl GpuCanvas {
    /// Open a 4x MSAA Tier 0 WebGPU surface bound to `canvas`.
    pub async fn create(canvas: HtmlCanvasElement) -> std::result::Result<GpuCanvas, JsValue> {
        Self::create_webgpu(canvas).await
    }

    /// Open a Tier 0 WebGPU (`BROWSER_WEBGPU`) surface bound to `canvas`.
    pub async fn create_webgpu(
        canvas: HtmlCanvasElement,
    ) -> std::result::Result<GpuCanvas, JsValue> {
        let size = (canvas.width().max(1), canvas.height().max(1));
        let surface = wgpu::SurfaceTarget::Canvas(canvas);
        let presenter = Presenter::new_with_backends(
            surface,
            size.0,
            size.1,
            Options {
                sample_count: 4,
                shadow_size: 1024,
                ..Default::default()
            },
            wgpu::Backends::BROWSER_WEBGPU,
        )
        .await
        .map_err(js)?;
        Ok(Self { presenter, size })
    }

    /// Open a Tier 1 WebGL2 / GLES 3.00 (`GL`) surface bound to a pristine `canvas`.
    pub async fn create_webgl2(
        canvas: HtmlCanvasElement,
    ) -> std::result::Result<GpuCanvas, JsValue> {
        let size = (canvas.width().max(1), canvas.height().max(1));
        let surface = wgpu::SurfaceTarget::Canvas(canvas);
        let presenter = Presenter::new_with_backends(
            surface,
            size.0,
            size.1,
            Options {
                sample_count: 1,
                shadow_size: 1024,
                ..Default::default()
            },
            wgpu::Backends::GL,
        )
        .await
        .map_err(js)?;
        Ok(Self { presenter, size })
    }

    /// Human-readable active GPU backend label (`WebGPU · 4× MSAA`, `WebGL2 · GLES HDR`, etc.).
    pub fn backend_label(&self) -> String {
        self.presenter.renderer().backend_label()
    }

    /// Active renderer capability tier (`"webgpu"` or `"webgl2"`).
    pub fn tier(&self) -> String {
        match self.presenter.renderer().tier() {
            tria_wgpu::RenderTier::WebGpuFull => "webgpu".to_owned(),
            tria_wgpu::RenderTier::WebGl2Downlevel => "webgl2".to_owned(),
        }
    }

    /// Render and present the current `Studio` frame, recording real `Stats`.
    ///
    /// Returns false if the surface skipped the frame (e.g. a timeout). Callers
    /// must retain their dirty flag and retry, rather than publishing a completed frame.
    pub fn draw(
        &mut self,
        studio: &mut Studio,
        width: u32,
        height: u32,
    ) -> std::result::Result<bool, JsValue> {
        if self.size != (width, height) {
            self.presenter.resize(width, height).map_err(js)?;
            self.size = (width, height);
        }
        let (f, _) = studio.last.as_ref().ok_or_else(|| js("No frame"))?;
        if let Some(stats) = self.presenter.render(f).map_err(js)? {
            studio.draws = stats.color_draws as usize;
            studio.instances = stats.instances as usize;
            studio.triangles = stats.triangles as usize;
            studio.resident_meshes = stats.resident_meshes;
            studio.resident_textures = stats.resident_textures;
            Ok(true)
        } else {
            Ok(false)
        }
    }
}
