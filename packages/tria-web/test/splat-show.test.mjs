import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { TriaEngine, initTriaSync } from "../src/index.ts";

before(() => {
  initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
});

const splat = (x, red) => Float32Array.of(x, 0, 0, 0.3, 0.3, 0.3, 0, 0, 0, 1, red, 0.4, 0.1, 1);

function withEngine(run) {
  const engine = new TriaEngine(64, 64);
  try {
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    const red = (x, y = 32) => engine.renderCpu()[4 * (64 * y + x)];
    run(engine, red);
  } finally {
    engine.dispose();
  }
}

test("a shown cloud needs one call for all cameras and for later clouds", () => {
  withEngine((engine, red) => {
    const dark = red(32);
    engine.splats.loadPacked(splat(0, 1));
    assert.equal(red(32), dark, "loading alone draws nothing");
    assert.equal(engine.splats.show(), engine.splats);
    assert.ok(red(32) > 150);
    engine.camera.lookAt({ eye: [-1, 0, 4], target: [-1, 0, 0] });
    assert.ok(red(32) < 100 && red(50) > 120);
    engine.splats.loadPacked(splat(-1, 0.9));
    assert.ok(red(32) > 120);
    engine.splats.hide();
    assert.equal(red(32), dark);
    engine.splats.show();
    assert.ok(red(32) > 120);
  });
});

test("place and color space are those of the options", () => {
  withEngine((engine, red) => {
    engine.splats.loadPacked(splat(0.6, 0.5));
    engine.splats.show({ euler: [0, 0, Math.PI], scale: 1.5, position: [0.1, 0, 0] });
    const linear = red(18);
    assert.ok(linear > 100 && red(46) < linear);
    engine.splats.show({ rotation: [0, 0, 1, 0], scale: [1.5, 1.5, 1.5], position: [0.1, 0, 0], colorSpace: "srgb" });
    assert.ok(red(18) < linear - 10, "0.5 as sRGB is darker than 0.5 as light");
  });
});

test("wrong options change nothing", () => {
  withEngine((engine, red) => {
    engine.splats.loadPacked(splat(0, 1));
    engine.splats.show();
    const before = red(32);
    for (const bad of [
      { colorSpace: "p3" }, { colour: "srgb" }, { position: [0, 0] }, { scale: 0 },
      { position: [NaN, 0, 0] }, { rotation: [0, 0, 0, 0] }, { rotation: [0, 0, 0, 1], euler: [0, 0, 0] },
    ]) assert.throws(() => engine.splats.show(bad), JSON.stringify(bad));
    assert.equal(red(32), before);
  });
  const engine = new TriaEngine(8, 8);
  engine.dispose();
  assert.throws(() => engine.splats.show());
  assert.throws(() => engine.splats.hide());
});

test("hide clears a projected cloud as well", () => withEngine((engine, red) => {
  const blank = red(32);
  engine.splats.loadPacked(splat(0, 1));
  assert.equal(engine.splats.project(), 1);
  assert.ok(red(32) > blank + 50);
  engine.splats.hide();
  assert.equal(red(32), blank);
}));

test("show reads inherited options and one factor for the scale", () => withEngine((engine, red) => {
  engine.splats.loadPacked(splat(0, 1));
  const blank = red(4);
  assert.throws(() => engine.splats.show(Object.create({ position: [Number.NaN, 0, 0] })));
  assert.equal(red(32), blank);
  engine.splats.show(Object.create({ position: [50, 0, 0], colorSpace: "srgb" }));
  assert.equal(red(32), blank, "moved out of the picture");
  engine.splats.show({ scale: 3 });
  assert.ok(red(14) > blank + 10, "three times as large");
}));
