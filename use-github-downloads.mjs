// Replace only successfully mirrored downloads, and list anything unresolved.
import { readFile, writeFile } from 'node:fs/promises';
const games = JSON.parse(await readFile('games.json','utf8'));
const manifest = JSON.parse(await readFile('.release-cache/manifest.json','utf8'));
const outstanding=[];
for (const game of games) {
  const seen=new Set();
  const downloads=[];
  for (const item of game.downloads || []) {
    let href=item.href;
    if (/^https?:\/\/(?:www\.)?mediafire\.com\//i.test(href)) {
      const found=manifest[href];
      if (!found?.href) { outstanding.push({game:game.id,label:item.label,source:href,error:found?.error || 'not uploaded'}); continue; }
      href=found.href;
    }
    if (!/^https:\/\/(?:github\.com\/aucifer16-netizen\/kai16-retro-archive\/releases\/download\/|raw\.githubusercontent\.com\/aucifer16-netizen\/kai16-retro-archive\/)/i.test(href)) {
      outstanding.push({game:game.id,label:item.label,source:href,error:'not mirrored to GitHub'});
      continue;
    }
    if (seen.has(href)) continue;
    seen.add(href);
    const cleanLabel = /pdf/i.test(href) ? 'ดาวน์โหลดคู่มือ PDF' : /disc2/i.test(href) ? 'ดาวน์โหลดแพตช์แผ่น 2' : /ก่อนหน้า/.test(item.label) ? 'ดาวน์โหลดแพตช์จากโพสต์ก่อนหน้า' : item.label.replace(/\s*(จาก MediaFire|จาก GitHub|จากโพสต์เพิ่มเติม|จากโพสต์|จาก Mediafire)/gi,'');
    downloads.push({label:cleanLabel,href});
  }
  game.downloads=downloads;
  const missing = outstanding.filter(x=>x.game===game.id);
  if (missing.some(x=>/flagged this file as malicious/.test(x.error))) game.downloadNote='ยังไม่มีไฟล์ดาวน์โหลดรายการนี้บน GitHub เนื่องจากแหล่งต้นทางแจ้งเตือนว่าไฟล์อาจเป็นอันตราย';
  else if (missing.length) game.downloadNote='ยังนำไฟล์บางรายการขึ้น GitHub ไม่สำเร็จ';
  else if (!downloads.length) game.downloadNote='ยังไม่มีไฟล์ดาวน์โหลดบน GitHub สำหรับรายการนี้';
  else delete game.downloadNote;
  delete game.download;
}
await writeFile('games.json',JSON.stringify(games,null,2)+'\n');
await writeFile('.release-cache/outstanding.json',JSON.stringify(outstanding,null,2)+'\n');
console.log(`GitHub download links: ${games.reduce((n,g)=>n+(g.downloads||[]).length,0)}; unresolved: ${outstanding.length}`);
for(const x of outstanding)console.log(`${x.game}: ${x.error}`);
