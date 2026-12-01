"""Download all available photos from game-post albums in parallel."""
import asyncio, hashlib, json, os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parent
DEST=ROOT/'dist'/'media'/'facebook-import'; DEST.mkdir(parents=True,exist_ok=True)
PROGRESS=ROOT/'facebook-galleries.json'
PROFILE=Path(os.environ['LOCALAPPDATA'])/'kai16-facebook-import-profile'
async def main():
    games=json.loads((ROOT/'games.json').read_text(encoding='utf-8'))
    sources=list(dict.fromkeys(s for g in games for s in [g.get('source')]+[p.get('source') for p in g.get('relatedPosts',[])] if s and 'facebook.com' in s))
    saved=json.loads(PROGRESS.read_text(encoding='utf-8')) if PROGRESS.exists() else {}
    queue=asyncio.Queue()
    for i,source in enumerate(sources,1):
        if source not in saved: queue.put_nowait((i,source))
    async with async_playwright() as p:
        ctx=await p.chromium.launch_persistent_context(str(PROFILE),channel='chrome',headless=True,viewport={'width':1440,'height':1000})
        lock=asyncio.Lock()
        async def worker():
            page=await ctx.new_page()
            while True:
                try: n,source=queue.get_nowait()
                except asyncio.QueueEmpty: break
                photos=[]; seen=set()
                try:
                    await page.goto(source,wait_until='domcontentloaded',timeout=30000)
                    await page.wait_for_timeout(1800)
                    links=page.locator('[role=dialog] a[href*="/photo/"]')
                    if not await links.count():
                        print(f'{n}/{len(sources)}: no visible album',flush=True); continue
                    await links.first.click(timeout=5000);await page.wait_for_timeout(1000)
                    initial_album = parse_qs(urlparse(page.url).query).get('set', [''])[0]
                    is_post_album = initial_album.startswith('pcb.')
                    for _ in range(100):
                        parsed=urlparse(page.url); key=parse_qs(parsed.query).get('fbid',[page.url])[0]
                        if parsed.path.startswith('/photo') and parse_qs(parsed.query).get('set', [''])[0] != initial_album: break
                        if not parsed.path.startswith('/photo') and initial_album not in parsed.path: break
                        if key in seen: break
                        seen.add(key)
                        if parsed.path.startswith('/photo'):
                            imgs=await page.locator('img').evaluate_all('''els=>els.filter(e=>e.naturalWidth>100 && e.naturalHeight>100 && e.getBoundingClientRect().width>200).map(e=>({src:e.currentSrc,area:e.getBoundingClientRect().width*e.getBoundingClientRect().height})).sort((a,b)=>b.area-a.area)''')
                            if imgs and 'fbcdn.net/' in imgs[0]['src']:
                                url=imgs[0]['src']; response=await ctx.request.get(url,timeout=15000)
                                ct=response.headers.get('content-type','').split(';')[0];ext={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'}.get(ct)
                                if response.ok and ext:
                                    name=hashlib.sha256(url.split('?')[0].encode()).hexdigest()[:16]+ext
                                    (DEST/name).write_bytes(await response.body()); photos.append('facebook-import/'+name)
                        if not is_post_album: break
                        nxt=page.get_by_label('รูปภาพถัดไป',exact=True)
                        if not await nxt.count(): nxt=page.get_by_label('Next photo',exact=True)
                        if not await nxt.count(): break
                        await nxt.first.click(timeout=4000); await page.wait_for_timeout(650)
                    if photos:
                        async with lock:
                            saved[source]=list(dict.fromkeys(photos))
                            temp=PROGRESS.with_suffix('.tmp');temp.write_text(json.dumps(saved,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(PROGRESS)
                    print(f'{n}/{len(sources)}: {len(photos)} photos',flush=True)
                except Exception as e: print(f'{n}/{len(sources)}: {type(e).__name__}',flush=True)
                finally: queue.task_done()
            await page.close()
        await asyncio.gather(*(worker() for _ in range(4)))
        await ctx.close()
    print('Album collection finished',flush=True)
asyncio.run(main())
