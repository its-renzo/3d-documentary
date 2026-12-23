"""Real models, photographed surfaces and skies from Poly Haven. All of it is CC0: free for anything, no credit needed.
The list and the files come from their public API. Powered by Poly Haven (polyhaven.com)."""
import json, os, re, time, hashlib, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
API = 'https://api.polyhaven.com'; WHO = {'User-Agent': '3d-documentary'}; KINDS = dict(model='models', surface='textures', sky='hdris')
SAME = dict(car='vehicle automobile truck', cot='bed', sofa='couch', couch='sofa', brick='bricks', stone='rock', cobbles='cobblestone', cobble='cobblestone', wallpaper='wall', lamp='light lantern', gun='weapon rifle pistol', cupboard='cabinet wardrobe', plane='aircraft', picture='painting frame', rug='carpet', bin='trash garbage', street='road urban', sunset='evening', night='moon', dusk='evening sunset', overcast='cloudy')
def _get(url, to=None, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=60) as r:
                if to is None: return r.read()
                with open(to, 'wb') as o:
                    while True:
                        b = r.read(1 << 18)
                        if not b: return None
                        o.write(b)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): raise ValueError('There is nothing at ' + url)
            err = e
        except OSError as e: err = e
        time.sleep(1.5 * (i + 1))
    raise ConnectionError(url.split('/')[2] + ' did not answer (%s). Check the internet connection and run the same command again.' % err)
def _list(kind, root):
    """Everything they have of one kind. Kept for a week, so looking around does not ask them again and again."""
    p = os.path.join(root, 'work', 'polyhaven %s.json' % KINDS[kind])
    if os.path.isfile(p) and time.time() - os.path.getmtime(p) < 7 * 86400: return json.load(open(p, encoding='utf-8'))
    D = json.loads(_get('%s/assets?type=%s' % (API, KINDS[kind]))); os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(D, open(p, 'w', encoding='utf-8')); return D
def find(root, kind, words, most=14):
    """The best matches for some words: (id, what it is, how big it really is, whether it is called that)."""
    D = _list(kind, root); W = [w for w in re.findall(r'[a-z0-9]+', words.lower()) if w not in ('a', 'an', 'the', 'of', 'with', 'and', 'old')]; out = []
    if not W: raise ValueError('Say what to look for, for example: get "<film folder>" model find "wooden chair"')
    for k, d in D.items():
        name = (k + ' ' + d.get('name', '')).lower().replace('_', ' '); near = ' '.join(d.get('tags', []) + d.get('categories', []) + [d.get('category') or '']).lower(); far = (d.get('description') or '').lower(); s = 0; sure = False
        for w in W:
            def hit(q):
                p = r'\b%s%s' % (re.escape(q), '' if len(q) > 4 else r'(e?s|_|\d)?\b'); return 6 * bool(re.search(p, name)) or 3 * bool(re.search(p, near)) or bool(re.search(p, far))      # car must not find cardboard
            h = max([hit(w)] + [hit(w[:-1]) if w.endswith('s') and len(w) > 3 else 0] + [.7 * hit(q) for q in SAME.get(w, '').split()]); s += h; sure |= h > 1
        if s: out.append((s + min(1, (d.get('download_count') or 0) / 1e6), k, d, sure))
    out = [q for q in out if q[3]] or out; out.sort(key=lambda q: -q[0]); R = []      # what only mentions the word somewhere in its description is left out, unless there is nothing else
    for s, k, d, sure in out[:most]:
        z = d.get('dimensions'); m = [q / 1000 for q in z] if z else None; size = '' if not m else ('%.2f x %.2f x %.2f m high' % tuple(m) if kind == 'model' and len(m) > 2 else 'covers %.1f m' % m[0]); R.append((k, ', '.join((d.get('tags') or [])[:6]), size, sure))
    return R
def _one(url, to, md5):
    if os.path.isfile(to) and hashlib.md5(open(to, 'rb').read()).hexdigest() == md5: return 0
    os.makedirs(os.path.dirname(to), exist_ok=True); _get(url, to + '.part')
    if md5 and hashlib.md5(open(to + '.part', 'rb').read()).hexdigest() != md5: os.remove(to + '.part'); raise ConnectionError('A file arrived damaged: %s. Run the same command again.' % os.path.basename(to))
    os.replace(to + '.part', to); return os.path.getsize(to)
def jobs(root, kind, i, res):
    if not re.fullmatch(r'[\w-]+', i): raise ValueError('"%s" is not a Poly Haven name' % i)
    F = json.loads(_get('%s/files/%s' % (API, i))); M = os.path.join(root, 'models')
    best = lambda d: res if res in d else sorted(d, key=lambda q: int(re.sub(r'\D', '', q) or 0))[0]
    inside = lambda base, k: os.path.join(base, *[q for q in k.replace('\\', '/').split('/') if q not in ('', '.', '..')])
    if kind == 'model':
        if 'gltf' not in F: raise ValueError('"%s" is not a model' % i)
        g = F['gltf'][best(F['gltf'])]['gltf']; d = os.path.join(M, i); return [(g['url'], os.path.join(d, i + '.gltf'), g['md5'])] + [(v['url'], inside(d, k), v['md5']) for k, v in g['include'].items()]
    if kind == 'sky':
        if 'hdri' not in F: raise ValueError('"%s" is not a sky' % i)
        f = F['hdri'][best(F['hdri'])]; e = 'hdr' if 'hdr' in f else 'exr'; return [(f[e]['url'], os.path.join(M, 'skies', '%s.%s' % (i, e)), f[e]['md5'])]
    out = []; c = next((k for k in sorted(F, key=lambda k: (k != 'Diffuse', k)) if re.match('diff|col|albedo', k, re.I)), None)      # some cloths come in colours: col_1, col_2
    if c: F['Diffuse'] = F[c]
    for k in ('Diffuse', 'nor_gl', 'Rough', 'Displacement', 'AO'):
        if k in F: f = F[k][best(F[k])]; e = 'jpg' if 'jpg' in f else sorted(f)[0]; out.append((f[e]['url'], os.path.join(M, 'surfaces', i, '%s.%s' % (k, e)), f[e]['md5']))
    if not out: raise ValueError('"%s" is not a surface' % i)
    return out
def get(root, kind, names, res='2k'):
    """Fetch things into the film's models folder. Files that are there already are kept."""
    J = {i: jobs(root, kind, i, res) for i in names}; D = _list(kind, root); out = []
    with ThreadPoolExecutor(6) as P: S = {i: list(P.map(lambda j: _one(*j), q)) for i, q in J.items()}
    book = os.path.join(root, 'models', 'from Poly Haven.txt'); had = open(book, encoding='utf-8').read() if os.path.isfile(book) else 'From polyhaven.com, CC0 (free for anything).\n\n'
    for i in names:
        d = D.get(i, {}); line = '%s, by %s: https://polyhaven.com/a/%s\n' % (d.get('name', i), ', '.join(d.get('authors', {})) or 'Poly Haven', i); had += line if line not in had else ''; out.append((i, sum(S[i]) / 1e6, d.get('dimensions')))
    open(book, 'w', encoding='utf-8').write(had); return out
