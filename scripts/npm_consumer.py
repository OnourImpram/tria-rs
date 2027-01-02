#!/usr/bin/env python3
"""Pack tracked sources, audit exact bytes, then typecheck and draw from the installed tarball."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from package import project
from web_sources import verify_current
from npm_package_inventory import expected_members, verify_tarball
from r109_gl2_ordinary import check_packed_gl2_generation, check_genuine_gl2_generation
from r110_orbit_ordinary import check_packed_orbit
from r111_animation_ordinary import check_packed_animation
from r112_perspective_ordinary import check_packed_perspective
from r113_primitive_admission_ordinary import check_packed_primitive_admission
from r114_orthographic_fit_ordinary import check_packed_orthographic_fit

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/tria-web"

def check_png(output, witness, width, height):
    image=(output / witness["image"]).read_bytes()
    assert image.startswith(b"\x89PNG\r\n\x1a\n") and image[12:16]==b"IHDR"
    assert struct.unpack(">II", image[16:24])==(width,height)
    assert hashlib.sha256(image).hexdigest()==witness["pngSha256"]


def check_packed_types(stage, consumer):
    shutil.copy2(ROOT / "scripts/npm_consumer_types.ts", consumer / "type-smoke.ts")
    fixtures=("r43-primitive-placement.types.ts","r44-light-inspection.types.ts",
              "r45-node-inspection.types.ts","r46-texture-sampling.types.ts",
              "r47-material-attachment.types.ts","r49-structural-material-options.types.ts",
              "r52-post-process-structural.types.ts","r53-export-glb.types.ts",
              "r54-hdr-environment.types.ts","r55-subtree-copy.types.ts",
              "r56-geometry-readback.types.ts","r57-material-variants.types.ts",
              "r58-batch-reparent.types.ts","r59-geometry-clone.types.ts",
              "r60-texture-readpixels.types.ts","r62-recompute-smooth-normals.types.ts",
              "r63-material-clone.types.ts","r64-transform-snapshot.types.ts","r65-texture-clone.types.ts",
              "r66-geometry-merge.types.ts","r67-geometry-affine.types.ts",
              "r68-texture-colorspace.types.ts", "r69-stl-geometry.types.ts",
              "r69-orthographic-camera.types.ts", "r70-raw-ray.types.ts", "r71-draw-layers.types.ts",
              "r72-local-world.types.ts","r73-manual-morph.types.ts","r74-draw-hits.types.ts","r74-obj-sidecars.types.ts","r75-geometry-at.types.ts","r75-ply-geometry.types.ts","r76-position-range.types.ts","r76-spz-v3.types.ts","r77-ply-export.types.ts","r77-orthographic-bounds.types.ts","r78-raw-point-pixel.types.ts","r79-geometry-attributes.types.ts","r80-texture-region.types.ts","r81-screen-world.types.ts","r81-stl-export.types.ts","r82-normal-world.types.ts","r82-pcd-geometry.types.ts","r83-part-layer-mask.types.ts","r83-authored-cameras.types.ts","r84-camera-view-matrices.types.ts","r84-obj-export.types.ts","r85-draw-surface.types.ts","r86-closest-surface.types.ts","r87-model-actions.types.ts","r88-tangent-regeneration.types.ts","r89-visibility-snapshot.types.ts","r89-pcd-export.types.ts","r90-texture-metadata.types.ts","r91-part-bindings.types.ts","r92-part-replacement.types.ts","r92-stl-magics-export.types.ts","r93-color-range.types.ts","r94-texture-material-uses.types.ts","r94-ply-edge-export.types.ts","r95-vertex-attribute-range.types.ts","r95-xyz-import.types.ts","r96-resource-uses.types.ts","r96-vtk-import.types.ts","r97-part-batch.types.ts","r97-vox-import.types.ts","r98-world-matrix.types.ts","r98-scene-selection.types.ts","r99-hierarchy-snapshot.types.ts","r99-static-branch-glb.types.ts","r100-light-binding.types.ts","r101-index-range.types.ts","r102-index-range-update.types.ts","r103-texture-read-region.types.ts","r104-uv-range-update.types.ts","r105-node-direction.types.ts","r106-transform-batch.types.ts","r107-batch-transport.types.ts","r109-text-geometry.types.ts")
    for name in fixtures:
        if name=="r100-light-binding.types.ts":
            source=(stage/"test"/name).read_bytes()
            installed=source
            pairs=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'))
            for before,after in pairs:
                assert installed.count(before)==1 and installed.count(after)==0
                installed=installed.replace(before,after,1)
            restored=installed
            for before,after in reversed(pairs):
                assert restored.count(after)==1
                restored=restored.replace(after,before,1)
            assert restored==source
            assert hashlib.sha256(source).hexdigest()=="9978452022975757880f5cff35f03edbada5e602f117be488dea8fb58a157521"
            assert hashlib.sha256(installed).hexdigest()=="336f2a0ebde768ff640a704637aa87b98476d09c13d873f2bd14701db75d4459"
            (consumer/name).write_bytes(installed)
        elif name=="r101-index-range.types.ts":
            path=ROOT/"scripts/verify-r101-index-range.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="45cc1682a750ebc993b44229ca0f16393e91d66939b8e5981be070f71bdde0db"
            guard={"__name__":"r101_index_range_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r102-index-range-update.types.ts":
            path=ROOT/"scripts/verify-r102-index-range-update.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="7e1f9cc9c2ceda5ef65dde431c302a862bafd53ad373d4d74559462f0faf31f6"
            guard={"__name__":"r102_index_range_update_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r103-texture-read-region.types.ts":
            path=ROOT/"scripts/verify-r103-texture-read-region.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="a6a8413e27c51b1a8f2c4fbd2e945b4ed0b0a055f650341fe9271673171c4205"
            guard={"__name__":"r103_texture_region_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r104-uv-range-update.types.ts":
            path=ROOT/"scripts/verify-r104-uv-range-update.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="8b6197325e7b72670cb29586d0f34378296fe5f35330ce5cfac45650a3c24778"
            guard={"__name__":"r104_uv_range_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r105-node-direction.types.ts":
            path=ROOT/"scripts/verify-r105-node-direction.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="040696116053ee290afef3c2e325ab1378c38159ccd2938e2a3ed5267beae48e"
            guard={"__name__":"r105_node_direction_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r106-transform-batch.types.ts":
            path=ROOT/"scripts/verify-r106-transform-batch.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="5970a7da8db1af18ed022aeb0348bc82978de6f029c19f1b58b5ca9031d2dbcd"
            guard={"__name__":"r106_transform_batch_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r107-batch-transport.types.ts":
            path=ROOT/"scripts/verify-r107-batch-transport.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="19a7ca7d08a3b6bbde505494e3e1680d4e2c3df60dca161e5f8c18ce421b4bf1"
            guard={"__name__":"r107_batch_transport_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed"]((stage/"test"/name).read_bytes(),True))
        elif name=="r109-text-geometry.types.ts":
            path=ROOT/"scripts/verify-r109-text-ordinary.py"
            guard_source=path.read_bytes()
            assert hashlib.sha256(guard_source).hexdigest()=="56ffb8678163d0d31a20171efa0a7e9e616d1a518368cefee0f419cdd4ebe756"
            guard={"__name__":"r109_text_type_guard"}
            exec(compile(guard_source,str(path),"exec"),guard)
            (consumer/name).write_bytes(guard["installed_type"]((stage/"test"/name).read_bytes()))
        elif name=="r98-scene-selection.types.ts":
            source=(stage/"test"/name).read_bytes()
            before=b'"../src/gpu.ts"'
            after=b'"@tria-rs/web/gpu"'
            assert source.count(before)==1 and not source.count(after)
            installed=source.replace(before,after,1)
            assert installed.count(after)==1 and installed.replace(after,before,1)==source
            assert hashlib.sha256(source).hexdigest()=="660f990586b585b38f29afd40bac16f8915e6472195b74e597f5a9b0ae1c4ca7"
            assert hashlib.sha256(installed).hexdigest()=="4edb85964d12d12ac2ccbc0c81a44a904d1321e08baaceca8aebad15a4bb191f"
            (consumer/name).write_bytes(installed)
        else:
            shutil.copy2(stage / "test" / name, consumer / name)
    compiler=stage / "node_modules/typescript/bin/tsc"
    for module, resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                 "lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},
                "files":["type-smoke.ts",*fixtures]}
        (consumer / "tsconfig.json").write_text(json.dumps(config))
        subprocess.run(["node",str(compiler),"--project",str(consumer / "tsconfig.json")],cwd=consumer,check=True)
        print("Packed strict declarations passed:",resolution)
    return {name:{"fixtureSha256":hashlib.sha256((consumer / name).read_bytes()).hexdigest(),
                  "resolutions":["Bundler","NodeNext"]} for name in fixtures}


def check_packed_node_fixture(stage, consumer, name, count, extra_replacements=(), *, compact_wasm_urls=False, asset_only=False, preload=None, env=None):
    # Reuse each actual source regression with only its exact relative
    # import/URL substitutions. A package test must not resolve checkout source.
    original=(stage / "test" / name).read_bytes()
    # The supplemental MR fixture uses compact URL arguments. Keep each
    # original spelling explicit, rather than allowing a broad import rewrite.
    separator=b"," if compact_wasm_urls else b", "
    replacements=(
        (b'"../src/index.ts"',b'"@tria-rs/web"'),
        (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
        (b'new URL("../wasm/tria_wasm_bg.wasm"'+separator+b'import.meta.url)',
         b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
        (b'new URL("../wasm/tria_wasm_gpu_bg.wasm"'+separator+b'import.meta.url)',
         b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    )+extra_replacements
    if asset_only:
        # An imported-model fixture uses only the asset-capable entry and WASM.
        replacements=(replacements[1],replacements[3],*extra_replacements)
    installed=original
    for before,after in replacements:
        assert installed.count(before)==1 and installed.count(after)==0
        installed=installed.replace(before,after)
    restored=installed
    for before,after in reversed(replacements):
        assert restored.count(after)==1
        restored=restored.replace(after,before)
    assert restored==original
    (consumer / name).write_bytes(installed)
    command=["node"]
    if preload is not None:
        command.extend(["--import",preload.as_uri()])
    command.extend(["--test","--test-reporter=tap",name])
    result=subprocess.run(command,cwd=consumer,env=env,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print(result.stdout,end="",flush=True)
    result.check_returncode()
    lines=result.stdout.splitlines()
    assert lines.count("TAP version 13")==lines.count(f"1..{count}")==1
    for key,expected in (("tests",count),("suites",0),("pass",count),("fail",0),
                         ("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith("# "+key+" ")]==[f"# {key} {expected}"]
    witness={
        "sourceFixtureSha256":hashlib.sha256(original).hexdigest(),
        "installedFixtureSha256":hashlib.sha256(installed).hexdigest(),
        "literalReplacements":len(replacements),"inverseExact":True,"tests":count,
    }
    if preload is not None:
        decoded=result.stdout.encode("utf-8")
        witness["transportTap"]={"bytes":len(decoded),"sha256":hashlib.sha256(decoded).hexdigest(),
                                 "decodedStdout":result.stdout}
    return witness,lines


def check_packed_primitive_placement(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r43-primitive-placement.test.mjs",6)
    markers=[re.fullmatch(r"# R43_PRIMITIVE_PLACEMENT (CPU|GPU-capable CPU) ([0-9]+) ([0-9a-f]{64})",line)
             for line in lines if line.startswith("# R43_PRIMITIVE_PLACEMENT ")]
    assert len(markers)==2 and all(markers)
    assert [row[1] for row in markers]==["CPU","GPU-capable CPU"]
    assert all(100<int(row[2])<64*48 for row in markers)
    return {**witness,"entries":[{"entry":row[1],"redPixels":int(row[2]),"rgbaSha256":row[3]} for row in markers]}


# The safe stale-owner controls need the same packed raw prototypes used by
# the public entries; never import checkout-local raw wrappers in a consumer.
PACKED_RAW_IMPORTS=(
    (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)


def check_packed_light_inspection(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r44-light-inspection.test.mjs",8,PACKED_RAW_IMPORTS)
    markers=[re.fullmatch(r"# R44_LIGHT_CONTROL (CPU|GPU-capable CPU) ([0-9]+) ([0-9a-f]{64}) ([0-9a-f]{64})",line)
             for line in lines if line.startswith("# R44_LIGHT_CONTROL ")]
    assert len(markers)==2 and all(markers)
    assert [row[1] for row in markers]==["CPU","GPU-capable CPU"]
    assert all(100<int(row[2])<=255 and row[3]!=row[4] for row in markers)
    return {**witness,"entries":[{"entry":row[1],"litCenterRed":int(row[2]),
                                "litRgbaSha256":row[3],"darkRgbaSha256":row[4]} for row in markers]}


def check_packed_light_binding(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r100-light-binding.test.mjs",14,PACKED_RAW_IMPORTS)
    path=ROOT/"scripts/verify-r100-light-binding.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="134bf3f1da5d79a458ae59abce9a23a7fca8739cb10bf3b1f295012f287c79f2"
    guard={"__name__":"r100_light_binding_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    assert witness["sourceFixtureSha256"]==guard["SOURCE_SHA"]
    assert witness["installedFixtureSha256"]==guard["INSTALLED_SHA"]
    assert witness["literalReplacements"]==6 and witness["inverseExact"] is True
    observed=guard["validate"]("\n".join(lines)+"\n","green")
    typ=stage/"test/r100-light-binding.types.ts"
    assert hashlib.sha256(typ.read_bytes()).hexdigest()==guard["SOURCE_TYPE_SHA"]
    assert hashlib.sha256((consumer/typ.name).read_bytes()).hexdigest()==guard["INSTALLED_TYPE_SHA"]
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r100-light-binding-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,check=True)
        print("R100 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {**witness,**observed,"sourceTypeResolutions":["Bundler","NodeNext"],
            "typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_index_range(stage, consumer):
    # R101's frozen raw CPU import spells the explicit JS subpath, not the
    # short /wasm alias used by older fixtures; preserve the exact inverse.
    raw_imports=(
        (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm/tria_wasm.js"'),
        (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
    )
    witness,lines=check_packed_node_fixture(
        stage,consumer,"r101-index-range.test.mjs",10,raw_imports,compact_wasm_urls=True)
    path=ROOT/"scripts/verify-r101-index-range.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="45cc1682a750ebc993b44229ca0f16393e91d66939b8e5981be070f71bdde0db"
    guard={"__name__":"r101_index_range_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    assert witness["sourceFixtureSha256"]==guard["SOURCE_SHA"]
    assert witness["installedFixtureSha256"]==guard["INSTALLED_SHA"]
    assert witness["literalReplacements"]==6 and witness["inverseExact"] is True
    observed=guard["validate"]("\n".join(lines)+"\n","green")
    typ=stage/"test/r101-index-range.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r101-index-range-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,check=True)
        print("R101 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {**witness,**observed,"sourceTypeResolutions":["Bundler","NodeNext"],
            "typeLiteralReplacements":2,"typeInverseExact":True}



def check_packed_index_range_update(stage, consumer):
    # The source/installed fixture and exact inverse are frozen against the
    # admitted R102 OLD artifact. Keep the actual stderr separate here.
    path=ROOT/"scripts/verify-r102-index-range-update.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="7e1f9cc9c2ceda5ef65dde431c302a862bafd53ad373d4d74559462f0faf31f6"
    guard={"__name__":"r102_index_range_update_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    name="r102-index-range-update.test.mjs"
    original=(stage/"test"/name).read_bytes()
    installed=guard["installed"](original)
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True)
    print(result.stdout,end="",flush=True)
    if result.stderr:
        print(result.stderr,end="",flush=True)
    result.check_returncode()
    observed=guard["validate"](result.stdout,"green",result.returncode,result.stderr)
    typ=stage/"test/r102-index-range-update.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r102-index-range-update-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        check=subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,capture_output=True,text=True)
        if check.stdout:
            print(check.stdout,end="",flush=True)
        if check.stderr:
            print(check.stderr,end="",flush=True)
        guard["validate_types"](check.stdout,check.stderr,check.returncode,"green")
        print("R102 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {"sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
            "literalReplacements":6,"inverseExact":True,**observed,
            "sourceTypeResolutions":["Bundler","NodeNext"],"typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_index_range_update_intrinsics(stage, consumer):
    name="r102-index-range-update-intrinsics.test.mjs"
    original=(stage/"test"/name).read_bytes()
    assert hashlib.sha256(original).hexdigest()=="441e7cfef3d0df76dd93812240b33daa46444eb5d724589f5fee28b41d5fc2b8"
    pairs=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'))
    installed=original
    for before,after in pairs:
        assert installed.count(before)==1 and after not in installed
        installed=installed.replace(before,after)
    assert hashlib.sha256(installed).hexdigest()=="6d982a013a85693b6cbb70809bb8ef0e8ff8d8bdb0c44977ae124055a7a6dd59"
    restored=installed
    for before,after in reversed(pairs):
        assert restored.count(after)==1
        restored=restored.replace(after,before)
    assert restored==original
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True,check=True)
    assert not result.stderr
    print(result.stdout,end="",flush=True)
    lines=result.stdout.splitlines()
    assert lines.count("TAP version 13")==lines.count("1..2")==1
    for key,expected in (("tests",2),("suites",0),("pass",2),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith("# "+key+" ")]==[f"# {key} {expected}"]
    titles=["CPU: R102 index-range input copy invokes no mutable typed-array hooks",
            "GPU-capable CPU: R102 index-range input copy invokes no mutable typed-array hooks"]
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")]==titles
    assert [line for line in lines if re.fullmatch(r"ok \d+ - .+",line)]==[f"ok {i} - {title}" for i,title in enumerate(titles,1)]
    return {"sourceFixtureSha256":hashlib.sha256(original).hexdigest(),
            "installedFixtureSha256":hashlib.sha256(installed).hexdigest(),
            "literalReplacements":2,"inverseExact":True,"tests":2}


def check_packed_texture_read_region(stage, consumer):
    # Preserve the exact admitted R103 fixture, reverse conversion and scoped
    # result. Full source tests run separately in the ordinary SDK source gate.
    path=ROOT/"scripts/verify-r103-texture-read-region.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="a6a8413e27c51b1a8f2c4fbd2e945b4ed0b0a055f650341fe9271673171c4205"
    guard={"__name__":"r103_texture_region_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    name="r103-texture-read-region.test.mjs"
    original=(stage/"test"/name).read_bytes()
    installed=guard["installed"](original)
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True)
    print(result.stdout,end="",flush=True)
    if result.stderr:
        print(result.stderr,end="",flush=True)
    result.check_returncode()
    observed=guard["validate"](result.stdout,"green",result.returncode,result.stderr)
    typ=stage/"test/r103-texture-read-region.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r103-texture-read-region-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        check=subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,capture_output=True,text=True)
        if check.stdout:
            print(check.stdout,end="",flush=True)
        if check.stderr:
            print(check.stderr,end="",flush=True)
        guard["validate_types"](check.stdout,check.stderr,check.returncode,"green")
        print("R103 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {"sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
            "literalReplacements":6,"inverseExact":True,**observed,
            "sourceTypeResolutions":["Bundler","NodeNext"],"typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_uv_range_update(stage, consumer):
    # Preserve the exact admitted R104 fixture, reverse conversion and scoped
    # result. Full source tests run separately in the ordinary SDK source gate.
    path=ROOT/"scripts/verify-r104-uv-range-update.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="8b6197325e7b72670cb29586d0f34378296fe5f35330ce5cfac45650a3c24778"
    guard={"__name__":"r104_uv_range_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    name="r104-uv-range-update.test.mjs"
    original=(stage/"test"/name).read_bytes()
    installed=guard["installed"](original)
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True)
    print(result.stdout,end="",flush=True)
    if result.stderr:
        print(result.stderr,end="",flush=True)
    result.check_returncode()
    observed=guard["validate"](result.stdout,result.stderr,result.returncode,"green")
    typ=stage/"test/r104-uv-range-update.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r104-uv-range-update-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        check=subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,capture_output=True,text=True)
        if check.stdout:
            print(check.stdout,end="",flush=True)
        if check.stderr:
            print(check.stderr,end="",flush=True)
        guard["validate_types"](check.stdout,check.stderr,check.returncode,"green")
        print("R104 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {"sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
            "literalReplacements":6,"inverseExact":True,**observed,
            "sourceTypeResolutions":["Bundler","NodeNext"],"typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_node_direction(stage, consumer):
    # Preserve the exact admitted R105 fixture, reverse conversion and scoped
    # result. Full source tests run separately in the ordinary SDK source gate.
    path=ROOT/"scripts/verify-r105-node-direction.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="040696116053ee290afef3c2e325ab1378c38159ccd2938e2a3ed5267beae48e"
    guard={"__name__":"r105_node_direction_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    name="r105-node-direction.test.mjs"
    original=(stage/"test"/name).read_bytes()
    installed=guard["installed"](original)
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True)
    print(result.stdout,end="",flush=True)
    if result.stderr:
        print(result.stderr,end="",flush=True)
    result.check_returncode()
    observed=guard["validate"](result.stdout,result.stderr,result.returncode,"new")
    assert observed["markerSha256"]=="d3738b7c7f9aa45d113185e2427b35e885f8b601ef1763adfdaf15a951e3f62c"
    typ=stage/"test/r105-node-direction.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r105-node-direction-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        check=subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,capture_output=True,text=True)
        if check.stdout:
            print(check.stdout,end="",flush=True)
        if check.stderr:
            print(check.stderr,end="",flush=True)
        guard["validate_types"](check.stdout,check.stderr,check.returncode,"new")
        print("R105 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {"sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
            "literalReplacements":6,"inverseExact":True,**observed,
            "sourceTypeResolutions":["Bundler","NodeNext"],"typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_transform_batch(stage, consumer):
    # Preserve the exact admitted R106 fixture, reverse conversion and scoped
    # result. Full source tests run separately in the ordinary SDK source gate.
    path=ROOT/"scripts/verify-r106-transform-batch.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="5970a7da8db1af18ed022aeb0348bc82978de6f029c19f1b58b5ca9031d2dbcd"
    guard={"__name__":"r106_transform_batch_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    name="r106-transform-batch.test.mjs"
    original=(stage/"test"/name).read_bytes()
    installed=guard["installed"](original)
    assert not (consumer/name).exists()
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True)
    print(result.stdout,end="",flush=True)
    if result.stderr:
        print(result.stderr,end="",flush=True)
    result.check_returncode()
    observed=guard["validate"](result.stdout,result.stderr,result.returncode,"new")
    assert observed["markerSha256"]=="221b982221f9d008c8194fdc93ddfe7ca210b9ea9b9f0c603b789eb11c73fba8"
    typ=stage/"test/r106-transform-batch.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r106-transform-batch-source-tsconfig.json"
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        check=subprocess.run(["node",str(compiler),"--project",str(config_path)],cwd=consumer,capture_output=True,text=True)
        if check.stdout:
            print(check.stdout,end="",flush=True)
        if check.stderr:
            print(check.stderr,end="",flush=True)
        guard["validate_types"](check.stdout,check.stderr,check.returncode,"new")
        print("R106 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {"exit":result.returncode,"stdoutBytes":len(result.stdout.encode("utf-8")),
            "stdoutSha256":hashlib.sha256(result.stdout.encode("utf-8")).hexdigest(),
            "stderrBytes":len(result.stderr.encode("utf-8")),
            "stderrSha256":hashlib.sha256(result.stderr.encode("utf-8")).hexdigest(),
            "sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
            "literalReplacements":6,"inverseExact":True,**observed,
            "sourceTypeResolutions":["Bundler","NodeNext"],"typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_batch_transport(stage, consumer):
    # R107 transports existing records through the same canonical package.
    # The ordinary source invocation has already run the original fixture.
    path=ROOT/"scripts/verify-r107-batch-transport.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="19a7ca7d08a3b6bbde505494e3e1680d4e2c3df60dca161e5f8c18ce421b4bf1"
    guard={"__name__":"r107_batch_transport_packed_guard"}
    exec(compile(source,str(path),"exec"),guard)
    name="r107-batch-transport.test.mjs"
    original=(stage/"test"/name).read_bytes()
    installed=guard["installed"](original)
    assert not (consumer/name).exists()
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True)
    print(result.stdout,end="",flush=True)
    if result.stderr:
        print(result.stderr,end="",flush=True)
    result.check_returncode()
    observed=guard["validate"](result.stdout,result.stderr,result.returncode,"new")
    assert observed["markerSha256"]=="f91fe2f1090bf9e4c5324beee7fc2de16f735eb51ec4dd60b6f68bd6699a027b"
    typ=stage/"test/r107-batch-transport.types.ts"
    assert guard["installed"](typ.read_bytes(),True)==(consumer/typ.name).read_bytes()
    compiler=stage/"node_modules/typescript/bin/tsc"
    config_path=consumer/"r107-batch-transport-source-tsconfig.json"
    direct={}
    for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(typ.resolve())]}
        config_path.write_text(json.dumps(config))
        check=subprocess.run(["node",str(compiler),"--project",str(config_path),"--pretty","false"],
                             cwd=consumer,capture_output=True,text=True)
        if check.stdout:
            print(check.stdout,end="",flush=True)
        if check.stderr:
            print(check.stderr,end="",flush=True)
        guard["validate_types"](check.stdout,check.stderr,check.returncode,"new")
        direct[resolution]={"exit":check.returncode,"stdoutBytes":len(check.stdout.encode("utf-8")),
                            "stdoutSha256":hashlib.sha256(check.stdout.encode("utf-8")).hexdigest(),
                            "stderrBytes":len(check.stderr.encode("utf-8")),
                            "stderrSha256":hashlib.sha256(check.stderr.encode("utf-8")).hexdigest()}
        print("R107 direct-source strict declarations passed:",resolution)
    config_path.unlink()
    return {"exit":result.returncode,"stdoutBytes":len(result.stdout.encode("utf-8")),
            "stdoutSha256":hashlib.sha256(result.stdout.encode("utf-8")).hexdigest(),
            "stderrBytes":len(result.stderr.encode("utf-8")),
            "stderrSha256":hashlib.sha256(result.stderr.encode("utf-8")).hexdigest(),
            "sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
            "literalReplacements":6,"inverseExact":True,**observed,
            "sourceTypeFixtureSha256":guard["SOURCE_TYPE_SHA"],"installedTypeFixtureSha256":guard["INSTALLED_TYPE_SHA"],
            "sourceTypeResolutions":["Bundler","NodeNext"],"sourceTypeChecks":direct,
            "typeLiteralReplacements":2,"typeInverseExact":True}


def check_packed_index_range_intrinsics(stage, consumer):
    name="r101-index-range-intrinsics.test.mjs"
    original=(stage/"test"/name).read_bytes()
    assert hashlib.sha256(original).hexdigest()=="0ca33ffb5d99f0388f2658e25836f47d0ea83848f39d6da6e4a46ea2aa6dca4a"
    pairs=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'))
    installed=original
    for before,after in pairs:
        assert installed.count(before)==1 and after not in installed
        installed=installed.replace(before,after)
    assert hashlib.sha256(installed).hexdigest()=="41736f78279a12283aa9056c180d674c1c06c5dc9d4189ca19cbda18ed7b9aee"
    restored=installed
    for before,after in reversed(pairs):
        assert restored.count(after)==1
        restored=restored.replace(after,before)
    assert restored==original
    (consumer/name).write_bytes(installed)
    result=subprocess.run(["node","--test","--test-reporter=tap",name],cwd=consumer,capture_output=True,text=True,check=True)
    assert not result.stderr
    print(result.stdout,end="",flush=True)
    lines=result.stdout.splitlines()
    assert lines.count("TAP version 13")==lines.count("1..2")==1
    for key,expected in (("tests",2),("suites",0),("pass",2),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith("# "+key+" ")]==[f"# {key} {expected}"]
    return {"sourceFixtureSha256":hashlib.sha256(original).hexdigest(),
            "installedFixtureSha256":hashlib.sha256(installed).hexdigest(),
            "literalReplacements":2,"inverseExact":True,"tests":2}


def check_packed_node_inspection(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r45-node-inspection.test.mjs",8,PACKED_RAW_IMPORTS)
    markers=[re.fullmatch(r"# R45_NODE_CONTROL (CPU|GPU-capable CPU) ([0-9]+) ([0-9a-f]{64}) ([0-9a-f]{64})",line)
             for line in lines if line.startswith("# R45_NODE_CONTROL ")]
    assert len(markers)==2 and all(markers)
    assert [row[1] for row in markers]==["CPU","GPU-capable CPU"]
    assert all(20<int(row[2])<64*48 and row[3]!=row[4] for row in markers)
    return {**witness,"entries":[{"entry":row[1],"redPixels":int(row[2]),
                                "visibleRgbaSha256":row[3],"hiddenRgbaSha256":row[4]} for row in markers]}


def mr_texture_ownership_witness(witness, lines):
    primary=[re.fullmatch(r"# R45_MR_PRIMARY_CONTROL ([0-9a-f]{64}) ([0-9]+)",line)
             for line in lines if line.startswith("# R45_MR_PRIMARY_CONTROL ")]
    assert len(primary)==1 and primary[0]
    assert 500<int(primary[0][2])<81*63
    rows=[re.fullmatch(
        r"# R45_MR_OWNERSHIP (alias|split) true id id ([0-9]+) 0 ([0-9]+) "
        r"([0-9a-f]{64}) ([0-9a-f]{64}) ([0-9a-f]{64})",line)
        for line in lines if line.startswith("# R45_MR_OWNERSHIP ")]
    assert len(rows)==2 and all(rows)
    assert [row[1] for row in rows]==["alias","split"]
    # The corrected imported image must exactly equal its independent
    # desired factor reference and measurably differ from the old MR drop.
    assert all(100<int(row[2])==int(row[3])<=81*63 and row[4]==row[6]!=row[5] for row in rows)
    return {**witness,"primary":{"coveragePixels":int(primary[0][2]),"rgbaSha256":primary[0][1]},
            "cases":[{"selector":row[1],"oldDropDiffPixels":int(row[2]),"desiredDiffPixels":0,
                      "rgbaSha256":row[4],"oldDropRgbaSha256":row[5],"desiredRgbaSha256":row[6]}
                     for row in rows]}


def check_packed_mr_texture_ownership(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r45-mr-texture-ownership.test.mjs",4,
                                           PACKED_RAW_IMPORTS,compact_wasm_urls=True)
    return mr_texture_ownership_witness(witness,lines)


def check_packed_texture_sampling(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r46-texture-sampling.test.mjs",10,
                                           PACKED_RAW_IMPORTS)
    rows=[re.fullmatch(
        r"# R46_SAMPLER_CONTROL (CPU|GPU-capable CPU) function function "
        r"([0-9a-f]{64}) ([0-9a-f]{64}) ([0-9a-f]{64}) ([0-9a-f]{64})",line)
        for line in lines if line.startswith("# R46_SAMPLER_CONTROL ")]
    assert len(rows)==2 and all(rows)
    assert [row[1] for row in rows]==["CPU","GPU-capable CPU"]
    assert all(len(set(row.groups()[1:]))==4 for row in rows)
    imported=[re.fullmatch(r"# R46_IMPORTED_CONTROL ([0-9a-f]{64})",line)
              for line in lines if line.startswith("# R46_IMPORTED_CONTROL ")]
    assert len(imported)==1 and imported[0]
    return {**witness,"entries":[{"entry":row[1],"priorRgbaSha256":[row[i] for i in range(2,6)]}
                                for row in rows],"importedPriorRgbaSha256":imported[0][1]}


def material_attachment_witness(witness, lines):
    digest=r"([0-9a-f]{64})"
    owners=r"(CPU|GPU-capable CPU)"
    def rows(prefix, pattern, count):
        matches=[re.fullmatch(prefix+" "+pattern,line) for line in lines if line.startswith(prefix+" ")]
        assert len(matches)==count and all(matches)
        return [match.groups() for match in matches]
    controls=rows("# R47_SINGLE_CONTROL",owners+" function function "+digest+" "+digest,2)
    edited=rows("# R47_SINGLE_EDIT",owners+" "+digest+" "+digest+r" (0)",2)
    assert [row[0] for row in controls]==["CPU","GPU-capable CPU"]==[row[0] for row in edited]
    assert all(a==b[:3] and a[1]!=a[2] and b[3]=="0" for a,b in zip(controls,edited))
    old,desired,whole,deformed=rows("# R47_MULTIPART_CONTROL",
                                    "function function "+(" ".join([digest]*4)),1)[0]
    actual=rows("# R47_MULTIPART_EDIT"," ".join([digest]*3),1)[0]
    atomic=rows("# R47_MULTIPART_ATOMIC",digest+" "+digest,1)[0]
    assert len({old,desired,whole,deformed})==4
    assert actual[:2]==(old,desired) and actual[2] not in {old,desired,deformed}
    assert atomic==(old,whole)
    return {**witness,"single":[{"entry":row[0],"beforeRgbaSha256":row[1],
                                "editedRgbaSha256":row[2],"staleNativeCalls":0} for row in controls],
            "multipart":{"originalRgbaSha256":old,"selectiveRgbaSha256":desired,
                         "wholeRgbaSha256":whole,"originalDeformedRgbaSha256":deformed,
                         "selectiveDeformedRgbaSha256":actual[2]}}


def check_packed_material_attachment(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r47-material-attachment.test.mjs",7,
                                           PACKED_RAW_IMPORTS)
    return material_attachment_witness(witness,lines)


def model_owner_witness(witness, lines):
    controls=[re.fullmatch(r"# R48_LIVE_CONTROL ([0-9a-f]{64}) ([0-9a-f]{64}) ([0-9a-f]{64})",line)
              for line in lines if line.startswith("# R48_LIVE_CONTROL ")]
    assert len(controls)==1 and controls[0]
    hashes=list(controls[0].groups())
    assert len(set(hashes))==3
    def marker(prefix):
        values=[line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
        assert len(values)==1
        return json.loads(values[0])
    labels=["find","material","play","stop","playing","getTime","setTime",
            "getSpeed","setSpeed","remove","playGetter"]
    disposed="TriaEngine has been disposed"
    assert marker("# R48_RETAINED ")=={
        "rows":[{"label":label,"calls":[],"message":disposed} for label in labels],
        "optionReads":0,"healthy":hashes[0],
    }
    assert marker("# R48_REENTRANT ")=={
        "row":{"label":"reentrantPlay","calls":[],"message":disposed},
        "reads":1,"healthy":hashes[0],
    }
    return {**witness,"entry":"GPU-capable CPU","liveRgbaSha256":hashes,
            "retainedOperations":len(labels),"reentrantOperations":1,"staleNativeCalls":0,
            "disposedOptionReads":0,"reentrantOptionReads":1,"healthyRgbaSha256":hashes[0]}


def check_packed_model_owner(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r48-model-retained-owner.test.mjs",3,
                                           (PACKED_RAW_IMPORTS[1],),asset_only=True)
    return model_owner_witness(witness,lines)


def structural_material_witness(witness, lines):
    rows=[json.loads(line.removeprefix("# R49_MATERIAL "))
          for line in lines if line.startswith("# R49_MATERIAL ")]
    assert len(rows)==10
    hexhash=lambda value:isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value)
    unknown="unknown material option `metalness`, did you mean `metallic`?"
    invalid="invalid material: `roughness` is -0.25, expected a number from 0 to 1"
    in_use="texture 0 is still used by 1 material, so remove or change those first"
    for start,entry in ((0,"CPU"),(5,"GPU-capable CPU")):
        literal,create,update,layered,rejected=rows[start:start+5]
        red,blue=literal["before"],literal["after"]
        old_default=create["oldImage"]
        physical,old_physical=layered["desiredImage"],layered["oldImage"]
        assert all(hexhash(v) for v in (red,blue,old_default,physical,old_physical))
        assert red!=blue and red!=old_default and physical!=old_physical
        assert literal=={"entry":entry,"kind":"literal","before":red,"after":blue,
                         "unknown":unknown,"invalid":invalid,"inUse":in_use}
        assert create=={"entry":entry,"kind":"create","desired":True,"old":False,
                        "reads":{"baseColor":1,"unlit":1,"texture":1,"roughness":1},
                        "retained":True,"image":red,"desiredImage":red,"oldImage":old_default}
        assert update=={"entry":entry,"kind":"update","desired":True,"old":False,
                        "reads":{"baseColor":1,"texture":1,"roughness":1},
                        "released":True,"image":blue,"desiredImage":blue,"oldImage":red}
        assert layered=={"entry":entry,"kind":"layered","desired":True,"old":False,
                         "reads":{"baseColor":1,"metallic":1,"roughness":1,"clearcoat":1,
                                  "iridescence":1,"shadingModel":1},
                         "model":"physical","clearcoat":.5,"iridescence":.25,
                         "image":physical,"desiredImage":physical,"oldImage":old_physical}
        assert rejected=={"entry":entry,"kind":"invalid","createRejected":True,
                          "updateRejected":True,"createError":invalid,"updateError":invalid,
                          "expectedError":invalid,"createReads":{"baseColor":1,"roughness":1},
                          "updateReads":{"baseColor":1,"roughness":1},"sceneExact":True,
                          "nextDelta":1,"image":red}
    return {**witness,"cases":rows}


def check_packed_structural_material(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,
                                           "r49-structural-material-options.test.mjs",10)
    return structural_material_witness(witness,lines)


def material_owner_witness(witness, lines):
    rows=[json.loads(line.removeprefix("# R49_MATERIAL_OWNER "))
          for line in lines if line.startswith("# R49_MATERIAL_OWNER ")]
    assert len(rows)==4
    for start,entry in ((0,"CPU"),(2,"GPU-capable CPU")):
        unknown,lifetime=rows[start:start+2]
        image=unknown["image"]
        assert re.fullmatch(r"[0-9a-f]{64}",image)
        assert unknown=={"entry":entry,"kind":"unknown","unknownReads":0,"colorReads":1,
                         "forbiddenReads":0,"image":image}
        labels=["disposedCreate","disposedUpdate","reentrantCreate","reentrantUpdate"]
        assert lifetime=={"entry":entry,"kind":"lifetime","image":image,"rows":[
            {"label":label,"reads":0 if label.startswith("disposed") else 1,
             "calls":0,"message":"TriaEngine has been disposed"} for label in labels]}
    return {**witness,"cases":rows,"staleNativeCalls":0}


def check_packed_material_owner(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r49-material-owner-boundary.test.mjs",
                                           4,PACKED_RAW_IMPORTS)
    return material_owner_witness(witness,lines)


def texture_commit_witness(witness, lines):
    rows=[json.loads(line.removeprefix("# R50_TEXTURE_COMMIT "))
          for line in lines if line.startswith("# R50_TEXTURE_COMMIT ")]
    assert len(rows)==8
    for start,entry in ((0,"CPU"),(4,"GPU-capable CPU")):
        legacy,positive,abort,owner=rows[start:start+4]
        red,blue=legacy["red"],legacy["blue"]
        assert red!=blue and all(re.fullmatch(r"[0-9a-f]{64}",v) for v in (red,blue))
        live=["fetch","decode","color-get"]
        assert legacy=={"entry":entry,"kind":"legacy","events":live+["caller-abort","raw-upload","bitmap-close"],
                        "readCount":1,"filterReads":2,"closed":1,"uploads":1,"red":red,"blue":blue}
        assert positive=={"entry":entry,"kind":"positive","events":live+["raw-upload","bitmap-close"],
                          "readCount":1,"filterReads":2,"closed":1,"uploads":1,
                          "preAborted":{"name":"AbortError","colorReads":0,"filterReads":1},"red":red,"blue":blue}
        assert abort=={"entry":entry,"kind":"abort","events":live+["caller-abort","bitmap-close"],
                       "colorReads":1,"filterReads":2,"closed":1,"rawAttempts":0,"uploads":0,
                       "ok":False,"error":"AbortError","nextDelta":1,"red":red,"unexpectedBlue":None}
        assert owner=={"entry":entry,"kind":"owner","healthy":red,"rows":[
            {"mode":mode,"events":live+["owner-dispose","bitmap-close"],"colorReads":1,
             "filterReads":2,"closed":1,"rawAttempts":0,"uploads":0,"ok":False,
             "message":"TriaEngine has been disposed"} for mode in ("legacy","opt-in")]}
    return {**witness,"cases":rows,"cancelledUploads":0,"staleNativeCalls":0}


def check_packed_texture_commit(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,
                                           "r50-decoded-texture-commit-boundary.test.mjs",8,
                                           PACKED_RAW_IMPORTS)
    return texture_commit_witness(witness,lines)


def shared_abort_witness(witness, lines):
    rows=[json.loads(line.removeprefix("# R51_SHARED_ABORT "))
          for line in lines if line.startswith("# R51_SHARED_ABORT ")]
    assert len(rows)==9
    prior,texture_blue,model_blue=rows[0]["prior"],rows[0]["blue"],rows[6]["blue"]
    assert all(isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v)
               for v in (prior,texture_blue,model_blue))
    assert prior!=texture_blue and prior!=model_blue
    expected=[]
    for entry,lane in (("CPU","texture"),("GPU-capable CPU","texture"),("GPU-capable CPU","model")):
        for mode in ("live","ordinary-abort","shared-abort"):
            live,shared=mode=="live",mode=="shared-abort"
            common={"entry":entry,"lane":lane,"mode":mode,"callerAborted":not live,
                    "priorEvents":int(shared),"laterEvents":int(not live and not shared),
                    "result":"resolved" if live else "AbortError","prior":prior,"unchanged":True}
            if lane=="texture":
                common.update(internalAborted=not live,reads=3 if live else 1,cancelled=not live,
                              decodes=int(live),closes=int(live),uploads=int(live),
                              nextDelta=2 if live else 1,blue=texture_blue if live else None)
            else:
                common.update(settledBeforeBytes=not live,calls=[["position.bin"]],importProgress=live,
                              phases=["source","dependencies","dependencies","dependencies","import"] if live
                              else ["source","dependencies"],blue=model_blue if live else None)
            expected.append(common)
    assert rows==expected
    return {**witness,"cases":rows,"cancelledUploads":0,"cancelledModelAdoptions":0,
            "sharedCallerAborts":3}


def check_packed_shared_abort(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r51-shared-abort-signal.test.mjs",9,
                                           PACKED_RAW_IMPORTS)
    return shared_abort_witness(witness,lines)


def post_process_structural_witness(witness, lines):
    rows=[json.loads(line.removeprefix("# R52_POST_PROCESS "))
          for line in lines if line.startswith("# R52_POST_PROCESS ")]
    assert len(rows)==10
    prior,after=rows[0]["before"],rows[0]["after"]
    for image in (prior,after):
        assert set(image)=={"rgba","center","scene","toneMap","exposure","vignette","bloomEnabled"}
        assert all(re.fullmatch(r"[0-9a-f]{64}",image[name]) for name in ("rgba","scene"))
        assert len(image["center"])==4 and image["center"][3]==255
        assert all(isinstance(v,int) and 0<v<=255 for v in image["center"][:3])
        assert image["bloomEnabled"] is False
    assert prior["rgba"]!=after["rgba"] and prior["center"]!=after["center"] and prior["scene"]!=after["scene"]
    assert (prior["toneMap"],prior["exposure"],prior["vignette"])==("linear",1,0)
    assert (after["toneMap"],after["exposure"],after["vignette"])==("neutral",2,0.3499999940395355)
    disposed={"rejected":True,"name":"Error","message":"TriaEngine has been disposed"}
    for start,entry in ((0,"CPU"),(5,"GPU-capable CPU")):
        literal,cls,hidden,invalid,owner=rows[start:start+5]
        assert literal=={"entry":entry,"kind":"literal","before":prior,"after":after,
                        "omittedReads":1,"unknownReads":0,"unknownRejected":True}
        for row,kind,declared in ((cls,"class",["bloomEnabled","exposure","toneMap"]),
                                  (hidden,"hidden",["exposure","toneMap","vignette"])):
            assert sorted(row["reads"])==declared
            assert row=={"entry":entry,"kind":kind,"before":prior,"expected":after,
                         "actual":after,"reads":row["reads"],"sameNative":True}
        error=invalid["literal"]
        assert error=={"rejected":True,"name":"Error",
                       "message":"invalid effect: `exposure` is NaN, expected a finite number above 0"}
        assert invalid=={"entry":entry,"kind":"invalid","prior":prior,"actual":prior,"literal":error,
                         "result":error,"reads":1,"sameNative":True}
        assert owner=={"entry":entry,"kind":"owner","reentrant":disposed,"reentrantReads":1,
                      "reentrantAttempts":0,"early":disposed,"earlyReads":0,"earlyAttempts":0,
                      "healthy":after,"expected":after,"healthyCalls":1}
    return {**witness,"cases":rows,"staleNativeCalls":0}


def check_packed_post_process_structural(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r52-post-process-structural.test.mjs",10,
                                           PACKED_RAW_IMPORTS)
    return post_process_structural_witness(witness,lines)


def check_packed_glb_export(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r53-export-glb.test.mjs", 6,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R53_GLB_EXPORT ")) for line in lines
            if line.startswith("# R53_GLB_EXPORT ")]
    assert len(rows) == 10
    digest = lambda value: isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
    stable = None
    for offset, entry in ((0, "CPU"), (5, "GPU-capable CPU")):
        control, preflight, exported, failure_preflight, failure = rows[offset:offset + 5]
        rgba, scene = control["rgba"], control["scene"]
        assert digest(rgba) and digest(scene)
        assert control == {"entry":entry,"kind":"control","rgba":rgba,"scene":scene,
                           "light":[3,1,0],"nodes":6}
        for row, kind in ((preflight, "snapshotPreflight"), (failure_preflight, "failurePreflight")):
            assert row == {"entry":entry,"kind":kind,"rgba":rgba,"scene":scene}
        assert digest(exported["glb"]) and digest(exported["withoutCamera"])
        assert exported["glb"] != exported["withoutCamera"]
        assert type(exported["bytes"]) is int and exported["bytes"] > 20
        assert exported == {"entry":entry,"kind":"snapshot","glb":exported["glb"],
                            "bytes":exported["bytes"],"withoutCamera":exported["withoutCamera"],
                            "rgba":rgba,"scene":scene,"camera":True,"returnedCopy":True}
        assert failure == {"entry":entry,"kind":"failure","rgba":rgba,"spotRejected":True,
                           "invalidOptions":True,"staleRawCalls":0,"getterReads":1}
        same_snapshot = (rgba, scene, exported["glb"], exported["withoutCamera"], exported["bytes"])
        if stable is None:
            stable = same_snapshot
        else:
            assert stable == same_snapshot
    return {**witness,"cases":rows,"staleRawCalls":0,"embeddedRoundtrip":True}


def check_packed_imported_animation_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r54-imported-animation-export.test.mjs", 5, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R54_ANIMATION ")) for line in lines
            if line.startswith("# R54_ANIMATION ")]
    assert [row["case"] for row in rows] == [
        "prior", "desired-preflight", "roundtrip", "replacement-preflight",
        "replacement", "instanced-preflight", "instanced-rejected",
        "base-preflight", "base-rejected",
    ]
    prior, preflight, exported, replacement_preflight, replacement, instanced, rejected, base, owner = rows
    digest = lambda value: isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
    assert type(prior["coverage"]) is int and 0 < prior["coverage"] < 65*65
    assert digest(prior["rgba"]) and digest(prior["snapshot"])
    assert preflight["clip"] == {"name":"Move","duration":3} and preflight["retired"] is True
    assert digest(preflight["rgba"]) and digest(preflight["static"])
    assert type(exported["bytes"]) is int and exported["bytes"] > 20 and digest(exported["glb"])
    assert exported["channels"] == [3,5] and exported["ordered"] is True
    assert len(exported["frames"]) == 8 and all(digest(frame) for frame in exported["frames"])
    assert len(set(exported["frames"])) > 1
    assert replacement_preflight["translation"] == 0.25 and replacement_preflight["morphRetired"] is True
    assert digest(replacement_preflight["static"])
    assert replacement == {"case":"replacement","morphRetired":True,"duration":3,"channels":2}
    assert digest(instanced["rgba"]) and digest(instanced["static"])
    assert rejected == {"case":"instanced-rejected","priorUnchanged":True}
    assert digest(base["static"])
    # Actual R53 accepted-module baseline of this independently authored
    # fixture. Opting in must not change the legacy static output.
    assert [prior["snapshot"],preflight["static"],replacement_preflight["static"],
            instanced["static"],base["static"]] == [
        "44a37e5b2b094cfe2777f39a48c786605506d2bef1e3da2422ddbdc119802f0c",
        "55ff0eebb594906e160263e338aa75fa1e75132d338d00c31433044fa7ab8421",
        "dad0dd84892c80b9af6fba6db1ae925a8943a9060bed30ee9ed436146f80beb2",
        "2701284ab2f1b0b108b6d791e4ef27ffdc9752fb149fa9efcd59f8cf65d1c80e",
        "622f5a47a54d22ea788470b11c549a4bb5eddca0f6f065e6d42e9c62b8fc46df",
    ]
    assert owner == {"case":"base-rejected","priorUnchanged":True,"staleCalls":0,"getterReads":1}
    return {**witness,"cases":rows,"staleRawCalls":0,"importedClipRoundtrip":True}


def check_packed_hdr_environment(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r54-hdr-environment.test.mjs", 8,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R54_HDR_ENVIRONMENT ")) for line in lines
            if line.startswith("# R54_HDR_ENVIRONMENT ")]
    assert len(rows) == 14

    def image(row):
        assert set(row) == {"sha256", "left", "right"}
        assert re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
        for pixel in (row["left"], row["right"]):
            assert len(pixel) == 4 and all(type(v) is int and 0 <= v <= 255 for v in pixel)
            assert pixel[3] == 255

    dark = {"sha256":"dab91f0a4d5db08898dadfe7ae42c6061812a6622404488290a9ba9b41528b24",
            "left":[0,0,0,255],"right":[0,0,0,255]}
    studio = {"sha256":"4e04e0d808e2d7fe32ecbb8f6c26dfc0eea1419fe84444134647f4912f7b7c06",
              "left":[43,44,45,255],"right":[78,80,85,255]}
    for offset, entry in ((0,"CPU"),(7,"GPU-capable CPU")):
        control, preflight, hdr, atomic_preflight, atomic, owner_preflight, owner = rows[offset:offset+7]
        for row, kind in ((control,"control"),(preflight,"hdrPreflight"),
                          (atomic_preflight,"atomicPreflight"),(owner_preflight,"ownerPreflight")):
            assert row == {"entry":entry,"kind":kind,"dark":dark,"studio":studio}
        a, low, b = hdr["a"], hdr["clipped"], hdr["b"]
        for row in (a,low,b,atomic["orientation"],owner["hdr"]):
            image(row)
        assert len({a["sha256"],low["sha256"],b["sha256"],dark["sha256"]}) == 4
        for p in (a["left"],a["right"]):
            assert p[0] > p[1] > p[2]
        for p in (b["left"],b["right"]):
            assert p[1] > p[2] > p[0]
        separation = a["left"][0] - low["left"][0]
        assert separation >= 8 and a["left"][0] < 250
        assert hdr == {"entry":entry,"kind":"hdr","a":a,"clipped":low,"b":b,
                       "exactDirect":True,"actualHdrSeparation":separation,
                       "restoredDark":True,"restoredStudio":True}
        assert atomic == {"entry":entry,"kind":"atomic","orientation":atomic["orientation"],
                          "rejects":20,"preCopyNativeCalls":0,"viewCopied":True,"detachedSafe":True,"unchanged":True}
        assert owner == {"entry":entry,"kind":"owner","hdr":a,"reads":[1,1,1,1],
                         "ownerReads":2,"staleRawCalls":0,"zeroDark":True,
                         "failedImportUnchanged":True,"successfulImportCleared":True}
    # Same Rust CPU backend in the two public module builds, not a cross-GPU claim.
    assert [{k:v for k,v in row.items() if k != "entry"} for row in rows[:7]] == [
           {k:v for k,v in row.items() if k != "entry"} for row in rows[7:]]
    return {**witness,"cases":rows,"staleRawCalls":0,"exactHdrReference":True}


def check_packed_subtree_copy(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r55-subtree-copy.test.mjs", 8,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R55_SUBTREE_COPY ")) for line in lines
            if line.startswith("# R55_SUBTREE_COPY ")]
    assert len(rows) == 14
    digest = lambda value: isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
    old = "cbf41ac4c4a389da072421bf7dcca1d92b26eef8bc996b56152aff47f00f3d8f"
    desired = "5fbcdae432c1036300ea2f95e6728d435c3ee77cdfef8d07c6f01ff3912ac9eb"
    for offset, entry in ((0,"CPU"),(5,"GPU-capable CPU")):
        control, preflight, copied, atomic_preflight, atomic = rows[offset:offset+5]
        assert control == {"entry":entry,"case":"control","old":old,"desired":desired,"nodes":11}
        for row, kind in ((preflight,"copy-preflight"),(atomic_preflight,"atomic-preflight")):
            assert row == {"entry":entry,"case":kind,"old":old,"desired":desired}
        assert digest(copied["altered"]) and digest(copied["afterRemoval"])
        assert len({old,desired,copied["altered"],copied["afterRemoval"]}) == 4
        assert copied == {"entry":entry,"case":"copy","desired":desired,
                          "altered":copied["altered"],"afterRemoval":copied["afterRemoval"],"pairs":5,
                          "registered":True,"shared":True,"independent":True,"retired":True,
                          "externalOwnersExcluded":True}
        assert atomic == {"entry":entry,"case":"atomic","rawCalls":0,"malformed":12,"stale":2,
                          "descendantPairs":3,"rootPairs":5,"unchanged":old}
    assert [{k:v for k,v in row.items() if k != "entry"} for row in rows[:5]] == [
           {k:v for k,v in row.items() if k != "entry"} for row in rows[5:10]]
    entry = "GPU-capable CPU"
    pre, imported, skin_pre, skin = rows[10:]
    before = "76079951cfcd5f89984c0fd67d1641627f2a79303183d2cc7a7632a2340c0683"
    after = "e7f1f4f8903938f437538e340c736bb3ca86cced8f207e65e12a905b5add47ce"
    hidden = "02e34d2876a7facd5b14bdb531c8cd64ca87f5252cd5d1f61e843516b7df1db0"
    assert pre == {"entry":entry,"case":"import-preflight","before":before,"after":after,"parts":2,"textureShared":True}
    assert all(digest(imported[k]) for k in ("both","moved","surviving"))
    assert len({before,after,hidden,imported["both"],imported["moved"],imported["surviving"]}) == 6
    assert imported == {"entry":entry,"case":"import","both":imported["both"],"moved":imported["moved"],
                        "surviving":imported["surviving"],"morphIndependent":True,"parts":2,"resourceLifetime":True}
    assert skin_pre == {"entry":entry,"case":"skin-preflight","visible":before,"hidden":hidden,"animated":True}
    assert skin == {"entry":entry,"case":"skin","rejected":True,"priorUnchanged":True,"visible":before,"hidden":hidden}
    return {**witness,"cases":rows,"staleRawCalls":0,"sharedResources":True,"importedSkinRejected":True}


def check_packed_geometry_readback(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r56-geometry-readback.test.mjs", 8,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R56_READ_MESH ")) for line in lines
            if line.startswith("# R56_READ_MESH ")]
    assert len(rows) == 10
    initial = "42fd0fdb73c2b1539ac1cc430f66401bfea47dbfdef1f333297ee1c15a6bd067"
    moved = "8aec4972a263ee70ed8e4effe645e227096a15d1b59b78704ed2baa29d4ace2d"
    packet = "bbd629049ed0fd4760cd3ca18fe061148febc2344c06c2c77564aa64aeea4f71"
    for offset, entry in ((0,"CPU"),(3,"GPU-capable CPU")):
        assert rows[offset] == {"entry":entry,"case":"control","initial":initial,"moved":moved,
                                "vertices":3,"indices":3}
        assert rows[offset+1] == {"entry":entry,"case":"snapshot","initial":initial,"moved":moved,
                                  "bytes":48,"rawCalls":2,"detached":True,"retired":True}
        assert rows[offset+2] == {"entry":entry,"case":"validation","initial":initial,"packet":packet,
                                  "topologies":5,"invalidIds":7,"invalidCaps":8,"rawCalls":0}
    rest = "72c6c4a37b89db982954a9efeab3efbf830988d5078a7cc3b82cab1e06757ade"
    posed = "197b24b1a85f6b5511ec8178c08c81f27123ecec37b60b6b7bbe92b5d8a4e0eb"
    for offset, kind in ((6,"morph"),(8,"skin")):
        assert rows[offset] == {"entry":"GPU-capable CPU","case":kind+"-preflight","rest":rest,"posed":posed}
        assert rows[offset+1] == {"entry":"GPU-capable CPU","case":kind,"rest":rest,"posed":posed,
                                  "stored":True,"clockUnchanged":True,"retained":True}
    return {**witness,"cases":rows,"combinedBudgetBytes":48,"independentArrays":True,
            "storedNotPosed":True,"invalidRawCalls":0}


def check_packed_material_variants(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r57-material-variants.test.mjs", 8,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R57_MATERIAL_VARIANTS ")) for line in lines
            if line.startswith("# R57_MATERIAL_VARIANTS ")]
    core = "e4b12c64f99a43a8b135e6c75a833c7055fbddf106adb854b0a078d00977350a"
    green = "3795e5e187dc0db172cf2f4dcaf7229aab72534489bcc554d8a3e30e3a389aa8"
    blue = "edfb015404d87a77493499186d823d2c7fb53232d72208fc23b1c4552e8f9734"
    raw_core = "6473523623ce259c53e0653d5f8a4254382da0c9f9077f9f90607f33eb243525"
    sidecars = ["mesh%20data  A.bin", "../tile%20A  B.png"]
    assert rows == [
        {"case":"control","core":core,"green":green,"blue":blue,
         "unmapped":[[255,255,0,255],[188,188,188,255]],
         "primaryUvs":[[0.25,0.5],[0.75,0.5]],"sidecars":sidecars},
        {"case":"metadata","prior":core,"names":["Colorway","Colorway",""],
         "ownerRawCalls":0,"unchanged":True},
        {"case":"standalone","prior":core,"variants":[green,blue,core],
         "sharedResourceLifetime":True,"primaryUvChanged":True},
        {"case":"json","prior":core,"chosen":green,"calls":sidecars,"getters":1},
        {"case":"url","prior":core,"outcomes":[
            {"storage":"external","ordinal":0,"rgba":green,"getter":1,
             "requests":["https://initial.invalid/request.gltf",
                         "https://cdn.invalid/path/mesh%20data%20%20A.bin",
                         "https://cdn.invalid/tile%20A%20%20B.png"]},
            {"storage":"glbExternal","ordinal":1,"rgba":blue,"getter":1,
             "requests":["https://initial.invalid/request.glb",
                         "https://cdn.invalid/tile%20A%20%20B.png"]},
            {"storage":"glb","ordinal":2,"rgba":core,"getter":1,
             "requests":["https://initial.invalid/request.glb"]}]},
        {"case":"preflight","prior":core,"badNumeric":7,"invalidMetadata":3,
         "reads":0,"rawCalls":0,"abortAtomic":True},
        {"case":"raw","prior":raw_core,"receipts":[
            {"ordinal":0,"format":"glb",
             "sha256":"ece19acd9fac495654d27ea4f6b85f6109f8bc49dcfe4cacfa86295aa199bbe0"},
            {"ordinal":1,"format":"json",
             "sha256":"431229e6356200907153740606bef48e5443d0939a01986303e3e5bc50bdef73"},
            {"ordinal":2,"format":"glb","sha256":raw_core}],"flatten":True,"unchanged":True},
        {"case":"base-control","rgba":"306affd8775fa734c6333b71bd0a0bcc221dbc38af5b0d14f3acf4c9020f92a7",
         "assetFree":True}]
    return {**witness,"cases":rows,"loadTimeOnly":True,"metadataOnly":True,
            "invalidResolverCalls":0,"invalidRawCalls":0,"baseAssetFree":True}


def check_packed_atomic_reparent(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r58-batch-reparent.test.mjs", 8,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R58_ATOMIC_REPARENT ")) for line in lines
            if line.startswith("# R58_ATOMIC_REPARENT ")]
    shear = "081c908e74e55c19f3081c603c2edc469cbcddbf630416274d37fbaf8130943e"
    ordinary = "a36d9e7d61cb62444065f06c49610d685cf9fb6adca3cca13efa66ad1366b9fd"
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        expected.extend([
            {"entry":entry,"case":"legacy-control","results":[
                {"reverse":False,"partial":True,"normalizedShear":0.6,"rgba":shear,"worldAndPixelsStable":True},
                {"reverse":True,"partial":False,"normalizedShear":0.6,"rgba":shear,"worldAndPixelsStable":True}]},
            {"entry":entry,"case":"valid","prior":ordinary,"grouped":ordinary,"promoted":ordinary,
             "stableIds":12,"callerOrder":True,"noOpExact":True,"sharedResources":True},
            {"entry":entry,"case":"atomic","prior":shear,"after":shear,"failed":9,
             "emptyNoOp":True,"unchanged":True,"normalizedShear":0.6},
            {"entry":entry,"case":"raw","prior":ordinary,"deniedRaw":0,"healthyRaw":1,
             "invalidLists":11,"invalidParents":7,"actualCrossRealm":True,"rawAtomic":True,"rawPromotion":True},
        ])
    assert rows == expected
    return {**witness,"cases":rows,"transaction":True,"legacySingleMoveUnchanged":True,
            "invalidRawCalls":0,"preservedResources":True}


def check_packed_geometry_clone(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r59-geometry-clone.test.mjs", 8,
                                               PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R59_GEOMETRY_CLONE ")) for line in lines
            if line.startswith("# R59_GEOMETRY_CLONE ")]
    # These reference hashes were independently rendered using authored meshes
    # on the exact prior actual R58 base and asset-capable CPU modules.
    original = "8d8a901716d7a650fc9e956b8ae3e961780694c9e5502fb5e5b1f5ed91917e34"
    raw = "fe00c7afce24616ad47aa7077bca679ac744dfa0ee77143b2096d93883efcdaa"
    imported = "a77d8ecb964ce1a67522b986e808a1d748653bc98388c885e4bb037423fb93d5"
    retired = "f8b47f108f65696d1733a4b00542527bb701172aea749f675fad9cee7dbdbdc1"
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        expected.extend([
            {"entry":entry,"case":"legacy-control","original":original,
             "lossy":"2128e2b21b3bd7f89534634923561a061752bcc4aaed228c5f38da79f4e3c122",
             "sharedEdit":"7098a9a9e6da034e7e5936cd0d8c343e7d742ecb0423dea46e06451d820c9484",
             "sharedBefore":True,"partialReadbackLosesStreams":True},
            {"entry":entry,"case":"editable","prior":original,
             "cloneEdited":"c9f01d954505a95a52bc1851758f0cc982a31de5413c136d84f379cd689c58ec",
             "sourceEdited":"39dfaa993267f83afd9ee0db271bf28ed94d2f423da5294991955e6ad6c77d99",
             "retiredSource":retired,"independentIds":True,"sourceRemovedCloneAlive":True,
             "bothReferenceProtected":True,"wholeReferenceExact":True},
            {"entry":entry,"case":"raw","prior":raw,"topologies":["lines","points","lines"],
             "invalidLists":10,"invalidJsRawCalls":0,"staleNativeCalls":1,"healthyRawCalls":1,
             "rawCloneAfterSourceRemoval":True,"cachedPrimitiveUnchanged":True},
        ])
    expected.extend([
        {"entry":"GPU-capable CPU","case":"imported-static","prior":imported,
         "afterModelRemoval":"4569357a0094764f0ddaceae1f01345a3e8118bf761d48f0118564f0dcc8ec22",
         "edited":retired,"sourceRetired":True,"materialRetainedWhileUsed":True,"referenceExact":True},
        {"entry":"GPU-capable CPU","case":"deformation","prior":imported,
         "declined":True,"unchanged":True,"healthyClone":True},
    ])
    assert rows == expected
    return {**witness,"cases":rows,"independentGeometryIds":True,
            "legacySharingUnchanged":True,"allStoredStreams":True,
            "invalidRawCalls":0,"deformationRejected":True}


def check_packed_texture_snapshot(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r60-texture-readpixels.test.mjs", 10,
                                               PACKED_RAW_IMPORTS, compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R60_TEXTURE_SNAPSHOT ")) for line in lines
            if line.startswith("# R60_TEXTURE_SNAPSHOT ")]
    # Independent old actual R59 authored reference and literal RGBA bytes;
    # no hash here is inferred from the new readPixels implementation.
    original = "df6999ab586393a6881894c0fb2411fc5dc9eb0847804623a302efc8e5e2456d"
    repeat = "f1c93389d544aa2ba06d1fa974973cdb51582f031fc666d036b4d0c399c9d444"
    edited = "e70ec269f13d39e50f7e8ca7367ae635af465c235663bf3cc48053cda9a4d1c2"
    rgba = "0598ae48756ae51b19dc71a423fff4b76c6521bd12fe70267a4dfc642b6d5026"
    alpha = "1b5adfe8b61fcfa6ba83a5a44b4644cd3eac975a26ddff33ff88971681c6db2d"
    new_rgba = "093d1ed6cbe6f40559a3056dc19320795c2eebff6b73f3c65fd594caeafa18e5"
    imported = "affaaad7917ad1b4ce047face78dd0fa3497cab3a0efd0f339705657169bf6cc"
    png = "fa1726fb5372d7d859cd7a79b57f1a9b38a7e0df976b043d498927b3ade1f2de"
    gltf = "bee68ce208fc2a588ab33e7ca0e3efc3e6463399cc9fec6797457f02e364ad38"
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        expected.extend([
            {"entry":entry,"case":"prior","original":original,"repeat":repeat,
             "inputOwnership":True,"sharedBindings":True,"exactReference":True},
            {"entry":entry,"case":"stored","prior":original,"rgba":rgba,"alpha":alpha,
             "nonAliasing":True,"unchanged":True},
            {"entry":entry,"case":"edit","prior":original,"changed":edited,
             "oldSnapshot":rgba,"newSnapshot":new_rgba,"sharedBindings":True,"exactReference":True},
            {"entry":entry,"case":"denials","prior":original,"boundaries":[0,15,16],
             "unsafeCalls":0,"retainedBytes":alpha,"unrelatedOwnerHealthy":True},
        ])
    expected.extend([
        {"entry":"GPU-capable CPU","case":"imported-prior","prior":imported,
         "png":png,"gltf":gltf,"exactReference":True},
        {"entry":"GPU-capable CPU","case":"imported","prior":imported,"rgba":rgba,
         "png":png,"gltf":gltf,"explicitLevelZeroPreserved":True,"explicitLinearClears":True,
         "retainedAfterModelRemoval":True},
    ])
    assert rows == expected
    return {**witness,"cases":rows,"storedLevelZeroRGBA8":True,"ownedSnapshot":True,
            "sameMaterialBindings":True,"boundedReadRejections":True,"invalidRawCalls":0}


def check_packed_index_snapshot(stage, consumer):
    witness, lines = check_packed_node_fixture(stage, consumer, "r61-index-snapshot.test.mjs", 12,
                                               PACKED_RAW_IMPORTS, compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R61_INDEX_SNAPSHOT ")) for line in lines
            if line.startswith("# R61_INDEX_SNAPSHOT ")]
    # Independent R60 actual literal/u32 reference triangles and native picks
    # from the guarded old regression, not a rendering hash learned after fixing.
    upper = "08109353a16add5a1cd4e680fd8195b36ffce511d861780f33a6c85b5aa103fa"
    lower = "3707ff6ce6e31e4969c6b8cfc306f1a730fed4aa61b6c21a03d32e5b5a8ba33c"
    red, black = [255,0,0,255], [0,0,0,255]
    points = [[35,33],[35,46],[76,33],[76,46]]
    def probes(is_upper):
        return [{"at":p,"rgba":red if (i%2 == 0) == is_upper else black,
                 "node":i//2 if (i%2 == 0) == is_upper else None}
                for i,p in enumerate(points)]
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        expected.extend([
            {"entry":entry,"case":"control","referenceUpper":upper,"referenceLower":lower,
             "rows":[{"kind":kind,"create":upper,"update":lower,"iteratorCalls":0}
                     for kind in ("literal","Uint32Array","Uint16Array","Float32Array")],
             "upperProbes":probes(True),"lowerProbes":probes(False)},
            {"entry":entry,"case":"denials","referenceUpper":upper,"referenceLower":lower,
             "invalid":[{"op":op,"label":label,"reads":1} for op in ("create","update")
                        for label in ("high","fraction","nan","negative","infinite")],
             "unsafeCalls":0,"nativeCalls":["create","update"],"sceneAndResourcesUnchanged":True,
             "noIdConsumption":True,"actualRgba":upper,"probes":probes(True)},
        ])
        for op in ("create","update"):
            for kind in ("getter","iterator"):
                expected.append({"entry":entry,"case":op+"-"+kind,"mode":"validated_snapshot",
                    "reads":1 if kind == "getter" else 0,"iteratorCalls":0,"rawCalls":[[0,1,2]],
                    "indices":[0,1,2],"referenceUpper":upper,"referenceLower":lower,
                    "actualRgba":upper,"probes":probes(True),"prior":lower if op == "update" else None,
                    "sharedBindings":True,"exactNativeReference":True,"firstValidated":[0,1,2],
                    "unvalidatedAlias":4294967299})
    assert rows == expected
    return {**witness,"cases":rows,"singleReadIndexedSnapshot":True,"callerIteratorIgnored":True,
            "invalidRawCalls":0,"nativeRangeRejections":4,"sharedBindingsPreserved":True}


def check_packed_recompute_normals(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r62-recompute-smooth-normals.test.mjs", 8, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R62_RECOMPUTE_NORMALS ")) for line in lines
            if line.startswith("# R62_RECOMPUTE_NORMALS ")]
    # These complete native RGBA references and three genuine analytic picks were
    # observed on the accepted R61 package using explicit authored normal arrays,
    # before this new native/SDK method existed. No post-fix learned oracle.
    before = {"sha256":"2ba8715555c886c31fc3fadedf2bfe35b2d2d4665ce8bca79e7186fb5b55e31e",
              "probes":[[62,50,34,255]]*3}
    after = {"sha256":"4170ba1d5fd952a559a7b974d5de92f6f0f1f02a1ee4f895a0acdcdc90967585",
             "probes":[[175,147,109,255],[175,147,109,255],[62,50,34,255]]}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        expected.extend([
            {"entry":entry,"case":"control","before":before,"explicit":after,
             "analyticPicks":3,"fullGlbStreams":True,"independentReferenceExact":True},
            {"entry":entry,"case":"shared","before":before,"after":after,"rawCalls":1,
             "sharedIdsRetained":True,"peerExact":True,"allGlbStreams":True,
             "unusedNormalRetained":True,"idempotent":True,"independentReferenceExact":True},
            {"entry":entry,"case":"denials","before":before,"malformedDenied":10,
             "rawRejections":4,"stalePointerCalls":0,"atomicSceneResourcesAndImage":True,
             "noIdConsumption":True,"unrelatedOwnerHealthy":True,"rejectedPrimitiveStillCached":True},
            {"entry":entry,"case":"cache-policy","before":before,"after":after,
             "successfulCacheRetired":True,"rejectedCacheRetained":True,"oldAndNewPlaneExact":True,
             "authoredNormalPolicyRetained":True,"peerExact":True},
        ])
    assert rows == expected
    return {**witness,"cases":rows,"storedBaseNormalsOnly":True,
            "sameGeometryIds":True,"independentCloneRetained":True,"invalidRawCalls":0,
            "dependentAndStaleRejections":8,"normalPolicyRetained":True}


def check_packed_material_clone(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r63-material-clone.test.mjs", 12, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R63_MATERIAL_CLONE ")) for line in lines
            if line.startswith("# R63_MATERIAL_CLONE ")]
    # Exact full-frame/analytic probe references from the accepted R62
    # fixture's genuine independently authored material and baked MR/AO
    # controls, before either public or raw clone existed.
    before = {"sha256": "bd1d296ff2e00cb2467779a312820b003c65883821dc7a3dcc45c0ad01cf836c", "probes": [[0, 255, 255, 255], [0, 255, 255, 255]]}
    shared_edit = {"sha256": "8aa7eedcf3d737dcc1aa9a7f508977451034623e68e305b2936a5b7e1419b038", "probes": [[0, 0, 255, 255], [0, 0, 255, 255]]}
    clone_edit = {"sha256": "559658d2057bf00a158304f664868362aac6fe620f2f008c939ff6c63d2185ea", "probes": [[0, 255, 255, 255], [255, 0, 0, 255]]}
    source_edit = {"sha256": "0b9fe6bc51a4959968a2f8a5685b2fa50c9425c43b428494d9ee4004b9e2bed1", "probes": [[0, 255, 0, 255], [255, 0, 0, 255]]}
    pixel_edit = {"sha256": "d3868655b5d28de8ab2b9e52ade061f9a2e358334da3f0cc1b744fc224e52adf", "probes": [[255, 255, 0, 255], [255, 255, 0, 255]]}
    sampler_edit = {"sha256": "8aa7eedcf3d737dcc1aa9a7f508977451034623e68e305b2936a5b7e1419b038", "probes": [[0, 0, 255, 255], [0, 0, 255, 255]]}
    retired = {"sha256": "ac52fc0e52715de1066550151e9e95c049c677f40f81a681c2dea4ad9cd41c69", "probes": [[0, 0, 0, 255], [255, 0, 0, 255]]}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        expected.extend([
            {"entry":entry,"case":"control","before":before,"sharedEdit":shared_edit,
             "independentEdit":clone_edit,"sourceEdit":source_edit,"pixelEdit":pixel_edit,
             "samplerEdit":sampler_edit,"retiredSource":retired,"fullReferenceExact":True,
             "analyticPicks":True,"sharedGlb":True},
            {"entry":entry,"case":"independent","before":before,"afterCloneEdit":clone_edit,
             "afterSourceEdit":source_edit,"retiredSource":retired,"independentIds":True,
             "fullReferenceExact":True,"glbIndependentMaterialSameTexture":True,
             "noAutomaticRebind":True,"lifetimeExact":True},
            {"entry":entry,"case":"shared-texture","before":before,"pixelEdit":pixel_edit,
             "samplerEdit":sampler_edit,"sameTextureId":True,"ownedOldPixels":True,
             "detachIndependent":True,"releaseAfterLastMaterial":True,"fullReferenceExact":True},
            {"entry":entry,"case":"denials","before":before,"invalidDenied":10,"invalidRawCalls":0,
             "staleNativeCalls":1,"stalePointerCalls":0,"noIdConsumption":True,
             "rawIndependentValues":True,"unrelatedOwnerHealthy":True,"fullReferenceExact":True},
        ])
    imported = [
        ('JSON', True, 2,
         {"sha256": "5698eb4995c675a8e4f895e563f584cabbf321aff52b4a72939ff3f3b7fe19bb", "probes": [[132, 48, 45, 255], [73, 121, 155, 255]]},
         {"sha256": "e106948b3d66d707570becb1533b67024ea38420969389c6f8e56ba313c02cad", "probes": [[130, 45, 41, 255], [46, 122, 162, 255]]}),
        ('GLB', False, 3,
         {"sha256": "d62b380e1328979ae37198c49244df72adc851f328973e0632aeabef89b35cd7", "probes": [[124, 45, 42, 255], [74, 127, 162, 255]]},
         {"sha256": "e106948b3d66d707570becb1533b67024ea38420969389c6f8e56ba313c02cad", "probes": [[130, 45, 41, 255], [46, 122, 162, 255]]}),
    ]
    for route, alias, count, prior, updated in imported:
        expected.extend([
            {"entry":"GPU-capable CPU","case":route+"-control","before":prior,"updated":updated,
             "aliased":alias,"textureCount":count,"importedTextureLifetime":True,
             "complementaryGlb":True,"bakedReferencesExact":True},
            {"entry":"GPU-capable CPU","case":route+"-imported","before":prior,"updated":updated,
             "aliased":alias,"textureCount":count,"originalMaterialAndGeometryRetired":True,
             "unattachedCloneRetainedViews":True,"complementaryGlb":True,
             "bakedReferencesExact":True,"allTexturesRelease":True},
        ])
    assert rows == expected
    return {**witness,"cases":rows,"independentMaterialIds":True,
            "sharedTextureViews":True,"unattachedCloneRetainedImportedViews":True,
            "invalidRawCalls":0,"disposedRawCalls":0}


def check_packed_transform_snapshot(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r64-transform-snapshot.test.mjs", 8, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R64_TRANSFORM_SNAPSHOT ")) for line in lines
            if line.startswith("# R64_TRANSFORM_SNAPSHOT ")]
    # The same independent authored old R63 scene and desired pose passed
    # both positional/native controls before the object overload was added.
    before = {"sha256": "9e42d3bc69b292536bc2c4326ca877d31fb5544eec6a276bd6dc61ab8d93b130",
              "probes": [[255,0,0,255],[0,0,0,255],[0,255,0,255]]}
    after = {"sha256": "509133ad502d17995c9c5404f744a96dcf9ddf7459c614b2a2f2e46c22153461",
             "probes": [[0,0,0,255],[255,0,0,255],[0,255,0,255]]}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"before":before,"next":after,"analyticHierarchy":True,"independentFullReference":True}
        expected.extend([
            {**common,"case":"control","positionalRawCalls":4,"legacyDefaultReset":True,
             "legacyArrayLike":True,"legacyGetterRejection":True,"nativeAtomicRotationReject":True,"authoredZeroNegativeScale":True},
            {**common,"case":"restore","rawCalls":3,"oldRoundTripExact":True,"snapshotNonAliasing":True,
             "stableResources":True,"stableNodeIdentity":True},
            {**common,"case":"getters","rawCalls":4,"propertyReads":[1,1,1],"lengthReads":[1,1,1],
             "elementReads":[[1,1,1],[1,1,1,1],[1,1,1]],"ownReads":{"position":1,"rotation":1,"scale":1},
             "noIterator":True,"ownedValidatedScalars":True},
            {**common,"case":"denials","invalidDenied":12,"invalidRawCalls":0,"nativeInvalidRotationCalls":1,
             "staleNativeCalls":1,"disposedRawCalls":0,"reentrantDisposedRawCalls":0,
             "independentOwnerHealthy":True,"zeroNegativeScaleExact":True,"rejectionsAtomic":True,"totalRawCalls":6},
        ])
    # Do not conflate booleans with numeric 0/1 in the receipt.
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"existingRawSetter":True,"positionalOverloadRetained":True,
            "snapshotReadOnce":True,"snapshotNonAliasing":True,"invalidRawCalls":0,"disposedRawCalls":0}


def check_packed_texture_clone(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r65-texture-clone.test.mjs", 10, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R65_TEXTURE_CLONE ")) for line in lines
            if line.startswith("# R65_TEXTURE_CLONE ")]
    # Genuine prior accepted CPU references, obtained before either the public
    # or raw texture clone method existed. The fixture compares complete RGBA
    # buffers against the independently authored scenes.
    gold = {'before': {'probes': [[255, 0, 0, 255], [255, 0, 0, 255], [255, 255, 255, 255], [255, 255, 255, 255]],
                'sha256': 'd863ef2cc094f6e070aa7b02f62435f4cb023fa73d0df7f63dff28c263d15647'},
     'cloneOnly': {'probes': [[255, 0, 0, 255], [255, 255, 0, 255], [255, 255, 255, 255], [0, 255, 0, 255]],
                   'sha256': 'ec9df49fa7d45f147d11cb8d661cf3e82f286a3867067951ef75a08726281dea'},
     'cloneWrap': {'probes': [[255, 0, 0, 255], [255, 255, 0, 255], [255, 255, 255, 255], [0, 255, 255, 255]],
                   'sha256': '168b1e0c8524e948aded267324858d0ad90720a0f924603155ad55e1272e3c7d'},
     'retired': {'probes': [[0, 0, 0, 255], [255, 255, 0, 255], [0, 0, 0, 255], [0, 255, 255, 255]],
                 'sha256': '66160710c36372def62897d6c74b4ecca19672e67a74cb1ae2ad7798f8c94836'},
     'shared': {'probes': [[255, 255, 0, 255], [255, 255, 0, 255], [0, 255, 0, 255], [0, 255, 0, 255]],
                'sha256': '3d593679b8c4f53e753b9c0ab6602fa2c72c250f475abea46334aa35b12d7629'},
     'sharedWrap': {'probes': [[255, 255, 0, 255], [255, 255, 0, 255], [0, 255, 255, 255], [0, 255, 255, 255]],
                    'sha256': '77e28090eb089cdd3f1613dc5c95aa9c5972f95da7911defb2507575aaa049f2'},
     'sourceOnly': {'probes': [[0, 0, 255, 255], [255, 255, 0, 255], [255, 255, 0, 255], [0, 255, 255, 255]],
                    'sha256': 'ec7343e1ab96b3bc436f2acd319b701f1a3de2ca10e32e1a262a878059015df0'}}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold,"fullReferenceExact":True}
        expected.extend([
            {**common,"case":"control","sharedLegacy":True,"independentAuthored":True,"ownedReadback":True},
            {**common,"case":"independent","distinctIds":True,"noAutomaticRebind":True,
             "ownedReadback":True,"isolatedPixels":True,"isolatedSampler":True,"releasePerOwner":True},
            {**common,"case":"denials","invalidDenied":10,"invalidRawCalls":0,"staleNativeCalls":2,"disposedRawCalls":0,
             "noIdConsumption":True,"rawIndependentValues":True,"unboundReleaseIndependent":True,"unrelatedOwnerHealthy":True},
        ])
    assets = [('JSON',
      True,
      {'probes': [[132, 48, 45, 255], [73, 121, 155, 255]],
       'sha256': '5698eb4995c675a8e4f895e563f584cabbf321aff52b4a72939ff3f3b7fe19bb'},
      {'probes': [[130, 45, 41, 255], [46, 122, 162, 255]],
       'sha256': 'e106948b3d66d707570becb1533b67024ea38420969389c6f8e56ba313c02cad'}),
     ('GLB',
      False,
      {'probes': [[124, 45, 42, 255], [74, 127, 162, 255]],
       'sha256': 'd62b380e1328979ae37198c49244df72adc851f328973e0632aeabef89b35cd7'},
      {'probes': [[130, 45, 41, 255], [46, 122, 162, 255]],
       'sha256': 'e106948b3d66d707570becb1533b67024ea38420969389c6f8e56ba313c02cad'})]
    for route, alias, before, updated in assets:
        common = {"entry":"GPU-capable CPU","before":before,"updated":updated,"aliased":alias,"bakedReferencesExact":True}
        expected.extend([
            {**common,"case":route+"-control","exactLevelZero":True,"complementaryGlb":True,
             "ordinaryRecreationLosesExplicitLevelZero":True},
            {**common,"case":route+"-imported","distinctTextureId":True,"explicitLevelZeroClone":True,
             "hiddenSelectorExact":True,"explicitLinearOverrideLocal":True,"sourcePixelsUnchanged":True,"modelRetiredSource":True,
             "independentLifetime":True,"noAutomaticRebind":True,"allTexturesRelease":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"storedDecodedViewClone":True,"independentTextureIds":True,
            "explicitRebindOnly":True,"preservesImportedSamplingView":True,
            "invalidRawCalls":0,"disposedRawCalls":0}


def check_packed_geometry_merge(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r66-geometry-merge.test.mjs", 6, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R66_GEOMETRY_MERGE ")) for line in lines
            if line.startswith("# R66_GEOMETRY_MERGE ")]
    # Actual admitted old independent authored references. The fixture asserts
    # every RGBA byte, analytic probes, pick IDs and decoded GLB streams.
    gold = {
        "original": {"sha256": "5b8755841f4f7be39ca246b7a69f4d826e16ca3fa9560d71316694c8097cd163",
                     "probes": [[255,0,0,255],[0,0,255,255]]},
        "edited": {"sha256": "91edf4e182a3061049ccd55417a8c2f47bd6a3d1849341bad4f139758b384919",
                   "probes": [[0,255,0,255],[0,0,255,255]]},
        "primitiveSha256": "3547dd813f0f0458149f6d04f4a243f2060e12ff5d8382d55da3ce115db29ec8",
    }
    lossy = {"sha256": "4a430942abb608a86f955590bb0938679f92c67aefaec0f2f3bb4fdb3d3ec3d7",
             "probes": [[255,255,255,255],[0,0,255,255]]}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","lossy":lossy,"exactAuthoredMerge":True,
             "partialReadbackLosesColor":True,"legacyCloneHealthy":True},
            {**common,"case":"independent","distinctId":True,"sourceUnchangedBeforeBinding":True,
             "fullGlbStreams":True,"explicitRebindOnly":True,"independentEditRemove":True,
             "boundRemovalDenied":True},
            {**common,"case":"denials","invalidJs":11,"invalidRaw":8,"invalidJsRawCalls":0,
             "oversizeReads":0,"readOnce":[1,1],"uncheckedIterator":False,"noIdConsumption":True,
             "repeatOrder":True,"topologies":["lines","points","empty-lines"],"rawPacketExact":True,
             "disposedRawCalls":0,"unrelatedOwnerHealthy":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"compatibleStaticMerge":True,"distinctGeometryId":True,
            "allRepresentedStreamsExact":True,"explicitRebindOnly":True,"independentRelease":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0}


def check_packed_geometry_affine(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r67-geometry-affine.test.mjs", 8, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R67_GEOMETRY_AFFINE ")) for line in lines
            if line.startswith("# R67_GEOMETRY_AFFINE ")]
    # Independent old authored frame, pick and decoded GLB references; both
    # public/native APIs were absent when these exact controls were observed.
    gold = {'baked': {'pixel': [66, 45],
               'probe': [255, 0, 0, 255],
               'sha256': 'b00ece2c4c7cc334eec12d050ed9740568b4358a9ce090c891a1aad81efa0f4e'},
     'bakedPrimitiveSha256': '4fde8ed1bbb0e7db5618ce0969dcf0acf603b5e61b15c57b5cc0907639818eb1',
     'edited': {'pixel': [66, 45],
                'probe': [0, 255, 0, 255],
                'sha256': 'd6383f93ed74f08492bc81174deedc7a85f7ca7da90af121053391bd0825c664'},
     'original': {'pixel': [38, 47],
                  'probe': [255, 0, 0, 255],
                  'sha256': 'd58b7b82fb09c2598106709298c6e0692dc41218a7e73c2c538e347f0503147c'},
     'originalPrimitiveSha256': 'fb90cc4ae4769f00c69960eaa109c4a0876b3521bfbf09ce3dfd2d3e98fc924e'}
    lossy = {'pixel': [38, 47],
     'probe': [255, 255, 255, 255],
     'sha256': 'e5d189459ac1cc0f3420bb04ec61b31064330ba07cbff09583f16b02d02dabb7'}
    imported_gold = {'baked': {'pixel': [66, 45],
               'probe': [0, 255, 255, 255],
               'sha256': 'bf7eeb2ef1d5c80c9cdc15dbc0eac60e9aaf93c88a8707e77eba3d73f996f632'},
     'bakedPrimitiveSha256': 'a2a87736e9ae27626de6142c0fa78aa8897e048e5be9e93fa87c639e60635c00',
     'original': {'pixel': [38, 47],
                  'probe': [0, 255, 255, 255],
                  'sha256': '48e8296f640874c10e3896ee5339b770c0febf37700c2da663d88d05d7ef92fb'},
     'originalPrimitiveSha256': '61e3867f9a86b5ea65004ec69528bfa571ff89aa86c509f38d970a213fcbea04'}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","lossy":lossy,"storedLocalUnchanged":True,
             "cloneMergeHealthy":True,"partialReadbackLosesColor":True},
            {**common,"case":"independent","distinctId":True,"sourceBeforeBindingExact":True,
             "reflectedWindingAndNormals":True,"allGlbStreams":True,
             "independentEditRemove":True,"boundRemovalDenied":True},
            {**common,"case":"denials","invalidJs":15,"invalidJsRawCalls":0,"invalidNative":5,
             "rawDirectDenials":6,"readOnce":[1]*16,"uncheckedIterator":False,
             "intrinsicCrossRealm":True,"rawPacketExact":True,"disposedRawCalls":0,
             "laterGetterReads":0,"noIdConsumption":True,"unrelatedOwnerHealthy":True},
        ])
    common = {"entry":"GPU-capable CPU","gold":imported_gold}
    expected.extend([
        {**common,"case":"imported-control","originalUV0AndUV1Exact":True,
         "selectedUV1":True,"legacyCloneHealthy":True},
        {**common,"case":"imported","hiddenUV0Preserved":True,"selectedUV1":True,
         "sourceRetired":True,"independentResourceLive":True,"fullReferenceExact":True},
    ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"staticLocalAffine":True,"distinctGeometryId":True,
            "allRepresentedStreamsExact":True,"explicitRebindOnly":True,
            "orientationAndNormalPolicy":True,"invalidJsRawCalls":0,"disposedRawCalls":0}


def check_packed_texture_colorspace(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r68-texture-colorspace.test.mjs", 8, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R68_TEXTURE_COLORSPACE ")) for line in lines
            if line.startswith("# R68_TEXTURE_COLORSPACE ")]
    # Actual admitted old independently authored CPU reference frames. The
    # fixture checks all RGBA bytes; these probes and digests pin the same gold
    # before either public/native color-space editing method existed.
    srgb = [[128,64,192,255],[32,160,96,255]]
    linear = [[188,137,225,255],[99,208,165,255]]
    black = [0,0,0,255]
    gold = {
        "before": {"sha256":"854e212503fdff9a9964aab5105c2733582cabeed61726bc386cd42d994059a2",
                   "probes":srgb*3},
        "selected": {"sha256":"cdb7b6f7ea4a7bd504dfe6d4750f8113fefa9c8a60f2adb415b1103c9d6d8194",
                     "probes":linear*2+srgb},
        "peer": {"sha256":"11a64312ea9efac5c0bed0c974c4e96fa257575819cfe74d41d69816cb71d797",
                 "probes":srgb*2+linear},
        "both": {"sha256":"26cd5e6de2c54433ca87cfcc4d42111dfbadb9f2a5eea4eac61e22a58d85fe6d",
                 "probes":linear*3},
        "retired": {"sha256":"e29950280f41d3de9924899f505feb066a98edef8591e38bb28cb0eb53cd8958",
                    "probes":[black]*4+linear},
    }
    imported_gold = {
        "before": {"sha256":"e0305e8776cdbff4449dd5df616ef2c9235557f0924ddce91a34c58634710589",
                   "probes":list(reversed(srgb))},
        "linear": {"sha256":"5ed4bfeadcb5af91a1543200d64afdbf74a672d6946a8d020b38df794d1c3ab6",
                   "probes":list(reversed(linear))},
        "wrong": {"sha256":"dbd7079b0c3b927103524c2bf2e45de6d36571756a8e908882a7796610c2a92c",
                  "probes":linear},
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","legacyCloneUpdate":True,"authoredColorReferences":True,
             "dataSlotAdmission":3,"explicitRebindHealthy":True,"ownedReadback":True},
            {**common,"case":"independent","returnsThis":True,"sameIdsAndBindings":True,
             "unchangedPixelsAndMetadata":True,"ownedReadback":True,"peerIsolated":True,
             "noOpExact":True,"roundtripAndRelease":True},
            {**common,"case":"denials","invalidJs":17,"invalidJsRawCalls":0,"colorCoercions":0,
             "staleNativeCalls":2,"dataSlotDenials":3,"unboundLinearNoops":3,"postReleaseColorRetag":True,
             "priorAdmissionRetained":True,"rawPacketExact":True,"noIdConsumption":True,
             "disposedRawCalls":0,"unrelatedOwnerHealthy":True},
        ])
    common = {"entry":"GPU-capable CPU","gold":imported_gold}
    expected.extend([
        {**common,"case":"imported-control","complementarySelector":True,"explicitLevelZero":True,
         "legacyCloneHealthy":True,"ordinaryRecreationLosesExplicitLevelZero":True,"bakedReferencesExact":True},
        {**common,"case":"imported","hiddenComplementarySelector":True,"explicitLevelZeroPreserved":True,
         "sourcePixelsExact":True,"noAutomaticRebind":True,"peerIsolated":True,
         "modelRetiredOriginal":True,"retainedCloneLifetime":True,"fullReferenceExact":True},
    ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"decodedLevelZeroReinterpretation":True,
            "sameTextureId":True,"preservesImportedSamplingView":True,
            "dataSlotAdmission":True,"noColorConversion":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0}


def check_packed_stl_geometry(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r69-stl-geometry.test.mjs", 4, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R69_WEB_STL ")) for line in lines
            if line.startswith("# R69_WEB_STL ")]
    # Actual independent old reference from each CPU-capable source and installed entry.
    reference = "9269f675dc9d3b3a09da86db11edf2d7062c69b44bb7d7c51f4cf77bb26f3e52"
    probes = [[255, 0, 0, 255], [0, 255, 0, 255]]
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"reference":reference,"probes":probes}
        expected.extend([
            {**common,"case":"prior","geometry":True,"glbAlpha":0.49803921580314636,
             "legacyClone":True,"inUse":True},
            {**common,"case":"adopted","sourceViewExact":True,"crossRealm":True,"forms":4,
             "independentIds":True,"alphaExact":True,"ordinaryGlbExact":True,
             "reimport":entry=="GPU-capable CPU","invalidViews":6,"invalidViewRawCalls":0,
             "malformed":5,"sourceCap":8388608,"oneOver":True,"staleOwnerNoRaw":True,
             "noIdConsumed":True,"fullCpuExact":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"explicitStaticStlGeometry":True,
            "independentGeometryId":True,"sourceCap":8388608,
            "noAutomaticNodeMaterial":True,"invalidViewRawCalls":0,
            "retainedOldReferenceExact":True}


def check_packed_orthographic_camera(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r69-orthographic-camera.test.mjs", 6, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R69_ORTHOGRAPHIC ")) for line in lines
            if line.startswith("# R69_ORTHOGRAPHIC ")]
    # Exact old actual perspective and independently baked orthographic controls.
    gold = {
        "perspective": {"sha256":"e55d74c3b94a124e6c3bfccf5643cdea3b5c2f423c019ad7a05508fcd4ddd7a0",
                        "counts":[100,72]},
        "orthographic": {"sha256":"22ff9c462eb95640c54c8c568e5c6bdb78c39390439f49fbdcbbdaf423fc47ca",
                         "counts":[144,144],"probes":[[30,36],[66,36]]},
        "resized": {"sha256":"2811560b88b2a9fb0e4ef3b7b89a3b2214c69ca8c40c6cf46cfded362680858a",
                    "counts":[180,180],"probes":[[37,36],[82,36]]},
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","perspectiveShape":True,"divergentRays":True,
             "bakedFullRgba":True,"legacyOrbit":True,"perspectiveGlb":True},
            {**common,"case":"active","ownedSnapshot":True,"parallelRays":True,
             "projectionPick":True,"behindRejected":True,"stableIds":True,"resizeFixedBounds":True,
             "symmetricGlb":True,"fullRgbaExact":True,"perspectiveRestored":True},
            {**common,"case":"denials","invalidOptions":11,"atomic":True,"readOnce":True,
             "reentrantDisposedRawCalls":0,"disposedRawCalls":0,"unrelatedOwnerHealthy":True,
             "orbitAtomic":True,"fitRejected":True,"jsonExportRejected":True,
             "malformedImportRetained":True,"validJsonRestored":True,"rawPacket":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"activeSymmetricOrthographic":True,
            "legacyPerspectiveRetained":True,"unsupportedProjectionAtomic":True}


def check_packed_raw_ray(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r70-raw-ray.test.mjs", 6, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R70_RAW_RAY ")) for line in lines
            if line.startswith("# R70_RAW_RAY ")]
    # Independent old actual complete pixel and index controls, both original
    # CPU-capable source entries and real installed package entries.
    gold = {
        "triangleSha256":"70ecd9549afdce4ecf8a35dd90681febaadb6ef489265353dd14974306cf70d3",
        "styledSha256":"e0ba34f5e6e0b91f6901af144eedbbe30971f5ef8e23ba12389ef695de1bbda5",
        "rawSceneSha256":"d2f2d696a643f72cc382777b46ea56bb89d3e43fd34f9d2c5dca3f912054e129",
        "trianglePixel":[255,0,0,255],"styledPixel":[0,255,0,255],
        "pointIndices":[1,0,0],"lineIndices":[1,0],
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","legacyTriangleStyled":True,
             "rawStoredIndexOrder":True,"rawVisibleFrame":True},
            {**common,"case":"active","originalPointOccurrence":True,"orderedLineEndpoints":True,
             "closestPairUvFraction":True,"nearestRayNotSeparation":True,"closedBoundsZeroRadius":True,
             "offCamera":True,"hiddenStyledTriangleExcluded":True,"alphaNotVisibility":True,
             "bothCameraProjections":True,"ownedSnapshot":True,"completeRgbaRetained":True,
             "noFrameOrSceneMutation":True},
            {**common,"case":"denials","invalidJs":12,"invalidJsRawCalls":0,"readOnce":True,
             "ignoredIterator":True,"zeroDirectionRejected":True,"reentrantDisposedRawCalls":0,
             "disposedRawCalls":0,"malformedPackets":2,"rawPacketEmptyControl":True,
             "healthyAfterDenials":True,"completeRgbaRetained":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"worldRadiusIndexedPrimitives":True,
            "legacyTriangleStyledRetained":True,"noRenderQuery":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0}


def check_packed_draw_layers(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r71-draw-layers.test.mjs", 6, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R71_DRAW_LAYERS ")) for line in lines
            if line.startswith("# R71_DRAW_LAYERS ")]
    # Genuine old source and installed reference rendered through the existing
    # visibility-only API. Both entries checked all four full frames and probes.
    red, green, black = [255,0,0,255], [0,255,0,255], [0,0,0,255]
    gold = {
        "masks":[0xffffffff,1,0x80000000,0],
        "rgbaSha256":[
            "84cc9a9a71f565459ba7899cdb68fbc06f69a4d5337c056159542fd6f687d1ff",
            "87b7ae549497e61c72f580873249f6dee94f92e88710ed53e756bd52e83f6c65",
            "2d2f684854ba645489b06ec85db47690e834e25cb36e8d6a896bf93248c39c00",
            "5acce7bbe5ef1df970dec47a0bb0c48206f60635ee785306b45b2171fdb89044",
        ],
        "probes":[[red,green],[red,black],[black,green],[black,black]],
        "sceneNodes":3,"geometry":[0,1,2],
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","independentFullRgba":True,"picks":True,
             "glbMeshes":True,"jsonReopen":True},
            {**common,"case":"active","allHighZero":True,"fullRgbaEqualsIndependent":True,
             "picks":True,"authoredVisibilityBoundsIds":True,"materialsGeometryRetained":True,
             "glbActiveMeshes":True,"jsonCanonicalOmission":True,"jsonReopenDefaults":True,
             "repeatedMask":True},
            {**common,"case":"denials","ownedSnapshot":True,"materialsPreserve":True,
             "meshReplacementDefaults":True,"invalidMasks":16,"invalidIds":10,
             "invalidJsRawCalls":0,"staleGroupAtomic":True,"disposedRawCalls":0,
             "completeRgbaRetained":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"stageDrawBindingMasks":True,
            "authoredVisibilityPreserved":True,"glbActiveMeshes":True,
            "jsonReopenDefaults":True,"invalidJsRawCalls":0,"disposedRawCalls":0}


def check_packed_local_world(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r72-local-world.test.mjs", 6, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R72_LOCAL_WORLD ")) for line in lines
            if line.startswith("# R72_LOCAL_WORLD ")]
    # Authored scalar/matrix reference and complete actual old CPU frame,
    # observed independently through both existing source/installed entries.
    gold = {
        "matrix":[0,-4,0,0,0,0,16,0,1,0,0,0,5,-10,25,1],
        "shearMatrix":[0.56,3.84,0,0,-3.84,2.24,0,0,0,0,4,0,5,6,25,1],
        "input":[1,-2,4],"mirror":[9,-14,-7],"shear":[13.24,5.36,41],"edited":[17.24,4.36,42],
        "rgbaSha256":"16b7330b2851a599e64e52838df685c59ac359655bf36a8e497aab581b58aac2",
        "probes":[[255,0,0,255],[0,0,0,255]],"nodes":5,
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","independentScalarMatrix":True,"currentEdit":True,
             "completeRgbaRetained":True,"pickJson":True},
            {**common,"case":"current","independentReflectionShear":True,"currentEdit":True,
             "bothDirections":True,"ownedTuple":True,"noRenderJsonGlbIdsRgbaRetained":True},
            {**common,"case":"denials","invalidJsPoints":24,"invalidJsIds":10,"invalidJsRawCalls":0,
             "readOnceIndicesLength":True,"callerIteratorReads":0,"singularForward":True,
             "inverseRejected":True,"overflow":2,"stale":2,"disposedRawCalls":0,
             "reentrantDisposedRawCalls":0,"malformedPackets":6,"noRenderJsonGlbIdsRgbaRetained":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"currentAuthoredAffinePoints":True,
            "ownedTuple":True,"noRenderQuery":True,"singularForward":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0}

def check_packed_manual_morph(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r73-manual-morph.test.mjs", 5, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R73_MANUAL_MORPH ")) for line in lines
            if line.startswith("# R73_MANUAL_MORPH ")]
    # Actual independent admitted old source and installed authored rest/clip
    # controls. New edited pose is checked against the fixture's complete
    # independently baked frame, rather than a guessed or cross-version hash.
    gold = {
        "restA":[0.25,0.75],"restB":[0.75,0.25],"half":[0.5,0.5],
        "restBounds":[[-1.25,0.125,0,-0.5,0.75,0],[1,-0.125,0,1.75,0.5,0]],
        "halfBounds":[[-1.125,0,0,-0.375,0.625,0],[1,-0.125,0,1.75,0.5,0]],
        "bytes":27648,
        "restRgba":"4954d06c495d425044586e56b6f8d6b78b1e7d4647dd2bf3d943b0dfa8c8bb2d",
        "halfRgba":"37e67f4cc473b7f8133845bd2a87c96d4db42284f733c46cac110aaf1c459491",
    }
    assert len(rows)==5
    edited=rows[2]["editedRgba"]
    assert re.fullmatch(r"[0-9a-f]{64}",edited) and edited not in (gold["restRgba"],gold["halfRgba"])
    expected = [
        {"case":"base","rgba":gold["restRgba"],"bytes":27648,"assetOnly":True},
        {"case":"control","gold":gold,"shared":True,"clips":True,"baked":True},
        {"case":"edit","gold":gold,"editedRgba":edited,"owned":True,"peer":True,
         "noRender":True,"glb":True,"handoff":True},
        {"case":"denials","gold":gold,"invalidWeights":7,"invalidOwner":3,
         "activeAndFading":True,"replaced":True,"noPartialCommit":True},
        {"case":"boundary","gold":gold,"invalidJs":6,"invalidRawCalls":0,
         "readOnce":True,"iteratorRead":0,"reentrantDisposeRawCalls":0},
    ]
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"ownedSnapshot":True,"assetOnly":True,
            "manualCurrentPose":True,"authoredRestAndClipsRetained":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0}



def check_packed_draw_hits(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r74-draw-hits.test.mjs", 6, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R74_DRAW_HITS ")) for line in lines
            if line.startswith("# R74_DRAW_HITS ")]
    # Genuine old source and installed both-CPU-entry full ordered-draw
    # reference controls, not a guessed or product-generated golden image.
    gold = {
        "bytes":27648,"centerPixel":[255,0,0,255],"styledPixel":[0,255,0,255],
        "maskedPixel":[255,0,0,255],"nearestTriangle":1,"nearestZ":2,
        "sourceIndices":[0,1,2,3,4,5],
        "rgba":"4520f89237409d3a99802bad6f580f204ef623602f5a61ad13e88331778478af",
        "layerRgba":"37c558ef1c83b5a89d61a3242119ccf84752e79154006dd9e7461ad88de5bc21",
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","legacyTrianglePixelRaw":True,
             "activeLayers":True,"noRenderQuery":True},
            {**common,"case":"order","nearestPerDraw":True,"occluded":True,
             "tieDrawOrder":True,"sourceTriangleUv":True,"offCamera":True,
             "zeroDistance":True,"alphaIndependent":True,"bothProjections":True,
             "activeLayers":True,"owned":True,"completeRgbaRetained":True,
             "noSceneFrameMutation":True},
            {**common,"case":"denials","invalidJs":12,"invalidJsRawCalls":0,
             "readOnce":True,"iteratorReads":0,"nativeDenials":3,
             "reentrantDisposeRawCalls":0,"malformedPacket":10,
             "healthyAfterDenials":True,"completeRgbaRetained":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"nearestPerRetainedDraw":True,
            "orderedDistanceThenDraw":True,"explicitRetainedDrawLimit":True,
            "ownedSnapshot":True,"noRenderQuery":True,"invalidJsRawCalls":0,
            "disposedRawCalls":0}


def check_packed_obj_sidecars(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r74-obj-sidecars.test.mjs", 5, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R74_OBJ_WEB ")) for line in lines
            if line.startswith("# R74_OBJ_WEB ")]
    wire = {
        "obj":"0b75c0b672589d0a960db3b371ae6612a63b454b2d765376585fcaf692761918",
        "mtl":"0b2a155a670240976928211534c730478921c2437d8726c201c2926fa23128a9",
        "second":"a3eefdff908542b6406c2b4a09c1f8526fe8831bf4123a96dc88526ba015b3e3",
        "files":[
            ["../materials/demo.mtl",184,"0b2a155a670240976928211534c730478921c2437d8726c201c2926fa23128a9"],
            ["second.mtl",75,"a3eefdff908542b6406c2b4a09c1f8526fe8831bf4123a96dc88526ba015b3e3"],
            ["./tile image.tga",30,"e9de5c170d5caebc31dd967d8dcdb315a29b14be82def65536ed531166ccc09a"],
            ["emissive Ç.tga",30,"8d8e69b952b46ecc3b89094cb4112d18b6e57e7977450426a94a439adb8b998b"],
            ["normal.tga",30,"8d6f864bbcd528bdd5c10a572b0fd4dbe56dff023797be03235cc65dd1685938"],
            ["tile image.tga",30,"527f925c1c676d28738762174ea8a772a53596984a10e55548455af92a9bec32"],
        ],
    }
    assert len(rows)==5
    adopted=rows[2]
    assert all(re.fullmatch(r"[0-9a-f]{64}",adopted[k]) for k in ("rgba","glb"))
    assert isinstance(adopted["bytes"],int) and adopted["bytes"]>500
    expected = [
        {"case":"base","wire":wire,"rgba":"d537fdb58d6e8962740777377f0a4fcec1a8ae8bd8d9c4bf36532043f50bcd0d",
         "assetOnly":True},
        {"case":"gltf-control","reads":1,"rgba":"6249460e3bad0c3703c5ff8eacb6bd34b52980ded382c16a84f05c593e0666ed",
         "retired":True},
        {"case":"adopt","wire":wire,"rgba":adopted["rgba"],"glb":adopted["glb"],"bytes":adopted["bytes"],
         "geometry":3,"textures":3,"owned":True,"rawExact":True,"fetches":0},
        {"case":"denials","invalidMap":9,"invalidSource":5,"invalidCaps":1,"invalidOptions":2,
         "stale":True,"rawDenials":3,"atomic":True,"afterValid":True},
        {"case":"lifetime","view":True,"mapOverrides":0,"placement":True,"external":True,
         "retired":True,"disposedRawCalls":0},
    ]
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"assetOnly":True,"callerOwned":True,"literalMap":True,
            "fetches":0,"invalidAtomic":True,"disposedRawCalls":0}



def check_packed_static_geometry_at(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r75-geometry-at.test.mjs", 9, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R75_GEOMETRY_AT ")) for line in lines
            if line.startswith("# R75_GEOMETRY_AT ")]
    # Exact actual admitted old authored full-frame controls, independently
    # constructed single and multipart references before the new bridge existed.
    single = {
        "bytes":27648,
        "before":"01b2f86b8c9157b6d3c1a73710c7b365ffcf5dc0046047655e2293e8567ab9b3",
        "after":"6c6edef08b6b9148237175932575d374c4e450eabe7f6b87e8d5fce26fb2b6e0",
        "oldProbe":[255,0,0,255],"newProbe":[0,0,0,255],
        "movedProbe":[255,0,0,255],"peerProbe":[255,0,0,255],
    }
    multipart = {
        "bytes":27648,
        "before":"6c531fd6f877073d89743313b58edd5e9af8fa79d657bd5cbf91a4129ee098f8",
        "after":"ebd294028c394b4807b02fe6b2b54325e6d6dee80753da2ec703e27981608a2e",
        "oldProbe":[0,255,0,255],"newProbe":[0,0,0,255],
        "movedProbe":[0,255,0,255],"peerProbe":[0,255,0,255],
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":single}
        expected.extend([
            {**common,"case":"single-control","existingWholeReset":True,
             "existingPartMaterial":True,"sharedPeer":True},
            {**common,"case":"single-rebind","exactReference":True,
             "materialMasksHierarchy":True,"independentPeer":True,"ownedResources":True,
             "noRender":True,"returnScene":True},
            {**common,"case":"single-denials","invalidJs":10,"invalidJsRawCalls":0,
             "invalidNative":7,"disposedRawCalls":0,"idsUnconsumed":True,"unchanged":True},
        ])
    common = {"entry":"GPU-capable CPU","gold":multipart}
    expected.extend([
        {**common,"case":"multipart-control","legacyWholeCollapse":True,
         "legacyPartMaterial":True,"sharedMultipartPeer":True},
        {**common,"case":"multipart-rebind","exactReference":True,"onlySelectedPart":True,
         "peerUnchanged":True,"materialLayersHierarchy":True,
         "callerOwnedSurvivesModel":True,"noRender":True},
        {**common,"case":"morph-denials","restDenied":True,"manualPoseDenied":True,
         "weightsAndRgbaUnchanged":True},
    ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"staticTriangleAttachmentOnly":True,
            "otherAttachmentsMaterialsMasksRetained":True,"noRender":True,
            "callerOwnedSurvivesModel":True,"invalidJsRawCalls":0,"disposedRawCalls":0}

def check_packed_ply_geometry(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r75-ply-geometry.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R75_PLY_WEB ")) for line in lines
            if line.startswith("# R75_PLY_WEB ")]
    # Independent actual old source/installed baked geometry controls and
    # all eleven original wire fixtures. Corrected rendered/GLB rows are
    # also compared to independent literal geometry inside the test itself.
    wire = [
        ["ascii","triangles",456,"c00005d77ccc808a73411a4b48983cc5c5e7d3993125491f6b14badcb3c6e649"],
        ["ascii","lines",467,"194d2fafc5c93c477b02aa9855585b7e06b6397cd1e55e3d8fded5b8b9686555"],
        ["ascii","points",394,"a4779a78e7cd41b95d8a5fdca6fead0c5ff47446588bcb6fccb3b657a8f9ff82"],
        ["le","triangles",470,"cd04d6e47d9f9dbcdf6b5b7e42e043a65b7305c07e0a8057470f927c9b13e052"],
        ["le","lines",492,"d1c235dcbee8bd28093bda53b7a063698aed653b2fa9852d4d47903c38a0aaa9"],
        ["le","points",403,"25bb2e0d662d768b6cfdbc91e718a17e85e15fc041d6acd6bcca7576335f50f5"],
        ["be","triangles",467,"bb0b35356603e2752afe5ff243018503ceeb59aef5d3e34c9f42ec9eb7957ebb"],
        ["be","lines",489,"063641867d44164f2dc47552eebf350efdc2757a11ad5e1aefed96c0008c027f"],
        ["be","points",400,"0e2b2ad2b9aff2e3e3c6f9c8ea528dfff0a9285de6a533453c7a8de119059887"],
        ["canonical","triangles",421,"7d71a872660b74c2fc0cbb90f9cb898a90b25a2ef914dc395b78da9eb40102dc"],
        ["seam","triangles",467,"5076a3765d58e6bddc7085b2104d2a678c47b7834e6299f4d1282ed03279fee8"],
    ]
    rgba = "62172e2dd6e1764baf3e627cb179618e9149299eae644fa130a815ce1684a5ee"
    glb = "be8b01e57fb59b9bdac242e168f585ab5ecee4b763ec73f6960fb4e79638a1a1"
    assert len(rows) == 8
    expected = []
    for i, entry in enumerate(("CPU", "GPU-capable CPU")):
        adopt = rows[4*i+1]
        cases = adopt["cases"]
        seam = adopt["seam"]
        assert len(cases) == 3
        for case, mode, count in zip(cases, ("triangles", "lines", "points"), (3, 8, 3), strict=True):
            assert case == {"mode":mode,"vertices":3,"indices":count,
                            "rgba":case["rgba"],"glb":case["glb"],"glbBytes":case["glbBytes"]}
            assert all(re.fullmatch(r"[0-9a-f]{64}",case[k]) for k in ("rgba","glb"))
            assert type(case["glbBytes"]) is int and case["glbBytes"] > 500
        assert (cases[0]["rgba"], cases[0]["glb"]) == (rgba, glb)
        assert seam == {"vertices":6,"indices":6,"rgba":seam["rgba"],
                        "glb":seam["glb"],"glbBytes":seam["glbBytes"]}
        assert all(re.fullmatch(r"[0-9a-f]{64}",seam[k]) for k in ("rgba","glb"))
        assert type(seam["glbBytes"]) is int and seam["glbBytes"] > 500
        expected.extend([
            {"entry":entry,"case":"control","wire":wire,"rgba":rgba,"glb":glb,
             "stl":True,"gaussian":True,"separate":True},
            {"entry":entry,"case":"adopt","forms":11,"cases":cases,"seam":seam,
             "noImplicitScene":True,"owned":True,"fetches":0},
            {"entry":entry,"case":"denials","invalidJs":6,"invalidJsRawCalls":0,
             "malformed":5,"earlyCaps":7,"atomic":True,"noIdConsumed":True,"afterValid":True},
            {"entry":entry,"case":"lifetime","crossRealm":True,"view":True,"owned":True,
             "independent":True,"retired":True,"disposedRawCalls":0},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"explicitOrdinaryPlyGeometry":True,
            "sourceCap":8388608,"logicalNativeLimits":True,"separateFromGaussian":True,
            "independentGeometryId":True,"noAutomaticNodeMaterial":True,
            "invalidViewRawCalls":0,"retainedOldReferenceExact":True}


def check_packed_position_range(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r76-position-range.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R76_POSITION_RANGE ")) for line in lines
            if line.startswith("# R76_POSITION_RANGE ")]
    # Complete raw RGBA and GLB references admitted on the actual old package,
    # independently built by the original whole-stream update test.
    gold = {
        "bytes":27648,
        "before":"f92760614708121b0ee1b34963082f96d1eabe4f2e7f46defe9cfb2dd4d059d1",
        "after":"1dc89315480f36af2d701d9eab350aa5a72c9bc00a2cc9756114a07bf5ec396f",
        "beforeGlb":"cf74c14249656ffd2ea1e4fa036d1d7e9d50d5f196ce404d0fa5866729cb2eb4",
        "afterGlb":"733605d61401802a72846a5ca66bfa25b44f51af1fd3b3fc255b5348463f6a41",
        "probes":[[255,0,0,255],[0,255,0,255],[0,0,255,255],[0,0,0,255]],
    }
    auto = "214799086c075d1fd75ad152b9851858ec4af31f5e18de56f4893e303d717db0"
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"whole-control","autoGlb":auto,"wholeUpdateExact":True,
             "sharedUsers":True,"cloneIndependent":True,"existingNormalsReference":True,
             "noRender":True},
            {**common,"case":"range","exactReference":True,"sameId":True,
             "allUsers":True,"cloneIndependent":True,"ownedView":True,
             "readOnce":True,"exactNoop":True,"noRender":True},
            {**common,"case":"policy","autoGlb":auto,"existingNormalsReference":True,
             "linePoint":True,"primitiveNoop":True,"primitiveRealEditEvicts":True},
            {**common,"case":"denials","invalidJs":16,"invalidJsRawCalls":0,
             "invalidNative":5,"reentrantReads":1,"disposedRawCalls":0,"unchanged":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"staticSameId":True,"existingNormalUpdatePolicy":True,
            "wholePayloadLimit":67108864,"ownsRangeSnapshot":True,"noRender":True,
            "exactNoopRetained":True,"invalidJsRawCalls":0,"disposedRawCalls":0}


def check_packed_spz_v3(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r76-spz-v3.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R76_SPZ_WEB ")) for line in lines
            if line.startswith("# R76_SPZ_WEB ")]
    # Exact independently authored wire samples and actual old source/installed
    # full-frame PLY controls. The frozen test additionally compares complete
    # corrected public/raw images, the independent PLY reference, and ownership.
    wire = [
        [0, 56, "e365d7cde84c88de7b9dae02ba86029d2d1812f3130be46c336c3ffda46616ec", "dc037c02e95700cd501abbc28ce7d70eb1145288365209328f6982e604b8cd30", "0b67275ffb3fb2de2d4070e7cf497fe244f72f8ec2f31f958a017a4246f339ba"],
        [1, 74, "8208b117b52099327177992170940388c35458df8f853529b9dd21ca49540364", "41f210527d8289ab1350fc3e61344dffe33b99c12fc3f621f41954a6f095e510", "e02ac92c08a421bb3e086d1de2b99fa94cc1aa7c3a93f05853599407e82c7c4a"],
        [2, 104, "e876cf3c80e6358615624061b522780745fc199fb42936671b0a770b3b9e1b6c", "8c77d40e68f24913637851a2e87588f8156072df8fc7ee2da083afd2a5624be7", "5e5cf28aabcf851e5d5682b8b4c630aadb86fd26837347e2300c2381a228e0ca"],
        [3, 146, "327fb61ade41872edfb6610e8d0ae7ae063a73b2273b97116a4e986540dbb85d", "c2c9f16910f98b8113980e63eee24d60b891929367fe07f6ffe0edd6ce371241", "cef84252fe0cd23268a18a5addf60c1f0bec8dc22008d7465fb36dbde988a1fb"],
    ]
    prior_hashes = [
        "0a8db0c3c9ac397d2670c60915a657abe9efd3d0255baa827e9c3b53e2861508",
        "8e5c16d2f9c6db012da4ff20bc5d9c75c0caf70d4b1fffa7a758f4e4f4a18826",
        "4a3ad75d7dcb0d6243983cd9ce939b5fe36e79201023b68656fd2b0ce595ea0f",
        "93db9d2048b17615c8cd7894b708e2139244eeb4e622a403d8d790396c0e5dbc",
        "4a3ad75d7dcb0d6243983cd9ce939b5fe36e79201023b68656fd2b0ce595ea0f",
        "93db9d2048b17615c8cd7894b708e2139244eeb4e622a403d8d790396c0e5dbc",
        "077a0f73c12a8d6a13d34d1ac48cf62798086a485c8219c64cefe7edec976c37",
        "ee6607046bb4ba7c1d332637cb146b630074d1a88425fc540b9f5016164cfd00",
    ]
    assert len(rows) == 8
    expected = []
    for i, entry in enumerate(("CPU", "GPU-capable CPU")):
        adopted = rows[4*i+1]
        hashes = adopted["hashes"]
        assert len(hashes) == 16 and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes)
        assert all(hashes[j:j+2] == hashes[j+2:j+4] for j in range(0, 16, 4))
        assert hashes[0] != hashes[12]
        ply_hashes = [h for j in range(0, 8, 2) for h in prior_hashes[j:j+2]*2]
        expected.extend([
            {"entry":entry,"case":"control","wire":wire,"hashes":prior_hashes,
             "plyAtomic":True,"packed":True},
            {"entry":entry,"case":"adopt","forms":8,"views":2,"wire":wire,"hashes":hashes,
             "plyHashes":ply_hashes,"completePublicRaw":True,"independentPlyPerByteTolerance":1,
             "metadataOnly":True,"projectionReset":True},
            {"entry":entry,"case":"denials","invalidJs":8,"invalidRawCalls":0,"malformed":12,
             "countCaps":2,"knownRawCalls":15,"atomic":True,"afterValid":True},
            {"entry":entry,"case":"lifetime","crossRealm":True,"owned":True,"independent":True,
             "copiedMetadata":True,"disposedRawCalls":0,"orthoBoundary":True,"retirement":True,
             "rgba":hashes[12]},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"standaloneGzipSpzV3":True,"decodedMetadataOnly":True,
            "byteCap":268435456,"countCap":2000000,"atomicDenials":True,"projectionReset":True,
            "retainedOldReferenceExact":True}


def check_packed_asymmetric_orthographic_bounds(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r77-orthographic-bounds.test.mjs", 8, PACKED_RAW_IMPORTS)
    rows = [json.loads(line.removeprefix("# R77_ORTHO_BOUNDS ")) for line in lines
            if line.startswith("# R77_ORTHO_BOUNDS ")]
    # Exact analytic full RGBA references independently observed with the old
    # native asymmetric camera and equivalent shifted-eye Web control.
    gold = {
        "symmetric":{"bytes":27648,"sha256":"03511637ea2499c5b563d4d8f81dad54eb717247cae627524f41e99477ac656e","counts":[144,36,72]},
        "asymmetric":{"bytes":27648,"sha256":"fbc127d1205c3e25a46e2de0a97444df03308ca8f974da06c0112a11c7ba0f98","counts":[144,144,0]},
        "resized":{"bytes":36864,"sha256":"7c152b36802eae14e883ecb382e55e83ae30cc309952fcb02438ec1e87b55798","counts":[192,192,0]},
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","oldSymmetric":True,"shiftedPoseDistinct":True,
             "analyticFullRgba":True,"legacyGlb":True,"perspectiveRestored":True},
            {**common,"case":"active","fixedEye":True,"ownedSnapshot":True,"parallelRays":True,
             "projectPick":True,"resizeFixed":True,"oldGetterDenied":True,"cameraFalseExact":True,
             "cameraTrueDenied":True,"symmetricRestored":True,"perspectiveRestored":True,"noRender":True},
            {**common,"case":"denials","malformed":9,"invalidJsRawCalls":0,"invalidGeometry":6,
             "readOnce":12,"reentrantDisposedRawCalls":0,"disposedRawCalls":0,"atomic":True,
             "orbitAtomic":True,"fitDenied":True,"jsonDenied":True,"cameraTrueDenied":True,
             "rawPacket":True,"sceneRestore":True},
            {**common,"case":"splat","projectedAdoptionDenied":True,"emptyControl":True,
             "loadedProjectionDenied":True,"atomic":True,"perspectiveRestored":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"fixedEyeAsymmetricBounds":True,"ownedFullSnapshot":True,
            "legacySymmetricRetained":True,"resizePreservesBounds":True,"noRender":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0,"cameraTrueAsymmetricDenied":True}



def check_packed_ply_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r77-ply-export.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    rows = [json.loads(line.removeprefix("# R77_PLY_EXPORT_WEB ")) for line in lines
            if line.startswith("# R77_PLY_EXPORT_WEB ")]
    # The old source and canonical installed reference was actually rendered on both
    # CPU-capable entries. These original wire and complete image/GLB hashes are fixed.
    gold = {
        "triangle":"840cfbb74e433c1a3d595f3d0fb980a986b0265529b331642811bbfabf093776",
        "point":"0595c08ef32ceb94b7dbe5fbc8927a99e9f882c30a6fc4fbb3897eee1ea0d7f5",
        "edited":"f8b327c3c2700d0def02c171cd2b753eb640c43c078985e8d86058fbc619a87d",
        "triangleBytes":383,"pointBytes":315,"coloredBytes":512,
        "rgba":"21054822b275956f2105a70cb0e63bd1a70c8d4e730fc9201f29b32cfc999aa3",
        "rgbaBytes":30720,
        "glb":"6cdf03398711d4bcf9ace5ffcbd38a2965202ea8c6892024ec01c3dfa0264860",
        "glbBytes":1508,
    }
    updated = "8d0a65de58987f1fa2bffee8280edde1895c3c3a59ec9523cf3feb95641f7ce3"
    assert len(rows) == 8
    expected = []
    for i, entry in enumerate(("CPU", "GPU-capable CPU")):
        color, other = rows[4*i+2]["color"], rows[4*i+2]["other"]
        # Float sRGB encoding is checked against independent semantics and the
        # complete raw output within each entry; don't guess a powf wire hash.
        assert all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h) for h in (color, other))
        assert color != other
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"legacy-control","updatedGlb":updated,"priorReadImport":True,
             "rangeExact":True,"cloneIndependent":True},
            {**common,"case":"owned","exactWire":True,"local":True,"independent":True,
             "rangeExact":True,"retiredCopy":True,"noRender":True},
            {**common,"case":"wire","color":color,"other":other,"rawExact":True,
             "exactCaps":True,"reimport":True,"noMutation":True},
            {**common,"case":"denials","invalidJs":12,"disposalRawCalls":0,
             "nativeDenials":14,"unchanged":True,"noIdConsumed":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"ownedLocalBinaryPly":True,"completeFileCap":8388608,
            "storedVertexCap":250000,"indexItemCap":750000,"noMutation":True,
            "invalidJsAndDisposedRawCalls":0,"retainedOldReferenceExact":True}


def check_packed_raw_point_pixel(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r78-raw-point-pixel.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48"
    assert witness["installedFixtureSha256"] == "8bea424d1cd2a5af9ec6a79ddc09459bcb36f87b01c25ce218dec2a56ae580d9"
    rows = [json.loads(line.removeprefix("# R78_RAW_POINT_PIXEL ")) for line in lines
            if line.startswith("# R78_RAW_POINT_PIXEL ")]
    # Literal sparse full-RGBA controls independently observed on old native
    # and both Web entries, including resize and distinct mask/legacy picks.
    gold = {
        "rgba":{"bytes":27648,"sha256":"5198ea144ced0c27f211a10d6442da44c2909a8345a4d1d18f8f710e8b02e601","redPixels":3},
        "resized":{"bytes":36864,"sha256":"f26c05854407eb3fd8c64189702b15fb5b06c65fdf59fe3ee002538766bd6c4e","redPixels":3},
        "mask":{"bytes":27648,"sha256":"72e0a4afd9e72bb8f66de8149da181bca3f27a9ce51d2f4d20a44feaf03a1e8f","greenPixels":1},
        "center":[255,0,0,255],"mixedCenter":[0,255,0,255],"storedIndices":[1,2,2,0,3,4,5,6],
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","analyticFullRgba":True,"legacyRayTriangleStyled":True,
             "layerMask":True,"noRenderQuery":True},
            {**common,"case":"identity","sourceOccurrence":True,"ownPointPosition":True,
             "depthAndUv":True,"clipEdges":True,"nearFar":True,"resize":True,"bothProjections":True,
             "owned":True,"completeRgba":True,"noRenderQuery":True},
            {**common,"case":"ordering","stableTie":True,"repeatedSource":True,"hidden":True,
             "activeMask":True,"legacyTriangleStyledRay":True,"occlusionIndependent":True,
             "liveTransform":True,"completeRgba":True,"noRenderQuery":True},
            {**common,"case":"denials","malformedCoords":11,"malformedPackets":14,"invalidJsRawCalls":0,
             "poisonCoercions":0,"disposedRawCalls":0,"rawPacket":True,"outsideU32":True,"atomic":True,
             "completeRgba":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"physicalPixelOnly":True,"originalOccurrenceAndVertex":True,
            "nearestDepthDrawOccurrenceTie":True,"ownedPointAndUv":True,"retainedOldReferenceExact":True,
            "invalidJsRawCalls":0,"disposedRawCalls":0,"noRender":True}


def check_packed_geometry_attributes(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r79-geometry-attributes.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "278385b253cdd03e2bf746bbe729f90ace047fc65ecd1fa07451772c279a002e"
    assert witness["installedFixtureSha256"] == "6d52fca23387938ce81f25c8472d8cf58ad544d6a4504ca20c9fb5ce3d84dcb6"
    rows = [json.loads(line.removeprefix("# R79_GEOMETRY_ATTRIBUTES ")) for line in lines
            if line.startswith("# R79_GEOMETRY_ATTRIBUTES ")]
    # Independent literal versioned packet bytes and prior actual stored/legacy controls.
    gold = {
        "old":{"bytes":60,"sha256":"e6cf284103ac6adb0c244889527576732b864507a10d5c62d951235cecfd39cb"},
        "full":{"bytes":248,"sha256":"e0a5faedd6e22afa89e2d72dfbde0a1ccedad76cbb4c11630e07d0d3dd3cef20"},
        "hidden":{"bytes":272,"sha256":"b8ec34763a02b68821c17a6c7a8cfec9a42f80cb735a2642cb51900376f81b67"},
        "line":{"bytes":92,"sha256":"14a37887612f644688f38b4a4872f1bd79326935b1304bba6531bcb2aba87b99"},
        "points":{"bytes":124,"sha256":"d38a2cdde16640608b548ce5789d821a231f45398c7d190eac894a343efa4eaf"},
        "empty":{"bytes":20,"sha256":"2443085e6d56c5a38e87a1a3153ea6e48d03f3e53aeb0a1b98c02f948493a8e8"},
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        asset = entry == "GPU-capable CPU"
        expected.extend([
            {**common,"case":"control","oldPacketExact":True,"oldOwned":True,"unbound":True,
             "glbAllAuthored":True,"fullRgbaRetained":True,"importedUv0Uv1":asset},
            {**common,"case":"owned","complete":True,"signedZero":True,"rawExact":True,"allOwned":True,
             "capExact":True,"rangeClone":True,"retiredOwned":True,"noRender":True},
            {**common,"case":"topologies","lines":True,"points":True,"empty":True,"absentNull":True,
             "capExact":True,"primarySamplingUv1":asset,"hiddenSourceUv0":asset,
             "morphDenied":asset,"immutable":True},
            {**common,"case":"denials","invalidArgs":14,"invalidJsRawCalls":0,"poisonCoercions":0,
             "malformedPackets":16,"metadataReads":0,"nonzeroOffset":True,"stale":True,
             "noIdConsumed":True,"immutable":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"ownedStaticAttributes":True,"wireVersion":1,
            "completePayloadCap":67108864,"optionalAbsentNull":True,"primarySamplingUv":True,
            "invalidJsRawCalls":0,"noMutation":True,"retainedOldReferenceExact":True}


def check_packed_texture_region(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r80-texture-region.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "190796ee9514ee543746d778821a72f72b0996404223c07b7e9b080fe985813d"
    assert witness["installedFixtureSha256"] == "aec7a61989bc490bdc9da9297b5c70214126479d1e923a20bd1a3bd11986cb3d"
    rows = [json.loads(line.removeprefix("# R80_TEXTURE_REGION ")) for line in lines
            if line.startswith("# R80_TEXTURE_REGION ")]
    # Literal RGBA8 rows and full legacy CPU frames from both actual old entries.
    gold = {
        "old":{"bytes":48,"sha256":"35c8905732946255e749a38f8d4267014f9f8c29932920b2132755a574595f13"},
        "patch":{"bytes":16,"sha256":"9064679cc8cfae2e33362934fb8dd47439a9f0d94145b3dc8115fa19f7c9d8c0"},
        "new":{"bytes":48,"sha256":"021faab40c2b85f043dff9ca40bf21396cf6184ed98a146c3ad9225fe2cf4c89"},
        "restore":{"bytes":16,"sha256":"a404c5fa856cc2a4945125b40fd24f781d14cb5ea8596ddc270e38ca0879cf78"},
        "edge":{"bytes":48,"sha256":"1841e343c9482d911264d3ae9a5ad37081db7cd636dad7e385103c15eda5bcaa"},
        "oldPacket":{"bytes":76,"sha256":"79f72408bd6780da4e56aa2418a3d6629677b1abbfbf378889365e694529827b"},
        "newPacket":{"bytes":76,"sha256":"d8a633678262287f33c396ecdb190b2c297a27ac1f608316528cddb9269596d1"},
    }
    before, after, edge = (
        "43a786d1b03d896998b577c7f7151457cc57db225e306ea9f5c359bacb9a685f",
        "cb10a7d21273bb36ada6158ac7e857a1f707a6a8d86098ddf2761b8552792b2a",
        "987abe72ea2780ff7d4008875fb610ffd78ecbb006978208b19b1d8dd7eed767",
    )
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","oldRaw":True,"wholeEdit":True,
             "controlBefore":before,"controlAfter":after,"controlEdge":edge,
             "cloneUnchanged":True,"metadataExact":True,"heldOwned":True,
             "fullReference":True,"noRender":True},
            {**common,"case":"rectangle","before":before,"after":after,"allOwned":True,
             "rawExact":True,"cloneUnchanged":True,"metadataExact":True,
             "fullReference":True,"noRender":True,"unchangedOutside":True},
            {**common,"case":"edge","before":before,"edge":edge,"metadataReads":0,
             "sourceReads":3,"offsetView":True,"foreignClamped":True,"restoreExact":True,
             "capBeforeNoop":True,"fullNoop":True,"fullReference":True},
            {**common,"case":"denials","invalidJs":56,"invalidJsRawCalls":0,"coercions":0,
             "nativeDenials":8,"stale":True,"disposedReentrant":True,"unchangedFrame":True,
             "noIdConsumed":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"ownedDecodedRgba8Region":True,
            "completeResidentPayloadCap":67108864,"sameTextureId":True,
            "exactNoop":True,"metadataAndMaterialBindingsRetained":True,
            "invalidJsRawCalls":0,"retainedOldReferenceExact":True,"noRender":True}


def check_packed_screen_world(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r81-screen-world.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "d5ae5b215d4388b9ce511becd709da99e88017c955a8837e7e421ee366ac409b"
    assert witness["installedFixtureSha256"] == "15fd51b9c2661d7bcb57220a57351af023562c1f1e46d4728bb0e812118297f1"
    rows = [json.loads(line.removeprefix("# R81_SCREEN_WORLD ")) for line in lines
            if line.startswith("# R81_SCREEN_WORLD ")]
    # Complete legacy point pixels, independently admitted in both old entries.
    gold = {
        "initial":{"bytes":27648,"sha256":"f567ef966b721e38ad56298dbf38bab39d7344a50b8429ad31a5927257f63540"},
        "wide":{"bytes":41472,"sha256":"817192ad0d78da0c1b3b609739904de16be184c05c50cb93be543a44123e8304"},
        "rows":10,
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","legacyProjectionRows":10,"existingRays":True,
             "bothProjections":True,"resize":True,"rolled":True,"completeRgba":True,
             "glbExact":True,"noRenderQuery":True},
            {**common,"case":"perspective","rows":5,"nearFarClosed":True,
             "actualRoundtrip":True,"resize":True,"rolled":True,"owned":True,
             "completeRgba":True,"noRenderQuery":True},
            {**common,"case":"ortho","rows":5,"asymmetric":True,"offscreen":True,
             "resizeFixed":True,"perspectiveRestored":True,"glbExact":True,
             "completeRgba":True,"noRenderQuery":True},
            {**common,"case":"denials","invalidJs":23,"invalidJsRawCalls":0,
             "coercions":0,"malformedPackets":10,"metadataReads":0,"disposedRawCalls":0,
             "ownedRawOffset":True,"finiteOverflow":True,"representedFarFailure":True,
             "nearValid":True,"atomic":True,"completeRgba":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"continuousPhysicalPixels":True,"webgpuDepthClosed":[0,1],
            "bothProjectionKinds":True,"offscreenAllowed":True,"ownedFiniteTuple":True,
            "invalidJsRawCalls":0,"representedFarFailure":True,"retainedOldReferenceExact":True,
            "noRender":True}


def check_packed_stl_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r81-stl-export.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "e9666f9b85425af8322a9dff833050f058aecaa222d031fa18329c1732d9b79a"
    assert witness["installedFixtureSha256"] == "d8f17113941cb574677b2cb3fa5af7175b48ca0ac8a2f5d8af6873ab953d9bd2"
    rows = [json.loads(line.removeprefix("# R81_STL_EXPORT_WEB ")) for line in lines
            if line.startswith("# R81_STL_EXPORT_WEB ")]
    # Independent literal STL wire and the exact actual old full frame/GLB/PLY
    # controls, observed identically on both CPU-capable source and packed entries.
    gold = {
        "wire":"4fcd29ac29a1ebef033bbced7f2d297ae9fa4c3b4fa0c8e537cafbbd82d7d598",
        "edited":"6d228510f497d4ef915d809b4b035912b733014ca07bd82ffdf83f8937812f7f",
        "bytes":234,"facets":3,"maxBytes":8388584,"maxFacets":167770,
        "maxSha256":"232b329476b4eddf2c0d1570064a4c6ef28c027e3b869726ba3c9cdb8e863e89",
        "ply":"91cb562297aef79c3051d097fedf01faa72b387f79bb5db30d82e9fa583c6f5e",
        "rgba":"9f35a70b884d6a56a915341e35e6641ed17e7c9f233d2eae9084b188fd384b9b",
        "rgbaBytes":30720,
        "glb":"c802c6ecd26c1098575e71f964df1a8a84111bcce88960e49dfe4f0e25385b6c",
        "glbBytes":1584,
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"legacy-control", "updatedGlb":"29fc4ba02e13af963181797c2a81cd1ead840dc4a01cb043762a01412ce97e1c",
             "updatedRgba":"1f7634e5048045404715839c33ff31375386638cf9d22362a2577393899ee256",
             "priorStlPly":True,"rangeExact":True,"cloneIndependent":True},
            {**common,"case":"owned","exactWire":True,"local":True,"rawExact":True,
             "independent":True,"rangeExact":True,"reimport":True,"retiredCopy":True,"noRender":True},
            {**common,"case":"caps","faces":167770,"indices":503310,"oneOverBytes":8388634,
             "exactCap":True,"wholeBytes":True,"unchanged":True},
            {**common,"case":"denials","invalidJs":12,"disposalRawCalls":0,"nativeDenials":10,
             "extraRawDenials":3,"unchanged":True,"noIdConsumed":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"ownedLocalBinaryStl":True,"completeFileCap":8388608,
            "storedVertexCap":250000,"facetCap":167770,"noMutation":True,
            "invalidJsAndDisposedRawCalls":0,"retainedOldReferenceExact":True}


def check_packed_normal_world(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r82-normal-world.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "54fd51cdf21d2d0eea51118c7a497d359002a35a7028865439858c5182611182"
    assert witness["installedFixtureSha256"] == "ec90e608522436fb54d9c58a8b13e2c6bc16fba6bc036cd0d274ed0b7a1c7d62"
    rows = [json.loads(line.removeprefix("# R82_NORMAL_WORLD ")) for line in lines
            if line.startswith("# R82_NORMAL_WORLD ")]
    # Full 80x60 retained single-point CPU pixels and scalar reference from
    # both genuine old entries, in source and the admitted installed package.
    gold = {"rgba":{"bytes":19200,"sha256":"03f221aa20aa3fbfc4ea1c509685ed8568e73072e7a8159393f1c8dcda06149b"},
            "points":5,"normalReferences":3,"tangentDots":2}
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold}
        expected.extend([
            {**common,"case":"control","legacyPointRows":5,"scalarNormalReferences":3,
             "hiddenGroup":True,"tangentDots":2,"translationEdit":True,"rawPointPick":True,
             "completeRgba":True,"glbJsonExact":True,"noRenderQuery":True},
            {**common,"case":"hierarchy","rows":4,"reflected":True,"sheared":True,
             "hiddenGroup":True,"identityMesh":True,"tangentDots":2,"translationInvariant":True,
             "bothDirections":True,"owned":True,"completeRgba":True,"glbJsonExact":True,"noRenderQuery":True},
            {**common,"case":"extremes","rows":3,"translationInverseIgnored":True,
             "pointInverseStillRejected":True,"maxNormal":True,"minSubnormalNormal":True,
             "bothDirections":True,"noRenderQuery":True,"completeRgba":True},
            {**common,"case":"denials","invalidNormals":40,"invalidIds":18,"invalidJsRawCalls":0,
             "coercions":0,"readOnce":True,"iteratorReads":0,"nativeNodeDenials":6,
             "invalidWorldDenials":2,"malformedPackets":24,"metadataReads":0,"disposedRawCalls":0,
             "reentrantDisposedRawCalls":0,"laterGetterReadsAfterDispose":0,"ownedRawOffset":True,
             "singularPointForwardRetained":True,"atomic":True,"completeRgba":True,"glbJsonExact":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"authoredNormalBothDirections":True,"inverseTransposeAndTranspose":True,
            "reflectionShearNonuniformScale":True,"translationIgnored":True,"ownedFiniteUnitTuple":True,
            "invalidJsRawCalls":0,"representableExtremes":True,"retainedOldReferenceExact":True,"noRender":True}


def check_packed_pcd_geometry(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r82-pcd-geometry.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "a818c6e4d9b1aaf9b87562090bc0b3356f5725d4a534739cad6f19a8a9327374"
    assert witness["installedFixtureSha256"] == "d5d4635f3174115abe6d34c94e0241af3428bd20c85f4fd10ed94eff5689c42b"
    rows = [json.loads(line.removeprefix("# R82_PCD_WEB ")) for line in lines
            if line.startswith("# R82_PCD_WEB ")]
    # Independently authored literal wire/attribute bytes and exact retained
    # actual old source and installed ordinary point frame/GLB controls.
    gold = {
        "ascii":{"bytes":307,"sha256":"746aad52b3f52ff4e7934db6ce98618db5e230d7e0eba6066d534eba3aa774f3"},
        "attributes":{"bytes":228,"sha256":"e8b171e8177018e83996844ea6a46f1d41789beb67f785bf04434b6ea2861284"},
        "binary":{"bytes":288,"sha256":"325aeacc246f95ce22d5b79d767f15543037cdff62ceeab87da3a325d2c4c7ad"},
        "binary_compressed":{"bytes":311,"sha256":"30afa53d89e32c7eec72c277fdd7e80739ef418374430a435ac7786996da67cc"},
        "plain":{"bytes":102,"sha256":"1fd0be9d266d4d376ecbbb9676f9102b8c16e14b7b6ea284d7b727403011579e"},
        "plainAttributes":{"bytes":92,"sha256":"d58f223fb32a0cffd9c58b5eb90944144204b9bfc603989ad6f8a9a010e16c81"},
    }
    control = {
        "rgba":"3d2131d578ef800d2a0b53ccf7fe31017b274d816e630dd0989918a5b69b8051",
        "glb":"12a3891ab130c96e0fa9190fcbd79debb8033722a585ce9996651a93363dc325",
        "glbBytes":1680,
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry":entry,"gold":gold,"control":control}
        expected.extend([
            {**common,"case":"control","signedZero":True,"manual":True,"rawExact":True,"ply":True},
            {**common,"case":"forms","forms":4,"exactAttributePacket":True,"signedZero":True,
             "offset":True,"crossRealm":True,"poisonedMetadata":True,"sourceCopied":True,
             "noImplicit":True,"fetches":0},
            {**common,"case":"owned","independent":True,"rangeClone":True,"sourceCopied":True,
             "retiredSnapshot":True,"explicitBinding":True},
            {**common,"case":"denials","malformed":18,"invalidTypes":9,"bytesExact":8388608,
             "oneOver":True,"rawNativeErrorExact":True,"precopy":True,"atomic":True,
             "noIdConsumed":True,"disposed":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"ordinaryPcdGeometry":True,"sourceCap":8388608,
            "headerCap":16384,"pointCap":250000,"decodedCompressedCap":7000000,
            "orderedIdentityPointList":True,"noImplicitNodeMaterial":True,
            "invalidViewAndDisposedRawCalls":0,"retainedOldReferenceExact":True}


def check_packed_part_layer_mask(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r83-part-layer-mask.test.mjs", 8, PACKED_RAW_IMPORTS)
    assert witness["sourceFixtureSha256"] == "6d485bf14ab28c3368a0cb3015726415913d80f31f46127c3206c15e6eec0410"
    assert witness["installedFixtureSha256"] == "b28bce5d63418491160ddbab81a5b25e25500510cfdca1b4f4f8d8ed31ba3456"
    actual = [json.loads(line.removeprefix("# R83_PART_LAYER ")) for line in lines
              if line.startswith("# R83_PART_LAYER ")]
    # Full 96x72 analytic RGBA byte digests. Retain the three admitted actual old
    # single/multipart controls and compare every indexed/denied case separately.
    digest = {
        0: "5acce7bbe5ef1df970dec47a0bb0c48206f60635ee785306b45b2171fdb89044",
        1: "7db060970435320921fc1102450f7346b8b8e6c371819492381052ab54efabf3",
        2: "1ce6d457784b3907d238c14dafe2658d159276296edef5204fc14b9c808e9de1",
        3: "ba02a11d178f32da2ca9fe76cdae0bbe252e7f491a84c16102f01c49411d41db",
        8: "409c7dc2086c60affb46542c027790d5a67310c33e223aa798a293e46eafcd01",
        9: "c2a25a8fcdd6affb3a58e308e3457441831226d8a645ae0c112322a0f4b30867",
        12: "978500be3ab7239e1854111be7be22238d717f018d01308611be0d120c157b11",
        13: "c5ca10619085a72a2e930c64c47e8c27f3bb2b93f1c2bfc526df0998b9d83db6",
        15: "098eb2aa0c8294e1bc6aeb3b03376546d48730bc439c54c9cea148275693d935",
    }
    active = [0xffffffff, 1, 0x80000000, 2, 0, 0x80000003]
    def row(mask, bits):
        return dict(active=mask, bits=bits, sha256=digest[bits])
    def rows(bits):
        return [row(mask,b) for mask,b in zip(active,bits,strict=True)]
    single = dict(bytes=27648, rows=rows([9,1,0,8,0,9]))
    multi = dict(bytes=27648, rows=rows([15,3,0,12,0,15]))
    exact = dict(completeRgba=True, analytic=True, picks=True, glbParts=True)
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = dict(entry=entry, gold=single)
        expected.extend([
            {**common, "case":"single-control", "wholeMask":True, "ownedMasks":True, **exact},
            {**common, "case":"single-indexed", "rows":rows([9,0,1,8,0,9]),
             "zero":row(active[0],8), "wholeOtherPart":True, "ownedAndSameNoop":True,
             **exact, "jsonOmitted":True, "hiddenAncestor":True, "noRender":True},
            {**common, "case":"denials", "invalidJs":30, "coercions":0, "invalidJsRawCalls":0,
             "invalidNative":5, "disposedRawCalls":0, "atomic":True, "completeRgba":True},
        ])
    common = dict(entry="GPU-capable CPU", gold=multi)
    expected.extend([
        {**common, "case":"multi-control", "wholeBothParts":True, "ownedMasks":True,
         "sharedResourceIds":True, **exact},
        {**common, "case":"multi-indexed", "rows":rows([15,1,2,12,0,15]),
         "zero":row(active[0],13), "stablePartAndSibling":True, "sharedResourceIds":True,
         "sameNoop":True, **exact, "jsonOmitted":True, "hiddenAncestor":True, "noRender":True},
    ])
    assert json.dumps(actual,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":actual,"indexedDrawLayerMask":True,"unsignedHighAndZero":True,
            "stableNodeAttachmentAndResources":True,"atomicDenials":True,
            "invalidJsRawCalls":0,"retainedOldReferenceExact":True,"noRender":True}


def check_packed_authored_cameras(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r83-authored-cameras.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "e76d259fd685c1205a606239393266c87d69ad02fe2ea4474b736d7779284172"
    assert witness["installedFixtureSha256"] == "cfa173d8b322c9610a4fcf79551d388737ab081a5f7c3ee08dcbf7c4e5ffdd35"
    rows = [json.loads(line.removeprefix("# R83_CAM_WEB ")) for line in lines
            if line.startswith("# R83_CAM_WEB ")]
    expected = [
        {"case":"healthy-scene","selected":4,"excluded":1,"frameExact":True,"activeCamera":True,
         "ordinaryExport":True,"baseNotAssets":True,
         "wire":{"bytes":731,"sha256":"81689579d69564cf33539419c82254ca377e8fc0bd54da9d57e0a5bb7ad66146"},
         "glb":{"bytes":752,"sha256":"d68758564b4170276eeec0318222b465b3ea8a70f2029e0f24c9bb2ea3f181e6"}},
        {"case":"healthy-load","resolverCalls":0,"obj":True,"selected":4},
        {"case":"packet","bytes":242,"rawExact":True,"owned":True,"frameExact":True,"stateExact":True,"mockZeroDistinct":True},
        {"case":"lifetime","twins":True,"reparent":True,"duplicateUnbound":True,"retiredNull":True,
         "replacementNotRebound":True,"stale":True,"sceneReplaced":True},
        {"case":"names","nameBytes":25,"bom":True,"nul":True,"emptyDistinct":True,"signedZero":True,"resolverCalls":0},
        {"case":"denials","invalidCaps":9,"coercions":0,"nativeCaps":2,"badPackets":21,"stateExact":True},
        {"case":"retention","recordBoundary":True,"combinedBoundary":True,"nameBoundary":True,"legacyLoadValid":True},
        {"case":"empty-disposed","empty":True,"cap":True,"disposedRawCalls":0},
    ]
    assert json.dumps(rows, sort_keys=True, separators=(",",":")) == json.dumps(expected, sort_keys=True, separators=(",",":"))
    packets = [json.loads(line.removeprefix("# R83_CAM_WEB_PACKET ")) for line in lines
               if line.startswith("# R83_CAM_WEB_PACKET ")]
    assert len(packets) == 1
    packet = packets[0]
    assert set(packet) == {"rawIds","wrapperIds","rawHex","mockZero","zeroIds","zeroHex"}
    assert packet["mockZero"] is True and packet["zeroIds"] == [0, *packet["wrapperIds"][1:]]
    def literal(ids):
        assert len(ids) == 5 and ids[4] is None and len(set(ids[:4])) == 4
        assert all(type(i) is int and 0 <= i <= 0xffffffff for i in ids[:4])
        definitions = [([0,7,0,9],[.75,.25,1.5,16]),([1,1,9,9],[2,1,0,20]),
                       ([0,0,18,0],[1,.5,0,0]),([1,1,18,0],[-2,1,-0.,12])]
        return (struct.pack("<4I",1,4,5,18)
                + b"".join(struct.pack("<4I4f", *head, *values) for head, values in definitions)
                + b"".join(struct.pack("<4I", node, camera, int(i is not None), 0 if i is None else i)
                           for node, camera, i in zip([1,2,3,4,5], [0,0,1,2,0], ids))
                + b"duplicateduplicate")
    assert len(literal(packet["wrapperIds"])) == 242
    assert bytes.fromhex(packet["rawHex"]) == literal(packet["rawIds"])
    assert bytes.fromhex(packet["zeroHex"]) == literal(packet["zeroIds"])
    return {**witness,"cases":rows,"packet":packet,"authoredMetadataOnly":True,
            "sourceBindingGenerationChecked":True,"queryCap":2097152,"recordCap":16384,
            "nameByteCap":1048576,"baseNotAssets":True,"retainedOldReferenceExact":True}


def check_packed_camera_view_matrices(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r84-camera-view-matrices.test.mjs", 8, PACKED_RAW_IMPORTS)
    assert witness["sourceFixtureSha256"] == "c20db875332d0927b4ffaffe3675ba6920d0165511863f5abf8339e4bef85c6f"
    assert witness["installedFixtureSha256"] == "cc3c86eecc9afcd47f3849c99bacd7e3a4c333380e11cce663f2fa2b273e196f"
    rows = [json.loads(line.removeprefix("# R84_VIEW_MATRIX ")) for line in lines
            if line.startswith("# R84_VIEW_MATRIX ")]
    # Complete analytic old 96x72 and 144x72 RGBA controls, retained by both
    # entries. The new matrices are not framebuffer or tiled-render output.
    gold = dict(
        initial=dict(bytes=27648,sha256="f567ef966b721e38ad56298dbf38bab39d7344a50b8429ad31a5927257f63540"),
        wide=dict(bytes=41472,sha256="817192ad0d78da0c1b3b609739904de16be184c05c50cb93be543a44123e8304"),
        rows=5,
    )
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = dict(entry=entry,gold=gold)
        expected.extend([
            {**common,"case":"control","legacyRows":5,"existingRays":True,"existingInverse":True,
             "rawPicks":True,"completeRgba":True,"glbJsonExact":True,"noRenderQuery":True},
            {**common,"case":"perspective","rows":3,"fullCropExact":True,"rawPacketFloats":48,
             "threeOwnedArrays":True,"nearFar":True,"rolled":True,"resize":True,
             "completeRgba":True,"noRenderQuery":True},
            {**common,"case":"ortho","rows":2,"asymmetric":True,"crop":True,"depthRowsExact":True,
             "fullResizeExact":True,"threeOwnedArrays":True,"completeRgba":True,"noRenderQuery":True},
            {**common,"case":"denials","invalidJs":53,"invalidJsRawCalls":0,"coercions":0,
             "readEachOnce":True,"invalidBounds":7,"legalEdgeRegions":2,"malformedPackets":10,
             "foreignOffsetOwned":True,"signedZero":True,"metadataReads":0,"disposedRawCalls":0,
             "reentrantLaterReads":0,"representationDenial":True,"atomic":True,"completeRgba":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"fullAndCroppedCameraViewMatrices":True,"rawPacketFloats":48,
            "threeOwnedColumnMajorFloat32Matrices":True,"topLeftPhysicalPixels":True,
            "webGpuDepthPreserved":True,"invalidJsRawCalls":0,"retainedOldReferenceExact":True,
            "noRenderQuery":True}


def check_packed_obj_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r84-obj-export.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "11e3be091dea2d97b7dc1ed03e3c63ea82f2bee9fb807c4950b76f8fb19e6ac7"
    assert witness["installedFixtureSha256"] == "aea77e951d2edfb4f6187efb28ad2101869d653c8359c22bd40d01e40f2f1805"
    rows = [json.loads(line.removeprefix("# R84_OBJ_WEB ")) for line in lines
            if line.startswith("# R84_OBJ_WEB ")]
    # Independent literal OBJ bytes/caps and exact admitted old full PLY/STL,
    # frame and GLB controls from both CPU-capable source and installed entries.
    gold = {
        "capped": {"bytes": 8388608, "sha256": "1278a40975056daa9a55e63cef91ef6b94a23c64d914ebb25977c08fa72b092e"},
        "edited": {"bytes": 156, "sha256": "21ac028d6356e28787ef3029d9c1999041e615a453ac89bc3734400bb831daae"},
        "glb": "7fdb6d0d4c13651c3d58fdd147d865a858671a6b6d6281a49112e465d44f424c",
        "glbBytes": 1536,
        "lines": {"bytes": 120, "sha256": "8023c286536f863d9b5974d695d49c4f8cb0e60560a04c87aa7385b7dcbed8c2"},
        "over": {"bytes": 8388609, "sha256": "13c8c85984a0226645d9ef465f7bf2012aa85c0753cec67b62293fbb10111f5c"},
        "ply": "52818b2d240844f221668b21457737e5546f5eb11dade8960541764f3870a3a7",
        "points": {"bytes": 54, "sha256": "2817893374ea6a6697ac0ab7a7a002ffdc3b2a204922661cab3b2a3ce0a5ee99"},
        "rgba": "7908f5afd70914495af26890b6c21970385531b633eaaa533e9668add57e4fc2",
        "rgbaBytes": 20480,
        "stl": "17c9ceca82b41eb49328aeffd0a41f6fbd503c333844b3915165cb2fc32e7f2b",
        "triangles": {"bytes": 156, "sha256": "7570c92f3fd98359c83f8d2cca397b655d49de39feb2628daf10239f5f488c35"},
    }
    wire = {
        "triangles": (
            "2320547269612e72730a762030203020300a762032203020300a762030203120300a76203320"
            "3320300a7674203020302e37350a7674203120302e350a767420302e3520300a767420302e32"
            "3520310a766e2030203020310a766e2030203020310a766e2030203020310a766e2030203020"
            "310a6620312f312f3120322f322f3220332f332f330a6620332f332f3320322f322f3220312f"
            "312f310a"
        ),
        "lines": (
            "2320547269612e72730a762030203020300a762032203020300a762030203120300a76203320"
            "3320300a7674203020302e37350a7674203120302e350a767420302e3520300a767420302e32"
            "3520310a6c20312f3120322f320a6c20322f3220312f310a6c20322f3220332f330a6c20322f"
            "3220332f330a"
        ),
        "points": (
            "2320547269612e72730a762030203020300a762032203020300a762030203120300a76203320"
            "3320300a7020330a7020310a7020330a"
        ),
        "edited": (
            "2320547269612e72730a762030203020300a762033203020300a762030203120300a76203320"
            "3320300a7674203020302e37350a7674203120302e350a767420302e3520300a767420302e32"
            "3520310a766e2030203020310a766e2030203020310a766e2030203020310a766e2030203020"
            "310a6620312f312f3120322f322f3220332f332f330a6620332f332f3320322f322f3220312f"
            "312f310a"
        ),
    }
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = {"entry": entry, "gold": gold}
        expected.extend([
            {**common, "case": "healthy", "existingPlyStl": True,
             "threeTopology": True, "range": True, "cloneIndependent": True},
            {**common, "case": "owned", "allTopology": 3, "opaqueRgb": 3,
             "exactLocal": True, "rawExact": True, "independent": True,
             "rangeExact": True, "retiredCopy": True, "noRender": True, "wire": wire},
            {**common, "case": "caps", "vertices": 250000, "indices": 750000,
             "sixDigit": 388598, "fiveDigit": 361402, "exactCap": 8388608,
             "oneOver": 8388609, "vertexOver": 250001, "indexOver": 750001,
             "unchanged": True},
            {**common, "case": "denials", "invalidJs": 13, "coercions": 0,
             "disposalRawCalls": 0, "lossy": 9, "staleOrUnknown": 2,
             "rawDenials": 3, "unchanged": True, "noIdConsumed": True},
        ])
    assert json.dumps(rows, sort_keys=True, separators=(",", ":")) == json.dumps(expected, sort_keys=True, separators=(",", ":"))
    return {**witness, "cases": rows, "ownedLocalUtf8Obj": True, "completeFileCap": 8388608,
            "storedVertexCap": 250000, "indexItemCap": 750000, "noMutation": True,
            "invalidJsAndDisposedRawCalls": 0, "retainedOldReferenceExact": True}


def check_packed_draw_surface(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r85-draw-surface.test.mjs", 8, PACKED_RAW_IMPORTS)
    assert witness["sourceFixtureSha256"] == "b938de9899e1036a73eb653f41e127f4f0a87d965a2d789d730474883fecb29d"
    assert witness["installedFixtureSha256"] == "2ea3373550f9c841e5a063255211f45fc6d2c0020e13e0f321a77e933914781d"
    rows = [json.loads(line.removeprefix("# R85_DRAW_SURFACE ")) for line in lines
            if line.startswith("# R85_DRAW_SURFACE ")]
    # Literal independent retained full-frame, original index buffer and
    # analytic posed-triangle controls from the admitted old proof.
    gold = dict(
        rgba=dict(bytes=27648,sha256="f567ef966b721e38ad56298dbf38bab39d7344a50b8429ad31a5927257f63540"),
        oldHitCounts=[3,3,3,3,1,0,2],
        frontIndices=[5,3,4,2,0,1],backIndices=[1,2,0],interiorABC=[.625,.25,.125],
    )
    expected = []
    for entry in ("CPU", "GPU-capable CPU"):
        common = dict(entry=entry,gold=gold)
        expected.extend([
            {**common,"case":"control","oldRaw9":True,"nearestPerDraw":True,"tieDrawOrder":True,
             "edgeVertex":True,"offCamera":True,"closedRay":True,"activeLayers":True,
             "reflectedNonuniform":True,"legacyPicks":True,"completeRgba":True,"noRenderQuery":True},
            {**common,"case":"surface","rawPacket15":True,"oldRaw9FirstWordsExact":True,
             "originalTriplet":True,"analyticWeights":True,"nearestPerDraw":True,
             "tieDrawOrder":True,"edgeVertex":True,"offCamera":True,"closedRay":True,
             "owned":True,"completeRgba":True,"noRenderQuery":True},
            {**common,"case":"transforms","reflectedNonuniform":True,"parentTransform":True,
             "bothProjections":True,"activeLayers":True,"hiddenAncestor":True,"sourceTriplet":True,
             "analyticWeights":True,"oldRaw9FirstWordsExact":True,"completeRgba":True,"noRenderQuery":True},
            {**common,"case":"denials","invalidJs":24,"invalidJsRawCalls":0,"coercions":0,
             "readOnce":True,"nativeOrWebDenials":3,"rawDenials":4,"maxInclusive":True,
             "reentrantLaterReads":0,"disposedRawCalls":0,"malformedPackets":25,"foreignOffsetOwned":True,
             "signedZero":True,"metadataReads":0,"atomic":True,"completeRgba":True},
        ])
    assert json.dumps(rows,sort_keys=True,separators=(",",":")) == json.dumps(expected,sort_keys=True,separators=(",",":"))
    return {**witness,"cases":rows,"nearestAuthoredTrianglePerRetainedDraw":True,"rawPacketWords":15,
            "oldRaw9FirstWordsExact":True,"originalIndexedVertices":True,"posedBarycentricWeights":True,
            "ownedTuples":True,"maxRetainedDraws":4096,"invalidJsRawCalls":0,
            "retainedOldReferenceExact":True,"noRenderQuery":True}


def check_packed_obj_crossing(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r85-obj-crossing.test.mjs", 4, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "f2cd35fff83af6039b2a5e7e02052b662eabd242ed7933f4d31230b9d59d7bc3"
    assert witness["installedFixtureSha256"] == "45f61b82e2aa67b0b560faa453d7847e2624ca0749d1f71d2d5c8b6eebc29a8d"
    # Replay the immutable independent test-only classifier on canonical
    # installed TAP and complete raw markers; no guessed new output.
    source = (ROOT / "scripts/verify-r85-obj-crossing.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "98cb0a27f8ff5ccd445b438f0d62d78312c396ddb63bd9d1761d8555d1d8804c"
    guard = {"__name__": "r85_obj_crossing_packed_guard"}
    exec(compile(source, "verify-r85-obj-crossing.py", "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected")
    rows = observed["markers"]
    assert len(rows) == 6 and len(observed["healthy"]) == 2
    # Literal digest of complete healthy rows and per-denial retained state,
    # independently admitted from actual R85 V1 source AND installed package.
    def digest(v):
        return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert digest(rows[:2]) == "a0eca7f7f8c9df275fc3a5f544ed5e8bfb43c7ee5f22fdd7063d6aa34e6c9a77"
    assert [(row["case"], digest({k: row[k] for k in ("case", "wire", "before", "rgba")}))
            for row in rows[2:]] == [
        ("wrapper-plain", "6e423f31d9fbcbbf56df6ad6796273b0804d2e58c6b0b284b7d6cc069f01461b"),
        ("wrapper-late", "a382c159d540f19ace326cfe76891c0d2af9f831114fd1d5d9a62723f89650e9"),
        ("raw-plain", "ec47c3293e00bfb4dcae01edd4245c76df649889c49836afd15552c98d08485c"),
        ("raw-late", "672614475590cb9282ec4e45b99b42614b33435e8069e037945b97ed42eca53a"),
    ]
    return {**witness, "cases": rows, "nativeProperCrossingRejection": True,
            "physicalDiagnosticLines": [6, 20], "priorHealthyAndRetainedStateExact": True,
            "atomicRawAndWrapper": True, "assetOnly": True, "noNewAbiOrTypeFixture": True}

def check_packed_closest_surface_point(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r86-closest-surface.test.mjs", 8, PACKED_RAW_IMPORTS)
    assert witness["sourceFixtureSha256"] == "c541dada8507d8f4ead992f5ed110016ef522212a39db2dda2017a349f072866"
    assert witness["installedFixtureSha256"] == "707d3b6fcf251ef450c2479461ed259589d9b8e27b1ec5c3b28be7a9ebf3b1d7"
    source = (ROOT / "scripts/verify-r86-closest-surface.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "71281dab3b56f92306cc3f6a599cd0c97da20f1084e3a66a1d6eaa15e342b3bf"
    guard = {"__name__": "r86_closest_surface_packed_guard"}
    exec(compile(source, "verify-r86-closest-surface.py", "exec"), guard)
    # The immutable guard's old expected rows are independently pinned by the
    # exact complete old actual source and installed case/healthy digests.
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    red_rows = guard["cases"]("red")
    controls = [row for row in red_rows if row["case"] == "control"]
    assert digest(red_rows) == "30ef4a76772f6ca2075019d76c711d26821b331229455e344c22aa70f9d7cf17"
    assert digest(controls) == "233d4d9a23685aa7f998259c3db5e58068d6fda2b4a34ebd067a818c0e982474"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "233d4d9a23685aa7f998259c3db5e58068d6fda2b4a34ebd067a818c0e982474"
    return {**witness, "cases": observed["witnesses"], "rawPacketWords": 11,
            "originalIndexedVertices": True, "explicitAffineWorldMetric": True,
            "localMetric": True, "inclusiveCutoff": True, "maxTriangleOccurrences": 250000,
            "ownedTuples": True, "ordinaryStaticOnly": True, "invalidJsRawCalls": 0,
            "retainedOldReferenceExact": True, "noRenderQuery": True}


def check_packed_model_animation_actions(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r87-model-actions.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "9964c65c56c9a3b6e9453d457818a39cca6c6e245b01ef4fc03069da70221e51"
    assert witness["installedFixtureSha256"] == "ea91ba952fa48f5e03b41507a2a1d1ca597c11c8f070a91db2cc41d7f1f7de93"
    source = (ROOT / "scripts/verify-r87-model-actions.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "81d07230ea98db0d98b067cd079640c65f869df1106bc75801895362f2eddd08"
    guard = {"__name__": "r87_model_actions_packed_guard"}
    exec(compile(source, "verify-r87-model-actions.py", "exec"), guard)

    # Exact complete old actual source AND installed packet controls.
    # JSON.stringify represents signed zero as the integer 0; the actual
    # native and JS signed-zero assertions remain separate true markers.
    red_rows = guard["cases"]("red")
    paused = next(row for row in red_rows[0]["rows"] if row["name"] == "paused")
    assert struct.pack(">d", paused["primary"][2]) == bytes.fromhex("8000000000000000")
    paused["primary"][2] = 0
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert digest(red_rows) == "fa6d53f4ce328bbbeef6153003edfa9f4fc04c29e00e49dff807a40d55687375"
    assert digest(red_rows[:2]) == "ad7b2d51879fa62f271b345fd5afc74d4428b4e450bb9e82afc21332bc921508"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=red_rows[:2], witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "ad7b2d51879fa62f271b345fd5afc74d4428b4e450bb9e82afc21332bc921508"
    return {**witness, "cases": observed["witnesses"], "rawPacketWords": 10,
            "explicitMaxActions": 4096, "assetEntryOnly": True,
            "storedFadeWeightsNotEffectiveInfluence": True,
            "retainedActionOrder": True, "ownedRecords": True,
            "nativeClockAndFoldedSample": True, "oldPrimaryGettersExact": True,
            "invalidJsRawCalls": 0, "retainedOldReferenceExact": True,
            "noRenderOrClockAdvance": True}


def check_packed_tangent_regeneration(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r88-tangent-regeneration.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "599b28a279e36d3584f62eaf0cb3be81ac8e180c1ccce7bbb4a8d5d0fa3883c7"
    assert witness["installedFixtureSha256"] == "594e452d57e2bf09ab329d21c6e0948f23bb4dcb7e680339e8ee00888edcceb6"
    source = (ROOT / "scripts/verify-r88-tangent-regeneration.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "09a2bfdeb5ac529668fd32dda6306d6373137640f26ac21a672fe462d376ae76"
    guard = {"__name__": "r88_tangent_regeneration_packed_guard"}
    exec(compile(source, "verify-r88-tangent-regeneration.py", "exec"), guard)
    # Exact full old actual source and installed raw marker inventories were
    # independently admitted; retain both healthy rows on the new package.
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    red_rows = guard["cases"]("red")
    controls = [row for row in red_rows if row["case"] == "control"]
    assert digest(red_rows) == "08cb955e0a9bf59321772e7b4f02ce104697aac3ceaffab1aec7bf993783c0b7"
    assert digest(controls) == "93f0d69853bf8b326b943bc68579dda1e54112a20b9b5a343643dccf52a24545"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "93f0d69853bf8b326b943bc68579dda1e54112a20b9b5a343643dccf52a24545"
    return {**witness, "cases": observed["witnesses"], "sameGeometryId": True,
            "storedStaticTangentsOnly": True, "completeDestinationPayloadCap": 67108864,
            "storedVertexCap": 250000, "indexOccurrenceCap": 750000,
            "preservesOtherStreamsAndNormalPolicy": True, "exactNoOpAllocation": True,
            "independentOwnedSnapshots": True, "invalidJsRawCalls": 0,
            "retainedOldReferenceExact": True, "noRenderOrPose": True}


def check_packed_visibility_snapshot(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r89-visibility-snapshot.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "3accb419498130d0cbc05d2ba1a9a3f26144e3663ac8a1b1f877280e5c87534f"
    assert witness["installedFixtureSha256"] == "ef17bea85f7e34ef38efedb11edd6b0ce02474e8c526526f21bfce528b477b7a"
    source = (ROOT / "scripts/verify-r89-visibility-snapshot.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "2bd786faed10df88650a1793760ac170d46f4bbcebe9e826d55fc480a21838b6"
    guard = {"__name__": "r89_visibility_snapshot_packed_guard"}
    exec(compile(source, "verify-r89-visibility-snapshot.py", "exec"), guard)
    # Exact old actual source and installed raw observations; preserve both
    # healthy controls and independently check all eight new actual rows.
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    red_rows = guard["cases"]("red")
    controls = [row for row in red_rows if row["case"] == "control"]
    assert digest(red_rows) == "35cf4b5fee604bc8d2d37753fefacfa0ea239e1c0fbc76b6c097f8ad89c0439e"
    assert digest(controls) == "acecc772d5a00313feb76f057e0f18d6257e083cc3485f7c764577cc6c423add"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "acecc772d5a00313feb76f057e0f18d6257e083cc3485f7c764577cc6c423add"
    return {**witness, "cases": observed["witnesses"], "rawPacketWords": 5,
            "explicitMaxVisited": 16384, "externalAncestorsCounted": True,
            "authoredPreorder": True, "hiddenDescendantsIncluded": True,
            "noMatrixOrRenderEvaluation": True, "ownedRecords": True,
            "fullUint32Ids": True, "invalidJsRawCalls": 0,
            "retainedOldReferenceExact": True}



def check_packed_texture_metadata(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r90-texture-metadata.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "5e6ac264fee6296e557b3d95137a1e4f3e7e3b05bb620362afcd9ef43f985f58"
    assert witness["installedFixtureSha256"] == "0652976cb396db51ef5f0008fd5efb29d4857e5a8353d4d2d2110bf1190050d5"
    source = (ROOT / "scripts/verify-r90-texture-metadata.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "80b1b1efcbcf54363c99619c32184d8977c0a16ef9b63b3ca5a26403f45485b1"
    guard = {"__name__": "r90_texture_metadata_packed_guard"}
    exec(compile(source, "verify-r90-texture-metadata.py", "exec"), guard)
    # The previously admitted old source/installed raw markers are exact. The
    # historical installed test used a different explicit import route; this
    # canonical package witness has its own exact inverse and hash above.
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    red_rows = guard["expected_cases"]("red")
    controls = [row for row in red_rows if row["case"] == "control"]
    assert digest(red_rows) == "7256d102e0b2c9e5804dc16e464f864ddc4f98a24c7da8d2519c072d9c1510ed"
    assert digest(controls) == "dadc377cb8c6990277e94a317ec3929e952235d79bacd9396d29cc0d3482d6a6"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "dadc377cb8c6990277e94a317ec3929e952235d79bacd9396d29cc0d3482d6a6"
    return {**witness, "cases": observed["witnesses"], "rawPacketWords": 12,
            "ownedMetadataRecord": True, "oneRawCallPerQuery": True,
            "legacyPixelOrSizeCalls": 0, "invalidJsRawCalls": 0,
            "retainedOldReferenceExact": True, "storedTextureOnly": True,
            "noRenderOrDeviceReadbackClaim": True}


def check_packed_part_bindings(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r91-part-bindings.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "990829fe1bc39672f880e99d82df6bb7189892b844808225e6e7a4fa167763a9"
    assert witness["installedFixtureSha256"] == "a63f12af9f50011977685939deaab66d4fd95e594a41f5d15e2ae45e6dc2fb74"
    source = (ROOT / "scripts/verify-r91-part-bindings.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "4afa0e936b5386b3d77e7deae60c5b0558fd8e4344a1b438a0fc627f959b18a6"
    guard = {"__name__": "r91_part_bindings_packed_guard"}
    exec(compile(source, "verify-r91-part-bindings.py", "exec"), guard)
    # Exact admitted old source and installed marker rows preserve the previous
    # parallel getters, rendered pixels and both independently retained controls.
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    red_rows = guard["expected_cases"]("red")
    controls = [row for row in red_rows if row["case"] == "control"]
    assert digest(red_rows) == "a5273aa42faea5360da9e50ce02d9035f0ab69dc8c4c0290f651900aa23d816b"
    assert digest(controls) == "07ecd4e598849ac4834c0abab164a9a1f3c3c0f5fa7f030b420084d320890e4f"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "07ecd4e598849ac4834c0abab164a9a1f3c3c0f5fa7f030b420084d320890e4f"
    return {**witness, "cases": observed["witnesses"], "rawPacketWords": 4,
            "explicitMaxParts": 4096, "explicitMaxResources": 65536,
            "ownedRecords": True, "hiddenAndZeroMaskIncluded": True,
            "oneRawCallPerQuery": True, "invalidJsRawCalls": 0,
            "retainedOldReferenceExact": True, "noRenderOrPose": True}


def check_packed_part_replacement(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r92-part-replacement.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "30d9e5ffa319af98f26817eb61dcf717dd349833f864cc8844132ff63f471351"
    assert witness["installedFixtureSha256"] == "5e253e11d32c35c0a10dd9b7c9e204f98665559b4cd3f174b3644ebbe0c3b229"
    source = (ROOT / "scripts/verify-r92-part-replacement.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "393dd99ebc8d246bc62bf6892650338f037ba8649841b3d6636866c8b5dff27c"
    guard = {"__name__": "r92_part_replacement_packed_guard"}
    exec(compile(source, "verify-r92-part-replacement.py", "exec"), guard)
    # Original actual old source/installed rows agree; neither previous
    # sequential partial mutation nor whole-node collapse is relabelled atomic.
    def digest(values):
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    red_rows = guard["expected_cases"]("red")
    controls = [row for row in red_rows if row["case"] == "control"]
    assert digest(red_rows) == "47666ac1125c97ab0e7f6fa1d048ad0cf2a385da8a1202801d14a8d1b8ac4fb7"
    assert digest(controls) == "ffc9a303ac8e73cc7f02548f97698f7cdbcaa07fca79d03d75ab104c42df92f1"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=red_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert digest(observed["controls"]) == "ffc9a303ac8e73cc7f02548f97698f7cdbcaa07fca79d03d75ab104c42df92f1"
    assert digest(observed["witnesses"]) == "57b83102fff8e657b87ec86736e89b4a4fe15670cd6186db0da327797c019d0c"
    return {**witness, "cases": observed["witnesses"], "explicitMaxParts": 4096,
            "atomicSelectedTuple": True, "oneRawCallPerEdit": True,
            "invalidJsRawCalls": 0, "priorSnapshotOwned": True,
            "retainedOldReferenceExact": True, "noRenderOrResourceTransfer": True}


def pcd_export_marker_rows(lines, *, tap):
    """Decode only exact PCD healthy reporter fragments; preserve complete literal rows."""
    comment = "# " if tap else ""
    tag = comment + "R89_PCD_EXPORT_WEB "
    maximum = len(comment) + 65536
    tail_pattern = re.compile(r'[0-9a-f]+","glb":"[0-9a-f]+"}')
    def unique(items):
        value = {}
        for key, field in items:
            assert key not in value
            value[key] = field
        return value
    def decode(text):
        return json.loads(text, object_pairs_hook=unique,
                          parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    texts, rows, split_entries = [], [], []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(tag):
            text = line[len(tag):]
            assert len(text) <= 100000
            try:
                row = decode(text)
            except json.JSONDecodeError:
                # Genuine old TAP output divided each of two ~70 KiB healthy
                # comments at its exact 65536-byte payload boundary. The spec
                # reporter may emit complete lines or the same raw fragment
                # without its TAP comment prefix. Do not discard arbitrary text.
                assert len(line.encode()) == maximum and '"case":"healthy"' in text
                assert text.count('"frame":"') == 1 and ',"glb":"' not in text
                fragment = text.split('"frame":"',1)[1]
                assert 0 < len(fragment) < 61440 and re.fullmatch("[0-9a-f]+",fragment)
                i += 1
                assert i < len(lines) and lines[i].startswith(comment)
                tail = lines[i][len(comment):]
                assert 0 < len(tail) < 65536 and tail_pattern.fullmatch(tail)
                text += tail
                row = decode(text)
                assert row["case"] == "healthy" and len(row["frame"]) == 61440
                split_entries.append(row["entry"])
            texts.append(text)
            rows.append(row)
        elif line.startswith(comment):
            assert not tail_pattern.fullmatch(line[len(comment):]), "orphan PCD reporter continuation"
        i += 1
    assert split_entries in ([], ["CPU","GPU-capable CPU"])
    assert len(rows) == 8
    return texts, rows


def check_packed_pcd_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r89-pcd-export.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "b40c1bd02b428f917ebacd670bdf0fe1767a1dddbf614a5352ab973d914f97d8"
    assert witness["installedFixtureSha256"] == "185483461fd5c8e9ff6021742490ab6715d923829ac02e2ab0bc505aedaa2006"
    texts, rows = pcd_export_marker_rows(lines,tap=True)
    gold = {
        "colored":{"bytes":297,"sha256":"c3023ddd23f641b3aa8c3eb3f5bc9efd7d5f94976ff4a4576262f87c577a13e8"},
        "plain":{"bytes":271,"sha256":"50c2da6011ab48bd95ecc66e081045c158053fbb53e253d40c4a7595e81af1d0"},
        "edited":{"bytes":297,"sha256":"3f0629b32401337d70ad66bb2aab6545eb693659cac3bc08cefe79ba492d0fa0"},
        "lattice":{"bytes":7357,"sha256":"db3e886c2beb1f7fb717fd407668670dd14228d3fffdf3754558793fbb02558b"},
        "compressedInput":{"bytes":320,"sha256":"402d02d07ab54b8e3b741d1f9a619216aed79444193defd65644e0caea08a851"},
    }
    # Exact complete old actual source and installed healthy control bytes,
    # independently preserved in the R89 old proof (not derived from writer).
    control = {
        "frame":{"bytes":30720,"sha256":"a5f53b9a341afdc6ef190cc37ea1d6df8e6ddfdaacae232f82d71144f10551a6"},
        "glb":{"bytes":1684,"sha256":"94a1605cd9c0326f5fa53f7cb6816e7071720d9e2851afb2dbbb00174ce3c4f4"},
        "packet":{"bytes":228,"sha256":"c7c3d9a235e9a3d2f0d1db289ebb0b7d33dd1935257d1b1f8b6815fc05958ee1"},
        "ply":{"bytes":492,"sha256":"2a0f0fe09cc1b665bcf8dc85b05b5be6a23384d85df78a9c74e92e0fb7cae771"},
        "obj":{"bytes":207,"sha256":"55738d676f4f312c62b9a77dd90308dd42260ecda70ade5d628afae011869a73"},
    }
    def pair(value):
        assert len(value) % 2 == 0 and re.fullmatch("[0-9a-f]*",value)
        b = bytes.fromhex(value)
        return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    exact = lambda a,b: json.dumps(a,sort_keys=True,separators=(",",":")) == json.dumps(b,sort_keys=True,separators=(",",":"))
    for i, entry in enumerate(("CPU","GPU-capable CPU")):
        healthy, owned, caps, denials = rows[i*4:i*4+4]
        common = {"entry":entry,"gold":gold,"control":control}
        assert exact(healthy,{**common,"case":"healthy","rawEqual":True,
                           "cloneExact":True,"stlDenied":True,
                           "wire":healthy["wire"],**{k:healthy[k] for k in control}})
        assert {k:pair(healthy[k]) for k in control} == control
        assert {k:pair(v) for k,v in healthy["wire"].items()} == {
            "colored":gold["colored"],"plain":gold["plain"],"compressed":gold["compressedInput"]}
        assert exact(owned,{**common,"case":"owned","wire":owned["wire"],"owned":True,
                         "immutable":True,"rawExact":True,"clone":True,"reopened":True,"retiredCopy":True})
        assert {k:pair(v) for k,v in owned["wire"].items()} == {"colored":gold["colored"],"edited":gold["edited"]}
        assert exact(caps,{**common,"case":"caps","plain":caps["plain"],"lattice":caps["lattice"],
                        "latticeEntries":256,"exactCaps":3,"oneUnder":3,"rawExact":True,"unchanged":True})
        assert pair(caps["plain"]) == gold["plain"] and pair(caps["lattice"]) == gold["lattice"]
        assert exact(denials,{**common,"case":"denials","lossy":11,"invalidJs":14,"coercions":0,
                           "rawCalls":0,"stale":2,"rawDenials":3,"unchanged":True,"noIdConsumed":True})
    return {**witness,"gold":gold,"control":control,"markers":rows,
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "markerRowsSha256":hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()}


def check_packed_ply_connectivity(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r91-ply-connectivity.test.mjs", 6, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "b5e736f4979851226c434d079569a6725168c75810fb5aba330be46ae69ef0f5"
    assert witness["installedFixtureSha256"] == "8f6c5188ae69fc3840dfb87d835ade7ba34aa53af25ee668fa995e96ed5ceb4c"
    # Reparse the exact frozen independent test-only classifier on the actual
    # canonical installed package. No new ABI or TypeScript fixture is needed.
    source = (ROOT / "scripts/verify-r91-ply-connectivity.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "3bb4e582b8627a1959e23d80b8ecb96c93f853b5914e351410a0f6a0b69d9744"
    guard = {"__name__": "r91_ply_connectivity_packed_guard"}
    exec(compile(source, "verify-r91-ply-connectivity.py", "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 84 and observed["passed"] == 6 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Independently admitted old actual source/installed rows: exact retained
    # geometry/typed denials and all seed frame/GLB/scene bytes, plus every
    # desired authored wire. Only the scoped rejection/atomicity changes.
    assert digest([x for x in rows if x["case"] in ("healthy","retained-denial","control")]) == "628ac697fecdb9d9d01492778fcdbadb6c0121deff1169487f3d0b786f1fa611"
    assert digest([{k:x[k] for k in ("entry","route","packet","frame","glb","scene")}
                   for x in rows if x["case"] == "terminal"]) == "755cbbaa062f5530921f6c9aca25ac56f1730ff5002d028955fe91dac3bf6433"
    assert digest([{k:x[k] for k in ("entry","route","name","wire")}
                   for x in rows if x["case"] == "desired"]) == "99ffa79b8eaceae54a524d38a79b53456e3d8ac0acc41a9e14ac6f18098055ee"
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "all84Exact":True,"actualRetainedOldExact":True,"desiredTypedDenials":56,
            "atomicNoIdConsumed":True,"bothCpuCapableEntries":True,
            "noNewAbiOrTypeFixture":True}

def check_packed_stl_magics_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r92-stl-magics-export.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "a3dfc1d075ebeee9f3f55be82b57e381277de8308fed91433c3336ba52b31c75"
    assert witness["installedFixtureSha256"] == "cc9421074f517eaedd8202d2b5a4f67f2859717c56bc670c0bff72b1354ff79d"
    source = (ROOT / "scripts/verify-r92-stl-magics-export.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "b5daaa2472dfa3cf39184628a71f299a05b5434f028401623fbc03d6500dc837"
    guard = {"__name__": "r92_stl_magics_packed_guard"}
    exec(compile(source, "verify-r92-stl-magics-export.py", "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 8 and observed["passed"] == 8 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Literal complete R92 V2 old actual source and installed healthy control
    # bytes, plus all pre-existing frame/GLB/packet/PLY fingerprints in each
    # scope. The new owned writer may not alter these existing observations.
    assert digest([x for x in rows if x["case"] == "healthy"]) == "d3ed7b80ab06243a89892b0bef509e1b7bd00b3f5cb3538c953b600bc40cd052"
    assert digest([{k:x[k] for k in ("entry","gold","control")} for x in rows]) == "ca8393181f61d8c9371051bd1b1119a66611f7fcf03018aa7755370e6aac0de6"
    texts = [line.removeprefix("# R92_STL_MAGICS_WEB ") for line in lines
             if line.startswith("# R92_STL_MAGICS_WEB ")]
    assert len(texts) == 8
    return {**witness, "gold":rows[0]["gold"], "control":rows[0]["control"],
            "markers":rows, "markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "retainedOldReferenceExact":True, "bothCpuCapableEntries":True,
            "ownedLocalMagicsBinaryStl":True, "noCoercionOrIdConsumption":True,
            "explicitFileByteBudget":8388608, "storedVertexLimit":250000,
            "noOtherColorConventionOrRendererParity":True}


def check_packed_color_range(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r93-color-range.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "e97c2e6f7554fb04100dc7aaf31b8df5c15c89a51261b9e6e30cc50c0497d03d"
    assert witness["installedFixtureSha256"] == "2ac14f4434abc70a13807a381aaea1195f31d3bf35d9df573370e754b7ad40e0"
    source = (ROOT / "scripts/verify-r93-color-range.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "8173badbadda60fc06cc9c6f157c29ee48dc6a4d7793a43505898fc1264d11b5"
    guard = {"__name__": "r93_color_range_packed_guard"}
    exec(compile(source, "verify-r93-color-range.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    texts = [line.removeprefix("# R93_COLOR_RANGE_WEB ") for line in lines
             if line.startswith("# R93_COLOR_RANGE_WEB ")]
    assert len(texts) == 8
    rows = [guard["L"](text) for text in texts]
    controls = [row for row in rows if row["case"] == "control"]
    # Both complete independently observed old controls are pinned from the
    # actual R93 old source and installed raw evidence, not the new editor.
    assert digest(controls) == "6861eba0490fd19967370da52be9b3b4d9bdad211b2cbfc953e2caa5ade774f6"
    prior_rows = []
    for row in controls:
        prior_rows.append(row)
        for name in ("range", "raw", "denials"):
            prior_rows.append(dict(entry=row["entry"], goldDigest=guard["gd"](row["gold"]),
                                   case=name+"-absent", types=["undefined", "undefined"],
                                   errorClass="TypeError", unchanged=True))
    assert digest(prior_rows) == "4fcdaabbd22d73096f9a8826f240641a69582d4a9ee918b997671de76896fd25"
    prior = dict(classification="confirmed_guarded_red", tests=8, positive=2,
                 guardedRed=6, controls=controls, witnesses=prior_rows)
    observed = guard["node"](("\n".join(lines) + "\n").encode(), 0, "green", prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # The expected new rows are derived independently from the complete old
    # authored whole-color raw references and the frozen desired contract.
    assert digest(rows) == "a076425c9b3b7f768f0790666e482b016783cd0153ff22757e3564dee49a8597"
    return {**witness, "markers": rows, "markerRowsSha256": digest(rows),
            "rawMarkerSha256": hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "retainedOldReferenceExact": True, "bothCpuCapableEntries": True,
            "explicitWholePayloadMax": 67108864, "exactBitwiseNoop": True,
            "ownedSnapshot": True, "oneRawCallPerEdit": True,
            "noCoercionOrIdConsumption": True, "noRenderOrGpuSubbufferUpload": True}


def check_packed_pcd_organized(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r93-pcd-organized.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "3988da18f0dcfa3d2ed3ba11557112993d344d614f435f3325b9244a95fd3138"
    assert witness["installedFixtureSha256"] == "d9feb0c37b0308a31c7e392666e339a06aa6d574b1beee0db67ae7444b1d21c7"
    path = ROOT / "scripts/verify-r93-pcd-organized.py"
    source = path.read_bytes()
    assert hashlib.sha256(source).hexdigest() == "d25860487acb19985d2631759941cab7d2352b12ddb2eb9faf3f8a3383ebae08"
    guard = {"__name__": "r93_pcd_organized_packed_guard", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 8 and observed["passed"] == 8 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Complete independently admitted old actual flat/shape denial raw rows,
    # all existing control fingerprints, and each intended old red
    # organized input/hostile body wire. No old encoded/typed policy waiver.
    assert digest([x for x in rows if x["case"] in ("flat","dimensions")]) == "8c2476f887c05aaa4045f53da4096fd17d117340139852ffd46ac81558574e24"
    assert digest([{k:x[k] for k in ("entry","control")} for x in rows]) == "709c0d0a99b2ce8e7dae6545301f3ca9ffcf713608ec5d311ede823a2d6096e3"
    assert digest([dict(entry=x["entry"],rows=[{k:a[k] for k in ("name","wire")} for a in x["rows"]])
                   for x in rows if x["case"] in ("forms","body")]) == "2fdc99ba144b99248a8018acd17c92d1e88c971b96d0375f229333b64035e408"
    texts = [line.removeprefix("# R93_PCD_ORGANIZED_WEB ") for line in lines
             if line.startswith("# R93_PCD_ORGANIZED_WEB ")]
    assert len(texts) == 8
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"allSixWireForms":True,
            "all18DimensionDenials":True,"all15TypedBodyDenials":True,
            "flattenedInRecordOrder":True,"noGridMetadata":True,
            "noNewAbiOrTypes":True}

def texture_uses_marker_rows(lines, *, tap):
    # Only R94's two control scene-JSON strings have intentional embedded
    # backslashes. Node TAP doubles these; the spec reporter is literal.
    # Keep all other marker and non-marker bytes unchanged, proving the
    # exact inverse. This is not a generic JSON unescape or truncation repair.
    prefix = ("# " if tap else "") + "R94_TEXTURE_USES_WEB "
    begin, end = ',"json":"', '","oldRemoveCount":'
    entries = ("CPU", "GPU-capable CPU")
    texts, rows, projected, restored, edits = [], [], [], [], []
    raw = []
    for line in lines:
        if not line.startswith(prefix):
            projected.append(line)
            restored.append(line)
            continue
        raw.append(line[len(prefix):])
        controls = [e for e in entries
                    if line.startswith(prefix+'{"entry":"'+e+'","case":"control","gold":')]
        if controls:
            assert len(controls) == 1 and len(edits) < 2 and controls[0] == entries[len(edits)]
            assert len(line.encode()) < 65536 and line.count(begin) == line.count(end) == 1
            lo = line.index(begin) + len(begin)
            hi = line.index(end, lo)
            field = line[lo:hi]
            assert "\\" not in line[:lo] and "\\" not in line[hi:]
            assert field.count("\\") == (480 if tap else 240)
            value = field.replace("\\\\", "\\") if tap else field
            if tap:
                assert field.count("\\\\") == 240 and value.replace("\\", "\\\\") == field
            assert value.count("\\") == 240
            logical = line[:lo]+value+line[hi:]
            inverse = logical[:lo]+(value.replace("\\", "\\\\") if tap else value)+logical[lo+len(value):]
            assert inverse == line
            edits.append(dict(entry=controls[0],rawBackslashes=field.count("\\"),
                              logicalBackslashes=240,inverseExact=True))
        else:
            assert '"case":"control"' not in line and "\\" not in line and len(line.encode()) < 65536
            logical = inverse = line
        text = logical[len(prefix):]
        obj = json.loads(text)
        assert json.dumps(obj,separators=(",",":"),ensure_ascii=False) == text
        if controls:
            assert obj["entry"] == controls[0] and obj["case"] == "control"
            assert isinstance(json.loads(obj["gold"]["json"]),dict)
        texts.append(text)
        rows.append(obj)
        projected.append(logical)
        restored.append(inverse)
    assert len(rows) == 8 and len(edits) == 2 and restored == lines
    return texts, rows, projected, dict(tap=tap,allOtherLinesLiteral=True,
            inverseExact=True,markerCount=8,edits=edits,
            rawMarkerSha256=hashlib.sha256("\n".join(raw).encode()).hexdigest(),
            logicalMarkerSha256=hashlib.sha256("\n".join(texts).encode()).hexdigest())


def check_packed_texture_material_uses(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r94-texture-material-uses.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "1a43f0e59a7d33bc1cc7eb11a7fd6d439afe4bd259e94a2ba1afaca9500fb0f4"
    assert witness["installedFixtureSha256"] == "f953225eeb26a7cc7bb440e2754541cfe6f0dac943f98150237d18fa29a5600d"
    source = (ROOT / "scripts/verify-r94-texture-material-uses.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "47affe8e382ca5aedef8741907ce979b16b71ead2727c83989b7c1d8c33aa309"
    guard = {"__name__": "r94_texture_material_uses_packed_guard"}
    exec(compile(source, "verify-r94-texture-material-uses.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    texts, rows, projected, transport = texture_uses_marker_rows(lines,tap=True)
    controls = [row for row in rows if row["case"] == "control"]
    # Exact two complete controls and all eight genuine old source/installed
    # outcomes admitted independently from V1+V2, not generated from the API.
    assert digest(controls) == "ae28202d9a7106b58e647032b8738b3278c3268dad8bd40cf7a551f1d124cf9b"
    prior_rows = []
    for row in controls:
        prior_rows.append(row)
        for name in ("ordered","edit","deny"):
            prior_rows.append(dict(entry=row["entry"],goldDigest=guard["gd"](row["gold"]),
                                   case=name+"-absent",types=["undefined","undefined"],
                                   errorClass="TypeError",unchanged=True))
    assert digest(prior_rows) == "6b7fbb6b42d2a614318cd257a173d6dfc4f28e3cddf914a094da75dcc8566f5d"
    prior = dict(classification="confirmed_guarded_red",tests=8,positive=2,
                 guardedRed=6,controls=controls,witnesses=prior_rows)
    observed = guard["node"](("\n".join(projected)+"\n").encode(),0,"green",prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # Independently evaluated desired values from the frozen declared oracle
    # and the literal admitted old controls, including the full edited frame.
    assert digest(rows) == "613d4211912040368297d095adb3026b2009c2bd35560b97615afcb5c4d75342"
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "tapTransport":transport,"allEightExact":True,
            "retainedOldReferenceExact":True,"bothCpuCapableEntries":True,
            "orderedOwnedMaterialHandles":True,"wholeLiveMaterialCap":65536,
            "outerTextureViewIdentity":True,"noPixelCopyOrRendering":True,
            "noCoercionOrIdConsumption":True,"oneRawCallPerQuery":True}


def check_packed_ply_edge_export(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r94-ply-edge-export.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "99304a648547033188ea1edd6e100e3b2860c6b6672d356cc208d49c1dd2b556"
    assert witness["installedFixtureSha256"] == "dc85d121c07f0701d6ddb67bcd8ada26434484d3e4c03d68561d884d068aefc9"
    path = ROOT / "scripts/verify-r94-ply-edge-export.py"
    source = path.read_bytes()
    assert hashlib.sha256(source).hexdigest() == "7c342c379adb1c6d612258cc218c1755e072ea2fe82eebf38b21ed846011d547"
    guard = {"__name__": "r94_ply_edge_export_packed_guard", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 8 and observed["passed"] == 8 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    # Both old actual source and installed controls, including complete
    # frame/GLB/packet bytes, must remain literal. Reconstruct each missing
    # API marker only from the preserved old inputs and control fingerprints.
    controls = [x for x in rows if x["case"] == "healthy"]
    assert digest(controls) == "dde2c3c3104a8048acf48d317c57321e298c462a83033c234431e69a33aba1db"
    assert digest([{k:x[k] for k in ("entry","gold","control")} for x in rows]) == "f406b32a6b3520107c275f6138bdc55a76a7d68740fe63e4ea53be5a44384753"
    old_rows = []
    for control in controls:
        old_rows.append(control)
        for case in ("owned", "caps", "denials"):
            old_rows.append(dict(entry=control["entry"], gold=control["gold"],
                                 control=control["control"], case=case+"-absent",
                                 types=["undefined","undefined"], errorClass="TypeError",
                                 unchanged=True))
    assert digest(old_rows) == "87a5691ee204920625043c944eb6b24b53d8751372a0c43d0f4af89ac55c4441"
    texts = [line.removeprefix("# R94_PLY_EDGES_WEB ") for line in lines
             if line.startswith("# R94_PLY_EDGES_WEB ")]
    assert len(texts) == 8
    return {**witness, "markers":rows, "markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "retainedOldReferenceExact":True, "allEightExact":True,
            "bothCpuCapableEntries":True, "ownedLocalBinaryPlyEdges":True,
            "orderedAllStoredVerticesAndPairs":True, "typedLossAndCaps":True,
            "noCoercionOrIdConsumption":True, "explicitFileByteBudget":8388608,
            "storedVertexLimit":250000, "indexItemLimit":750000,
            "noEdgeExporterOrRendererParity":True}


def check_packed_vertex_attribute_range(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r95-vertex-attribute-range.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "9a9d15f2da23c66580e83a6dc549a1079782cd62a4459fbde4f1920ddb887eec"
    assert witness["installedFixtureSha256"] == "52adeb51286abfaf4f0777000e8de0afa56aba478845cacdffd3d96f2411af6e"
    source = (ROOT / "scripts/verify-r95-vertex-attribute-range.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "fb23bafd998fc3a00dd2d1a5bd397c872b9a966376b0024d401e96e41aef821c"
    guard = {"__name__": "r95_vertex_attribute_range_packed_guard"}
    exec(compile(source, "verify-r95-vertex-attribute-range.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    texts = [line.removeprefix("# R95_VERTEX_RANGE_WEB ") for line in lines
             if line.startswith("# R95_VERTEX_RANGE_WEB ")]
    assert len(texts) == 8
    rows = [guard["L"](text) for text in texts]
    controls = [row for row in rows if row["case"] == "control"]
    # Exact two complete healthy controls, plus all eight genuinely archived
    # old source/installed results; preserve each original gold insertion order.
    assert digest(controls) == "466b911afb4a3c234d4aeb4145439f1f99c7b9758f3102f2c714cc053c143700"
    prior_rows = []
    for row in controls:
        prior_rows.append(row)
        for name in ("ranges", "lifetime", "denials"):
            prior_rows.append(dict(entry=row["entry"],goldDigest=guard["gd"](row["gold"]),
                                   case=name+"-absent",types=["undefined","undefined"],
                                   errorClass="TypeError",rawErrorClass="TypeError",unchanged=True))
    assert digest(prior_rows) == "b6bf77043c20dc07ee39d8a314a29a737ceb19a100846809d9f35316d707cd8f"
    prior = dict(classification="confirmed_guarded_red",tests=8,positive=2,
                 guardedRed=6,controls=controls,witnesses=prior_rows)
    observed = guard["node"](("\n".join(lines)+"\n").encode(),0,"green",prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # Frozen independent desired oracle, evaluated from admitted complete old controls.
    assert digest(rows) == "5e64e57428ad12c518f136dc4d5c02d0eed72f29756268c00a9bf98b8ae60cf2"
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"selectedStoredAttributeOnly":True,
            "ownedFloat32Bits":True,"explicitPayloadCap":67108864,
            "optionalAbsentDeniedIncludingEmpty":True,"noWholeMeshCopyOrRendering":True,
            "noCoercionOrIdConsumption":True,"oneRawCallPerQuery":True}


def check_packed_xyz_import(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r95-xyz-import.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "99219a957065840e459ef0ce624b6978a8fc24f5b06ffcdbe85124482c79a821"
    assert witness["installedFixtureSha256"] == "763b54a82b9f1a2bfb67f1796101c15b9d874b5d8dbe23cb73e0860ebe5ec936"
    path = ROOT / "scripts/verify-r95-xyz-import.py"
    source = path.read_bytes()
    assert hashlib.sha256(source).hexdigest() == "499469f4daa955d350499e90dd07fbd99570fbe030302deded3ac93dd61622dd"
    guard = {"__name__": "r95_xyz_import_packed_guard", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 8 and observed["passed"] == 8 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Exact complete actual old healthy source and installed PCD reference
    # controls, including full packet, GLB and frame bytes. Reconstruct the
    # original missing API sentinels, never a new synthetic observed result.
    controls = [x for x in rows if x["case"] == "healthy"]
    assert digest(controls) == "e9b61f5e4560e3539af0c9a0b1dd6208a0ef904d7c3da61de89c956277b9a148"
    assert digest([{k:x[k] for k in ("entry","control")} for x in rows]) == "90c0b671654676cd0d9b690ea39483d486f96e537a694df38e8dbedc82296f01"
    old_rows = []
    for control in controls:
        old_rows.append(control)
        for case in ("owned", "caps", "denials"):
            old_rows.append(dict(entry=control["entry"],control=control["control"],
                                 case=case+"-absent",types=["undefined","undefined"],
                                 errorClass="TypeError",unchanged=True))
    assert digest(old_rows) == "db70a7444bb21342fd9eee6bc265dd439850a11a84510754e06309615ebb5ae6"
    # Independent projected current rows from actual old PCD controls and
    # frozen exact authored XYZ input, limit and malformed-wire oracle.
    assert digest(rows) == "87cc00892889a69f63ae618fae22fb8883f46b36980a2132600486f0de491543"
    texts = [line.removeprefix("# R95_XYZ_WEB ") for line in lines
             if line.startswith("# R95_XYZ_WEB ")]
    assert len(texts) == 8
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"ownedLocalXyzPointGeometry":True,
            "exactOrderedPcdReferenceBytes":True,"all36TypedDenials":True,
            "allTenCapCases":True,"ordinaryBackingBeforeRawCopy":True,
            "noCoercionOrIdConsumption":True,"sourceByteLimit":8388608,
            "physicalLineLimit":4096,"pointCountLimit":250000}



def check_packed_resource_uses(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r96-resource-uses.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "0223bb5e6d38e3a0a52e17a47fa880a8aaa02454d009daad44cb56df8f75359b"
    assert witness["installedFixtureSha256"] == "54f18e6e29c86c5e63e86781754ea5e7a3c46ff657bae59b09db7747a3194a28"
    source = (ROOT / "scripts/verify-r96-resource-uses.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "cc4323e1bcc1ba23a25e6db17074ab1f592f7c50cf5704ce67ee4a1b7c7f3a0c"
    guard = {"__name__": "r96_resource_uses_packed_guard"}
    exec(compile(source, "verify-r96-resource-uses.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    texts = [line.removeprefix("# R96_RESOURCE_USES_WEB ") for line in lines
             if line.startswith("# R96_RESOURCE_USES_WEB ")]
    assert len(texts) == 8
    rows = [guard["L"](text) for text in texts]
    controls = [row for row in rows if row["case"] == "control"]
    # Exact archived V1 source and installed controls, including complete
    # frame/GLB and imported attachment/lifetime bytes. Reconstruct only the
    # preserved old missing-method markers from these literal controls.
    assert digest(controls) == "29102b7e5b90afdca7ea7075a8981708ec57dcd867b7bfbcee00db7bad4ca885"
    prior_rows = []
    for row in controls:
        prior_rows.append(row)
        for name in ("identity", "lifetime", "denials"):
            prior_rows.append(dict(entry=row["entry"],goldDigest=guard["gd"](row["gold"]),
                                   case=name+"-absent",types=["undefined","undefined"],
                                   errorClass="TypeError",rawErrorClass="TypeError",unchanged=True))
    assert digest(prior_rows) == "369bb54ee112a100dfa40406c59893970773f36996ce84b53e5fcf0471ea2dff"
    prior = dict(classification="confirmed_guarded_red",tests=8,positive=2,
                 guardedRed=6,controls=controls,witnesses=prior_rows)
    observed = guard["node"](("\n".join(lines)+"\n").encode(),0,"green",prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # The projected desired oracle comes from the admitted old controls and
    # frozen independent literal row/frame formulas, not another observation.
    assert digest(rows) == "674af299fe816e4ae2c6cac69795d939b74afbd117781afad237ef4d19896329"
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"orderedOwnedRegisteredHandleUses":True,
            "authoredHiddenZeroMasks":True,"exactImportedResourceLifetime":True,
            "wholeRegisteredNodeAndPartCaps":True,"maxNodes":65536,"maxParts":65536,
            "noMutationOrRendering":True,"noCoercionOrIdConsumption":True,
            "oneRawCallPerQuery":True}


def check_packed_vtk_import(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r96-vtk-import.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "394cfe6e041b175edc0a25ae04ea432998fef572942a061d04c7014aedc8988b"
    assert witness["installedFixtureSha256"] == "dc1a016b2a475b41b3c2af9c7c501b68fab4608e249da17be7187d438dabbfa6"
    path = ROOT / "scripts/verify-r96-vtk-import.py"
    source = path.read_bytes()
    assert hashlib.sha256(source).hexdigest() == "fb5449acc2a8f76618fcfbcc1c816d33549a088c7dc25888aad7f8217e94c2dc"
    guard = {"__name__": "r96_vtk_import_packed_guard", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), guard)
    observed = guard["web"]("\n".join(lines) + "\n", "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 8 and observed["passed"] == 8 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Actual archived old source and installed controls contain the complete
    # same-WASM-host PLY packets, frame and GLB. Recreate only their literal
    # missing-method sentinel rows, never new synthetic observations.
    controls = [x for x in rows if x["case"] == "healthy"]
    assert digest(controls) == "f337892b6f51c98bd80fee1c9007ee4ae6d86956185dca5a3e443d375beb3b05"
    assert digest([{k:x[k] for k in ("entry","control")} for x in rows]) == "0ca74120f21194e1c75969a717513d950030a80f9169ceb98bf349c73cfc8472"
    old_rows = []
    for control in controls:
        old_rows.append(control)
        for case in ("owned", "caps", "denials"):
            old_rows.append(dict(entry=control["entry"],control=control["control"],
                                 case=case+"-absent",types=["undefined","undefined"],
                                 errorClass="TypeError",unchanged=True))
    assert digest(old_rows) == "5255823ce1a05ee7547f7553251a0eba9997716e43b526fced460b6ba91d7391"
    # Projected wanted rows derive from the actual old control bytes and
    # independently authored VTK input, cap, and typed-denial oracle.
    # This is not a new observation or cross-platform libm bit parity claim.
    assert digest(rows) == "66fb2b5bfe59875f4617015ad7c561bbcca5af1b8b2a199699c311145658fa94"
    texts = [line.removeprefix("# R96_VTK_WEB ") for line in lines
             if line.startswith("# R96_VTK_WEB ")]
    assert len(texts) == 8
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"ownedLocalVtkTriangleGeometry":True,
            "exactIndexedPlyReferenceBytes":True,"all59TypedDenials":True,
            "allThirteenCapCases":True,"ordinaryBackingBeforeRawCopy":True,
            "noCoercionOrIdConsumption":True,"sourceByteLimit":8388608,
            "controlLineLimit":4096,"titleByteLimit":256,"numericTokenLimit":64,
            "vertexCountLimit":250000,"triangleCountLimit":250000,
            "indexItemLimit":750000}


def check_packed_part_batch(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r97-part-batch.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "f5f470560b7b1970ec69181b267bd8df0b34216e1785408dc721a53bfbd013c6"
    assert witness["installedFixtureSha256"] == "dfcf18838d57d1c11028247c0c6661f3a92a374412f2c5ba32e29b43ece06798"
    source = (ROOT / "scripts/verify-r97-part-batch.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "41ee131c494360fc8aa74c07bb19eb5b77625b6678287717cbeed074a6ecf5d4"
    guard = {"__name__": "r97_part_batch_packed_guard"}
    exec(compile(source, "verify-r97-part-batch.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    texts = [line.removeprefix("# R97_PART_BATCH_WEB ") for line in lines
             if line.startswith("# R97_PART_BATCH_WEB ")]
    assert len(texts) == 8
    rows = [guard["L"](text) for text in texts]
    controls = [row for row in rows if row["case"] == "control"]
    # Exact archived V1 source and installed controls, including complete
    # frame/GLB and actual sequential partial versus manual final state. Reconstruct only the
    # preserved old missing-method markers from these literal controls.
    assert digest(controls) == "09b07be808a4f4f7a17bd8b41eed5e0f41e6cf79f81743cf8b0db53132892da1"
    prior_rows = []
    for row in controls:
        prior_rows.append(row)
        for name in ("atomic", "denials", "transport"):
            prior_rows.append(dict(entry=row["entry"],goldDigest=guard["gd"](row["gold"]),
                                   case=name+"-absent",types=["undefined","undefined"],
                                   errorClass="TypeError",rawErrorClass="TypeError",unchanged=True))
    assert digest(prior_rows) == "8febb1119e6f5f359d2042ff3065ba7d5778504f7a9e485dfd618191a3209255"
    prior = dict(classification="confirmed_guarded_red",tests=8,positive=2,
                 guardedRed=6,controls=controls,witnesses=prior_rows)
    observed = guard["node"](("\n".join(lines)+"\n").encode(),0,"green",prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # The projected desired oracle comes from the admitted old controls and
    # frozen independent literal row/frame formulas, not another observation.
    assert digest(rows) == "ab0adccd29769e9ac05e3258561c774f6fb1665cd83af8483bbd55fa9cf150e4"
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"trueMultipartAssetCpuOnly":True,
            "singleNodeAtomicSubset":True,"uniqueUnsortedOrdinals":True,
            "wholeNodeAndPacketCap":4096,"maxTransportWords":16384,
            "allCurrentAndReplacementRegisteredHandles":True,
            "finalPairUvAndStaticValidation":True,"noMutationOnFailureOrNoOp":True,
            "noRenderOrResourceOwnershipTransfer":True,"oneRawCallPerBatch":True,
            "all97NoncoerciveTransportDenials":True}


def project_vox_marker_transport(stdout, reporter):
    """Only rejoin incomplete VOX JSON in adjacent reporter fragments.

    Keep every non-VOX line literal. A complete JSON row never absorbs another
    line; the frozen guard independently checks ordered groups, per-group
    parts SHA and the complete reconstructed rows. The recorded split inverse
    reconstructs the entire original raw stream byte-for-byte.
    """
    assert reporter in ("tap", "spec") and stdout.endswith("\n")
    prefix = "# " if reporter == "tap" else ""
    prefixes = (prefix + "R97_VOX_WEB_PART ", prefix + "R97_VOX_WEB ")
    pair = lambda b: dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    def decode(text):
        def unique(items):
            obj = {}
            for key, val in items:
                assert key not in obj, "duplicate VOX marker key"
                obj[key] = val
            return obj
        return json.loads(text, object_pairs_hook=unique,
                          parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    lines = stdout.splitlines(keepends=True)
    out, inverse, markers, splits = [], [], [], []
    i = 0
    while i < len(lines):
        line = lines[i]
        key = next((p for p in prefixes if line.startswith(p)), None)
        if key is None:
            out.append(line)
            inverse.append(line)
            i += 1
            continue
        assert line.endswith("\n") and "\r" not in line
        first, start = line, i
        payload = first[len(key):-1]
        assert payload and all(32 <= ord(c) < 127 for c in payload)
        fragments = [first]
        positions = [len(first)-1]
        while True:
            assert len((key.removeprefix(prefix)+payload).encode()) < 60000
            try:
                row = decode(payload)
                break
            except json.JSONDecodeError:
                i += 1
                assert i < len(lines) and len(fragments) < 128
                nxt = lines[i]
                assert nxt.startswith(prefix) and nxt.endswith("\n") and "\r" not in nxt
                suffix = nxt[len(prefix):-1]
                assert suffix and all(32 <= ord(c) < 127 for c in suffix)
                assert not re.match(r"\s*(?:R\d+_[A-Z_]+ |TAP |not ok |ok |Subtest: |tests |suites |pass |fail |cancelled |skipped |todo |duration_ms )", suffix)
                payload += suffix
                fragments.append(nxt)
                positions.append(len(key)+len(payload))
        assert isinstance(row, dict) and row["entry"] in ("CPU", "GPU-capable CPU")
        assert row["case"] in ("healthy", "owned", "caps", "denials")
        if key == prefixes[0]:
            assert set(row) == {"entry", "case", "tag", "row"} and row["case"] in ("healthy", "owned")
        else:
            assert "tag" not in row
        joined = key + payload + "\n"
        out.append(joined)
        markers.append(joined[len(prefix):-1])
        rebuilt = [joined[:positions[0]]+"\n"]
        for lo, hi in zip(positions, positions[1:]):
            rebuilt.append(prefix + joined[lo:hi] + "\n")
        assert rebuilt == fragments
        inverse.extend(rebuilt)
        if len(fragments) > 1:
            splits.append(dict(line=start, entry=row["entry"], case=row["case"],
                               tag=row.get("tag"), prefix=key,
                               offsets=positions, original=[pair(x.encode()) for x in fragments],
                               joined=pair(joined.encode())))
        i += 1
    projected = "".join(out)
    assert "".join(inverse) == stdout and len(markers) == 52
    return projected, markers, dict(original=pair(stdout.encode()),
                                    projection=pair(projected.encode()),
                                    inverseExact=True, transportOnly=True,
                                    physicalMarkerRows=52, fragments=splits,
                                    rawMarkerSha256=hashlib.sha256("\n".join(markers).encode()).hexdigest())


def check_packed_vox_import(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r97-vox-import.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "e614fed65864730409c2afcf985822eb8b306f90c1ca04dcd4a3c67a9e9dff8b"
    assert witness["installedFixtureSha256"] == "4a9f85afe1275e7a5e99e5426d6074f7b62ce00804d69a29cf7d8b3052396268"
    path = ROOT / "scripts/verify-r97-vox-import.py"
    source = path.read_bytes()
    assert hashlib.sha256(source).hexdigest() == "3082013f27fa46db7ea0409532fc85484f7b9381b073cd93e9c3fbd607472ced"
    guard = {"__name__": "r97_vox_import_packed_guard", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), guard)
    projected, physical, transport = project_vox_marker_transport("\n".join(lines)+"\n", "tap")
    observed = guard["web"](projected, "", 0, "corrected", "tap")
    rows = observed["markers"]
    assert len(rows) == 8 and observed["passed"] == 8 and observed["failed"] == 0
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # All actual old source/installed rows are retained; reconstruct only the
    # frozen intentional missing-method sentinel from each actual healthy row.
    # The full old eight-row digest was independently admitted after exact
    # original V1 source pure replay and actual V2 installed continuation.
    old_rows = []
    for control in [x for x in rows if x["case"] == "healthy"]:
        old_rows.append(control)
        for case in ("owned", "caps", "denials"):
            old_rows.append(dict(entry=control["entry"],control=control["control"],
                                 case=case+"-absent",types=["undefined","undefined"],
                                 errorClass="TypeError",unchanged=True))
    assert digest(old_rows) == "ca06e5de161ee314356eef4ad17f683bbc5ff0c0369b609fbb06e0c676994d6a"
    # Projection is validated but timing/chunk boundaries never enter the
    # deterministic release report; the actual raw log is retained separately.
    assert len(physical) == 52 and transport["inverseExact"]
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":transport["rawMarkerSha256"],"physicalMarkerRows":52,
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"ownedLocalVoxTriangleGeometry":True,
            "all43TypedDenials":True,"allEightCaps":True,"noIdConsumptionOnDenial":True,
            "exactIntrinsicOrdinaryByteBoundary":True}



def check_packed_world_matrix_edit(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r98-world-matrix.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "ef2f63b614bea1984534707fda84e72379c0140ec6eda99be5c05e218c5619f8"
    assert witness["installedFixtureSha256"] == "a64b46b6e3fed9d614aa164a63987acc67634edb11f6f8556482b6688532bcd3"
    source = (ROOT / "scripts/verify-r98-world-matrix.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "6f0711dfe217a1bb93b7cad4559e2bbc9a924c9da04842fc8ae31359a922068a"
    guard = {"__name__": "r98_world_matrix_packed_guard"}
    exec(compile(source, "verify-r98-world-matrix.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    texts = [line.removeprefix("# R98_WORLD_MATRIX_WEB ") for line in lines
             if line.startswith("# R98_WORLD_MATRIX_WEB ")]
    assert len(texts) == 8
    rows = [guard["L"](text) for text in texts]
    controls = [row for row in rows if row["case"] == "control"]
    # Exact archived old source and installed controls, including the full
    # same-host manual reference and actual local-as-world mismatch.
    assert digest(controls) == "bd2d360bfe29d688fc2dd735078740502f4912fd2581dab04c2b42e38f896aa3"
    prior_rows = []
    for row in controls:
        prior_rows.append(row)
        for name in ("atomic", "denials", "transport"):
            prior_rows.append(dict(entry=row["entry"],goldDigest=guard["gd"](row["gold"]),
                                   case=name+"-absent",types=["undefined","undefined"],
                                   errorClass="TypeError",rawErrorClass="TypeError",unchanged=True))
    assert digest(prior_rows) == "85cb0174f5f834ba38253306fb74655e1247688c3d218f27502b1f5308abce63"
    prior = dict(classification="confirmed_guarded_red",tests=8,positive=2,
                 guardedRed=6,controls=controls,witnesses=prior_rows)
    observed = guard["node"](("\n".join(lines)+"\n").encode(),0,"green",prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # Projected desired row digest comes from old actual controls plus the
    # frozen independent desired matrix/frame/transport formulas.
    assert digest(rows) == "58edfb32723e844f77aebc09018a7b585c5500e174e39c3bfe8920e7c0322af2"
    return {**witness,"markers":rows,"markerRowsSha256":digest(rows),
            "rawMarkerSha256":hashlib.sha256("\n".join(texts).encode()).hexdigest(),
            "allEightExact":True,"retainedOldReferenceExact":True,
            "bothCpuCapableEntries":True,"importedAssetCpuOnly":True,
            "maxVisited":16384,"ancestorSubtreeOnly":True,"sameParent":True,
            "checkedNoOp":True,"noImplicitRender":True,"oneRawCallPerEdit":True,
            "all56NoncoerciveTransportDenials":True,"all9WrapperAnd9RawDenials":True}

def scene_selection_guard():
    # The frozen fixture intentionally records the ordinary default stage sun.
    # Preserve its original guard bytes and project only the exact three
    # predicates independently admitted from the genuine old raw evidence.
    path=ROOT/"scripts/verify-r98-scene-selection.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="b733ef2a66e42ca1b3e7a552b00da8b5c982aeeb1fabc4d93a9fa84a8467a5a0"
    a="""names=(["selected"] if synthetic else[])+[r['name']for r in rows];need([v.get('name','')for v in nodes]==names,'exact exported selected node order/names')"""
    b=a.replace("for r in rows];need","for r in rows]+['sun'];need")+"\n    sun=len(nodes)-1;need(nodes[sun]==dict(name='sun',rotation=[-0.4494095,-0.28088093,0.0,0.8480196],extensions={'KHR_lights_punctual':{'light':0}}) and j.get('extensions')=={'KHR_lights_punctual':{'lights':[dict(color=[1.0,0.9444444,0.8666667],intensity=4.5,type='directional')]}} and j.get('extensionsUsed')==(['KHR_materials_unlit']if ordinal!=2 else[])+['KHR_lights_punctual'] and 'extensionsRequired'not in j,'exact preexisting exported sun at final scene root')"
    replacements=((a,b),("==[0] and nodes[0].get('children',[])==expected_roots","==[0,sun] and nodes[0].get('children',[])==expected_roots"),("==expected_roots,'native selected scene roots'","==expected_roots+[sun],'native selected scene roots'"))
    projected=source.decode()
    for a,b in replacements:
        assert projected.count(a)==1
        projected=projected.replace(a,b,1)
    restored=projected
    for a,b in reversed(replacements):
        assert restored.count(b)==1
        restored=restored.replace(b,a,1)
    assert restored.encode()==source
    assert hashlib.sha256(projected.encode()).hexdigest()=="d8649c2ae34d945015ba0d6cc432631b5f7ac2913b5439f920d97e22cc2f2e27"
    guard={"__name__":"r98_scene_selection_packed_guard","__file__":str(path)}
    exec(compile(projected,str(path),"exec"),guard)
    assert guard["verify_fixture"]()["allExact"]
    return guard


def scene_selection_observation(stdout, reporter):
    guard=scene_selection_guard()
    observed=guard["web"](stdout,"",0,"corrected",reporter)
    rows=observed["markers"]
    groups=observed["rawGroups"]
    assert len(rows)==len(groups)==8 and observed["physicalRows"]==13
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Actual original source and targeted installed old controls were admitted
    # byte-for-byte, including all three complete legacy GLB and frame rows.
    assert digest(rows[:2])=="874e64a288f99bc05d7b323fe1b35116ccf3c699bfdf5acce03281bfc82cad8c"
    assert digest(groups[:2])=="017aaca6a649b828d771a963c1d50457279aa2d7f2b05d69e4c665af6af560f2"
    baseline=rows[0]
    prior=baseline["control"]["rgba"]
    old_rows=rows[:2].copy()
    for case,extra in (("standalone",dict(unknownOption=True)),("json",dict(reads=0)),("url",dict(requests=0)),("preflight",dict(reads=0)),("raw",dict(rawTypeErrors=4,reads=0)),("lifetime",dict(unknownOption=True))):
        old_rows.append(dict(case=case,phase="absent",prior=prior,raw=["undefined"]*4,**extra,
                             rawRows=0,rawRowsSha256=hashlib.sha256(b"").hexdigest()))
    old_digest=hashlib.sha256(b"\n".join(guard["C"](row)for row in old_rows)).hexdigest()
    assert old_digest=="1e26ed96b850145d1029a4fffe0d8879ca98526f35d8b4241c64ee04349257f2"
    for row in rows[2:]:
        assert row["prior"]==prior
    assert rows[2]["results"]==[baseline["first"],baseline["control"],baseline["empty"]]
    assert rows[2]["authoredOrder"] is True and rows[2]["empty"] is True
    assert rows[3]["result"]==baseline["first"] and rows[3]["calls"]==guard["Q"]["uri"] and rows[3]["count"]==1 and rows[3]["embeddedNoSidecar"] is True
    assert rows[4]["results"]==[
        dict(tag="json",ordinal=0,requests=["https://initial.invalid/request.gltf","https://cdn.invalid/path/mesh%20data%20%20A.bin","https://cdn.invalid/white%20tile%20%20B.png"],captures=1,result=baseline["first"]),
        dict(tag="glb-side",ordinal=0,requests=["https://initial.invalid/request.glb","https://cdn.invalid/white%20tile%20%20B.png"],captures=1,result=baseline["first"]),
        dict(tag="glb-embedded",ordinal=2,requests=["https://initial.invalid/request.glb"],captures=1,result=baseline["empty"]),
    ]
    def semantic(row):
        return {k:v for k,v in row.items()if k not in ("rawRows","rawRowsSha256")}
    assert semantic(rows[5])==dict(case="preflight",prior=prior,badPrimitive=14,threeRoutes=True,combination=3,sourceBounds=7,reads=0,rawCalls=0,fetchCalls=0,outOfRangeUrlRequests=1)
    assert {k:v for k,v in semantic(rows[6]).items()if k!="results"}==dict(case="raw",prior=prior,rawRoutes=4,invalidOperations=12,reads=0,nextId=True)
    assert len(rows[6]["results"])==3
    assert semantic(rows[7])==dict(case="lifetime",prior=prior,ownedSubview=True,resourcesIndependent=True,removalSurvivor=True,selectedRoots=2)
    prefix="# "if reporter=="tap"else""
    logical=[l.removeprefix(prefix+"R98_SCENE_WEB ")for l in stdout.splitlines()if l.startswith(prefix+"R98_SCENE_WEB ")]
    physical=[l.removeprefix(prefix+"R98_SCENE_BYTES ")for l in stdout.splitlines()if l.startswith(prefix+"R98_SCENE_BYTES ")]
    assert len(logical)==8 and len(physical)==13
    raw_hash=hashlib.sha256("\n".join(logical).encode()).hexdigest()
    assert raw_hash==observed["markerRowsSha256"]
    return dict(markers=rows,rawGroups=groups,markerRowsSha256=observed["markerRowsSha256"],
                rawMarkerSha256=raw_hash,rawPhysicalMarkerSha256=hashlib.sha256("\n".join(physical).encode()).hexdigest(),
                physicalMarkerRows=13,oldMarkerRowsSha256=old_digest,
                allEightExact=True,retainedOldReferenceExact=True,authoredSceneOrdinal=True,
                legacyDefaultLiteral=True,explicitOrdinalBeforeSidecars=True,materialVariantCombinationDenied=True,
                sceneCapturedOnce=True,ownedSelectedResources=True)


def check_packed_scene_selection(stage, consumer):
    witness,lines=check_packed_node_fixture(stage,consumer,"r98-scene-selection.test.mjs",8,PACKED_RAW_IMPORTS)
    assert witness["sourceFixtureSha256"]=="2c61a46f2fd774cae61f62cfad29a6b1e0cb2846632686e1efdabde10ecc3bb0"
    assert witness["installedFixtureSha256"]=="9aa290b3fe0e48abdfb5bca31fe4522b97da931b44cec9d28737bc5f96fc1570"
    source_type=(stage/"test"/"r98-scene-selection.types.ts").read_bytes()
    installed_type=(consumer/"r98-scene-selection.types.ts").read_bytes()
    assert hashlib.sha256(source_type).hexdigest()=="660f990586b585b38f29afd40bac16f8915e6472195b74e597f5a9b0ae1c4ca7"
    assert hashlib.sha256(installed_type).hexdigest()=="4edb85964d12d12ac2ccbc0c81a44a904d1321e08baaceca8aebad15a4bb191f"
    assert installed_type.count(b'"@tria-rs/web/gpu"')==1 and installed_type.replace(b'"@tria-rs/web/gpu"',b'"../src/gpu.ts"',1)==source_type
    return {**witness,**scene_selection_observation("\n".join(lines)+"\n","tap"),
            "sourceTypeFixtureSha256":hashlib.sha256(source_type).hexdigest(),
            "installedTypeFixtureSha256":hashlib.sha256(installed_type).hexdigest(),
            "typeLiteralReplacements":1,"typeInverseExact":True}

def hierarchy_snapshot_observation(stdout, reporter):
    assert reporter in ("tap", "spec")
    source = (ROOT / "scripts/verify-r99-hierarchy-snapshot.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "b0543899055770610295e716bddaf65f4685dc32c4f0c55d0e059aeaced0704b"
    guard = {"__name__": "r99_hierarchy_snapshot_packed_guard"}
    exec(compile(source, "verify-r99-hierarchy-snapshot.py", "exec"), guard)
    def digest(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    prefix = ("# " if reporter == "tap" else "") + "R99_HIERARCHY_WEB "
    texts = [line.removeprefix(prefix) for line in stdout.splitlines()
             if line.startswith(prefix)]
    assert len(texts) == 8
    rows = [guard["L"](text) for text in texts]
    controls = [row for row in rows if row["case"] == "control"]
    # Exact genuinely observed old source and installed healthy references.
    assert digest(controls) == "7e3d9a686ad9d6c58769959cc543d14d24945b939dcfd0ea53849f02bb90aeca"
    old_rows = []
    for control in controls:
        old_rows.append(control)
        for name in ("owned", "denials", "transport"):
            old_rows.append(dict(entry=control["entry"],goldDigest=guard["gd"](control["gold"]),
                                 case=name+"-absent",types=["undefined","undefined"],
                                 unchanged=True,errorClass="TypeError",rawErrorClass="TypeError"))
    old_digest = digest(old_rows)
    assert old_digest == "be8ccff86d613989be3ff94a758a31ac96ece7a76cbafd7d63380d8e25739ccb"
    prior = dict(classification="confirmed_guarded_red",tests=8,positive=2,
                 guardedRed=6,controls=controls,witnesses=old_rows)
    if reporter == "tap":
        observed = guard["node"](stdout.encode(),0,"green",prior)
    else:
        observed = guard["node_spec"](stdout.encode(),0,prior)
    assert observed["positive"] == 8 and observed["guardedRed"] == 0
    assert observed["witnesses"] == rows and observed["controls"] == controls
    # Projected desired digest uses only the independently admitted old
    # controls and the frozen independent THS1/frame/denial oracle.
    assert digest(rows) == "88176c312b7b5797b43684d95385fe6bb660a1bd90da3fb2e9a718a6cb0b6b22"
    return dict(markers=rows,markerRowsSha256=digest(rows),
                rawMarkerSha256=hashlib.sha256("\n".join(texts).encode()).hexdigest(),
                oldMarkerRowsSha256=old_digest,oldControlsSha256=digest(controls),
                allEightExact=True,retainedOldReferenceExact=True,bothCpuCapableEntries=True,
                importedAssetCpuOnly=True,exactOwnedTHS1=True,authoredPreorder=True,
                maxVisited=16384,maxBytes=16777216,visitedOutsideAncestors=True,
                parentZeroAndUtf8Exact=True,noImplicitRender=True,oneRawCallPerSnapshot=True,
                all49NoncoerciveDenials=True,all42MalformedPacketsDenied=True)


def check_packed_hierarchy_snapshot(stage, consumer):
    witness, lines = check_packed_node_fixture(
        stage, consumer, "r99-hierarchy-snapshot.test.mjs", 8, PACKED_RAW_IMPORTS,
        compact_wasm_urls=True)
    assert witness["sourceFixtureSha256"] == "174c8af72cc4a23fff12aaee2ef86fd9325306b40e0dde5840b4c90472e1646a"
    assert witness["installedFixtureSha256"] == "34b3f86d07ac642981852f677e8c87fe4c0fb80bdb26c75632b944ebf396addf"
    typ = "r99-hierarchy-snapshot.types.ts"
    source_type = (stage / "test" / typ).read_bytes()
    installed_type = (consumer / typ).read_bytes()
    assert source_type == installed_type
    assert hashlib.sha256(source_type).hexdigest() == "b9a63137449c846b676f6d59d49c225abcad4410b6d0d5bdbed4eb3ccb9b1007"
    observation = hierarchy_snapshot_observation("\n".join(lines)+"\n","tap")
    return {**witness,**observation,
            "sourceTypeFixtureSha256":hashlib.sha256(source_type).hexdigest(),
            "installedTypeFixtureSha256":hashlib.sha256(installed_type).hexdigest(),
            "typeLiteralReplacements":0,"typeInverseExact":True}


def static_branch_glb_spec_projection(stdout, titles):
    # The shared spec reporter also contains the independent SDK R99 lane.
    # Preserve only literal own result/marker lines, in their original order;
    # the unprojected producer log and its complete count/exit stay mandatory.
    assert len(titles)==len(set(titles))==8
    own=set(titles);selected=[]
    for line in stdout.splitlines(keepends=True):
        literal=line.rstrip("\r\n")
        if literal.startswith(("R99_BRANCH_WEB ","R99_BRANCH_WEB_BYTES ")):
            selected.append(line)
        elif literal.startswith("R99_BRANCH_WEB"):
            raise ValueError("malformed own branch reporter marker")
        else:
            m=re.fullmatch(r"(✔|✖) ((?:CPU|GPU-capable CPU): R99 .+?) \([^\n]*\)",literal)
            if m and m[2] in own:
                selected.append(line)
    return "".join(selected)


def static_branch_glb_observation(stdout, reporter, *, file_markers=None):
    path=ROOT/"scripts/verify-r99-static-branch-glb.py"
    source=path.read_bytes()
    assert hashlib.sha256(source).hexdigest()=="180f30e1472abb36c17eac526e9b5c71fa2203b2646b4197607ab4a4a75c7289"  # frozen guard pin
    guard={"__name__":"r99_static_branch_glb_packed_guard","__file__":str(path)}
    exec(compile(source,str(path),"exec"),guard)
    if file_markers is not None:
        # Verify real TAP results independently from the producer's complete
        # structured records. Never repair or concatenate a split TAP marker.
        from r99_branch_transport import TITLES, verify_tap
        assert reporter=="tap" and TITLES==guard["TITLES"]
        verify_tap(stdout,0)
        q=guard["web_logical"](file_markers,"spec")
        assert all(not v.get("absent",False) for v in q["markers"])
        q["passed"]=8  # established by the separate real TAP result guard above
        stdout=file_markers
        reporter="spec"
    else:
        scoped=static_branch_glb_spec_projection(stdout,guard["TITLES"])if reporter=="spec"else stdout
        q=guard["web"](scoped,"",0,"corrected",reporter)
    rows=q["markers"];groups=q["rawGroups"]
    assert len(rows)==len(groups)==8 and q["passed"]==8 and q["physicalRows"]==25
    H,C=guard["H"],guard["C"]
    def digest(value):
        return H(json.dumps(value,sort_keys=True,separators=(",",":")).encode())
    # The two genuine old healthy rows are the independent same-host whole
    # writer controls. Recover the six genuine old absence observations only
    # from the current unchanged physical reference rows, not new outcomes.
    controls=[g for g in groups if g["summary"]["kind"]=="control"]
    assert digest(controls)=="ef96647bca2999ff213274c404a1e1e5472a45d9e6d944c55eae833692f89d03"
    prior=[]
    for group in groups:
        row=group["summary"]
        if row["kind"]=="control":
            prior.append(group)
        else:
            ref=group["physical"][0]
            assert ref["row"]["label"]=="reference"
            old=dict(entry=row["entry"],kind=row["kind"],absent=True,
                     types=["undefined","undefined"],wrapperError="TypeError",
                     rawError="TypeError",unchanged=True,wireCount=1,wireSha256=ref["sha256"])
            prior.append(dict(summary=old,physical=[ref]))
    assert digest(prior)=="37cb6d0d17211e4f1c29902bcf7a8004feb7bed43a9a0fab696e554984062f64"
    old_hash=H(b"\n".join(C(g["summary"])for g in prior))
    old_physical_hash=H(b"\n".join(C(r["row"])for g in prior for r in g["physical"]))
    assert old_hash=="3bbdc8fba486c30fb3c2121c26110b913a951627ba5acea6d639b5470741af1f"
    assert old_physical_hash=="617be3f7c56cbe480acc745a6f309f0054ecc428a7b154339446ff3b964370cb"
    assert sum(len(g["physical"])for g in prior)==12
    prefix="# " if reporter=="tap" else ""
    logical=[l.removeprefix(prefix+"R99_BRANCH_WEB ")for l in stdout.splitlines()if l.startswith(prefix+"R99_BRANCH_WEB ")]
    physical=[l.removeprefix(prefix+"R99_BRANCH_WEB_BYTES ")for l in stdout.splitlines()if l.startswith(prefix+"R99_BRANCH_WEB_BYTES ")]
    assert len(logical)==8 and len(physical)==25
    assert H("\n".join(logical).encode())==q["markerRowsSha256"]
    assert [guard["P"](l.encode())for l in physical]==[{k:r[k]for k in ("bytes","sha256")}for g in groups for r in g["physical"]]
    return dict(markers=rows,rawGroups=groups,markerRowsSha256=q["markerRowsSha256"],
                rawMarkerSha256=H("\n".join(logical).encode()),
                rawPhysicalMarkerSha256=H("\n".join(physical).encode()),
                physicalMarkerRows=25,oldMarkerRowsSha256=old_hash,
                oldPhysicalMarkerSha256=old_physical_hash,allEightExact=True,
                retainedOldReferenceExact=True,bothCpuCapableEntries=True,
                staticBranchLocalPlacement=True,activeDrawAdmission=True,
                explicitOutputCap=True,ownedIntrinsicResult=True,noSceneMutation=True)


def check_packed_static_branch_glb(stage, consumer, records_dir):
    from r99_branch_transport import records
    fixture=consumer/"r99-static-branch-glb.test.mjs"
    preload=ROOT/"scripts/r99-branch-transport-preload.mjs"
    # This fresh evidence directory lives in the diagnostics output, not the
    # package or fixture. Retain originals even after a failed package gate.
    records_dir.mkdir(mode=0o700)
    env={**os.environ,"TRIA_R99_BRANCH_EVIDENCE_DIR":str(records_dir),
         "TRIA_R99_BRANCH_EVIDENCE_FIXTURE":str(fixture)}
    witness,lines=check_packed_node_fixture(stage,consumer,fixture.name,8,PACKED_RAW_IMPORTS,
                                           compact_wasm_urls=True,preload=preload,env=env)
    assert witness["sourceFixtureSha256"]=="595840b109f1d73ca420526e2dad98be9ba4f60dff3a5fb111a186bc71cce250"
    assert witness["installedFixtureSha256"]=="d70f5a4b17ea5b270f2320bd8f7fe615c5718fd0cc30d030d52c6f56cff7f4f7"
    t="r99-static-branch-glb.types.ts"
    source=(stage/"test"/t).read_bytes()
    assert (consumer/t).read_bytes()==source
    tp=hashlib.sha256(source).hexdigest()
    assert tp=="8fa587a47bf160848fe05d0afed760caffc6e93094d0148377097e1b70ed20df"
    file_markers,transport=records(records_dir,witness["installedFixtureSha256"],
                                   hashlib.sha256(preload.read_bytes()).hexdigest())
    tap=witness.pop("transportTap")
    assert tap["decodedStdout"].splitlines()==lines
    transport["tapStdout"]=tap
    return {**witness,**static_branch_glb_observation(tap["decodedStdout"],"tap",file_markers=file_markers),
            "transport":transport,
            "sourceTypeFixtureSha256":tp,"installedTypeFixtureSha256":tp,
            "typeLiteralReplacements":0,"typeInverseExact":True}



def check_packed_unlit_glb(stage, consumer):
    import runpy

    witness, lines = check_packed_node_fixture(
        stage, consumer, "r100-unlit-glb.test.mjs", 20)
    guard = runpy.run_path(str(ROOT / "scripts/r100-unlit-glb/verify-sdk-corrected.py"))
    receipt = guard["sdk_observation"]("\n".join(lines) + "\n")
    assert witness["sourceFixtureSha256"] == receipt["sourceFixtureSha256"]
    assert witness["installedFixtureSha256"] == receipt["installedFixtureSha256"]
    assert witness["literalReplacements"] == 4 and witness["inverseExact"]
    return {**witness, **receipt}


def check_packed_ply_face_ushort(stage, consumer):
    import runpy

    witness, lines = check_packed_node_fixture(
        stage, consumer, "r101-ply-face-ushort.test.mjs", 28)
    path = ROOT / "scripts/verify-r101-ply-face-ushort.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "8ac7beba0dab52f1a3e399c0f3f6fd986671694b2b79f15092db22175d7fb4b5"
    guard = runpy.run_path(str(path))
    assert witness["sourceFixtureSha256"] == guard["SOURCE_SHA"]
    assert witness["installedFixtureSha256"] == guard["INSTALLED_SHA"]
    assert witness["literalReplacements"] == 4 and witness["inverseExact"]
    receipt = guard["web_guard"]("green", "\n".join(lines) + "\n", "", 0)
    return {**witness, **receipt}


def check_packed_pcd_rgba(stage, consumer):
    # Keep the actual installed TAP stderr separate and require all frozen
    # tests, literal marker rows and their inverse OLD wire projection.
    import runpy

    path = ROOT / "scripts/verify-r102-pcd-rgba-v2.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "d1ff6bb11a6ae60f8c4acc2a19e218f7a962fdbab6b49f65389f10b530d40b23"
    guard = runpy.run_path(str(path))
    name = "r102-pcd-rgba.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    receipt = guard["web_guard"]("green", result.stdout, result.stderr,
                                 result.returncode)
    assert receipt["markerSha256"] == "18c5e36e41613cf53fb6d5f86fd016008ded48ff6ae2567fcb6a2d8254363666"
    assert receipt["inverseOldMarkerSha256"] == guard["OLD_WEB_SHA"]
    return {"sourceFixtureSha256": guard["SOURCE_SHA"],
            "installedFixtureSha256": guard["INSTALLED_SHA"],
            **receipt, "actualStderrEmpty": True}


def check_packed_hdr_legacy_rle(stage, consumer):
    # The real installed test retains exact HDR frame markers and all intended
    # old malformed domains. No synthetic TAP or second package build.
    import runpy

    path = ROOT / "scripts/verify-r103-hdr-legacy-rle.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "e0ac2e601b1e9fe6e6c99223b7017dee78384362d57136902a3815827b0672a2"
    guard = runpy.run_path(str(path))
    name = "r103-hdr-legacy-rle.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    receipt = guard["web_guard"]("green", result.stdout, result.stderr,
                                 result.returncode)
    assert receipt["markerSha256"] == "7bff1efb141973c4a82befb739e5d9fdca798fc942e7bdd9255588c3f84381ee"
    assert receipt["inverseOldMarkerSha256"] == guard["OLD_WEB_SHA"]
    return {"sourceFixtureSha256": guard["SOURCE_SHA"],
            "installedFixtureSha256": guard["INSTALLED_SHA"],
            "literalReplacements": 4, "inverseExact": True,
            **receipt, "actualStderrEmpty": True}



def check_packed_dds_bc2(stage, consumer):
    # Execute the exact frozen source fixture through the canonical package,
    # with only the four literal reversible import/wasm URL substitutions.
    import runpy

    path = ROOT / "scripts/verify-r104-dds-bc2-web.py"
    native_guard = ROOT / "scripts/verify-r104-dds-bc2.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "8dd8a8fd0958485972c070e3afdf0b68381215ffbc643ba383e3bf9ce06b3436"
    assert hashlib.sha256(native_guard.read_bytes()).hexdigest() == "799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4"
    guard = runpy.run_path(str(path))
    name = "r104-dds-bc2.test.mjs"
    original = (stage / "test" / name).read_bytes()
    source_sha = "fe09a7c31b15f8c45af026c793737007b4ec20217a432701d3a3411bdbdcfd25"
    installed_sha = "9d63f7d6651c2272c8bfd8b0232b32e23a13d48b027e64c3709b9fa18c298e99"
    assert hashlib.sha256(original).hexdigest() == source_sha
    replacements = (
        (b'"../src/index.ts"', b'"@tria-rs/web"'),
        (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
        (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',
         b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
        (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',
         b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    )
    installed = original
    for before, after in replacements:
        assert installed.count(before) == 1 and installed.count(after) == 0
        installed = installed.replace(before, after)
    assert hashlib.sha256(installed).hexdigest() == installed_sha
    restored = installed
    for before, after in reversed(replacements):
        assert restored.count(after) == 1 and restored.count(before) == 0
        restored = restored.replace(after, before)
    assert restored == original
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    receipt = guard["guard"](ROOT, "new", result.stdout, result.stderr,
                             result.returncode)
    assert receipt["tests"] == receipt["passed"] == 4 and receipt["failed"] == 0
    assert receipt["markers"] == 21 and receipt["desiredTypedNegativeChanges"] == 4
    assert receipt["literalMarkerSha256"] == "0e43884b7a2260d3a7a2613baa728239db91c9866bfbdf049aa1eb86799e7e78"
    marker_prefix = "# R104_BC2_WEB "
    literal_rows = [line.removeprefix(marker_prefix) for line in result.stdout.splitlines()
                    if line.startswith(marker_prefix)]
    assert len(literal_rows) == 21
    assert hashlib.sha256("\n".join(literal_rows).encode()).hexdigest() == receipt["literalMarkerSha256"]
    return {"sourceFixtureSha256": source_sha, "installedFixtureSha256": installed_sha,
            "literalReplacements": 4, "inverseExact": True,
            "literalMarkerRows": literal_rows,
            "priorActualOldArtifact": 18351098198,
            "priorActualOldMarkerSha256": "e6fa46e64b1489899053926f42b52967785a18b48c086d6d9f014e51b1f18a98",
            **receipt, "actualStderrEmpty": True}

def check_packed_morph_quantization(stage, consumer):
    # One genuine installed run against the already built canonical package.
    # The exact shared authored wire corpus is a test input, not a package member.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r105-morph-quantization-ordinary.py"))
    name = "r105-morph-quantization.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    assert not (consumer / name).exists()
    corpus = consumer / "r105-morph-quantization.json"
    assert not corpus.exists()
    corpus.write_bytes(guard["corpus"](ROOT))
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    return guard["installed_observation"](ROOT, result.stdout, result.stderr,
                                           result.returncode)


def check_packed_tga_rgb555(stage, consumer):
    # One genuine installed run against the same canonical package. The
    # shared literal wire corpus is a test input, not a package member.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r106-tga-rgb555-ordinary.py"))
    name = "r106-tga-rgb555.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    assert not (consumer / name).exists()
    corpus = consumer / "r106-tga-rgb555.tsv"
    assert not corpus.exists()
    corpus.write_bytes(guard["corpus"](ROOT))
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    return guard["installed_observation"](ROOT, result.stdout, result.stderr,
                                           result.returncode)


def check_packed_escaped_data_uri(stage, consumer):
    # One actual installed run from the existing canonical package. The
    # shared literal source corpus is a test input, not a package member.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r107-escaped-data-uri-ordinary.py"))
    name = "r107-escaped-data-uri.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    assert not (consumer / name).exists()
    corpus = consumer / "r107-escaped-data-uri.tsv"
    assert not corpus.exists()
    corpus.write_bytes(guard["corpus"](ROOT))
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    return guard["installed_observation"](ROOT, result.stdout, result.stderr,
                                           result.returncode)


def check_packed_bmp32_bgrx(stage, consumer):
    # One actual installed test against the existing canonical package. The
    # literal authored corpus remains a separate test input, not a package member.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r109-bmp32-bgrx-ordinary.py"))
    name = "r109-bmp32-bgrx.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    assert not (consumer / name).exists()
    corpus = consumer / "r109-bmp32-bgrx.tsv"
    assert not corpus.exists()
    corpus.write_bytes(guard["corpus"](ROOT))
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    return guard["installed_observation"](ROOT, result.stdout, result.stderr,
                                           result.returncode)


def check_packed_ply_header_terminator(stage, consumer):
    # One actual installed run from the existing canonical package. The source
    # aggregate already ran the unchanged fixture once with its spec reporter.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r110-ply-header-ordinary.py"))
    name = "r110-ply-header-terminator.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original)
    assert not (consumer / name).exists()
    (consumer / name).write_bytes(installed)
    result = subprocess.run(["node", "--test", "--test-reporter=tap", name],
                            cwd=consumer, capture_output=True, text=True)
    print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", flush=True)
    result.check_returncode()
    return guard["installed_observation"](ROOT, result.stdout, result.stderr,
                                           result.returncode)


def check_packed_tga32_alpha(stage, consumer, evidence):
    # One actual installed TAP run from the existing canonical package. The
    # same authored corpus is a test input, not a package member. Retain raw
    # subprocess evidence before checking its status; never repeat the test.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r111-tga32-alpha-ordinary.py"))
    name = "r111-tga32-alpha.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["installed_fixture"](original, ROOT)
    assert not (consumer / name).exists()
    corpus = consumer / "r111-tga32-alpha.tsv"
    assert not corpus.exists()
    corpus_data = guard["corpus"](ROOT)
    corpus.write_bytes(corpus_data)
    (consumer / name).write_bytes(installed)
    evidence.mkdir(parents=True)
    (evidence / ("source-" + name)).write_bytes(original)
    (evidence / ("installed-" + name)).write_bytes(installed)
    (evidence / corpus.name).write_bytes(corpus_data)
    command = ["node", "--test", "--test-reporter=tap", name]
    (evidence / "installed.command.json").write_text(json.dumps(command) + "\n")
    result = subprocess.run(command, cwd=consumer, capture_output=True)
    (evidence / "installed.stdout").write_bytes(result.stdout)
    (evidence / "installed.stderr").write_bytes(result.stderr)
    (evidence / "installed.exit").write_text(f"{result.returncode}\n")
    stdout, stderr = result.stdout.decode("utf8", errors="strict"), result.stderr.decode("utf8", errors="strict")
    print(stdout, end="", flush=True)
    if stderr:
        print(stderr, end="", flush=True)
    result.check_returncode()
    receipt = guard["installed_observation"](ROOT, stdout, stderr, result.returncode)
    (evidence / "installed-receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def check_packed_stl_facet_boundaries(stage, consumer, evidence):
    # One installed execution of the strict facet boundary fixture, from the
    # same canonical consumer. Preserve raw bytes before checking exit status.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r112-stl-facet-boundaries-ordinary.py"))
    name = "r112-stl-facet-boundaries.test.mjs"
    original = (stage / "test" / name).read_bytes()
    installed = guard["transformed"](original, ROOT)
    target = consumer / name
    corpus = consumer / "r112-stl-facet-boundaries.tsv"
    assert not target.exists() and not corpus.exists()
    corpus_data = guard["corpus"](ROOT)
    corpus.write_bytes(corpus_data)
    target.write_bytes(installed)
    evidence.mkdir(parents=True)
    (evidence / ("source-" + name)).write_bytes(original)
    (evidence / ("installed-" + name)).write_bytes(installed)
    (evidence / corpus.name).write_bytes(corpus_data)
    command = guard["COMMAND"]
    (evidence / "installed.command.json").write_text(json.dumps(command) + "\n")
    result = subprocess.run(command, cwd=consumer, capture_output=True)
    (evidence / "installed.stdout").write_bytes(result.stdout)
    (evidence / "installed.stderr").write_bytes(result.stderr)
    (evidence / "installed.exit").write_text(f"{result.returncode}\n")
    stdout, stderr = result.stdout.decode("utf8", errors="strict"), result.stderr.decode("utf8", errors="strict")
    print(stdout, end="", flush=True)
    if stderr:
        print(stderr, end="", flush=True)
    result.check_returncode()
    receipt = guard["installed_observation"](ROOT, stdout, stderr, result.returncode, target)
    (evidence / "installed-receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def check_packed_tangent_handedness(stage, consumer, archive, report, evidence):
    # One actual installed execution from the already packed canonical consumer.
    # Capture raw output, fixture, and package members even before status checks.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r113-tangent-handedness-ordinary.py"))
    name = "r113-tangent-handedness.test.mjs"
    original = (stage / "test" / name).read_bytes()
    assert original == (ROOT / guard["FIXTURE"]).read_bytes()
    installed = guard["transformed"](original, ROOT)
    target = consumer / name
    corpus = consumer / "r113-tangent-handedness.tsv"
    assert not target.exists() and not corpus.exists()
    corpus_data = guard["corpus"](ROOT)
    corpus.write_bytes(corpus_data)
    target.write_bytes(installed)
    evidence.mkdir(parents=True)
    (evidence / ("source-" + name)).write_bytes(original)
    (evidence / ("installed-" + name)).write_bytes(installed)
    (evidence / corpus.name).write_bytes(corpus_data)
    members, identity = guard["package_origin"](ROOT, archive, report)
    before = guard["installed_inventory"](consumer, stage, members)
    (evidence / "installed-package-members-before.json").write_text(json.dumps(before, sort_keys=True, indent=2) + "\n")
    command = guard["COMMAND"]
    (evidence / "installed.command.json").write_text(json.dumps(command) + "\n")
    try:
        result = subprocess.run(command, cwd=consumer, capture_output=True, timeout=300)
        code, raw, err = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as exc:
        code, raw, err = 124, exc.stdout or b"", exc.stderr or b""
    (evidence / "installed.stdout").write_bytes(raw)
    (evidence / "installed.stderr").write_bytes(err)
    (evidence / "installed.exit").write_text(f"{code}\n")
    after = guard["installed_inventory"](consumer, stage, members)
    assert before == after
    (evidence / "installed-package-members-after.json").write_text(json.dumps(after, sort_keys=True, indent=2) + "\n")
    stdout, stderr = raw.decode("utf8", errors="strict"), err.decode("utf8", errors="strict")
    print(stdout, end="", flush=True)
    if stderr:
        print(stderr, end="", flush=True)
    receipt = guard["installed_observation"](ROOT, stdout, stderr, code, target)
    receipt["currentPackageOrigin"] = identity
    (evidence / "installed-receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def check_packed_mtl_mapd(stage, consumer, archive, report, evidence):
    # One actual installed execution from the already packed canonical consumer.
    # Capture raw output, fixture, and package members even before status checks.
    import runpy

    guard = runpy.run_path(str(ROOT / "scripts/verify-r114-mtl-mapd-ordinary.py"))
    name = "r114-mtl-mapd.test.mjs"
    original = (stage / "test" / name).read_bytes()
    assert original == (ROOT / guard["FIXTURE"]).read_bytes()
    installed = guard["transformed"](original, ROOT)
    target = consumer / name
    corpus = consumer / "r114-mtl-mapd.tsv"
    assert not target.exists() and not corpus.exists()
    corpus_data = guard["corpus"](ROOT)
    corpus.write_bytes(corpus_data)
    target.write_bytes(installed)
    evidence.mkdir(parents=True)
    (evidence / ("source-" + name)).write_bytes(original)
    (evidence / ("installed-" + name)).write_bytes(installed)
    (evidence / corpus.name).write_bytes(corpus_data)
    members, identity = guard["package_origin"](ROOT, archive, report)
    before = guard["installed_inventory"](consumer, stage, members)
    (evidence / "installed-package-members-before.json").write_text(json.dumps(before, sort_keys=True, indent=2) + "\n")
    command = guard["COMMAND"]
    (evidence / "installed.command.json").write_text(json.dumps(command) + "\n")
    try:
        result = subprocess.run(command, cwd=consumer, capture_output=True, timeout=300)
        code, raw, err = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as exc:
        code, raw, err = 124, exc.stdout or b"", exc.stderr or b""
    (evidence / "installed.stdout").write_bytes(raw)
    (evidence / "installed.stderr").write_bytes(err)
    (evidence / "installed.exit").write_text(f"{code}\n")
    after = guard["installed_inventory"](consumer, stage, members)
    assert before == after
    (evidence / "installed-package-members-after.json").write_text(json.dumps(after, sort_keys=True, indent=2) + "\n")
    stdout, stderr = raw.decode("utf8", errors="strict"), err.decode("utf8", errors="strict")
    print(stdout, end="", flush=True)
    if stderr:
        print(stderr, end="", flush=True)
    receipt = guard["installed_observation"](ROOT, stdout, stderr, code, target)
    receipt["currentPackageOrigin"] = identity
    (evidence / "installed-receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out", type=Path, default=ROOT / "dist/npm")
    args.add_argument("--r109-genuine-browser", action="store_true", help="require actual software Chromium WebGL2 recovery in this canonical consumer")
    options = args.parse_args()
    target = options.out.resolve()
    sources=dict(project())
    verify_current(ROOT, set(sources), require_tracked=True)
    target.mkdir(parents=True, exist_ok=True)
    report_path=target / "web-package-report.json"
    report_path.unlink(missing_ok=True)
    npm=shutil.which("npm")
    prefix=PACKAGE.relative_to(ROOT).as_posix()+"/"
    package_sources={name.removeprefix(prefix):path for name,path in sources.items() if name.startswith(prefix)}
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder) / "package"
        # An untracked file in examples/src, or old compiled output, is not a
        # release input. The project inventory already verifies regular paths.
        for name,path in package_sources.items():
            destination=stage / name
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(path,destination)
        assert not (stage / "dist").exists()
        meta=json.loads((stage/"package.json").read_text())
        expected=expected_members(package_sources,meta)
        subprocess.run([npm,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=stage,check=True)
        subprocess.run([npm,"pack","--pack-destination",str(target),"--silent"],cwd=stage,check=True)
        name=meta["name"].removeprefix("@").replace("/","-")+"-"+meta["version"]+".tgz"
        archive=target/name
        package_report=verify_tarball(archive,stage,expected)
        package_report["name"]=meta["name"]
        package_report["version"]=meta["version"]
        package_report["toolchain"]={
            "node":subprocess.check_output(["node","--version"],text=True).strip(),
            "npm":subprocess.check_output([npm,"--version"],text=True).strip(),
            "typescript":subprocess.check_output(["node",str(stage / "node_modules/typescript/bin/tsc"),"--version"],text=True).strip(),
        }
        consumer=Path(folder)/"consumer"
        consumer.mkdir()
        (consumer/"package.json").write_text('{"name":"tria-tarball-test","private":true,"type":"module"}')
        subprocess.run([npm,"install","--offline","--ignore-scripts","--no-audit","--no-fund",str(archive)],
                       cwd=consumer,check=True)
        packed_types=check_packed_types(stage,consumer)
        package_report["primitivePlacementWitness"]=check_packed_primitive_placement(stage,consumer)
        package_report["primitivePlacementWitness"]["types"]=packed_types["r43-primitive-placement.types.ts"]
        package_report["lightInspectionWitness"]=check_packed_light_inspection(stage,consumer)
        package_report["lightInspectionWitness"]["types"]=packed_types["r44-light-inspection.types.ts"]
        package_report["nodeInspectionWitness"]=check_packed_node_inspection(stage,consumer)
        package_report["nodeInspectionWitness"]["types"]=packed_types["r45-node-inspection.types.ts"]
        package_report["mrTextureOwnershipWitness"]=check_packed_mr_texture_ownership(stage,consumer)
        package_report["textureSamplingWitness"]=check_packed_texture_sampling(stage,consumer)
        package_report["textureSamplingWitness"]["types"]=packed_types["r46-texture-sampling.types.ts"]
        package_report["materialAttachmentWitness"]=check_packed_material_attachment(stage,consumer)
        package_report["materialAttachmentWitness"]["types"]=packed_types["r47-material-attachment.types.ts"]
        package_report["modelOwnerWitness"]=check_packed_model_owner(stage,consumer)
        package_report["structuralMaterialWitness"]=check_packed_structural_material(stage,consumer)
        package_report["structuralMaterialWitness"]["types"]=packed_types["r49-structural-material-options.types.ts"]
        package_report["materialOwnerWitness"]=check_packed_material_owner(stage,consumer)
        package_report["textureCommitWitness"]=check_packed_texture_commit(stage,consumer)
        package_report["sharedAbortWitness"]=check_packed_shared_abort(stage,consumer)
        package_report["postProcessStructuralWitness"]=check_packed_post_process_structural(stage,consumer)
        package_report["postProcessStructuralWitness"]["types"]=packed_types["r52-post-process-structural.types.ts"]
        package_report["glbExportWitness"]=check_packed_glb_export(stage,consumer)
        package_report["glbExportWitness"]["types"]=packed_types["r53-export-glb.types.ts"]
        package_report["importedAnimationExportWitness"]=check_packed_imported_animation_export(stage,consumer)


        package_report["hdrEnvironmentWitness"]=check_packed_hdr_environment(stage,consumer)
        package_report["hdrEnvironmentWitness"]["types"]=packed_types["r54-hdr-environment.types.ts"]
        package_report["subtreeCopyWitness"]=check_packed_subtree_copy(stage,consumer)
        package_report["subtreeCopyWitness"]["types"]=packed_types["r55-subtree-copy.types.ts"]
        package_report["geometryReadbackWitness"]=check_packed_geometry_readback(stage,consumer)
        package_report["geometryReadbackWitness"]["types"]=packed_types["r56-geometry-readback.types.ts"]
        package_report["materialVariantsWitness"]=check_packed_material_variants(stage,consumer)
        package_report["materialVariantsWitness"]["types"]=packed_types["r57-material-variants.types.ts"]
        package_report["atomicReparentWitness"]=check_packed_atomic_reparent(stage,consumer)
        package_report["atomicReparentWitness"]["types"]=packed_types["r58-batch-reparent.types.ts"]
        package_report["geometryCloneWitness"]=check_packed_geometry_clone(stage,consumer)
        package_report["geometryCloneWitness"]["types"]=packed_types["r59-geometry-clone.types.ts"]
        package_report["textureSnapshotWitness"]=check_packed_texture_snapshot(stage,consumer)
        package_report["textureSnapshotWitness"]["types"]=packed_types["r60-texture-readpixels.types.ts"]
        package_report["indexSnapshotWitness"]=check_packed_index_snapshot(stage,consumer)
        package_report["recomputeNormalsWitness"]=check_packed_recompute_normals(stage,consumer)
        package_report["recomputeNormalsWitness"]["types"]=packed_types["r62-recompute-smooth-normals.types.ts"]
        package_report["materialCloneWitness"]=check_packed_material_clone(stage,consumer)
        package_report["materialCloneWitness"]["types"]=packed_types["r63-material-clone.types.ts"]
        package_report["transformSnapshotWitness"]=check_packed_transform_snapshot(stage,consumer)
        package_report["transformSnapshotWitness"]["types"]=packed_types["r64-transform-snapshot.types.ts"]
        package_report["textureCloneWitness"]=check_packed_texture_clone(stage,consumer)
        package_report["textureCloneWitness"]["types"]=packed_types["r65-texture-clone.types.ts"]
        package_report["compatibleGeometryMergeWitness"]=check_packed_geometry_merge(stage,consumer)
        package_report["compatibleGeometryMergeWitness"]["types"]=packed_types["r66-geometry-merge.types.ts"]
        package_report["geometryAffineWitness"]=check_packed_geometry_affine(stage,consumer)
        package_report["geometryAffineWitness"]["types"]=packed_types["r67-geometry-affine.types.ts"]
        package_report["textureColorSpaceWitness"]=check_packed_texture_colorspace(stage,consumer)
        package_report["textureColorSpaceWitness"]["types"]=packed_types["r68-texture-colorspace.types.ts"]
        package_report["stlGeometryWitness"]=check_packed_stl_geometry(stage,consumer)
        package_report["stlGeometryWitness"]["types"]=packed_types["r69-stl-geometry.types.ts"]
        package_report["orthographicCameraWitness"]=check_packed_orthographic_camera(stage,consumer)
        package_report["orthographicCameraWitness"]["types"]=packed_types["r69-orthographic-camera.types.ts"]
        package_report["rawRayPickingWitness"]=check_packed_raw_ray(stage,consumer)
        package_report["rawRayPickingWitness"]["types"]=packed_types["r70-raw-ray.types.ts"]
        package_report["drawLayerMasksWitness"]=check_packed_draw_layers(stage,consumer)
        package_report["drawLayerMasksWitness"]["types"]=packed_types["r71-draw-layers.types.ts"]
        package_report["localWorldPointsWitness"]=check_packed_local_world(stage,consumer)
        package_report["localWorldPointsWitness"]["types"]=packed_types["r72-local-world.types.ts"]
        package_report["manualMorphWeightsWitness"]=check_packed_manual_morph(stage,consumer)
        package_report["manualMorphWeightsWitness"]["types"]=packed_types["r73-manual-morph.types.ts"]
        package_report["orderedDrawHitsWitness"]=check_packed_draw_hits(stage,consumer)
        package_report["orderedDrawHitsWitness"]["types"]=packed_types["r74-draw-hits.types.ts"]
        package_report["objSidecarsWitness"]=check_packed_obj_sidecars(stage,consumer)
        package_report["objSidecarsWitness"]["types"]=packed_types["r74-obj-sidecars.types.ts"]
        package_report["staticGeometryAtWitness"]=check_packed_static_geometry_at(stage,consumer)
        package_report["staticGeometryAtWitness"]["types"]=packed_types["r75-geometry-at.types.ts"]
        package_report["plyGeometryWitness"]=check_packed_ply_geometry(stage,consumer)
        package_report["plyGeometryWitness"]["types"]=packed_types["r75-ply-geometry.types.ts"]
        package_report["positionRangeWitness"]=check_packed_position_range(stage,consumer)
        package_report["positionRangeWitness"]["types"]=packed_types["r76-position-range.types.ts"]
        package_report["spzV3Witness"]=check_packed_spz_v3(stage,consumer)
        package_report["spzV3Witness"]["types"]=packed_types["r76-spz-v3.types.ts"]
        package_report["plyExportWitness"]=check_packed_ply_export(stage,consumer)
        package_report["plyExportWitness"]["types"]=packed_types["r77-ply-export.types.ts"]
        package_report["asymmetricOrthographicBoundsWitness"]=check_packed_asymmetric_orthographic_bounds(stage,consumer)
        package_report["asymmetricOrthographicBoundsWitness"]["types"]=packed_types["r77-orthographic-bounds.types.ts"]
        package_report["rawPointPixelWitness"]=check_packed_raw_point_pixel(stage,consumer)
        package_report["rawPointPixelWitness"]["types"]=packed_types["r78-raw-point-pixel.types.ts"]
        package_report["geometryAttributesWitness"]=check_packed_geometry_attributes(stage,consumer)
        package_report["geometryAttributesWitness"]["types"]=packed_types["r79-geometry-attributes.types.ts"]
        package_report["textureRegionWitness"]=check_packed_texture_region(stage,consumer)
        package_report["textureRegionWitness"]["types"]=packed_types["r80-texture-region.types.ts"]
        package_report["screenWorldWitness"]=check_packed_screen_world(stage,consumer)
        package_report["screenWorldWitness"]["types"]=packed_types["r81-screen-world.types.ts"]
        package_report["stlExportWitness"]=check_packed_stl_export(stage,consumer)
        package_report["stlExportWitness"]["types"]=packed_types["r81-stl-export.types.ts"]
        package_report["normalWorldWitness"]=check_packed_normal_world(stage,consumer)
        package_report["normalWorldWitness"]["types"]=packed_types["r82-normal-world.types.ts"]
        package_report["pcdGeometryWitness"]=check_packed_pcd_geometry(stage,consumer)
        package_report["pcdGeometryWitness"]["types"]=packed_types["r82-pcd-geometry.types.ts"]
        package_report["partLayerMaskWitness"]=check_packed_part_layer_mask(stage,consumer)
        package_report["partLayerMaskWitness"]["types"]=packed_types["r83-part-layer-mask.types.ts"]
        package_report["authoredCamerasWitness"]=check_packed_authored_cameras(stage,consumer)
        package_report["authoredCamerasWitness"]["types"]=packed_types["r83-authored-cameras.types.ts"]
        package_report["cameraViewMatricesWitness"]=check_packed_camera_view_matrices(stage,consumer)
        package_report["cameraViewMatricesWitness"]["types"]=packed_types["r84-camera-view-matrices.types.ts"]
        package_report["objExportWitness"]=check_packed_obj_export(stage,consumer)
        package_report["objExportWitness"]["types"]=packed_types["r84-obj-export.types.ts"]
        package_report["drawSurfaceWitness"]=check_packed_draw_surface(stage,consumer)
        package_report["drawSurfaceWitness"]["types"]=packed_types["r85-draw-surface.types.ts"]
        package_report["objCrossingWitness"]=check_packed_obj_crossing(stage,consumer)
        package_report["closestSurfacePointWitness"]=check_packed_closest_surface_point(stage,consumer)
        package_report["closestSurfacePointWitness"]["types"]=packed_types["r86-closest-surface.types.ts"]
        package_report["modelAnimationActionsWitness"]=check_packed_model_animation_actions(stage,consumer)
        package_report["modelAnimationActionsWitness"]["types"]=packed_types["r87-model-actions.types.ts"]
        package_report["tangentRegenerationWitness"]=check_packed_tangent_regeneration(stage,consumer)
        package_report["tangentRegenerationWitness"]["types"]=packed_types["r88-tangent-regeneration.types.ts"]
        package_report["visibilitySnapshotWitness"]=check_packed_visibility_snapshot(stage,consumer)
        package_report["visibilitySnapshotWitness"]["types"]=packed_types["r89-visibility-snapshot.types.ts"]
        package_report["pcdExportWitness"]=check_packed_pcd_export(stage,consumer)
        package_report["pcdExportWitness"]["types"]=packed_types["r89-pcd-export.types.ts"]
        package_report["textureMetadataWitness"]=check_packed_texture_metadata(stage,consumer)
        package_report["textureMetadataWitness"]["types"]=packed_types["r90-texture-metadata.types.ts"]
        package_report["partBindingsWitness"]=check_packed_part_bindings(stage,consumer)
        package_report["partBindingsWitness"]["types"]=packed_types["r91-part-bindings.types.ts"]
        package_report["plyConnectivityWitness"]=check_packed_ply_connectivity(stage,consumer)
        package_report["partReplacementWitness"]=check_packed_part_replacement(stage,consumer)
        package_report["partReplacementWitness"]["types"]=packed_types["r92-part-replacement.types.ts"]
        package_report["stlMagicsExportWitness"]=check_packed_stl_magics_export(stage,consumer)
        package_report["stlMagicsExportWitness"]["types"]=packed_types["r92-stl-magics-export.types.ts"]
        package_report["colorRangeWitness"]=check_packed_color_range(stage,consumer)
        package_report["colorRangeWitness"]["types"]=packed_types["r93-color-range.types.ts"]
        package_report["pcdOrganizedWitness"]=check_packed_pcd_organized(stage,consumer)
        package_report["textureMaterialUsesWitness"]=check_packed_texture_material_uses(stage,consumer)
        package_report["textureMaterialUsesWitness"]["types"]=packed_types["r94-texture-material-uses.types.ts"]
        package_report["plyEdgeExportWitness"]=check_packed_ply_edge_export(stage,consumer)
        package_report["plyEdgeExportWitness"]["types"]=packed_types["r94-ply-edge-export.types.ts"]
        package_report["vertexAttributeRangeWitness"]=check_packed_vertex_attribute_range(stage,consumer)
        package_report["vertexAttributeRangeWitness"]["types"]=packed_types["r95-vertex-attribute-range.types.ts"]
        package_report["xyzImportWitness"]=check_packed_xyz_import(stage,consumer)
        package_report["xyzImportWitness"]["types"]=packed_types["r95-xyz-import.types.ts"]
        package_report["resourceUsesWitness"]=check_packed_resource_uses(stage,consumer)
        package_report["resourceUsesWitness"]["types"]=packed_types["r96-resource-uses.types.ts"]
        package_report["vtkImportWitness"]=check_packed_vtk_import(stage,consumer)
        package_report["vtkImportWitness"]["types"]=packed_types["r96-vtk-import.types.ts"]
        package_report["partBatchWitness"]=check_packed_part_batch(stage,consumer)
        package_report["partBatchWitness"]["types"]=packed_types["r97-part-batch.types.ts"]
        package_report["voxImportWitness"]=check_packed_vox_import(stage,consumer)
        package_report["voxImportWitness"]["types"]=packed_types["r97-vox-import.types.ts"]
        package_report["worldMatrixEditWitness"]=check_packed_world_matrix_edit(stage,consumer)
        package_report["worldMatrixEditWitness"]["types"]=packed_types["r98-world-matrix.types.ts"]
        package_report["sceneSelectionWitness"]=check_packed_scene_selection(stage,consumer)
        package_report["sceneSelectionWitness"]["types"]=packed_types["r98-scene-selection.types.ts"]
        package_report["hierarchySnapshotWitness"]=check_packed_hierarchy_snapshot(stage,consumer)
        package_report["hierarchySnapshotWitness"]["types"]=packed_types["r99-hierarchy-snapshot.types.ts"]
        package_report["staticBranchGlbWitness"]=check_packed_static_branch_glb(stage,consumer,target/"r99-static-branch-transport")
        package_report["staticBranchGlbWitness"]["types"]=packed_types["r99-static-branch-glb.types.ts"]
        package_report["lightBindingWitness"]=check_packed_light_binding(stage,consumer)
        package_report["unlitGlbWitness"]=check_packed_unlit_glb(stage,consumer)
        package_report["plyFaceUshortWitness"]=check_packed_ply_face_ushort(stage,consumer)
        package_report["pcdRgbaWitness"]=check_packed_pcd_rgba(stage,consumer)
        package_report["hdrLegacyRleWitness"]=check_packed_hdr_legacy_rle(stage,consumer)
        package_report["ddsBc2Witness"]=check_packed_dds_bc2(stage,consumer)
        package_report["morphQuantizationWitness"]=check_packed_morph_quantization(stage,consumer)
        package_report["tgaRgb555Witness"]=check_packed_tga_rgb555(stage,consumer)
        package_report["escapedDataUriWitness"]=check_packed_escaped_data_uri(stage,consumer)
        package_report["bmp32BgrxWitness"]=check_packed_bmp32_bgrx(stage,consumer)
        package_report["plyHeaderTerminatorWitness"]=check_packed_ply_header_terminator(stage,consumer)
        package_report["tga32AlphaWitness"]=check_packed_tga32_alpha(
            stage, consumer, target.parent / "r111-sdk" / "tga32")
        package_report["stlFacetBoundaryWitness"]=check_packed_stl_facet_boundaries(
            stage, consumer, target.parent / "r112-sdk" / "stl")
        package_report["tangentHandednessWitness"]=check_packed_tangent_handedness(
            stage, consumer, archive, package_report, target.parent / "r113-sdk" / "tangent")
        package_report["mtlMapdWitness"]=check_packed_mtl_mapd(
            stage, consumer, archive, package_report, target.parent / "r114-sdk" / "mapd")
        package_report["lightBindingWitness"]["types"]=packed_types["r100-light-binding.types.ts"]
        package_report["indexRangeWitness"]=check_packed_index_range(stage,consumer)
        package_report["indexRangeWitness"]["types"]=packed_types["r101-index-range.types.ts"]
        package_report["indexRangeIntrinsicsWitness"]=check_packed_index_range_intrinsics(stage,consumer)
        package_report["indexRangeUpdateWitness"]=check_packed_index_range_update(stage,consumer)
        package_report["indexRangeUpdateWitness"]["types"]=packed_types["r102-index-range-update.types.ts"]
        package_report["indexRangeUpdateIntrinsicsWitness"]=check_packed_index_range_update_intrinsics(stage,consumer)
        package_report["textureReadRegionWitness"]=check_packed_texture_read_region(stage,consumer)
        package_report["textureReadRegionWitness"]["types"]=packed_types["r103-texture-read-region.types.ts"]
        package_report["uvRangeUpdateWitness"]=check_packed_uv_range_update(stage,consumer)
        package_report["uvRangeUpdateWitness"]["types"]=packed_types["r104-uv-range-update.types.ts"]
        package_report["nodeDirectionWitness"]=check_packed_node_direction(stage,consumer)
        package_report["nodeDirectionWitness"]["types"]=packed_types["r105-node-direction.types.ts"]
        package_report["transformBatchWitness"]=check_packed_transform_batch(stage,consumer)
        package_report["transformBatchWitness"]["types"]=packed_types["r106-transform-batch.types.ts"]
        package_report["batchTransportWitness"]=check_packed_batch_transport(stage,consumer)
        package_report["batchTransportWitness"]["types"]=packed_types["r107-batch-transport.types.ts"]
        package_report["gl2GenerationWitness"]=check_packed_gl2_generation(
            stage, consumer, target.parent / "r109-sdk" / "node")
        package_report["orbitOptionAdmissionWitness"]=check_packed_orbit(
            stage, consumer, archive, package_report, target.parent / "r110-sdk" / "orbit")
        package_report["animationSelfStopWitness"]=check_packed_animation(
            stage, consumer, archive, package_report, target.parent / "r111-sdk" / "animation")
        package_report["perspectiveSnapshotWitness"]=check_packed_perspective(
            stage, consumer, archive, package_report, target.parent / "r112-sdk" / "perspective")
        package_report["primitivePlacementAdmissionWitness"]=check_packed_primitive_admission(
            stage, consumer, archive, package_report, target.parent / "r113-sdk" / "primitive-admission")
        package_report["orthographicFitWitness"]=check_packed_orthographic_fit(
            stage, consumer, archive, package_report, target.parent / "r114-sdk" / "orthographic-fit")
        path=ROOT/"scripts/verify-r109-text-ordinary.py"
        guard_source=path.read_bytes()
        assert hashlib.sha256(guard_source).hexdigest()=="56ffb8678163d0d31a20171efa0a7e9e616d1a518368cefee0f419cdd4ebe756"
        guard={"__name__":"r109_text_ordinary_guard"}
        exec(compile(guard_source,str(path),"exec"),guard)
        package_report["textGeometryWitness"]=guard["packed"](stage,consumer)
        package_report["textGeometryWitness"]["types"]=packed_types["r109-text-geometry.types.ts"]
        (consumer/"run.mjs").write_text("""import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
