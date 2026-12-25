"""Validate the exact staged npm tarball inventory and bytes, without npm/network."""
import hashlib
from pathlib import PurePosixPath
import tarfile

PUBLIC_FILES = {
    "package.json", "README.md", "LICENSE-MIT", "LICENSE-APACHE", "THIRD_PARTY.txt",
    "bench_runner.mjs", "check-wasm-binding.mjs",
}
PUBLIC_DIRS = {"src", "wasm", "examples"}
FILES_ALLOWLIST = (PUBLIC_FILES - {"package.json"}) | PUBLIC_DIRS | {"dist"}


def safe_relative(name):
    p = PurePosixPath(name)
    if name in ("", ".") or "\\" in name or p.is_absolute() or p.as_posix() != name or any(
        part in (".", "..") or part.startswith(".") for part in p.parts
    ):
        raise ValueError("Unsafe npm package path: " + name)
    return p


def expected_members(package_names, manifest):
    """Derive pack list from tracked source paths and the explicit public boundary.

    Dist contains exactly one JS file, JS source map and declaration for each
    non-declaration TypeScript source; no stale outputs from a previous build.
    Additional public roots, file types or emit rules require an intentional
    inventory update, not silent expansion of the package.
    """
    allowlist = manifest.get("files")
    if not isinstance(allowlist, list) or set(allowlist) != FILES_ALLOWLIST or len(allowlist) != len(FILES_ALLOWLIST):
        raise ValueError("Unexpected npm files allowlist")
    names = set(package_names)
    if not PUBLIC_FILES <= names:
        raise ValueError("Missing npm package source files: " + ", ".join(sorted(PUBLIC_FILES - names)))
    result = set(PUBLIC_FILES)
    for name in sorted(names):
        root = name.split("/", 1)[0]
        if root not in PUBLIC_DIRS:
            continue
        p = safe_relative(name)
        if len(p.parts) < 2 or any(part in {"node_modules", "test", "tests"} for part in p.parts):
            raise ValueError("Unexpected npm public file: " + name)
        if root == "src":
            if p.suffix != ".ts":
                raise ValueError("Unexpected npm TypeScript source: " + name)
            if not name.endswith(".d.ts"):
                stem = "dist/" + name.removeprefix("src/").removesuffix(".ts")
                result.update(stem + suffix for suffix in (".js", ".js.map", ".d.ts"))
        if root == "examples" and p.suffix not in {".mjs", ".html"}:
            raise ValueError("Unexpected npm example file: " + name)
        result.add(name)
    if not all(any(n.startswith(directory + "/") for n in result) for directory in PUBLIC_DIRS | {"dist"}):
        raise ValueError("Incomplete npm public directory inventory")
    return result


def verify_tarball(archive, stage, expected):
    """Require exactly expected regular files and compare each to the clean stage."""
    stage = stage.resolve()
    seen = set()
    folded = set()
    entries = []
    with tarfile.open(archive, "r:gz") as package:
        for member in package:
            if not member.name.startswith("package/") or not member.isfile():
                raise ValueError("Unexpected npm tar entry: " + member.name)
            name = member.name.removeprefix("package/")
            p = safe_relative(name)
            if name in seen or name.casefold() in folded or name not in expected:
                raise ValueError("Unexpected or duplicate npm member: " + name)
            file = stage / p
            if not file.is_file() or file.resolve() != file.absolute():
                raise ValueError("Unsafe or missing staged npm file: " + name)
            staged = file.read_bytes()
            packed = package.extractfile(member).read()
            if member.size != len(staged) or packed != staged:
                raise ValueError("Packed npm bytes differ from stage: " + name)
            seen.add(name)
            folded.add(name.casefold())
            entries.append({"path": name, "bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest()})
    if seen != expected:
        raise ValueError("Missing npm members: " + ", ".join(sorted(expected - seen)))
    return {
        "archive": archive.name,
        "archiveSha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "archiveBytes": archive.stat().st_size,
        "unpackedBytes": sum(entry["bytes"] for entry in entries),
        "files": sorted(entries, key=lambda entry: entry["path"]),
    }
