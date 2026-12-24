import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(bytes("")); gpu.initTriaSync(bytes("_gpu")); });

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  for (const style of ["line", "point"]) {
    test(`${kind}: invalid ${style} size is not the explicit null/removal sentinel`, () => {
      const engine = new sdk.TriaEngine(64, 64);
      try {
        engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
        const initial = style === "line" ? { width: 12 } : { size: [12, 12], units: "pixels" };
        const material = engine.materials.create({ unlit: true, baseColor: [1, 0, 0, 1], [style]: initial });
        if (style === "line") {
          const geometry = engine.geometries.create({ positions: [-1, 0, 0, 1, 0, 0], topology: "lines" });
          engine.scene.addMesh("line", geometry, material);
        } else {
          engine.scene.addPrimitive("point", "point", material);
        }
        const materialBefore = engine.materials.get(material), picture = engine.renderCpu();
        const hit = engine.pickPixel(32, 35);
        assert.equal(hit.primitive.kind, "flatTriangle");

        const invalid = style === "line" ? { width: NaN } : { size: [NaN, 12], units: "pixels" };
        assert.throws(
          () => engine.materials.update(material, { baseColor: [0, 1, 0, 1], [style]: invalid }),
          /line\.width|point\.size/,
        );
        assert.deepEqual(engine.materials.get(material), materialBefore, "the whole edit is rejected");
        assert.deepEqual(engine.renderCpu(), picture);
        assert.deepEqual(engine.pickPixel(32, 35), hit);

        assert.throws(() => engine.materials.create({ [style]: invalid }), /line\.width|point\.size/);
        if (style === "point") {
          // The scalar point-size shorthand has the same first-field sentinel.
          assert.throws(() => engine.materials.update(material, { point: { size: NaN } }), /point\.size/);
          assert.throws(() => engine.materials.create({ point: { size: NaN } }), /point\.size/);
          assert.deepEqual(engine.materials.get(material), materialBefore);
          assert.deepEqual(engine.renderCpu(), picture);
        }
        const next = engine.materials.create({ unlit: true });
        assert.equal(next, material + 1, "a failed create allocates no public ID");
        engine.materials.remove(next);

        const badTail = style === "line" ? { width: 12, dash: NaN } : { size: [12, NaN], units: "pixels" };
        assert.throws(() => engine.materials.update(material, { [style]: badTail }), /line\.dash|point\.size/);
        assert.deepEqual(engine.materials.get(material), materialBefore);

        // A normal style update and the documented null removal remain valid.
        const changed = style === "line" ? { width: 16 } : { size: 16, units: "pixels" };
        engine.materials.update(material, { baseColor: [0, 1, 0, 1], [style]: changed });
        assert.notEqual(engine.materials.get(material)[style], null);
        assert.equal(engine.pickPixel(32, 35).primitive.kind, "flatTriangle");
        engine.materials.update(material, { [style]: null });
        assert.equal(engine.materials.get(material)[style], null);
        assert.equal(engine.pickPixel(32, 35), null);
      } finally { engine.dispose(); }
    });
  }
}
