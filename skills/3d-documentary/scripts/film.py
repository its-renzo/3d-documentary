"""One program for the whole film. It runs inside Blender, so nothing else has to be installed.

    blender -b -q --factory-startup -P film.py -- <command> <film folder> [options]

setup                      what this machine has, what is missing        --voice  fetch the narrator (about 230 MB)
new    <folder>            an empty film to fill in
get    <folder> model find "wooden chair"      real models, surfaces and skies from Poly Haven, free for anything. find looks, without find it fetches
                           get <folder> model ArmChair_01,desk_lamp    get <folder> surface red_brick_03    get <folder> sky kloofendal_48d_partly_cloudy_puresky    --size 1k|2k|4k
                           get <folder> person find "prison guard"     get <folder> movement find "man knocks on a door"     people with a skeleton and what they do, from Microsoft Rocketbox, free for anything
voice  <folder>            read the narration, write down when each word is said. Stops if a line has fewer than two sources    --anyway
look   <folder>            quick pictures of every shot and a list of mistakes   --shots a,b   --at 40,120   --big
                           --steps  each shot in twelve pictures, to see how people move. Use it with --shots
                           --plan  every shot from straight above: camera, people, furniture. Takes seconds
                           --full  one frame of every shot exactly as the film will have it, caption included. The last look before render
render <folder>            the real frames. Stops and carries on where it left off    --quality fast|standard|best   --shots a,b   --fresh
check  <folder>            flicker, black frames, jumps, hands, timing
finish <folder>            sound, captions, MP4"""
import bpy, sys, os, json, time, math, shutil, hashlib, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
VERSION = '1.0'
SLOWER = .85, 1.2      # what two whole films really took, against this estimate, with room on both sides
def say(*a): print(*a, flush=True)
def stop(msg): say('STOPPED:', msg); sys.stdout.flush(); os._exit(1)
def opt(a, name, default=None):
    if name not in a: return default
    i = a.index(name); return a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith('--') else True
def film_json(root):
    p = os.path.join(root, 'film.json')
    if not os.path.isfile(p): stop('There is no film.json in ' + root)
    try: return json.load(open(p, encoding='utf-8'))
    except ValueError as e: stop('film.json is not valid JSON: %s' % e)

# ------------------------------------------------------------------ setup
def setup(a):
    import voice; v = bpy.app.version; ok = v >= (5, 2, 0); say('Blender %d.%d.%d %s' % (*v, 'is fine' if ok else 'is too old. Get 5.2 or newer from blender.org')); import render; d = render.device(); say('Graphics card:', d if d != 'CPU' else 'none found. It will still work, but plan on many hours')
    free = shutil.disk_usage(os.path.expanduser('~')).free / 1e9; say('Free disk space: %.0f GB%s' % (free, '' if free > 6 else '. A film needs about 5 GB while it renders'))
    if opt(a, '--voice'): fetch_voice()
    say('Narrator:', 'Kokoro is installed. Voices: ' + ', '.join('%s (%s)' % q for q in voice.VOICES.items()) if voice.has_kokoro() else 'not installed. Ask the person first, then run setup --voice (about 230 MB, free). Without it the film uses the voice built into this computer, which sounds robotic')
    if ok and d != 'CPU' or opt(a, '--time'): say('A 30-second film should take about %s on this machine' % speed())
    say('READY' if ok else 'NOT READY')
def speed():
    """Render a small known scene and scale it up."""
    import kit, render; from kit import stage, room, desk, lamp, shot, lay_out, FILM, Person, soft; FILM['frames'] = 24; stage('speed'); room(); desk((0, 0, 0)); lamp('desk', (-.5, 0, .76)); Person('a', at=(0, .6), face=180).sit(hands='desk'); soft((0, -1.6, 2), (0, 0, 1), 1, power=60); s = shot('speed', 1, (1.4, -1.7, 1.6), (0, .2, 1), lens=35); lay_out(); import tempfile; t = tempfile.mkdtemp(); [render.still(s, f, os.path.join(t, 'x.png'), 'standard') for f in (1, 2)]; q = time.time(); [render.still(s, f, os.path.join(t, 'x.png'), 'standard') for f in (3, 4, 5)]; q = (time.time() - q) / 3 * 1.25; shutil.rmtree(t); m = q * 720 / 60; return '%d to %d minutes (standard) or %d to %d (fast)' % (m * .9, m * 1.8 + 1, m * .45, m * .9 + 1)
