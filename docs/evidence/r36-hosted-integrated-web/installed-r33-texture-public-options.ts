import type { TriaEngine as CpuEngine, TextureTransportOptions as CpuOptions } from '@tria-rs/web';
import type { TriaEngine as GpuEngine, TextureTransportOptions as GpuOptions } from '@tria-rs/web/gpu';
declare const cpu: CpuEngine, gpu: GpuEngine;
const cpuOptions: CpuOptions={signal:new AbortController().signal,maxSourceBytes:1024};
const gpuOptions: GpuOptions={signal:cpuOptions.signal,maxSourceBytes:0};
void cpu.textures.load(new URL('https://texture-transport.invalid/pixel.png'),{filter:'nearest'},cpuOptions);
void gpu.textures.load('https://texture-transport.invalid/pixel.png',{},gpuOptions);
void gpu.textures.load('https://texture-transport.invalid/legacy.png');
// @ts-expect-error the opt-in bounds type does not accept a guessed extra property
const invalid: CpuOptions={maxResourceCount:2};
void invalid;
