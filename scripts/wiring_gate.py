#!/usr/bin/env python3
"""Anti-facade wiring gate for Tria.rs.

Verifies that every WGSL shader in crates/tria-wgpu/{shaders,src}, every
pub struct in crates/tria-wgpu/src/gpu_types_v*.rs, and every workspace crate
in crates/tria-* is genuinely wired into non-test production code (src/,
excluding #[cfg(test)] items/modules), and checks apps/studio for fake
Canvas2D renderers.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tomllib


def strip_rust_comments(src: str) -> str:
    """Remove // and nested /* ... */ comments while preserving string/char literals and newlines."""
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""

        # Line comment
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and src[i] != "\n":
                i += 1
            continue

        # Nested block comment
        if ch == "/" and nxt == "*":
            depth = 1
            i += 2
            while i < n and depth > 0:
                if src[i] == "/" and i + 1 < n and src[i + 1] == "*":
                    depth += 1
                    i += 2
                elif src[i] == "*" and i + 1 < n and src[i + 1] == "/":
                    depth -= 1
                    i += 2
                else:
                    if src[i] == "\n":
                        out.append("\n")
                    i += 1
            out.append(" ")
            continue

        # Raw string literal: r"...", r#"..."#, br#"..."#, cr#"..."#
        if ch in ("r", "b", "c"):
            start = i
            j = i
            if ch in ("b", "c") and j + 1 < n and src[j + 1] == "r":
                j += 1
            if src[j] == "r":
                k = j + 1
                while k < n and src[k] == "#":
                    k += 1
                if k < n and src[k] == '"':
                    hashes = k - (j + 1)
                    end_marker = '"' + ("#" * hashes)
                    end_idx = src.find(end_marker, k + 1)
                    if end_idx == -1:
                        out.append(src[start:])
                        break
                    end_idx += len(end_marker)
                    out.append(src[start:end_idx])
                    i = end_idx
                    continue

        # Normal string literal
        if ch == '"':
            start = i
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == '"':
                    i += 1
                    break
                i += 1
            out.append(src[start:i])
            continue

        # Char literal vs lifetime
        if ch == "'":
            if i + 2 < n and src[i + 1] == "\\":
                end_q = src.find("'", i + 2)
                if end_q != -1 and end_q - i <= 12 and "\n" not in src[i:end_q]:
                    out.append(src[i : end_q + 1])
                    i = end_q + 1
                    continue
            elif i + 2 < n and src[i + 2] == "'" and src[i + 1] != "\n":
                out.append(src[i : i + 3])
                i += 3
                continue

        out.append(ch)
        i += 1

    return "".join(out)


def _is_cfg_test_attr(attr_body: str) -> bool:
    """Return True if a #[cfg(...)] body enables test-only compilation (not `not(test)`)."""
    compact = re.sub(r"\s+", "", attr_body)
    if not compact.startswith("cfg(") or not compact.endswith(")"):
        return False
    inner = compact[4:-1]
    if inner == "test":
        return True
    # Remove any not(...) clauses so `not(test)` is never misclassified as test-only.
    without_not = re.sub(r"not\([^()]*\)", "", inner)
    return bool(re.search(r"\btest\b", without_not))


def _scan_to_delim(src: str, pos: int, open_ch: str, close_ch: str) -> int:
    """Advance past balanced open_ch..close_ch starting at pos (where src[pos] == open_ch)."""
    n = len(src)
    depth = 0
    i = pos
    while i < n:
        ch = src[i]
        if ch == '"':
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if ch == "'":
            if i + 2 < n and src[i + 1] == "\\":
                end_q = src.find("'", i + 2)
                if end_q != -1 and end_q - i <= 12 and "\n" not in src[i:end_q]:
                    i = end_q + 1
                    continue
            elif i + 2 < n and src[i + 2] == "'" and src[i + 1] != "\n":
                i += 3
                continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def strip_cfg_test(src: str) -> tuple[str, set[str]]:
    """Strip #[cfg(test)] items from comment-free Rust code.

    Returns (production_src, excluded_external_mod_names).
    """
    clean = strip_rust_comments(src)
    excluded_mods: set[str] = set()
    out: list[str] = []
    i = 0
    n = len(clean)

    while i < n:
        if clean[i] == "#" and i + 1 < n and clean[i + 1] == "[":
            attr_end = _scan_to_delim(clean, i + 1, "[", "]")
            attr_body = clean[i + 2 : attr_end - 1].strip()
            if _is_cfg_test_attr(attr_body):
                # Skip any stacked attributes immediately following #[cfg(test)]
                j = attr_end
                while j < n:
                    while j < n and clean[j].isspace():
                        j += 1
                    if j + 1 < n and clean[j] == "#" and clean[j + 1] == "[":
                        j = _scan_to_delim(clean, j + 1, "[", "]")
                    else:
                        break
                # Find the end of the annotated item: either ';' or balanced '{ ... }'
                item_start = j
                while j < n:
                    ch = clean[j]
                    if ch == '"':
                        j += 1
                        while j < n:
                            if clean[j] == "\\":
                                j += 2
                                continue
                            if clean[j] == '"':
                                j += 1
                                break
                            j += 1
                        continue
                    if ch == ";":
                        header = clean[item_start : j + 1]
                        m = re.search(r"\bmod\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", header)
                        if m:
                            excluded_mods.add(m.group(1))
                        j += 1
                        break
                    if ch == "{":
                        j = _scan_to_delim(clean, j, "{", "}")
                        break
                    j += 1
                # Preserve newlines for accurate diagnostics
                out.append("\n" * clean[i:j].count("\n"))
                i = j
                continue
        out.append(clean[i])
        i += 1

    return "".join(out), excluded_mods


