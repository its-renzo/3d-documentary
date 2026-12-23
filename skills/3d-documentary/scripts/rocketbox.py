"""Free people with a skeleton, and free movements for them, from Microsoft's Rocketbox library: https://github.com/microsoft/Microsoft-Rocketbox
Copyright (c) 2020 Microsoft, MIT licence: free for anything, also in films that make money. The licence text is saved next to what is fetched.

A person arrives as models/<name>.glb with Mixamo's bone names, rounder than the original and with chalk-white skin, so they fit with everything else."""
import bpy, os, re, json, shutil, tempfile
import numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); BOOK = json.load(open(os.path.join(HERE, '..', 'assets', 'rocketbox.json'), encoding='utf-8'))
RAW = 'https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/%s/' % BOOK['commit']
SIDE = dict(L='Left', R='Right'); FING = {'0': 'Thumb', '1': 'Index', '2': 'Middle', '3': 'Ring', '4': 'Pinky'}
BONES = {'Pelvis': 'Hips', 'Spine': 'Spine', 'Spine1': 'Spine1', 'Spine2': 'Spine2', 'Neck': 'Neck', 'Head': 'Head'} | {'%s %s' % (q, a): SIDE[q] + b for q in 'LR' for a, b in (('Thigh', 'UpLeg'), ('Calf', 'Leg'), ('Foot', 'Foot'), ('Toe0', 'ToeBase'), ('Clavicle', 'Shoulder'), ('UpperArm', 'Arm'), ('Forearm', 'ForeArm'), ('Hand', 'Hand'))}
BONES |= {'%s Finger%s%s' % (q, i, k): '%sHand%s%d' % (SIDE[q], n, j + 1) for q in 'LR' for i, n in FING.items() for j, k in enumerate(('', '1', '2'))}
LIKE = dict(stewardess='suit blouse', hostess='suit blouse', secretary='suit blouse', waitress='suit blouse', attendant='suit blouse', captain='pilot', pilot='airline', prisoner='prisoner', inmate='prisoner', convict='prisoner', thief='jacket', robber='jacket', burglar='hooded', spy='suit', agent='suit detective', fbi='suit detective', inspector='suit detective', salesman='suit', president='suit', inventor='waistcoat professor', teacher='professor', astronomer='professor', king='robe', monk='robe', miner='worker', mechanic='overalls', sheriff='police', sailor='ship sailor', crew='ship pilot', passenger='man woman', farmer='farmer farmhand', policeman='police', cop='police', officer='police pilot', fireman='firefighter', worker='builder', workman='worker', businessman='suit', banker='suit', lawyer='suit', politician='suit', scientist='laboratory', guard='guard security', gentleman='suit', child='boy girl', kid='child', army='soldier', soldier='soldier', hospital='doctor nurse', engineer='worker',
    talking='talk', speaking='talk', walking='walk', running='run', sitting='sit', standing='idle neutral', stands='idle', waiting='waiting', knocking='knock', reading='newspaper documents', phone='cell_phone', telephone='cell_phone', writing='note work_table', working='work', typing='work_table', clapping='claphands', applause='claphands', waving='wave', laughing='laugh', listening='listen', dancing='dancing', crouching='crouch', kneeling='crouch', turning='turn', drinking='drink', nervous='nervous', limping='injured', limp='injured', drunk='drunk', opening='try_door', open='try_door', photographer='take_picture', camera='take_picture', angry='angry', sad='sad', chair='chair', desk='table', nod='accept', nodding='accept', shaking='deny', thinking='thoughtful', cold='shake_arms', tired='yawn',
    worried='nervous stressed', worry='nervous', scared='nervous', afraid='nervous', frightened='nervous', fear='nervous', panic='nervous stressed', anxious='nervous', stressed='nervous', surprised='excited nervous', shocked='nervous', shock='nervous', happy='laugh cheer', crying='sad', proud='self', confident='self', bored='waiting yawn', impatient='waiting shake_leg', unsteady='drunk', balance='drunk', balancing='drunk', stumbling='drunk', wounded='injured', hurt='injured bruised', radio='cell_phone headphones', headset='headphones', microphone='cell_phone', wind='shake_arms', smoking='drinking', sneaking='walk_slow crouch', creeping='walk_slow crouch', hiding='crouch', bending='crouch', looking='look_around', marching='walk_self', hurrying='walk_fast', fleeing='run_fast', escaping='run_fast', shouting='talk_angry', arguing='talk_angry', explaining='presentation', showing='presentation', speech='presentation', greeting='wave', goodbye='wave', searching='look_around documents_check', watching='look_around', counting='documents', letter='documents newspaper', money='documents', map='documents', briefcase='hold_bag', suitcase='hold_bag', cart='trolley', locked='try_door', driving='sit_table', steering='sit_table', cooking='work_table', cleaning='work_table dust', repairing='work', digging='work_mid', building='work', photo='take_picture', sleeping='chair_breathe', resting='relaxed')