for(const [entry,wasm] of [['@tria-rs/web','tria_wasm'],['@tria-rs/web/gpu','tria_wasm_gpu']]){
  const {initTriaSync,TriaEngine}=await import(entry);
  initTriaSync(readFileSync(new URL(import.meta.resolve('@tria-rs/web/wasm/'+wasm+'_bg.wasm'))));
  const e=new TriaEngine(48,48);
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  e.scene.addPrimitive('ball','sphere',e.materials.create({baseColor:[1,0.3,0.1,1]}));
  const bytes=e.renderCpu();
  assert.equal(bytes.length,48*48*4);
  assert.notDeepEqual([...bytes.slice(0,3)],[...bytes.slice((24*48+24)*4,(24*48+24)*4+3)]);
  e.dispose();
  console.log(entry+': tarball import, WASM init, 48x48 render passed');
}
""", encoding="utf8")
        subprocess.run(["node","run.mjs"],cwd=consumer,check=True)
        examples=consumer / "node_modules/@tria-rs/web/examples"
        # Compare the fixture-free CPU quickstart from the clean built source
        # stage against the exact installed package; both use public exports.
        first_source=Path(folder) / "first-source"
        first_output=consumer / "first-output"
        subprocess.run(["node",str(stage / "examples/first.mjs"),str(first_source)],cwd=stage,check=True)
        subprocess.run(["node",str(examples / "first.mjs"),str(first_output)],cwd=consumer,check=True)
        first=json.loads((first_output / "witness.json").read_text())
        assert first==json.loads((first_source / "witness.json").read_text())
        assert first["backend"]=="cpu" and first["viewport"]==[192,144]
        assert 0<first["changedPixels"]<192*144 and first["hit"]["node"]=="Copper sphere"
        assert first["hit"]["primitive"]["kind"]=="triangle" and first["pixel"]==[96,72]
        lo,hi=first["pixelBounds"]["min"],first["pixelBounds"]["max"]
        assert 0<lo[0]<=hi[0]<191 and 0<lo[1]<=hi[1]<143
        check_png(first_output,first,192,144)
        assert (first_output/first["image"]).read_bytes()==(first_source/first["image"]).read_bytes()
        package_report["firstCpuWitness"]=first
        print("Packed fixture-free CPU quickstart: exact source/installed PNG and JSON")
        sizes=json.loads(subprocess.check_output(["node",str(examples / "wasm-size.mjs")],cwd=consumer,text=True))
        packed_by_path={entry["path"]:entry for entry in package_report["files"]}
        for kind,file in (("cpu","tria_wasm_bg.wasm"),("gpu","tria_wasm_gpu_bg.wasm")):
            measured=sizes[kind]
            assert measured["file"]==file
            packed=packed_by_path["wasm/"+file]
            assert measured["bytes"]==packed["bytes"] and measured["sha256"]==packed["sha256"]
            assert measured["gzipBytes"]>0
        package_report["wasm"]=sizes
        # Exercise the documented first-use command against the actual installed
        # package, not its source entry point or a copied WASM-only fixture.
        fixture=ROOT / "crates/tria-assets/fixtures/ribbon.glb"
        output=consumer / "ribbon-output"
        example=consumer / "node_modules/@tria-rs/web/examples/ribbon.mjs"
        subprocess.run(["node", str(example), str(fixture), str(output)], cwd=consumer, check=True)
        report=json.loads((output / "witness.json").read_text())
        assert report["backend"]=="cpu" and report["viewport"]==[192,144]
        assert report["asset"]=={"bytes":fixture.stat().st_size,
                                "sha256":hashlib.sha256(fixture.read_bytes()).hexdigest(), "warnings":[]}
        assert report["clip"]=={"name":"Lift and billow", "duration":1}
        poses=report["poses"]
        assert [(p["time"],p["liftY"],p["bounds"]["size"]) for p in poses]==[
            (0,0,[2,1,0]), (.5,.5,[2,1.5,.5]), (1,1,[2,2,1])]
        assert [p["hit"] for p in poses]==[
            {"node":"Ribbon","primitive":{"kind":"triangle","index":i}} for i in range(3)]
        assert all(0<p["changedPixels"]<=192*144 for p in poses)
        for pose in poses:
            lo,hi=pose["pixelBounds"]["min"],pose["pixelBounds"]["max"]
            assert 0<lo[0]<=hi[0]<191 and 0<lo[1]<=hi[1]<143
        assert len({p["rgbaSha256"] for p in poses})==3
        assert len({p["pngSha256"] for p in poses})==3
        for pose in poses:
            check_png(output,pose,192,144)
        package_report["ribbonWitness"]=report
        print("Packed ribbon example: CPU PNGs, all three pose bounds and geometric picks passed")
        # The task finder runs its six public learning recipes on this same
        # immutable offline consumer, without packing or installing again.
        if options.r109_genuine_browser:
            package_report["gl2GenuineBrowserWitness"]=check_genuine_gl2_generation(
                consumer, archive, package_report, target.parent / "r109-sdk" / "genuine")
        report_text=json.dumps(package_report,indent=2)+"\n"
        task_report=Path(folder) / "task-package-report.json"
        task_report.write_text(report_text)
        subprocess.run(["node",str(ROOT / "scripts/pages-tasks/run-snippets.mjs"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # The existing clip card's optional follow-on is one separate actual
        # local learning exercise, not a seventh task-card or SDK unit test.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-animation-export.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # One separate stored-mesh lesson on the same immutable consumer,
        # not another SDK test or canonical task card.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-mesh-snapshot.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # Separate original authored colorway lesson; not an SDK unit test.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-material-variant-lesson.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # Separate atomic-grouping lesson on the same exact installed package.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-atomic-grouping.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # Separate static geometry uniqueness lesson on the same exact installed package.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-unique-geometry.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # Separate stored decoded texture lesson on the same exact installed package.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-texture-inspection.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # Separate structural scene JSON save/reopen lesson on the same exact installed package.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-scene-json-lesson.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        # Separate stored base normal repair lesson on the same exact installed package.
        subprocess.run([sys.executable,str(ROOT / "scripts/pages-tasks/verify-normal-repair-lesson.py"),
                        str(consumer),str(task_report)],cwd=consumer,check=True)
        report_path.write_text(report_text)
        print(f"Verified packed consumer: {archive.name} ({package_report['archiveBytes']} compressed bytes, "
              f"{package_report['unpackedBytes']} unpacked, {len(package_report['files'])} files)")
        print("Byte-derived package/WASM report:",report_path)
if __name__=="__main__":
    main()
