//! Numerical probe driven by scripts/differential.py. Each input is one
//! whitespace-delimited f32 case. Output is one JSON object per case.

use std::io::{self, BufRead, Write};

use tria_camera::{OrthographicCamera, PerspectiveCamera};
use tria_geometry::{Aabb, Ray};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, Scene, Transform};

struct Case<'a>(std::str::SplitWhitespace<'a>);

impl Case<'_> {
    fn scalar(&mut self) -> f32 {
        self.0
            .next()
            .expect("truncated fixture")
            .parse()
            .expect("finite float")
    }

    fn vector(&mut self) -> Vec3 {
        Vec3::new(self.scalar(), self.scalar(), self.scalar())
    }

    fn node(&mut self) -> Node {
        let position = self.vector();
        let rotation = Quat::from_axis_angle(self.vector(), self.scalar()).unwrap();
        let mut node = Node::new("fixture");
        *node.transform_mut() = Transform::new(position, rotation, self.vector());
        node
    }
}

fn run(line: &str, output: &mut impl Write) -> io::Result<()> {
    let mut input = Case(line.split_whitespace());
    let mut scene = Scene::new();
    let parent = scene.add_root(input.node()).unwrap();
    let child = scene.add_child(parent, input.node()).unwrap();
    let point = input.vector();
    let eye = input.vector();
    let target = input.vector();
    let [fov, aspect, near, far, x, y, left, right, bottom, top] =
        core::array::from_fn(|_| input.scalar());
    let perspective = PerspectiveCamera::new(eye, target, Vec3::Y, fov, aspect, near, far).unwrap();
    let ortho =
        OrthographicCamera::new(eye, target, Vec3::Y, left, right, bottom, top, near, far).unwrap();
    let probe = Ray::new(input.vector(), input.vector()).unwrap();
    let triangle = probe.intersect_triangle(input.vector(), input.vector(), input.vector());
    let bounds = Aabb::new(input.vector(), input.vector()).unwrap();
    let box_point = probe.intersect_aabb(bounds).map(|interval| {
        probe.at(if bounds.contains(probe.origin()) {
            interval.far
        } else {
            interval.near
        })
    });
    assert!(input.0.next().is_none(), "unexpected fixture data");

    // Rust's debug format for finite float slices is valid JSON. The driver
    // rejects non-finite data and checks the exact metric set and dimensions.
    let world = scene.world_matrix(child).unwrap();
    let p = perspective.ray_from_ndc(x, y).unwrap();
    let o = ortho.ray_from_ndc(x, y).unwrap();
    let mut first = true;
    write!(output, "{{")?;
    let mut emit = |key: &str, values: &[f32]| -> io::Result<()> {
        assert!(
            values.iter().all(|v| v.is_finite()),
            "non-finite output in {key}"
        );
        if !first {
            write!(output, ",")?;
        }
        first = false;
        write!(output, "\"{key}\":{values:?}")
    };
    emit("local", &scene.world_matrix(parent).unwrap().elements)?;
    emit("world", &world.elements)?;
    emit("inverse", &world.inverse().unwrap().elements)?;
    emit("point", &world.transform_point(point).unwrap().to_array())?;
    emit("normal", &world.transform_normal(point).unwrap().to_array())?;
    emit("view", &perspective.view_matrix().unwrap().elements)?;
    emit(
        "perspective",
        &perspective.projection_matrix().unwrap().elements,
    )?;
    emit(
        "view_projection",
        &perspective.view_projection_matrix().unwrap().elements,
    )?;
    emit("orthographic", &ortho.projection_matrix().unwrap().elements)?;
    emit("perspective_origin", &p.origin().to_array())?;
    emit("perspective_direction", &p.direction().to_array())?;
    emit("orthographic_origin", &o.origin().to_array())?;
    emit("orthographic_direction", &o.direction().to_array())?;
    emit(
        "ray_triangle",
        triangle
            .map(|h| h.position.to_array())
            .as_ref()
            .map_or(&[], |v| &v[..]),
    )?;
    emit(
        "ray_box",
        box_point
            .map(Vec3::to_array)
            .as_ref()
            .map_or(&[], |v| &v[..]),
    )?;
    writeln!(output, "}}")
}

fn main() -> io::Result<()> {
    let mut output = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        run(&line?, &mut output)?;
    }
    output.flush()
}
