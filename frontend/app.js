'use strict';
const themeToggle = document.getElementById('theme-toggle');
const themeKey = 'saig29_theme';
function applyTheme(theme) {
  const dark = theme === 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  themeToggle.textContent = dark ? '浅色' : '深色';
  themeToggle.title = '切换到' + themeToggle.textContent + '主题';
}
let savedTheme;
try { savedTheme = localStorage.getItem(themeKey); } catch { /* Storage disabled */ }
applyTheme(savedTheme);
themeToggle.addEventListener('click', () => {
  applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  try { localStorage.setItem(themeKey, document.documentElement.dataset.theme); } catch { /* Session only */ }
});

const $ = id => document.getElementById(id);
const all = sel => Array.from(document.querySelectorAll(sel));
const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' })[c]);
const fmt = n => Number.isFinite(+n) && n != null ? +Number(n).toFixed(2) : '—';
const enc = encodeURIComponent;
const icons = {
  upload:'M12 16V3m-6 6 6-6 6 6M3 15v6h18v-6',
  table:'M3 3h18v18H3zM3 9h18M3 15h18M10 9v12',
  check:'M20 6 9 17l-5-5', arrow:'M4 12h16m-7-7 7 7-7 7',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3',
  flask:'M8 3h8m-6 0v7L4 19q-1 2 1 2h14q2 0 1-2l-6-9V3M8 14h8',
  layers:'m2 7 10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5',
  bolt:'M14 2 4 14h7l-1 8 10-12h-7Z',
  lens:'M16 16l6 6M10 2a8 8 0 1 0 .01 16A8 8 0 1 0 10 2M6 10h8m-4-4v8',
  trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  download:'M12 3v13m-6-6 6 6 6-6M3 16v5h18v-5'
};
const icon = name => `<svg aria-hidden="true" class="ico" viewBox="0 0 24 24"><path d="${icons[name]}"/></svg>`;
all('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon));
const tiers = {
  fine_print:['精印类',300,3,72,600,'桌卡、证件、铜版纸'],
  indoor_photo:['室内写真',150,3,50,300,'展架、背胶、吊旗'],
  large_format:['大幅喷绘',72,5,30,150,'背景板、喷绘布、桁架']
};
const template = '{material_code}_{safe_name}_{w}x{h}mm_bleed{b}mm_{material}.pdf';
const defaults = {
  strict_mode:true, default_bleed_mode:'mirror', naming_template:template,
  tiers:Object.fromEntries(Object.entries(tiers).map(([k,[label,dpi_threshold,bleed_mm]]) =>
    [k,{label,dpi_threshold,bleed_mm}]))
};
const modes = {
  mirror:['镜像延伸','翻转边缘，补足出血'],
  cover:['满出血裁切','等比铺满，居中裁切'],
  contain:['纯色底边','保留全图，边缘取色']
};
function modeCards(name, value) {
  return Object.entries(modes).map(([key,[title,desc]],n) =>
    `<label><input type="radio" name="${name}" value="${key}" ${key===value?'checked':''}>
      <svg viewBox="0 0 80 60" aria-hidden="true">
        <path fill="#c3ddd2" d="M1 1h78v58H1z"/>
        ${['M1 14 9 22 25 38 55 9H70L79 18V42L70 51 62 59H45L37 51H9L1 43Z',
          'M1 24 24 43 59 1H79V59H1Z','M10 20 29 37 55 12H70V48H10Z'][n]
           .replace(/^(.+)$/, '<path fill="#17685e" d="$1"/>')}
        <circle cx="${n===1?22:27}" cy="${n===1?15:22}" r="${n===1?11:7}" fill="#ff7959"/>
        <path d="M9 9h62v42H9Z" stroke="#fff" fill="none" stroke-width="1.5" stroke-dasharray="4 2"/>
      </svg><span><b>${title}</b><small>${desc}</small></span></label>`).join('');
}
let cfg = defaults, ds, job, designs = [], previewQC = new Map(), busy = false, timer;
function toast(msg, type = '') {
  clearTimeout(timer);
  $('toast').textContent = msg;
  $('toast').className = type;
  $('toast').hidden = !msg;
  if (type !== 'busy') timer = setTimeout(() => $('toast').hidden = true, type==='error' ? 8500 : 2700);
}
function failure(e) { toast(e.message || '操作未完成，请重试', 'error'); }
async function request(path, options={}) {
  const res = await fetch('/api'+path, {cache:'no-store',redirect:'error', ...options});
  if (res.ok) return res;
  const body = await res.json().catch(()=>({}));
  throw new Error([body.error?.code || res.status, body.error?.message || '请求失败，请检查服务和输入文件'].join(' · '));
}
async function api(path, data, method='POST') {
  const options = data === undefined ? {} : data instanceof FormData ?
    {method, body:data} : {method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)};
  return (await request(path,options)).json();
}
function form(obj) {
  const data = new FormData();
  for (const [k,v] of Object.entries(obj)) data.append(k,v);
  return data;
}
async function run(label, action) {
  if (busy) return;
  busy = true;
  document.querySelector('main').inert = true;
  toast(label,'busy');
  try {
    const msg = await action();
    toast(msg || '');
  } catch(e) { failure(e); }
  finally { busy = false; document.querySelector('main').inert = false; }
}
async function health() {
  let ok = false;
  try {
    const h = await api('/health');
    ok = h.font_ok !== false && h.var_writable !== false && h.ok !== false;
    $('health').textContent = ok ? '服务正常' : '服务异常';
  } catch { $('health').textContent = '服务离线'; }
  $('health').className = ok ? 'ok' : 'bad';
}
function gate() {
  const strict = $('strict').checked;
  $('gate').textContent = strict ? '严格门禁' : '带警示放行';
  $('gateHelp').textContent = strict ? '拦截 WARN 和 FAIL 项，合格物料照常出片。' :
    '低分稿也会出片，铭牌和质检表保留风险标记。';
  $('controls').classList.toggle('relaxed',!strict);
}
function useSettings(s) {
  cfg = s;
  $('strict').checked = cfg.strict_mode;
  $('modes').innerHTML = modeCards('bleed', cfg.default_bleed_mode);
  gate();
}
$('strict').onchange = gate;
const list = (response,field) => Array.isArray(response) ? response :
  response[field] || response.items || response.samples || [];
