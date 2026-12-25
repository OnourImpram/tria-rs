// R49 structural public MaterialOptions must be accepted in both consumer modes.
import type { MaterialOptions, TriaEngine as BaseEngine, TextureId } from "@tria-rs/web";
import type { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";
declare const base: BaseEngine, assets: AssetEngine, texture: TextureId;
class MaterialPreset implements MaterialOptions {
  get baseColor(): [number, number, number, number] { return [1,1,1,1]; }
  get unlit(): boolean { return true; }
  get texture(): TextureId | null { return texture; }
  get roughness(): number | undefined { return .375; }
}
class MaterialEdit implements MaterialOptions {
  get baseColor(): [number, number, number, number] { return [0,0,1,1]; }
  get texture(): TextureId | null { return null; }
  get roughness(): number | undefined { return undefined; }
}
for(const engine of [base,assets]){
  const preset: MaterialOptions=new MaterialPreset();
  const id=engine.materials.create(preset);
  const self: typeof engine.materials=engine.materials.update(id,new MaterialEdit());
  void self;
  // @ts-expect-error Properties retain their declared types.
  engine.materials.update(id,{get roughness(){return "wrong";}});
}
