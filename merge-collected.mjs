// Import identified game posts from the browser collector, preserving local images.
import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const games = JSON.parse(await readFile('games.json','utf8'));
const posts = JSON.parse(await readFile('facebook-collected.json','utf8'));
let galleries = {};
try { galleries = JSON.parse(await readFile('facebook-galleries.json','utf8')); }
catch (error) { if (error.code !== 'ENOENT') throw error; }
const months=['มกราคม','กุมภาพันธ์','มีนาคม','เมษายน','พฤษภาคม','มิถุนายน','กรกฎาคม','สิงหาคม','กันยายน','ตุลาคม','พฤศจิกายน','ธันวาคม'];
function postDate(post) {
  const m=(post.date || '').match(/ที่\s*(\d+)\s+(\S+)\s+(\d{4})\s+เวลา\s+(\d+):(\d+)/);
  if (!m || !months.includes(m[2])) return 0;
  return Date.UTC(Number(m[3]),months.indexOf(m[2]),Number(m[1]),Number(m[4]),Number(m[5]));
}
posts.sort((a,b)=>postDate(b)-postDate(a));
const rules = [
  {test:/Winning Eleven 2002/i, id:'winning-eleven-2002'},
  {test:/บทสรุป\s*อาราเล่\s*Dr\. Slump/i, id:'dr-slump-guide', title:'Dr. Slump — บทสรุปภาษาไทย', type:'คู่มือ PDF'},
  {test:/ดร\.สลัมป์.*Dr\. Slump/i, id:'dr-slump-thai', title:'Dr. Slump', type:'แพตช์ภาษาไทย'},
  {test:/แพตช์ภาษาไทย THE NOTE/i, id:'the-note'},
  {test:/บทสรุป GTA VI/i, id:'gta-vi'},
  {test:/POLICENAUTS ภาษาไทย/i, id:'policenauts'},
  {test:/ตราประทับแห่งเงือก/i,id:'ningyo-no-rakuin'},
  {test:/MARVEL SUPER HEROES: WAR OF THE GEMS/i,id:'marvel-war-of-gems'},
  {test:/บทสรุป Zelda: Majora/i,id:'zelda-majoras-mask'},
  {test:/แจกฟรี Zelda: Majora/i,id:'zelda-majoras-mask-thai-patch'},
  {test:/บทสรุป Final Fantasy Resonance/i,id:'final-fantasy-resonance-guide'},
  {test:/แจก Path zelda ocarina/i,id:'zelda-ocarina-of-time'},
  {test:/กำเนิดพิภพ.*Tenchi Souzou/is,id:'terranigma-thai'},
  {test:/แจกฟรี Soul of the Samurai Thai Patch/i,id:'soul-of-the-samurai'},
  {test:/แจกฟรี!! THE FIREMEN/i,id:'the-firemen'},
  {test:/แจกฟรี!! ม็อดภาษาไทย WATARU/i,id:'wataru-gaiden'},
  {test:/แพตช์ภาษาไทย Star Fox/i,id:'star-fox-sfc'},
  {test:/ตลาดเดือด DEMO/i,id:'market-deu-demo'},
  {test:/บทสรุป WILD ARMS 2/i,id:'wild-arms-2-guide'},
  {test:/บทสรุป HARD EDGE/i,id:'hard-edge-guide'},
  {test:/บทสรุปเกม Wild Arms ภาษาไทย/i,id:'wild-arms-guide'},
  {test:/แจกฟรี Soukaigi Thai Patch/i,id:'soukaigi'},
  {test:/ACONCAGUA — อากองกากัว/i,id:'aconcagua-thai'},
  {test:/โดราเอมอน 3 ฉบับภาษาไทย/i,id:'doraemon-3-thai'},
  {test:/แจกแพตช์ภาษาไทย Dirge of Cerberus/i,id:'dirge-of-cerberus'},
  {test:/แจกฟรี Rockman DASH Thai Patch/i,id:'rockman-dash'},
  {test:/แจกฟรี Nekketsu Kakutou Densetsu Thai Patch/i,id:'nekketsu-kakutou-densetsu'},
  {test:/แจกฟรี The Ninja Warriors Again Thai Patch/i,id:'ninja-warriors-again'},
  {test:/แจกฟรี! Panzer Bandit/i,id:'panzer-bandit'},
  {test:/แจกแพตช์ไทย Slayers v21/i,id:'slayers-thai',title:'Slayers',type:'แพตช์ภาษาไทย',platform:'Super Famicom'},
  {test:/แจกม็อดภาษาไทย ยอดนักสืบโคนัน/i,id:'detective-conan-thai',title:'Detective Conan',type:'แพตช์ภาษาไทย',platform:'PlayStation'},
  {test:/แจกฟรี Shenmue Thai Patch v1\.1/i,id:'shenmue-thai',title:'Shenmue',type:'แพตช์ภาษาไทย',platform:'Dreamcast'},
  {test:/แจกแพตช์ภาษาไทย Tokimeki Memorial/i,id:'tokimeki-memorial-thai',title:'Tokimeki Memorial',type:'แพตช์ภาษาไทย',platform:'Super Famicom'},
  {test:/แจกม็อดภาษาไทย LEGO Star Wars: The Complete Saga/i,id:'lego-star-wars-thai',title:'LEGO Star Wars: The Complete Saga',type:'แพตช์ภาษาไทย',platform:'Nintendo DS'},
  {test:/แจกฟรี MOTHER 3 Thai Patch v3\.12/i,id:'mother-3-thai',title:'Mother 3',type:'แพตช์ภาษาไทย',platform:'Game Boy Advance'},
  {test:/คุนิโอะฉบับภาษาไทยมาแล้ว! Downtown Nekketsu Monogatari/i,id:'downtown-nekketsu-thai',title:'Downtown Nekketsu Monogatari',type:'แพตช์ภาษาไทย',platform:'Famicom / NES'},
  {test:/Drill Dozer ภาษาไทย มาแล้ว/i,id:'drill-dozer-thai',title:'Drill Dozer',type:'แพตช์ภาษาไทย',platform:'Game Boy Advance'},
  {test:/GTA บน GBA ภาษาไทย มาแล้ว/i,id:'gta-advance-thai',title:'Grand Theft Auto Advance',type:'แพตช์ภาษาไทย',platform:'Game Boy Advance'},
  {test:/แจกแพตช์ภาษาไทย คุนิโอะย้อนยุค v3/i,id:'downtown-special-thai',title:'Downtown Special: Kunio-kun no Jidaigeki',type:'แพตช์ภาษาไทย',platform:'Famicom / NES'},
  {test:/แจกฟรี! Dragon Ball 3 – Gokuu Den ภาษาไทย v2/i,id:'dragon-ball-3-thai',title:'Dragon Ball 3: Gokuu Den',type:'แพตช์ภาษาไทย',platform:'Famicom / NES'},
  {test:/แจกฟรี! Resident Evil Code: Veronica ภาษาไทย \+ เสียงพากย์ไทย/i,id:'re-code-veronica-thai',title:'Resident Evil Code: Veronica',type:'แพตช์ภาษาไทย',platform:'Dreamcast'},
  {test:/แจกฟรี! Dragon Ball Z III ภาษาไทย/i,id:'dragon-ball-z-3-thai',title:'Dragon Ball Z III: Ressen Jinzou Ningen',type:'แพตช์ภาษาไทย',platform:'Famicom / NES'},
  {test:/แจกฟรี! Metal Gear Solid Integral ภาษาไทย v1\.2/i,id:'metal-gear-solid-integral-thai',title:'Metal Gear Solid Integral',type:'แพตช์ภาษาไทย',platform:'PlayStation'},
  {test:/แจกคู่มือเกม Warera Mitsurin Tankentai/i,id:'warera-mitsurin-guide',title:'Warera Mitsurin Tankentai!!',type:'คู่มือภาษาไทย',platform:'PlayStation'},
  {test:/แจกฟรี Patch ภาษาไทย สำหรับ Dragon Quest VIII/i,id:'dragon-quest-viii-thai',title:'Dragon Quest VIII',type:'แพตช์ภาษาไทย',platform:'Nintendo 3DS'},
  {test:/แจกฟรี Patch ภาษาไทยสำหรับ Pokémon Emerald/i,id:'pokemon-emerald-thai',title:'Pokémon Emerald',type:'แพตช์ภาษาไทย',platform:'Game Boy Advance'},
  {test:/แจก patch mod Chrono trigger ภาษาไทย/i,id:'chrono-trigger-thai',title:'Chrono Trigger',type:'แพตช์ภาษาไทย',platform:'ไม่ระบุแพลตฟอร์ม'},
  {test:/แพตช์ภาษาไทยเกม Captain Tsubasa J: Get in the Tomorrow/i,id:'captain-tsubasa-j-thai',title:'Captain Tsubasa J: Get in the Tomorrow',type:'แพตช์ภาษาไทย',platform:'PlayStation'},
  {test:/แจกแพตช์ภาษาไทย Resident Evil 1 PS1/i,id:'resident-evil-1-thai',title:'Resident Evil',type:'แพตช์ภาษาไทย',platform:'PlayStation'},
  {test:/แจกฟรี! Parasite Eve PS1 MOD ภาษาไทย/i,id:'parasite-eve-thai',title:'Parasite Eve',type:'แพตช์ภาษาไทย',platform:'PlayStation'},
  {test:/แจกฟรี Wild Arms ภาษาไทย by kai16/i,id:'wild-arms-thai',title:'Wild Arms — แพตช์ภาษาไทย',type:'แพตช์ภาษาไทย',platform:'PlayStation'},
  {test:/แจกฟรี! FFTA ภาษาไทย/i,id:'ff-tactics-advance-thai',title:'Final Fantasy Tactics Advance',type:'แพตช์ภาษาไทย',platform:'Game Boy Advance'},
  {test:/บทสรุป Rockman DASH \[PS1\]/i,id:'rockman-dash-guide',title:'Rockman DASH — บทสรุปภาษาไทย',type:'คู่มือ PDF',platform:'PlayStation'},
  {test:/บทสรุป Shenmue 1 \[Dreamcast\]/i,id:'shenmue-guide',title:'Shenmue — บทสรุปภาษาไทย',type:'คู่มือ PDF',platform:'Dreamcast'},
  {test:/บทสรุป Terranigma \/ Tenchi Souzou ภาษาไทย/i,id:'terranigma-thai',related:'โพสต์บทสรุป Terranigma'},
  {test:/แจกบทสรุปเกม Soul of the SAMURAI/i,id:'soul-of-the-samurai',related:'โพสต์บทสรุป Soul of the Samurai'},
  {test:/บทสรุป Doraemon 3: Nobita to Toki no Hougyoku/i,id:'doraemon-3-thai',related:'โพสต์บทสรุป Doraemon 3'},
  {test:/HARD EDGE \(PS1\) ภาษาไทย — แปลไทยเต็มเกม/i,id:'hard-edge-guide',related:'โพสต์แจกแพตช์และเสียงไทย'},
  {test:/แจกฟรี Rockman DASH Thai Patch v32/i,id:'rockman-dash',related:'โพสต์แพตช์ Rockman DASH v32'},
  {test:/แจกฟรี แพตช์ภาษาไทย Mother 3 สำหรับ Game Boy Advance/i,id:'mother-3-thai',related:'โพสต์แพตช์ Mother 3 ก่อนหน้า'},
  {test:/แจกแพตช์ภาษาไทย คุนิโอะย้อนยุค Downtown Special/i,id:'downtown-special-thai',related:'โพสต์แพตช์คุนิโอะย้อนยุคก่อนหน้า'},
  {test:/แจกฟรี! Resident Evil Code: Veronica ภาษาไทย – Dreamcast/i,id:'re-code-veronica-thai',related:'โพสต์แพตช์ Resident Evil Code: Veronica ก่อนหน้า'},
  {test:/แจกฟรี! Metal Gear Solid Integral ภาษาไทย disc 1/i,id:'metal-gear-solid-integral-thai',related:'โพสต์แพตช์ Metal Gear Solid Integral แผ่น 1'},
];
await mkdir('dist/media/facebook-import', {recursive:true});
const ordered = [];
const timeline = [];
for (const post of posts) {
  const rule = rules.find(r => r.test.test(post.text.replace(/\s+/g, ' ')));
  if (!rule || (!rule.related && ordered.includes(rule.id))) continue;
  if (!timeline.includes(rule.id)) timeline.push(rule.id);
  let game = games.find(g => g.id === rule.id);
  if (!game && rule.related) continue;
  if (!game) {
    game = {id:rule.id,title:rule.title,subtitle:rule.type,cover:rule.title,platforms:[rule.platform || 'PlayStation'],type:rule.type,format:rule.type,images:[],description:rule.title,notes:[],credit:'kai16 / AjPed'};
    games.push(game);
  }
  const photos=[...(galleries[post.source] || [])];
  for (const img of post.images || []) {
    if (!/^https:\/\/[^/]*fbcdn\.net\//i.test(img.src || '')) continue;
    const key = createHash('sha256').update(img.src.split('?')[0]).digest('hex').slice(0,16);
    try {
      const res=await fetch(img.src);
      if (!res.ok || !res.headers.get('content-type')?.startsWith('image/')) throw new Error(`HTTP ${res.status}`);
      const ct=res.headers.get('content-type').split(';')[0];
      const ext=({'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'})[ct];
      if (!ext) throw new Error(`Unsupported ${ct}`);
      const name=`facebook-import/${key}${ext}`;
      await writeFile(`dist/media/${name}`,Buffer.from(await res.arrayBuffer()));
      if (!photos.includes(name)) photos.push(name);
    } catch(e) { console.error(`Image download failed for ${rule.id}: ${e.message}`); }
  }
  if (rule.related) {
    game.relatedPosts ||= [];
    const item = {label:rule.related, source:post.source, postText:post.text.replace(/\s*(ดูน้อยลง|See less)\s*$/,''), images:photos};
    const at=game.relatedPosts.findIndex(p=>p.label===rule.related || p.source===post.source);
    if (at < 0) game.relatedPosts.push(item); else game.relatedPosts[at]=item;
    continue;
  }
  game.images=[...new Set([...photos,...(game.images||[])])];
  game.postText=post.text.replace(/\s*(ดูน้อยลง|See less)\s*$/,'');
  game.source=post.source;
  const encoded = game.postText.match(/aHR0cHM6Ly9[a-zA-Z0-9+/=]+/g) || [];
  const links=encoded.map(x=>Buffer.from(x,'base64').toString('utf8')).filter(x=>/^https:\/\//.test(x));
  if (links.length && !game.downloads?.length) game.downloads=links.map(href=>({label:/\.pdf(?:\/|$|\?)/i.test(href)?'ดาวน์โหลดคู่มือ PDF':'ดาวน์โหลดแพตช์',href}));
  ordered.push(rule.id);
}
const rank = new Map(timeline.map((id,i)=>[id,i]));
games.sort((a,b)=>(rank.get(a.id)??100000)-(rank.get(b.id)??100000));
await writeFile('games.json',JSON.stringify(games,null,2)+'\n');
console.log(`Updated ${ordered.length} identified game posts; ${games.length} catalog entries.`);
