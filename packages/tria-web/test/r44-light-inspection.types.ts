// Compile-only installed package consumer. Do not execute declared engines.
import type { TriaEngine as BaseEngine, LightValues as BaseLight } from "@tria-rs/web";
import type { TriaEngine as AssetEngine, LightValues as AssetLight } from "@tria-rs/web/gpu";
declare const base: BaseEngine;
declare const assets: AssetEngine;
const a: BaseLight = base.lights.get(3);
const b: AssetLight = assets.lights.get(3);
for (const light of [a,b]) {
  const intensity: number = light.intensity;
  const color: readonly [number,number,number] = light.color;
  switch (light.kind) {
    case "directional": {
      const direction: readonly [number,number,number] = light.direction;
      void direction;
      break;
    }
    case "point": {
      const range: number = light.range;
      const position: readonly [number,number,number] = light.position;
      void range; void position;
      break;
    }
    case "spot": {
      const angles: [number,number] = [light.innerAngle,light.outerAngle];
      const direction: readonly [number,number,number] = light.direction;
      void angles; void direction;
      break;
    }
    case "rect": {
      const dimensions: [number,number] = [light.width,light.height];
      const rotation: readonly [number,number,number,number] = light.rotation;
      void dimensions; void rotation;
      break;
    }
  }
  void intensity; void color;
}
// R44_NEGATIVE_TYPES — compile these only with the new public declarations.
for (const engine of [base,assets]) {
  const light = engine.lights.get(3);
  // @ts-expect-error The getter has no attachment ID.
  light.node;
  // @ts-expect-error The getter has no shadow ownership field.
  light.castShadow;
  // @ts-expect-error Readonly snapshot tuple.
  light.color[0] = 1;
  // @ts-expect-error Must pass numeric light ID.
  engine.lights.get("3");
  if (light.kind === "point") {
    // @ts-expect-error Point lights do not have a rectangular orientation.
    light.rotation;
  }
  if (light.kind === "rect") {
    // @ts-expect-error Rectangular lights do not have a spot cone.
    light.innerAngle;
  }
}
