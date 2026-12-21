//! Interactive native orrery. Drag or press arrows to orbit, wheel to zoom,
//! Space to pause, R to reset, Escape to close. TRIA_VIEWER_FRAMES bounds
//! presentation for tests and exits after that many successful frames.

use std::{error::Error, sync::Arc, time::Instant};
use tria_wgpu::{
    Options, Presenter,
    demo::{Orbit, Orrery},
};
use winit::{
    application::ApplicationHandler,
    dpi::{LogicalSize, PhysicalPosition},
    event::{ElementState, MouseButton, MouseScrollDelta, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode, PhysicalKey},
    window::{Window, WindowId},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

struct View {
    window: Arc<Window>,
    presenter: Presenter<'static>,
    scene: Orrery,
    camera: Orbit,
    dragging: bool,
    cursor: Option<PhysicalPosition<f64>>,
    paused: bool,
    seconds: f32,
    previous: Instant,
    presented: u64,
}

impl View {
    fn open(event_loop: &ActiveEventLoop) -> Result<Self> {
        let window = Arc::new(event_loop.create_window(Window::default_attributes()
            .with_title("Tria.rs   /   Orrery    ·    Drag to orbit    ·    Wheel to zoom    ·    Space to pause    ·    R to reset")
            .with_inner_size(LogicalSize::new(1000, 710)))?);
        let size = window.inner_size();
        let presenter = pollster::block_on(Presenter::new(
            window.clone(),
            size.width,
            size.height,
            Options {
                sample_count: 4,
                ..Default::default()
            },
        ))?;
        println!("Surface adapter {:?}", presenter.renderer().adapter_info());
        window.request_redraw();
        Ok(Self {
            window,
            presenter,
            scene: Orrery::new()?,
            camera: Orbit::default(),
            dragging: false,
            cursor: None,
            paused: false,
            seconds: 0.0,
            previous: Instant::now(),
            presented: 0,
        })
    }

    fn event(
        &mut self,
        event_loop: &ActiveEventLoop,
        event: WindowEvent,
        limit: Option<u64>,
    ) -> Result<()> {
        match event {
            WindowEvent::CloseRequested => event_loop.exit(),
            WindowEvent::Resized(size) => {
                self.presenter.resize(size.width, size.height)?;
                if size.width > 0 && size.height > 0 {
                    self.window.request_redraw();
                }
            }
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left,
                ..
            } => {
                self.dragging = state == ElementState::Pressed;
            }
            WindowEvent::Focused(false) | WindowEvent::CursorLeft { .. } => {
                self.dragging = false;
                self.cursor = None;
            }
            WindowEvent::CursorMoved { position, .. } => {
                if self.dragging
                    && let Some(last) = self.cursor
                {
                    self.camera.yaw -= (position.x - last.x) as f32 * 0.007;
                    self.camera.pitch =
                        (self.camera.pitch + (position.y - last.y) as f32 * 0.007).clamp(-1.4, 1.4);
                    self.window.request_redraw();
                }
                self.cursor = Some(position);
            }
            WindowEvent::MouseWheel { delta, .. } => {
                let steps = match delta {
                    MouseScrollDelta::LineDelta(_, y) => y,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32 / 80.0,
                };
                self.camera.distance =
                    (self.camera.distance * (-steps * 0.12).exp()).clamp(4.5, 22.0);
                self.window.request_redraw();
            }
            WindowEvent::KeyboardInput { event, .. } if event.state.is_pressed() => {
                match event.physical_key {
                    PhysicalKey::Code(KeyCode::Escape) => event_loop.exit(),
                    PhysicalKey::Code(KeyCode::KeyR) => {
                        self.camera = Orbit::default();
                        self.seconds = 0.0;
                        self.previous = Instant::now();
                    }
                    PhysicalKey::Code(KeyCode::Space) if !event.repeat => {
                        self.paused = !self.paused;
                        self.previous = Instant::now();
                    }
                    PhysicalKey::Code(KeyCode::ArrowLeft) => self.camera.yaw -= 0.08,
                    PhysicalKey::Code(KeyCode::ArrowRight) => self.camera.yaw += 0.08,
                    PhysicalKey::Code(KeyCode::ArrowUp) => {
                        self.camera.pitch = (self.camera.pitch + 0.08).min(1.4)
                    }
                    PhysicalKey::Code(KeyCode::ArrowDown) => {
                        self.camera.pitch = (self.camera.pitch - 0.08).max(-1.4)
                    }
                    _ => {}
                }
                self.window.request_redraw();
            }
            WindowEvent::RedrawRequested => {
                let size = self.window.inner_size();
                if size.width == 0 || size.height == 0 {
                    return Ok(());
                }
                let now = Instant::now();
                if !self.paused {
                    self.seconds += (now - self.previous).as_secs_f32();
                }
                self.previous = now;
                let aspect = size.width as f32 / size.height as f32;
                let frame = self.scene.frame(aspect, self.seconds, self.camera)?;
                self.window.pre_present_notify();
                if let Some(stats) = self.presenter.render(&frame)? {
                    self.presented += 1;
                    if limit.is_some_and(|max| self.presented >= max) {
                        println!("Presented {} frames, final frame {stats:?}", self.presented);
                        event_loop.exit();
                        return Ok(());
                    }
                }
                if !self.paused {
                    self.window.request_redraw();
                }
            }
            _ => {}
        }
        Ok(())
    }
}

#[derive(Default)]
struct App {
    view: Option<View>,
    limit: Option<u64>,
    error: Option<Box<dyn Error>>,
}

impl ApplicationHandler for App {
    fn resumed(&mut self, event_loop: &ActiveEventLoop) {
        if self.view.is_none() {
            match View::open(event_loop) {
                Ok(view) => self.view = Some(view),
                Err(error) => {
                    self.error = Some(error);
                    event_loop.exit();
                }
            }
        }
    }

    fn suspended(&mut self, _: &ActiveEventLoop) {
        self.view = None;
    }

    fn window_event(&mut self, event_loop: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        if let Some(view) = &mut self.view
            && view.window.id() == id
            && let Err(error) = view.event(event_loop, event, self.limit)
        {
            self.error = Some(error);
            event_loop.exit();
        }
    }
}

fn main() -> Result<()> {
    let limit = std::env::var("TRIA_VIEWER_FRAMES")
        .ok()
        .map(|v| v.parse::<u64>())
        .transpose()?;
    let mut app = App {
        limit,
        ..Default::default()
    };
    EventLoop::new()?.run_app(&mut app)?;
    app.error.map_or(Ok(()), Err)
}
