// 会社の公式サイトに今出ているロゴを、そのままスクリーンショットで撮る（ダウンロードはしない）。
// 使い方:
//   node tools/logo_shot.js <公式ページURL>                 … ロゴらしい要素の候補を一覧する
//   node tools/logo_shot.js <公式ページURL> <候補番号|CSSセレクタ> <保存先.png>   … その要素だけを撮る
// ・ページに表示されているままを撮る（色を変えない・形を崩さない・ロゴの一部だけを切り抜かない）
// ・ボット確認（Just a moment / Cloudflare / captcha など）が出たら撮らずに終わる。そのサイトは文字だけにする
const { chromium } = require('playwright');
(async () => {
  const [url, pick, out] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 3, locale: 'ja-JP' });
  await p.goto(url, { waitUntil: 'networkidle', timeout: 45000 }).catch(() => {});
  await p.waitForTimeout(1500);
  // 判定は見えている文字とタイトルで行う（reCAPTCHA の部品を読み込むだけのページを誤判定しないため）
  const seen = (await p.title()) + ' ' + (await p.evaluate(() => document.body ? document.body.innerText.slice(0, 3000) : ''));
  if (/just a moment|attention required|verify you are human|security verification|are you a robot|ロボットではありません/i.test(seen)) { console.log('BOT_CHECK: 撮らずに終了'); await b.close(); return; }
  const cands = await p.evaluate(() => {
    const out = [];
    const els = [...document.querySelectorAll('img, svg, picture, a, div, span')];
    for (const e of els) {
      const s = ((e.getAttribute('class') || '') + ' ' + (e.getAttribute('id') || '') + ' ' + (e.getAttribute('alt') || '') + ' ' + (e.getAttribute('aria-label') || '') + ' ' + (e.getAttribute('src') || '')).toLowerCase();
      if (!/logo|ロゴ/.test(s)) continue;
      const r = e.getBoundingClientRect();
      if (r.width < 30 || r.height < 12 || r.width > 700 || r.height > 300 || r.top > 1500) continue;
      out.push({ tag: e.tagName.toLowerCase(), cls: s.trim().slice(0, 80), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) });
      e.setAttribute('data-logo-cand', String(out.length - 1));
    }
    return out;
  });
  if (!pick) { cands.forEach((c, i) => console.log(i, JSON.stringify(c))); await b.close(); return; }
  const loc = /^\d+$/.test(pick) ? p.locator(`[data-logo-cand="${pick}"]`) : p.locator(pick).first();
  await loc.scrollIntoViewIfNeeded();
  await loc.screenshot({ path: out });
  console.log('saved', out, 'from', p.url());
  await b.close();
})();