WOMEN = set('stewardess hostess secretary waitress nurse maid actress housewife widow wife mother queen princess lady'.split())
def _forms(w):
    """A word and what it is without its ending: crouches, crouching and crouched are all crouch."""
    out = [w]
    for e in ('s', 'es', 'd', 'ed', 'ing'):
        q = w[:-len(e)]
        if w.endswith(e) and len(q) > 2: out += [q] + ([q + 'e'] + [q[:-1]] * (q[-1] == q[-2] and len(q) > 3) if e == 'ing' else [])
    return out
for w in list(LIKE): [LIKE.setdefault(q, LIKE[w]) for q in _forms(w)[1:]]
def does(k):
    """What somebody does in a movement and for how long. All of them were measured once: "takes" in rocketbox.json."""
    t, far = BOOK['takes'][k]; n = k[2:]; how = 'sits down' if 'sit_down' in n else 'gets up' if 'stand_up' in n or n == 'crouch_out' else 'crouches down' if n == 'crouch_in' else 'crouches' if 'crouch' in n else 'sits' if n.startswith('sit_') else 'runs' if n.startswith('run') else 'walks' if far > 1 or 'walk' in n else 'stands'
    return '%s, %s s%s' % (how, '%.0f' % t if t >= 9.5 else '%.1f' % t, ', %.1f m a second' % (far / t) if far > 1 else '')
def unknown(kind, words):
    """The words nobody and nothing in the library is called. What find gives for them is the nearest it knows."""
    T = ' '.join(k.replace('_', ' ') + ' ' + v[2] for k, v in BOOK['people'].items()).lower() if kind == 'person' else ' '.join(BOOK['movements']).replace('_', ' ')
    return [w for w in re.findall(r'[a-z]+', words.lower()) if len(w) > 2 and w not in ('the', 'with', 'and', 'his', 'her', 'who', 'for', 'she', 'man', 'men', 'woman', 'women', 'person', 'somebody', 'someone', 'old', 'young') and not any(re.search(r'\b' + q, T) for q in _forms(w))]
