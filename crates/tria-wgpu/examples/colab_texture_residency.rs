//! Standalone physical-GPU measurement workload, not a shipping engine example.
//! Copy into the exact accepted checkout's crates/tria-wgpu/examples only.
use std::{error::Error, fs, io::{self, Write}, path::PathBuf, sync::Arc, thread, time::{Duration, Instant, SystemTime, UNIX_EPOCH}};
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{ColorSpace, Draw, Frame, Material, Texture, TextureFilter};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, RenderedImage, Renderer, wgpu};

fn event(phase: &str) -> Result<(), Box<dyn Error>> {
    println!("R69_VRAM_EVENT phase={phase} epoch_ms={}", SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis());
    io::stdout().flush()?;
    Ok(())
}
fn payload(side: u32, mip: bool) -> u64 {
    let mut w = u64::from(side);
    let mut bytes = 4 * w * w;
    if mip {
        while w > 1 { w /= 2; bytes += 4 * w * w; }
    }
    bytes
}
fn texture(side: u32, seed: u32, slot: u32, mip: bool) -> Result<Arc<Texture>, Box<dyn Error>> {
    // Original deterministic patterned material, not an externally sourced asset.
    // Nonconstant base, perturbed tangent-space normal, and packed ORM data.
    let length = usize::try_from(u64::from(side) * u64::from(side) * 4)?;
    let mut rgba = Vec::new(); rgba.try_reserve_exact(length)?;
    for y in 0..side { for x in 0..side {
        let a = ((x / 16) ^ (y / 16) ^ seed) & 63;
        let b = (x.wrapping_mul(13) ^ y.wrapping_mul(7) ^ seed.wrapping_mul(71)) & 31;
        let p = match slot {
            0 => [((seed * 97 + a + 16) % 208 + 24) as u8, ((seed * 53 + b * 2 + 40) % 208 + 24) as u8, ((seed * 37 + a + b) % 192 + 32) as u8, 255],
            1 => [96 + a as u8, 112 + b as u8, 250, 255],
            _ => [128 + a as u8, 80 + b as u8 * 3, 32 + ((a + b) * 2).min(220) as u8, 255],
        };
        rgba.extend_from_slice(&p);
    }}
    let mut tex = Texture::new(side,side,rgba)?.with_color_space(if slot == 0 { ColorSpace::Srgb } else { ColorSpace::Linear });
    if mip { tex.generate_mipmaps(); } else { tex = tex.with_filter(TextureFilter::Nearest); }
    let n: u64 = (0..tex.mip_levels()).map(|i| tex.mip_level_data(i).expect("complete decoded chain").2.len() as u64).sum();
    assert_eq!(n,payload(side,mip));
    Ok(Arc::new(tex))
}
fn render(gpu: &mut Renderer, f: &Frame, width: u32, height: u32, out: &std::path::Path, phase: &str, hold: Duration) -> Result<RenderedImage, Box<dyn Error>> {
    event(&format!("{phase}_start"))?;
    let time = Instant::now();
    let image = gpu.render_to_rgba(f,width,height)?;
    let elapsed = time.elapsed().as_secs_f64();
    gpu.check_errors()?;
    assert_eq!(image.rgba.len(),width as usize * height as usize * 4);
    let (logical,physical) = gpu.transient_aliasing_stats();
    println!("R69_VRAM_RENDER phase={phase} seconds={elapsed:.6} width={width} height={height} instances={} triangles={} color_draws={} mesh_uploads={} texture_uploads={} resident_meshes={} resident_textures={} logical_transients={logical} physical_slots={physical}", image.stats.instances,image.stats.triangles,image.stats.color_draws,image.stats.mesh_uploads,image.stats.texture_uploads,image.stats.resident_meshes,image.stats.resident_textures);
    fs::write(out.join(format!("{phase}.rgba")),&image.rgba)?;
    event(&format!("{phase}_hold"))?;
    thread::sleep(hold);
    event(&format!("{phase}_end"))?;
    Ok(image)
}
fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 8 { return Err("usage: colab_texture_residency SIDE PANELS mip|nearest WIDTH HEIGHT HOLD_MS OUTPUT_DIR".into()); }
    let side:u32=args[1].parse()?; let panels:u32=args[2].parse()?;
    let mip=match args[3].as_str(){"mip"=>true,"nearest"=>false,_=>return Err("bad mode".into())};
    let width:u32=args[4].parse()?; let height:u32=args[5].parse()?; let hold=Duration::from_millis(args[6].parse()?);
    let out=PathBuf::from(&args[7]);
    // Safe default upper bound for this benchmark, not a capacity or OOM test.
    if !matches!(side,256|1024|2048|4096|8192) || !(2..=64).contains(&panels) || !(640..=3840).contains(&width) || !(480..=2160).contains(&height) || !(1000..=10000).contains(&hold.as_millis()) { return Err("bounded benchmark arguments rejected".into()); }
    let nominal=payload(side,mip)*u64::from(panels)*3;
    if nominal>16*1024*1024*1024 { return Err("nominal texture payload over benchmark cap".into()); }
    fs::create_dir(&out)?;
    event("adapter_start")?;
    let mut gpu=pollster::block_on(Renderer::headless(Options::default()))?;
    let info=gpu.adapter_info();
    if info.vendor!=0x10de || info.device_type!=wgpu::DeviceType::DiscreteGpu || info.backend!=wgpu::Backend::Vulkan || !info.name.to_ascii_uppercase().contains("RTX PRO 6000") || gpu.tier()!=RenderTier::WebGpuFull { return Err(format!("physical NVIDIA RTX PRO 6000 Vulkan Tier0 required; observed {info:?}").into()); }
    let limits=gpu.device().limits();
    if side>limits.max_texture_dimension_2d {return Err("requested texture exceeds actual device extent".into());}
    println!("R69_VRAM_ADAPTER {info:?}");
    println!("R69_VRAM_PAYLOAD panels={panels} distinct_maps={} side={side} mip={mip} nominal_texture_payload_bytes={nominal} max_texture_2d={} max_buffer={} max_storage_binding={} sample_count={}",panels*3,limits.max_texture_dimension_2d,limits.max_buffer_size,limits.max_storage_buffer_binding_size,gpu.sample_count());
    event("adapter_hold")?; thread::sleep(hold);
    let cols=(panels as f64).sqrt().ceil() as u32; let rows=panels.div_ceil(cols);
    let aspect=width as f32 / height as f32;
    let half_w=(cols as f32 / 2.).max(rows as f32 / 2. * aspect);
    let half_h=half_w/aspect;
    let projection=Mat4::orthographic_rh_zo(-half_w,half_w,-half_h,half_h,0.1,20.).ok_or("invalid projection")?;
    let mut frame=Frame::new_with_camera(Mat4::IDENTITY,projection,Vec3::ZERO);
    frame.clear=[0.,0.,0.,1.];
    let empty=render(&mut gpu,&frame,width,height,&out,"empty_baseline",hold)?;
    assert_eq!(empty.stats.resident_meshes,0); assert_eq!(empty.stats.resident_textures,0);
    let mut scene=Scene::new();
    let mesh=Arc::new(MeshData::uv_sphere(0.41,48,24)?);
    event("build_materials_start")?;
    for i in 0..panels {
        let base=texture(side,i+1,0,mip)?; let normal=texture(side,i+1,1,mip)?; let orm=texture(side,i+1,2,mip)?;
        let mat=Arc::new(Material { texture:Some(base), normal_texture:Some(normal), metallic_roughness_texture:Some(orm.clone()), occlusion_texture:Some(orm), metallic:0.75,roughness:1., ..Default::default() });
        let node=scene.add_root(Node::new(format!("material-{i}")))?;
        let pos=Vec3::new((i%cols) as f32+0.5-cols as f32/2.,rows as f32/2.-(i/cols) as f32-0.5,-3.);
        frame.draws.push(Draw::new(node,mesh.clone(),mat,Mat4::from_translation(pos))?);
    }
    drop(mesh);
    event("build_materials_end")?;
    let cold=render(&mut gpu,&frame,width,height,&out,"cold",hold)?;
    assert_eq!(cold.stats.instances,panels); assert_eq!(cold.stats.mesh_uploads,1);
    assert_eq!(cold.stats.texture_uploads,panels*3); assert_eq!(cold.stats.resident_textures,(panels*3) as usize);
    // A visible actual render, not allocation only. All swatch center pixels
    // must differ from the corresponding empty-frame pixels.
    for i in 0..panels {
        let x=(i%cols) as f32+0.5-cols as f32/2.; let y=rows as f32/2.-(i/cols) as f32-0.5;
        let px=((x/half_w+1.)*0.5*width as f32).floor() as usize;
        let py=((1.-y/half_h)*0.5*height as f32).floor() as usize;
        let at=4*(py*width as usize+px);
        assert_ne!(cold.rgba[at..at+4],empty.rgba[at..at+4],"unrendered material {i}");
    }
    let warm=render(&mut gpu,&frame,width,height,&out,"warm",hold)?;
    assert_eq!(cold.rgba,warm.rgba); assert_eq!(warm.stats.mesh_uploads,0); assert_eq!(warm.stats.texture_uploads,0); assert_eq!(warm.stats.resident_textures,(panels*3) as usize);
    // Remove real source owners; keep only half the visible draws.
    frame.draws.truncate((panels/2) as usize);
    let half=render(&mut gpu,&frame,width,height,&out,"retire_half",hold)?;
    assert_eq!(half.stats.texture_uploads,0); assert_eq!(half.stats.resident_textures,(panels/2*3) as usize); assert_ne!(half.rgba,cold.rgba);
    frame.draws.clear();
    let retired=render(&mut gpu,&frame,width,height,&out,"retire_all",hold)?;
    assert_eq!(retired.stats.resident_meshes,0); assert_eq!(retired.stats.resident_textures,0); assert_eq!(retired.rgba,empty.rgba);
    gpu.clear_cache();
    let cleared=render(&mut gpu,&frame,width,height,&out,"clear_cache",hold)?;
    assert_eq!(cleared.stats.resident_meshes,0); assert_eq!(cleared.stats.resident_textures,0); assert_eq!(cleared.rgba,empty.rgba);
    drop(gpu); event("device_dropped_hold")?; thread::sleep(hold); event("done")?;
    println!("R69_VRAM_PASS all_rendered=true warm_exact=true releases_logical=true physical_vram_from_external_sampler=true");
    Ok(())
}
