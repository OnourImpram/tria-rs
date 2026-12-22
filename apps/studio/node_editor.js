// Tria.rs Wave C.3 Budget-Gated Safe SVG Visual Shader Node Editor
// Strict XSS invariant: constructs every SVG & HTML element via
// document.createElementNS / document.createElement and textContent exclusively.
(function () {
  'use strict';
  const SVG_NS = 'http://www.w3.org/2000/svg';
  const NODE_W = 148;
  const NODE_H = 44;
  const COL_GAP = 186;
  const ROW_GAP = 62;

  function el(tag, attrs, text) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        node.setAttribute(k, String(v));
      }
    }
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function svgEl(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        node.setAttribute(k, String(v));
      }
    }
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function extractInputIds(node) {
    const refs = [];
    if (!node || typeof node !== 'object') return refs;
    for (const [k, v] of Object.entries(node)) {
      if (k === 'id' || k === 'op' || k === 'value' || k === 'values' || k === 'index') continue;
      if (typeof v === 'number' && Number.isInteger(v)) {
        refs.push(v);
      } else if (Array.isArray(v)) {
        for (const item of v) {
          if (typeof item === 'number' && Number.isInteger(item)) refs.push(item);
        }
      }
    }
    return refs;
  }

  function nodeSubtitle(node) {
    if (!node || typeof node !== 'object') return '';
    if (typeof node.value === 'number') return node.value.toFixed(2);
    if (Array.isArray(node.values)) {
      return '[' + node.values.map(v => Number(v).toFixed(2)).join(', ') + ']';
    }
    if (typeof node.index === 'number') return 'slot #' + node.index;
    return '';
  }

  function computeLayout(doc) {
    const nodes = Array.isArray(doc.nodes) ? doc.nodes : [];
    const byId = new Map();
    for (const n of nodes) byId.set(n.id, n);

    const depthCache = new Map();
    const visiting = new Set();
    function depthOf(id) {
      if (depthCache.has(id)) return depthCache.get(id);
      if (visiting.has(id)) return 0;
      visiting.add(id);
      const n = byId.get(id);
      let d = 0;
      if (n) {
        for (const src of extractInputIds(n)) {
          if (byId.has(src)) d = Math.max(d, depthOf(src) + 1);
        }
      }
      visiting.delete(id);
      depthCache.set(id, d);
      return d;
    }

    const cols = new Map();
    for (const n of nodes) {
      const col = depthOf(n.id);
      if (!cols.has(col)) cols.set(col, []);
      cols.get(col).push(n.id);
    }

    const positions = new Map();
    let maxCol = 0;
    let maxRows = 1;
    for (const [col, ids] of cols.entries()) {
      maxCol = Math.max(maxCol, col);
      maxRows = Math.max(maxRows, ids.length);
      ids.forEach((id, row) => {
        positions.set(id, { x: 16 + col * COL_GAP, y: 16 + row * ROW_GAP });
      });
    }
    return {
      positions,
      width: Math.max(340, (maxCol + 1) * COL_GAP + 32),
      height: Math.max(180, maxRows * ROW_GAP + 32),
    };
  }

  function createShaderNodeEditor(mountEl, callbacks) {
    let currentDoc = null;
    let positions = new Map();
    let selectedId = null;
    let viewW = 360;
    let viewH = 200;

    mountEl.replaceChildren();

    const bar = el('div', {
      style: 'display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:6px;',
    });
    const badge = el('span', { class: 'mono', style: 'font-size:11px;color:#8f9db3;' }, 'DAG idle');
    const resetBtn = el('button', { class: 'btn-sm', type: 'button' }, 'Reset Layout');
    bar.append(badge, resetBtn);

    const wrap = el('div', {
      style: 'overflow:auto;max-height:220px;background:#080b11;border:1px solid #243044;border-radius:6px;position:relative;',
    });
    const svg = svgEl('svg', {
      width: '360',
      height: '200',
      viewBox: '0 0 360 200',
      style: 'display:block;width:360px;height:200px;max-width:none;cursor:default;',
    });
    wrap.append(svg);

    const propsBox = el('div', {
      style: 'margin-top:6px;padding:7px 8px;background:#0d121b;border:1px solid #243044;border-radius:6px;display:flex;flex-direction:column;gap:6px;',
    });
    const propsHint = el('span', { style: 'font-size:11px;color:#8f9db3;' }, 'Click any ConstFloat / ConstVec3 node to live-edit and hot-reload WGSL.');
    propsBox.append(propsHint);

    const statusLine = el('div', {
      class: 'mono',
      style: 'margin-top:4px;font-size:11px;color:#3ecf8e;min-height:14px;overflow-wrap:anywhere;',
    }, '');

    mountEl.append(bar, wrap, propsBox, statusLine);

    function setStatus(msg, isErr) {
      statusLine.textContent = msg || '';
      statusLine.style.color = isErr ? '#ef6461' : '#3ecf8e';
    }

    function applyDocTransactionally() {
      if (!currentDoc || !callbacks || !callbacks.onApplyJson) return;
      try {
        const err = callbacks.onApplyJson(JSON.stringify(currentDoc));
        if (err) {
          setStatus('Rejected (kept previous shader): ' + err, true);
        } else {
          setStatus('Compiled & hot-reloaded WGSL live.', false);
        }
      } catch (e) {
        setStatus('Rejected (kept previous shader): ' + (e && e.message ? e.message : String(e)), true);
      }
    }

    function renderProps() {
      propsBox.replaceChildren();
      if (!currentDoc || selectedId === null) {
        propsBox.append(el('span', { style: 'font-size:11px;color:#8f9db3;' }, 'Click any ConstFloat / ConstVec3 node in the SVG graph to live-edit.'));
        return;
      }
      const node = (currentDoc.nodes || []).find(n => n.id === selectedId);
      if (!node) return;
      const head = el('div', { class: 'row' });
      head.append(
        el('span', { class: 'mono', style: 'font-size:11px;color:#f6b654;' }, '#' + node.id + ' ' + (node.op || 'Node')),
        el('span', { class: 'mono', style: 'font-size:10.5px;color:#64748b;' }, nodeSubtitle(node) || 'wire node')
      );
      propsBox.append(head);

      if (node.op === 'ConstFloat' && typeof node.value === 'number') {
        const row = el('div', { class: 'row' });
        const lbl = el('label', { style: 'font-size:11.5px;color:#c4cfdf;' }, 'value');
        const inp = el('input', { type: 'number', step: '0.05', value: String(node.value) });
        const applyBtn = el('button', { class: 'btn-amber btn-sm', type: 'button' }, 'Apply');
        applyBtn.onclick = () => {
          const v = Number(inp.value);
          if (!Number.isFinite(v)) { setStatus('Value must be finite.', true); return; }
          node.value = v;
          renderSvg();
          applyDocTransactionally();
        };
        row.append(lbl, inp, applyBtn);
        propsBox.append(row);
      } else if (node.op === 'ConstVec3' && Array.isArray(node.values) && node.values.length === 3) {
        const row = el('div', { style: 'display:flex;gap:4px;align-items:center;flex-wrap:wrap;' });
        const inputs = node.values.map(val =>
          el('input', {
            type: 'number',
            step: '0.05',
            value: String(val),
            style: 'width:64px;',
          })
        );
        const applyBtn = el('button', { class: 'btn-amber btn-sm', type: 'button' }, 'Apply');
        applyBtn.onclick = () => {
          const parsed = inputs.map(i => Number(i.value));
          if (!parsed.every(Number.isFinite)) { setStatus('All RGB/XYZ values must be finite.', true); return; }
          node.values = parsed;
          renderSvg();
          applyDocTransactionally();
        };
        inputs.forEach(i => row.append(i));
        row.append(applyBtn);
        propsBox.append(row);
      } else {
        const inputs = extractInputIds(node);
        const info = inputs.length ? 'Inputs: ' + inputs.map(i => '#' + i).join(', ') : 'Built-in shader input node';
        propsBox.append(el('span', { class: 'mono', style: 'font-size:11px;color:#8f9db3;' }, info));
      }
    }

    function renderSvg() {
      svg.replaceChildren();
      if (!currentDoc || !Array.isArray(currentDoc.nodes)) return;

      const nodes = currentDoc.nodes;
      svg.setAttribute('width', String(viewW));
      svg.setAttribute('height', String(viewH));
      svg.setAttribute('viewBox', '0 0 ' + viewW + ' ' + viewH);
      svg.style.width = viewW + 'px';
      svg.style.height = viewH + 'px';

      const wireGroup = svgEl('g', { stroke: '#394a66', 'stroke-width': '1.6', fill: 'none' });
      const nodeGroup = svgEl('g', {});

      // Draw curved cubic Bezier wires from upstream node output to downstream input
      for (const n of nodes) {
        const dst = positions.get(n.id);
        if (!dst) continue;
        const inputs = extractInputIds(n);
        inputs.forEach((srcId, idx) => {
          const src = positions.get(srcId);
          if (!src) return;
          const x1 = src.x + NODE_W;
          const y1 = src.y + NODE_H * 0.5;
          const x2 = dst.x;
          const y2 = dst.y + 14 + Math.min(idx, 2) * 10;
          const cx = Math.max(28, Math.abs(x2 - x1) * 0.45);
          const d = 'M ' + x1 + ' ' + y1 + ' C ' + (x1 + cx) + ' ' + y1 + ', ' + (x2 - cx) + ' ' + y2 + ', ' + x2 + ' ' + y2;
          const active = selectedId === n.id || selectedId === srcId;
          wireGroup.append(svgEl('path', {
            d,
            stroke: active ? '#e89b2c' : '#394a66',
            'stroke-width': active ? '2.1' : '1.5',
          }));
        });
      }

      // Draw draggable node boxes
      for (const n of nodes) {
        const pos = positions.get(n.id);
        if (!pos) continue;
        const isSel = selectedId === n.id;
        const isEditable = n.op === 'ConstFloat' || n.op === 'ConstVec3';
        const isOut = currentDoc.outputs && Object.values(currentDoc.outputs).includes(n.id);
        const stroke = isSel ? '#f6b654' : (isOut ? '#3ecf8e' : (isEditable ? '#e89b2c' : '#2c3a52'));
        const fill = isSel ? '#243048' : '#131a27';

        const g = svgEl('g', {
          transform: 'translate(' + pos.x + ',' + pos.y + ')',
          style: 'cursor:pointer;',
        });
        g.append(svgEl('rect', {
          x: '0',
          y: '0',
          width: String(NODE_W),
          height: String(NODE_H),
          rx: '6',
          fill,
          stroke,
          'stroke-width': isSel ? '2' : '1.25',
        }));
        g.append(svgEl('circle', { cx: '0', cy: String(NODE_H / 2), r: '3.5', fill: '#64748b', stroke: 'none' }));
        g.append(svgEl('circle', { cx: String(NODE_W), cy: String(NODE_H / 2), r: '3.5', fill: isOut ? '#3ecf8e' : '#e89b2c', stroke: 'none' }));
        g.append(svgEl('text', {
          x: '10',
          y: '17',
          fill: '#e9eef6',
          stroke: 'none',
          style: 'font:600 11px ui-monospace,Consolas,monospace;pointer-events:none;',
        }, '#' + n.id + ' ' + String(n.op || 'Node').slice(0, 16)));
        const sub = nodeSubtitle(n) || (isOut ? 'OUTPUT' : '');
        if (sub) {
          g.append(svgEl('text', {
            x: '10',
            y: '33',
            fill: isEditable ? '#f6b654' : '#8f9db3',
            stroke: 'none',
            style: 'font:500 10px ui-monospace,Consolas,monospace;pointer-events:none;',
          }, sub.slice(0, 22)));
        }

        // Pointer drag + click selection
        g.addEventListener('pointerdown', ev => {
          ev.stopPropagation();
          selectedId = n.id;
          renderProps();
          renderSvg();
          const startX = ev.clientX;
          const startY = ev.clientY;
          const orig = { x: pos.x, y: pos.y };
          const onMove = mv => {
            pos.x = Math.max(8, orig.x + (mv.clientX - startX));
            pos.y = Math.max(8, orig.y + (mv.clientY - startY));
            viewW = Math.max(viewW, pos.x + NODE_W + 24);
            viewH = Math.max(viewH, pos.y + NODE_H + 24);
            renderSvg();
          };
          const onUp = () => {
            window.removeEventListener('pointermove', onMove);
            window.removeEventListener('pointerup', onUp);
          };
          window.addEventListener('pointermove', onMove);
          window.addEventListener('pointerup', onUp);
        });

        nodeGroup.append(g);
      }

      svg.append(wireGroup, nodeGroup);
      badge.textContent = nodes.length + ' nodes · SVG DAG';
    }

    resetBtn.onclick = () => {
      if (!currentDoc) return;
      const layout = computeLayout(currentDoc);
      positions = layout.positions;
      viewW = layout.width;
      viewH = layout.height;
      renderSvg();
    };

    return {
      loadJson(jsonText) {
        if (!jsonText) {
          currentDoc = null;
          selectedId = null;
          svg.replaceChildren();
          badge.textContent = 'No shader graph';
          renderProps();
          return;
        }
        try {
          currentDoc = JSON.parse(jsonText);
          const layout = computeLayout(currentDoc);
          positions = layout.positions;
          viewW = layout.width;
          viewH = layout.height;
          if (selectedId === null || !(currentDoc.nodes || []).some(n => n.id === selectedId)) {
            const editable = (currentDoc.nodes || []).find(n => n.op === 'ConstFloat' || n.op === 'ConstVec3');
            selectedId = editable ? editable.id : ((currentDoc.nodes || [])[0]?.id ?? null);
          }
          setStatus('', false);
          renderSvg();
          renderProps();
        } catch (e) {
          setStatus('JSON parse error: ' + String(e), true);
        }
      },
    };
  }

  window.TriaNodeEditor = { create: createShaderNodeEditor };
})();