def fetch_voice():
    import voice, subprocess, urllib.request; py = os.path.join(voice.HOME, 'python'); vo = os.path.join(voice.HOME, 'voice'); [os.makedirs(p, exist_ok=True) for p in (py, vo)]; exe = sys.executable if 'python' in os.path.basename(sys.executable).lower() else next((os.path.join(sys.prefix, *p) for p in (('bin', 'python%d.%d' % sys.version_info[:2]), ('bin', 'python.exe'), ('python.exe',), ('bin', 'python3')) if os.path.isfile(os.path.join(sys.prefix, *p))), None)
    if not exe: stop("Could not find Blender's own Python in " + sys.prefix)
    say('Fetching the small add-on that runs the voice (about 35 MB)'); r = subprocess.run([exe, '-m', 'pip', '--version'], capture_output=True)
    if r.returncode: subprocess.run([exe, '-m', 'ensurepip', '--user'], check=True)
    r = subprocess.run([exe, '-m', 'pip', 'install', '--no-deps', '--upgrade', '--only-binary', ':all:', '--disable-pip-version-check', '--target', py, *voice.ADDON], capture_output=True, text=True, errors='replace')
    if r.returncode: stop('The add-on could not be installed:\n' + r.stderr[-900:])
    for f, what in voice.FILES.items():
        p = os.path.join(vo, f)
        if os.path.isfile(p): continue
        say('Fetching %s (%s)' % (f, what)); q = urllib.request.Request(voice.MODEL + f, headers={'User-Agent': '3d-documentary/' + VERSION})
        with urllib.request.urlopen(q) as r, open(p + '.part', 'wb') as o:
            mark = hashlib.sha256()
            while b := r.read(1 << 20): o.write(b); mark.update(b)
        if mark.hexdigest() != voice.SUMS[f]: os.remove(p + '.part'); stop('The download of %s did not arrive whole. Run it again.' % f)
        os.replace(p + '.part', p)
    try: import importlib; importlib.invalidate_caches(); x, r, T = voice.kokoro_say(['The', 'narrator', 'is', 'ready.'], 'am_michael', 1., 'en-us'); assert len(x) > r / 2 and len(T) == 4, 'no sound came out'
    except Exception as e: stop('The narrator is installed but could not speak (%s: %s). Run setup --voice once more. If it still fails, set "voice": "computer" in film.json.' % (type(e).__name__, e))
    say('The narrator works. It is in', voice.HOME)

# ------------------------------------------------------------------ the film
def new(root, a):
    os.makedirs(root, exist_ok=True); p = os.path.join(root, 'film.json')
    if os.path.exists(p): stop('There is already a film in ' + root)
    json.dump(dict(title='', asked='', narration=['One sentence per line.', '[0.5]', 'A number in brackets is a pause in seconds.'], voice='', pace=1.0, tail=2.4, say_as={}, captions=True, quality='standard', plan=[dict(shot='', words='', see='', camera='', moves='', light='', why='')], sources=[dict(line='The words of the narration this backs', by='Who says it: a newspaper and its date, an agency, a museum', url='', words='What it says there')], invented=['What the film shows that no source describes.']), open(p, 'w', encoding='utf-8'), indent=2)
    open(os.path.join(root, 'scene.py'), 'w').write('from kit import *\n\n# One stage() per place. Build it, light it, put people in it, then its shots.\n'); say('Made', root)
def backed(f):
    """Every sentence of the narration needs two different sources in film.json. Returns the sentences that lack them, and the sources that fit no sentence.
    Two pages of one site are one source. Two newspapers in one archive are two, if each has its name and date in "by"."""
    import re; from urllib.parse import urlparse
    def low(s): return re.findall(r'[a-z0-9]+', re.sub(r"['\u2018\u2019]", '', str(s or '').lower()))
    lines = [l for l in f.get('narration', []) if not re.fullmatch(r'\s*\[[\d.]+\]\s*', l)]
    said = [q for l in lines for q in re.split(r'(?<=[.!?])["\u201d]?\s+(?=[A-Z0-9"\u201c])', l.strip()) if low(q)]; words = []; of = []
    for i, q in enumerate(said): w = low(q); words += w; of += [i] * len(w)
    def who(e):
        by = str(e.get('by') or ''); host = urlparse(str(e.get('url') or '')).netloc.lower().split('.')
        return re.split(r'[,(:;]|\d', by)[0].strip().lower(), '.'.join(host[-3 if len(host) > 2 and len(host[-1]) == 2 and len(host[-2]) < 5 else -2:]), bool(re.search(r'\d', by))
    def differ(a, b): return a[0] != b[0] and (a[1] != b[1] or not a[1] or (a[2] and b[2]))
    have = [[] for _ in said]; lost = []
    for e in f.get('sources', []):
        if e.get('label'): continue      # for lettering on the picture, see unsourced()
        k = low(e.get('line')); at = next((i for i in range(len(words) - len(k) + 1) if words[i:i + len(k)] == k), None) if k else None
        if at is None: lost.append(str(e.get('line') or e.get('fact') or e.get('by') or 'a source without a "line"')[:80]); continue
        if not who(e)[0] or not low(e.get('words')): lost.append('%s (it needs "by" and "words")' % str(e.get('line'))[:60]); continue
        for i in set(of[at:at + len(k)]):
            if of[at:at + len(k)].count(i) >= min(2, of.count(i)): have[i].append(who(e))
    def fine(h): return any(x[0] == 'nothing new' for x in h) or any(differ(x, y) for x in h for y in h)
    return [(q, sorted({x[0] for x in h})) for q, h in zip(said, have) if not fine(h)], lost