def find(kind, words, most=40):
    """The best matches for some words, and how many more there are."""
    W = [w for w in re.findall(r'[a-z0-9]+', words.lower()) if w not in ('a', 'an', 'the', 'of', 'with', 'and', 'in', 'on', 'at', 'his', 'her')]; out = []
    if not W: raise ValueError('Say what to look for, for example: get "<film folder>" person find "man in a dark suit"')
    if kind == 'person':
        want = 'w' if set(W) & WOMEN else 'm' if any(w.endswith('man') and not w.endswith('woman') and len(w) > 3 for w in W) else ''
        for k, (f, t, d) in BOOK['people'].items():
            T = (k.replace('_', ' ') + ' ' + d).lower(); hit = lambda q: bool(re.search(r'\b%s(s|es)?\b' % re.escape(q), T)); s = sum(max([2. * hit(v) for v in _forms(w)] + [1.2 * hit(q) for v in _forms(w) for q in LIKE.get(v, '').split()]) for w in W)
            if s: out.append((s + 2. * (want == ('w' if 'female' in k else 'm')), k, d))
    else:
        sex = 'f' if set(W) & {'woman', 'female', 'girl', 'she', 'her'} else 'm' if set(W) & {'man', 'male', 'boy', 'he'} else ''; W = [w for w in W if w not in ('woman', 'female', 'girl', 'she', 'man', 'male', 'boy', 'he')]
        for k in BOOK['movements']:
            if sex and k[0] != sex: continue
            has = lambda q: '_' + q in '_' + k; s = sum(max([2. * has(v) + k[2:].startswith(v) for v in _forms(w)] + [1.5 * has(q) + k[2:].startswith(q) for v in _forms(w) for q in LIKE.get(v, '').split()]) for w in W)
            if s or not W: out.append((s, k, ('a woman ' if k[0] == 'f' else 'a man ') + does(k)))
    out.sort(key=lambda q: (-q[0], q[1] if kind == 'person' else q[1][2:], q[1])); return [(k, d) for s, k, d in out[:most]], max(0, len(out) - most)
def credit(root):
    p = os.path.join(root, 'models', 'from Microsoft Rocketbox.txt')
    if not os.path.isfile(p):
        from fetch import _get
        os.makedirs(os.path.dirname(p), exist_ok=True); L = _get(RAW + 'LICENSE.md').decode('utf-8', 'replace'); open(p, 'w', encoding='utf-8').write('People and movements in this folder that come from https://github.com/microsoft/Microsoft-Rocketbox\n\n' + L)
def movement(root, name, say=print):
    from fetch import _get
    if name not in BOOK['movements']: raise ValueError('There is no movement "%s". Look with: get "<film folder>" movement find "%s"' % (name, name.replace('_', ' ')))
    to = os.path.join(root, 'models', name + '.fbx')
    if os.path.isfile(to): return 0
    os.makedirs(os.path.dirname(to), exist_ok=True); _get(RAW + 'Assets/' + BOOK['movements'][name].replace(' ', '%20'), to + '.part'); os.replace(to + '.part', to); credit(root); return os.path.getsize(to) / 1e6
def _tga(p):
    """An uncompressed TGA as an array, bottom row first, red green blue (alpha), 0 to 1."""
    b = open(p, 'rb').read(); w, h, d = b[12] + 256 * b[13], b[14] + 256 * b[15], b[16] // 8
    if b[2] != 2: raise ValueError('unexpected picture')
    a = np.frombuffer(b, np.uint8, w * h * d, 18 + b[0]).reshape(h, w, d); a = a[..., [2, 1, 0, 3][:d]]; return (a[::-1] if b[17] & 32 else a).astype(np.float32) / 255