def collect_production_rust(src_root: Path) -> dict[Path, str]:
    """Collect non-test production Rust files under a crate/app `src/` directory."""
    if not src_root.is_dir():
        return {}
    raw_files = sorted(src_root.rglob("*.rs"))
    stripped: dict[Path, str] = {}
    excluded_paths: set[Path] = set()

    for path in raw_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        prod, ex_mods = strip_cfg_test(text)
        stripped[path.resolve()] = prod
        for mod_name in ex_mods:
            parent = path.parent
            excluded_paths.add((parent / f"{mod_name}.rs").resolve())
            excluded_paths.add((parent / mod_name / "mod.rs").resolve())
            if path.stem not in ("lib", "main", "mod"):
                excluded_paths.add((parent / path.stem / f"{mod_name}.rs").resolve())
                excluded_paths.add((parent / path.stem / mod_name / "mod.rs").resolve())

    return {p: txt for p, txt in stripped.items() if p not in excluded_paths}


def check_wgpu_shaders(root: Path) -> list[dict[str, str]]:
    """Verify every .wgsl in crates/tria-wgpu/{shaders,src} is wired into production shaders."""
    findings: list[dict[str, str]] = []
    wgpu_dir = root / "crates" / "tria-wgpu"
    if not wgpu_dir.is_dir():
        return findings

    wgsl_files: list[Path] = []
    for sub in ("shaders", "src"):
        d = wgpu_dir / sub
        if d.is_dir():
            wgsl_files.extend(sorted(p.resolve() for p in d.rglob("*.wgsl")))

    if not wgsl_files:
        return findings

    prod_files = collect_production_rust(wgpu_dir / "src")

    # Map resolved wgsl path -> list of (rs_path, optional_const_name)
    include_re = re.compile(
        r"(?:(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+([A-Z0-9_]+)\s*:\s*[^=]+=\s*)?"
        r"(?:include_str!|wgpu::include_wgsl!|include_wgsl!)\s*\(\s*\"([^\"]+\.wgsl)\"\s*\)"
    )

    includes: dict[Path, list[tuple[Path, str | None]]] = {w: [] for w in wgsl_files}
    for rs_path, prod_txt in prod_files.items():
        for m in include_re.finditer(prod_txt):
            const_name = m.group(1)
            rel_str = m.group(2)
            resolved = (rs_path.parent / rel_str).resolve()
            if resolved in includes:
                includes[resolved].append((rs_path, const_name))

    for wgsl_path in wgsl_files:
        rel_wgsl = wgsl_path.relative_to(root).as_posix()
        sites = includes.get(wgsl_path, [])
        if not sites:
            findings.append(
                {
                    "category": "unwired_shader",
                    "target": rel_wgsl,
                    "detail": "WGSL shader is not included by any non-test Rust file in crates/tria-wgpu/src/",
                }
            )
            continue

        wired = False
        for rs_path, const_name in sites:
            if const_name is None:
                # Direct inline include_str!/include_wgsl! expression
                wired = True
                break
            # Verify the const/static holding the WGSL is actually consumed in non-test production code
            # (either passed into create_shader_module / pipeline code in the same file, or referenced in another non-test file).
            decl_pat = re.compile(
                rf"(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+{re.escape(const_name)}\b[^;]*;"
            )
            reexport_pat = re.compile(rf"^\s*pub\s+use\s+.*\b{re.escape(const_name)}\b.*;\s*$")
            ident_pat = re.compile(rf"\b{re.escape(const_name)}\b")
            for other_path, other_txt in prod_files.items():
                body = decl_pat.sub("", other_txt) if other_path == rs_path else other_txt
                used_lines = [
                    line
                    for line in body.splitlines()
                    if ident_pat.search(line) and not reexport_pat.match(line)
                ]
                if used_lines:
                    # If only used in gpu_types_v*.rs itself, require create_shader_module there;
                    # if used in any non-gpu_types_v*.rs production file, it is wired.
                    if not other_path.name.startswith("gpu_types_v") or "create_shader_module" in body:
                        wired = True
                        break
            if wired:
                break

        if not wired:
            const_names = [c for _, c in sites if c]
            findings.append(
                {
                    "category": "unwired_shader",
                    "target": rel_wgsl,
                    "detail": (
                        f"WGSL shader is bound to {const_names} in non-test code "
                        "but never consumed by any production pipeline/renderer module (only tests or dead constants)"
                    ),
                }
            )

    return findings


