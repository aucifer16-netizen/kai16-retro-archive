"""Collect visible Facebook Page posts using a separate Chrome profile.

Run: python collect-page.py. On first run sign in in the opened browser.
The saved archive is local and requires review before publication.
"""
import json
import os
import re
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
PROFILE = Path(os.environ['LOCALAPPDATA']) / 'kai16-facebook-import-profile'
URL = 'https://www.facebook.com/profile.php?id=61593778466354'
OUT = ROOT / 'facebook-collected.json'

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE), channel='chrome', headless=False,
        viewport={'width': 1440, 'height': 1000},
    )
    page = context.new_page()
    page.set_default_timeout(3000)
    page.goto(URL, wait_until='domcontentloaded', timeout=60000)
    page.wait_for_timeout(5000)
    if not any(c['name'] == 'c_user' for c in context.cookies('https://www.facebook.com')):
        print('Sign in and complete Facebook verification in the browser. Waiting up to 30 minutes.', flush=True)
        deadline = time.monotonic() + 1800
        while time.monotonic() < deadline:
            page.wait_for_timeout(2000)
            if any(c['name'] == 'c_user' for c in context.cookies('https://www.facebook.com')):
                break
        else:
            raise RuntimeError('Facebook sign-in was not completed')
        page.goto(URL, wait_until='domcontentloaded', timeout=60000)
        page.wait_for_timeout(5000)
    found = {}
    if OUT.exists():
        for old in json.loads(OUT.read_text(encoding='utf-8')):
            found[old['source']] = old
    stale = 0
    for step in range(400):
        before = len(found)
        for article in page.locator('[role=article]').all():
            try:
                initial = article.evaluate('''el => [...el.querySelectorAll('a[href]')].map(a=>a.href)''')
                candidates = [x for x in initial if ('/posts/' in x or 'permalink.php?story_fbid=' in x) and 'comment_id=' not in x]
                if not candidates: continue
                known = found.get(candidates[0].split('&__')[0])
                if known and known.get('position') is not None: continue
                if known:
                    meta = article.evaluate('''el => ({date:(el.innerText.match(/วัน(?:จันทร์|อังคาร|พุธ|พฤหัสบดี|ศุกร์|เสาร์|อาทิตย์)ที่[^\\n]*เวลา[^\\n]*/)||[])[0]||null, position:Number(el.getAttribute('aria-posinset'))||null})''')
                    known.update(meta)
                    continue
                more = article.get_by_text(re.compile(r'^(ดูเพิ่มเติม|See more)$'), exact=True)
                if more.count():
                    try: more.first.click(timeout=3000)
                    except Exception: pass
                data = article.evaluate('''el => ({text:(el.querySelector('[data-ad-preview="message"]') || el.querySelector('[data-ad-comet-preview="message"]') || el).innerText, date:(el.innerText.match(/วัน(?:จันทร์|อังคาร|พุธ|พฤหัสบดี|ศุกร์|เสาร์|อาทิตย์)ที่[^\\n]*เวลา[^\\n]*/)||[])[0]||null, position:Number(el.getAttribute('aria-posinset'))||null, links:[...el.querySelectorAll('a[href]')].map(a=>a.href), images:[...el.querySelectorAll('a[href*="/photo/"] img')].map(i=>({src:i.currentSrc||i.src, alt:i.alt}))})''')
                links = [x for x in data['links'] if ('/posts/' in x or 'permalink.php?story_fbid=' in x) and 'comment_id=' not in x]
                if not links or not data['text'].strip(): continue
                link = links[0].split('&__')[0]
                if '/reel/' in link: continue
                found[link] = {'source':link, 'text':data['text'], 'images':data['images'], 'date':data['date'], 'position':data['position']}
            except Exception:
                continue
        scroll_before = page.evaluate('window.scrollY')
        page.mouse.wheel(0, 700)
        page.wait_for_timeout(1600)
        # Stop only after repeated attempts yield no additional loaded posts.
        page.locator('[role=article]').last.wait_for(state='attached', timeout=10000)
        scroll_after = page.evaluate('window.scrollY')
        stale = stale + 1 if len(found) == before and scroll_after <= scroll_before + 5 and step else 0
        OUT.write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Scroll {step}: {len(found)} posts saved', flush=True)
        if stale >= 25: break
    OUT.write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Saved {len(found)} posts to {OUT}', flush=True)
    context.close()
