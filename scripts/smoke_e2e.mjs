import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';

const origin='http://127.0.0.1:8729';
const folder=new URL('../deliverables/screenshots/',import.meta.url);
await mkdir(folder,{recursive:true});
const pictures=[
  '01_工作台导入尺寸表','02_物料清单与设计稿匹配_低分拦截',
  '03_一键出片结果与质检汇总','04_真实PDF叠线放大镜检视_1比10主背景板',
  '05_带警示放行输出对比','06_材质档位与命名规则后台','07_隐私与本地隔离中心','08_清空清零核验完成'
];
const api=(path,opts={})=>fetch(origin+'/api'+path,{...opts,redirect:'error',signal:AbortSignal.timeout(15000)});
async function get(path,opts) {
  const response=await api(path,opts);
  assert.equal(response.status,200,path+' · HTTP '+response.status);
  return response.json();
}
async function waitForHealth() {
  for (let i=0;i<45;i++) {
    const r=await api('/health').catch(()=>null);
    if (r?.status===200) {
      const h=await r.json();
      assert.notEqual(h.font_ok,false,'中文字体不可用');
      return;
    }
    await delay(500);
  }
  throw Error('未检测到本机 8729 服务，请先启动 scripts/run.sh');
}
await waitForHealth();
const browser=await chromium.launch({executablePath:process['env'].CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless:true,args:['--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
const faults=[];
let restore;
try {
  const context=await browser.newContext({offline:true,viewport:{width:1600,height:1000},deviceScaleFactor:2,
    acceptDownloads:true,serviceWorkers:'block',locale:'zh-CN',reducedMotion:'reduce'});
  const allowed=url=>/^(?:blob:|data:)/.test(url) || new URL(url).origin===origin;
  // Keep Chrome offline. Only a request for the exact local origin reaches the real server.
  await context.route('**/*',async route=>{
    const url=route.request().url();
    if (!allowed(url)) { faults.push('外域请求 '+url); return route.abort(); }
    if (!url.startsWith(origin+'/')) return route.continue();
    try {
      const response=await route.fetch({maxRedirects:0,timeout:480000});
      await route.fulfill({response});
    } catch(e) {
      faults.push('请求失败 '+url+' '+e.message);
      await route.abort().catch(()=>{});
    }
  });
  const page=await context.newPage();
  page.on('request',req=>{ if (!allowed(req.url())) faults.push('外域 '+req.url()); });
  page.on('pageerror',e=>faults.push(e.message));
  page.on('websocket',ws=>faults.push('WebSocket '+ws.url()));
  page.on('response',r=>{if (r.status()>=400) faults.push(r.status()+' '+r.url());});
  page.setDefaultTimeout(25000);
  const el=sel=>page.locator(sel);
  const wait=sel=>el(sel).waitFor({state:'visible'});
  const click=sel=>el(sel).click();
  const settle=async()=>{
    await el('main[inert]').waitFor({state:'detached',timeout:480000});
    if (await el('#toast.error').isVisible()) throw Error(await el('#toast').innerText());
    assert.deepEqual(faults,[]);
  };
  async function action(sel) { await click(sel); await settle(); }
  async function capture(n,target) {
    await settle();
    await el('#toast').waitFor({state:'hidden'});
    if (target) await el(target).evaluate(e=>e.scrollIntoView({block:'start'}));
    else await page.evaluate(()=>scrollTo(0,0));
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    const img=await page.screenshot({path:fileURLToPath(new URL(pictures[n-1]+'.png',folder)),animations:'disabled'});
    assert.equal(img.readUInt32BE(16),3200);
    assert.equal(img.readUInt32BE(20),2000);
    console.log('PNG',pictures[n-1]);
  }
  async function responsive() {
    for (const [width,height] of [[390,844],[1280,800],[1440,900],[1600,1000]]) {
      await page.setViewportSize({width,height});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0,'横向溢出 '+width);
    }
  }
  async function download(selector) {
    const [d]=await Promise.all([page.waitForEvent('download',{timeout:120000}),click(selector)]);
    assert.equal(await d.failure(),null);
    return readFile(await d.path());
  }
  async function createJob(strict) {
    await el('#strict').setChecked(strict);
    const [response]=await Promise.all([page.waitForResponse(r=>r.url()===origin+'/api/jobs' && r.request().method()==='POST',
      {timeout:480000}),action('#export')]);
    assert.equal(response.status(),200);
    await wait('#results');
    const job=await response.json();
    assert.equal(job.summary.total,10);
    assert.equal(job.items.length,10);
    assert.equal(job.strict_mode,strict);
    assert.equal(job.summary.exported,strict?9:10);
    assert.equal(job.summary.blocked,strict?1:0);
    assert.equal(job.summary.failed,0);
    const low=job.items.find(x=>x.material_code==='HN-M02');
    assert.equal(low.qc.status,'FAIL');
    assert.equal(low.status,strict?'blocked':'exported_with_warning');
    assert.match(await el('#results [data-code="HN-M02"]').innerText(),strict?/已拦截.*E_DPI_BLOCKED/s:/警示放行.*FAIL/s);
    if(strict) assert.equal(low.error_code,'E_DPI_BLOCKED');
    console.log(strict?'严格 9+1':'警示 10+0',job.job_id);
    return job;
  }
  async function preview(selector) {
    const [r]=await Promise.all([page.waitForResponse(r=>r.url().includes('/HN-M01/preview.png?'),
      {timeout:120000}),click(selector)]);
    assert.equal(r.status(),200);
    assert.match(r.headers()['content-type'],/^image\/png/);
    assert.equal(decodeURIComponent(r.headers()['x-rendered-from']), first.filename);
    const renderer=r.headers()['x-preview-renderer'];
    assert(['pypdfium2','local-pdf-streams'].includes(renderer));
    console.log('成品渲染',renderer);
    const bytes=await r.body();
    assert.equal(bytes.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
    await page.waitForFunction(()=>{const im=document.querySelector('#preview');return !im.hidden && im.complete && im.naturalWidth>0;});
    const [w,h]=await el('#preview').evaluate(img=>[img.naturalWidth,img.naturalHeight]);
    assert.deepEqual([w,h],[bytes.readUInt32BE(16),bytes.readUInt32BE(20)]);
    return {overlay:new URL(r.url()).searchParams.get('overlay'),w,h,bytes};
  }
  assert.equal((await get('/privacy/purge',{method:'POST'})).verified_zero,true);
  assert.equal((await get('/privacy/status')).total_files,0);
  await page.goto(origin+'/#/workbench');
  await wait('#health.ok');
  for (const [name,profile,w,h] of [
    ['参考_兼容26物料清单.xlsx','26_material_list',12000,4500],
    ['参考_兼容27报价单.xlsx','27_quote_rows',6000,2500]]) {
    const buffer=await readFile(new URL('../deliverables/tables/'+name,import.meta.url));
    const [r]=await Promise.all([
      page.waitForResponse(r=>r.url().endsWith('/datasets/import')),
      el('#tableFile').setInputFiles({name,mimeType:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',buffer})
    ]);
    await settle();
    const ds=await r.json();
    assert.equal(ds.compat_profile,profile);
    assert.deepEqual([ds.items[0].width_mm,ds.items[0].height_mm],[w,h]);
    assert((await el('#rows tr').first().innerText()).includes(w+' × '+h));
  }
  console.log('兼容表 PASS · #26 12000×4500 · #27 6000×2500');
  await action('#outdoor');
  assert.equal(await el('#rows tr:visible').count(),6);
  await action('#summit');
  assert.equal(await el('#rows tr:visible').count(),10);
  await responsive();
  await capture(1);
  const [picker]=await Promise.all([page.waitForEvent('filechooser'),click('#rows [data-code="HN-M02"] button')]);
  const filename='HN-TEST-LOW_签到墙低分测试.png';
  const bytes=await readFile(new URL('../deliverables/samples/'+filename,import.meta.url));
  await picker.setFiles({name:filename,mimeType:'image/png',buffer:bytes});
  await settle();
  await wait('#rows [data-code="HN-M02"] .FAIL');
  await action('#match');
  assert.equal(await el('#rows .PASS').count(),10,'标准示例应全部合格');
  await action('#modes label:has(input[value="cover"])');
  for (const [code,expected] of [['HN-M09','297.51'],['HN-M10','287.06']]) {
    const row=el('#rows [data-code="'+code+'"]');
    assert.equal(await row.locator('.WARN').count(),1);
    assert((await row.innerText()).includes(expected+' / 300'));
  }
  await action('#modes label:has(input[value="mirror"])');
  assert.equal(await el('#rows .PASS').count(),10);
  console.log('切换出血预检 PASS · cover 297.51 / 287.06 WARN · mirror 10 PASS');
  await action('#low');
  await wait('#rows [data-code="HN-M02"] .FAIL');
  assert.equal(await el('#rows .PASS').count(),9);
  await el('#strict').check();
  await responsive();
  await capture(2,'#materials');
  const strict=await createJob(true);
  await action('#verify');
  assert.match(await el('#verdict').innerText(),/独立回读通过/);
  await capture(3,'#results');
  const job=await createJob(false);
  await capture(5,'#results');
  const first=job.items.find(it=>it.material_code==='HN-M01');
  const a=await preview('#results [data-code="HN-M01"] [data-inspect]');
  assert.match(await el('#renderer').innerText(),/渲染/);
  const [x0,y0,x1,y1]=first.boxes_pt.media;
  assert(Math.abs(a.w/a.h-(x1-x0)/(y1-y0))<.005,'预览图与 MediaBox 比例不符');
  assert.equal(a.overlay,'trim,bleed,media,safe');
  const b=await preview('[value=safe]');
  assert(!b.overlay.includes('safe'));
  assert(!a.bytes.equals(b.bytes),'安全区切换后图像未改变');
  await preview('[value=safe]');
  await click('#marks');
  assert.match(await el('#preview').evaluate(im=>im.style.clipPath),/^inset/);
  await click('#marks');
  assert.equal(await el('#preview').evaluate(im=>im.style.clipPath),'none');
  const detail=await el('#details').innerText();
  for(const pattern of [/6000\s*×\s*3000/,/1:10/,/TrimBox/,/MediaBox/,/BleedBox/,/CropBox/]) assert.match(detail,pattern);
  await responsive();
  await el('#proof').evaluate(e=>e.scrollIntoView());
  const rect=await el('#preview').boundingBox();
  await page.mouse.move(rect.x+rect.width*.808,rect.y+rect.height*.468);
  await wait('#loupe');
  assert.match(await el('#coords').textContent(),/mm.*pt/);
  assert(await el('canvas').evaluate(c=>c.getContext('2d').getImageData(100,100,1,1).data[3]>0));
  await capture(4,'#proof');
  const prefix='/jobs/'+job.job_id;
  const pdf=await download('#details a[download]');
  assert.equal(pdf.subarray(0,5).toString(),'%PDF-');
  const zip=await download('#bundle');
  execFileSync('python3',['-B','-c',`
import io,sys,zipfile,json
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
    names=z.namelist()
    assert len(names)==len(set(names))==13,names
    assert all('/' not in n and '\\\\' not in n for n in names)
    pdf=[n for n in names if n.endswith('.pdf')]
    assert len(pdf)==10 and all(z.read(n).startswith(b'%PDF-') for n in pdf)
    assert z.read('印前质检明细.xlsx').startswith(b'PK')
    assert z.read('印前质检明细.csv').strip()
    assert len(json.loads(z.read('manifest.json'))['items'])==10
    assert z.testzip() is None
`],{input:zip});
  for (const ext of ['xlsx','csv']) {
    const report=await download('#results a[href$="report.'+ext+'"]');
    assert(ext==='xlsx'?report.subarray(0,2).toString()==='PK':report.toString().includes('HN-M02'));
  }
  const verify=await get(prefix+'/verify');
  assert.equal(verify.all_passed,true);
  assert.equal(verify.items.length,10);
  await click('nav a[href="#/settings"]');
  const dpi=el('#dpi-indoor_photo');
  const initial=await dpi.inputValue();
  await click('[data-key=scale]');
  assert.match(await el('#sampleName').innerText(),/1to10/);
  await el('#template').fill((await get('/settings')).naming_template);
  restore=await get('/settings');
  const changed=initial==='120'?'130':'120';
  await dpi.fill(changed);
  await action('#save');
  assert.match(await el('#toast').innerText(),/规则已保存/);
  await page.reload();
  assert.equal(await dpi.inputValue(),changed);
  await dpi.fill(initial);
  await action('#save');
  await action('#restore');
  assert.equal((await get('/settings')).tiers.indoor_photo.dpi_threshold,150);
  await responsive();
  await capture(6);
  await click('nav a[href="#/privacy"]');
  await wait('#offline');
  assert.equal(await el('#offline').innerText(),'策略声明');
  assert.match(await el('#storage').innerText(),/仅回环 127\.0\.0\.1 · 0 外链资源 · CSP 强制拦截出站/);
  assert.doesNotMatch(await el('#storage').innerText(),/启动后已阻断|0 外联/);
  const count=Number(await el('#files').textContent());
  assert(count>0);
  await responsive();
  await capture(7);
  await click('#clear');
  await wait('#confirm');
  await click('#cancel');
  assert.equal((await get('/privacy/status')).total_files,count);
  await click('#clear');
  await action('#purge');
  await wait('#receipt');
  assert.match(await el('#receipt').innerText(),/verified_zero:\s*true/);
  assert.equal(await el('#files').innerText(),'0');
  const p=await get('/privacy/status');
  assert.equal(p.total_files,0);
  assert.equal(p.total_bytes,0);
  assert.equal(p.outbound_requests,0);
  assert.equal(p.network_policy_mode,'loopback_csp_enforced');
  assert.equal(p.network_metrics_available,false);
  assert.equal(p.offline_only,true);
  assert.equal(p.bind,'127.0.0.1:8729');
  assert(p.data_dirs.every(d=>d.files===0 && d.bytes===0));
  for(const path of ['/jobs',prefix,prefix+'/items/HN-M01/pdf',prefix+'/bundle.zip','/jobs/'+strict.job_id,'/datasets/'+job.dataset_id])
    assert.equal((await api(path)).status,404,'旧链接仍有效 '+path);
  await capture(8);
  assert.deepEqual(faults,[]);
  assert.equal(new Set(pictures).size,8);
  console.log('PASS · 8 PNG · 4 视口 · 10 PDF · 0 外域请求 · 清空前',count,'份 · 清空后 0 份');
} finally {
  await browser.close();
  if (restore) {
    const {tiers,strict_mode,default_bleed_mode,naming_template}=restore;
    await get('/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({tiers,strict_mode,default_bleed_mode,naming_template})});
  }
}
