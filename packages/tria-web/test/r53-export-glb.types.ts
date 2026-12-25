// Installed public declarations, not checkout paths.
import type { TriaEngine as BaseEngine, GlbExportOptions as BaseOptions } from "@tria-rs/web";
import type { TriaEngine as AssetEngine, GlbExportOptions as AssetOptions } from "@tria-rs/web/gpu";
declare const base: BaseEngine, assets: AssetEngine;
const baseOptions: BaseOptions = {camera:false};
const assetOptions: AssetOptions = {camera:true};
const a: Uint8Array = base.exportGlb(baseOptions);
const b: Uint8Array = assets.exportGlb(assetOptions);
void a; void b;
for (const e of [base, assets]) {
  const bytes: Uint8Array = e.exportGlb();
  void bytes;
  // @ts-expect-error Camera is a Boolean policy, not a string.
  e.exportGlb({camera:"false"});
  // The imported-animation option is explicit (the base module rejects true at runtime).
  const animated: Uint8Array = e.exportGlb({animations:true});
  void animated;
  // @ts-expect-error Animation export is a Boolean policy, not a string.
  e.exportGlb({animations:"true"});
  // @ts-expect-error No argument overload that accepts a Boolean directly.
  e.exportGlb(false);
}
