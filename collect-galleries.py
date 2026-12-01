"""Save photos from identified Page post albums using the signed-in import profile."""
import hashlib, json, os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
games = json.loads((root / 'games.json').read_text(encoding='utf-8'))
dest = root / 'dist' / 'media' / 'facebook-import'
dest.mkdir(parents=True, exist_ok=True)
progress_path = root / 'facebook-galleries.json'
progress = json.loads(progress_path.read_text(encoding='utf-8')) if progress_path.exists() else {}
sources = list(dict.fromkeys(s for g in games for s in [g.get('source')] + [p.get('source') for p in g.get('relatedPosts', [])] if s and 'facebook.com' in s))
profile = Path(os.environ['LOCALAPPDATA']) / 'kai16-facebook-import-profile'
with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(str(profile), channel='chrome', headless=True, viewport={'width':1440,'height':1000})
    page = context.new_page()
    for n, source in enumerate(sources, 1):
        if source in progress: continue
        photos, visited = [], set()
        try:
            page.goto(source, wait_until='domcontentloaded', timeout=30000)
            page.wait_for_timeout(1500)
            links = page.locator('[role=dialog] a[href*="/photo/"]')
            if not links.count():
                print(f'{n}/{len(sources)}: no visible album', flush=True)
                continue
            links.first.click(timeout=5000)
            page.wait_for_timeout(1000)
            for _ in range(100):
                current = page.url
                parsed = urlparse(current)
                key = parse_qs(parsed.query).get('fbid', [current])[0]
                if key in visited: break
                visited.add(key)
                if parsed.path.startswith('/photo'):
                    imgs = page.locator('img').evaluate_all('''els=>els.filter(e=>e.naturalWidth>400 && e.naturalHeight>300 && e.getBoundingClientRect().width>300).map(e=>({src:e.currentSrc,area:e.getBoundingClientRect().width*e.getBoundingClientRect().height})).sort((a,b)=>b.area-a.area)''')
                    if imgs and 'fbcdn.net/' in imgs[0]['src']:
                        url = imgs[0]['src']
                        response = context.request.get(url, timeout=15000)
                        content_type = response.headers.get('content-type','').split(';')[0]
                        extension = {'image/jpeg':'.jpg', 'image/png':'.png', 'image/webp':'.webp'}.get(content_type)
                        if response.ok and extension:
                            name = hashlib.sha256(url.split('?')[0].encode()).hexdigest()[:16] + extension
                            (dest / name).write_bytes(response.body())
                            photos.append('facebook-import/' + name)
                next_photo = page.get_by_label('รูปภาพถัดไป', exact=True)
                if not next_photo.count(): next_photo = page.get_by_label('Next photo', exact=True)
                if not next_photo.count(): break
                next_photo.first.click(timeout=4000)
                page.wait_for_timeout(600)
            if photos:
                progress[source] = list(dict.fromkeys(photos))
                progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'{n}/{len(sources)}: {len(photos)} photos', flush=True)
        except Exception as error:
            print(f'{n}/{len(sources)}: {type(error).__name__}', flush=True)
    context.close()
