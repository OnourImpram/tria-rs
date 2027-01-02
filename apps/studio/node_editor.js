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

  // Schema v1 stores node identity as the index in the nodes array. Only
  // the operation's dependency fields are edges; slots/channels/values are literals.
  function extractInputIds(node) {
    switch (node.op) {
      case 'Add': case 'Sub': case 'Mul': case 'Div': case 'Pow':
      case 'Min': case 'Max': case 'Cross': case 'Reflect': case 'Dot':
      case 'ComposeVec2':
        return [node.a, node.b];
      case 'Abs': case 'Length': case 'Normalize': case 'Sin': case 'Cos':
      case 'Fract': case 'Saturate': case 'Noise3D': case 'SimplexNoise3D':
      case 'Voronoi2D': case 'SampleTexture2D': case 'SwizzleComponent':
        return [node.input];
      case 'Clamp': return [node.x, node.lo, node.hi];
      case 'Refract': return [node.incident, node.normal, node.eta];
      case 'Step': return [node.edge, node.x];
      case 'Mix': return [node.a, node.b, node.t];
      case 'Smoothstep': return [node.edge0, node.edge1, node.x];
      case 'Fresnel': return [node.power];
      case 'ComposeVec3': return [node.x, node.y, node.z];
      case 'ComposeVec4': return [node.x, node.y, node.z, node.w];
      default: return [];
    }
  }

  function isEditable(node) {
    return node.op === 'ConstFloat' || node.op === 'ConstVec3';
  }

  function finiteF32(input) {
    if (!input.value.trim()) return NaN;
    const value = Math.fround(Number(input.value));
    return Number.isFinite(value) ? value : NaN;
  }

  function nodeSubtitle(node) {
    if (!node || typeof node !== 'object') return '';
    if (typeof node.value === 'number') return node.value.toFixed(2);
    if (Array.isArray(node.value)) {
      return '[' + node.value.map(v => Number(v).toFixed(2)).join(', ') + ']';
    }
    if (typeof node.slot === 'number') return 'slot #' + node.slot;
    if (node.op === 'SwizzleComponent') return 'channel #' + node.channel;
    return '';
  }

  function computeLayout(doc) {
    const nodes = Array.isArray(doc.nodes) ? doc.nodes : [];
    const depthCache = new Map();
    const visiting = new Set();
    function depthOf(id) {
      if (depthCache.has(id)) return depthCache.get(id);
      if (visiting.has(id)) return 0;
      visiting.add(id);
      const n = nodes[id];
      let d = 0;
      if (n) {
        for (const src of extractInputIds(n)) {
          if (Number.isInteger(src) && src >= 0 && src < nodes.length) d = Math.max(d, depthOf(src) + 1);
        }
      }
      visiting.delete(id);
      depthCache.set(id, d);
      return d;
    }

    const cols = new Map();
    for (const id of nodes.keys()) {
      const col = depthOf(id);
      if (!cols.has(col)) cols.set(col, []);
      cols.get(col).push(id);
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
    let dragOwner = null;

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
    const pickerRow = el('label', {
      style: 'display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-top:6px;font-size:12px;',
    }, 'Shader graph node');
    const picker = el('select', {
      'aria-label': 'Shader graph node',
      style: 'flex:1;min-width:0;min-height:44px;',
      disabled: '',
    });
    pickerRow.append(picker);

    const statusLine = el('div', {
      class: 'mono', role: 'status', 'aria-live': 'polite', 'aria-atomic': 'true',
      style: 'margin-top:4px;font-size:11px;color:#3ecf8e;min-height:14px;overflow-wrap:anywhere;',
    }, '');

    mountEl.append(bar, wrap, pickerRow, propsBox, statusLine);

    // One physical pointer owns the graph layout drag. The SVG is stable
    // across renderSvg(), which replaces the per-node SVG groups.
    function retireGraphDrag() {
      const drag = dragOwner;
      if (!drag) return;
      dragOwner = null;
      window.removeEventListener('pointermove', drag.onMove);
      window.removeEventListener('pointerup', drag.onEnd);
      window.removeEventListener('pointercancel', drag.onEnd);
      window.removeEventListener('blur', drag.onBlur);
      svg.removeEventListener('lostpointercapture', drag.onLost);
      if (svg.hasPointerCapture(drag.id)) {
        try { svg.releasePointerCapture(drag.id); } catch (_) {}
      }
    }

    function setStatus(msg, isErr) {
      statusLine.textContent = msg || '';
      statusLine.style.color = isErr ? '#ef6461' : '#3ecf8e';
    }

    function applyValue(id, value, summary) {
      if (!currentDoc || selectedId !== id || !callbacks || !callbacks.onApplyJson) return;
      // Stage a JSON-only copy. The native graph parser/compiler is authoritative;
      // a rejected edit never changes the visible graph or its next candidate.
      const next = JSON.parse(JSON.stringify(currentDoc));
      next.nodes[id].value = value;
      try {
        const err = callbacks.onApplyJson(JSON.stringify(next));
        if (err) {
          setStatus('Rejected (kept previous shader): ' + err, true);
          return;
        }
      } catch (e) {
        setStatus('Rejected (kept previous shader): ' + (e && e.message ? e.message : String(e)), true);
        return;
      }
      currentDoc = next;
      summary.textContent = nodeSubtitle(currentDoc.nodes[id]);
      renderSvg();
      setStatus('Compiled & hot-reloaded WGSL live.', false);
    }

    function syncPicker() {
      picker.replaceChildren();
      picker.disabled = !currentDoc || currentDoc.nodes.length === 0;
      if (picker.disabled) return;
      currentDoc.nodes.forEach((n, id) => {
        picker.append(el('option', { value: String(id) }, '#' + id + ' ' + n.op));
      });
      picker.value = String(selectedId);
    }

    function selectNode(id) {
      if (!currentDoc || !Number.isInteger(id) || !currentDoc.nodes[id]) return;
      selectedId = id;
      picker.value = String(id);
      renderProps();
      renderSvg();
    }

    picker.onchange = () => {
      selectNode(Number(picker.value));
      const pos = positions.get(selectedId);
      if (!pos) return;
      // Reveal in the scrollable graph only; never shift the whole page or
      // move keyboard focus away from the native selector.
      if (pos.x < wrap.scrollLeft) wrap.scrollLeft = pos.x;
      else if (pos.x + NODE_W > wrap.scrollLeft + wrap.clientWidth) wrap.scrollLeft = pos.x + NODE_W - wrap.clientWidth;
      if (pos.y < wrap.scrollTop) wrap.scrollTop = pos.y;
      else if (pos.y + NODE_H > wrap.scrollTop + wrap.clientHeight) wrap.scrollTop = pos.y + NODE_H - wrap.clientHeight;
    };

    function renderProps() {
      propsBox.replaceChildren();
      const node = currentDoc?.nodes[selectedId];
      if (!node) {
        propsBox.append(el('span', { style: 'font-size:11px;color:#8f9db3;' }, 'Select a ConstFloat / ConstVec3 node to live-edit WGSL.'));
        return;
      }
      const id = selectedId;
      const head = el('div', { class: 'row' });
      const summary = el('span', { class: 'mono', style: 'font-size:10.5px;color:#8f9db3;' }, nodeSubtitle(node) || 'wire node');
      head.append(
        el('span', { class: 'mono', style: 'font-size:11px;color:#f6b654;' }, '#' + id + ' ' + (node.op || 'Node')),
        summary
      );
      propsBox.append(head);

      if (isEditable(node)) {
        const scalar = node.op === 'ConstFloat';
        const values = scalar ? [node.value] : node.value;
        const names = scalar ? ['Value'] : ['X', 'Y', 'Z'];
        const row = el('div', { style: 'display:flex;gap:6px;align-items:end;flex-wrap:wrap;' });
        const inputs = values.map((val, i) => {
          const label = el('label', { style: 'display:flex;flex-direction:column;gap:4px;font-size:11.5px;color:#c4cfdf;' }, names[i]);
          const input = el('input', {
            type: 'number', step: 'any', value: String(val), 'aria-label': names[i],
            style: 'width:' + (scalar ? 90 : 64) + 'px;min-height:44px;',
          });
          label.append(input);
          row.append(label);
          return input;
        });
        const applyBtn = el('button', { class: 'btn-amber btn-sm', type: 'button', style: 'min-height:44px;' }, 'Apply');
        applyBtn.onclick = () => {
          const parsed = inputs.map(finiteF32);
          if (!parsed.every(Number.isFinite)) {
            setStatus('Rejected: enter finite f32 values within range.', true);
            return;
          }
          applyValue(id, scalar ? parsed[0] : parsed, summary);
        };
        row.append(applyBtn);
        propsBox.append(row);
      } else {
        const inputs = extractInputIds(node);
        const info = inputs.length ? 'Inputs: ' + inputs.map(i => '#' + i).join(', ') : 'No node inputs';
        propsBox.append(el('span', { class: 'mono', style: 'font-size:11px;color:#8f9db3;' }, info));
      }
    }

    function renderSvg() {
      svg.replaceChildren();
      if (!currentDoc || !Array.isArray(currentDoc.nodes)) return;

      const nodes = currentDoc.nodes;
      const outputs = new Set(Object.values(currentDoc.output));
      if (currentDoc.displacement !== null) outputs.add(currentDoc.displacement);
      svg.setAttribute('width', String(viewW));
      svg.setAttribute('height', String(viewH));
      svg.setAttribute('viewBox', '0 0 ' + viewW + ' ' + viewH);
      svg.style.width = viewW + 'px';
      svg.style.height = viewH + 'px';

      const wireGroup = svgEl('g', { stroke: '#394a66', 'stroke-width': '1.6', fill: 'none' });
      const nodeGroup = svgEl('g', {});

      // Draw curved cubic Bezier wires from upstream node output to downstream input
      for (const [id, n] of nodes.entries()) {
        const dst = positions.get(id);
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
          const active = selectedId === id || selectedId === srcId;
          wireGroup.append(svgEl('path', {
            d, 'data-source-node': srcId, 'data-target-node': id,
            stroke: active ? '#e89b2c' : '#394a66',
            'stroke-width': active ? '2.1' : '1.5',
          }));
        });
      }

      // Draw draggable node boxes
      for (const [id, n] of nodes.entries()) {
        const pos = positions.get(id);
        if (!pos) continue;
        const isSel = selectedId === id;
        const editable = isEditable(n);
        const isOut = outputs.has(id);
        const stroke = isSel ? '#f6b654' : (isOut ? '#3ecf8e' : (editable ? '#e89b2c' : '#2c3a52'));
        const fill = isSel ? '#243048' : '#131a27';

        const g = svgEl('g', {
          transform: 'translate(' + pos.x + ',' + pos.y + ')',
          'data-node-index': id,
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
        }, '#' + id + ' ' + String(n.op || 'Node').slice(0, 16)));
        const sub = nodeSubtitle(n) || (isOut ? 'OUTPUT' : '');
        if (sub) {
          g.append(svgEl('text', {
            x: '10',
            y: '33',
            fill: editable ? '#f6b654' : '#8f9db3',
            stroke: 'none',
            style: 'font:500 10px ui-monospace,Consolas,monospace;pointer-events:none;',
          }, sub.slice(0, 22)));
        }

        // Pointer drag + click selection
        g.addEventListener('pointerdown', ev => {
          if (dragOwner || ev.button !== 0 || !(ev.buttons & 1) ||
              !Number.isInteger(ev.pointerId) || ev.pointerId < 0) return;
          ev.stopPropagation();
          selectNode(id);
          const startX = ev.clientX;
          const startY = ev.clientY;
          const orig = { x: pos.x, y: pos.y };
          const drag = { id: ev.pointerId };
          drag.onMove = mv => {
            if (dragOwner !== drag || mv.pointerId !== drag.id) return;
            if (!(mv.buttons & 1)) { retireGraphDrag(); return; }
            pos.x = Math.max(8, orig.x + (mv.clientX - startX));
            pos.y = Math.max(8, orig.y + (mv.clientY - startY));
            viewW = Math.max(viewW, pos.x + NODE_W + 24);
            viewH = Math.max(viewH, pos.y + NODE_H + 24);
            renderSvg();
          };
          drag.onEnd = e => {
            if (dragOwner === drag && e.pointerId === drag.id) retireGraphDrag();
          };
          drag.onBlur = () => {
            if (dragOwner === drag) retireGraphDrag();
          };
          drag.onLost = e => {
            if (e.target === svg) drag.onEnd(e);
          };
          dragOwner = drag;
          window.addEventListener('pointermove', drag.onMove);
          window.addEventListener('pointerup', drag.onEnd);
          window.addEventListener('pointercancel', drag.onEnd);
          window.addEventListener('blur', drag.onBlur);
          svg.addEventListener('lostpointercapture', drag.onLost);
          // Window listeners still own the same pointer if capture is unavailable.
          try { svg.setPointerCapture(drag.id); } catch (_) {}
        });

        nodeGroup.append(g);
      }

      svg.append(wireGroup, nodeGroup);
      badge.textContent = nodes.length + ' nodes · SVG DAG';
    }

    resetBtn.onclick = () => {
      if (!currentDoc) return;
      const layout = computeLayout(currentDoc);
      retireGraphDrag();
      positions = layout.positions;
      viewW = layout.width;
      viewH = layout.height;
      renderSvg();
    };

    return {
      loadJson(jsonText) {
        if (!jsonText) {
          retireGraphDrag();
          currentDoc = null;
          selectedId = null;
          svg.replaceChildren();
          badge.textContent = 'No shader graph';
          syncPicker();
          setStatus('', false);
          renderProps();
          return;
        }
        try {
          const next = JSON.parse(jsonText);
          if (next.schema_version !== 1 || !Array.isArray(next.nodes) || !next.output) {
            throw new Error('Expected canonical shader graph schema v1');
          }
          const layout = computeLayout(next);
          retireGraphDrag();
          currentDoc = next;
          positions = layout.positions;
          viewW = layout.width;
          viewH = layout.height;
          if (selectedId === null || !currentDoc.nodes[selectedId]) {
            const editable = currentDoc.nodes.findIndex(isEditable);
            selectedId = editable >= 0 ? editable : (currentDoc.nodes.length ? 0 : null);
          }
          syncPicker();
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
