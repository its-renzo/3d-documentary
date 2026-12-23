"""Music, the sound of each place, and every footstep, made from nothing for each film. No samples, nothing to license."""
import math, os
import numpy as np
from voice import save_wav, load_audio, RATE as R
TAU = 2 * math.pi
sin = lambda x: np.sin(TAU * x)
def T(d): return np.arange(int(round(d * R))) / R
def ease(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def shape(x, lo=None, hi=None, steep=2):
    """Keep what lies between two pitches."""
    n = 1 << int(math.ceil(math.log2(max(len(x), 2)))); F = np.fft.rfft(x, n, axis=0); f = np.fft.rfftfreq(n, 1 / R); g = np.ones_like(f)
    if lo: g = g / (1 + (lo / np.maximum(f, .1)) ** (2 * steep)) ** .5
    if hi: g = g / (1 + (f / hi) ** (2 * steep)) ** .5
    return np.fft.irfft(F * (g if x.ndim == 1 else g[:, None]), n, axis=0)[:len(x)]
class Track:
    def __init__(s, d, seed=1): s.n = int(round(d * R)); s.d = d; s.g = np.random.default_rng(seed); s.b = {k: np.zeros((s.n, 2)) for k in ('air', 'music', 'fx', 'hits')}
    def noise(s, d, lo, hi, steep=2): n = int(round(d * R)); x = shape(s.g.normal(size=n), lo, hi, steep); return x / (np.sqrt((x ** 2).mean()) + 1e-9)
    def u(s, a, b): return float(s.g.uniform(a, b))
    def put(s, bus, at, x, db, pan=0., peak=False):
        if peak: x = x / (np.abs(x).max() + 1e-9)
        i = int(round(at * R)); a = max(0, -i); m = min(len(x), s.n - i)
        if m <= a: return
        p = max(-1, min(1, pan)); s.b[bus][i + a:i + m] += (x[a:m] * 10 ** (db / 20))[:, None] * np.sqrt([(1 - p) / 1., (1 + p) / 1.])
def room(x, decay, wet, dark=4200, early=True, seed=5):
    """The space around a sound."""
    g = np.random.default_rng(seed); t = T(decay); n = 1 << int(math.ceil(math.log2(len(x) + len(t)))); out = x.copy()
    for c in (0, 1):
        h = shape(g.normal(size=len(t)), 180, dark) * np.exp(-6.2 * t / decay) * np.clip((t - .012) / .02, 0, 1); h /= np.sqrt((h ** 2).sum())
        if early:
            for d, k in ((.013, .42), (.027, .33), (.046, .22), (.071, .15)): h[int(d * g.uniform(.9, 1.1) * R)] += k
        out[:, c] += wet * np.fft.irfft(np.fft.rfft(.8 * x[:, c] + .2 * x[:, 1 - c], n) * np.fft.rfft(h, n), n)[:len(x)]
    return out
def loudness(x):
    """Broadcast loudness in LUFS."""
    n = 1 << int(math.ceil(math.log2(len(x)))); f = np.fft.rfftfreq(n, 1 / R); w = TAU * f; s = 1j * w; w0 = TAU * 1500; g = 10 ** (4. / 20); hs = (g * s * s + g ** .5 * 1.41 * w0 * s + w0 ** 2) / (s * s + 1.41 * w0 * s + w0 ** 2); w1 = TAU * 38.1; hp = s * s / (s * s + 2 * w1 * s + w1 ** 2 + 1e-9); y = np.fft.irfft(np.fft.rfft(x, n, axis=0) * (hs * hp)[:, None], n, axis=0)[:len(x)]; b = int(.4 * R); h = int(.1 * R); c = np.concatenate([[0], ((y ** 2).sum(1)).cumsum()]); i = np.arange(0, max(1, len(x) - b), h); p = (c[np.minimum(i + b, len(x))] - c[i]) / b; p = p[p > 10 ** ((-70 + .691) / 10)]
    if not len(p): return -99.
    p = p[p > p.mean() * .1]; return float(-.691 + 10 * np.log10(p.mean()))

# ------------------------------------------------------------------ the sound of a place
def air(k, kind, a, b, level=0., first=False, last=False):
    """Background from second a to b, with soft joins. Kinds: room, hall, office, night, wind, rain, storm, sea, harbour, city, crowd, forest, fire, engine, train, plane, space, underground, none."""
    if kind in (None, 'none'): return
    fa, fb = (.10 if not first else 1.2), (.16 if not last else .8); a0, b0 = a - fa / 2, b + fb / 2; d = b0 - a0; t = T(d); e = ease(t / fa) * ease((d - t) / fb); N = k.noise; sl = lambda r, p=0: .5 + .5 * sin(r * t + p); L = {}
    def lay(x, db, pan): k.put('air', a0, x * e, db + level, pan)
    for p, q in ((-.8, 0.), (.8, .37)):
        if kind in ('room', 'office', 'hall', 'underground'):
            lay(N(d, 45, 210) * (.8 + .2 * sl(.13, q)), -47 if kind != 'hall' else -44, p); lay(N(d, 300, 1500), -62, p); hum = {'office': (100, .5), 'underground': (55, 1.)}.get(kind, (60, .35)); lay((sin(hum[0] * t) + .5 * sin(2 * hum[0] * t + q) + .2 * sin(4 * hum[0] * t)) * hum[1], -56, p)
        if kind in ('night', 'forest'):
            lay(N(d, 60, 420) * (.6 + .4 * sl(.09, q)), -46, p); c = 4300 + 260 * q; lay(sin(c * t + .002 * sin(31 * t)) * (sl(27, q) ** 3) * (sl(1.9 + .3 * q, q) > .45), -61, p)
            if kind == 'forest': lay(N(d, 900, 5200) * sl(.21, q) ** 2, -52, p)
        if kind in ('wind', 'storm', 'snow'):
            w = sl(.11, q) * .6 + sl(.27, q * 3) * .4; lay(N(d, 70, 520) * (.35 + .65 * w), -37 + 4 * (kind == 'storm'), p); x = N(d, 500, 900, 4); lay(x * w ** 2.2, -45, p)
        if kind in ('rain', 'storm'): lay(N(d, 900, 9000) * (.9 + .1 * sl(.3, q)), -41, p); lay(N(d, 200, 800), -48, p); dr = np.zeros(len(t)); [dr.__setitem__(slice(i, i + 220), dr[i:i + 220] + np.exp(-np.arange(220) / 40) * sin(np.arange(220) / R * f_) * v) for i, f_, v in zip(k.g.integers(0, max(1, len(t) - 230), int(d * 34)), k.g.uniform(1400, 5200, int(d * 34)), k.g.uniform(.2, 1, int(d * 34)) ** 3)]; lay(dr, -28, p)
        if kind in ('sea', 'harbour'): w = sl(.115, q) ** 2 * .8 + .2 * sl(.31, q); lay(N(d, 120, 900) * w, -37, p); lay(N(d, 900, 6000) * w ** 2, -46, p)
        if kind in ('city', 'harbour', 'crowd'): lay(N(d, 50, 330) * (.8 + .2 * sl(.07, q)), -41, p); lay(N(d, 300, 1100) * (.6 + .4 * sl(.17, q)), -52, p)
        if kind == 'crowd': [lay(N(d, f_, f_ * 1.5, 3) * sl(r, q + r) ** 2, -46, p * .8) for f_, r in ((330, 2.1), (520, 2.9), (760, 3.7), (1150, 4.3))]
        if kind == 'fire': lay(N(d, 80, 700) * (.7 + .3 * sl(1.3, q)), -42, p); cr = np.zeros(len(t)); [cr.__setitem__(slice(i, i + 160), cr[i:i + 160] + k.g.normal(size=160) * np.exp(-np.arange(160) / 28) * v) for i, v in zip(k.g.integers(0, max(1, len(t) - 170), int(d * 13)), k.g.uniform(.1, 1, int(d * 13)) ** 3)]; lay(cr, -24, p)
        if kind in ('engine', 'train', 'plane'):
            f0 = {'engine': 41, 'train': 33, 'plane': 78}[kind]; ph = np.cumsum(f0 * (1 + .012 * sin(.23 * t + q))) / R; lay(sum(np.sin(TAU * ph * h + h) / h ** 1.1 for h in range(1, 8)), -44, p); lay(N(d, 60, 380), -40, p); lay(N(d, 400, 2400), -51 if kind != 'plane' else -44, p)
            if kind == 'train': bt = (t * 1.45) % 1; lay(N(d, 90, 900) * (np.exp(-bt * 26) + .7 * np.exp(-((bt - .16) % 1) * 26)), -36, p)
        if kind == 'space': lay(N(d, 30, 120) * (.7 + .3 * sl(.06, q)), -48, p); lay(sin(47 * t + .3 * sin(.05 * t)) + .4 * sin(94.3 * t + q), -52, p)

# ------------------------------------------------------------------ effects
def modes(k, d, F, rough=0., attack=.001, band=(240, 5200), crack=120.):
    t = T(d); x = sum(v * sin(f * t + .05 * np.exp(-90 * t)) * np.exp(-t / dr) for f, v, dr in F); return (x + rough * k.noise(d, *band) * np.exp(-t * crack)) * np.clip(t / attack, 0, 1) * ease((d - t) / .03)
def effect(k, kind, at, db=0., pan=0., surface='hard', length=None):
    """One sound at a moment. db is louder or softer than usual."""
    u = k.u; P = lambda x, g, dt=0., p=0.: k.put('fx', at + dt, x, g + db, pan + p, True)
    if kind == 'step':
        q = u(.9, 1.12)
        for dt, g in ((0, 0), (u(.06, .085), -7)):
            if surface in ('snow', 'sand', 'grass', 'earth'): P(k.noise(.16, 300, 3800 if surface == 'snow' else 2200) * np.exp(-T(.16) * 22) * ease(T(.16) / .018), -27 + g, dt); P(modes(k, .2, [(70 * q, 1, .03)]), -31 + g, dt)
            else: m = 1.35 if surface == 'wood' else 1.; P(modes(k, .3, [(92 * q * m, .8, .06 * m), (146 * q * m, .45, .06 * m), (390 * q, .28, .024), (640 * q, .25, .016)], .5), -24 + g, dt)
        P(k.noise(.2, 200, 1500) * ease(T(.2) / .1) * ease((.2 - T(.2)) / .09), -42, -.09)
    elif kind == 'door': P(modes(k, 1., [(71, .9, .2), (118, .8, .16), (240, .5, .10), (560, .3, .05)], .6, band=(100, 2500), crack=40), -14); P(modes(k, .3, [(1450, .5, .02), (2600, .4, .02)], .6), -26, .05)
    elif kind == 'cell door': P(modes(k, 2.4, [(88, .9, .4), (203, .8, .5), (466, .7, .7), (911, .5, .8), (1730, .35, .6), (2960, .2, .4)], .7, crack=30), -12); P(modes(k, 1., [(640, .6, .2), (1980, .5, .3)], .4), -20, .09)
    elif kind in ('click', 'switch', 'button'): P(modes(k, .12, [(1900, .7, .006), (3300, .6, .005), (720, .4, .012)], .9, .0003, (900, 9000), 420), -22); P(modes(k, .1, [(1500, .7, .006), (2700, .5, .005)], .7, .0003, (900, 9000), 420), -28, u(.05, .09))
    elif kind == 'thud': P(modes(k, .8, [(58, 1, .16), (97, .7, .10), (180, .4, .05)], .5, band=(60, 900), crack=34), -13)
    elif kind == 'tap': P(modes(k, .3, [(310, .7, .03), (820, .5, .02), (1650, .35, .012)], .5), -22)
    elif kind == 'metal': q = u(.85, 1.2); P(modes(k, 1.8, [(512 * q, .7, .5), (1277 * q, .6, .6), (2391 * q, .45, .45), (3790 * q, .3, .3), (5210 * q, .15, .2)], .35), -20)
    elif kind == 'glass':
        P(modes(k, .5, [(2900, .5, .05), (4700, .5, .04), (6900, .4, .03)], 1.2, .0003, (1800, 12000), 60), -14)
        for _ in range(16): f = u(2400, 7800); P(modes(k, .5, [(f, .7, .06), (f * 1.61, .4, .04)]), -27 + u(-9, 0), u(.03, .7), u(-.4, .4))
    elif kind == 'paper': d = .45; t = T(d); P(k.noise(d, 1400, 9000) * (np.abs(k.noise(d, 6, 26)) + .15) * ease(t / .05) * ease((d - t) / .2), -31)
    elif kind == 'cloth': d = .5; t = T(d); P(k.noise(d, 250, 2600) * ease(t / .2) * ease((d - t) / .28), -36)
    elif kind == 'splash': d = 1.3; t = T(d); P(k.noise(d, 250, 5000) * np.exp(-t * 5) * ease(t / .02), -18); [P(modes(k, .12, [(u(500, 1500), 1, .02)]), -30, u(.1, .9)) for _ in range(12)]
    elif kind == 'shot': P(k.noise(.9, 60, 7000) * np.exp(-T(.9) * 17) + 2 * modes(k, .9, [(55, 1, .10), (90, .7, .07)]), -6)
    elif kind == 'bell': P(modes(k, 4., [(523, .7, 1.6), (1046 * 1.003, .6, 1.2), (1310, .4, .9), (2090, .35, .6), (3140, .2, .35)], .1), -21)
    elif kind in ('phone', 'ring'): d = 1.7; t = T(d); P((sin(1330 * t) + .8 * sin(1720 * t) + .4 * sin(3100 * t)) * (.5 + .5 * np.sign(sin(21 * t))) * ease(t / .01) * np.where(t < 1.25, 1, np.exp(-(t - 1.25) * 9)), -26)
    elif kind == 'beep': d = length or .18; t = T(d); P(sin(980 * t) * ease(t / .006) * ease((d - t) / .02), -30)
    elif kind == 'alarm': d = length or 2.2; t = T(d); P((sin(np.cumsum(640 + 230 * np.sign(sin(1.6 * t))) / R) + .3 * sin(np.cumsum(1280 + 460 * np.sign(sin(1.6 * t))) / R)) * ease(t / .02) * ease((d - t) / .3), -27)
    elif kind == 'tick': P(modes(k, .08, [(2350, .7, .005), (4100, .5, .004)], .6, .0003, (1200, 9000), 500), -32)
    elif kind == 'keys': [P(modes(k, .4, [(f_ * u(.9, 1.1), .5, .03) for f_ in (2511, 4923, 6362)], .9, .0003, (1500, 10000), 90), -29 + u(-6, 0), .06 * j + u(0, .03)) for j in range(4)]
    elif kind == 'spark': [P(k.noise(.06, 900, 11000) * np.exp(-T(.06) * u(60, 160)), -22 + u(-10, 0), u(0, .35)) for _ in range(9)]
    elif kind == 'whoosh': d = length or .9; t = T(d); P(k.noise(d, 160, 1500) * ease(t / (d * .6)) ** 2 * ease((d - t) / (d * .4)), -24, -.6 * d)
    elif kind == 'creak': d = .9; t = T(d); f = 210 + 90 * ease(t / d) + 14 * sin(5 * t); s = (np.cumsum(f) / R) % 1; P(shape((s - .5) * (.6 + .4 * k.noise(d, 3, 11)), 300, 2600) * ease(t / .1) * ease((d - t) / .2), -31)
    elif kind == 'engine': d = length or 3.; t = T(d); ph = np.cumsum(44 + 26 * ease(t / d * 1.4)) / R; P((sum(np.sin(TAU * ph * h + h) / h for h in range(1, 9)) + .5 * k.noise(d, 80, 900)) * ease(t / .3) * ease((d - t) / .8), -23)
    elif kind == 'horn': d = length or 1.6; t = T(d); P(shape(sum((((f * t) % 1) - .5) for f in (277, 330, 415)), 200, 2600) * ease(t / .05) * ease((d - t) / .25), -20)
    elif kind == 'typing': [effect(k, 'tap', at + .11 * i + u(-.03, .03), db - 6, pan) for i in range(int((length or 1.2) / .11))]
    elif kind == 'heartbeat': [P(modes(k, .5, [(48, 1, .09), (76, .5, .05)], .1, .006), -14 + g, dt) for dt, g in ((0, 0), (.27, -5))]
    elif kind == 'breath': d = 1.2; t = T(d); P(k.noise(d, 350, 2600) * ease(t / .45) * ease((d - t) / .6), -36)
    elif kind == 'drip': P(modes(k, .25, [(1180, 1, .03), (1900, .5, .02)]) * (1 + .3 * sin(30 * T(.25))), -30)
    elif kind == 'explosion': d = 3.; t = T(d); P(k.noise(d, 28, 900) * np.exp(-t * 2.2) + 1.6 * sin(np.cumsum(62 * np.exp(-t * 2) + 26) / R) * np.exp(-t * 1.9), -5)
    elif kind == 'camera': P(modes(k, .1, [(2100, .6, .005), (3900, .5, .004)], 1.1, .0003, (900, 9000), 300), -20); P(modes(k, .12, [(1500, .6, .008)], .9, .0003, (700, 7000), 200), -23, .07)
    else: raise ValueError('There is no sound called ' + kind)

# ------------------------------------------------------------------ music
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
MOODS = {   # root, chords as steps above the root, seconds per chord, motif
    'tense': (38, [(0, 7, 12, 15), (-4, 3, 8, 15), (-7, 5, 8, 12), (-5, 2, 7, 14)], 5.2, [12, None, 15, 14, None, 7, None, 19, 15, None, 14, 12, None, 8, 7, None]),
    'sad': (41, [(0, 7, 15, 19), (-4, 8, 12, 15), (3, 7, 10, 15), (-2, 5, 10, 14)], 5.8, [19, None, 15, None, 14, 12, None, 15, None, 10, None, 7, None, 14, 12, None]),
    'wonder': (43, [(0, 7, 14, 16), (4, 11, 16, 19), (-3, 9, 12, 16), (5, 12, 16, 21)], 5.4, [16, None, 19, 21, None, 23, None, 19, 28, None, 26, 23, None, 21, 19, None]),
    'warm': (43, [(0, 7, 12, 16), (-3, 4, 9, 16), (5, 9, 12, 17), (-5, 2, 7, 14)], 4.8, [12, 16, None, 19, None, 16, 14, None, 12, None, 9, 12, None, 14, 16, None])}
def bow(k, at, m, d, db, pan, up=.6, down=.9, soft=7):
    t = T(d); f = hz(m); p = k.u(0, 1); b = f * t + .08 * sin(.37 * t + p) + .02 * sin(4.7 * t + p); x = sum(sin(h * b + k.u(-.2, .2) + .012 * h * sin(1.6 * t + p)) / h ** 1.35 for h in range(1, soft + 1)); x = x * (.92 + .08 * sin(.5 * t + p)) + .03 * k.noise(d, 300, 3300); k.put('music', at, x * ease(t / up) * ease((d - t) / down), db, pan)
def key(k, at, m, db, pan, d=2.6):
    t = T(d); f = hz(m); x = sum(v * sin(f * h * t) * np.exp(-t * q) for h, v, q in ((1, 1, 1.9), (2.002, .32, 3.4), (3.004, .16, 5.5), (4.01, .08, 8), (6.02, .03, 14))) + .05 * k.noise(d, 700, 2600) * np.exp(-t * 60); k.put('music', at, x * np.clip(t / .004, 0, 1) * ease((d - t) / .4), db, pan)
def low(k, at, m, db, d=2.4):
    t = T(d); x = sin(hz(m) * t + 1.9 * (1 - np.exp(-t / .03)) / TAU * 2) + .3 * sin(2 * hz(m) * t); k.put('hits', at, x * np.clip(t / .006, 0, 1) * np.exp(-t / .55) * ease((d - t) / .4), db); [k.put('hits', at, k.noise(d, 60, 260) * np.exp(-t / .25), db - 13, p) for p in (-.6, .6)]
def swell(k, at, d, db):
    t = T(d); u = t / d; [k.put('hits', at - d, k.noise(d, 120, 2600) * u ** 3 * ease((1 - u) / .03), db, p) for p in (-.6, .6)]; k.put('hits', at - d, sin(np.cumsum(hz(38) * (1 + u)) / R) * u ** 2.4 * ease((1 - u) / .03), db + 2)
def score(k, mood, turn=None, start=0., end=None, cuts=(), pulse=True):
    """Drone and strings that move slowly, a few single notes, a hole just before the turn, a low hit on it."""
    if mood in (None, 'none'): return
    root, chords, bar, motif = MOODS[mood]; end = end or k.d; root += int(k.g.integers(-2, 3)); t = start; i = 0
    while t < end - 1.2:
        d = min(bar + 1.3, end - t); c = chords[i % len(chords)]; aft = turn is not None and t >= turn - .2; g = 2.2 if aft else 0.
        if turn is not None and t < turn - .9 < t + d: d = max(1.4, turn - .75 - t)
        bow(k, t, root + c[0] - 12 * (c[0] > 3), d, -25 + g, 0, .5, .8, 9)
        for j, s in enumerate(c[1:]): [bow(k, t + .12 * j, root + 12 + s + e * .04, d, -37.5 + g - j, p) for e, p in ((-1, -.55 + .3 * j), (1, .55 - .3 * j))]
        t = turn if turn is not None and t < turn - .9 < t + bar else t + bar; i += 1
    st = bar / 8; n = 0; t = start + (.02 if start else st)
    while t < end - 2.2:
        m = motif[n % len(motif)]; quiet = turn is not None and turn - 1.5 < t < turn + .3
        if m is not None and not quiet: key(k, t + k.u(-.012, .012), root + 24 + m, -34 + k.u(-1.5, 1.5) + (1.5 if n % 4 == 0 else 0), .35 if n % 2 else -.3)
        if pulse and mood == 'tense' and not quiet and n % 2 == 0: x = T(.42); k.put('music', t, (sin(hz(root) * x) + .4 * sin(hz(root) * 2 * x)) * np.exp(-x / .13) * np.clip(x / .012, 0, 1) * ease((.42 - x) / .1), -31)
        t += st; n += 1
    low(k, start + .03, root - 12 if root > 40 else root, -22)
    if turn is not None: swell(k, turn, 1.5, -30); low(k, turn, root - 12 if root > 40 else root, -13, 3.2)
    for c in cuts: low(k, c, root - 12 if root > 40 else root, -29, 1.4)

# ------------------------------------------------------------------ the mix
def mix(voice_path, plan, out):
    """plan: frames, words, shots [(start, stop, air, level)], sounds [(frame, kind, db, pan, surface, length)], music {mood, turn, level}."""
    F = plan['frames']; d = F / 24; k = Track(d, plan.get('seed', 7)); sec = lambda f: (f - 1) / 24; sh = plan['shots']; runs = []
    for a, b, kind, lv in sh:
        if runs and runs[-1][2:] == [kind, lv]: runs[-1][1] = b
        else: runs.append([a, b, kind, lv])
    for i, (a, b, kind, lv) in enumerate(runs): air(k, kind, sec(a), sec(b + 1), lv, i == 0, i == len(runs) - 1)
    for f, kind, db, pan, surf, ln in plan.get('sounds', []): effect(k, kind, sec(f), db, pan, surf or 'hard', ln)
    mu = plan.get('music') or {}; score(k, mu.get('mood', 'tense'), sec(mu['turn']) if mu.get('turn') else None, sec(mu.get('from', 1)), sec(mu['till']) if mu.get('till') else d - .3, [sec(c) for c in mu.get('cuts', [])])
    big = {'hall': (2.2, .34), 'underground': (1.9, .32), 'space': (.5, .1)}.get(max(runs, key=lambda r: r[1] - r[0])[2] if runs else 'room', (1.0, .20)); music = room(k.b['music'], 2.4, .36, 3800) + room(k.b['hits'], 1.8, .3, 2600); fx = room(k.b['fx'], *big, 5200); bg = k.b['air']
    v = load_audio(voice_path); v = np.pad(v, (0, max(0, k.n - len(v))))[:k.n]; v2 = np.stack([v, v], 1); v2 = .97 * v2 + .05 * (room(v2, .45, .5, 5000) - v2); e = np.sqrt(np.convolve(v ** 2, np.ones(4800) / 4800, 'same')); on = np.clip(e / (.25 * np.percentile(e, 90) + 1e-6), 0, 1); w = int(.28 * R); q = np.concatenate([[0], np.pad(on, w, 'edge').cumsum()]); on = ease((q[2 * w:] - q[:-2 * w])[:k.n] / (2 * w) * 1.5); g = lambda db: (10 ** (-db * on / 20))[:, None]
    # Balanced by measuring, like a film a person mixed: under the words the music sits 19 dB below the voice, and the loudest effects 10 dB below it.
    lv = 10 ** (float(mu.get('level', 0)) / 20); m = k.n // 2400 * 2400; talk = on[:m].reshape(-1, 2400).mean(1) > .5; music = music * g(7.); fx = fx * g(3.); lev = lambda s, p, w=slice(None): float(np.percentile(np.sqrt((s.mean(1)[:m].reshape(-1, 2400) ** 2).mean(1) + 1e-14)[w], p))
    if talk.sum() > 10: V = 1.25 * lev(v2, 50, talk); lv *= V * .112 / max(lev(music, 50, talk), 1e-6); fv = float(np.clip(V * .316 / max(lev(fx, 99), 1e-6), .4, 5.))
    else: lv *= .7; fv = 1.05
    y = v2 * 1.25 + music * lv + fx * fv + bg * 1.15 * g(3.); end = ease((d - T(d)[:k.n]) / .7)[:, None]; y = y * end; y = y * 10 ** ((-15.2 - loudness(y)) / 20)
    for _ in range(3): y = np.where(np.abs(y) > .60, np.sign(y) * (.60 + .28 * np.tanh((np.abs(y) - .60) / .28)), y); y = y * 10 ** (min(1.5, -15. - loudness(y)) / 20)
    y = np.clip(y, -.89, .89); save_wav(out, y); return dict(loudness=round(loudness(y), 1), peak=round(20 * math.log10(np.abs(y).max() + 1e-9), 1), seconds=round(len(y) / R, 2))
