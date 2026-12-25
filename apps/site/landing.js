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

// SDK tasks: separately scoped filter and exact public snippet copy.
(() => {
  "use strict";
  const tools = document.getElementById("sdk-task-tools");
  if (!tools) return;
  const search = document.getElementById("sdk-task-search");
  const form = document.getElementById("sdk-task-search-form");
  const status = document.getElementById("sdk-task-status");
  const empty = document.getElementById("sdk-task-empty");
  const reset = document.getElementById("sdk-task-reset");
  const cards = [...document.querySelectorAll("#sdk-task-grid .sdk-task")];
  const buttons = [...tools.querySelectorAll("[data-sdk-topic]")];
  const topics = new Set(buttons.map(button => button.dataset.sdkTopic));
  const normal = text => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim();
  const indexed = cards.map(card => ({
    card,
    text: normal([
      card.querySelector("h3").textContent,
      card.querySelector(".sdk-task-methods").textContent,
      card.querySelector(".sdk-task-expected").textContent,
      card.dataset.sdkTerms
    ].join(" "))
  }));
  let selected = "all";
  function fromUrl() {
    const params = new URL(location.href).searchParams;
    search.value = (params.get("task-search") || "").slice(0, 120);
    selected = topics.has(params.get("task-topic")) ? params.get("task-topic") : "all";
  }
  function render({persist = true} = {}) {
    if (search.value.length > 120) search.value = search.value.slice(0, 120);
    const words = normal(search.value).split(/\s+/).filter(Boolean);
    let count = 0;
    for (const {card, text} of indexed) {
      const match = (selected === "all" || card.dataset.sdkTopic === selected)
        && words.every(word => text.includes(word));
      card.hidden = !match;
      if (match) count++;
    }
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.sdkTopic === selected));
    status.textContent = count + " of " + cards.length + " tasks";
    empty.hidden = count !== 0;
    reset.disabled = !search.value && selected === "all";
    if (persist) {
      const url = new URL(location.href);
      if (search.value) url.searchParams.set("task-search", search.value); else url.searchParams.delete("task-search");
      if (selected !== "all") url.searchParams.set("task-topic", selected); else url.searchParams.delete("task-topic");
      if (url.href !== location.href) history.replaceState(history.state, "", url.href);
    }
  }
  tools.hidden = false;
  fromUrl(); render();
  search.addEventListener("input", () => render());
  form.addEventListener("submit", event => { event.preventDefault(); render(); });
  for (const button of buttons) button.addEventListener("click", () => { selected = button.dataset.sdkTopic; render(); });
  reset.addEventListener("click", () => { search.value = ""; selected = "all"; render(); search.focus(); });
  addEventListener("popstate", () => { fromUrl(); render({persist:false}); });

  for (const card of cards) {
    const button = card.querySelector(".sdk-task-copy");
    const code = card.querySelector("pre code");
    const copyStatus = card.querySelector(".sdk-task-copy-status");
    const manual = document.createElement("textarea");
    manual.readOnly = true;
    manual.hidden = true;
    manual.className = "sdk-task-manual-copy";
    manual.setAttribute("aria-label", "Complete snippet for manual copy");
    card.querySelector(".sdk-task-actions").append(manual);
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        if (!navigator.clipboard?.writeText) throw Error("Clipboard unavailable");
        await navigator.clipboard.writeText(code.textContent);
        manual.hidden = true;
        copyStatus.textContent = "Copied the complete snippet.";
      } catch {
        // A text selection across PRE nodes can drop the terminal newline.
        // Select the exact snippet string in a visible readonly text field instead.
        manual.value = code.textContent;
        manual.hidden = false;
        manual.focus();
        manual.select();
        copyStatus.textContent = "Clipboard unavailable; complete snippet selected. Copy it manually.";
      }
    });
  }
})();

// R46 Web backend route selection; independent of scene and task filters.
(() => {
  const section = document.querySelector("#backend-guide");
  if (!section) return;
  const select = section.querySelector("#backend-guide-select");
  const status = section.querySelector("#backend-guide-status");
  const radios = [...section.querySelectorAll('input[name="backend-profile"]')];
  const panels = [...section.querySelectorAll("[data-backend-profile]")];
  const routes = new Map([
    ["cpu", "CPU only"], ["asset-cpu", "CPU + assets"],
    ["webgpu", "WebGPU"], ["webgl2", "WebGL2"],
  ]);
  const key = "backend-profile";
  const urlRoute = () => {
    const values = new URL(window.location.href).searchParams.getAll(key);
    return values.length === 1 && routes.has(values[0]) ? values[0] : "cpu";
  };
  const choose = (value, write) => {
    if (!routes.has(value)) return;
    for (const input of radios) input.checked = input.value === value;
    for (const panel of panels) panel.hidden = panel.dataset.backendProfile !== value;
    status.textContent = "Selected route: " + routes.get(value) + ". No device has been tested.";
    if (write) {
      const url = new URL(window.location.href);
      url.searchParams.set(key, value);
      window.history.replaceState(window.history.state, "", url);
    }
  };
  // Progressive enhancement: with JS disabled (or incomplete markup), all
  // static articles and evidence remain visible. No GPU/CPU runtime is opened.
  if (!select || !status || radios.length !== routes.size || panels.length !== routes.size ||
      new Set(radios.map(input => input.value)).size !== routes.size ||
      new Set(panels.map(panel => panel.dataset.backendProfile)).size !== routes.size ||
      !radios.every(input => routes.has(input.value)) ||
      !panels.every(panel => routes.has(panel.dataset.backendProfile))) return;
  choose(urlRoute(), false);
  select.hidden = false;
  status.hidden = false;
  for (const input of radios) input.addEventListener("change", () => {
    if (input.checked) choose(input.value, true);
  });
  window.addEventListener("popstate", () => choose(urlRoute(), false));
})();

