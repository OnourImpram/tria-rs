# The same scenes in four engines

Tria.rs from this workspace, three.js, Babylon.js and PlayCanvas draw the same data with the same
camera, size and light. The rivals come from npm at the versions in `package.json`, unchanged, and
nothing of them is copied into Tria.rs.

```sh
npm install --ignore-scripts && npx playwright install chromium
npx tsc -p ../../packages/tria-web
node build.mjs
node run.mjs --rounds 3 --out results                       # everything
node run.mjs --backend webgl2 --scene still,points --rounds 1
node run.mjs --engine tria,tria@old --build old=/path/to/older/benchmarks/rivals/dist   # two builds that take turns
```

On a Colab GPU runtime, or another NVIDIA server without a screen, `source colab.sh` first and run
under `xvfb-run` with `--channel chromium --headed --arg=--use-gl=angle --arg=--use-angle=vulkan
--arg=--enable-features=Vulkan --arg=--enable-unsafe-webgpu --arg=--ignore-gpu-blocklist`.

`looks.mjs` draws the same small scenes with glass, with added and filtered light and with soft
shadows in Tria.rs and three.js, as pictures to lay side by side, with the time of a frame.

`start-profile.mjs` says where the start of a page goes, function by function, for any engine and scene here.
`start-compare.mjs` measures the start of several builds and engines in turns. `--net` lets the WebAssembly module
of Tria.rs arrive slowly and nothing else, so it compares builds of Tria.rs, not engines over a network.

Tria.rs is measured with `jpeg: 'browser'` where the build has it. Its JPEG images then have the pixels of the
browser's decoder, as with the other engines, and not those of its own.

`picture-format.mjs` has no engine in it: what half floats, bytes and samples cost a WebGL2 frame.

`frame-latency.mjs` and `points-latency.mjs` have no engine in them. They take the same browser flags and
time one step of a WebGPU frame done in different ways, to find out where the time of an engine goes.
They are for looking, not a comparison of engines: several rows differ from the first in more than one way, and
the numbers that `frame-latency.mjs` writes to a buffer are read by no draw.

## What is measured

| Number | Meaning |
|---|---|
| `load.import`, `start`, `firstFrame`, `total` | from the request for the engine's script to the first finished frame. The file of a model is there before. The end is a pixel read back, or on WebGPU the word of the queue, not the moment when a screen shows it |
| `early` | the first frames, kept apart from the warm ones |
| `cpu` p50, p95 | time inside the update and draw call of the engine |
| `complete` p50, p95 | the same, until the GPU has finished: `readPixels` of one pixel on WebGL2, `onSubmittedWorkDone` on WebGPU |
| `options.loop` | on WebGPU an animation loop runs beside every engine. three.js has one of its own, and with it the browser looks more often whether the card is done. `--no-loop` leaves it out for the other engines, three.js keeps its own. Pages built before this option have no loop, so build an older engine with the page of today |
| `counts` | draw calls, passes and bytes sent a frame, from a second run that is not timed |
| `jsHeapMB`, `wasmMB` | after a garbage collection. Memory of the page, never of the card |
| `cardMiB` | what `nvidia-smi` says of the whole card with the page open, less the same before the browser started. The browser itself is in it, see the scene `empty`. `null` without an NVIDIA card. It is not a peak |
| `clockMHz` | lowest and highest clock of the card right after the timed frames of each round. A card that is little asked slows down, so `colab.sh` holds it at 1200 MHz. Do not compare rows whose clocks differ |
| `drawnBy` | the device that drew this row, as the engine's own context or adapter names it. A row whose rounds were drawn by different devices has the status `MIXED_DEVICES` |
| `colors` | how many colours the picture of a round has. A browser that loses its context draws nothing, says a frame took 0.03 ms and reports no error. Such a row has the status `EMPTY_PICTURE`, or `PICTURES_DIFFER` when only some rounds are wrong. Clouds of splats are left out of the second check, two engines sort them beside the frame |

p50 and p95 of one round are the nearest rank. A table has the middle of the rounds, the upper one of two.

Every measurement gets a browser of its own, the engines take turns, and `results.json` has every
single time, a hash of the data and of the picture, and the machine. `pictures/` has what each engine
drew at the same moment: look at them before you compare times. `node card.mjs` checks that
`cardMiB` means something: it makes textures of 256 and 512 MiB and looks for them. WebGL2 and WebGPU numbers are never compared with each other.

## What to know before comparing

- `still`, `moving` and `mixed` (one of a hundred moves) have a node for each object, `frozen` and the `instanced` scenes use the
  fastest way each engine has for them: instances, static batches or frozen matrices.
- Splats: Babylon.js and PlayCanvas read the colors of a file as sRGB, three.js and Tria.rs here as
  linear numbers, so their pictures are lighter or darker. All four sort in a worker here, so the
  order is some frames old while the camera turns. For Tria.rs that is a choice
  (`splatSorting: "worker"`); by itself it sorts before the frame.
- None of the four has physics built in on the web except Tria.rs, so there is no physics scene:
  a comparison would be one with Rapier, Havok or Ammo.
- A software renderer (SwiftShader, llvmpipe) says something about pictures and about the cost of a
  pixel, not about a graphics card. `machine` in the results names the device that drew.
