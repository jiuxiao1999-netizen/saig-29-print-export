import { chromium } from 'playwright-core';
import { readFile, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';

const dir = new URL('../deliverables/', import.meta.url);
const title = '设计稿一键出印刷文件';
const brand = '江岸区蜂鸟创意　/　印前工坊';
const address = '127.0.0.1:8729';
const run = './scripts/setup_offline.sh && ./scripts/run.sh';
const intro = '离线启动需 macOS 系统中文黑体和已备好 FastAPI、uvicorn、Pillow、xlsxwriter 的 Python 3.12 环境。';
const setup = '将下方示例路径换成本机虚拟环境目录，在项目根目录运行。公开包不含依赖，启动时无需联网。';
const config = 'export PRINTPREP_SHARED_VENV="$HOME/printprep-python"';
const results = 'pytest -q 实测 158 项通过 · 镜像样例 10/10 通过 · 8 张高清截图（3200 × 2000）';
const index = '01 导入　02 配稿　03 严格拦截　04 PDF 检视　05 警示放行　06 规则　07 隐私　08 清零';
const tooling = '重拍截图与生成说明需 Node ≥ 20、playwright-core 1.66.1 和 Chrome。';
const steps = [
  ['导入尺寸表', '拖入 XLSX、CSV 或 JSON，或载入「峰会标准10项」。支持 #26 物料清单与 #27 活动报价单，米自动换算为毫米。'],
  ['匹配设计稿', '按编号上传 PNG、JPG、WEBP，或点「全部匹配示例稿」。切换出血方式时，预检会重新计算有效 DPI。'],
  ['一键出片', '选镜像延伸、满出血裁切或纯色底边，再点「一键批量出印刷 PDF」。严格门禁拦截 WARN 和 FAIL 项。'],
  ['核验与交付', '检视成品，打开叠线并悬停放大 3.5×。独立回读通过后，下载单份 PDF 或含 PDF、质检双表和清单的 ZIP。']
];
const table = [['精印类','300','3 mm'],['室内写真','150','3 mm'],['大幅喷绘','72','5 mm']];
const checks = [
  ['缩尺核对','主背景板 6000 × 3000 mm 按 1:10 输出，成品框为 600 × 300 mm。印厂按 10 倍还原。'],
  ['低分拦截','镜像模式注入低分签到墙后，严格门禁出 9 份、拦 1 份。关闭门禁后出 10 份，风险稿仍标 FAIL。']
];
const note = '按含出血实物尺寸和嵌入像素取两轴较低 DPI。低于阈值的 75% 为 FAIL，其余未达标为 WARN。长宽比偏差超过 2% 也会预警。';
const privacy = '文件仅在本机处理。保存交付包后，到隐私中心二次确认清空，核对 0 文件、0 字节及 verified_zero: true。';
const id = 'SAIG #29　·　T05';
const proof = '交付前与印厂确认缩尺、色彩与后道工艺。工具不自动转 CMYK。';
const md = [`# ${title}`,`${brand}　·　${id}`,intro,setup,'```sh\n'+config+'\n'+run+'\n```','本机地址　`'+address+'`',
  ...steps.map(([h,t],i)=>`## 0${i+1}　${h}\n\n${t}`),'## 默认材质规则',
  '| 材质档位 | DPI | 出血 |\n|---|---:|---:|\n'+table.map(row=>'| '+row.join(' | ')+' |').join('\n'),note,
  ...checks.map(([h,t])=>`## ${h}\n\n${t}`),'## 隐私与清零',privacy,'## 验收与截图索引',
  results,'`deliverables/screenshots/`　'+index,tooling,proof].join('\n\n');
const bird = (await readFile(new URL('../frontend/index.html',import.meta.url),'utf8')).match(/<svg[^>]+viewBox="0 0 100 90"[^>]*>[\s\S]*?<\/svg>/)[0];
const html=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>${brand} · ${title}</title>
<style>
@page{size:A4;margin:0}
*{box-sizing:border-box}
body{margin:0;width:210mm;color:#143e38;font:10pt/1.55 "Hiragino Sans GB","STHeiti",sans-serif;-webkit-print-color-adjust:exact}
main{height:296mm;display:flex;flex-direction:column;justify-content:space-between;padding:0 15mm 11mm}
header{position:relative;background:#0b4f4a;color:#fffcf2;padding:8mm 15mm 7mm;overflow:hidden;margin:0 -15mm}
header svg{position:absolute;right:16mm;top:5.4mm;width:36mm;height:33mm}
header:after{position:absolute;content:"";width:58mm;height:58mm;border:1px solid #77b19f;border-radius:50%;right:6mm;top:-3mm;box-shadow:0 0 0 3mm #0b4f4a,0 0 0 3.2mm #77b19f}
h1{font:900 27pt/1.3 "Songti SC","STSong",serif;letter-spacing:.04em;margin:3mm 0 0}
h2{font-size:13pt;line-height:1.4;margin:0 0 1.7mm}
p{margin:0;color:#32524b;text-wrap:pretty}
.start,.end{padding:3.5mm 4mm;border-left:1mm solid #ff6b4a;background:#f7f3ea;font-size:9.4pt}
code,em,td,footer span{font:9.6pt Menlo,monospace}
code{display:flex;justify-content:space-between;margin-top:2mm;color:#0b4f4a;font-weight:bold}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:4mm 9mm}
article{border-top:.35mm solid #8caea0;padding-top:3.4mm}
em{background:#0b4f4a;display:inline-block;color:white;margin-right:3mm;padding:1.1mm 2mm;vertical-align:1px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:9mm}
table{width:100%;border-collapse:collapse;margin-bottom:3mm}
th,td{border-bottom:1px solid #c4d3c9;text-align:right;padding:1.3mm 2mm}
th{background:#e8f1eb}
td:first-child,th:first-child{text-align:left;font-family:"Hiragino Sans GB",sans-serif}
section p{font-size:9.5pt}
aside{background:#edf4ef;padding:5mm;display:flex;flex-direction:column;justify-content:space-around;gap:4mm}
aside h2{font-size:12pt}
.end{border-color:#0b4f4a}
.evidence{font-size:9.4pt;line-height:1.65}
.evidence b{font-size:10pt}
.evidence span{font:8.8pt Menlo,monospace}
footer{display:flex;align-items:center;justify-content:space-between;font-size:8.7pt}
footer span{border-top:1.8mm solid #ff6b4a;padding-top:1mm}
</style><main>
<header>${bird}${brand}　　${id}<h1>${title}</h1></header>
<div class="start">${intro}<br>${setup}<code>${config}</code><code>${run.replace('&&','&amp;&amp;')}<span>${address}</span></code></div>
<div class="grid">${steps.map(([h,t],i)=>`<article><h2><em>0${i+1}</em>${h}</h2><p>${t}</p></article>`).join('')}</div>
<div class="pair"><section><h2>默认材质规则</h2><table><tr><th>材质档位</th><th>DPI</th><th>出血</th></tr>${table.map(r=>'<tr>'+r.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')}</table><p>${note}</p></section>
<aside>${checks.map(([h,t])=>`<section><h2>${h}</h2><p>${t}</p></section>`).join('')}</aside></div>
<div class="end"><h2>隐私与清零</h2><p>${privacy}</p></div>
<div class="evidence"><b>${results}</b><p>${index}</p><p><span>deliverables/screenshots/</span>　${tooling}</p></div>
<footer>${proof}<span>01 / 01</span></footer></main></html>`;

const browser=await chromium.launch({headless:true,executablePath:process['env'].CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args:['--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND']});
try {
  const page=await browser.newPage({offline:true});
  await page.setContent(html);
  await page.evaluate(()=>document.fonts.ready);
  assert(await page.evaluate(()=> {
    const blocks=[...document.querySelector('main').children].map(e=>e.getBoundingClientRect());
    return blocks.every((r,i)=>!i || r.top >= blocks[i-1].bottom+5)
      && document.querySelector('main').scrollHeight <= document.querySelector('main').clientHeight;
  }),'内容过密或超出纸面');
  const pdf=await page.pdf({format:'A4',printBackground:true,preferCSSPageSize:true});
  const raw=pdf.toString('latin1');
  assert.equal(raw.match(/\/Type\s*\/Page\b/g)?.length,1,'必须恰好一页');
  const box=raw.match(/\/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)/);
  assert(box && Math.abs(+box[1]-595)<1 && Math.abs(+box[2]-842)<1,'页面不是 A4');
  assert(!/\/(?:Users|private|home)\/|file:\x2f\x2f/i.test(raw),'发现本机路径');
  await writeFile(new URL('SAIG_29_一页交付说明.pdf',dir),pdf);
  await writeFile(new URL('ONE_PAGE_GUIDE.md',dir),md+'\n');
  console.log('A4 PASS · 1 page ·',box[1],'×',box[2],'pt ·',pdf.length,'bytes');
} finally { await browser.close(); }
