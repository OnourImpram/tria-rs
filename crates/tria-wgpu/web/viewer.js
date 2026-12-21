// Rust owns the stage and renderer. JavaScript supplies animation time,
// camera controls and the canvas' physical pixel dimensions.
const byId = id => document.getElementById(id)
const canvas = byId('scene')
const status = byId('status')
const controls = [...document.querySelectorAll('button')]
const clamp = (x, min, max) => Math.min(max, Math.max(min, x))
const initial = { yaw: 0.38, pitch: 0.37, distance: 9.45, time: 0 }
const camera = { ...initial }
let paused = matchMedia('(prefers-reduced-motion: reduce)').matches
let viewer = null
let pending = 0
let previous = 0
let lastStats = ''

function schedule() {
  if (viewer && !pending && !document.hidden) pending = requestAnimationFrame(render)
}
function fail(error) {
  if (pending) cancelAnimationFrame(pending)
  pending = 0
  status.textContent = 'Unavailable'
  delete status.dataset.live
  byId('message').textContent = String(error)
  controls.forEach(button => { button.disabled = true })
  viewer?.free()
  viewer = null
}
function render(now) {
  pending = 0
  if (!viewer) return
  const w = canvas.clientWidth
  const h = canvas.clientHeight
  if (!w || !h) return
  // Bound MSAA memory on dense displays.
  const scale = Math.min(window.devicePixelRatio || 1, 2000 / Math.max(w,h))
  const width = Math.max(1, Math.round(w * scale))
  const height = Math.max(1, Math.round(h * scale))
  if (previous && !paused) camera.time += Math.min((now - previous) / 1000, 0.2)
  previous = now
  try {
    const draws = viewer.draw(width, height, camera.time, camera.yaw, camera.pitch, camera.distance)
    if (draws) {
      const stats = [viewer.instances + ' instances', draws + ' color draws',
        viewer.triangles.toLocaleString('en-US') + ' triangles'].join('  ·  ')
      if (lastStats !== stats) {
        lastStats = stats
        byId('stats').textContent = stats
        status.dataset.live = 'true'
        status.textContent = 'WebGPU ready'
      }
    }
    if (!paused || !draws) schedule()
  } catch (error) { fail(error) }
}
function zoom(factor) {
  camera.distance = clamp(camera.distance * factor, 4.5, 22)
  schedule()
}
function orbit(x, y) {
  camera.yaw -= x * 0.007
  camera.pitch = clamp(camera.pitch + y * 0.007, -1.4, 1.4)
  schedule()
}
function pause() {
  paused = !paused
  byId('play').textContent = paused ? 'Play' : 'Pause'
  previous = 0
  schedule()
}
function reset() {
  Object.assign(camera, initial)
  previous = 0
  schedule()
}
const pointers = new Map()
function separation() {
  const [p,q] = pointers.values()
  return Math.max(1, Math.hypot(p.x-q.x,p.y-q.y))
}
canvas.addEventListener('pointerdown', event => {
  if (event.button !== 0) return
  canvas.setPointerCapture(event.pointerId)
  pointers.set(event.pointerId, { x: event.clientX, y: event.clientY })
})
canvas.addEventListener('lostpointercapture', e => pointers.delete(e.pointerId))
canvas.addEventListener('pointermove', event => {
  const point = pointers.get(event.pointerId)
  if (!point) return
  const old = pointers.size === 2 ? separation() : 0
  const x = event.clientX, y = event.clientY
  pointers.set(event.pointerId, {x, y})
  if (pointers.size === 1) orbit(x-point.x, y-point.y)
  else if (old) zoom(old/separation())
})
canvas.addEventListener('wheel', event => {
  if (!viewer) return
  event.preventDefault()
  zoom(Math.exp(clamp(event.deltaY * (event.deltaMode === 0 ? 0.001 : 0.04), -0.4, 0.4)))
}, { passive: false })
window.addEventListener('keydown', event => {
  if (!viewer || event.altKey || event.ctrlKey || event.metaKey) return
  if (event.target instanceof HTMLButtonElement && event.code === 'Space') return
  switch (event.code) {
    case 'Space': if (!event.repeat) pause(); break
    case 'KeyR': reset(); break
    case 'ArrowLeft': orbit(12, 0); break
    case 'ArrowRight': orbit(-12, 0); break
    case 'ArrowUp': orbit(0, 12); break
    case 'ArrowDown': orbit(0, -12); break
    default: return
  }
  event.preventDefault()
})
byId('play').addEventListener('click', pause)
byId('reset').addEventListener('click', reset)
byId('in').addEventListener('click', () => zoom(0.88))
byId('out').addEventListener('click', () => zoom(1/0.88))
document.addEventListener('visibilitychange', () => { previous = 0; schedule() })
new ResizeObserver(schedule).observe(canvas)
window.addEventListener('resize', schedule)
window.addEventListener('pagehide', event => {
  if (!event.persisted) { viewer?.free(); viewer = null }
})
try {
  if (!window.isSecureContext || !navigator.gpu) {
    throw new Error('This example requires WebGPU on localhost or HTTPS. Check browser support and hardware acceleration.')
  }
  const module = await import('./pkg/tria_wgpu.js').catch(() => {
    throw new Error('The WebAssembly package is missing. Run ./build-web.sh from the tria-wgpu crate, then serve the web directory over HTTP.')
  })
  await module.default()
  viewer = await module.Viewer.create(canvas)
  byId('play').textContent = paused ? 'Play' : 'Pause'
  controls.forEach(button => { button.disabled = false })
  schedule()
} catch (error) { fail(error) }
