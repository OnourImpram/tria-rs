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
  // The scene list is static and usable without JS. Enhance only its search
  // and topic controls; never reorder, recreate, or fetch the real scene cards.
  const gallery = document.querySelector('#gallery-grid');
  const galleryTools = document.querySelector('#gallery-tools');
  const gallerySearch = document.querySelector('#gallery-search');
  const galleryForm = document.querySelector('#gallery-search-form');
  const galleryStatus = document.querySelector('#gallery-status');
  const galleryEmpty = document.querySelector('#gallery-empty');
  const galleryReset = document.querySelector('#gallery-reset');
  const topicButtons = Array.from(document.querySelectorAll('[data-gallery-topic]'));
  const cards = Array.from(gallery?.querySelectorAll('[data-scene]') || []);
  if (galleryTools && gallerySearch && galleryForm && galleryStatus && galleryEmpty &&
      galleryReset && cards.length && topicButtons.length) {
    const topicNames = new Set(topicButtons.map(button => button.dataset.galleryTopic));
    const normalize = text => text.normalize('NFKD').replace(/\p{Diacritic}/gu, '')
      .toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
    const entries = cards.map(card => ({
      card,
      topics: new Set(card.dataset.topics.split(' ')),
      text: normalize([card.dataset.scene, card.dataset.search, card.textContent].join(' '))
    }));
    let topic = 'all';
    function readSceneFilters() {
      const params = new URLSearchParams(location.search);
      gallerySearch.value = (params.get('scene-search') || '').slice(0, 120);
      const selected = params.get('scene-topic') || 'all';
      topic = topicNames.has(selected) ? selected : 'all';
    }
    function updateSceneFilters(save) {
      const query = gallerySearch.value.trim();
      const terms = normalize(query).split(' ').filter(Boolean);
      let count = 0;
      for (const entry of entries) {
        const visible = (topic === 'all' || entry.topics.has(topic)) &&
          terms.every(term => entry.text.includes(term));
        entry.card.hidden = !visible;
        if (visible) count++;
      }
      for (const button of topicButtons) {
        button.setAttribute('aria-pressed', String(button.dataset.galleryTopic === topic));
      }
      galleryStatus.textContent = `${count} of ${cards.length} scenes`;
      galleryEmpty.hidden = count !== 0;
      galleryReset.disabled = !query && topic === 'all';
      if (save) {
        const url = new URL(location.href);
        if (query) url.searchParams.set('scene-search', query);
        else url.searchParams.delete('scene-search');
        if (topic !== 'all') url.searchParams.set('scene-topic', topic);
        else url.searchParams.delete('scene-topic');
        // Keep the deployment subpath, preview flags and current anchor.
        try { history.replaceState(history.state, '', url); } catch { /* file preview */ }
      }
    }
    galleryForm.addEventListener('submit', event => {
      event.preventDefault();
      updateSceneFilters(true);
    });
    gallerySearch.addEventListener('input', () => updateSceneFilters(true));
    for (const button of topicButtons) {
      button.addEventListener('click', () => {
        topic = button.dataset.galleryTopic;
        updateSceneFilters(true);
      });
    }
    galleryReset.addEventListener('click', () => {
      gallerySearch.value = '';
      topic = 'all';
      updateSceneFilters(true);
      gallerySearch.focus();
    });
    addEventListener('popstate', () => {
      readSceneFilters();
      updateSceneFilters(false);
    });
    readSceneFilters();
    updateSceneFilters(false);
    galleryTools.hidden = false;
  }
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
