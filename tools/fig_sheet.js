// 作った図を一覧の画像にして、重なり・はみ出しを目で確かめる（2026-12-31）
// 使い方: node tools/fig_sheet.js <図のフォルダ> <出力.png>
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
(async()=>{const [d,o]=process.argv.slice(2),n=fs.readdirSync(d).filter(x=>x.endsWith('.svg')).sort();
const b=await chromium.launch(),p=await b.newPage({viewport:{width:1560,height:600}});
const C=[0,0,0,0,0].map(()=>({h:0,s:''}));
for(const f of n){const t=fs.readFileSync(path.join(d,f),'utf8'),m=t.match(/viewBox="0 0 (\d+) (\d+)/),c=C.reduce((a,x)=>x.h<a.h?x:a);c.h+=m?m[2]/m[1]*300+26:300;
c.s+=`<div style="background:#ffd;font:14px sans-serif;margin-bottom:6px">${f}<img style="width:100%;display:block" src="data:image/svg+xml;base64,${Buffer.from(t).toString('base64')}"></div>`}
await p.setContent('<body style="margin:0;background:#999;display:flex;gap:8px;align-items:flex-start">'+C.map(c=>`<div style="flex:1;min-width:0">${c.s}</div>`).join('')+'</body>');
await p.waitForTimeout(500);await p.screenshot({path:o,fullPage:true});await b.close();console.log(n.length+'枚 → '+o)})()
