"""Run the synthetic KTX2 allocation witness with a hard 96 MiB child cap.

Linux only. Build the accompanying Rust probe as an assets example, then:
    python docs/evidence/r12_ktx_memory_probe.py /path/to/r12_ktx_probe
No large data is generated; only one 64-bit level-index field is varied.
"""
import pathlib
import resource
import struct
import subprocess
import sys
import tempfile


def cap():
    budget = 96 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (budget, budget))


probe = str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as location:
    directory = pathlib.Path(location)
    subprocess.run([probe, "generate", location], check=True, timeout=60)
    for codec in ("zlib", "zstd"):
        source = (directory / f"tiny-{codec}.ktx2").read_bytes()
        print(codec, "source level index", struct.unpack_from("<QQQ", source, 80))
        for size in (32, 256):
            modified = bytearray(source)
            struct.pack_into("<Q", modified, 96, size * 1024 * 1024)
            (directory / f"claimed-{size}MiB-{codec}.ktx2").write_bytes(modified)

    for file in sorted(directory.iterdir()):
        basis = file.name.startswith(("basis", "uastc"))
        methods = ("rgba", "gpu") if basis or file.name.startswith("claimed-") else ("rgba",)
        for method in methods:
            result = subprocess.run(
                [probe, str(file), method, "8" if basis else "2"],
                preexec_fn=cap, capture_output=True, text=True, timeout=10,
            )
            print(file.name, method, f"rc={result.returncode}")
            print(result.stdout, end="")
            if result.stderr:
                print(result.stderr, end="")