def _save(a, name, folder, res, kind='JPEG'):
    k = max(1, a.shape[1] // res); a = a[:a.shape[0] // k * k, :a.shape[1] // k * k].reshape(a.shape[0] // k, k, a.shape[1] // k, k, -1).mean((1, 3)) if k > 1 else a; h, w, d = a.shape; im = bpy.data.images.new(name, w, h, alpha=d == 4); q = np.ones((h, w, 4), np.float32); q[..., :d] = a; im.pixels.foreach_set(q.ravel()); im.file_format = kind; p = os.path.join(folder, name + ('.jpg' if kind == 'JPEG' else '.png')); im.filepath_raw = p; im.save(quality=93) if kind == 'JPEG' else im.save(); bpy.data.images.remove(im); return p
def _hue(a):
    m, n = a[..., :3].max(-1), a[..., :3].min(-1); d = np.maximum(m - n, 1e-5); r, g, b = a[..., 0], a[..., 1], a[..., 2]; h = np.where(m == r, ((g - b) / d) % 6, np.where(m == g, (b - r) / d + 2, (r - g) / d + 4)) * 60; return h, d / np.maximum(m, 1e-5), m
def _tone(a): s = a[..., :3].sum(-1, keepdims=True) + 1e-4; return a[..., :2] / s
def _texels(me, faces, shape):
    """The pixels under some faces, a few in each."""
    uv = me.uv_layers[0].data; out = []
    for f in faces:
        c = np.array([tuple(uv[l].uv) for l in f.loop_indices])
        for w in ((1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)): q = np.array((list(w) + [1] * len(c))[:len(c)], float); out.append((c * q[:, None]).sum(0) / q.sum())
    q = np.array(out) % 1.; return (q[:, 1] * (shape[0] - 1)).astype(int), (q[:, 0] * (shape[1] - 1)).astype(int)
def _white(a, ref, light, wide):
    """Skin becomes chalk white and keeps its shading. ref is the colour of this person's own skin."""
    h, s, v = _hue(a); d = np.linalg.norm(_tone(a) - _tone(np.array(ref)[None]), axis=-1); k = np.clip((wide * 1.7 - d) / (wide * .7), 0, 1) * np.clip((v - light * .28) / (light * .2), 0, 1); L = (a[..., :3] * [.3, .59, .11]).sum(-1); t = np.clip(L / light, 0, 1.18) ** .85 * .80; to = np.clip(np.stack([t * 1.012, t, t * .985], -1), 0, .95); return a[..., :3] * (1 - k[..., None]) + to * k[..., None]
def _ears(d, c, light):
    """Ears are painted red inside and behind, as if light shone through them. On white skin that looks like blood. All heads in the library are laid out alike."""
    h, w = c.shape[:2]; v, u = np.mgrid[0:h, 0:w]; H, S, V = _hue(c); H = (H + 180) % 360 - 180; lo = min(.42, light)
    k = np.clip((1.25 - ((np.abs(u / w - .5) - .275) / .062) ** 2 - ((v / h - .655) / .10) ** 2) / .35, 0, 1) * np.clip((25 - H) / 6, 0, 1) * np.clip((H + 9) / 5, 0, 1) * np.clip((S - .38) / .12, 0, 1) * np.clip((V - .45 * lo) / (.2 * lo), 0, 1)      # red like blood, and not a scarf or dark hair
    r = max(1, round(h / 680)); k = np.clip(_box(k, r) * 1.5 - .25, 0, 1); g = (np.clip(_box(V, 1) / (light * 1.2), 0, 1.1) ** .85 * .80)[..., None]
    return d * (1 - k[..., None]) + g * k[..., None]
def _box(a, r):
    a = np.pad(a, ((r + 1, r), (r + 1, r)), mode='edge'); c = a.cumsum(0).cumsum(1); n = 2 * r + 1; return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / n ** 2
def _hair(c):
    """Where light hair is in the picture of a head, 0 to 1. Its colour can be the same as skin, but it has strands and skin is smooth. All heads in the library are laid out alike. None when the hair is dark or there isn't any."""
    h, w = c.shape[:2]; r = lambda q: max(1, round(q * h / 2048)); L = (c[..., :3] * [.3, .59, .11]).sum(-1).astype(np.float64); on = (c[..., :3].max(-1) > .03).astype(np.float64); B = lambda a, q: _box(a * on, r(q)) / np.maximum(_box(on, r(q)), 1e-3)
    hi = L - B(L, 7); m = np.clip((np.sqrt(np.maximum(0, B(hi * hi, 18))) / (B(L, 18) + .06) - .045) / .03, 0, 1) * on; v, u = np.mgrid[0:h, 0:w]; u = u / w; v = v / h
    out = (((u - .5) / .18) ** 2 + ((v - .66) / .15) ** 2 < 1) | (((np.abs(u - .5) - .275) / .05) ** 2 + ((v - .655) / .085) ** 2 < 1) | ((v > .36) & (v < .47)) | ((u < .165) & (v < .39)) | ((u < .36) & (v < .155)) | ((np.abs(u - .5) < .26) & (v > .13 + .64 * np.abs(u - .5)) & (v < .47))      # face, ears, neck, eyeball, mouth, and a chain round the neck
    m = np.where(out, 0, m); f = B(m, 48) * ~out * on; z = (f > .3) & (m > .5); skin = np.median(L[int(.50 * h):int(.58 * h), int(.36 * w):int(.42 * w)])
    return np.clip((f - .05) / .10, 0, 1) if (f > .3).mean() > .1 and np.median(L[z]) > .42 * skin else None
def _bare(o, col, ref, what):
    """Which faces of a body are bare skin: 0 cloth, 1 skin. By colour alone a pink shirt or a beige suit would turn white too, so what says where to look: a arms, l legs (L with shorts or a skirt of nearly the same colour), f feet (F with trousers like that), n the neckline, g gloves, s sleeves of nearly the same colour, c a bit of arm that shows in a cuff, h light hair. Somebody looked at all of them once: "bare" in rocketbox.json."""
    me = o.data; nf = len(me.polygons); G = {i: q.name.split(':')[-1] for i, q in enumerate(o.vertex_groups)}; uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) % 1.; C = np.zeros((nf, 3)); part = [''] * nf; mat = [''] * nf; near = {}; own = list(range(nf)); seam = {}
    def top_(i):
        while own[i] != i: own[i] = own[own[i]]; i = own[i]
        return i
    top = [max(((w.weight, G[w.group]) for w in v.groups), default=(0, ''))[1] for v in me.vertices]; X = np.array([tuple(f.center) for f in me.polygons])
    for f in me.polygons:
        n = o.material_slots[f.material_index].material; n = n.name if n else ''; mat[f.index] = n; q = [top[i] for i in f.vertices]; part[f.index] = max(set(q), key=q.count)
        if n in col: c = uv[list(f.loop_indices)]; m = c.mean(0); a = col[n]; C[f.index] = np.median([a[int(y * (a.shape[0] - 1)), int(x * (a.shape[1] - 1)), :3] for x, y in [m] + [m * .5 + k * .5 for k in c]], 0)
        for e in f.edge_keys: near.setdefault(e, []).append(f.index)
        w = {me.loops[l].vertex_index: uv[l] for l in f.loop_indices}
        for e in f.edge_keys:      # faces that lie next to each other in the picture too belong to one piece of it
            k = (w[e[0]], w[e[1]]); o_ = seam.setdefault(e, (f.index, k))
            if o_[0] != f.index and max(np.abs(o_[1][0] - k[0]).max(), np.abs(o_[1][1] - k[1]).max()) < 1e-4: own[top_(f.index)] = top_(o_[0])
    L = (C * [.3, .59, .11]).sum(1); T = _tone(C); on = np.zeros(nf, bool); body = [i for i in range(nf) if mat[i] in col and 'head' not in mat[i]]
    def like(F, c, wide, a=.45, b=1.9): F = np.array(F, int); l = max(1e-3, float((c * [.3, .59, .11]).sum())); return F[(np.linalg.norm(T[F] - _tone(c[None])[0], axis=1) < wide) & (L[F] > a * l) & (L[F] < b * l)] if len(F) else F
    def grow(F, c, wide, ok):
        good = np.zeros(nf, bool); good[like([i for i in body if ok(i)], c, wide)] = True; F = list(F)
        while F:
            for e in me.polygons[F.pop()].edge_keys:
                for j in near[e]:
                    if good[j] and not on[j]: on[j] = True; F.append(j)
    mid = lambda F, c: np.median(C[F], 0) if len(F) else c; tall = X[:, 2].max() - X[:, 2].min()
    for q in ('Left', 'Right'):
        H = [i for i in body if part[i].startswith(q + 'Hand')]; W = X[[i for i in range(nf) if part[i] == q + 'Hand']].mean(0) if q + 'Hand' in part else X[0]; low = [i for i in body if part[i] == q + 'ForeArm']; far = {i: float(np.linalg.norm(X[i] - W)) for i in low}; size = max(far.values(), default=1.)
        if 'g' not in what: c = mid(H, ref); n_ = {}; [n_.setdefault(top_(i), []).append(part[i].startswith(q + 'Hand')) for i in body]; piece = {k for k, w in n_.items() if np.mean(w) > .5}; F = like([i for i in H if top_(i) in piece], c, .085, .3, 2.6); on[F] = True; 's' in what or grow(F, c, .05, lambda i: i in far and far[i] < size * .45)
        if 'a' in what: A = like([i for i in low if far[i] < size * .75], ref, .10, .35, 2.2); c = mid(A, ref); on[like(low + [i for i in body if part[i] == q + 'Arm'], c, .05, .4, 2.)] = True; grow(np.nonzero(on)[0], c, .05, lambda i: part[i].startswith((q + 'Shoulder', 'Spine', 'Neck')) and 'n' in what)
        if 'c' in what:
            for i in low + [i for i in body if part[i] == q + 'Arm' and np.linalg.norm(X[i] - W) < size * 1.25]:
                if on[i]: continue
                a = col[mat[i]]; c = np.array([uv[l] for l in me.polygons[i].loop_indices]); c = np.array([sum(k * w for k, w in zip(c, g)) / sum(g[:len(c)]) for g in ((1, 1, 1, 1), (3, 1, 1, 1), (1, 3, 1, 1), (1, 1, 3, 1), (9, 1, 1, 1), (1, 9, 1, 1), (1, 1, 9, 1), (4, 4, 1, 1), (1, 4, 4, 1), (4, 1, 4, 1))]); c = a[(c[:, 1] * (a.shape[0] - 1)).astype(int), (c[:, 0] * (a.shape[1] - 1)).astype(int), :3]
                on[i] = bool(((np.linalg.norm(_tone(c) - _tone(ref[None])[0], axis=1) < .09) & ((c * [.3, .59, .11]).sum(1) > .35 * float((ref * [.3, .59, .11]).sum())) & (c[:, 0] - c[:, 2] > .12)).any())
        S = [i for i in body if part[i] in (q + 'UpLeg', q + 'Leg', q + 'Foot', q + 'ToeBase')]
        if 'l' in what.lower(): K = [i for i in S if part[i] == q + 'Leg']; c = mid(like(K, ref, .085, .45, 1.8), ref); K = like(K, c, .035, .7, 1.6) if 'L' in what else like(S, c, .042, .45, 1.9); on[K] = True; legs = set(S); grow(K, c, .04 if 'L' in what else .085, lambda i: i in legs)
        if 'f' in what.lower(): on[like([i for i in S if part[i].endswith(('Foot', 'ToeBase')) or 'f' in what and X[i, 2] < X[:, 2].min() + .08 * tall], ref, .085, .5, 1.8)] = True
    if 'n' in what: N = [i for i in range(nf) if 'head' in mat[i] and part[i] == 'Neck']; N = like(N, ref, .10, .4, 1.9); c = mid(N, ref); up = X[N].mean(0) if len(N) else None; F = [i for i in range(nf) if 'head' in mat[i]]; grow(F, c, .06, lambda i: part[i].startswith(('Spine', 'Neck', 'LeftShoulder', 'RightShoulder', 'LeftArm', 'RightArm')) and (up is None or np.linalg.norm(X[i] - up) < .19 * tall)); [on.__setitem__(like([i for i in body if part[i].startswith(('Spine', 'Neck', 'LeftShoulder', 'RightShoulder')) and up is not None and np.linalg.norm(X[i] - up) < .13 * tall], c, .045), True)]
    return on
