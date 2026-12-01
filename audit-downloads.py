"""Check cached download sizes and SHA-256 against MediaFire metadata."""
import concurrent.futures, hashlib, json, time
from pathlib import Path
from urllib.parse import urlparse
import requests

root=Path(__file__).resolve().parent
cache=root/'.release-cache'
manifest=json.loads((cache/'manifest.json').read_text(encoding='utf-8'))
release=requests.get('https://api.github.com/repos/aucifer16-netizen/kai16-retro-archive/releases/tags/thai-mod-downloads',headers={'User-Agent':'kai16-archive'},timeout=30)
release.raise_for_status()
assets_response=requests.get(f"https://api.github.com/repos/aucifer16-netizen/kai16-retro-archive/releases/{release.json()['id']}/assets",params={'per_page':100,'_':str(time.time_ns())},headers={'User-Agent':'kai16-archive','Cache-Control':'no-cache'},timeout=30)
assets_response.raise_for_status()
assets={a['name']:a for a in assets_response.json()}
def audit(pair):
    url,item=pair
    if not item.get('href'): return url, item.get('error','not uploaded')
    file=cache/item['asset_name']
    if not file.exists(): return url,'cached file missing'
    try:
        key=urlparse(url).path.split('/')[2]
        r=requests.get('https://www.mediafire.com/api/1.5/file/get_info.php',params={'quick_key':key,'response_format':'json'},timeout=30)
        r.raise_for_status();info=r.json()['response']['file_info']
        if file.stat().st_size != int(info['size']) or item['size'] != int(info['size']): return url,'size mismatch'
        digest=hashlib.sha256()
        with file.open('rb') as f:
            for block in iter(lambda:f.read(4*1024*1024),b''): digest.update(block)
        local_hash=digest.hexdigest().lower()
        if info.get('hash') and local_hash!=info['hash'].lower(): return url,'source SHA-256 mismatch'
        asset=assets.get(item['asset_name'])
        if not asset or asset.get('state')!='uploaded': return url,'GitHub asset missing or incomplete'
        if asset.get('digest') and asset['digest'] != 'sha256:'+local_hash: return url,'GitHub SHA-256 mismatch'
        return url,None
    except Exception as e: return url,type(e).__name__+': '+str(e)[:120]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(audit,manifest.items()))
errors={url:error for url,error in results if error}
(cache/'audit.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'Audited {len(results)} files: {len(errors)} unresolved or mismatched')
for url,error in errors.items():print(url.split('/')[4] if len(url.split('/'))>4 else url,error)