def unsourced(f, labels):
    """Dates and places on the picture are facts too. Which of them have no source, and aren't said by the narrator either."""
    import re; low = lambda s: re.findall(r'[a-z0-9]+', str(s or '').lower()); said = set(low(' '.join(map(str, f.get('narration', []))))); have = {' '.join(low(e.get('label'))) for e in f.get('sources', []) if e.get('label') and low(e.get('by')) and low(e.get('words'))}
    return ['The lettering "%s" has no source. Add {"label": "%s", "by": "...", "words": "...", "url": "..."} to "sources" in film.json.' % (t, t) for t in dict.fromkeys(l[0] for l in labels) if ' '.join(low(t)) not in have and not set(low(t)) <= said]
def get_(root, a):
    """Find or fetch models, surfaces, skies, people and movements."""
    import fetch; q = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--size')]; kind = {'models': 'model', 'surfaces': 'surface', 'texture': 'surface', 'textures': 'surface', 'skies': 'sky', 'hdri': 'sky', 'people': 'person', 'persons': 'person', 'movements': 'movement', 'motion': 'movement'}.get(q[0], q[0]) if q else ''
    if kind in ('person', 'movement') and len(q) > 1: return people_(root, kind, q, a)
    if kind not in fetch.KINDS or len(q) < 2: stop('Say what: get "<film folder>" model find "wooden chair", or get "<film folder>" model ArmChair_01. The kinds are model, surface, sky, person and movement.')
    try:
        if q[1] == 'find':
            R = fetch.find(root, kind, ' '.join(q[2:])); [say('%-44s %-26s %s' % (k, z, t)) for k, t, z, _ in R]; R and not R[0][3] and say('Nothing there is called "%s". These only mention it, so most of them are something else.' % ' '.join(q[2:])); say('%d found at polyhaven.com. Fetch with: get "<film folder>" %s <name>' % (len(R), kind) if R else 'Nothing like that at Poly Haven. Try other words, or build it from the shapes in the kit.'); return
        names = [n for x in q[1:] for n in x.split(',') if n]
        for n, mb, d in fetch.get(root, kind, names, opt(a, '--size') or '2k'): say('GOT  %-40s %s%s' % (n, '%.1f MB' % mb if mb else 'was here already', '   real size %s m' % ' x '.join('%.2f' % (x / 1000) for x in d) if d else ''))
        if kind == 'model': import models, kit; kit.FILM['root'] = root; [say('     %s holds: %s' % (n, ', '.join(sorted(models._unpack(n)['pieces']))[:900])) for n in names if len(models._unpack(n)['pieces']) > 1]
    except (ValueError, ConnectionError) as e: stop(str(e))
def people_(root, kind, q, a):
    import rocketbox as R
    try:
        if q[1] == 'find':
            L, more = R.find(kind, ' '.join(q[2:])); U = R.unknown(kind, ' '.join(q[2:])); [say('%-34s %s' % x) for x in L]; L and U and say('%s in the library is called "%s". These come nearest.' % ('Nobody' if kind == 'person' else 'Nothing', ' '.join(U))); say('%d found in Microsoft Rocketbox%s. Fetch with: get "<film folder>" %s <name>' % (len(L), ', and %d more: add a word' % more if more else '', kind) if L else 'Nobody like that. Try other words: a profession, what they wear, man or woman' if kind == 'person' else 'No movement like that. Try one plain word: walk, run, sit, stand up, talk, listen, knock, door, newspaper, documents, work, wait, turn, crouch, phone, wave'); kind == 'movement' and set(' '.join(q[2:]).lower().replace(',', ' ').split()) & set('give gives giving hand hands handing pass passes take takes taking pick picks fall falls falling jump jumps jumping carry carries carrying point points pointing climb climbs climbing lie lies lying hold holds holding throw throws write writes writing sign signs signing pull pulls push pushes leap leaps dive dives tumble tumbles tumbling float floats floating fly flies swim swims swimming'.split()) and say('Nobody in the library gives, takes, carries, points, climbs or falls. Play a standing, sitting or walking one and add it: touch(), carry(), grip(), bend(), stand_on(), leap(). How: references/models.md, "Things people do that no movement has"'); return
        for n in [n for x in q[1:] for n in x.split(',') if n]: mb = getattr(R, kind)(root, n, **({'res': 1024 if opt(a, '--size') == '1k' else 2048} if opt(a, '--size') and kind == 'person' else {})); say('GOT  %-34s %s' % (n, '%.1f MB' % mb if mb else 'was here already'))
    except (ValueError, ConnectionError) as e: stop(str(e))