const idOf = item => item.sample_key || item.sample_table_key || item.table_key || item.key;
const dsPath = () => '/datasets/'+enc(ds.dataset_id);
const jobPath = () => '/jobs/'+enc(job.job_id);
const itemPath = it => jobPath()+'/items/'+enc(it.material_code);
const ready = it => it.design && ['builtin','uploaded'].includes(it.design.status);
const dimensions = it => it.width_mm+' × '+it.height_mm;
const activeMode = () => document.querySelector('[name="bleed"]:checked').value;
const scale = it => [1,10,20,50,100].find(d=>Math.max(it.width_mm,it.height_mm)/d<=5080);
const badge = status => `<b class="flag ${['PASS','WARN','FAIL'].includes(status)?status:''}">${esc(status)}</b>`;
const px = pair => pair?.length===2 ? pair.map(fmt).join('×') : '—';
function qcLabel(qc) {
  if (!qc || !['PASS','WARN','FAIL'].includes(qc.status)) return '<small>等待预检</small>';
  return `${badge(qc.status)} <span class="num">${fmt(qc.min_dpi)} / ${fmt(qc.threshold_dpi)}</span>
    <small class="num">${px(qc.actual_px)} / ${px(qc.required_px)} px</small>
    ${qc.aspect_deviation_pct>2?'<small class="risk">长宽比偏差 '+fmt(qc.aspect_deviation_pct)+'%</small>':''}`;
}
function step(index) {
  all('.steps li').forEach((el,i)=>el.classList.toggle('current',i===index));
}
function renderRows() {
  const items = ds?.items || [];
  const n = items.filter(ready).length;
  step(!items.length?0:n===items.length?2:1);
  $('low').disabled = !items.some(x=>x.material_code==='HN-M02');
  $('match').disabled = !items.length;
  $('export').disabled = !n;
  $('ready').textContent = n+' / '+items.length+' 已配稿';
  $('count').textContent = items.length+' 项';
  $('empty').hidden = !!items.length;
  $('materialTable').hidden = !items.length;
  $('source').textContent = ds ? [ds.source_filename,({generic:'通用尺寸表',builtin:'内置尺寸表','26_material_list':'#26 物料清单','27_quote_rows':'#27 活动报价单'})[ds.compat_profile] || ds.compat_profile,n+' / '+items.length+' 已匹配'].join(' · ') :
    '导入后按物料编号配稿';
  $('warnings').textContent = (ds?.warnings || []).join(' · ');
  $('warnings').hidden = !$('warnings').textContent;
  const options = designs.map(d=>`<option value="${esc(idOf(d))}">${esc(d.filename || d.name || idOf(d))}</option>`).join('');
  syncStudio(items);
  $('rows').innerHTML = items.map((it,i) => {
    const qc = previewQC.get(it.material_code);
    const tier = cfg.tiers[it.tier];
    const design = it.design || {};
    return `<tr data-code="${esc(it.material_code)}" class="${it===focusItem?"chosen":""} ${qc?.status==='FAIL'?'issue':''}">
      <td><b>${esc(it.name)}</b><small class="num">${esc(it.material_code)}</small>
      ${it.warnings?.length?'<small class="risk">'+esc(it.warnings.join(' · '))+'</small>':''}</td>
      <td class="num">${dimensions(it)}</td>
      <td>${esc(it.material || '—')}<small>${esc(it.finish || '—')}</small></td>
      <td>${esc(tier?.label || it.tier)}<small>${fmt(tier?.dpi_threshold)} DPI</small></td>
      <td class="num">${esc(it.bleed_default ? tier?.bleed_mm : it.bleed_mm ?? tier?.bleed_mm)}</td>
      <td class="num">${scale(it)?'1:'+scale(it):'超限'}</td>
      <td>${ready(it)?`<img class="thumb" loading="lazy" decoding="async" src="${esc(artURL(it,180))}" alt="加载中…">`:''}<div class="fileLine"><button data-upload="${i}" aria-label="上传 ${esc(it.name)} 设计稿">${icon('upload')} ${ready(it)?'替换':'上传'}</button>
        <select data-builtin="${i}" aria-label="${esc(it.name)} 选择示例稿"><option value="">选示例</option>${options}</select></div>
        <small class="fileName" title="${esc(design.filename)}">${ready(it)?esc(design.filename || design.sample_key || '已配稿'):'尚未配稿'}</small></td>
      <td>${qcLabel(qc)}</td></tr>`;
  }).join('');
}
function resetJob() {
  if(!liveCanvas.isConnected) $('art').replaceWith(liveCanvas);
  job = null;
  $('results').hidden = $('proof').hidden = true;
  $('results').replaceChildren();
  clearImage();
  $('details').replaceChildren();
  $('picked').replaceChildren();
}
async function preflight() {
  previewQC.clear();
  renderRows();
  if (!ds?.items.some(ready)) return;
  const data = await api('/qc/preview',{dataset_id:ds.dataset_id, bleed_mode:activeMode(), use_builtin_samples:false});
  for (const entry of list(data,'results')) previewQC.set(entry.material_code,entry.qc || entry);
  renderRows();
}
$('modes').onchange = () => run('按出血方式重新预检…',preflight);
async function importTable(file,key) {
  if (key) {
    const tables = list(await api('/samples/tables'),'tables');
    const table = tables.find(t=>idOf(t)===key);
    if (!table) throw new Error('示例表尚未就绪，请检查本地样例。');
    const src = table.download_url || table.file_url || table.url;
    if (src?.startsWith('/api/samples/tables/')) {
      file = new File([await (await request(src.slice(4))).blob()],table.filename || key+'.xlsx');
    }
  }
  if (file && (!/\.(xlsx|csv|json)$/i.test(file.name) || file.size>10*1024**2))
    throw new Error('请选择 10 MB 以内的 XLSX、CSV 或 JSON 尺寸表。');
  const data = await api('/datasets/import',form(file?{file,format_hint:'auto'}:{sample_table_key:key}));
  focusItem=null;
  ds = data.dataset || data;
  resetJob();
  previewQC.clear();
  renderRows();
  if (!designs.length) {
    designs = list(await api('/samples/designs'),'designs');
    renderRows();
  }
  return '已导入 '+ds.items.length+' 项物料';
}
$('drop').onclick = ()=>$('tableFile').click();
for (const type of ['dragover','dragleave','drop']) $('drop').addEventListener(type,e=>{
  e.preventDefault();
  $('drop').classList.toggle('over',type==='dragover');
  if(type==='drop') loadTable(e.dataTransfer.files[0]);
});
function loadTable(file) { if(file) run('解析尺寸表…',()=>importTable(file)); }
$('tableFile').onchange = e=>{ loadTable(e.target.files[0]); e.target.value=''; };
$('summit').onclick = ()=>run('载入峰会标准表…',()=>importTable(null,'table_summit10'));
$('outdoor').onclick = ()=>run('载入巴公房子户外表…',()=>importTable(null,'table_bagong_outdoor'));
async function assign(pairs) {
  if (!pairs.length) throw new Error('没有同编号的示例稿，请逐行上传或选择示例。');
  focusItem=ds.items.find(i=>i.material_code===pairs[0][0]);
  resetJob();
  try {
    for (const [i,[material_code,source]] of pairs.entries()) {
      toast(`正在匹配 ${i+1} / ${pairs.length} · ${material_code}`,'busy');
      const input = typeof source==='string' ? {source:'builtin',sample_key:source} : {file:source};
      await api(dsPath()+'/designs',form({material_code,...input}));
    }
  } finally {
    ds = await api(dsPath());
    await preflight();
  }
  return '已更新 '+pairs.length+' 项设计稿';
}
$('match').onclick = ()=>run('匹配示例…',()=>assign(ds.items.flatMap(it=>{
  const sample = designs.find(d=>idOf(d)!=='sample_hn_test_low' &&
    (d.material_code===it.material_code || idOf(d)==='sample_'+it.material_code.toLowerCase().replaceAll('-','_')));
  return sample?[[it.material_code,idOf(sample)]]:[];
})));
$('low').onclick = ()=>run('注入低分测试稿…',()=>assign([['HN-M02','sample_hn_test_low']]));
$('rows').onclick = e=>{
  const button = e.target.closest('[data-upload]');
  const row=e.target.closest('tr');
  if(row && !button && !e.target.closest('select')) {
    focusItem=ds.items.find(i=>i.material_code===row.dataset.code);
    all('#rows tr').forEach(r=>r.classList.toggle('chosen',r===row));
    syncStudio(ds.items,true);
    $('live').scrollIntoView({block:'nearest'});
  }
  if (!button) return;
  $('artFile').dataset.code = ds.items[button.dataset.upload].material_code;
  $('artFile').click();
};
$('artFile').onchange = e=>{
  const file = e.target.files[0];
  e.target.value='';
  if (!file) return;
  if (!/\.(png|jpe?g|webp)$/i.test(file.name) || file.size>60*1024**2)
    return failure(new Error('请选择 60 MB 以内的 PNG、JPG 或 WEBP 设计稿。'));
  run('上传设计稿…',()=>assign([[e.target.dataset.code,file]]));
};
$('rows').onchange = e=>{
  const {dataset,value} = e.target;
  if (!value) return;
  e.target.value='';
  run('选择示例稿…',()=>assign([[ds.items[dataset.builtin].material_code,value]]));
};

