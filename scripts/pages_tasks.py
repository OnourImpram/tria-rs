#!/usr/bin/env python3
"""Canonical static Web SDK task cards; no runtime requests or page dependencies."""
from pathlib import Path
import argparse
import html
import json

ROOT = Path(__file__).resolve().parent.parent
RECIPE_SOURCE_PREFIX = "scripts/pages-tasks/snippets/"
RECIPE_DOWNLOAD_PREFIX = "recipes/"
RIBBON_RECIPE_ID = "sample-a-model-clip"
RIBBON_FIXTURE_SOURCE = "crates/tria-assets/fixtures/ribbon.glb"
RIBBON_FIXTURE_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "ribbon.glb"
RIBBON_FIXTURE_BYTES = 2664
RIBBON_FIXTURE_SHA256 = "c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0"
ANIMATION_EXPORT_SOURCE = "scripts/pages-tasks/advanced/export-model-clip.mjs"
ANIMATION_EXPORT_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "export-model-clip.mjs"
ANIMATION_EXPORT_BYTES = 6463
ANIMATION_EXPORT_SHA256 = "e297c0aadf0f432dfda6f992e1959ef3c44bc3e3f5b2610acf5a1699acc0ad6b"
MESH_SNAPSHOT_SOURCE = "scripts/pages-tasks/geometry/inspect-and-edit-mesh.mjs"
MESH_SNAPSHOT_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "inspect-and-edit-mesh.mjs"
MESH_SNAPSHOT_BYTES = 7098
MESH_SNAPSHOT_SHA256 = "a9538c152e43d39fd9388bd4d4b1924325911848bc5b909e7b06d7e4eb5408b1"

ATOMIC_GROUPING_SOURCE = "scripts/pages-tasks/hierarchy/group-selection-atomically.mjs"
ATOMIC_GROUPING_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "group-selection-atomically.mjs"
ATOMIC_GROUPING_BYTES = 9316
ATOMIC_GROUPING_SHA256 = "9bda419c2db9b7a0414a3a340d1678f2c4184c2cc5c92a2f27ff3a4db5de5123"

UNIQUE_GEOMETRY_SOURCE = "scripts/pages-tasks/ownership/make-geometry-unique.mjs"
UNIQUE_GEOMETRY_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "make-geometry-unique.mjs"
UNIQUE_GEOMETRY_BYTES = 9521
UNIQUE_GEOMETRY_SHA256 = "4e7c9569e83452ace1f8aa23ce14266dcc6ec252612fa32687442f413f6632a6"

TEXTURE_INSPECTION_SOURCE = "scripts/pages-tasks/texture/inspect-and-edit-texture.mjs"
TEXTURE_INSPECTION_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "inspect-and-edit-texture.mjs"
TEXTURE_INSPECTION_BYTES = 8571
TEXTURE_INSPECTION_SHA256 = "472c9789593c899cf48da66e20dc6495b36e0fd3e2df9509dd7f7fd65125ac7e"

SCENE_JSON_SOURCE = "scripts/pages-tasks/scene-json/save-reopen-static-scene.mjs"
SCENE_JSON_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "save-reopen-static-scene.mjs"
SCENE_JSON_BYTES = 9757
SCENE_JSON_SHA256 = "e6e0780b730c03ac9e5e3e395691d373e802e05b365fcbbda8c53f4160fafa99"

NORMAL_REPAIR_SOURCE = "scripts/pages-tasks/normals/repair-mesh-normals.mjs"
NORMAL_REPAIR_DOWNLOAD = RECIPE_DOWNLOAD_PREFIX + "repair-mesh-normals.mjs"
NORMAL_REPAIR_BYTES = 8961
NORMAL_REPAIR_SHA256 = "772d664b5134acb2b2826a4842a8b91d29c4cbbd17a0082ec254892df125dfcc"