def voice_(root, a):
    import voice; f = film_json(root); weak, lost = backed(f)
    for q, h in weak: say('ONE SOURCE' if h else 'NO SOURCE ', '"%s"%s' % (q, '   only ' + h[0] if h else ''))
    for q in lost: say('CHECK      a source for words that are not in the narration: %s' % q)
    if weak and '--anyway' not in a: stop('%s without two sources. Find another and add it to "sources" in film.json, or change the line. If a line only repeats what another one said, add {"line": "...", "by": "nothing new", "words": "why"}. To hear how it sounds first: voice --anyway' % ('1 line' if len(weak) == 1 else '%d lines' % len(weak)))
    if not weak: say('SOURCES    every line has two')
    d = voice.make(root, f); n = len(d['words']); say('NARRATION %.1f seconds of film, %d words, voice %s' % (d['seconds'], n, d['voice'])); line = []
    for w in d['words']:
        line.append('%s %.2f' % (w['word'], w['start']))
        if w['word'][-1] in '.!?"' or len(line) == 10: say('  ' + '   '.join(line)); line = []
    if line: say('  ' + '   '.join(line))
    say('  last word ends %.2f' % d['words'][-1]['end'])
    if d['seconds'] > 40: say('That is long for a short film. 70 to 80 words is about 30 seconds.')
def build(root, silent=False):
    """Run scene.py."""
    bpy.ops.wm.read_factory_settings(use_empty=True); w = os.path.join(root, 'voice', 'words.json'); s = os.path.join(root, 'scene.py')
    if not os.path.isfile(w) and not silent: stop('Make the narration first: voice ' + root)
    if not os.path.isfile(s): stop('There is no scene.py in ' + root)
    d = json.load(open(w)) if os.path.isfile(w) else dict(words=[], frames=240); d['words'] or say('NOTE  there is no narration yet, so this is ten silent seconds: good for trying a place, a model or a movement'); import kit, people, props, outside, models; models.forget(); kit.FILM.update(words=d['words'], frames=d['frames'], root=root, shots=[], sounds=[], labels=[], notes=[], stage=None, col=None); people.CAST.clear(); people.HELD.clear(); props._M.clear(); outside._TREE.clear(); t = time.time(); src = open(s, encoding='utf-8').read(); cwd = os.getcwd(); os.chdir(root)
    try: exec(compile(src, s, 'exec'), {'__name__': 'scene', '__file__': s})
    except Exception as e:
        tb = [q for q in traceback.extract_tb(e.__traceback__)]; mine = [q for q in tb if q.filename == s]; ln = mine[-1].lineno if mine else getattr(e, 'lineno', 0); lines = src.split('\n'); os.chdir(cwd); deep = tb[-1]; stop('scene.py line %s: %s: %s\n    %s%s' % (ln, type(e).__name__, e, lines[ln - 1].strip()[:300] if ln else '', '' if deep.filename == s else '\n    (inside %s line %d)' % (os.path.basename(deep.filename), deep.lineno)))
    os.chdir(cwd)
    try: kit.lay_out()
    except ValueError as e: stop(str(e))
    import render; json.dump(render.plan(), open(os.path.join(work(root), 'plan.json'), 'w')); say('BUILT in %.0f seconds: %d places, %d people, %d shots, %.1f seconds of film' % (time.time() - t, len({x.stage for x in kit.FILM['shots']}), len(people.CAST) + len(models.STAGED), len(kit.FILM['shots']), d['frames'] / 24)); return kit.FILM
def work(root): p = os.path.join(root, 'work'); os.makedirs(p, exist_ok=True); return p
def pick(S, names):
    if not names or names is True: return S
    n = [x.strip() for x in names.split(',')]; bad = [x for x in n if x not in [s.name for s in S]]
    if bad: stop('No shot called %s. There are: %s' % (', '.join(bad), ', '.join(s.name for s in S)))
    return [s for s in S if s.name in n]
