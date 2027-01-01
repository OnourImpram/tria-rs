'use strict';
// Controlled source-level regression: evaluate the literal Studio tab handler,
// not a reimplementation. This is not browser navigation or AT evidence.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');
const { createHash } = require('node:crypto');
const source = fs.readFileSync(process.env.TRIA_R110_STUDIO_SOURCE || path.join(__dirname, '../apps/studio/index.html'));
const text = source.toString('utf8');
const start = 'function setActiveTab(paneId) {';
const end = 'function updateContextPanels() {';
assert.equal(text.split(start).length, 2);
assert.equal(text.split(end).length, 2);
assert(text.indexOf(start) < text.indexOf(end));
const block = text.slice(text.indexOf(start), text.indexOf(end));
const ids = [...text.matchAll(/<button role="tab" id="([^"]+)"[^>]*data-pane="([^"]+)">/g)].map(m => [m[1], m[2]]);
assert.deepEqual(ids, [['tab-scenes', 'pane-scenes'], ['tab-inspector', 'pane-inspector'], ['tab-tree', 'pane-tree']]);
console.log('R110_STUDIO_TAB_SOURCE ' + JSON.stringify({ sourceSha256: createHash('sha256').update(source).digest('hex'), handlerSha256: createHash('sha256').update(block).digest('hex'), tabs: ids }));

function fixture(initial = 1) {
  const paneById = new Map(ids.map(([, id]) => [id, { hidden: true }]));
  let focused = null, focusCount = 0;
  const buttons = ids.map(([id, pane]) => {
    const attrs = new Map();
    const handlers = new Map();
    return {
      id, dataset: { pane }, tabIndex: -1, handlers,
      setAttribute(name, value) { attrs.set(name, value); },
      getAttribute(name) { return attrs.get(name); },
      addEventListener(name, fn) { assert(!handlers.has(name)); handlers.set(name, fn); },
      focus() { focused = id; focusCount++; }
    };
  });
  const ctx = vm.createContext({ tabButtons: buttons, $: id => { assert(paneById.has(id)); return paneById.get(id); } });
  vm.runInContext(block, ctx, { filename: 'literal-studio-tab-handler.js' });
  // Establish the selected tab through the actual click route; then focus as a
  // user would before keyboard interaction. Do not count initialization calls.
  buttons[initial].onclick(); buttons[initial].focus(); focusCount = 0;
  const snapshot = () => ({
    focused, focusCount,
    tabs: buttons.map(b => [b.id, b.getAttribute('aria-selected'), b.tabIndex]),
    panes: ids.map(([, id]) => [id, paneById.get(id).hidden])
  });
  function key(key, mods = {}) {
    const btn = buttons.find(b => b.id === focused); assert(btn);
    const prevented = [], stopped = [];
    const event = {
      key, target: btn, currentTarget: btn,
      altKey: !!mods.alt, ctrlKey: !!mods.ctrl, metaKey: !!mods.meta, shiftKey: !!mods.shift,
      getModifierState(name) { return name === 'AltGraph' && !!mods.altGraph; },
      preventDefault() { prevented.push(true); }, stopPropagation() { stopped.push(true); }
    };
    btn.handlers.get('keydown')(event);
    return { prevented: prevented.length, stopped: stopped.length };
  }
  return { snapshot, key, click(index) {buttons[index].onclick();}, focus(index) {buttons[index].focus();}, resetFocusCount(){focusCount=0;} };
}
function expected(index, focus, focusCount) {
  return { focused: focus, focusCount, tabs: ids.map(([id], i) => [id, String(i === index), i === index ? 0 : -1]), panes: ids.map(([, id], i) => [id, i !== index]) };
}
function preserves(key, mods) {
  const c = fixture(1), before = c.snapshot();
  const actual = c.key(key, mods);
  assert.deepEqual({ event: actual, after: c.snapshot() }, { event: { prevented: 0, stopped: 0 }, after: before });
}
// Existing global modifier policy leaves Alt/AltGraph and non-owned Ctrl/Cmd
// chords to browser/OS. The nested tab handler must not preempt that policy.
for (const [label, key, mods] of [
  ['Alt+Left browser-back chord', 'ArrowLeft', { alt: true }],
  ['Alt+Right browser-forward chord', 'ArrowRight', { alt: true }],
  ['Ctrl+Home document-navigation chord', 'Home', { ctrl: true }],
  ['Meta+End document-navigation chord', 'End', { meta: true }],
  ['AltGraph navigation event', 'ArrowRight', { altGraph: true }],
  ['mixed Ctrl+Meta navigation chord', 'ArrowLeft', { ctrl: true, meta: true }]
]) test('R110_REQUIRED ' + label + ' is not owned by Studio tabs', () => preserves(key, mods));

function moves(initial, key, target) {
  const c = fixture(initial);
  assert.deepEqual(c.key(key), { prevented: 1, stopped: 0 });
  assert.deepEqual(c.snapshot(), expected(target, ids[target][0], 1));
}
test('R110_POSITIVE plain Left wraps first to last and updates aria/panes/focus', () => moves(0, 'ArrowLeft', 2));
test('R110_POSITIVE plain Right wraps last to first and updates aria/panes/focus', () => moves(2, 'ArrowRight', 0));
test('R110_POSITIVE plain Home selects first tab', () => moves(1, 'Home', 0));
test('R110_POSITIVE plain End selects last tab', () => moves(1, 'End', 2));
test('R110_POSITIVE plain Left from middle selects previous tab', () => moves(1, 'ArrowLeft', 0));
test('R110_POSITIVE plain Right from middle selects next tab', () => moves(1, 'ArrowRight', 2));
test('R110_POSITIVE Enter/Space/non-navigation keys are not consumed', () => {
  for (const key of ['Enter', ' ', 'Escape', 'a']) preserves(key, {});
});
test('R110_POSITIVE click route still updates only selected tab and pane', () => {
  const c = fixture(1); c.click(2); assert.deepEqual(c.snapshot(), expected(2, ids[1][0], 0));
});