def _under(o, on, slot, shape):
    """The part of a picture that lies under some faces, with a small edge around it."""
    h, w = shape[0] // 2, shape[1] // 2; M = np.zeros((h, w), np.float32); uv = o.data.uv_layers[0].data
    for f in o.data.polygons:
        if f.material_index != slot or not on[f.index]: continue
        c = np.array([tuple(uv[l].uv) for l in f.loop_indices]) % 1. * (w - 1, h - 1)
        for i in range(1, len(c) - 1):
            a, b, d = c[0], c[i], c[i + 1]; x0, y0 = np.maximum(0, np.floor(np.minimum(np.minimum(a, b), d)).astype(int)); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), d)).astype(int) + 1; k = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
            if abs(k) < 1e-6: continue
            y, x = np.mgrid[y0:min(h, y1), x0:min(w, x1)]; q = ((x - a[0]) * (d[1] - a[1]) - (y - a[1]) * (d[0] - a[0])) / k; r = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / k; M[y0:min(h, y1), x0:min(w, x1)][(q >= -.02) & (r >= -.02) & (q + r <= 1.02)] = 1
    return np.clip(_box(M, 2) * 12, 0, 1).repeat(2, 0).repeat(2, 1)
def person(root, name, res=None, skin='white', say=print):
    from fetch import _get
    if name not in BOOK['people']: raise ValueError('There is no person "%s". Look with: get "<film folder>" person find "man in a dark suit"' % name)
    to = os.path.join(root, 'models', name + '.glb'); note = os.path.join(root, 'models', 'sizes.json'); had = json.load(open(note, encoding='utf-8')) if os.path.isfile(note) else {}
    if os.path.isfile(to) and (res is None or had.get(name, 2048) == res): return 0
    res = res or 2048; fbx, tex, what = BOOK['people'][name]; base = fbx.rsplit('/', 2)[0]; os.makedirs(os.path.dirname(to), exist_ok=True); tmp = tempfile.mkdtemp(prefix='person ')
    try:
        J = [(RAW + 'Assets/' + fbx, os.path.join(tmp, 'body.fbx'))] + [(RAW + 'Assets/%s/Textures/%s' % (base, t.replace(' ', '%20')), os.path.join(tmp, t)) for t in tex if 'wr' not in t]
        with ThreadPoolExecutor(4) as P: list(P.map(lambda j: _get(j[0], j[1]), J))
        _build(tmp, to, name, res, skin); credit(root); had[name] = res; json.dump(had, open(note, 'w', encoding='utf-8')); return os.path.getsize(to) / 1e6
    finally: shutil.rmtree(tmp, ignore_errors=True)