def look(root, a):
    F = build(root, True); import render; S = F['shots']; J = film_json(root) if os.path.isfile(os.path.join(root, 'film.json')) else {}
    for s in S: say("SHOT %-12s frames %d-%d  (%.1f to %.1f s)  %s" % (s.name, s.start, s.stop, (s.start - 1) / 24, s.stop / 24, '"' + render.said(s) + '"' if render.said(s) else 'no words'))
    bad, eye = render.inspect(); eye += unsourced(J, F['labels']) if J else []; [say('FIX  ', x) for x in bad]; [say('LOOK ', x) for x in eye]
    if opt(a, '--plan'): import above; say('PICTURE', above.plans(pick(S, opt(a, '--shots')), root), '(from straight above: red is the camera and what it sees, blue is people and the way they face)'); say('%d to fix, %d to look at' % (len(bad), len(eye))); return
    out = os.path.join(root, 'check'); os.makedirs(out, exist_ok=True); [os.remove(os.path.join(out, x)) for x in os.listdir(out) if x.startswith('look') and x.endswith('.jpg')]; tmp = os.path.join(work(root), 'look'); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); P = []; N = []; at = opt(a, '--at'); full = bool(opt(a, '--full')); big = bool(opt(a, '--big')) or full; mine = pick(S, opt(a, '--shots'))
    todo = [(next(s for s in S if s.start <= int(f) <= s.stop), int(f)) for f in at.split(',')] if at else [(s, (s.start + s.stop) // 2) for s in mine] if full else [(s, f) for s in mine for f in ([round(s.start + (s.stop - s.start) * i / 11) for i in range(12)] if opt(a, '--steps') else (s.start, (s.start + s.stop) // 2, s.stop))]
    took = {}
    for s, f in todo: P.append(os.path.join(tmp, '%s %04d.png' % (s.name, f))); N.append('%s %d' % (s.name, f))
    for st in dict.fromkeys(s.stage for s, _ in todo):      # one place at a time, so only one is ever in memory
        render.expose([s for s in S if s.stage == st and any(s is q for q, _ in todo)], tmp)
        for (s, f), p in zip(todo, P):
            if s.stage == st: t = time.time(); render.still(s, f, p, 'standard' if full else 'draft', (1280, 720) if big and not full else None, 40 if big and not full else None); took[s.name] = min(time.time() - t, took.get(s.name, 1e9))
        render.let_go(st)
    cap = lines(F['words'], cuts=[s.start for s in S[1:]]) if J.get('captions', True) else []      # draw the lettering, so a caption on something bright shows up here
    for (s, f), p in zip(todo, P):
        t = [(t, (.5, .115), 46, False) for a_, b_, t in cap if round(a_ * 24) + 1 <= f < round(b_ * 24) + 1] + [(l[0], dict([('low left', (.055, .235)), ('top left', (.055, .90)), ('middle', (.5, .5))]).get(l[3], (.055, .235)), 40, l[3] != 'middle') for l in F['labels'] if l[1] <= f < l[2]]
        if t: q = render.read(p); [render.letter(q, *x) for x in t]; render.save(p, q)
    if big: 
        for p, n in zip(P, N): q = os.path.join(out, 'frame %s.jpg' % n.split()[-1]); render.save(q, render.read(p)); say('PICTURE', q)
    else:
        for i in range(0, len(P), 12): q = os.path.join(out, 'look%s.jpg' % ('' if i == 0 else ' %d' % (i // 12 + 1))); render.contact(P[i:i + 12], q, 3, 640, N[i:i + 12]); say('PICTURE', q, '' if at else '(one shot in twelve steps)' if opt(a, '--steps') else '(first, middle and last frame of each shot)')
    if len(took) == len(S) and not at and not full and not opt(a, '--steps') and F['words']:      # time real frames of the quickest, the middle and the slowest shot, and place the others between them by their small pictures
        O = sorted(S, key=lambda x: took[x.name]); three = [O[i] for i in dict.fromkeys((0, len(O) // 2, len(O) - 1))]; real = [render.pace(s, tmp) for s in three]
        m = sum((x.stop - x.start + 1) * float(render.np.interp(took[x.name], [took[s.name] for s in three], real)) for x in S) / 60
        say('Rendering this film here takes about %s minutes at standard, or %s at fast' % tuple('%d to %d' % tuple(max(1, round(m * h * k)) for k in SLOWER) for h in (1, .5)))
    say('%d to fix, %d to look at' % (len(bad), len(eye)))
def picture(src):
    """The scene without comments, sounds, music and lettering. Those are added by `finish`, so changing them must not mean rendering again."""
    import ast
    def quiet(v): return quiet(v.elt) if isinstance(v, ast.ListComp) else all(map(quiet, v.elts)) if isinstance(v, (ast.List, ast.Tuple)) and v.elts else isinstance(v, ast.Call) and getattr(v.func, 'id', '') in ('sound', 'music', 'place_sound', 'label')
    t = ast.parse(src)
    for n in ast.walk(t):
        for k in ('body', 'orelse', 'finalbody'):
            b = getattr(n, k, None)
            if isinstance(b, list) and b: setattr(n, k, [x for x in b if not (isinstance(x, ast.Expr) and quiet(x.value))] or [ast.Pass()])
    return ast.dump(t).encode()
def signature(root):
    h = hashlib.sha256(picture(open(os.path.join(root, 'scene.py'), encoding='utf-8').read()))
    for p in [os.path.join(root, 'voice', 'words.json')] + [os.path.join(HERE, f) for f in sorted(os.listdir(HERE)) if f.endswith('.py') and f not in ('film.py', 'audio.py', 'voice.py', 'above.py', 'fetch.py', 'rocketbox.py')]: h.update(open(p, 'rb').read())
    return h.hexdigest()[:16]
def awake():
    """Stop the computer falling asleep until this render ends. Closing the lid still stops it."""
    try:
        if sys.platform == 'darwin': import subprocess; subprocess.Popen(['caffeinate', '-i', '-w', str(os.getpid())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys.platform == 'win32': import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception: pass
def render_(root, a):
    F = build(root); import render; f = film_json(root); Q = opt(a, '--quality') or f.get('quality') or 'standard'; bad, eye = render.inspect(); [say('FIX  ', x) for x in bad]
    if bad and not opt(a, '--anyway'): stop('%d things to fix before rendering. Use look to see them.' % len(bad))
    only = opt(a, '--shots'); only = [s.name for s in pick(F['shots'], only)] if only else None; awake(); render.shoot(root, Q, only, signature(root), bool(opt(a, '--fresh')))
def check(root, a, quiet=False):
    """Read back what was rendered."""
    import render; w = work(root); pl = os.path.join(w, 'plan.json'); made = [os.path.join(root, 'scene.py'), os.path.join(root, 'voice', 'words.json')]
    if not os.path.isfile(pl) or any(os.path.getmtime(p) > os.path.getmtime(pl) for p in made if os.path.isfile(p)): build(root)      # the sounds or the lettering may have changed
    P = json.load(open(pl)); st = os.path.join(w, 'stats.json'); ST = {int(k): v for k, v in json.load(open(st)).items()} if os.path.isfile(st) else {}; F = P['frames']; bad = []; miss = [f for f in range(1, F + 1) if not os.path.isfile(os.path.join(root, 'frames', '%04d.png' % f))]
    for f in range(1, F + 1):      # frames whose numbers were lost when a render was interrupted
        if f not in ST and f not in miss: L = render.read(os.path.join(root, 'frames', '%04d.png' % f)) @ render.np.float32([.2126, .7152, .0722]); ST[f] = dict(mean=float(L.mean()), low=float(render.np.percentile(L, 50)), high=float(render.np.percentile(L, 98)), dark=float((L < .012).mean()))
    if miss: bad.append('%d frames are not rendered yet: %s' % (len(miss), render.spans(miss)))
    bk = os.path.join(w, 'frames.json'); B = json.load(open(bk)) if os.path.isfile(bk) else {}; sig = signature(root); old = [n for (a_, b_, _, _), n in zip(P['shots'], P['names']) if not str(B.get('%s|%d-%d' % (n, a_, b_)) or '').startswith(sig)]
    if old and not miss: bad.append('The scene changed after these shots were rendered: %s. Run render again. If only some of them changed, render --shots with their names keeps the others.' % ', '.join(old))
    for (a_, b_, _, _), n, busy in zip(P['shots'], P['names'], P['busy']):
        q = {f: ST[f] for f in range(a_, b_ + 1) if f in ST}
        if not q: continue
        r = sorted(v['restless'] for v in q.values() if 'restless' in v); m = r[len(r) // 2] if r else 0; raw = sorted(v.get('raw_restless', 0) for v in q.values()); say("SHOT %-12s brightness %.3f  flicker %.2f (was %.2f before steadying)" % (n, sum(v['mean'] for v in q.values()) / len(q), m, raw[len(raw) // 2])); lim = 6.0 if busy else .85
        if m > lim: bad.append("Shot '%s' flickers (%.2f, should be under %.1f). %s" % (n, m, lim, 'Part of that is the rain, snow or smoke itself. Use less of it, or keep it further from the camera.' if busy else 'Render it again with --quality best, or make its light bigger and softer.'))
        d = [f for f, v in q.items() if v['high'] < .10]; d = [f for f in d if 14 < f < F - 16]
        if len(d) > 6: bad.append("Shot '%s' is nearly black at frames %s." % (n, render.spans(d)))
        j = [f for f, v in q.items() if f > a_ and f - 1 in q and abs(v['mean'] - q[f - 1]['mean']) > .035]
        if j: say("LOOK  shot '%s' jumps in brightness at frame %s. Fine if a light goes on or off there." % (n, render.spans(j)))
        z = [f for f, v in q.items() if v.get('moved', 9) < .02]
        if len(z) > 20: bad.append("Shot '%s' is frozen for %d frames." % (n, len(z)))
    pics = [f for f in [round(1 + (F - 1) * i / 23) for i in range(24)] if f not in miss]
    if pics: q = os.path.join(root, 'check', 'film.jpg'); os.makedirs(os.path.dirname(q), exist_ok=True); render.contact([os.path.join(root, 'frames', '%04d.png' % f) for f in pics], q, 4, 480, pics); say('PICTURE', q, '(24 frames across the whole film)')
    [say('FIX  ', x) for x in bad]; json.dump(dict(problems=bad, when=time.strftime('%Y-%m-%d %H:%M')), open(os.path.join(w, 'check.json'), 'w')); say('CHECK PASSED' if not bad else 'CHECK FAILED: %d to fix' % len(bad)); return bad
WEAK = set('a an the of to in on at by for with from and or but as is was are were has had have he she it they we i his her its their our my that this these those who which be been not no so into over since than then when while after before until if about around between under every each some any one two three four five six seven eight nine ten twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million'.split())
JOIN = set('and but or so because while when until before after where who which that with without from for into through across under inside outside at in on by to as if'.split())
NUMBER = set('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion'.split())
def lines(W, limit=40, cuts=()):
    """Break the narration into captions: even pieces that end where a reader would pause, never across a sentence, never one word alone."""
    import voice; S = [[]]
    for i, w in enumerate(W):
        S[-1].append(w)
        if i + 1 < len(W) and (voice.ends(w['word'], W[i + 1]['word']) or W[i + 1]['start'] - w['end'] > .7): S.append([])
    out = []
    for s in S:
        n = len(s); best = [(0., 0)] + [(1e9, 0)] * n
        for j in range(1, n + 1):
            for i in range(j):
                t = ' '.join(x['word'] for x in s[i:j]); z = s[j - 1]['word']
                if len(t) > limit + 8 and j - i > 1: continue
                c = best[i][0] + 1 + .07 * max(0, len(t) - limit) + 3 * max(0, s[j - 1]['end'] - s[i]['start'] - 2.7) * (j - i > 1) + max(0, 1 - len(t) / limit) ** 2 + max(0, 1.1 - (s[j - 1]['end'] - s[i]['start'])) + sum(.35 for x in s[i:j - 1] if x['word'][-1] in ',;:')
                if n > 1 and (j - i == 1 or len(t) < 9): c += 1.
                if j < n and z[-1] not in ',;:': c += (.35 if s[j]['word'].lower() in JOIN else .75) + (1.2 if z[-1] == '.' or z.lower().strip('"\'“”‘’') in WEAK else 0)
                if j < n and z.lower() in NUMBER and s[j]['word'].lower().strip('.,;:!?') in NUMBER: c += 3.      # two hundred / thousand
                if c < best[j][0]: best[j] = (c, i)
        cut = []; j = n
        while j: i = best[j][1]; cut.insert(0, (s[i]['start'], s[j - 1]['end'], ' '.join(x['word'] for x in s[i:j]))); j = i
        out += cut
    cuts = [(c - 1) / 24 for c in cuts]; out = [(next((c for c in cuts if a <= c <= a + .17), a), b, t) for a, b, t in out]      # a caption goes with the picture it belongs to
    return [(a, min([b + .35] + [q[0] for q in out[i + 1:i + 2]] + [c for c in cuts if b - .15 <= c < b + .35]), t) for i, (a, b, t) in enumerate(out)]
def finish(root, a):
    import render, audio; f = film_json(root); w = work(root); bad = check(root, a); P = json.load(open(os.path.join(w, 'plan.json')))
    if bad and not opt(a, '--anyway'): stop('The film is not finished: fix the points above first.')
    gone = [f for f in range(1, P['frames'] + 1) if not os.path.isfile(os.path.join(root, 'frames', '%04d.png' % f))]
    if gone: stop('%d frames are missing (%s). Run render first, it only makes what is missing.' % (len(gone), render.spans(gone)))
    m = audio.mix(os.path.join(root, 'voice', 'narration.wav'), P, os.path.join(w, 'mix.wav')); say('SOUND %.1f seconds, loudness %.1f, peak %.1f dB' % (m['seconds'], m['loudness'], m['peak'])); F = P['frames']; bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; r = s.render; r.resolution_x, r.resolution_y = f.get('size', [1920, 1080]); r.fps = 24; s.frame_start, s.frame_end = 1, F; s.view_settings.view_transform = 'Standard'; s.view_settings.look = 'None'; ed = s.sequence_editor_create(); fr = os.path.join(root, 'frames'); im = ed.strips.new_image(name='picture', filepath=os.path.join(fr, '0001.png'), channel=1, frame_start=1, fit_method='FIT'); [im.elements.append('%04d.png' % i) for i in range(2, F + 1)]; im.transform.filter = 'AUTO'
    for q, v in ((1, 0.), (10, 1.), (F - 15, 1.), (F, 0.)): im.blend_alpha = v; im.keyframe_insert('blend_alpha', frame=q)
    ed.strips.new_sound(name='sound', filepath=os.path.join(w, 'mix.wav'), channel=2, frame_start=1); font = bpy.data.fonts.load(os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles', 'fonts', 'Inter.woff2')); H = r.resolution_y / 1080
    def text(t, a_, b_, ch, size, loc, ax='CENTER', bold=False):
        x = ed.strips.new_effect(name=t[:40], type='TEXT', channel=ch, frame_start=a_, length=max(2, b_ - a_)); x.text = t; x.font = font; x.font_size = size * H; x.location = loc; x.anchor_x = ax; x.alignment_x = ax; x.anchor_y = 'CENTER'; x.wrap_width = .86; x.use_bold = bold; x.color = (1, 1, .97, 1); x.use_shadow = True; x.shadow_color = (0, 0, 0, 1); x.shadow_offset = .02; x.shadow_blur = .9; x.use_outline = True; x.outline_color = (0, 0, 0, .9); x.outline_width = .07; return x
    n = 0
    if f.get('captions', True):
        for a_, b_, t in lines(P['words'], cuts=[s[0] for s in P['shots'][1:]]): text(t, round(a_ * 24) + 1, round(b_ * 24) + 1, 3, 46, (.5, .115)); n += 1
    for t, a_, b_, pl in P['labels']:
        x = text(t, a_, min(b_, F), 4, 40, dict([('low left', (.055, .235)), ('top left', (.055, .90)), ('middle', (.5, .5))]).get(pl, (.055, .235)), 'CENTER' if pl == 'middle' else 'LEFT', True)
        for q, v in ((a_, 0.), (a_ + 8, 1.), (max(a_ + 9, b_ - 10), 1.), (b_, 0.)): x.blend_alpha = v; x.keyframe_insert('blend_alpha', frame=q)
    name = ''.join(c for c in (f.get('title') or 'Film') if c.isalnum() or c in " -'").strip() or 'Film'; out = os.path.join(root, name + '.mp4'); tmp = os.path.join(w, 'film.mp4'); i = r.image_settings; i.media_type = 'VIDEO'; i.file_format = 'FFMPEG'; g = r.ffmpeg; g.format = 'MPEG4'; g.codec = 'H264'; g.constant_rate_factor = 'HIGH'; g.ffmpeg_preset = 'GOOD'; g.gopsize = 24; g.audio_codec = 'AAC'; g.audio_bitrate = 320; g.audio_mixrate = 48000; g.audio_channels = 'STEREO'; r.use_file_extension = False; r.use_sequencer = True; r.use_compositing = False; r.filepath = tmp; r.use_stamp = False; bpy.ops.render.render(animation=True)
    if not os.path.isfile(tmp): stop('Blender did not write the video.')
    v = ed.strips.new_movie(name='back', filepath=tmp, channel=9, frame_start=1); got = v.content_duration if hasattr(v, 'content_duration') else v.frame_duration
    if abs(got - F) > 1: stop('The video has %d frames, it should have %d.' % (got, F))
    os.replace(tmp, out); say('CAPTIONS %d' % n); say('FILM', out, '  %.1f seconds, %dx%d, %.0f MB' % (F / 24, r.resolution_x, r.resolution_y, os.path.getsize(out) / 1e6))
if __name__ == '__main__':
    for q in (sys.stdout, sys.stderr):      # names like Gdańsk must not stop a Windows console
        try: q.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; C = dict(new=new, get=get_, voice=voice_, look=look, render=render_, check=check, finish=finish)
    if not a or a[0] not in [*C, 'setup']: say(__doc__); os._exit(1)
    try:
        if a[0] == 'setup': setup(a[1:])
        else:
            if len(a) < 2: stop('Say which film folder.')
            r = C[a[0]](os.path.abspath(os.path.expanduser(a[1])), a[2:]); os._exit(1 if a[0] == 'check' and r else 0) if a[0] == 'check' else None
    except SystemExit as e:
        if e.code not in (None, 0): say('STOPPED:', e.code)
        sys.stdout.flush(); os._exit(0 if e.code in (None, 0) else 1)
    except Exception: say('STOPPED: ' + traceback.format_exc()[-1800:]); os._exit(1)
    sys.stdout.flush(); os._exit(0)
