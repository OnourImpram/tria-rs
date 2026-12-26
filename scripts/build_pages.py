#!/usr/bin/env python3
"""Assemble the tracked Tria landing page and freshly built standalone Studio.

No frontend dependencies, remote assets, or changes to the Studio builder.
The generated output is a new directory, not a source-controlled site tree.
"""
from html.parser import HTMLParser
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

from artifact_inputs import verify_binding
from package import ROOT, STUDIO, project, validate_studio
from verify_bundle import safe, validate_inventory
from pages_material_lab import PUBLIC_PATH, build_material_lab
from pages_tasks import (
    RECIPE_SOURCE_PREFIX, RECIPE_DOWNLOAD_PREFIX, RECIPE_IDS, check_section,
    RIBBON_FIXTURE_SOURCE, RIBBON_FIXTURE_DOWNLOAD, RIBBON_FIXTURE_BYTES,
    RIBBON_FIXTURE_SHA256, ANIMATION_EXPORT_SOURCE, ANIMATION_EXPORT_DOWNLOAD,
    ANIMATION_EXPORT_BYTES, ANIMATION_EXPORT_SHA256,
    MESH_SNAPSHOT_SOURCE, MESH_SNAPSHOT_DOWNLOAD, MESH_SNAPSHOT_BYTES, MESH_SNAPSHOT_SHA256,
    ATOMIC_GROUPING_SOURCE, ATOMIC_GROUPING_DOWNLOAD, ATOMIC_GROUPING_BYTES, ATOMIC_GROUPING_SHA256,
    UNIQUE_GEOMETRY_SOURCE, UNIQUE_GEOMETRY_DOWNLOAD, UNIQUE_GEOMETRY_BYTES, UNIQUE_GEOMETRY_SHA256,
    TEXTURE_INSPECTION_SOURCE, TEXTURE_INSPECTION_DOWNLOAD, TEXTURE_INSPECTION_BYTES, TEXTURE_INSPECTION_SHA256,
    SCENE_JSON_SOURCE, SCENE_JSON_DOWNLOAD, SCENE_JSON_BYTES, SCENE_JSON_SHA256,
    NORMAL_REPAIR_SOURCE, NORMAL_REPAIR_DOWNLOAD, NORMAL_REPAIR_BYTES, NORMAL_REPAIR_SHA256,
)

