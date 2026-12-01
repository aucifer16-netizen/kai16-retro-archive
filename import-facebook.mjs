// Import a Page's published posts using a Facebook Graph API Page access token.
// Usage: set FB_PAGE_TOKEN=... and node import-facebook.mjs <page-id>
// Or: node import-facebook.mjs --input <graph-posts.json>
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';

const args = process.argv.slice(2);
const input = args[0] === '--input' ? args[1] : null;
const pageId = input ? null : args[0];
const token = process.env.FB_PAGE_TOKEN;
if (!input && (!pageId || !token)) {
  console.error('Usage: node import-facebook.mjs --input <graph-posts.json> OR set FB_PAGE_TOKEN and pass the Page ID');
  process.exit(1);
}
async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Facebook API returned HTTP ${response.status}: ${(await response.text()).slice(0, 500)}`);
  return response.json();
}
let posts = [];
if (input) {
  const data = JSON.parse(await readFile(input, 'utf8'));
  posts = Array.isArray(data) ? data : data.data;
  if (!Array.isArray(posts)) throw new Error('Expected an array or a Graph API object with a data array');
} else {
  const url = new URL(`https://graph.facebook.com/v24.0/${encodeURIComponent(pageId)}/posts`);
  url.searchParams.set('fields', 'id,message,created_time,permalink_url,attachments{media_type,type,url,media,subattachments{media_type,type,url,media}}');
  url.searchParams.set('limit', '100');
  url.searchParams.set('access_token', token);
  let next = url.toString();
  while (next) {
    const result = await getJson(next);
    posts.push(...(result.data || []));
    next = result.paging?.next || null;
  }
}
await mkdir('dist/media/facebook-import', { recursive: true });
const unique = new Map();
const failures = [];
for (const post of posts) {
  if (!post.id || unique.has(post.id)) continue;
  const attachments = post.attachments?.data || [];
  if (attachments.some(a => /reel/i.test(`${a.type || ''} ${a.url || ''}`))) continue;
  const media = attachments.flatMap(a => [a, ...(a.subattachments?.data || [])]);
  const images = [];
  for (const item of media) {
    const url = item.media?.image?.src;
    if (!url || !/^https:\/\//i.test(url)) continue;
    const key = createHash('sha256').update(url).digest('hex').slice(0, 20);
    try {
      const res = await fetch(url);
      if (!res.ok || !res.headers.get('content-type')?.startsWith('image/')) throw new Error(`HTTP ${res.status} or invalid image`);
      const ext = ({'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'})[res.headers.get('content-type').split(';')[0]];
      if (!ext) throw new Error('Unsupported image type');
      const name = `facebook-import/${key}${ext}`;
      await writeFile(path.join('dist/media', name), Buffer.from(await res.arrayBuffer()));
      if (!images.includes(name)) images.push(name);
    } catch (error) { failures.push({post: post.id, error: error.message}); }
  }
  unique.set(post.id, {id:post.id, date:post.created_time || null, text:post.message || '', url:post.permalink_url || null, images});
}
const archive = [...unique.values()].sort((a,b) => (b.date || '').localeCompare(a.date || ''));
await writeFile('facebook-import.json', JSON.stringify({posts:archive, failures}, null, 2) + '\n');
console.log(`Saved ${archive.length} posts, ${archive.reduce((n,p)=>n+p.images.length,0)} images, ${failures.length} image failures to facebook-import.json`);
