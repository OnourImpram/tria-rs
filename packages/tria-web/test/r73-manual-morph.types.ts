import {Model} from "@tria-rs/web/gpu";
declare const model: Model;
const weights: Float32Array = model.getMorphWeights(1);
const same: Model = model.setMorphWeights(1,[0.25,0.75] as const);
weights[0] = 0.5;
void [weights,same];
// @ts-expect-error numeric node identity
model.getMorphWeights("A");
// @ts-expect-error no string weight
model.setMorphWeights(1,[0.25,"0.75"]);
