# Open a local textured glTF in Studio

Use Studio's **Scenes** panel, then **Open textured glTF**, to select exactly
three local files at once: a JSON `.gltf`, its named geometry `.bin`, and its
named `.png` texture. Selection order is immaterial. For a first preview,
choose **CPU · Rust/WASM** in the render-backend menu.

For example, if an exporter writes `model.gltf`, `geometry.bin` and
`albedo.png`, the JSON buffer URI must name `geometry.bin` and the image URI
must name `albedo.png` exactly. If the external image declaration includes a
MIME type, it must be `image/png`. Select the actual files, not renamed JPEG
bytes. The importer checks both the declared resource roles and the PNG
content; even an unused declared PNG must decode successfully.

The narrow local route admits one declared external buffer and one declared
external PNG image. Literal, case-sensitive, plain ASCII basenames are required.
Paths, directories, URLs, percent-encoded paths, repeated external declarations,
alternate texture-image sources and extra companions are not supported.
JPEG, WebP, AVIF and other external image types are not part of this route.
The three selected files have a combined 64 MiB input cap; normal importer,
image-decode and viewer limits still apply. That cap is not a bound on total
resident memory. No external resource request is made.

**Open Asset** and the existing drop handler retain their previous behavior,
including a standalone asset or the existing JSON glTF plus one literal named
binary companion. Use the separate textured control for the three-file route.

On rejection the current scene is retained. The local import problem stays
visible after the transient notice and **Choose files again** reopens the
appropriate chooser. An edit superseding an in-progress textured import is
not replaced by its stale result. A successful load replaces the current scene
through the normal Studio import path.

This is a renderable local import, not a lossless editor project or a new
export format. SceneDocument JSON retains its existing omission reporting;
the textured JSON glTF route does not enable Studio's static GLB export, whose
source eligibility is unchanged.

## Scoped verification

[The old product observation](https://github.com/OnourImpram/tria-rs/actions/runs/52723094718/job/163173539151)
confirmed the missing trio route and retained scene on denial.
[The corrected source observation](https://github.com/OnourImpram/tria-rs/actions/runs/52731904390/job/163203269115)
passed three native reference/desired tests, including 21 negative input
cases, and independent desktop/mobile browser checks against literal textured
embedded and pair fixtures. The browser observations compare CPU pixel bytes,
SceneDocument output and retained state, including stale-edit and legacy
recovery controls. Studio's native/WASM strict Clippy and format checks passed.
These are scoped native and CPU/browser results, not physical GPU performance,
complete glTF compatibility or deployed-release acceptance.
