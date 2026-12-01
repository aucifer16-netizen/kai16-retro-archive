"""Fill missing post dates from the authenticated Page's individual post views."""
import json, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
archive = root / 'facebook-collected.json'
posts = json.loads(archive.read_text(encoding='utf-8'))
for post in posts:
    if (post.get('date') or '').startswith('วันอังคารที่ 1 ธันวาคม 2026'):
        post.pop('date', None)
profile = Path(os.environ['LOCALAPPDATA']) / 'kai16-facebook-import-profile'
pattern = re.compile(r'วัน(?:จันทร์|อังคาร|พุธ|พฤหัสบดี|ศุกร์|เสาร์|อาทิตย์)ที่[^\n]*เวลา[^\n]*')
with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(str(profile), channel='chrome', headless=True)
    page = context.new_page()
    for i, post in enumerate(posts):
        if post.get('date'): continue
        try:
            page.goto(post['source'], wait_until='domcontentloaded', timeout=30000)
            page.wait_for_timeout(1800)
            dialog = page.locator('[role=dialog]').last
            dialog.wait_for(state='visible', timeout=8000)
            text = dialog.inner_text(timeout=5000)
            match = pattern.search(text)
            if match: post['date'] = match.group()
        except Exception as error:
            print(f'Post {i+1}: date unavailable ({type(error).__name__})', flush=True)
        archive.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Post {i+1}/{len(posts)}: {"dated" if post.get("date") else "no date"}', flush=True)
    context.close()