def check_gpu_uniform_structs(root: Path) -> list[dict[str, str]]:
    """Verify every pub struct in crates/tria-wgpu/src/gpu_types_v*.rs is used in production."""
    findings: list[dict[str, str]] = []
    wgpu_src = root / "crates" / "tria-wgpu" / "src"
    if not wgpu_src.is_dir():
        return findings

    prod_files = collect_production_rust(wgpu_src)
    type_files = sorted(p for p in prod_files if p.name.startswith("gpu_types_v"))
    if not type_files:
        return findings

    consumer_files = {p: txt for p, txt in prod_files.items() if not p.name.startswith("gpu_types_v")}
    struct_re = re.compile(r"\bpub\s+struct\s+([A-Za-z_][A-Za-z0-9_]*)\b")

    for tf in type_files:
        rel_tf = tf.relative_to(root).as_posix()
        for m in struct_re.finditer(prod_files[tf]):
            name = m.group(1)
            ident_re = re.compile(rf"\b{re.escape(name)}\b")
            reexport_re = re.compile(rf"^\s*pub\s+use\s+.*\b{re.escape(name)}\b.*;\s*$")
            used = False
            for other_txt in consumer_files.values():
                for line in other_txt.splitlines():
                    if ident_re.search(line) and not reexport_re.match(line):
                        used = True
                        break
                if used:
                    break
            if not used:
                findings.append(
                    {
                        "category": "unwired_uniform_struct",
                        "target": f"{rel_tf}::{name}",
                        "detail": (
                            f"pub struct {name} is never referenced in non-test production code "
                            "outside gpu_types_v*.rs"
                        ),
                    }
                )
    return findings


def _extract_prelude_symbols_for_alias(tria_lib_src: str, alias: str) -> set[str]:
    """Find symbols re-exported from `crate::<alias>::{...}` inside `pub mod prelude`."""
    symbols: set[str] = set()
    m = re.search(r"\bpub\s+mod\s+prelude\s*\{", tria_lib_src)
    if not m:
        return symbols
    end = _scan_to_delim(tria_lib_src, m.end() - 1, "{", "}")
    prelude_body = tria_lib_src[m.end() : end - 1]
    # Match `alias::{A, B, C}`
    for grp in re.finditer(rf"\b{re.escape(alias)}::\{{([^}}]+)\}}", prelude_body):
        for item in grp.group(1).split(","):
            tok = item.strip().split(" as ")[-1].strip()
            if tok and re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", tok):
                symbols.add(tok)
    # Match `alias::Symbol`
    for single in re.finditer(rf"\b{re.escape(alias)}::([A-Za-z_][A-Za-z0-9_]*)\b", prelude_body):
        symbols.add(single.group(1))
    return symbols