const exported = it => ['exported','exported_with_warning'].includes(it.status);
function metrics(values) {
  return '<div class="metrics">'+values.map(([label,num,type=''])=>
    `<div class="${type}"><small>${esc(label)}</small><b>${esc(num)}</b></div>`).join('')+'</div>';
}
function renderResults() {
  const s = job.summary;
  const done = job.items.filter(exported);
  const passed = done.filter(it=>it.verify?.passed).length;
  $('results').innerHTML = `
    <div class="row"><div><h2>出片结果 <span class="tag">${job.strict_mode?'严格门禁':'带警示放行'}</span></h2>
      <small class="num">${esc(job.job_id)} · ${esc(modes[job.bleed_mode]?.[0])}</small></div>
      <div class="actions">
        <button id="verify" ${done.length?'':'disabled'}>${icon('lens')} 独立 PDF 回读核验</button>
        <a class="btn" href="/api${jobPath()}/report.xlsx" download>质检 XLSX</a>
        <a class="btn" href="/api${jobPath()}/report.csv" download>CSV</a>
        <a class="btn primary" id="bundle" href="/api${jobPath()}/bundle.zip" download>${icon('download')} 打包下载 ZIP</a>
      </div>
    </div>
    ${metrics([['物料总数',s.total],['已导出',s.exported,'good'],['WARN / FAIL',s.warn,'warn'],['已拦截',s.blocked,'risk'],['出片失败',s.failed],['文件校验通过',passed+' / '+done.length,'good']])}
    <div id="verdict" class="notice" hidden role="status"></div>
    <table><thead><tr><th>物料编号 / 名称</th><th>结果</th><th>质检</th><th>文件 / 处理建议</th><th>操作</th></tr></thead><tbody>
    ${job.items.map((it,i)=>{
      const blocked = it.status==='blocked';
      const warning = it.status==='exported_with_warning';
      return `<tr data-code="${esc(it.material_code)}" data-status="${esc(it.status)}" class="${exported(it)&&!warning?'':'issue'}">
        <td><b>${esc(it.name)}</b><small class="num">${esc(it.material_code)}</small></td>
        <td class="${exported(it)?(warning?'warn':'good'):'risk'}">${blocked?'已拦截':warning?'警示放行':exported(it)?'已导出':'失败'}</td>
        <td>${badge(it.qc?.status || '未预检')} ${fmt(it.qc?.min_dpi)} DPI</td>
        <td class="fileCell">${exported(it)?esc(it.filename):esc(it.error_code)+' · '+(blocked?'分辨率或长宽比未达标，请更换设计稿。':esc(it.error_message || it.message || '请检查设计稿和尺寸。'))}</td>
        <td>${exported(it)?`<div class="actions"><button data-inspect="${i}">检视</button>
          <a class="link" href="/api${itemPath(it)}/pdf" download>${icon('download')} 下载 PDF</a></div>`:'—'}</td></tr>`;
    }).join('')}</tbody></table>`;
  step(2);
  $('results').hidden = false;
  $('verify').onclick = ()=>run('回读成品 PDF…',async()=>{
    const check = await api(jobPath()+'/verify');
    const v = $('verdict');
    v.hidden=false;
    v.classList.toggle('checked',check.all_passed===true);
    v.textContent = check.all_passed ? '独立回读通过 · '+check.items.length+' 份 PDF 的页面框、图稿有效 DPI 与评级、文字、元数据及命名已核验。' :
      '回读异常，请暂停交付并检查 '+check.items.filter(it=>!it.passed).map(it=>it.material_code).join('、');
  });
  $('picked').innerHTML = job.items.map((it,i)=>exported(it)?
    `<option value="${i}">${esc(it.material_code)} · ${esc(it.name)}</option>`:'').join('');
}
$('export').onclick = ()=>run('正在生成 PDF 并逐份回读，请保持页面打开…',async()=>{
  const strict_mode = $('strict').checked;
  const bleed_mode = activeMode();
  const data = await api('/jobs',{dataset_id:ds.dataset_id,strict_mode,bleed_mode,
    use_builtin_samples:false,allow_low_dpi:!strict_mode,items:null});
  resetJob();
  job = data;
  renderResults();
  $('results').scrollIntoView();
});
$('results').onclick = e=>{
  const button = e.target.closest('[data-inspect]');
  if (button) inspect(button.dataset.inspect);
};
let previewUrl, generation=0, selected;
function clearImage() {
  generation++;
  $('preview').hidden = $('loupe').hidden = true;
  $('preview').removeAttribute('src');
  $('coords').textContent = '移动指针查看 mm / pt';
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
}
function facts(rows) {
  return '<dl>'+rows.map(([key,val])=>`<div><dt>${esc(key)}</dt><dd>${esc(val)}</dd></div>`).join('')+'</dl>';
}
function inspect(i) {
  // Keep a still proof while the magnifier owns the interactive canvas.
  if(liveCanvas.isConnected && !liveCanvas.hidden){
    const still=new Image();
    still.id='art';
    still.src=liveCanvas.toDataURL('image/jpeg',.94);
    liveCanvas.replaceWith(still);
  }
  $('proof').hidden = false;
  $('picked').value = i;
  selected = job.items[i];
  const it = selected, qc = it.qc;
  const original = ds.items.find(x=>x.material_code===it.material_code);
  $('details').innerHTML = `<h2>${esc(it.name)}</h2><small id="renderer">读取中</small>
    <p class="num">${esc(it.material_code)}　${badge(qc.status)}</p>
    ${facts([['成品',dimensions(original)+' mm'],['输出比例',it.scale.label],['有效 DPI',fmt(qc.min_dpi)+' / '+fmt(qc.threshold_dpi)],
      ['出血',(it.bleed_mm ?? original.bleed_mm ?? cfg.tiers[original.tier]?.bleed_mm)+' mm'],['安全区',fmt(qc.safe_zone_mm)+' mm']])}
    <h3>页面框坐标 <small>pt · 左下 / 右上</small></h3>
    ${facts(['Trim','Bleed','Media','Crop'].map(name=>[name+'Box',it.boxes_pt[name.toLowerCase()].map(fmt).join('  ')]))}
    <h3>规范文件名</h3><p class="filename">${esc(it.filename)}</p>
    <a class="btn primary" href="/api${itemPath(it)}/pdf" download>${icon('download')} 下载 PDF</a>`;
  loadPreview();
  $('proof').scrollIntoView();
}
function clipMarks() {
  const [x0,y0,x1,y1] = selected.boxes_pt.media;
  const [l,b,r,t] = selected.boxes_pt.bleed;
  $('preview').style.clipPath = $('marks').checked?'none':
    `inset(${100*(y1-t)/(y1-y0)}% ${100*(x1-r)/(x1-x0)}% ${100*(b-y0)/(y1-y0)}% ${100*(l-x0)/(x1-x0)}%)`;
}
async function loadPreview() {
  clearImage();
  const seq = generation;
  $('imgState').textContent='正在读取 PDF 页面…';
  const overlay = all('#overlays input:checked').filter(x=>x.id!=='marks').map(x=>x.value).join(',');
  try {
    const response = await request(itemPath(selected)+'/preview.png?dpi=96&overlay='+overlay);
    const renderer=response.headers.get('X-Preview-Renderer');
    const blob = await response.blob();
    if (seq!==generation) return;
    const img = $('preview');
    img.src = previewUrl = URL.createObjectURL(blob);
    await img.decode();
    if (seq!==generation) return;
    $('imgState').textContent='';
    $('renderer').textContent=renderer==='pypdfium2'?'PDFium 渲染':renderer==='local-pdf-streams'?'本机内容流渲染':'PDF 成品预览';
    img.hidden=false;
    clipMarks();
  } catch (e) {
    if (seq===generation) $('imgState').textContent=e.message+' · 预览失败，请重选成品。';
  }
}
$('picked').onchange = e=>inspect(e.target.value);
$('overlays').onchange = e=>e.target===$('marks') ? clipMarks() : loadPreview();
$('preview').onpointerleave = $('preview').onpointercancel = ()=>{ $('loupe').hidden=true; };
$('preview').onpointermove = $('preview').onpointerdown = e=>{
  const img = $('preview'), lens = $('loupe');
  const rect = img.getBoundingClientRect(), stage = $('stage').getBoundingClientRect();
  const x = e.clientX-rect.left, y = e.clientY-rect.top;
  const [x0,y0,x1,y1] = selected.boxes_pt.media;
  const u = x0+x/rect.width*(x1-x0), v = y1-y/rect.height*(y1-y0);
  $('coords').textContent = `X ${fmt(u*25.4/72)}　Y ${fmt(v*25.4/72)} mm　 /　${fmt(u)} , ${fmt(v)} pt`;
  lens.hidden=false;
  const radius=lens.offsetWidth/2;
  lens.style.left=(Math.min(stage.width-radius,Math.max(radius,e.clientX-stage.left))-radius)+'px';
  lens.style.top=(Math.min(stage.height-radius,Math.max(radius,e.clientY-stage.top))-radius)+'px';
  const canvas = lens.querySelector('canvas'), ctx=canvas.getContext('2d');
  const edge = canvas.width, factor = 3.5*edge/lens.clientWidth;
  ctx.fillStyle='#fff';
  ctx.fillRect(0,0,edge,edge);
  ctx.save();
  ctx.translate(edge/2-x*factor,edge/2-y*factor);
  ctx.scale(rect.width*factor,rect.height*factor);
  if (!$('marks').checked) {
    const [l,b,r,t]=selected.boxes_pt.bleed;
    ctx.beginPath();
    ctx.rect((l-x0)/(x1-x0),(y1-t)/(y1-y0),(r-l)/(x1-x0),(t-b)/(y1-y0));
    ctx.clip();
  }
  ctx.drawImage(img,0,0,1,1);
  ctx.restore();
};