RECIPE_IDS = (
    "render-and-pick", "derive-mesh-edges", "parent-and-place",
    "batch-node-transforms", "share-and-release", "sample-a-model-clip",
)
REVISION = "4c5f6f0bab50547fada38fb4cb25a0ab9bf7e799"
SOURCE = f"https://github.com/OnourImpram/tria-rs/blob/{REVISION}/"
START = "<!-- SDK_TASK_FINDER_BEGIN -->"
END = "<!-- SDK_TASK_FINDER_END -->"


def render_section(root=ROOT):
    """Render exact author-controlled snippets, escaped as text, into the landing."""
    tasks = Path(root) / "scripts/pages-tasks"
    cards = json.loads((tasks / "catalog.json").read_text(encoding="utf8"))
    if tuple(card["id"] for card in cards) != RECIPE_IDS:
        raise ValueError("Expected exactly the six canonical SDK recipe IDs in order")
    e = html.escape
    rows = []
    for card in cards:
        slug = card["id"]
        code = (tasks / "snippets" / f"{slug}.mjs").read_bytes().decode("utf8")
        if "\r" in code or "\0" in code or not code.endswith("\n"):
            raise ValueError("Canonical recipe snippets require UTF-8 LF text and a final newline")
        has_fixture = slug == RIBBON_RECIPE_ID
        if card.get("fixture") != (RIBBON_FIXTURE_SOURCE if has_fixture else None):
            raise ValueError("Only the canonical ribbon fixture is admitted for the model clip recipe")
        command = f"node {slug}.mjs" + (" ./ribbon.glb" if has_fixture else "")
        instruction = (f"Download both <code>{slug}.mjs</code> and the original "
                       "<code>ribbon.glb</code> (2,664 bytes) into your local consumer project, then run:"
                       if has_fixture else
                       f"Download or save as <code>{slug}.mjs</code> in your local consumer project, then run:")
        fixture_download = (
            f'<a class="sdk-task-fixture-download" href="{RIBBON_FIXTURE_DOWNLOAD}" download="ribbon.glb" '
            'aria-label="Download required original ribbon GLB fixture">Download ribbon.glb</a>'
            if has_fixture else ""
        )
        follow_on = (f'''
        <section id="animation-export-lesson" aria-labelledby="animation-export-title">
          <h4 id="animation-export-title">Next: export the retained animation</h4>
          <p>Use the same original ribbon.glb and installed asset-capable module. The default GLB export is static; deliberately request <code>exportGlb({{camera:false, animations:true}})</code> to retain this imported clip.</p>
          <p>Download the verifier below into your local consumer and run it with a new output filename:</p>
          <p class="sdk-task-command" id="animation-export-command"><code>node export-model-clip.mjs ./ribbon.glb ./ribbon-animated.glb</code></p>
          <a id="animation-export-download" class="sdk-task-export-download" href="{ANIMATION_EXPORT_DOWNLOAD}" download="export-model-clip.mjs">Download export verifier .mjs</a>
          <p>The verifier reopens the generated GLB in a second CPU engine, checks the two animation channels and three matching poses (0, 0.5, 1 seconds), and does not overwrite existing files. This is a local fixture exercise, not a lossless converter or a Studio GLB export.</p>
        </section>''' if has_fixture else "")
        if slug == "render-and-pick":
            follow_on = f'''
        <details id="texture-inspection-lesson" class="texture-inspection-disclosure">
          <summary id="texture-inspection-title">Next: inspect and edit a stored texture</summary>
          <p><code>textures.readPixels</code> copies stored decoded top-row-first RGBA8 bytes and current sampler/color settings. An owned snapshot is not a live view or a filtered, mip or GPU readback.</p>
          <p>Download the asset-free Node CPU lesson. Four textured tiles use two materials sharing one texture; a fifth tile has an unrelated texture. Inspect the stored 2×2 image, edit a caller-owned copy, then explicitly call <code>textures.update</code> to change the shared texture.</p>
          <p class="sdk-task-command" id="texture-inspection-command"><code>node inspect-and-edit-texture.mjs</code></p>
          <a id="texture-inspection-download" class="sdk-task-export-download" href="{TEXTURE_INSPECTION_DOWNLOAD}" download="inspect-and-edit-texture.mjs">Download texture inspector .mjs</a>
          <p>The lesson checks a 16-byte read budget and 15-byte denial, unchanged pixels before update, both shared materials after update, the unchanged unrelated tile, UV picks and independent untextured full-frame CPU references. Retained snapshots survive resource release and engine disposal. No compressed decoding, color conversion, external assets, network or output files.</p>
        </details>'''
        if slug == "derive-mesh-edges":
            follow_on = f'''
        <section id="mesh-snapshot-lesson" aria-labelledby="mesh-snapshot-title">
          <h4 id="mesh-snapshot-title">Next: inspect, then edit a stored mesh</h4>
          <p><code>geometries.readMesh</code> returns owned local xyz positions, indices and topology, not world-space or currently posed skin/morph data, other attributes, or a live GPU/WASM view.</p>
          <p>Download the asset-free CPU lesson. It measures rectangle area 2 → 4, shows why an edited copy does not change the engine, then uses an explicit <code>geometries.update</code> to change the stored geometry and all nodes sharing it.</p>
          <p class="sdk-task-command" id="mesh-snapshot-command"><code>node inspect-and-edit-mesh.mjs</code></p>
          <a id="mesh-snapshot-download" class="sdk-task-export-download" href="{MESH_SNAPSHOT_DOWNLOAD}" download="inspect-and-edit-mesh.mjs">Download mesh inspector .mjs</a>
          <p>The lesson checks a 72-byte combined array budget, unchanged pixels before the update, an independent CPU reference after it, and a retained original snapshot. No assets or output files.</p>
          <details id="normal-repair-lesson" class="normal-repair-disclosure">
            <summary id="normal-repair-title">Next: repair lighting after editing a mesh</summary>
            <p>When positions change, authored base normals can stay stale. <code>geometries.recomputeSmoothNormals</code> rebuilds area-weighted normals on the same stored indexed geometry, affecting its existing users without welding vertices.</p>
            <p>Download the local Node CPU lesson. Two joined faces fold from a flat sheet; the stale and rebuilt lighting each match independently authored CPU references. Their common vertices receive unequal face-area weighting.</p>
            <p class="sdk-task-command" id="normal-repair-command"><code>node repair-mesh-normals.mjs</code></p>
            <a id="normal-repair-download" class="sdk-task-export-download" href="{NORMAL_REPAIR_DOWNLOAD}" download="repair-mesh-normals.mjs">Download normal repair .mjs</a>
            <p>Positions, indices, UVs and colors stay intact; the owned snapshot and geometry identity survive. The lesson checks the GLB unit-normal representation and a rejected line mesh. This is not a posed or tangent-space normal calculation, and tangent/dependent normal streams require separate handling. No external assets, network or output files.</p>
            <p><a href="https://github.com/OnourImpram/tria-rs/blob/3eba41b06b3085bb5ca7ee531adf694d3da95d39/docs/RECOMPUTED_SMOOTH_NORMALS.md">Pinned stored-base normal API contract</a></p>
          </details>
        </section>'''
        if slug == "parent-and-place":
            follow_on = f'''
        <section id="atomic-grouping-lesson" aria-labelledby="atomic-grouping-title">
          <h4 id="atomic-grouping-title">Next: group a selection without partial edits</h4>
          <p><code>scene.reparentManyPreservingWorld</code> moves an ordered selection in one transaction, preserving representable world poses. Reparenting to a different ancestor can change inherited visibility.</p>
          <p>Download the asset-free Node CPU lesson. It moves two colored tiles under a shared parent, verifies stable identities and child order against an independent full-frame reference, and promotes them back to roots.</p>
          <p class="sdk-task-command" id="atomic-grouping-command"><code>node group-selection-atomically.mjs</code></p>
          <a id="atomic-grouping-download" class="sdk-task-export-download" href="{ATOMIC_GROUPING_DOWNLOAD}" download="group-selection-atomically.mjs">Download atomic grouping .mjs</a>
          <p>A deliberate nonuniform destination makes one selected transform unrepresentable as TRS: a sequential scalar loop partially edits the hierarchy, while the atomic batch rejects every move. Duplicate or overlapping selections also fail without edits. This is not an undo stack or a Studio selection tool. No assets or output files.</p>
        </section>'''
        if slug == "batch-node-transforms":
            follow_on = f'''
        <details id="scene-json-lesson" class="scene-json-disclosure">
          <summary id="scene-json-title">Next: save and reopen a structural scene</summary>
          <p><code>exportSceneJson</code> records a structural scene document, not a lossless GLB export or a running-session save. <code>importSceneJson</code> replaces the scene; resolve names and obtain new resource handles after a successful import.</p>
          <p>Download the asset-free Node CPU lesson. Move two colored tiles through a named parent, export before the next draw, reopen in a second engine and compare full frames with independently authored world-space references.</p>
          <p class="sdk-task-command" id="scene-json-command"><code>node save-reopen-static-scene.mjs</code></p>
          <a id="scene-json-download" class="sdk-task-export-download" href="{SCENE_JSON_DOWNLOAD}" download="save-reopen-static-scene.mjs">Download scene JSON lesson .mjs</a>
          <p>Invalid JSON preserves the previous scene and resources; a successful replacement retires old handles. A separate red textured tile restores white because image texture bindings are not preserved. Keep original assets for textured or animated scenes. No external assets, network or output files.</p>
        </details>'''
        if slug == "share-and-release":
            follow_on = f'''
        <details id="unique-geometry-lesson" class="unique-geometry-disclosure">
          <summary id="unique-geometry-title">Next: make one mesh unique before editing</summary>
          <p>Editing a shared geometry changes all its users. <code>geometries.clone</code> creates an independent static geometry, preserving its stored mesh attributes. A <code>readMesh</code> snapshot only includes positions, indices and topology; rebuilding from that alone can lose attributes.</p>
          <p>Download this asset-free Node CPU lesson. Two original textured tiles share one mesh. Clone it, use <code>scene.setMesh</code> on just the right node, then widen only the clone. Color, UVs, picks, source bounds and independent full-frame CPU references verify what changes and what stays.</p>
          <p class="sdk-task-command" id="unique-geometry-command"><code>node make-geometry-unique.mjs</code></p>
          <a id="unique-geometry-download" class="sdk-task-export-download" href="{UNIQUE_GEOMETRY_DOWNLOAD}" download="make-geometry-unique.mjs">Download unique geometry .mjs</a>
          <p>Release each geometry only after its last user. Materials stay shared; this does not clone nodes, materials, skin or morph bindings, or currently posed geometry. No models, network, output files or GPU required.</p>
        </details>'''
        tags = "".join(f"<li><code>{e(method)}</code></li>" for method in card["methods"])
        fixture = (
            f'<a href="{SOURCE}{RIBBON_FIXTURE_SOURCE}">Repository fixture <span aria-hidden="true">→</span></a>'
            if has_fixture else ""
        )
        rows.append(f'''      <article class="sdk-task" data-sdk-task="{slug}" data-sdk-topic="{card['topic']}" data-sdk-terms="{e(card['aliases'], quote=True)}" id="sdk-task-{slug}">
        <p class="eyebrow">{e(card['label'])} · Node CPU</p>
        <h3>{e(card['title'])}</h3><p>{e(card['description'])}</p>
        <ul class="sdk-task-methods" aria-label="Public methods">{tags}</ul>
        <details class="sdk-task-disclosure"><summary>Open runnable snippet</summary>
          <p>{instruction}</p>
          <p class="sdk-task-command"><code>{e(command)}</code></p>
          <pre tabindex="0" aria-label="{e(card['title'], quote=True)} code"><code>{e(code)}</code></pre>
          <div class="sdk-task-actions"><button hidden type="button" class="sdk-task-copy" aria-label="Copy {e(card['title'], quote=True)} snippet">Copy snippet</button><a class="sdk-task-download" href="{RECIPE_DOWNLOAD_PREFIX}{slug}.mjs" download="{slug}.mjs" aria-label="Download {e(card['title'], quote=True)} as {slug}.mjs">Download .mjs</a>{fixture_download}<span class="sdk-task-copy-status" role="status"></span></div>
        </details>
        <p class="sdk-task-expected"><strong>Expected:</strong> {e(card['expected'])}</p>
        <div class="sdk-task-links"><a href="{SOURCE}{card['source']}">Pinned example/test source <span aria-hidden="true">→</span></a>{fixture}</div>{follow_on}
      </article>''')
    header = '''  <section class="section sdk-task-finder" id="sdk-task-finder" aria-labelledby="sdk-task-finder-title">
    <div class="section-heading"><p class="eyebrow">Web SDK task finder</p><h2 id="sdk-task-finder-title">Find the next API task.</h2><p>Six small, runnable Node recipes for actual public Tria methods. Search by intention or method, read the source, download or copy a complete snippet, and verify its expected output.</p></div>
    <p class="sdk-task-intro">These are CPU recipes, not a complete API reference or a GPU benchmark. Five require no asset; one uses the repository's original ribbon fixture and asset-enabled module. The page does not run entered code or load models.</p>
    <details class="sdk-task-setup"><summary>Prepare a local consumer</summary>
      <p>Use Node 22.18 or later, a fresh project directory, and an available Tria package tarball. This is local package use, not a public npm registry availability claim.</p>
      <pre tabindex="0" aria-label="Local tarball installation command"><code>npm install /path/to/tria-rs-web-1.0.0.tgz</code></pre>
      <p>Both module variants are included in the tarball. Use the entry point specified by each complete snippet.</p>
    </details>
    <div class="sdk-task-tools" id="sdk-task-tools" hidden>
      <form role="search" aria-label="Find a Web SDK task" id="sdk-task-search-form"><label for="sdk-task-search">Search tasks or methods</label><input type="search" id="sdk-task-search" maxlength="120" autocomplete="off" placeholder="Try pickPixel, hierarchy or ownership" aria-controls="sdk-task-grid" aria-describedby="sdk-task-status"></form>
      <div class="sdk-task-topics" role="group" aria-label="Filter tasks by topic">
        <button type="button" aria-pressed="true" data-sdk-topic="all" aria-controls="sdk-task-grid">All tasks</button>
        <button type="button" aria-pressed="false" data-sdk-topic="render" aria-controls="sdk-task-grid">Render &amp; geometry</button>
        <button type="button" aria-pressed="false" data-sdk-topic="scene" aria-controls="sdk-task-grid">Scene &amp; resources</button>
        <button type="button" aria-pressed="false" data-sdk-topic="assets" aria-controls="sdk-task-grid">Assets &amp; animation</button>
      </div>
      <div class="sdk-task-tools-foot"><p id="sdk-task-status" role="status">6 of 6 tasks</p><button type="button" id="sdk-task-reset" aria-controls="sdk-task-grid">Reset filters</button></div>
    </div><p class="sdk-task-empty" id="sdk-task-empty" hidden>No matching task. Try another method or clear the filters.</p>
    <div class="sdk-task-grid" id="sdk-task-grid">
'''
    footer = '''
    </div>
    <p class="section-note">These source hyperlinks are pinned to the R44 source revision. <a href="https://github.com/OnourImpram/tria-rs/blob/main/docs/WEB_SDK_TASK_RECIPES.md">Full recipe and verification guide →</a>.</p>
  </section>'''
    return START + "\n" + header + "\n".join(rows) + footer + "\n" + END


def check_section(text=None, root=ROOT):
    if text is None:
        text = (Path(root) / "apps/site/index.html").read_text(encoding="utf8")
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError("Expected exactly one SDK task finder block")
    actual = text[text.index(START):text.index(END) + len(END)]
    if actual != render_section(root):
        raise ValueError("Landing SDK task finder differs from exact canonical snippets")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        check_section()
        print("Exact six SDK task cards and snippets match the landing")
    else:
        print(render_section())