def _strip_js_comments(src: str) -> str:
    """Strip // and /* ... */ comments from JS/TS source without eating string literals."""
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = src[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    i += 1
                    out.append(src[i])
                    i += 1
                    continue
                i += 1
                if c == quote:
                    break
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                if src[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _has_genuine_js_import(src: str, pkg_name: str, crate_ident: str) -> bool:
    """Return True if comment-stripped JS/TS code imports or loads pkg_name/crate_ident."""
    clean = _strip_js_comments(src)
    name_pat = rf"(?:{re.escape(pkg_name)}|{re.escape(crate_ident)})"
    import_re = re.compile(
        rf"""(?:from\s+['"][^'"]*{name_pat}[^'"]*['"]"""
        rf"""|import\s*\(\s*['"][^'"]*{name_pat}[^'"]*['"]"""
        rf"""|require\s*\(\s*['"][^'"]*{name_pat}[^'"]*['"]"""
        rf"""|['"][^'"]*{name_pat}_bg\.wasm['"])"""
    )
    return bool(import_re.search(clean))


def check_workspace_crates(root: Path) -> list[dict[str, str]]:
    """Verify every crate in crates/tria-* is genuinely referenced in non-test production code."""
    findings: list[dict[str, str]] = []
    crates_dir = root / "crates"
    if not crates_dir.is_dir():
        return findings

    crate_dirs = sorted(
        p for p in crates_dir.iterdir() if p.is_dir() and p.name.startswith("tria-") and (p / "Cargo.toml").is_file()
    )
    if not crate_dirs:
        return findings

    # Collect all non-test production Rust code across crates/ and apps/
    all_prod: dict[Path, str] = {}
    for base in (root / "crates", root / "apps"):
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and (child / "src").is_dir():
                all_prod.update(collect_production_rust(child / "src"))

    tria_lib_path = (crates_dir / "tria" / "src" / "lib.rs").resolve()
    tria_lib_src = all_prod.get(tria_lib_path, "")

    # Also collect web/app/package JS/HTML/TS sources for WASM cdylib crates (like tria-wasm).
    # Generated wasm/pkg/dist directories and test files (*.test.*, *.spec.*, test_*) are excluded.
    web_texts: list[tuple[Path, str, bool]] = []
    for base_name in ("apps", "web", "packages"):
        base = root / base_name
        if not base.is_dir():
            continue
        is_pkg = base_name == "packages"
        for parent, dirs, files in os.walk(base):
            dirs[:] = [
                d
                for d in dirs
                if d not in ("target", "node_modules", "pkg", "wasm", "dist", ".git", "__tests__")
            ]
            for fname in files:
                lower = fname.lower()
                if (
                    lower.startswith("test_")
                    or ".test." in lower
                    or ".spec." in lower
                ):
                    continue
                p = Path(parent) / fname
                if p.suffix.lower() in (".html", ".js", ".mjs", ".ts", ".tsx"):
                    web_texts.append((p, p.read_text(encoding="utf-8", errors="replace"), is_pkg))

    for cdir in crate_dirs:
        manifest = tomllib.loads((cdir / "Cargo.toml").read_text(encoding="utf-8"))
        pkg_name = manifest.get("package", {}).get("name", cdir.name)
        crate_ident = pkg_name.replace("-", "_")
        alias = pkg_name.removeprefix("tria-").replace("-", "_")
        crate_types = manifest.get("lib", {}).get("crate-type", [])
        is_wasm_cdylib = "cdylib" in crate_types and (
            "wasm-bindgen" in manifest.get("dependencies", {})
            or any(
                "wasm-bindgen" in target_cfg.get("dependencies", {})
                for target_cfg in manifest.get("target", {}).values()
            )
        )

        cdir_resolved = cdir.resolve()
        prelude_syms = _extract_prelude_symbols_for_alias(tria_lib_src, alias)

        ident_re = re.compile(rf"\b{re.escape(crate_ident)}\b")
        bare_reexport_re = re.compile(
            rf"^\s*pub\s+use\s+{re.escape(crate_ident)}(?:\s+as\s+[A-Za-z_][A-Za-z0-9_]*)?\s*;\s*$"
        )
        alias_use_re = re.compile(rf"\b(?:crate|tria)::{re.escape(alias)}::")

        wired = False
        for rs_path, prod_txt in all_prod.items():
            if rs_path.is_relative_to(cdir_resolved):
                continue

            # 1. Direct crate ident usage outside bare `pub use tria_foo as foo;`
            for line in prod_txt.splitlines():
                if ident_re.search(line) and not bare_reexport_re.match(line):
                    wired = True
                    break
            if wired:
                break

            # 2. Umbrella module path usage: `crate::<alias>::...` or `tria::<alias>::...`
            #    (skipping `crates/tria/src/lib.rs` prelude re-export itself)
            if rs_path != tria_lib_path and alias_use_re.search(prod_txt):
                wired = True
                break

            # 3. Prelude symbol usage in another crate/app importing `tria::prelude::*`
            if rs_path != tria_lib_path and prelude_syms and "tria::prelude::*" in prod_txt:
                if any(re.search(rf"\b{re.escape(sym)}\b", prod_txt) for sym in prelude_syms):
                    wired = True
                    break

        # 4. For WASM cdylib entrypoints (e.g. tria-wasm): check #[wasm_bindgen] export + real JS/TS/HTML consumer
        if not wired and is_wasm_cdylib:
            own_prod = "\n".join(
                txt for p, txt in all_prod.items() if p.is_relative_to(cdir_resolved)
            )
            has_bindgen = "#[wasm_bindgen" in own_prod
            has_web_ref = any(
                _has_genuine_js_import(txt, pkg_name, crate_ident)
                if is_pkg
                else (pkg_name in _strip_js_comments(txt) or crate_ident in _strip_js_comments(txt))
                for _, txt, is_pkg in web_texts
            )
            if has_bindgen and has_web_ref:
                wired = True

        if not wired:
            findings.append(
                {
                    "category": "unwired_crate",
                    "target": f"crates/{cdir.name}",
                    "detail": (
                        f"Crate `{pkg_name}` is not genuinely referenced in non-test production code "
                        "of any other crate or app (bare `pub use` re-exports do not count)"
                    ),
                }
            )

    return findings


def check_studio_canvas2d(root: Path, allow_baseline: bool) -> list[dict[str, str]]:
    """Detect fake Canvas2D renderers in apps/studio."""
    if allow_baseline:
        return []
    findings: list[dict[str, str]] = []
    studio_dir = root / "apps" / "studio"
    if not studio_dir.is_dir():
        return findings

    ctx2d_re = re.compile(r"""getContext\s*\(\s*['"]2d['"]""")
    draw2d_re = re.compile(
        r"""\b(?:beginPath|moveTo|lineTo|arc|fillRect|strokeRect|fillText|strokeText|"""
        r"""createLinearGradient|createRadialGradient)\s*\(|\.(?:fill|stroke)\s*\("""
    )

    for parent, dirs, files in os.walk(studio_dir):
        dirs[:] = sorted(
            d for d in dirs if d not in ("target", "node_modules", "pkg", "dist", ".git")
        )
        for fname in sorted(files):
            p = Path(parent) / fname
            if p.suffix.lower() not in (".html", ".js", ".mjs", ".ts", ".tsx"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            if not ctx2d_re.search(txt):
                continue
            uses_2d_draw = bool(draw2d_re.search(txt))
            is_wasm_blit_only = ("putImageData" in txt and "wasm_bindgen" in txt and not uses_2d_draw)
            if not is_wasm_blit_only:
                rel = p.relative_to(root).as_posix()
                findings.append(
                    {
                        "category": "fake_canvas2d_renderer",
                        "target": rel,
                        "detail": (
                            "apps/studio file uses Canvas2D getContext(\"2d\") for rendering "
                            "instead of WebGPU (or pure WASM SoftwareFramebuffer putImageData blit)"
                        ),
                    }
                )
    return findings


def run_gate(root: Path, allow_baseline_studio: bool = False) -> list[dict[str, str]]:
    """Run all anti-facade wiring checks against `root`."""
    findings: list[dict[str, str]] = []
    findings.extend(check_wgpu_shaders(root))
    findings.extend(check_gpu_uniform_structs(root))
    findings.extend(check_workspace_crates(root))
    findings.extend(check_studio_canvas2d(root, allow_baseline_studio))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory (default: parent of scripts/)",
    )
    parser.add_argument(
        "--allow-baseline-studio",
        action="store_true",
        help="Skip apps/studio Canvas2D fake-renderer checks (opt-in for baseline diagnostics)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON findings to stdout",
    )
    opts = parser.parse_args()
    root = opts.root.resolve()
    findings = run_gate(root, allow_baseline_studio=opts.allow_baseline_studio)

    if opts.json:
        print(
            json.dumps(
                {
                    "root": str(root),
                    "passed": len(findings) == 0,
                    "finding_count": len(findings),
                    "findings": findings,
                },
                indent=2,
            )
        )
    else:
        if not findings:
            print(f"wiring_gate: PASS (0 unwired shaders/structs/crates/studio facades) [{root}]")
        else:
            print(f"wiring_gate: FAIL ({len(findings)} finding(s)) [{root}]")
            for item in findings:
                print(f"  [{item['category']}] {item['target']}: {item['detail']}")

    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