const example = {material_code:'HN-M01',safe_name:'主舞台背景板',w:6000,h:3000,b:5,material:'桁架喷绘布550g',scale:'1to10',seq:'01',batch:'S29'};
function filePreview() {
  const input = $('template'), s = input.value;
  const names = Object.keys(example);
  const valid = s.includes('{material_code}') && s.endsWith('.pdf') && !/[\/\\:*?"<>|\x00-\x1f]|\.\./.test(s) &&
    !/[{}]/.test(s.replace(/\{(\w+)\}/g,(m,k)=>names.includes(k)?'':m));
  input.setCustomValidity(valid?'':'请包含 {material_code} 并以 .pdf 结尾，仅使用下方占位符和安全字符。');
  $('sampleName').textContent = valid?s.replace(/\{(\w+)\}/g,(_,k)=>example[k]):input.validationMessage;
  $('sampleName').classList.toggle('risk',!valid);
}
function rules() {
  $('rules').innerHTML=`
    <div class="sheet pad">
      <h2>材质档位</h2>
      <p>按补出血后的实际绘制尺寸计算有效 DPI。表内指定的出血优先。</p>
      <div class="tier"><b>材质 / 用途</b><b>阈值 DPI</b><b>默认出血 mm</b></div>
      ${Object.entries(tiers).map(([key,[label,,,min,max,hint]])=>
        `<div class="tier"><label for="dpi-${key}"><b>${label}</b><small>${hint}</small></label>
          <label><input aria-label="${label} DPI" type="number" id="dpi-${key}" min="${min}" max="${max}" required value="${fmt(cfg.tiers[key].dpi_threshold)}"><small>${min} – ${max}</small></label>
          <label><input aria-label="${label} 出血" type="number" id="bleed-${key}" min="0" max="100" step="any" required value="${esc(cfg.tiers[key].bleed_mm)}"><small>0 – 100 mm</small></label></div>`).join('')}
      <div class="notice checked">低于阈值的 75% 标为 FAIL。其余未达标稿件或长宽比偏差超过 2% 标为 WARN。</div>
    </div>
    <div class="sheet pad">
      <h2>文件命名模板</h2>
      <p>点击插入字段，保留 {material_code} 和 .pdf 后缀。</p>
      <input required id="template" aria-label="命名模板" value="${esc(cfg.naming_template)}">
      <div class="chips">${Object.keys(example).map(key=>`<button type="button" title="示例值 ${esc(example[key])}" data-key="${key}">{${key}}</button>`).join('')}</div>
      <h3>示例文件名</h3><output id="sampleName" class="notice checked"></output>
      <label class="toggle"><input id="defaultStrict" type="checkbox" role="switch" ${cfg.strict_mode?'checked':''}>默认严格门禁</label>
      <small>开启时，WARN 与 FAIL 稿件将暂停出片。</small>
    </div>
    <div class="sheet pad wide">
      <h2>全局补出血方式</h2>
      <div class="modes">${modeCards('defaultMode',cfg.default_bleed_mode)}</div>
      <div class="row commit"><span>${icon('lock')} 仅监听 127.0.0.1 · 设置和作业文件保存在本机</span>
        <div class="actions"><button type="button" id="restore">恢复默认</button><button type="submit" id="save" class="primary">保存规则</button></div>
      </div>
    </div>`;
  filePreview();
  $('template').oninput = filePreview;
  all('[data-key]').forEach(button=>button.onclick=()=>{
    const el = $('template');
    const i=el.selectionStart===el.value.length && el.value.endsWith('.pdf')?el.value.length-4:el.selectionStart;
    el.setRangeText(button.textContent,i,el.selectionStart===el.selectionEnd?i:el.selectionEnd,'end');
    el.focus();
    filePreview();
  });
  $('restore').onclick=()=>save(defaults);
}
function save(patch) {
  run('正在保存规则…',async()=>{
    useSettings(await api('/settings',patch,'PUT'));
    rules();
    await preflight();
    return '规则已保存，下次出片生效';
  });
}
$('rules').onsubmit = e=>{
  e.preventDefault();
  const updated = {};
  for (const key of Object.keys(tiers)) updated[key]={
    dpi_threshold:$('dpi-'+key).valueAsNumber, bleed_mm:$('bleed-'+key).valueAsNumber
  };
  save({tiers:updated,strict_mode:$('defaultStrict').checked,naming_template:$('template').value,
    default_bleed_mode:document.querySelector('[name="defaultMode"]:checked').value});
};
function bytes(n) {
  const k=n>=2**30?3:n>=2**20?2:n>=1024?1:0;
  return fmt(n/1024**k)+' '+['B','KB','MB','GB'][k];
}
async function privacy() {
  $('storage').textContent='正在核对本机目录…';
  const [p,a] = await Promise.all([api('/privacy/status'),api('/audit/stats')]);
  const dirs = {uploads:'上传原稿',exports:'导出作业',datasets:'尺寸表',tmp:'临时文件'};
  const local = p.offline_only && p.network_policy_mode==='loopback_csp_enforced';
  $('storage').innerHTML = `
    <article class="sheet pad">
      <div class="row"><h2>${icon('lock')} 离线运行策略</h2><b id="offline" class="flag ${local?'PASS':'WARN'}">${local?'策略声明':'策略待确认'}</b></div>
      ${local ? '<p>仅回环 127.0.0.1 · 0 外链资源 · CSP 强制拦截出站</p>' : ''}
      ${facts([['监听地址',p.bind],['流量监测','未采集网络请求或拦截次数']])}
      <ul>${p.policy.map(x=>`<li>${icon('check')} ${esc(x)}</li>`).join('')}</ul>
    </article>
    <article class="sheet pad">
      <div class="row"><h2>本地文件实测</h2><span class="tag"><b id="files">${fmt(p.total_files)}</b> 份 · ${bytes(p.total_bytes)}</span></div>
      ${facts(p.data_dirs.map(d=>[dirs[d.path_label] || d.path_label,d.files+' 份　'+bytes(d.bytes)]))}
      <small>共 ${fmt(p.total_bytes)} 字节。请先将需要保留的 PDF 和报表下载到本机。</small>
      <button class="danger" id="clear">${icon('trash')} 一键彻底清空上传与导出文件</button>
    </article>
    <article class="sheet pad wide">
      <div class="row"><h2>本机审计统计</h2><small>仅保留匿名计数 · 清零核验通过 ${fmt(p.purge_count)} 次</small></div>
      ${metrics([['作业批次',a.total_jobs],['累计物料',a.total_items],['导出率',fmt(a.success_rate*100)+'%'],...['PASS','WARN','FAIL'].map(k=>[k,a.dpi_distribution[k],{PASS:'good',WARN:'warn',FAIL:'risk'}[k]])])}
    </article>`;
  $('clear').onclick=()=>{
    $('scope').textContent=`本次将清空所有批次的尺寸表、上传原稿、导出和临时文件（共 ${p.total_files} 份，${bytes(p.total_bytes)}）。原下载链接将失效。`;
    $('confirm').showModal();
  };
  return p;
}
$('cancel').onclick=()=>$('confirm').close();
$('purge').onclick=()=>{
  $('confirm').close();
  run('逐目录清空并复核…',async()=>{
    $('receipt').hidden=true;
    const r=await api('/privacy/purge',{keep_settings:true});
    resetJob();
    ds=null;
    delete $('artFile').dataset.code;
    selected=null;
    previewQC.clear();
    renderRows();
    const p=await privacy();
    if (r.verified_zero!==true || p.total_files!==0 || p.total_bytes!==0)
      throw new Error('清零复核未通过，请刷新统计并检查目录。');
    $('receipt').hidden=false;
    $('receipt').textContent=`已物理清空 ${r.purged_files} 个文件 / ${bytes(r.purged_bytes)}　·　复核 0 残留　 verified_zero: true`;
  });
};
$('refresh').onclick=()=>{ $('receipt').hidden=true; privacy().catch(failure); };
function route() {
  const page = ['workbench','settings','privacy'].find(k=>location.hash==='#/'+k) || 'workbench';
  all('main > section').forEach(el=>el.hidden=el.id!==page);
  all('nav a').forEach(a=>a.setAttribute('aria-current',a.hash==='#/'+page?'page':'false'));
  document.title=$(page).querySelector('h1').textContent+' · 蜂鸟创意';
  if(page==='settings') rules();
  if(page==='privacy') $('refresh').click();
  window.scrollTo(0,0);
}
async function start() {
  health();
  setInterval(health,30000);
  useSettings(defaults);
  renderRows();
  try { useSettings(await api('/settings')); } catch(e) { failure(e); }
  if (!location.hash) history.replaceState(null,'','#/workbench');
  window.addEventListener('hashchange',route);
  route();
}

let focusItem, artImage, lastURL, lastItem;
const artURL=(it,size)=>'/api'+dsPath()+'/designs/'+enc(it.material_code)+'/file?max='+size+'&v='+enc(it.design.sha256);
const liveCanvas=$('art');
const fields={width_mm:'成品宽 mm',height_mm:'成品高 mm',material:'打印材质',finish:'后道工艺',bleed_mm:'出血 mm'};
function syncStudio(items,manual=false){
  const it=focusItem=items.find(x=>x.material_code===focusItem?.material_code && (manual||ready(x))) || items.find(ready);
  const show=it && ready(it);
  $('hint').hidden=!!show;
  $('studio').hidden=!show;
  if(!show){
    artImage=lastURL=lastItem=null;
    $('fields').replaceChildren();
    $('summary').replaceChildren();
    liveCanvas.width=1800;
    return;
  }
  const b=it.bleed_default?cfg.tiers[it.tier].bleed_mm:it.bleed_mm;
  const qc=previewQC.get(it.material_code);
  const ratio=scale(it)?'1:'+scale(it):'超限';
  const tags=[ratio,it.material,it.finish||'无后道', '+'+b+' mm',modes[activeMode()][0]];
  $('summary').innerHTML=`<b>${esc(it.material_code+' · '+it.name)}</b><br>
    <strong>${dimensions(it)} mm</strong><br>${tags.map(v=>`<span>${esc(v)}</span>`).join('')}<br>
    有效 DPI　${fmt(qc?.min_dpi)}　${badge(qc?.status||'预检中')}`;
  if(lastItem!==it){
    $('fields').innerHTML=Object.entries(fields).map(([k,label])=>
      `<label>${label}<input name="${k}" ${k.endsWith('_mm')?'type="number" min="0" step="any"':''}
        ${k==='finish'?'':'required'} value="${esc(k==='bleed_mm'?b:it[k])}"></label>`).join('');
    lastItem=it;
  }
  const url=artURL(it,1200);
  if(lastURL!==url){
    lastURL=url;
    $('loading').textContent='正在生成预览…';
    liveCanvas.hidden=true;
    const img=artImage=new Image();
    img.onload=()=>{if(artImage===img) drawArt();};
    img.onerror=()=>{if(artImage===img){$('loading').textContent='图稿加载失败，请重新选择';lastURL=null;}};
    img.src=url;
  }else drawArt();
}
$('spec').onsubmit=e=>{
  e.preventDefault();
  const patch=Object.fromEntries(new FormData(e.target));
  for(const key of ['width_mm','height_mm','bleed_mm']) patch[key]=Number(patch[key]);
  run('更新印前规格…',async()=>{
    ds=await api(dsPath()+'/items/'+enc(focusItem.material_code),patch,'PATCH');
    resetJob();
    await preflight();
    return '规格已保存，预检已更新';
  });
};
$('guides').onchange=drawArt;
function edgeFill(img){
  if(img.edge) return img.edge;
  const tmp=document.createElement('canvas');
  tmp.width=tmp.height=65;
  const c=tmp.getContext('2d');
  c.drawImage(img,0,0,65,65);
  const pixels=c.getImageData(0,0,65,65).data, indices=[];
  for(let i=0;i<65;i++) indices.push(i,4160+i,65*i,65*i+64);
  return img.edge='rgb('+[0,1,2].map(k=>indices.map(i=>pixels[4*i+k]).sort((a,b)=>a-b)[129]).join(',')+')';
}
function drawArt(){
  const img=artImage,it=focusItem;
  if(!img?.naturalWidth || !img.complete) return;
  if(!liveCanvas.isConnected) $('art').replaceWith(liveCanvas);
  $('loading').textContent='';
  liveCanvas.hidden=false;
  const c=liveCanvas.getContext('2d'), mode=activeMode();
  const W=it.width_mm,H=it.height_mm,B=it.bleed_default?cfg.tiers[it.tier].bleed_mm:it.bleed_mm;
  const s=Math.min(736/(W+2*B),430/(H+2*B)), w=W*s,h=H*s,b=B*s;
  const x=450-w/2,y=330-h/2,L=x-b,T=y-b,R=x+w+b,D=y+h+b;
  c.setTransform(2,0,0,2,0,0);
  c.fillStyle='#f3f6f3'; c.fillRect(0,0,900,620);
  c.textAlign='center'; c.font='600 15px system-ui';
  const label=(text,a,d,max=854)=>{c.fillStyle='#153d39';c.fillText(text,a,d,max);};
  const method='出血 +'+B+' mm · '+modes[mode][0];
  label([it.material_code,it.name,'成品 '+dimensions(it)+' mm',scale(it)?'1:'+scale(it):'超限',it.material+'/'+(it.finish||'无'),method].join(' · '),450,31);
  c.save();
  c.beginPath();c.rect(L,T,R-L,D-T);c.clip();
  if(mode==='mirror'){
    const tile=document.createElement('canvas');
    tile.width=Math.max(2,Math.round(w*2))*2;tile.height=Math.max(2,Math.round(h*2))*2;
    const t=tile.getContext('2d'),a=tile.width/2,d=tile.height/2;
    const k=Math.min(img.width/a,img.height/d);
    for(const i of [1,-1]) for(const j of [1,-1]){
      t.setTransform(i,0,0,j,i<0?2*a:0,j<0?2*d:0);
      t.drawImage(img,(img.width-a*k)/2,(img.height-d*k)/2,a*k,d*k,0,0,a,d);
    }
    c.translate(x,y);c.scale(w/a,h/d);
    c.fillStyle=c.createPattern(tile,'repeat');
    c.fillRect(-b*a/w,-b*d/h,(R-L)*a/w,(D-T)*d/h);
  }else{
    const k=mode==='cover'?Math.max((R-L)/img.width,(D-T)/img.height):Math.min(w/img.width,h/img.height);
    if(mode==='contain'){c.fillStyle=edgeFill(img);c.fillRect(L,T,R-L,D-T);}
    c.drawImage(img,450-img.width*k/2,330-img.height*k/2,img.width*k,img.height*k);
  }
  c.restore();
  function box(offset,color,dash){
    c.strokeStyle=color;c.lineWidth=1.5;c.setLineDash(dash);
    c.strokeRect(x-offset,y-offset,w+2*offset,h+2*offset);c.setLineDash([]);
  }
  function line(a,d,u,v){
    c.beginPath();c.moveTo(a,d);c.lineTo(u,v);c.stroke();
  }
  if($('trimLine').checked){
    box(0,'#f33145',[]);
    c.strokeStyle='#172d2b';c.lineWidth=.65;
    for(const i of [-1,1]) for(const j of [-1,1]){
      const a=450+i*w/2,d=330+j*h/2;
      line(a+i*(b+3),d,a+i*(b+17),d);
      line(a,d+j*(b+3),a,d+j*(b+17));
    }
  }
  if($('bleedLine').checked) box(b,'#287aff',[7,4]);
  const safe=(previewQC.get(it.material_code)?.safe_zone_mm??Math.max(3,Math.round(.03*Math.min(W,H))))*s;
  if($('safeLine').checked && 2*safe<Math.min(w,h)) box(-safe,'#17d68d',[5,4]);
  if($('dimLine').checked){
    c.lineWidth=1;c.strokeStyle='#65817e';c.font='14px system-ui';
    function ruler(a,d,len,title){
      c.save();c.translate(a,d);
      line(0,0,len,0);
      for(const end of [0,len]) line(end,-5,end,5);
      label(title,len/2,-9);c.restore();
    }
    ruler(x,T-25,w,'成品宽 '+W+' mm');
    ruler(L,D+48,R-L,'含出血 '+fmt(W+2*B)+' mm');
    c.save();c.rotate(Math.PI/2);
    ruler(y,-R-25,h,'成品高 '+H+' mm');c.restore();
    c.save();c.rotate(-Math.PI/2);
    ruler(-D,L-25,D-T,method);c.restore();
  }
}
start();
