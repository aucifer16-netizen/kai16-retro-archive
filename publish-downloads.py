"""Mirror catalog downloads into a GitHub Release. Credentials stay in memory.

MediaFire pages are resolved to their download URLs. Files are streamed to a
local cache, checked for their expected file signature, and uploaded to the
repository's release. Re-running resumes from the local manifest.
"""
import base64, concurrent.futures, hashlib, html, json, os, re, subprocess, threading, time
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
import requests

ROOT = Path(__file__).resolve().parent
REPO = 'aucifer16-netizen/kai16-retro-archive'
TAG = 'thai-mod-downloads'
CACHE = ROOT / '.release-cache'
CACHE.mkdir(exist_ok=True)
MANIFEST = CACHE / 'manifest.json'
manifest = json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.exists() else {}
lock = threading.Lock()
creds = subprocess.run(['git','credential','fill'], input='protocol=https\nhost=github.com\n\n', text=True, capture_output=True, check=True, timeout=30).stdout
token = next(line[9:] for line in creds.splitlines() if line.startswith('password='))
headers = {'Authorization': 'Bearer ' + token, 'Accept':'application/vnd.github+json', 'User-Agent':'kai16-archive'}
api = 'https://api.github.com/repos/' + REPO
r = requests.get(api + '/releases/tags/' + TAG, headers=headers, timeout=30)
if r.status_code == 404:
    r = requests.post(api + '/releases', headers=headers, json={'tag_name':TAG,'name':'ไฟล์แพตช์และคู่มือภาษาไทย','body':'ไฟล์แพตช์และคู่มือสำหรับคลังเกมแปลไทย','draft':False,'prerelease':False}, timeout=30)
r.raise_for_status()
release = r.json()
upload_url = release['upload_url'].split('{')[0]
asset_response = requests.get(api + f"/releases/{release['id']}/assets", headers=headers, params={'per_page':100, '_':time.time_ns()}, timeout=30)
asset_response.raise_for_status()
assets = {x['name']:x for x in asset_response.json()}
games = json.loads((ROOT/'games.json').read_text(encoding='utf-8'))
links = {}
for game in games:
    for item in game.get('downloads',[]):
        url = item.get('href','')
        u = urlparse(url)
        if u.hostname in ('www.mediafire.com','mediafire.com') and u.path.startswith('/file/'):
            parts = u.path.split('/')
            if len(parts) > 3:
                links[url] = (parts[2], unquote(parts[3]).replace('+',' '))

def verified(path):
    with path.open('rb') as f: head=f.read(16)
    suffix=path.suffix.lower()
    return (suffix in ('.zip','.apk') and head.startswith(b'PK')) or (suffix=='.exe' and head.startswith(b'MZ')) or (suffix=='.pdf' and head.startswith(b'%PDF')) or (suffix=='.ips' and head.startswith(b'PATCH')) or (suffix=='.bps' and head.startswith(b'BPS1'))

def work(item):
    url,(key,original)=item
    safe=re.sub(r'[^A-Za-z0-9._-]+','_', original).strip('._')
    if not safe: return url, {'error':'empty filename'}
    name=key+'-'+safe
    if name in assets and assets[name].get('state') != 'uploaded':
        name=key+'-retry-'+safe
    cached=manifest.get(url,{})
    if cached.get('href') and assets.get(cached.get('asset_name')):
        return url,cached
    file=CACHE/name
    try:
        if name in assets:
            asset=assets[name]
            return url,{'href':asset['browser_download_url'],'asset_name':name,'size':asset['size']}
        if not file.exists() or not verified(file):
            meta=requests.get('https://www.mediafire.com/api/1.5/file/get_info.php',params={'quick_key':key,'response_format':'json'},timeout=(20,60))
            meta.raise_for_status()
            info=meta.json().get('response',{}).get('file_info',{})
            canonical=info.get('links',{}).get('normal_download',url)
            canonical_host=urlparse(canonical).hostname or ''
            if urlparse(canonical).scheme!='https' or not (canonical_host=='mediafire.com' or canonical_host.endswith('.mediafire.com')): raise ValueError('unexpected canonical host')
            page=requests.get(canonical,headers={'User-Agent':'Mozilla/5.0'},timeout=(20,60))
            page.raise_for_status()
            if 'Malware Detected' in page.text: raise ValueError('MediaFire flagged this file as malicious')
            match=re.search(r'<a\b[^>]*\bid="downloadButton"[^>]*\bhref="([^"]+)',page.text) or re.search(r'<a\b[^>]*\bhref="([^"]+)"[^>]*\bid="downloadButton"',page.text)
            if not match: raise ValueError('download button unavailable')
            direct=html.unescape(match.group(1))
            host=urlparse(direct).hostname or ''
            if urlparse(direct).scheme!='https' or not (host=='mediafire.com' or host.endswith('.mediafire.com')): raise ValueError('unexpected download host')
            temp=file.with_suffix(file.suffix+'.part')
            with requests.get(direct,headers={'User-Agent':'Mozilla/5.0'},stream=True,timeout=(30,180)) as stream:
                stream.raise_for_status()
                with temp.open('wb') as f:
                    for chunk in stream.iter_content(1024*1024):
                        if chunk: f.write(chunk)
            temp.replace(file)
            if not verified(file): raise ValueError('downloaded file signature does not match its extension')
            if info.get('size') and file.stat().st_size != int(info['size']):
                file.rename(file.with_suffix(file.suffix+'.invalid'))
                raise ValueError('downloaded file size differs from source')
            if info.get('hash'):
                digest=hashlib.sha256()
                with file.open('rb') as check:
                    for block in iter(lambda:check.read(4*1024*1024),b''): digest.update(block)
                if digest.hexdigest().lower() != info['hash'].lower():
                    file.rename(file.with_suffix(file.suffix+'.invalid'))
                    raise ValueError('downloaded file hash differs from source')
        size=file.stat().st_size
        if size > 2_000_000_000: raise ValueError('file exceeds GitHub release asset limit')
        print(f'Uploading {name} ({size//1048576} MiB)',flush=True)
        with file.open('rb') as body:
            result=requests.post(upload_url,headers={**headers,'Content-Type':'application/octet-stream','Content-Length':str(size)},params={'name':name},data=body,timeout=(30,600))
        result.raise_for_status()
        asset=result.json()
        return url,{'href':asset['browser_download_url'],'asset_name':name,'size':asset['size']}
    except Exception as error:
        return url,{'error':f'{type(error).__name__}: {str(error)[:180]}'}

with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    futures={pool.submit(work,x):x[0] for x in links.items()}
    for future in concurrent.futures.as_completed(futures):
        url,result=future.result()
        with lock:
            manifest[url]=result
            tmp=MANIFEST.with_suffix('.tmp')
            tmp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
            tmp.replace(MANIFEST)
        print(('OK ' if result.get('href') else 'FAILED ')+links[url][1]+(' '+result.get('error','') if result.get('error') else ''),flush=True)
print(f"Finished: {sum(bool(v.get('href')) for v in manifest.values())} uploaded, {sum(bool(v.get('error')) for v in manifest.values())} failed",flush=True)
