// Actual browser checks for the unified site index; no search service.
const assert = require('node:assert/strict');
const expectedCounts = {scene:10, recipe:6, route:4, doc:22};
const titles = {
  scene:'Rigid-body sandbox',
  recipe:'Render a first frame and pick an object',
  route:'WebGL2',
  doc:'Asset format coverage'
};
async function rows(page) {
  return page.locator('#developer-index-results li').evaluateAll(nodes=>nodes.map(li=>({
    kind:li.dataset.indexKind,title:li.querySelector('a strong').textContent,
    href:li.querySelector('a').getAttribute('href'),visible:!li.hidden,
  })));
}
async function checkComparison(page) {
  const scope = page.locator('#r46-comparison');
  assert(await scope.isVisible());
  const tables = [];
  for (const [id, expected, host, run] of [
    ['r46-static-comparison',[['29.35 / 35.70','29.30 / 30.30'],['34.90 / 42.50','31.45 / 34.50']],'9V74','51780916535/job/160079927784'],
    ['r46-moving-comparison',[['17.25 / 22.10','18.00 / 22.10'],['20.60 / 22.90','19.85 / 20.60']],'9V45','51780916529/job/160079927975'],
  ]) {
    const item=scope.locator('#'+id);
    const actual=await item.locator('tbody tr').evaluateAll(rs=>rs.map(r=>[...r.querySelectorAll('td')].map(c=>c.textContent.trim())));
    assert.deepEqual(actual,expected);
    assert((await item.innerText()).includes(host));
    assert((await item.innerText()).includes('byte-identical'));
    assert.equal(await item.locator('a[data-r46-run]').getAttribute('href'),'https://github.com/OnourImpram/tria-rs/actions/runs/'+run);
    tables.push({id,rows:actual,host,run});
  }
  assert.match(await scope.innerText(),/not physical GPU execution time/);
  assert.match(await scope.innerText(),/both 256-leaf block medians/i);
  return tables;
}
async function verifyDeveloperIndex({browser,base,origin,captureSignals,screenshot}) {
  const result={scope:'Actual local site index only; source-backed links, no device probe or remote search',views:[]};
  for(const [label,width,height] of [['desktop',1440,900],['mobile',390,844]]) {
    const context=await browser.newContext({viewport:{width,height},reducedMotion:'reduce'});
    const page=await context.newPage();
    captureSignals(page,origin,'developer-index-'+label);
    await page.goto(base+'?other=keep&scene-search=physics&task-search=unmatched&task-topic=assets&backend-profile=cpu#developer-index');
    const section=page.locator('#developer-index');
    assert(await section.isVisible(),'Missing unified developer index');
    const search=section.locator('#developer-index-search');
    const kind=section.locator('#developer-index-kind');
    const reset=section.locator('#developer-index-reset');
    const status=section.locator('#developer-index-status');
    const list=section.locator('#developer-index-results');
    assert(await search.isVisible()&&await kind.isVisible());
    assert.match(await status.textContent(),/42 indexed destinations/);
    assert(!await list.isVisible());
    const groups = {};
    for (const [key,count] of Object.entries(expectedCounts)) {
      await kind.selectOption(key);
      const visible=(await rows(page)).filter(r=>r.visible);
      assert.equal(visible.length,count,key);
      assert(visible.every(r=>r.kind===key && r.href && r.title));
      assert.equal(new Set(visible.map(r=>r.href)).size,count);
      groups[key]=visible;
    }
    const exactScene=groups.scene.find(r=>r.title===titles.scene);
    assert.equal(exactScene.href,'studio/?scene=physics-sandbox');
    const exactDoc=groups.doc.find(r=>r.title===titles.doc);
    assert.equal(exactDoc.href,'https://github.com/OnourImpram/tria-rs/blob/main/docs/ASSETS.md');
    // A meaningful technical term matches its real public method and no other task.
    await kind.selectOption('recipe');
    await search.fill('pickPixel');
    let visible=(await rows(page)).filter(r=>r.visible);
    assert.equal(visible.length,1);assert.equal(visible[0].title,titles.recipe);
    // A stale task filter cannot strand the linked result in a hidden article.
    const taskUrl=new URL(visible[0].href,page.url());
    assert.equal(taskUrl.hash,'#sdk-task-render-and-pick');
    assert.equal(taskUrl.searchParams.get('other'),'keep');
    assert.equal(taskUrl.searchParams.get('scene-search'),'physics');
    assert.equal(taskUrl.searchParams.has('task-search'),false);
    assert.equal(taskUrl.searchParams.has('task-topic'),false);
    await search.press('Enter');
    assert.equal((await rows(page)).filter(r=>r.visible).length,1);
    await list.locator('a').click();
    await page.waitForURL('**#sdk-task-render-and-pick');
    assert(await page.locator('#sdk-task-render-and-pick').isVisible());
    await page.goBack();assert.match(page.url(),/#developer-index$/);
    assert.equal(await search.inputValue(),'pickPixel');
    assert.equal(await kind.inputValue(),'recipe');
    await kind.selectOption('route');await search.fill('downlevel');
    visible=(await rows(page)).filter(r=>r.visible);
    assert.equal(visible.length,1);assert.equal(visible[0].title,titles.route);
    const routeUrl=new URL(visible[0].href,page.url());
    assert.equal(routeUrl.searchParams.get('backend-profile'),'webgl2');assert.equal(routeUrl.hash,'#backend-guide');
    assert.equal(routeUrl.searchParams.get('other'),'keep');
    await list.locator('a').click();
    await page.waitForURL('**#backend-guide');
    assert(await page.locator('#backend-panel-webgl2').isVisible());
    assert.equal(await page.locator('#backend-webgl2').isChecked(),true);
    await page.goBack();
    await kind.selectOption('doc');await search.fill('glTF');
    visible=(await rows(page)).filter(r=>r.visible);
    assert.equal(visible.length,3);assert(visible.some(r=>r.title===titles.doc));
    assert(visible.some(r=>r.title==='glTF level-zero sampling'));
    assert(visible.some(r=>r.title==='Three.js GLB interchange lesson'));
    await kind.selectOption('all');
    assert.deepEqual(new Set((await rows(page)).filter(r=>r.visible).map(r=>r.kind)),new Set(['scene','recipe','route','doc']));
    await kind.selectOption('doc');
    const newSources = [
      ['setMaterialAt','Per-attachment materials','packages/tria-web/README.md#editing-imported-model-resources'],
      ['level-zero','glTF level-zero sampling','docs/ASSETS.md#exact-gltf-level-zero-sampling'],
      ['opaque material','Opaque material preparation (operation counts)','docs/OPAQUE_MATERIAL_PREPARATION.md'],
      ['RTX 5080','RTX 5080 (unrun hardware diagnostic)','docs/LOCAL_NVIDIA_WEBGPU_COMPARISON.md']
    ];
    for (const [query,title,path] of newSources) {
      await search.fill(query);
      visible=(await rows(page)).filter(r=>r.visible);
      assert.equal(visible.length,1,query);
      assert.equal(visible[0].title,title);
      assert.equal(visible[0].href,'https://github.com/OnourImpram/tria-rs/blob/main/'+path);
    }
    await search.fill('GLTFExporter');
    visible=(await rows(page)).filter(r=>r.visible);
    assert.equal(visible.length,1);assert.equal(visible[0].title,'Three.js GLB interchange lesson');
    const lessonURL=new URL(visible[0].href,page.url());
    assert.equal(lessonURL.origin,origin);assert.equal(lessonURL.hash,'#threejs-bridge');
    assert.equal(lessonURL.searchParams.get('other'),'keep');
    await list.locator('a').focus();await page.keyboard.press('Enter');
    await page.waitForURL('**#threejs-bridge');
    assert(await page.locator('#threejs-bridge').isVisible());
    await page.goBack();assert.match(page.url(),/#developer-index$/);
    assert.equal(await search.inputValue(),'GLTFExporter');assert.equal(await kind.inputValue(),'doc');
    await search.fill('glTF');
    const evidenceImage=await screenshot(page,'developer-index-'+label);
    await kind.selectOption('all');await search.fill('zz-no-such-item');
    assert.equal((await rows(page)).filter(r=>r.visible).length,0);
    assert.match(await status.textContent(),/No matching destinations/);
    await reset.focus();await page.keyboard.press('Enter');
    assert.equal(await search.inputValue(),'');assert.equal(await kind.inputValue(),'all');
    assert.equal(await search.evaluate(el=>document.activeElement===el),true);
    assert.equal(new URL(page.url()).searchParams.has('developer-search'),false);
    assert.equal(new URL(page.url()).searchParams.has('developer-kind'),false);
    // Untrusted query is always literal input; duplicate fields are ignored.
    const injection='<img src=x onerror=alert(1)>';
    await page.goto(base+'?other=keep&developer-kind=__proto__&developer-search='+encodeURIComponent(injection)+'#developer-index');
    assert.equal(await search.inputValue(),injection);assert.equal(await kind.inputValue(),'all');
    assert.equal(await page.locator('img[src="x"]').count(),0);assert(!await list.isVisible());
    await page.goto(base+'?developer-search='+'x'.repeat(600)+'&other=keep#developer-index');
    assert.equal((await search.inputValue()).length,120);
    assert.equal(new URL(page.url()).searchParams.get('developer-search').length,120);
    await page.goto(base+'?developer-search=a&developer-search=b&developer-kind=doc&developer-kind=scene&other=keep#developer-index');
    assert.equal(await search.inputValue(),'');assert.equal(await kind.inputValue(),'all');
    assert.equal(new URL(page.url()).searchParams.get('other'),'keep');
    // Real CSS layout and accessible native control border contrast.
    const access=await section.evaluate(el=>{
      const elements=[...el.querySelectorAll('input,select,button,nav a')];
      const c=getComputedStyle;
      const lum=x=>{const rgb=x.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]};
      const ratio=(x,y)=>(Math.max(lum(x),lum(y))+.05)/(Math.min(lum(x),lum(y))+.05);
      return {minHeight:Math.min(...elements.filter(n=>n.getBoundingClientRect().height>0).map(n=>n.getBoundingClientRect().height)),
        scrollWidth:document.documentElement.scrollWidth,viewport:innerWidth,
        fields:[...el.querySelectorAll("input,select")].map(n=>({border:ratio(c(n).borderTopColor,c(n).backgroundColor),foreground:ratio(c(n).color,c(n).backgroundColor)}))};
    });
    assert(access.minHeight>=44 && access.scrollWidth<=width+1,JSON.stringify(access));
    const tested=access.fields.slice(0,2);assert(tested.every(v=>v.border>=3 && v.foreground>=4.5),JSON.stringify(access));
    const comparison=await checkComparison(page);
    await page.locator('#r46-comparison').scrollIntoViewIfNeeded();
    const comparisonImage=await screenshot(page,'r46-historical-comparison-'+label);
    result.views.push({label,groups:Object.fromEntries(Object.entries(groups).map(([k,v])=>[k,v.length])),
      taskNavigation:true,backendNavigation:true,keyboard:true,history:true,crossCategory:true,newSources:4,migrationLesson:true,queryBound:120,duplicateSafe:true,literalInput:true,
      dimensions:access,comparison,evidenceImage,comparisonImage});
    await context.close();
  }
  const nojs=await browser.newContext({viewport:{width:390,height:844},javaScriptEnabled:false});
  const page=await nojs.newPage();captureSignals(page,origin,'developer-index-no-js');await page.goto(base+'#developer-index');
  assert(!await page.locator('#developer-index-tools').isVisible());
  const links=await page.locator('#developer-index nav a').evaluateAll(nodes=>nodes.map(n=>({href:n.getAttribute('href'),visible:n.getBoundingClientRect().height>0})));
  assert.deepEqual(links.map(n=>n.href),['#showcase','#sdk-task-finder','#backend-guide','#resources']);
  assert(links.every(n=>n.visible));
  assert.equal(await page.locator('#resources .resource-grid a').count(),22);
  const migration=page.locator('#resources .resource-grid a[href="#threejs-bridge"]');assert.equal(await migration.count(),1);assert(await migration.isVisible());
  result.noJavaScript={toolsHidden:true,browseLinks:links,originalDocLinks:22,migrationLessonLink:true};
  await nojs.close();
  return result;
}
module.exports={verifyDeveloperIndex};