def _build(tmp, to, name, res, skin):
    from models import _aside
    with _aside() as A:
        bpy.ops.import_scene.fbx(filepath=os.path.join(tmp, 'body.fbx'), use_anim=False); new = A.new(); arm = next(o for o in new if o.type == 'ARMATURE'); body = [o for o in new if o.type == 'MESH']
        for b in arm.data.bones: k = re.sub(r'^Bip\d+ ', '', b.name); b.name = 'mixamorig:' + BONES.get(k, 'x' + k.replace(' ', ''))
        F = {q.lower(): os.path.join(tmp, q) for q in os.listdir(tmp)}
        def pic(m, *words):
            """The file for one material: the one its own node names, or the nearest."""
            L = [os.path.basename(n.image.filepath.replace('\\', '/')).lower() for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]; L = [q for q in L if any(w in q for w in words)]; q = next((q for q in L if q in F), None)
            if not q: k = m.name.lower().split('.')[0]; q = next((q for q in F if q.startswith(k) and any(w in q for w in words)), None)
            return F.get(q)
        mats = {s.material for o in body for s in o.material_slots if s.material}; col = {m.name: _tga(p) for m in mats if (p := pic(m, 'color'))}; ref = None
        for o in body:      # this person's own skin: the cheeks and the nose
            me = o.data; g = {i for i, q in enumerate(o.vertex_groups) if q.name.endswith(('xRCheek', 'xLCheek', 'xMNose'))}; on = {v.index for v in me.vertices if sum(w.weight for w in v.groups if w.group in g) > .25}; fc = [f for f in me.polygons if all(i in on for i in f.vertices)]
            for j, s in enumerate(o.material_slots):
                fs = [f for f in fc if f.material_index == j]
                if s.material and s.material.name in col and len(fs) > 6:
                    a = col[s.material.name]; y, x = _texels(me, fs, a.shape); c = np.median(a[y, x, :3], 0); h, sa, v = (float(q) for q in _hue(c[None])); ref = (c, float((c * [.3, .59, .11]).sum())) if 3 < h < 48 and .14 < sa < .8 and v > .15 else ref
        solid = {k: v for k, v in col.items() if v.shape[2] == 3 or v[..., 3].min() >= .9}; what = BOOK['bare'].get(name, ''); bare = {o: _bare(o, solid, ref[0], what) for o in body} if ref and skin == 'white' else {}
        for m in mats:
            t = m.node_tree; c = col.get(m.name); p = pic(m, 'normal'); t.nodes.clear(); o = t.nodes.new('ShaderNodeOutputMaterial'); b = t.nodes.new('ShaderNodeBsdfPrincipled'); t.links.new(b.outputs[0], o.inputs[0]); b.inputs['Roughness'].default_value = .72; b.inputs['Specular IOR Level'].default_value = .35
            if c is not None:
                clear = c.shape[2] == 4 and c[..., 3].min() < .9; d = c.copy() if clear else c[..., :3].copy()
                if ref and skin == 'white' and not clear:
                    if 'head' in m.name:
                        d[..., :3] = _white(c, ref[0], ref[1], .052); a, z = (int(c.shape[0] * k) for k in (.17, .46)); q = _hair(c) if 'h' in what else None; q = 1. if q is None else 1 - q[..., None]
                        if 'n' in what: d[a:z, :, :3] = _white(c[a:z], ref[0], ref[1], .10)      # a bare neck is darker towards the chest
                    else: d[..., :3] = _white(c, ref[0], ref[1], .11); q = np.max([_under(o, bare[o], j, c.shape) for o in body for j, s in enumerate(o.material_slots) if s.material == m], 0)[..., None]
                    d[..., :3] = d[..., :3] * q + c[..., :3] * (1 - q)
                    if 'head' in m.name: d[..., :3] = _ears(d[..., :3], c, ref[1])
                i = t.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(_save(d, name + ' ' + m.name, tmp, res if not clear else min(res, 1024), 'PNG' if clear else 'JPEG')); t.links.new(i.outputs[0], b.inputs['Base Color'])
                if clear: t.links.new(i.outputs[1], b.inputs['Alpha'])
            if p: n = _tga(p)[..., :3]; i = t.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(_save(n, name + ' ' + m.name + ' bumps', tmp, res)); i.image.colorspace_settings.name = 'Non-Color'; k = t.nodes.new('ShaderNodeNormalMap'); t.links.new(i.outputs[0], k.inputs[1]); t.links.new(k.outputs[0], b.inputs['Normal'])
        for o in body: _rounder(o)
        for o in A.s.objects: o.select_set(o in body or o == arm)
        A.s.view_layers[0].objects.active = arm; bpy.ops.export_scene.gltf(filepath=to, export_format='GLB', use_selection=True, export_animations=False, export_image_format='AUTO', export_yup=True, export_skins=True, export_def_bones=False)
def _rounder(o):
    """Four times the faces, so the outline has no corners."""
    import bmesh; me = o.data; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=.7, angle_shape_threshold=.7, cmp_seam=True, cmp_uvs=True, cmp_materials=True); bm.to_mesh(me); bm.free()
    if me.has_custom_normals: me.normals_split_custom_set([(0, 0, 0)] * len(me.loops))
    k = o.modifiers.new('round', 'SUBSURF'); k.levels = k.render_levels = 1; k.boundary_smooth = 'PRESERVE_CORNERS'; o.modifiers.move(o.modifiers.find('round'), 0); arm = [m for m in o.modifiers if m.type == 'ARMATURE']; [setattr(m, 'show_viewport', False) for m in arm]; dg = bpy.context.evaluated_depsgraph_get(); new = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.remove(o.modifiers['round']); [setattr(m, 'show_viewport', True) for m in arm]; o.data = new; new.polygons.foreach_set('use_smooth', [True] * len(new.polygons))