// R47 unified developer index. Results reuse the site's existing destinations;
// this is an authored link index, not a crawl or a complete API search.
(() => {
  const section = document.getElementById("developer-index");
  if (!section) return;
  const tools = section.querySelector("#developer-index-tools");
  const form = section.querySelector("#developer-index-form");
  const search = section.querySelector("#developer-index-search");
  const kind = section.querySelector("#developer-index-kind");
  const reset = section.querySelector("#developer-index-reset");
  const status = section.querySelector("#developer-index-status");
  const results = section.querySelector("#developer-index-results");
  if (![tools, form, search, kind, reset, status, results].every(Boolean)) return;
  const labels = new Map([["scene","Live scene"],["recipe","Runnable Web recipe"],["route","Backend route"],["doc","Documentation"]]);
  const normal = text => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim();
  const words = text => normal(text).split(/\s+/).filter(Boolean);
  const entries = [];
  const record = (type, title, extra, href) => {
    if (!title || !href) return;
    entries.push({type,title,search:normal([title,labels.get(type),extra].join(" ")),href});
  };
  const currentLink = (hash, change) => {
    const url = new URL(location.href);
    change(url.searchParams);
    url.hash = hash;
    return url.href;
  };
  for (const card of document.querySelectorAll("#gallery-grid .scene-card")) {
    const title = card.querySelector("h3")?.textContent;
    const link = card.querySelector(".scene-link")?.getAttribute("href");
    if (!/^studio\/\?scene=[a-z0-9-]+$/.test(link || "")) continue;
    record("scene",title,[card.dataset.search,card.dataset.topics,card.querySelector(".scene-meta > p")?.textContent].join(" "),()=>link);
  }
  for (const card of document.querySelectorAll("#sdk-task-grid .sdk-task")) {
    if (!/^sdk-task-[a-z0-9-]+$/.test(card.id)) continue;
    record("recipe",card.querySelector("h3")?.textContent,[card.dataset.sdkTerms,card.querySelector(".sdk-task-methods")?.textContent].join(" "),
      ()=>currentLink(card.id, params => { params.delete("task-search"); params.delete("task-topic"); }));
  }
  for (const label of document.querySelectorAll("#backend-guide .backend-guide-option")) {
    const route = label.querySelector("input")?.value;
    if (!["cpu","asset-cpu","webgpu","webgl2"].includes(route)) continue;
    record("route",label.querySelector("strong")?.textContent,label.querySelector("small")?.textContent,
      ()=>currentLink("backend-guide", params => params.set("backend-profile",route)));
  }
  for (const link of document.querySelectorAll("#resources .resource-group a")) {
    const href = link.getAttribute("href");
    // Only this authored local lesson may enter the documentation index.
    if (href === "#threejs-bridge" && document.getElementById("threejs-bridge")) {
      record("doc",link.textContent,link.closest("li")?.dataset.indexTerms || "",
        ()=>currentLink("threejs-bridge",()=>{}));
      continue;
    }
    if (!/^https:\/\/github\.com\/OnourImpram\/tria-rs(?:[\/#]|$)/.test(href || "")) continue;
    record("doc",link.textContent,link.closest("li")?.dataset.indexTerms || "",()=>href);
  }
  if (!entries.length || [...labels.keys()].some(type => !entries.some(entry => entry.type === type))) return;

  const unique = (params,key) => {
    const values = params.getAll(key);
    return values.length === 1 ? values[0] : "";
  };
  const validKind = value => labels.has(value) ? value : "all";
  function fromUrl() {
    const params = new URL(location.href).searchParams;
    search.value = unique(params,"developer-search").slice(0,120);
    kind.value = validKind(unique(params,"developer-kind"));
  }
  function render(persist = true) {
    search.value = search.value.slice(0,120);
    const query = words(search.value);
    const selected = validKind(kind.value);
    const active = query.length > 0 || selected !== "all";
    reset.disabled = !search.value && selected === "all";
    if (persist) {
      const url = new URL(location.href);
      if (search.value) url.searchParams.set("developer-search",search.value); else url.searchParams.delete("developer-search");
      if (selected !== "all") url.searchParams.set("developer-kind",selected); else url.searchParams.delete("developer-kind");
      if (url.href !== location.href) history.replaceState(history.state,"",url.href);
    }
    results.replaceChildren();
    const matching = active ? entries.filter(entry => (selected === "all" || entry.type === selected) && query.every(term => entry.search.includes(term))) : [];
    for (const entry of matching) {
      const item = document.createElement("li");
      item.dataset.indexKind = entry.type;
      const link = document.createElement("a");
      link.href = entry.href();
      const badge = document.createElement("small");
      badge.textContent = labels.get(entry.type);
      const title = document.createElement("strong");
      title.textContent = entry.title;
      link.append(badge,title);
      item.append(link);
      results.append(item);
    }
    results.hidden = !matching.length;
    status.textContent = !active ? entries.length + " indexed destinations. Enter a search or choose a result type." :
      (matching.length ? matching.length + " of " + entries.length + " destinations." :
      "No matching destinations. Try another term or clear the search.");
  }
  fromUrl();
  render();
  tools.hidden = false;
  search.addEventListener("input",()=>render());
  kind.addEventListener("change",()=>render());
  form.addEventListener("submit",event=>{event.preventDefault();render();});
  reset.addEventListener("click",()=>{search.value="";kind.value="all";render();search.focus();});
  addEventListener("popstate",()=>{fromUrl();render(false);});
})();
