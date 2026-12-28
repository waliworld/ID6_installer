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
  let last=null,backupRequest=null;
  await page.route('**/*',route=>{
   const req=route.request(),op=req.url().slice(base.length);
   if(!req.url().startsWith(base))return route.abort();
   if(op.startsWith('mynbt/') || ['','bundle-info','apps-catalog','addons-list','dme-inspector.js'].includes(op))return route.continue();
   if(op==='selfcheck')return route.fulfill({json:{Ok:true}});
   const body=req.postDataJSON();
   if(op==='coding-history')return route.fulfill({json:{Ok:true,Items:[{created:1760000000,path:'backup.ncd',state:'Checksum matched'}]}});
   if(op==='backup-list')return route.fulfill({json:{Ok:true,Items:[
     {id:'apps-saved.0123456789abcdef',digest:'a'.repeat(64),mode:body.platform==='entrynav2'?'entrynav':'standard',
      created:1760000000,operation:'save',apps:['BoostDeck','ShiftDeck'],display:'1280x480',
      version:'V20153I',path:'/var/opt/hmi/data/ID5/PluginBackups/apps-saved.0123456789abcdef'},
     {id:'apps.0102030405060708',legacy:true,path:'Legacy copy'}]}});
   if(op==='backup-export')return route.fulfill({contentType:'application/zip',body:Buffer.from('mock zip')});
   if(['backup-check','backup-create','backup-restore'].includes(op)){
     backupRequest={op,...body};
     return route.fulfill({json:{Ok:true,Verified:true,Result:'Verified '+op}});
   }
   if(op==='mynbt-check')return route.fulfill({json:{Ok:true,Check:'test-only',Operation:'install',Result:'Ready'}});
   if(op==='mynbt-change'){
    last=body;
    return route.fulfill({json:{Ok:true,Result:'Mock page installed'}});
   }
   if(op==='inspect'){
    const plat=body.Head.endsWith('1')?'nbt_evo':body.Head.endsWith('2')?'entrynav2':body.Head.endsWith('4')?'nbt_id4':'unknown';
    return route.fulfill({json:{Connected:true,Platform:plat,Ready:plat!=='unknown',Version:'V20153I',Display:'1280x480',MirrorReady:plat==='nbt_evo'}});
   }
   if(['apps-install','apps-uninstall','addon-install'].includes(op)){last=body;return route.fulfill({json:{Ok:true,Result:"mocked"}});}
   errors.push(op);return route.abort();
  });
  await page.goto(base);
  await page.waitForFunction(()=>document.querySelector('#pill').textContent==='Self-check OK');
  assert.equal(await page.locator('#bundle-apps li').count(),20);
  assert.equal(await page.locator("h1").innerText(),"iDrive Toolbox");
  await page.click('#backup-open');
  assert(await page.isHidden('#backup-actions'));
  await page.click('#backup-coding');
  await page.locator('#backup-history article').waitFor();
  assert.match(await page.innerText('#backup-history'),/Checksum matched/);
  await page.click('#backup-close');
  await page.click('#dme-open');
  const requests=[];
  const observe=req=>requests.push([req.method(),req.url()]);
  page.on('request',observe);
  const selectFile=(name,text)=>page.setInputFiles('#dme-input',
    {name,mimeType:'application/octet-stream',buffer:Buffer.from(text)});
  await selectFile('example.BIN','PRG ID: 1234ABCD\0CALID=ABCD0001\0ENGINE=B58B30M1\0CHASSIS=G20\0Generation=2\0MG1CS201\0private notes');
  await page.locator('#dme-result').waitFor();
  assert.equal(await page.innerText('#dme-program'),'1234ABCD');
  assert.equal(await page.innerText('#dme-engine'),'B58B30M1');
  assert.equal(await page.innerText('#dme-generation'),'2');
  assert(await page.locator('#dme').evaluate(el=>el.scrollWidth<=el.clientWidth));
  const [saved]=await Promise.all([page.waitForEvent('download'),page.click('#dme-save')]);
  const json=require('node:fs').readFileSync(await saved.path(),'utf8');
  const report=JSON.parse(json);
  assert.deepEqual(report.labels.chassis,['G20']);
  assert.equal(report.sha256,await page.innerText('#dme-hash'));
  assert.doesNotMatch(json,/example|private notes/i);
  assert.deepEqual(requests,[['GET',base+'dme-inspector.js']]);
  page.off('request',observe);
  await selectFile('empty.ori','');
  await page.waitForFunction(()=>document.querySelector('#dme-status').textContent.includes('empty'));
  assert(await page.isHidden('#dme-result'));
  assert.equal(await page.textContent('#dme-hash'),'');
  await selectFile('bad.txt','invalid');
  await page.waitForFunction(()=>document.querySelector('#dme-status').textContent.includes('.bin'));
  await page.locator('#dme-drop').evaluate(el=>{
    const dt=new DataTransfer();
    dt.items.add(new File(['unlabelled'],'unknown.ori'));
    el.dispatchEvent(new DragEvent('drop',{dataTransfer:dt}));
  });
  await page.locator('#dme-result').waitFor();
  assert.equal(await page.innerText('#dme-controller'),'Unknown');
  await page.click('#dme-clear');
  assert(await page.isHidden('#dme-result'));
  await page.keyboard.press('Escape');
  assert(await page.isHidden('#dme'));
  await page.click('#bundle-label');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.click('#bundle-label');
  assert(await page.isVisible("#mirror-card"));
  assert(await page.isDisabled("#mirror-install"));
  await page.focus("#tab-nbt_evo");
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.getAttribute("#tab-entrynav2","aria-selected"),"true");
  await page.click('#dme-open');
  assert(await page.isVisible('#dme'));
  assert.equal(await page.textContent('#dme-file'),'');
  await page.click('#dme-close');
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
  await page.click('#backup-open');
  await page.locator('#backup-check').waitFor();
  assert(await page.isDisabled('#backup-restore'));
  await page.click('#backup-check');
  await page.waitForFunction(()=>!document.querySelector('#backup-restore').disabled);
  assert(await page.locator('#backups').evaluate(el=>el.scrollWidth<=el.clientWidth));
  await page.click('#backup-restore');
  await page.waitForFunction(()=>!busy && document.querySelector('#backup-status').textContent.includes('backup-restore'));
  assert(backupRequest.confirmed && backupRequest.parked);
  assert.equal(backupRequest.id,'apps-saved.0123456789abcdef');
  assert.equal(backupRequest.Head,'192.0.2.1');
  const [zip]=await Promise.all([page.waitForEvent('download'),page.click('#backup-export')]);
  assert.match(zip.suggestedFilename(),/\.zip$/);
  await page.locator('#backup-history button').last().click();
  assert(await page.isHidden('#backup-buttons'));
  await page.click('#backup-create');
  await page.waitForFunction(()=>!busy && document.querySelector('#backup-status').textContent.includes('backup-create'));
  assert.equal(backupRequest.mode,'standard');
  await page.click('#backup-close');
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
  await page.click('#backup-open');
  await page.locator('#backup-check').waitFor();
  assert.equal(await page.inputValue('#backup-mode'),'entrynav');
  assert(await page.isDisabled('#backup-create'));
  assert(await page.isDisabled('#backup-restore'));
  await page.click('#backup-close');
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
  await page.click('#tab-nbt_id4');
  assert.equal(await page.locator('#bundle-apps li').count(),10);
  for(const id of ['sec2','sec4','sec5','sec6','sec-coding','sec-addons','sec-recover','backup-open','mirror-card']){
    assert(await page.isHidden('#'+id),id);
  }
  assert(await page.isDisabled('#id4-check'));
  await page.selectOption('#id4-app','g-force');
  assert.equal(await page.locator('#id4-style option').count(),3);
  assert(await page.isHidden('#id4-units'));
  await page.selectOption('#id4-style','classic');
  await page.waitForFunction(()=>document.querySelector('#id4-preview').naturalWidth>0);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  const [layout]=await Promise.all([page.waitForEvent('download'),page.click('#id4-export')]);
  assert.equal(layout.suggestedFilename(),'myNBT-g-force-classic.zip');
  await page.selectOption('#id4-app','boost-sport');
  await inspect(4);
  await page.click('#id4-check');
  await page.check('#id4-parked');
  await page.selectOption('#id4-style','bars');
  assert(await page.isHidden('#id4-change'));
  await page.click('#id4-check');
  assert(await page.isDisabled('#id4-change'));
  await page.check('#id4-parked');
  await page.click('#id4-change');
  await page.waitForFunction(()=>!busy);
  assert.equal(last.platform,'nbt_id4');
  assert.equal(last.app,'boost-sport');
  assert.equal(last.style,'bars');
  assert(last.parked && last.confirmed && last.remoteHmi && last.Check==='test-only');
  await inspect(1);
  assert(await page.isHidden('#id4-card'));
  assert(await page.isVisible('#backup-open'));
  assert.equal(await page.getAttribute('#tab-nbt_evo','aria-selected'),'true');
  await inspect(4);
  assert.equal(await page.getAttribute('#tab-nbt_id4','aria-selected'),'true');
  assert(await page.isHidden('#id4-confirm'));
  await page.click('#tab-nbt_evo');
  await inspect(3);assert(await page.evaluate(()=>document.getElementById('sec-coding').inert));
  assert.deepEqual(errors,[]);
  console.log('Chromium passed: iDrive 4, backup history, verification, export, restore, offline DME inspection, tabs, mirroring, offline inventory, three formats, bundled kits, tuning choices, target changes, unknown unit.');
 }finally{await browser?.close();child.kill();}
})().catch(e=>{console.error(e);process.exitCode=1})
