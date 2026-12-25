'use strict';
(() => {
  // Preserve links shared before the landing page existed.
  const legacy = location.hash;
  if (legacy === '#cpu' || legacy === '#webgl2') {
    location.replace(new URL('studio/' + location.search + legacy, location.href));
    return;
  }
  const launch = document.querySelector('#load-studio');
  const stage = document.querySelector('#demo-stage');
  const status = document.querySelector('#demo-status');
  launch?.addEventListener('click', () => {
    if (!stage || stage.querySelector('iframe')) return;
    const frame = document.createElement('iframe');
    frame.src = new URLSearchParams(location.search).get('preview') === 'cpu' ? 'studio/#cpu' : 'studio/';
    frame.title = 'Interactive Tria.rs Studio';
    frame.allow = 'fullscreen';
    frame.setAttribute('allowfullscreen','');
    frame.tabIndex = 0;
    frame.addEventListener('load', () => {
      if (status) status.textContent = 'Studio loaded · backend reported inside the workspace';
    }, { once: true });
    stage.replaceChildren(frame);
    stage.classList.add('is-live');
    if (status) status.textContent = 'Loading Studio…';
    frame.focus();
  });
  // Tabs are progressive enhancement: without JavaScript all code examples remain visible.
  for (const tabs of document.querySelectorAll('.code-tabs')) {
    const group = tabs.closest('.quickstart') || tabs.parentElement;
    const buttons = Array.from(tabs.querySelectorAll('[data-code]'));
    const panels = Array.from(group.querySelectorAll('[data-code-panel]'));
    if (!buttons.length || !panels.length) continue;
    tabs.setAttribute('role','tablist');
    function select(button, focus = false) {
      const key = button.dataset.code;
      for (const b of buttons) {
        const selected = b === button;
        b.setAttribute('aria-selected', String(selected));
        b.tabIndex = selected ? 0 : -1;
      }
      for (const p of panels) p.hidden = p.dataset.codePanel !== key;
      if (focus) button.focus();
    }
    for (let i=0; i<buttons.length; i++) {
      const b=buttons[i], p=panels.find(p=>p.dataset.codePanel===b.dataset.code);
      if (!p) continue;
      b.id ||= 'code-tab-'+i;
      p.id ||= 'code-panel-'+i;
      b.setAttribute('role','tab'); b.setAttribute('aria-controls',p.id);
      p.setAttribute('role','tabpanel'); p.setAttribute('aria-labelledby',b.id);
      b.addEventListener('click',()=>select(b));
      b.addEventListener('keydown', e=>{
        const keys={ ArrowLeft:(i+buttons.length-1)%buttons.length, ArrowRight:(i+1)%buttons.length, Home:0, End:buttons.length-1 };
        if (Object.hasOwn(keys,e.key)) { e.preventDefault(); select(buttons[keys[e.key]],true); }
      });
    }
    select(buttons[0]);
  }
  for (const button of document.querySelectorAll('[data-copy]')) {
    button.addEventListener('click',async()=>{
      const target=document.getElementById(button.dataset.copy);
      if(!target) return;
      try { await navigator.clipboard.writeText(target.textContent); const original=button.textContent; button.textContent='Copied'; setTimeout(()=>button.textContent=original,1500); }
      catch { const range=document.createRange(); range.selectNodeContents(target); const selection=window.getSelection(); selection.removeAllRanges(); selection.addRange(range); button.textContent='Select and copy'; }
    });
  }
})();
