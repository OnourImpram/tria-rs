//! Minimal example of the Tria.rs rendering API.
use tria_render::{RenderGraph, RenderPass};

fn main() {
    let mut graph = RenderGraph::new();
    let depth = graph.add_resource("depth").expect("unique resource");
    let shadow = graph
        .add_pass(RenderPass::new("shadow").writes(depth))
        .expect("unique pass");
    let color = graph.add_resource("color").expect("unique resource");

    graph
        .add_pass(RenderPass::new("opaque").after(shadow).writes(color))
        .expect("unique pass");
    graph
        .add_pass(RenderPass::new("post").reads(color))
        .expect("unique pass");

    let plan = graph.compile().expect("valid render graph");
    for pass in plan.ordered_names() {
        println!("{pass}");
    }
}