SITE_PREFIX = "apps/site/"
LANDING = {"index.html", "landing.css", "landing.js"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".svg"}
STUDIO_PAGE = "studio/index.html"
MATERIAL_VARIANT_SOURCE = "scripts/pages-tasks/materials/select-material-variant.mjs"
MATERIAL_VARIANT_DOWNLOAD = "recipes/select-material-variant.mjs"
MATERIAL_VARIANT_BYTES = 7235
MATERIAL_VARIANT_SHA256 = "e442b813dfb7baccce8ba626e85142298f72410decdf74510781c6ff3187f369"
MIGRATION_DOWNLOADS = {
    "migration/bridge.glb": ("docs/evidence/three-glb-bridge/bridge.glb", 1228,
        "61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579"),
    "migration/bridge-import.mjs": ("scripts/three-glb-bridge/bridge-import.mjs", 4989,
        "a9ca96415db4c9ab39c70efd697d716a4d39229374f506e07909a4d59e67d622"),
    "migration/LICENSE-MIT.txt": ("LICENSE-MIT", 1077,
        "ce0b3dcc5df905217e8b20e903ee0f817e824da5b3d532b145a68571ef4f9227"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def lexical(path):
    """Do not silently resolve a symlink in any source or output ancestor."""
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError("Symlinked Pages path: " + str(path))
    return path


def regular(path):
    path = lexical(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Missing or nonregular Pages file: " + str(path))
    return path


def check_image(name, data):
    """Reject accidentally staged non-images; decoding/provenance is external QA."""
    ext = Path(name).suffix.lower()
    if ext == ".png":
        valid = (len(data) >= 33 and data.startswith(b"\x89PNG\r\n\x1a\n")
                 and data[12:16] == b"IHDR")
    elif ext in {".jpg", ".jpeg"}:
        valid = len(data) > 4 and data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9")
    elif ext == ".webp":
        valid = len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    elif ext == ".avif":
        valid = len(data) >= 16 and data[4:8] == b"ftyp" and (
            b"avif" in data[8:64] or b"avis" in data[8:64]
        )
    elif ext == ".svg":
        # SVG is allowed for authored logos/icons, not arbitrary HTML files.
        import xml.etree.ElementTree as ET
        try:
            node = ET.fromstring(data)
            valid = node.tag in {"svg", "{http://www.w3.org/2000/svg}svg"}
        except ET.ParseError:
            valid = False
    else:
        valid = False
    if not valid:
        raise ValueError("Unsupported or invalid Pages image: " + name)


def collect_site(root, source_names):
    """Require exact tracked files, including all contents of assets/."""
    root = lexical(root)
    source = lexical(root / "apps/site")
    if not source.is_dir() or source.is_symlink():
        raise ValueError("Missing regular Pages source directory: apps/site")
    names = {n.removeprefix(SITE_PREFIX) for n in source_names
             if n.startswith(SITE_PREFIX)}
    validate_inventory(names)
    if not LANDING <= names:
        raise ValueError("Missing tracked landing files: " + ", ".join(sorted(LANDING - names)))
    assets = names - LANDING - {PUBLIC_PATH}
    if not assets or any(not n.startswith("assets/") or Path(n).suffix.lower() not in IMAGE_EXTENSIONS
                         for n in assets):
        raise ValueError("Pages source must include images and only the three landing files plus assets/ and the exact authored example")
    actual = set()
    for path in source.rglob("*"):
        path = lexical(path)
        if path.is_dir():
            continue
        regular(path)
        actual.add(path.relative_to(source).as_posix())
    if actual != names:
        raise ValueError("Pages source inventory differs from tracked files: " +
                         ", ".join(sorted(actual ^ names)))
    result = {}
    for name in sorted(names):
        data = regular(source / safe(name)).read_bytes()
        if not data:
            raise ValueError("Empty Pages source file: " + name)
        if name in LANDING:
            data.decode("utf8")
        elif name == PUBLIC_PATH:
            if data != build_material_lab():
                raise ValueError("Pages material lab differs from its exact generated GLB")
        else:
            check_image(name, data)
        result[name] = data
    return result


def collect_recipe_downloads(root, source_names, landing):
    """Publish only the six existing tracked, exact inline learning snippets."""
    root = lexical(root)
    expected = {RECIPE_SOURCE_PREFIX + slug + ".mjs" for slug in RECIPE_IDS}
    tracked = {name for name in source_names if name.startswith(RECIPE_SOURCE_PREFIX)}
    if tracked != expected:
        raise ValueError("Tracked recipe source inventory differs from the six canonical files")
    catalog = "scripts/pages-tasks/catalog.json"
    if catalog not in source_names:
        raise ValueError("Missing tracked recipe catalog")
    regular(root / catalog)
    directory = lexical(root / RECIPE_SOURCE_PREFIX.rstrip("/"))
    if not directory.is_dir():
        raise ValueError("Missing recipe source directory")
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {slug + ".mjs" for slug in RECIPE_IDS}:
        raise ValueError("Recipe source directory differs from the six canonical files")
    downloads = {
        RECIPE_DOWNLOAD_PREFIX + slug + ".mjs":
            regular(root / (RECIPE_SOURCE_PREFIX + slug + ".mjs")).read_bytes()
        for slug in RECIPE_IDS
    }
    # The deterministic landing generator reads these same files and requires
    # the exact authored snippet, command and download link under each card.
    check_section(landing.decode("utf8"), root=root)
    return downloads


def collect_ribbon_fixture(root, source_names):
    """Expose exactly one already-tracked, synthetic, self-contained GLB."""
    root = lexical(root)
    if RIBBON_FIXTURE_SOURCE not in source_names:
        raise ValueError("Missing tracked ribbon fixture")
    data = regular(root / RIBBON_FIXTURE_SOURCE).read_bytes()
    if len(data) != RIBBON_FIXTURE_BYTES or digest(data) != RIBBON_FIXTURE_SHA256:
        raise ValueError("Pages recipe differs from the exact ribbon fixture")
    return {RIBBON_FIXTURE_DOWNLOAD: data}


def collect_animation_export_download(root, source_names):
    """Only the single exact tracked advanced clip exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(ANIMATION_EXPORT_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {ANIMATION_EXPORT_SOURCE}:
        raise ValueError("Tracked animation export exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing animation export exercise directory")
    source = regular(root / ANIMATION_EXPORT_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Animation export exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != ANIMATION_EXPORT_BYTES or digest(raw) != ANIMATION_EXPORT_SHA256:
        raise ValueError("Pages animation export exercise differs from exact source")
    return {ANIMATION_EXPORT_DOWNLOAD: raw}


def collect_mesh_snapshot_download(root, source_names):
    """Only the single exact tracked geometry snapshot exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(MESH_SNAPSHOT_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {MESH_SNAPSHOT_SOURCE}:
        raise ValueError("Tracked mesh snapshot exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing mesh snapshot exercise directory")
    source = regular(root / MESH_SNAPSHOT_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Animation export exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != MESH_SNAPSHOT_BYTES or digest(raw) != MESH_SNAPSHOT_SHA256:
        raise ValueError("Pages mesh snapshot exercise differs from exact source")
    return {MESH_SNAPSHOT_DOWNLOAD: raw}


def collect_atomic_grouping_download(root, source_names):
    """Only the single exact tracked atomic grouping exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(ATOMIC_GROUPING_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {ATOMIC_GROUPING_SOURCE}:
        raise ValueError("Tracked atomic grouping exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing atomic grouping exercise directory")
    source = regular(root / ATOMIC_GROUPING_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Atomic grouping exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != ATOMIC_GROUPING_BYTES or digest(raw) != ATOMIC_GROUPING_SHA256:
        raise ValueError("Pages atomic grouping exercise differs from exact source")
    return {ATOMIC_GROUPING_DOWNLOAD: raw}


def collect_unique_geometry_download(root, source_names):
    """Only the single exact tracked unique geometry exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(UNIQUE_GEOMETRY_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {UNIQUE_GEOMETRY_SOURCE}:
        raise ValueError("Tracked unique geometry exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing unique geometry exercise directory")
    source = regular(root / UNIQUE_GEOMETRY_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Unique geometry exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != UNIQUE_GEOMETRY_BYTES or digest(raw) != UNIQUE_GEOMETRY_SHA256:
        raise ValueError("Pages unique geometry exercise differs from exact source")
    return {UNIQUE_GEOMETRY_DOWNLOAD: raw}


def collect_texture_inspection_download(root, source_names):
    """Only the single exact tracked texture inspection exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(TEXTURE_INSPECTION_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {TEXTURE_INSPECTION_SOURCE}:
        raise ValueError("Tracked texture inspection exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing texture inspection exercise directory")
    source = regular(root / TEXTURE_INSPECTION_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Texture inspection exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != TEXTURE_INSPECTION_BYTES or digest(raw) != TEXTURE_INSPECTION_SHA256:
        raise ValueError("Pages texture inspection exercise differs from exact source")
    return {TEXTURE_INSPECTION_DOWNLOAD: raw}


def collect_scene_json_download(root, source_names):
    """Only the single exact tracked scene JSON exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(SCENE_JSON_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {SCENE_JSON_SOURCE}:
        raise ValueError("Tracked scene JSON exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing scene JSON exercise directory")
    source = regular(root / SCENE_JSON_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Scene JSON exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != SCENE_JSON_BYTES or digest(raw) != SCENE_JSON_SHA256:
        raise ValueError("Pages scene JSON exercise differs from exact source")
    return {SCENE_JSON_DOWNLOAD: raw}


def collect_normal_repair_download(root, source_names):
    """Only the single exact tracked normal repair exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(NORMAL_REPAIR_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {NORMAL_REPAIR_SOURCE}:
        raise ValueError("Tracked normal repair exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing normal repair exercise directory")
    source = regular(root / NORMAL_REPAIR_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Normal repair exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != NORMAL_REPAIR_BYTES or digest(raw) != NORMAL_REPAIR_SHA256:
        raise ValueError("Pages normal repair exercise differs from exact source")
    return {NORMAL_REPAIR_DOWNLOAD: raw}


def collect_material_variant_download(root, source_names):
    """Only the single exact tracked authored material choice exercise, never a directory copy."""
    root = lexical(root)
    directory_name = str(Path(MATERIAL_VARIANT_SOURCE).parent).replace(os.sep, "/") + "/"
    tracked = {name for name in source_names if name.startswith(directory_name)}
    if tracked != {MATERIAL_VARIANT_SOURCE}:
        raise ValueError("Tracked material variant exercise inventory differs from the exact single source")
    directory = lexical(root / directory_name)
    if not directory.is_dir():
        raise ValueError("Missing material variant exercise directory")
    source = regular(root / MATERIAL_VARIANT_SOURCE)
    actual = {regular(p).name for p in directory.iterdir()}
    if actual != {source.name}:
        raise ValueError("Material variant exercise directory differs from the single source")
    raw = source.read_bytes()
    if len(raw) != MATERIAL_VARIANT_BYTES or digest(raw) != MATERIAL_VARIANT_SHA256:
        raise ValueError("Pages material variant exercise differs from exact source")
    return {MATERIAL_VARIANT_DOWNLOAD: raw}


def validate_material_variant_lesson(landing):
    """Require one exact native follow-on link within the existing material lab."""
    class Lesson(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.sections = []
            self.rows = []
            self.commands = 0
            self.lesson = 0

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "section":
                self.sections.append(a.get("id"))
                if a.get("id") == "material-variant-lesson":
                    self.lesson += 1
                    if self.sections[-2:] != ["local-material-lab", "material-variant-lesson"]:
                        raise ValueError("Landing differs from exact material variant lesson")
            if a.get("id") == "material-variant-download":
                self.rows.append((tag, tuple(self.sections[-2:]), a.get("href"), a.get("download")))
            if a.get("id") == "material-variant-command":
                if tag != "p" or self.sections[-2:] != ["local-material-lab", "material-variant-lesson"]:
                    raise ValueError("Landing differs from exact material variant lesson")
                self.commands += 1

        def handle_endtag(self, tag):
            if tag == "section":
                if not self.sections:
                    raise ValueError("Landing differs from exact material variant lesson")
                self.sections.pop()

    parser = Lesson()
    parser.feed(landing.decode("utf8"))
    parser.close()
    if (parser.sections or parser.lesson != 1 or parser.commands != 1 or parser.rows != [
        ("a", ("local-material-lab", "material-variant-lesson"), MATERIAL_VARIANT_DOWNLOAD,
         "select-material-variant.mjs"),
    ] or landing.count(b"<code>node select-material-variant.mjs</code>") != 1):
        raise ValueError("Landing differs from exact material variant lesson")
    return True


def collect_migration_downloads(root, source_names, landing):
    """Only the original historical fixture, exact verifier and project MIT."""
    root = lexical(root)
    result = {}
    for public, (source, size, sha) in MIGRATION_DOWNLOADS.items():
        if source not in source_names:
            raise ValueError("Missing tracked migration source: " + source)
        data = regular(root / source).read_bytes()
        if len(data) != size or digest(data) != sha:
            raise ValueError("Pages migration differs from exact migration source: " + source)
        result[public] = data

    class MigrationLinks(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.rows = []
            self.lesson = 0
            self.resource = 0

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "section" and a.get("id") == "threejs-bridge":
                self.lesson += 1
            if tag == "a" and a.get("href") == "#threejs-bridge":
                self.resource += 1
            if tag == "a" and a.get("id", "").startswith("migration-download-"):
                self.rows.append((a["id"], a.get("href"), a.get("download")))

    parser = MigrationLinks()
    parser.feed(landing.decode("utf8"))
    parser.close()
    if (parser.lesson != 1 or parser.resource != 1 or parser.rows != [
        ("migration-download-glb", "migration/bridge.glb", "bridge.glb"),
        ("migration-download-script", "migration/bridge-import.mjs", "bridge-import.mjs"),
        ("migration-download-license", "migration/LICENSE-MIT.txt", "LICENSE-MIT.txt"),
    ] or landing.count(b"<code>node bridge-import.mjs ./bridge.glb bridge-output</code>") != 1):
        raise ValueError("Landing differs from the exact migration lesson download contract")
    return result


def collect_pages_static(root, source_names):
    files = collect_site(root, source_names)
    downloads = collect_recipe_downloads(root, source_names, files["index.html"])
    fixture = collect_ribbon_fixture(root, source_names)
    migration = collect_migration_downloads(root, source_names, files["index.html"])
    animation_export = collect_animation_export_download(root, source_names)
    mesh_snapshot = collect_mesh_snapshot_download(root, source_names)
    material_variant = collect_material_variant_download(root, source_names)
    atomic_grouping = collect_atomic_grouping_download(root, source_names)
    unique_geometry = collect_unique_geometry_download(root, source_names)
    texture_inspection = collect_texture_inspection_download(root, source_names)
    scene_json = collect_scene_json_download(root, source_names)
    normal_repair = collect_normal_repair_download(root, source_names)
    validate_material_variant_lesson(files["index.html"])
    for added in (downloads, fixture, migration, animation_export, mesh_snapshot, material_variant, atomic_grouping, unique_geometry, texture_inspection, scene_json, normal_repair):
        if files.keys() & added.keys():
            raise ValueError("Generated recipe downloads overlap Pages source")
        files.update(added)
    return files


class LandingHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.references = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base":
            raise ValueError("Pages landing must use project-relative paths, not a base tag")
        if attrs.get("id"):
            if attrs["id"] in self.ids:
                raise ValueError("Duplicate landing id: " + attrs["id"])
            self.ids.add(attrs["id"])
        for attr in ("href", "src", "poster"):
            if attrs.get(attr):
                self.references.append((tag, attr, attrs[attr]))
        if attrs.get("srcset"):
            for item in attrs["srcset"].split(","):
                candidate = item.strip().split()
                if not candidate:
                    raise ValueError("Empty Pages srcset candidate")
                self.references.append((tag, "src", candidate[0]))


def local_target(value, *, external_link=False, inline_data=False):
    """Return the safe project-relative target, or None for allowed non-file URLs."""
    value = value.strip()
    if not value:
        raise ValueError("Empty Pages URL")
    parsed = urlsplit(value)
    scheme = parsed.scheme.lower()
    if scheme or parsed.netloc:
        if external_link and scheme in {"https", "mailto", "tel"}:
            return None, parsed.fragment
        if inline_data and scheme == "data" and value.lower().startswith("data:image/"):
            return None, parsed.fragment
        raise ValueError("Nonlocal Pages resource URL: " + value)
    path = unquote(parsed.path)
    if path.startswith("/"):
        raise ValueError("Root-relative Pages URL breaks repository subpath: " + value)
    if path.startswith("./"):
        path = path[2:]
    if not path:
        target = "index.html"
    elif path.endswith("/"):
        target = safe(path[:-1]) + "/index.html"
    elif path == "studio":
        target = STUDIO_PAGE  # GitHub Pages redirects the folder to studio/.
    else:
        target = safe(path)
    return target, unquote(parsed.fragment)


def validate_landing(files):
    """Catch missing local links/resources before running the expensive Studio build."""
    text = files["index.html"].decode("utf8")
    parser = LandingHTML()
    parser.feed(text)
    parser.close()
    expected = set(files) | {STUDIO_PAGE, ".nojekyll"}
    linked = set()
    for tag, attr, value in parser.references:
        target, fragment = local_target(value,
            external_link=tag in {"a", "area"} and attr == "href",
            inline_data=tag in {"img", "source"} and attr == "src")
        if target is None:
            continue
        if target not in expected:
            raise ValueError("Missing local Pages target: " + value)
        if target == "index.html" and fragment and fragment not in parser.ids:
            raise ValueError("Missing landing anchor: " + value)
        linked.add(target)
    if not {"landing.css", "landing.js", STUDIO_PAGE} <= linked:
        raise ValueError("Landing must link local CSS, JS and the standalone Studio")
    css = files["landing.css"].decode("utf8")
    # CSS references are relative to the landing stylesheet (at the site root).
    for match in re.finditer(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)]*))\s*\)", css, re.I):
        value = next(x for x in match.groups() if x is not None).strip()
        target, _ = local_target(value, inline_data=True)
        if target is not None and target not in expected:
            raise ValueError("Missing local Pages CSS resource: " + value)
    return expected


def check_destinations(output, report, source_paths):
    output, report = lexical(output), lexical(report)
    if output.exists() or output.is_symlink():
        raise ValueError("Pages output must be a new directory: " + str(output))
    if report.exists() or report.is_symlink():
        raise ValueError("Pages Studio report must be a new file: " + str(report))
    if report == output or report.is_relative_to(output) or output.is_relative_to(report):
        raise ValueError("Pages output and Studio report overlap")
    for path in source_paths:
        if (output == path or path.is_relative_to(output)
                or report == path or path.is_relative_to(report)):
            raise ValueError("Pages destination overlaps a source file: " + str(path))
    return output, report


def copy_static(files, destination):
    for name, data in files.items():
        path = destination / safe(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    with (destination / ".nojekyll").open("xb"):
        pass


def verify_output(files, output, expected):
    current = {}
    for path in output.rglob("*"):
        path = lexical(path)
        if path.is_dir():
            continue
        current[path.relative_to(output).as_posix()] = regular(path)
    if set(current) != expected:
        raise ValueError("Generated Pages inventory mismatch: " + ", ".join(sorted(set(current) ^ expected)))
    for name, data in files.items():
        if current[name].read_bytes() != data:
            raise ValueError("Generated Pages static bytes changed: " + name)
    if current[".nojekyll"].read_bytes() != b"":
        raise ValueError("Invalid Pages .nojekyll marker")


def build(output, report):
    root = ROOT.resolve()
    sources = dict(project())
    names = set(sources)
    output, report = check_destinations(output, report, set(sources.values()))
    files = collect_pages_static(root, names)
    expected = validate_landing(files)
    output.parent.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".tria-pages-", dir=output.parent) as scratch:
        scratch = Path(scratch)
        staged = scratch / "site"
        staged.mkdir()
        copy_static(files, staged)
        studio = staged / STUDIO_PAGE
        studio_report = scratch / "studio.build.json"
        # Existing official builder, unchanged bound inputs, actual fresh WASM.
        subprocess.run([sys.executable, str(root / "scripts/studio.py"),
                        "--output", str(studio), "--report", str(studio_report)],
                       cwd=root, check=True)
        embedded = validate_studio(regular(studio))
        binding_bytes = regular(studio_report).read_bytes()
        binding = json.loads(binding_bytes)
        after = dict(project())
        if set(after) != names or collect_pages_static(root, set(after)) != files:
            raise ValueError("Pages source inventory or static bytes changed during the build")
        verify_binding(root, set(after), "studio", binding, {STUDIO: studio})
        if binding.get("embedded_wasm_sha256") != embedded:
            raise ValueError("Studio embed differs from its fresh binding")
        verify_output(files, staged, expected)
        # The report stays outside the published site. Publish only after all checks.
        check_destinations(output, report, set(after.values()))
        with report.open("xb") as stream:
            stream.write(binding_bytes)
        staged.rename(output)
    receipt = {"files":len(expected), "static_files":len(files),
               "studio_bytes":(output / STUDIO_PAGE).stat().st_size,
               "studio_sha256":digest((output / STUDIO_PAGE).read_bytes()),
               "studio_embedded_wasm_sha256":embedded,
               "studio_binding_sha256":digest(binding_bytes)}
    print(json.dumps(receipt, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "pages")
    parser.add_argument("--report", type=Path, default=ROOT / "dist/studio-pages.build.json")
    args = parser.parse_args()
    build(args.output, args.report)


if __name__ == "__main__":
    main()
