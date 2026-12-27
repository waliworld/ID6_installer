// Run from the repository root with Playwright and Chromium installed. All vehicle calls are mocked.
const { chromium }=require('playwright');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const readline=require('node:readline');
(async()=>{
 const child=spawn('python',['app.py','--no-browser']);
 let browser;
 try {
  const lines=readline.createInterface({input:child.stdout});
  const base=await new Promise((resolve,reject)=>{
   const t=setTimeout(()=>reject(new Error('no app')),8000);
   lines.on('line',line=>{if(line.trim().startsWith('Open: ')){clearTimeout(t);resolve(line.trim().slice(6))}});
  });
  browser=await chromium.launch({executablePath:process.env.CHROMIUM || undefined});
  let page=await browser.newPage({viewport:{width:405,height:830}});
  page.setDefaultTimeout(4500);
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  let last=null;
  await page.route('**/*',route=>{
   const req=route.request(),op=req.url().slice(base.length);
   if(!req.url().startsWith(base))return route.abort();
   if(['','bundle-info','apps-catalog','addons-list'].includes(op))return route.continue();
   if(op==='selfcheck')return route.fulfill({json:{Ok:true}});
   const body=req.postDataJSON();
   if(op==='inspect'){
    const plat=body.Head.endsWith('1')?'nbt_evo':body.Head.endsWith('2')?'entrynav2':'unknown';
    return route.fulfill({json:{Connected:true,Platform:plat,Ready:plat!=='unknown',Version:'V20153I',Display:'1280x480',MirrorReady:plat==='nbt_evo'}});
   }
   if(['apps-install','apps-uninstall','addon-install'].includes(op)){last=body;return route.fulfill({json:{Ok:true,Result:"mocked"}});}
   errors.push(op);return route.abort();
  });
  await page.goto(base);
  await page.waitForFunction(()=>document.querySelector('#pill').textContent==='Self-check OK');
  assert.equal(await page.locator('#bundle-apps li').count(),20);
  await page.click('#bundle-label');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.click('#bundle-label');
  assert(await page.isVisible("#mirror-card"));
  assert(await page.isDisabled("#mirror-install"));
  await page.focus("#tab-nbt_evo");
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.getAttribute("#tab-entrynav2","aria-selected"),"true");
  assert.equal(await page.locator("#bundle-apps li").count(),13);
  assert.equal(await page.locator(".step:visible").count(),3);
  assert.equal(await page.locator("#sec4 .eyebrow").innerText(),"STEP 3");
  for(const sel of ["#sec2","#sec5","#sec-coding","#sec-recover","#mirror-card","#menu-format"]){
    assert(await page.isHidden(sel),sel);
  }
  await page.click('#bundle-label');
  assert(await page.isHidden('a[href="phone/BMWPlus.zip"]'));
  await page.click('#bundle-label');
  let inspect=async n=>{
   await page.fill('#Head','192.0.2.'+n);
   await page.click('#inspect');
   await page.waitForFunction(()=>!busy && document.querySelector('#pill').textContent!=='Reading');
  };
  await inspect(1);
  assert.equal(await page.locator('#app-list input').count(),16);
  assert.equal(await page.locator('.addon').count(),3);
  assert.equal(await page.locator('.kit').count(),0);
  page.on('dialog',d=>d.accept());
  assert.equal(await page.getAttribute("#tab-nbt_evo","aria-selected"),"true");
  await page.check("#mirror-parked");
  assert(await page.isDisabled("#mirror-install"));
  await page.check("#mirror-carplay");
  await page.click("#mirror-install");
  await page.waitForFunction(()=>!busy);
  assert.equal(last.mode,"mirror");
  assert.deepEqual(last.apps,["Airplay"]);
  assert(last.parked && last.wirelessCarPlay);
  assert(await page.isDisabled("#mirror-install"));
  await page.click("#mirror-remove");
  await page.waitForFunction(()=>!busy);
  assert.equal(last.mode,"mirror");
  await page.locator('.ai').first().click();await page.waitForFunction(()=>!busy);
  assert.equal(last.id,'nbt-aad');assert(!('kit' in last));
  await page.selectOption('#app-mode','fullscreen');
  await page.waitForFunction(()=>document.querySelectorAll('#app-list input').length===15);
  await page.check('[value="MhdMaps"]');await page.check('[value="MgFlasher"]');
  assert.equal(await page.locator('#app-list input:checked').count(),1);
  await page.click('#apps-go');await page.waitForFunction(()=>!busy);
  assert.equal(last.mode,'fullscreen');assert.deepEqual(last.apps,['MgFlasher']);
  await page.selectOption('#app-op','uninstall');await page.check('[value="ShiftDeck"]');
  await inspect(2);
  assert.equal(await page.inputValue('#app-op'),'install');
  assert.equal(await page.inputValue('#app-mode'),'entrynav');
  assert.equal(await page.locator('.addon').count(),1);
  assert.equal(await page.locator('#app-list input:checked').count(),0);
  await page.check('[value="ShiftDeck"]');assert(await page.isDisabled('#apps-go'));
  await page.selectOption('#app-display','800x480');assert(await page.isEnabled('#apps-go'));
  await page.click('#tab-nbt_evo');
  assert.equal(await page.inputValue('#Head'),'');
  assert.equal(await page.locator('#app-list input').count(),0);
  assert(await page.isDisabled('#mirror-install'));
  await inspect(3);assert(await page.evaluate(()=>document.getElementById('sec-coding').inert));
  assert.deepEqual(errors,[]);
  console.log('Chromium passed: tabs, mirroring, offline inventory, three formats, bundled kits, tuning choices, target changes, unknown unit.');
 }finally{await browser?.close();child.kill();}
})().catch(e=>{console.error(e);process.exitCode=1})
