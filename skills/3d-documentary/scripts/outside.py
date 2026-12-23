"""Streets, land, sea, weather and vehicles."""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix
from surfaces import *
import kit as K
from kit import V, rad, box, rod, ball, lathe, slab, pipe, loft, clone, attach, put, finish, box_uv, bulb, spot, FILM, FPS
from props import M, R, whole, wall

def noise2(x, y, seed=0, octaves=6, rough=.5, scale=1.):
    """Fractal noise on arrays, roughly -1 to 1. Used for land and rocks."""
    g = np.random.default_rng(seed).random((256, 256)) * 2 - 1; out = np.zeros_like(x, float); a = 1.; f = 1. / scale; tot = 0
    for o in range(octaves):
        u, v = x * f + o * 17.3, y * f + o * 9.1; i, j = np.floor(u).astype(int), np.floor(v).astype(int); s, t = u - i, v - j; s = s * s * (3 - 2 * s); t = t * t * (3 - 2 * t); q = lambda p, r: g[p % 256, r % 256]; out += a * ((q(i, j) * (1 - s) + q(i + 1, j) * s) * (1 - t) + (q(i, j + 1) * (1 - s) + q(i + 1, j + 1) * s) * t); tot += a; a *= rough; f *= 2.03
    return out / tot
def land(size=60, height=1.5, m=None, at=(0, 0, 0), seed=1, scale=14., flat=0., rough=.5, craters=0, detail=240, name='land', shape=None):
    """Uneven ground. flat keeps a level circle of that radius in the middle. craters makes it the Moon.
    shape(x, y) can add your own height, for example a bank, a trench or a slope."""
    g = np.linspace(-1, 1, detail); g = np.sign(g) * np.abs(g) ** 1.6 * size / 2; x, y = np.meshgrid(g, g); z = noise2(x, y, seed, 7, rough, scale) * height; q = random.Random(seed)
    for _ in range(craters): cx, cy = q.uniform(-1, 1) ** 3 * size / 2, q.uniform(-1, 1) ** 3 * size / 2; r = size * .012 * q.uniform(.4, 1) / max(.12, q.random()) ** .7; d = np.hypot(x - cx, y - cy) / r; z += r * (np.where(d < 1, .30 * (d ** 2 - 1), 0) + .12 * np.exp(-((d - 1.05) / .22) ** 2))
    if flat: d = np.hypot(x, y); t = np.clip((d - flat) / (flat * .8 + 2), 0, 1); z *= t * t * (3 - 2 * t)
    if shape: z = z + np.vectorize(shape)(x, y)
    n = detail; i = np.arange((n - 1) * (n - 1)); i = i + i // (n - 1); return put(name, np.stack([x.ravel(), y.ravel(), z.ravel()], 1), np.stack([i, i + 1, i + n + 1, i + n], 1), m or M('earth'), at, soft=True)
def ground(on, x, y, up=0.):
    """The point on the ground at x, y: tree(ground(field, 4, 9)). up lifts it."""
    t = _TREE.get(on.name) or _TREE.setdefault(on.name, K.bvh(on)); h = t.ray_cast(V(x, y, 900), V(0, 0, -1)); return (x, y, (h[0].z if h[0] is not None else 0.) + up)
_TREE = {}
def hills(distance=120, height=16, color='#0a0f14', seed=3, m=None, turn=0., spread=360):
    """A dark line of hills on the horizon."""
    n = 220; a = np.linspace(-rad(spread) / 2, rad(spread) / 2, n) + rad(turn); h = (noise2(a * 9, a * 0, seed, 6, .55, 1.) * .5 + .55).clip(.06, 1) * height; v = [(distance * math.sin(t), distance * math.cos(t), z) for t, k in zip(a, h) for z in (-3, k)]; return put('hills', v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)], m or M('earth', color, wear=0, dirt=0), soft=True)
def sea(size=300, waves=.35, wind=7., m=None, at=(0, 0, 0), color=None, choppy=1., detail=11):
    """Moving water. waves is roughly the height in metres."""
    FILM['stage']['busy'] = 1; me = bpy.data.meshes.new('sea'); me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)]); o = finish('sea', me, None, at); q = o.modifiers.new('sea', 'OCEAN'); q.geometry_mode = 'GENERATE'; q.resolution = detail; q.viewport_resolution = min(8, detail); q.spatial_size = 60; q.size = 1.; n = max(1, math.ceil(size / 60)); q.repeat_x = q.repeat_y = n; q.wave_scale = waves; q.wind_velocity = wind; q.choppiness = choppy; q.wave_scale_min = .02; q.random_seed = 4; o.location = (at[0] - 30 * (n - 1), at[1] - 30 * (n - 1), at[2] if len(at) > 2 else 0)
    d = q.driver_add('time').driver; d.expression = 'frame/24*1.1'; me.materials.append(m or water('sea', color, .35, .6)); return o
def rock(at, r=.4, seed=1, m=None, flat=.75):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1); P = np.array([v.co[:] for v in bm.verts]); q = np.random.default_rng(seed); k = 1 + .30 * noise2(P[:, 0] * 2 + P[:, 2] + seed, P[:, 1] * 2 - P[:, 2], seed, 5, .55, 1.)
    for _ in range(9): n = q.normal(size=3); n /= np.linalg.norm(n); c = q.uniform(.55, .9); s = P * k[:, None] @ n; k = np.where(s > c, k * c / np.maximum(s, 1e-6) * .97 + .03 * k, k)
    for v, s in zip(bm.verts, k): v.co *= s * r
    bmesh.ops.scale(bm, vec=(1, q.uniform(.7, 1), flat), verts=bm.verts); me = bpy.data.meshes.new('rock'); bm.to_mesh(me); bm.free(); box_uv(me); return finish('rock', me, m or M('rock'), (at[0], at[1], (at[2] if len(at) > 2 else 0) + r * flat * .45), q.uniform(0, 360), soft=True)
def gravel(area, n=4000, r=(.018, .042), at=(0, 0, 0), m=None, seed=1, top=None, turn=0., name='gravel'):
    """Thousands of sharp stones as one object. top(x, y) is the height they lie on. Ballast, rubble, a beach."""
    q = np.random.default_rng(seed); g = (1 + 5 ** .5) / 2; I = np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]) / 1.9; T = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    x, y = q.uniform(area[0], area[2], n), q.uniform(area[1], area[3], n); s = q.uniform(r[0], r[1], n); z = (np.vectorize(top)(x, y) if top else np.zeros(n)) + s * q.uniform(-.1, .55, n); P = I[None] * q.uniform(.66, 1.2, (n, 12, 1)) * (s[:, None, None] * q.uniform(.65, 1.15, (n, 1, 3))); a = q.uniform(0, 6.283, n); c, d = np.cos(a)[:, None], np.sin(a)[:, None]; P = np.stack([P[..., 0] * c - P[..., 1] * d, P[..., 0] * d + P[..., 1] * c, P[..., 2]], -1) + np.stack([x, y, z], 1)[:, None]
    return put(name, P.reshape(-1, 3), (np.arange(n)[:, None, None] * 12 + T[None]).reshape(-1, 3), m or M('rock', '#5a554e'), at, turn)
def tree(at, h=7., kind='bare', seed=1, m=None):
    """kind: bare, leafy, pine."""
    q = random.Random(seed); vs, fs = [], []; tips = []; at = (at[0], at[1], at[2] if len(at) > 2 else 0.)
    def limb(a, b, r0, r1, n=6):
        d = (b - a).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); k = len(vs)
        for p, r in ((a, r0), (b, r1)): vs.extend([tuple(p + (u * math.cos(2 * math.pi * i / n) + w * math.sin(2 * math.pi * i / n)) * r) for i in range(n)])
        fs.extend([(k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i) for i in range(n)])
    def grow(p, d, L, r, lv):
        for i in range(3): e = p + d * L / 3; limb(p, e, r, r * .86, 7 if lv < 2 else 4); p = e; r *= .86; g = .07 if lv == 0 else .13; d = (d + V(q.gauss(0, g), q.gauss(0, g), q.gauss(.03, .08))).normalized()
        if lv >= 4 or r < h * .0011: tips.append(p); return
        for i in range(q.choice((2, 3, 3))): a = q.uniform(0, 6.283); s = q.uniform(.30, .70) if lv == 0 else q.uniform(.45, .95); o = d.orthogonal().normalized(); grow(p, (d + (Matrix.Rotation(a, 3, d) @ o) * s).normalized(), L * q.uniform(.62, .82), r * q.uniform(.6, .78), lv + 1)
    if kind == 'pine':
        limb(V(0, 0, 0), V(0, 0, h), h * .020, h * .003, 8); n = int(h * 5.5)
        for i in range(n):
            t = i / n; z = h * (.12 + .86 * t); L = h * .20 * (1 - t) ** .8 + .12
            for j in range(9): a = 6.283 * j / 9 + i * 1.1 + q.uniform(-.2, .2); k = len(vs); l = L * q.uniform(.75, 1.1); c, s = math.cos(a), math.sin(a); wd = l * .20; vs.extend([(0, 0, z), (c * l * .5 - s * wd, s * l * .5 + c * wd, z - l * .16), (c * l, s * l, z - l * .42), (c * l * .5 + s * wd, s * l * .5 - c * wd, z - l * .16)]); fs.append((k, k + 1, k + 2, k + 3))
        return put('pine', vs, fs, m or M('grass', '#1f2c1c', wear=0), at)
    grow(V(0, 0, 0), V(q.gauss(0, .04), q.gauss(0, .04), 1).normalized(), h * .30, h * .026, 0); o = put('tree', vs, fs, m or M('earth', '#33291f', wear=0), at, soft=True)
    if kind == 'leafy':
        lv, lf = [], []
        for p in tips:
            for _ in range(16): c = p + V(q.gauss(0, .30), q.gauss(0, .30), q.gauss(0, .24)) * h / 7; u = V(q.gauss(0, 1), q.gauss(0, 1), q.gauss(0, .6)).normalized(); w = u.orthogonal().normalized(); s = h * .013; k = len(lv); lv.extend([tuple(c + u * s), tuple(c + w * s * .5), tuple(c - u * s), tuple(c - w * s * .5)]); lf.append((k, k + 1, k + 2, k + 3))
        attach(put('leaves', lv, lf, M('grass', '#3a4a24', wear=0), at), o)
    return o
def tufts(n, area, h=.22, color='#4a5228', seed=1, on=None, avoid=()):
    """Grass where the camera can see it."""
    q = random.Random(seed); T = []
    for k in range(4):
        v, f = [], []
        for _ in range(38): a = q.uniform(0, 6.283); r = q.uniform(0, .12); x, y = r * math.cos(a), r * math.sin(a); l = h * q.uniform(.5, 1.2); b = q.uniform(0, 6.283); lean = l * q.uniform(.1, .6); w = .0035; i = len(v); c, s = math.cos(b), math.sin(b); v += [(x - s * w, y + c * w, -.02), (x + s * w, y - c * w, -.02), (x + c * lean * .4 + s * w * .7, y + s * lean * .4 - c * w * .7, l * .6), (x + c * lean * .4 - s * w * .7, y + s * lean * .4 + c * w * .7, l * .6), (x + c * lean, y + s * lean, l)]; f += [(i, i + 1, i + 2, i + 3), (i + 3, i + 2, i + 4)]
        o = put('tuft', v, f, M('grass', color, wear=0), (0, 0, -50)); T.append(o)
    return K.scatter(T, n, area, seed, on, (.6, 1.4), avoid)

# ------------------------------------------------------------------ weather
def _falling(name, v, f, m, H, speed, area, sway=0.):
    FILM['stage']['busy'] = 1; n = len(v); vs = np.concatenate([v, v + [0, 0, H]]); fs = np.concatenate([f, f + n]); o = put(name, vs, fs, m, (area[4] if len(area) > 4 else 0, 0, 0)); d = o.driver_add('location', 2).driver; d.expression = '-((frame/%d*%.3f)%%%.3f)' % (FPS, speed, H); o.location = (0, 0, 0); o.visible_shadow = False
    if sway: d = o.driver_add('location', 0).driver; d.expression = '%.3f*sin(frame/%d*1.3)' % (sway, FPS)
    return o
def rain(area=(-8, -8, 8, 8), n=5000, top=9., speed=8.5, seed=1, wind=.12):
    q = np.random.default_rng(seed); x = q.uniform(area[0], area[2], n); y = q.uniform(area[1], area[3], n); z = q.uniform(0, top, n); l = q.uniform(.18, .42, n); w = .0016; v = np.stack([np.stack([x - w, y, z], 1), np.stack([x + w, y, z], 1), np.stack([x + w + wind * l, y, z + l], 1), np.stack([x - w + wind * l, y, z + l], 1)], 1).reshape(-1, 3); f = np.arange(4 * n).reshape(-1, 4); m = bpy.data.materials.get('rain') or bpy.data.materials.new('rain'); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); k = Nodes(t); k.node('OutputMaterial', Surface=k('MixShader', I0=.45, I1=k('BsdfTransparent'), I2=k('AddShader', I0=k('BsdfTranslucent', Color=(.85, .92, 1, 1)), I1=k('BsdfDiffuse', Color=(.85, .92, 1, 1))))); return _falling('rain', v, f, m, top, speed, area)
def snow(area=(-8, -8, 8, 8), n=6000, top=8., speed=1.0, seed=1, size=.006):
    q = np.random.default_rng(seed); c = np.stack([q.uniform(area[0], area[2], n), q.uniform(area[1], area[3], n), q.uniform(0, top, n)], 1); r = size * q.uniform(.5, 1.5, n)[:, None]; o = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]); v = (c[:, None] + o[None] * r[:, None]).reshape(-1, 3); t = np.array([(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]); f = (np.arange(n)[:, None, None] * 6 + t[None]).reshape(-1, 3); return _falling('snow', v, f, M('snow', wear=0, dirt=0), top, speed, area, .25)
def dust(area=(-2, -2, 2, 2), n=700, top=3., seed=1, power=1.):
    """Motes hanging in a beam of light."""
    o = snow(area, n, top, .035, seed, .0011); o.name = 'dust'; return o
def smoke(at, height=2.5, width=.7, color='#a8a8a6', density=.55, rise=.6, n=46, wind=(.12, 0), seed=1, start=None, name='smoke'):
    """A rising column of smoke, steam or breath, made of soft puffs that turn to the camera. start: the frame it begins."""
    FILM['stage']['busy'] = 1; m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); k = Nodes(t); uv = k('UVMap', uv_map='face'); d = k.node('SeparateXYZ', Vector=k('VectorMath', operation='SUBTRACT', I0=uv, I1=(.5, .5, 0))); r = k.math('SQRT', k.math('ADD', k.math('POWER', d.outputs[0], 2.), k.math('POWER', d.outputs[1], 2.))); rn = k('ObjectInfo', 5); ob = k('VectorMath', operation='ADD', I0=uv, I1=k('CombineXYZ', X=k.math('MULTIPLY', rn, 41.), Y=k.math('MULTIPLY', rn, 67.), Z=0.)); w = k.noise(ob, 2.6, 5, .6, Distortion=.6); al = k.math('MULTIPLY', k.math('MULTIPLY', k.ramp(r, .5, .05), k.ramp(w, .36, .72)), k.math('MULTIPLY', k('ObjectInfo', 1), density)); k.node('OutputMaterial', Surface=k('MixShader', I0=al, I1=k('BsdfTransparent'), I2=k('AddShader', I0=k('BsdfDiffuse', Color=rgb(color)), I1=k('BsdfTranslucent', Color=dim(rgb(color), .7)))))
    me = K.sheet(1, 1, (0, 0, 0), m, name=name); base = me.data; bpy.data.objects.remove(me); q = random.Random(seed); out = []; T = max(2., height / rise)
    for i in range(n):
        o = bpy.data.objects.new(name, base); FILM['col'].objects.link(o); o['puff'] = 1; o.visible_shadow = False; ph = i / n; a, b = q.uniform(-1, 1), q.uniform(-1, 1); s0 = q.uniform(.8, 1.25); o.rotation_mode = 'QUATERNION'; o['turn'] = q.uniform(0, 6.283); u = '((%.5f+(frame-%d)/%.3f)%%1)' % (ph, start or 0, T * FPS); on = '' if not start else '*(frame>=%d+%.2f)' % (start, ph * 0 + 0)
        if start: u = '(((frame-%d)/%.3f-%.5f)%%1)' % (start, T * FPS, ph); on = '*(((frame-%d)/%.3f)>=%.5f)' % (start, T * FPS, ph)
        def dr(path, i_, e): d_ = (o.driver_add(path, i_) if i_ is not None else o.driver_add(path)).driver; d_.expression = e
        for j, e in enumerate(('%.4f+%.4f*%s+%.4f*%s' % (at[0], a * width * .5, u, wind[0] * height, u), '%.4f+%.4f*%s+%.4f*%s' % (at[1], b * width * .5, u, wind[1] * height, u), '%.4f+%.4f*%s' % (at[2] if len(at) > 2 else 0., height, u))): dr('location', j, e)
        for j in range(3): dr('scale', j, '%.4f*(.25+1.0*%s)' % (width * s0, u))
        dr('color', 0, 'min(1,%s*7)*(1-%s)**1.3%s' % (u, u, on)); out.append(o)
    return out
# ------------------------------------------------------------------ streets
def street(length=60, width=7., at=(0, 0, 0), turn=0., pavement=2.2, wet=.0, lines=True, m=None):
    """A road running in the direction turn, with kerbs and pavements .13 high."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); a = m or M('asphalt', rough=max(.12, .9 - .75 * wet)); pv = M('concrete', '#6f6d68', wear=.6, dirt=.6); ps = [box((width, length, .1), X(0, 0, -.1), a, turn, 0, 'road')]
    for s in (1, -1): ps += [box((pavement + 2, length, .23), X(s * (width / 2 + pavement / 2 + 1.15), 0, -.1), pv, turn, .004, 'pavement'), box((.15, length, .235), X(s * (width / 2 + .075), 0, -.1), M('concrete', '#8b8880'), turn, .02, 'kerb')]
    if lines: ps += [box((.11, 2.0, .004), X(0, -length / 2 + 1.5 + 5 * i, .0), M('paint', '#c9c6b8', wear=.8, dirt=.6), turn, 0) for i in range(int(length / 5))]
    return whole('street', ps, at, turn)
def building(at, size=(12, 8, 12), turn=0., floors=4, bays=4, m=None, lit=.15, seed=1, door=True, shop=False, warm='#ffcf8a', trim=None):
    """A house front with real window holes. turn is the way the front faces. lit is the share of windows with a light on."""
    w, d, h = size; X = lambda x, y=0, z=0: R(at, turn, x, y, z); q = random.Random(seed); m = m or M('brick'); tr = trim or M('concrete', '#9a9384'); fh = h / floors; bw = w / bays; ww, wh = min(1.15, bw * .46), fh * .56; g = 1 if (door or shop) else 0; H = [(bw * (i + .5) - ww / 2, fh * j + fh * .24, ww, wh) for j in range(floors) for i in range(bays) if not (j == 0 and g and i == bays // 2) and not (shop and j == 0)]; ps = []
    if shop: H += [(bw * .25, .55, w - bw * .5 - 1.4, fh - 1.1)]
    if door or shop: H += [((bw * (bays // 2 + .5) - .55) if not shop else w - bw * .25 - 1.1, 0, 1.1, 2.3)]
    f = wall(X(-w / 2), X(w / 2), h, m, .35, H, at[2] if len(at) > 2 else 0., 'front'); ps.append(f); dark = M('plastic', '#0b0e11', rough=.06, wear=0); fr = M('paint', '#c8c2b2' if q.random() < .6 else '#2c3530')
    for i, (x, z, a, b) in enumerate(H):
        c = X(-w / 2 + x + a / 2, -.16, z); on = q.random() < lit; big = b > 2.2 and z < .1; ps.append(box((a, .02, b), c, dark if not on else glow('window %d %d' % (seed, q.randrange(3)), warm, q.uniform(1.2, 3.2)), turn, 0, 'pane'))
        if big: ps.append(box((a - .1, .05, b - .1), X(-w / 2 + x + a / 2, -.10, z), M('paint', q.choice(['#1f3a34', '#5a1f1c', '#22303c'])), turn, .01))
        else: ps += [box((.045, .05, b), X(-w / 2 + x + a * k, -.13, z), fr, turn, .003) for k in (.02, .5, .98)] + [box((a, .05, .045), X(-w / 2 + x + a / 2, -.13, z + b * k - .02), fr, turn, .003) for k in (.03, .5, .98)] + [box((a + .2, .16, .08), X(-w / 2 + x + a / 2, .05, z - .08), tr, turn, .01), box((a + .16, .10, .16), X(-w / 2 + x + a / 2, .03, z + b), tr, turn, .01)]
    ps += [box((w, d - .36, h), X(0, -d / 2 - .19, 0), m, turn, 0, 'body'), box((w + .3, .5, .35), X(0, -.05, h - .2), tr, turn, .03), box((w + .1, .16, .14), X(0, .04, fh - .1), tr, turn, .01), box((w + .06, .10, .45), X(0, .02, 0), tr, turn, .01)]; return whole('building', ps, at, turn)
def skyline(distance=160, turn=0., n=26, spread=120, height=(14, 46), seed=5, lit=.25, color='#0b1016'):
    """Far-off buildings with lit windows."""
    q = random.Random(seed); m = bpy.data.materials.new('skyline'); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); k = Nodes(t); uv = k('UVMap', uv_map='metres'); b = k.node('TexBrick', Vector=uv, Color1=(1, 1, 1, 1), Color2=(0, 0, 0, 1), Mortar=(0, 0, 0, 1), Scale=1., Mortar_Size=.55, Mortar_Smooth=0., Brick_Width=3.2, Row_Height=3.1); b.offset = 0.; on = k.math('GREATER_THAN', b.outputs[0], 1 - lit * .55); k.node('OutputMaterial', Surface=k('AddShader', I0=k('BsdfDiffuse', Color=rgb(color)), I1=k('Emission', Color=rgb('#ffc885'), Strength=k.math('MULTIPLY', on, 1.1)))); ps = []
    for i in range(n): a = rad(turn - spread / 2 + spread * (i + q.uniform(.1, .9)) / n); D = distance * q.uniform(.85, 1.3); w = q.uniform(9, 22); ps.append(box((w, 12, q.uniform(*height)), (D * math.sin(a), D * math.cos(a), 0), m, math.degrees(a) + 180, 0, 'tower'))
    return whole('skyline', ps, (0, 0, 0))
def planet(at=(0, 0, 0), r=60., kind='earth', turn=0., clouds=.5, seed=1):
    """A whole world seen from space: earth, moon or mars. at is its centre. Light it with one sun() and sky('space'). Returns dict(all, clouds), so the clouds can drift: spin(p['clouds'], {...})."""
    import bmesh
    def skin(name, rr, detail):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=rr); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); o = bpy.data.objects.new(name, me); FILM['col'].objects.link(o); o.location = at; m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); me.materials.append(m); n = Nodes(t); return o, n, n('VectorMath', operation='ADD', I0=n('VectorMath', operation='MULTIPLY', I0=n('TexCoord', 3), I1=(1 / r,) * 3), I1=(seed * 7.3, seed * 3.1, seed))
    g, n, co = skin(kind, r, 7); g.rotation_euler = (0, rad(18), -rad(turn))
    if kind == 'earth':
        big = n.noise(co, 1.5, 12, .60); dry = n.noise(co, 3.1, 8, .6); f = n.ramp(big, .525, .545); col = n.mix(f, rgb('#04142c'), n.mix(n.ramp(dry, .42, .60), rgb('#2c3a1e'), rgb('#8a7350'))); ice = n.ramp(n.math('ABSOLUTE', n('SeparateXYZ', 2, Vector=n('TexCoord', 3))), r * .86, r * .93); col = n.mix(ice, col, rgb('#e8eef2'))
        n.node('OutputMaterial', Surface=n('BsdfPrincipled', Base_Color=col, Roughness=n.ramp(f, 0, 1, .32, .95), Specular_IOR_Level=.4, Normal=n('Bump', Strength=.35, Distance=r * .01, Height=n.math('MULTIPLY', big, f))))
    else:
        c = ('#8f8d88', '#4e4d4b') if kind == 'moon' else ('#b0623a', '#5e2f1e'); h = n.noise(co, 5, 12, .62); k = None
        for s, w in ((5., 1.), (13., .55), (34., .3)): v = n.ramp(n('TexVoronoi', Vector=co, Scale=s, Randomness=1.), .0, .42); v = n.math('MULTIPLY', v, w * (1 if kind == 'moon' else .35)); k = v if k is None else n.math('ADD', k, v)
        n.node('OutputMaterial', Surface=n('BsdfPrincipled', Base_Color=n.mix(n.ramp(n.noise(co, 1.7, 7, .6), .40, .62), rgb(c[0]), rgb(c[1])), Roughness=.95, Normal=n('Bump', Strength=.7, Distance=r * .012, Height=n.math('ADD', k, n.math('MULTIPLY', h, .5)))))
    ps = [g]; cl = None
    if kind == 'earth' and clouds:
        cl, n, co = skin('clouds', r * 1.006, 7); wind = n.stretch(co, (1, 1, 2.1)); a = n.math('MULTIPLY', n.ramp(n('TexNoise', Vector=wind, Scale=2.3, Detail=13., Roughness=.62, Distortion=1.1), .60 - .24 * clouds, .80 - .16 * clouds), n.ramp(n.noise(co, 15, 9, .6), .28, .62, .35, 1.)); n.node('OutputMaterial', Surface=n('MixShader', I0=a, I1=n('BsdfTransparent'), I2=n('BsdfDiffuse', Color=rgb('#dfe5ec')))); ps.append(cl)
    if kind != 'moon':
        o, n, _ = skin('air edge', r * (1.022 if kind == 'earth' else 1.012), 6); o.visible_shadow = False; w = n('LayerWeight', 1, Blend=.5); geo = n.node('NewGeometry'); su = n.math('MULTIPLY', n.math('POWER', w, 5.), n.math('SUBTRACT', 1., n.ramp(w, .93, 1.)))
        n.node('OutputMaterial', Surface=n('MixShader', I0=n.math('MULTIPLY', su, .8), I1=n('BsdfTransparent'), I2=n('BsdfDiffuse', Color=rgb('#5b9dff' if kind == 'earth' else '#d9a07a')))); ps.append(o)
    e = K.bpy.data.objects.new('planet', None); FILM['col'].objects.link(e); e.location = at
    for o in ps: K.attach(o, e)
    return dict(all=e, ball=g, clouds=cl)
def rails(a, b, gauge=1.435, bed=True):
    """Railway track from a to b. The top of the rail is .32 high; the middle of the track is the line a to b."""
    a, b = V(a[0], a[1], a[2] if len(a) > 2 else 0), V(b[0], b[1], b[2] if len(b) > 2 else 0); d = b - a; L = d.length; t = math.degrees(math.atan2(d.x, d.y)); c = (a + b) / 2; X = lambda x, y=0, z=0: R(tuple(c), t, x, y, z); s = M('iron', '#5a4436', rough=.5); hi = M('steel', '#a9adb0', rough=.18); ps = []
    if bed:
        hgt = lambda x: .19 if abs(x) < 1.45 else max(-.02, .19 - (abs(x) - 1.45) * .38); ps.append(put('ballast bed', [(x, y, z) for y in (-L / 2, L / 2) for x, z in ((-2.0, -.02), (-1.45, .16), (1.45, .16), (2.0, -.02))], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], M('rock', '#2e2b28', scale=.12), tuple(c), t)); pt = [gravel((-1.98, -.65, 1.98, .65), 3300, (.020, .043), (0, 0, -60), M('rock', '#6a645b', scale=.3), i, lambda x, y: hgt(x) - .01) for i in range(3)]; ps += [clone(pt[(i * 7) % 3], X(0, -L / 2 + 1.3 * (i + .5), 0), t + 180 * (i % 2)) for i in range(int(L / 1.3))]
    sl = box((2.5, .25, .13), (0, 0, -60), M('planks', '#3d3128', wear=.7)); ps += [clone(sl, X(0, -L / 2 + .65 * (i + .5), .09), t) for i in range(int(L / .65))]
    for q in (1, -1): x = q * gauge / 2; ps += [box((.14, L, .015), X(x, 0, .22), s, t, 0), box((.018, L, .10), X(x, 0, .225), s, t, 0), box((.068, L, .032), X(x, 0, .297), hi, t, .008, 'rail')]
    return whole('track', ps, tuple(c), t)

# ------------------------------------------------------------------ vehicles
def _ring(w, z0, z1, x, r=.12, n=5):
    """Rounded box outline across a vehicle at distance x from its middle."""
    r = min(r, w * .6, (z1 - z0) * .49); P = []
    for cx, cz, a0 in ((w - r, z1 - r, 0), (-(w - r), z1 - r, 90), (-(w - r), z0 + r, 180), (w - r, z0 + r, 270)): P += [(cx + r * math.cos(rad(a0 + 90 * i / (n - 1))), x, cz + r * math.sin(rad(a0 + 90 * i / (n - 1)))) for i in range(n)]
    return P
CARS = {'modern': dict(L=4.5, body=[(2.24, .62, .36, .62), (2.12, .80, .26, .72), (1.6, .90, .22, .84), (.95, .92, .20, .93), (0, .92, .20, .95), (-1., .92, .20, .97), (-1.7, .90, .24, .97), (-2.12, .82, .30, .93), (-2.24, .66, .42, .84)], cabin=[(1.05, .74, .88, .92), (.30, .66, .88, 1.38), (-.55, .66, .88, 1.44), (-1.25, .63, .88, 1.36), (-1.95, .66, .88, .96)], wheel=.33, axles=(1.38, -1.32)),
        '1970': dict(L=4.9, body=[(2.45, .84, .40, .74), (2.40, .90, .30, .80), (1.7, .94, .24, .86), (.8, .95, .22, .90), (0, .95, .22, .91), (-1., .95, .22, .92), (-1.7, .95, .24, .92), (-2.40, .90, .32, .86), (-2.45, .84, .42, .80)], cabin=[(.72, .78, .86, .90), (.12, .68, .86, 1.36), (-.5, .68, .86, 1.40), (-1.0, .67, .86, 1.36), (-1.50, .74, .86, .91)], wheel=.33, axles=(1.48, -1.38)),
        '1950': dict(L=5.0, body=[(2.48, .62, .42, .84), (2.36, .86, .30, .98), (1.7, .94, .26, 1.05), (.9, .96, .24, 1.06), (0, .96, .24, 1.04), (-1., .96, .24, 1.06), (-1.7, .94, .26, 1.04), (-2.38, .82, .32, .94), (-2.5, .60, .44, .82)], cabin=[(.72, .76, 1.0, 1.05), (.28, .70, 1.0, 1.50), (-.5, .70, 1.0, 1.58), (-1.15, .66, 1.0, 1.50), (-1.75, .62, 1.0, 1.06)], wheel=.36, axles=(1.52, -1.42)),
        '1930': dict(L=4.4, body=[(2.05, .34, .50, 1.16), (1.95, .38, .48, 1.22), (1.2, .46, .46, 1.24), (.72, .64, .44, 1.26), (0, .74, .42, 1.26), (-1., .76, .42, 1.26), (-1.6, .70, .44, 1.22), (-1.85, .56, .50, 1.10)], cabin=[(.66, .66, 1.2, 1.26), (.58, .68, 1.2, 1.76), (-.3, .70, 1.2, 1.83), (-1.3, .68, 1.2, 1.78), (-1.62, .58, 1.2, 1.26)], wheel=.38, axles=(1.45, -1.30)),
        'van': dict(L=4.7, body=[(2.34, .70, .40, .90), (2.24, .86, .30, 1.05), (1.75, .94, .26, 1.12), (1.2, .96, .24, 1.96), (.7, .96, .24, 2.10), (-1., .96, .24, 2.12), (-2.2, .95, .26, 2.08), (-2.34, .90, .34, 2.0)], cabin=[(1.80, .80, 1.10, 1.14), (1.28, .80, 1.10, 1.90), (.62, .972, 1.16, 1.80), (.55, .972, 1.16, 1.78)], wheel=.34, axles=(1.52, -1.35)),
        'truck': dict(L=7.0, body=[(3.45, .88, .55, 1.30), (3.35, 1.0, .45, 1.45), (2.6, 1.02, .45, 1.55), (1.95, 1.04, .45, 2.35), (1.35, 1.04, .45, 2.45), (1.2, 1.0, .50, 2.40)], cabin=[(2.62, .90, 1.5, 1.58), (2.02, .90, 1.5, 2.25), (1.5, 1.052, 1.55, 2.2), (1.42, 1.052, 1.55, 2.2)], wheel=.48, axles=(2.55, -1.9, -2.95))}
def car(at, turn=0., kind='1970', color='#2a3b46', lights=False, m=None):
    """kind: 1930, 1950, 1970, modern, van, truck. turn is where it is heading. Returns dict(all, wheels, lights). Drive it with move(c['all'], ...)."""
    S = CARS[kind]; X = lambda x, y=0, z=0: R(at, turn, x, y, z); m = m or mat('car ' + color, 'paint', color, rough=.22, wear=.05, dirt=.25, coat=.8); gl = M('plastic', '#07090b', rough=.05, wear=0, dirt=.05); ch = M('chrome'); ru = M('rubber'); ps = []; T = -turn
    fix = lambda o: (setattr(o, 'rotation_euler', (0, 0, -rad(turn))), setattr(o, 'location', X(0)))[0] or o
    def sk(sts, mm, r, name, sub=2): return fix(loft([[(-x, y, z) for x, y, z in _ring(w, a, b, p, r)] for p, w, a, b in sts], mm, name, sub=sub))
    ps.append(sk(S['body'], m, .16, 'body')); cb = sk(S['cabin'], [m, gl], .065, 'cabin'); ps.append(cb); k = len(S['cabin']) - 1
    for i, f in enumerate(cb.data.polygons[:k * 20]): j, e = divmod(i, 20); f.material_index = int((e == 4 and j in (0, k - 1)) or (e in (9, 19) and 0 < j < k - 1))
    if kind not in ('van', 'truck'): ps += [box((.012, .07, S['cabin'][2][3] - S['cabin'][2][2] - .12), X(q * (S['cabin'][2][1] + .001), (S['cabin'][1][0] + S['cabin'][3][0]) / 2, S['cabin'][2][2] + .06), m, turn, .003) for q in (1, -1)]
    if kind == 'truck': ps += [box((2.2, 4.9, 2.3), X(0, -1.15, .95), M('paint', '#6d6a5e', wear=.6), turn, .03), box((.9, 6.4, .2), X(0, -.2, .62), M('iron'), turn)]
    fz, bz = S['body'][0], S['body'][-1]; hh = (fz[2] + fz[3]) / 2 + .04; g = glow('headlamp', '#fff0cf', 40. if lights else .0); hl = g if lights else M('chrome'); rd = glow('tail lamp', '#ff2010', 7. if lights else .0) if lights else M('plastic', '#5a0f0c', rough=.15); L = []; wx = fz[1] * .74
    if kind == '1930': wx = .56; hh = .98; ps += [rod(X(-.56, 1.98, .92), X(.56, 1.98, .92), .015, ch)] + [box((.62, .05, .74), X(0, 2.05, .48), ch, turn, .03)]
    for q in (1, -1):
        y = fz[0] + (.02 if kind != '1930' else .02); o = lathe([(.095, 0), (.10, .02), (.085, .05), (0, .06)], (0, 0, 0), hl); o.rotation_euler = V(R((0, 0, 0), turn, 0, 1)).to_track_quat('Z', 'Y').to_euler(); o.location = X(q * wx, y - .05, hh); rm = lathe([(.095, 0), (.115, .0), (.115, .05), (.098, .055)], (0, 0, 0), ch); rm.rotation_euler = o.rotation_euler; rm.location = o.location; ps += [o, rm, box((.16, .05, .11), X(q * bz[1] * .82, bz[0] - .0, (bz[2] + bz[3]) / 2 + .02), rd, turn, .02)]
        if lights: l = spot(X(q * wx, y + .04, hh), X(q * wx * 1.1, y + 12, 0), 62, '#ffe9c4', 500, .7, .05, 'headlight'); ps.append(l); L.append(l)
    if kind != '1930': ps += [box((fz[1] * 2.05, .10, .10), X(0, fz[0] + .03, fz[2] + .02), ch if kind in ('1950', '1970') else M('plastic', '#1b1d1f'), turn, .03), box((bz[1] * 2.05, .10, .10), X(0, bz[0] - .03, bz[2] + .0), ch if kind in ('1950', '1970') else M('plastic', '#1b1d1f'), turn, .03)] + [box((fz[1] * 1.0, .03, .012), X(0, fz[0] + .012, hh - .06 + .028 * i), ch, turn, .002) for i in range(5)] + [box((.30, .012, .10), X(0, bz[0] - .012, bz[2] + .16), M('paint', '#c9c4a8'), turn)]
    W = []; r = S['wheel']; tw = S['body'][3][1]
    for y in S['axles']:
        for q in (1, -1):
            w = [lathe([(r * .62, -.10), (r * .97, -.10), (r, -.07), (r, .07), (r * .97, .10), (r * .62, .10)], (0, 0, 0), ru, 40), lathe([(r * .64, -.08), (r * .60, .02), (r * .30, .05), (r * .12, .08), (0, .085)], (0, 0, 0), ch if kind != 'truck' else M('iron'), 32)]; h = bpy.data.objects.new('wheel', None); FILM['col'].objects.link(h)
            for o in w: o.parent = h
            h.rotation_mode = 'QUATERNION'; h.rotation_quaternion = V(R((0, 0, 0), turn, q, 0)).to_track_quat('Z', 'Y'); h.location = X(q * (tw - .055), y, r); W.append(h); ps.append(h); a = lathe([(r * 1.16, 0), (r * 1.16, .02), (0, .02)], (0, 0, 0), M('plastic', '#050505', rough=.9), 36); a.rotation_mode = 'QUATERNION'; a.rotation_quaternion = h.rotation_quaternion; a.location = X(q * (tw - .012), y, r + .03) if kind != '1930' else X(0, y, r); ps.append(a)
            if kind == '1930': k = 14; f = loft([[(-(q * .80 + s * .17), y + (r + .10) * math.cos(a), max(.34, r + (r + .10) * math.sin(a)) + z) for s, z in ((-1, 0), (1, -.03), (1, .0), (-1, .03))] for a in [math.pi * (i / k * 1.06 - .03) for i in range(k + 1)]], m, 'fender', sub=1); fix(f); ps.append(f)
    if kind == '1930': ps += [box((.24, 1.5, .04), X(q * .82, .05, .40), M('rubber'), turn) for q in (1, -1)]
    return dict(all=whole('car', ps, at, turn), wheels=W, lights=L)
def roll(c, path, ease='smooth'):
    """Drive a car along {frame: (x, y, z)} in a straight line with its wheels turning."""
    fs = sorted(path); d = 0.
    for a, b in zip(fs, fs[1:]): d += (V(path[b]) - V(path[a])).length
    K.move(c['all'], path, ease); return c
def train(at, turn=0., kind='diesel', coaches=2, color='#1f3a2c', lit=False, light=True):
    """at is the front of the engine, on the track's middle line. kind: diesel, steam, metro. Stands on rails() .32 high. Returns dict(all, light, length)."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z + .32); m = mat('engine ' + color, 'paint', color, rough=.34, wear=.25, dirt=.5, coat=.3); k = M('iron', '#151617'); gl = glow('carriage window', '#ffd59a', 2.2) if lit else M('plastic', '#07090b', rough=.06); ps = []; L = None; y0 = 0.
    fix = lambda o: (setattr(o, 'rotation_euler', (0, 0, -rad(turn))), setattr(o, 'location', X(0, 0, 0)))[0] or o; ring = lambda w, a, b, y, r: [(-x, q, z) for x, q, z in _ring(w, a, b, y, r)]
    def bogie(y): 
        ps.append(box((1.9, 2.9, .35), X(0, y, .42), k, turn, .04))
        for a in (-1, 0, 1):
            for q in (1, -1): o = lathe([(.46, -.05), (.48, -.03), (.46, .06), (.36, .07), (.30, .03), (.10, .06), (0, .06)], (0, 0, 0), M('steel', '#6d6f70'), 30); o.rotation_euler = V(R((0, 0, 0), turn, q, 0)).to_track_quat('Z', 'Y').to_euler(); o.location = X(q * .74, y + a * 1.0, .46); ps.append(o)
    if kind == 'steam':
        ps.append(fix(loft([[(.78 * math.cos(6.283 * i / 24), y, 2.05 + .78 * math.sin(6.283 * i / 24)) for i in range(24)] for y in (-.7, -.75, -4., -6.6)], M('paint', '#141616', rough=.3), 'boiler', sub=0))); ps += [box((2.5, 2.0, 2.5), X(0, -7.6, 1.0), m, turn, .05), box((2.7, 2.6, .10), X(0, -7.6, 3.5), k, turn, .04), box((2.3, 8.2, .16), X(0, -4.2, 1.02), k, turn), lathe([(.20, 0), (.18, .5), (.24, .56), (.20, .6)], X(0, -1.3, 2.78), k), lathe([(.26, 0), (.26, .25), (.12, .42), (0, .44)], X(0, -3.6, 2.8), M('brass')), box((2.4, .12, .45), X(0, .0, .72), M('paint', '#7a1d18'), turn)]
        for y in (-3.0, -4.7, -6.4):
            for q in (1, -1): o = lathe([(.80, -.05), (.82, -.02), (.80, .06), (.72, .06), (.70, .01), (.16, .02), (.14, .10), (0, .10)], (0, 0, 0), M('paint', '#7a1d18'), 40); o.rotation_euler = V(R((0, 0, 0), turn, q, 0)).to_track_quat('Z', 'Y').to_euler(); o.location = X(q * .76, y, .82); ps.append(o)
        ps += [box((.06, 3.7, .12), X(q * .90, -4.7, .62), M('steel'), turn, .01) for q in (1, -1)]; bogie(-1.4); hz = 2.05; hy = .02; y0 = -8.8
    else:
        nose = [(0, 1.0, .95, 2.05), (-.10, 1.18, .85, 2.25), (-.7, 1.30, .80, 2.35), (-1.6, 1.34, .80, 2.40), (-1.65, 1.34, .80, 2.45), (-2.1, 1.36, .80, 3.5), (-2.6, 1.36, .80, 3.72), (-15, 1.36, .80, 3.72), (-15.4, 1.34, .85, 3.65)] if kind == 'diesel' else [(0, 1.16, .85, 2.7), (-.12, 1.28, .80, 3.2), (-.4, 1.34, .80, 3.5), (-15.2, 1.34, .80, 3.55), (-15.4, 1.30, .85, 3.5)]
        ps.append(fix(loft([ring(w, a, b, y, .30) for y, w, a, b in nose], m, 'engine', sub=1))); hz = 1.55; hy = .02; y0 = -15.8; ps.append(box((2.4, .16, .5), X(0, .06, .62), M('paint', '#7a1d18' if kind == 'diesel' else '#26292b'), turn, .02)); bogie(-3.2); bogie(-12.2)
        if kind == 'diesel': ps += [box((.52, .06, .50), X(q * .62, -1.86, 2.82), gl, turn, .03) for q in (1, 0, -1)] + [box((.03, .9, .5), X(q * 1.36, -3.2, 2.7), gl, turn, .01) for q in (1, -1)] + [box((.03, 1.6, .7), X(q * 1.365, y, 2.0), k, turn, .01) for q in (1, -1) for y in (-6, -8.4, -10.8)]
        else: ps += [box((.95, .05, .85), X(q * .58, -.02, 2.05), gl, turn, .04) for q in (1, -1)]
    for c in range(coaches):
        ps.append(fix(loft([ring(1.36, .80, 3.70, y, .34) for y in (y0, y0 - .1, y0 - 18.9, y0 - 19)], mat('coach ' + color, 'paint', '#4a1c1f' if kind != 'metro' else color, rough=.35, wear=.2, dirt=.5), 'coach', sub=1))); ps += [box((.03, 1.25, .82), X(q * 1.36, y0 - 1.9 - 1.9 * i, 2.02), gl, turn, .02) for q in (1, -1) for i in range(9)]; bogie(y0 - 2.8); bogie(y0 - 16.2); y0 -= 19.6
    if light: g = glow('headlight', '#fff1d0', 60.); o = lathe([(.13, 0), (.13, .05), (0, .07)], (0, 0, 0), g); o.rotation_euler = V(R((0, 0, 0), turn, 0, 1)).to_track_quat('Z', 'Y').to_euler(); o.location = X(0, hy, hz); ps.append(o); L = spot(X(0, hy + .12, hz), X(0, 30, .2), 44, '#fff0d2', 5200, .8, .10, 'headlight'); ps.append(L)
    return dict(all=whole('train', ps, at, turn), light=L, length=-y0)
def ship(at, turn=0., length=60, kind='cargo', color='#2b2f33', lit=True):
    """kind: cargo, liner, boat (small wooden), sail. at is the middle at the waterline. turn is where the bow points."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); L = length; b = L * (.085 if kind in ('cargo', 'liner') else .15); h = L * (.07 if kind != 'boat' else .10); m = mat('hull ' + color, 'paint' if kind != 'boat' else 'planks', color, wear=.5, dirt=.6); ps = []; st = []
    for t, w, k in ((-.5, .55, 1.05), (-.46, .82, 1.0), (-.3, .97, .95), (0, 1, .95), (.25, .96, 1.0), (.38, .72, 1.12), (.46, .36, 1.26), (.5, .04, 1.36)): st.append([(-s * b * w * q, t * L + (.035 * L * z if t > .4 else 0), (z - .45) * h * k * 1.6) for s, q, z in ((1, 1, 1), (1, .98, .6), (1, .80, .2), (1, .3, 0), (-1, .3, 0), (-1, .80, .2), (-1, .98, .6), (-1, 1, 1))])
    o = loft(st, m, 'hull', sub=2); o.location = X(0); o.rotation_euler = (0, 0, -rad(turn)); ps.append(o); dk = .9 * h; g = glow('porthole', '#ffd59a', 3.) if lit else M('plastic', '#07090b', rough=.06); wt = M('paint', '#c9c6ba', wear=.4)
    if kind in ('cargo', 'liner'):
        lv = 3 if kind == 'cargo' else 4; y0, l0 = (-.30 * L, .16 * L) if kind == 'cargo' else (-.02 * L, .52 * L)
        for i in range(lv): w = b * 1.75 * (1 - .10 * i); l = l0 * (1 - .10 * i); ps.append(box((w, l, 2.5), X(0, y0, dk + 2.5 * i), wt, turn, .05)); ps += [box((.05, .5, .5), X(q * w / 2, y0 - l / 2 + 1 + 1.5 * j, dk + 2.5 * i + 1.1), g, turn, 0) for q in (1, -1) for j in range(int((l - 1) / 1.5))]
        for y in ((y0,) if kind == 'cargo' else (y0 + .14 * L, y0, y0 - .14 * L)): ps.append(lathe([(L * .017, 0), (L * .016, L * .075), (L * .017, L * .076), (0, L * .076)], X(0, y, dk + 2.5 * lv), M('paint', '#7a2a1c')))
        ps += [rod(X(0, y, dk), X(0, y, dk + L * .20), L * .003, M('paint', '#8a7a52')) for y in (.32 * L, .08 * L if kind == 'cargo' else -.40 * L)]
    elif kind == 'sail':
        for y, k in ((.24, .8), (-.02, 1.), (-.28, .75)):
            ps.append(rod(X(0, y * L, 0), X(0, y * L, L * .72 * k), L * .006, M('planks', '#5b4630'), L * .003))
            for a, z0, w in ((0, .16, .30), (1, .34, .25), (2, .51, .19)): z = z0 * L * k; hh = .16 * L * k; W = w * L * k; ps += [rod(X(-W / 2, y * L, z + hh), X(W / 2, y * L, z + hh), L * .0025, M('planks', '#5b4630')), (lambda s: (setattr(s, 'location', X(0, y * L, z)), setattr(s, 'rotation_euler', (0, 0, -rad(turn))), s)[2])(put('sail', [(-(u - .5) * W * (1.06 - .06 * v), .10 * W * math.sin(math.pi * u) * math.sin(math.pi * v) + .02 * W, v * hh) for v in np.linspace(0, 1, 7) for u in np.linspace(0, 1, 9)], [(j * 9 + i, j * 9 + i + 1, (j + 1) * 9 + i + 1, (j + 1) * 9 + i) for j in range(6) for i in range(8)], M('cotton', '#b9ae93'), soft=True))]
        ps.append(rod(X(0, .46 * L, h * .9), X(0, .66 * L, h * 1.9), L * .004, M('planks', '#5b4630'), L * .002))
    else: ps += [box((b * 1.5, .22, .04), X(0, y * L, h * .45), M('planks'), turn) for y in (-.25, .02, .26)]
    return dict(all=whole('ship', ps, at, turn), deck=dk)
def plane(at, turn=0., kind='jet', span=34, color='#c9ccce', lit=True):
    """kind: jet, prop. at is the middle of the body. Returns dict(all, props)."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); k = span / 34; m = mat('plane ' + color, 'steel' if kind == 'prop' else 'paint', color, rough=.30, wear=.1, dirt=.2); g = glow('cabin window', '#ffe2b0', 3.) if lit else M('plastic', '#07090b', rough=.06); ps = []; P = []; L = 36 * k; r = 1.9 * k
    st = [(.5, .03, -.25), (.485, .35, -.2), (.45, .72, -.1), (.40, .95, 0), (.33, 1, 0), (-.18, 1, 0), (-.32, .80, .16), (-.44, .42, .42), (-.5, .12, .62)]; o = loft([[(-r * s * math.cos(6.283 * i / 24), y * L, r * (s * math.sin(6.283 * i / 24) + z)) for i in range(24)] for y, s, z in st], m, 'body', sub=1); o.location = X(0); o.rotation_euler = (0, 0, -rad(turn)); ps.append(o); sw = .34 if kind == 'jet' else .06
    def wing(root, tip, half, y, z, dih, sweep, up=False):
        for q in ((1, -1) if not up else (1,)):
            f = lambda c, yy, s, zz: [(-(s * q) if not up else -(t_), yy + c * (.5 - u), zz + (t_ if not up else 0)) for u, t_ in ((0, 0), (.08, .05 * c), (.35, .065 * c), (1, 0), (.4, -.03 * c), (.08, -.03 * c))]; A = f(root, y, r * .4, z); Bz = f(tip, y - half * sweep, half, z + half * dih); 
            if up: A = [(a[0], a[1], z) for a in A]; Bz = [(a[0], a[1], z + half) for a in Bz]
            w = loft([A, Bz], m, 'wing', sub=0); w.location = X(0); w.rotation_euler = (0, 0, -rad(turn)); ps.append(w)
    wing(7.2 * k, 2.4 * k, span / 2, 2.6 * k, -.9 * k, .07, sw + .12); wing(3.6 * k, 1.5 * k, span * .19, -14.6 * k, r * .7, .08, sw + .1); wing(4.8 * k, 2.2 * k, 5.6 * k, -13.4 * k, r * .7, 0, .75, True)
    for q in (1, -1):
        ps += [box((.03, .24 * k, .36 * k), X(q * r * .985, L * (.36 - .0215 * i), .30 * k), g, turn, 0) for i in range(28)]
        for e in ((.34,) if kind == 'jet' else (.27, .52)): x, y = q * span / 2 * e, 2.6 * k - span / 2 * e * (sw + .12) + 2.9 * k; z = -1.9 * k if kind == 'jet' else -.55 * k; c = lathe([(.55, 0), (.92, .3), (1.0, 1.6), (.9, 3.2), (.5, 4.6), (0, 4.7)] if kind == 'jet' else [(0, -.3), (.55, .1), (.75, .8), (.7, 2.6), (.2, 3.6)], (0, 0, 0), m); c.scale = (k,) * 3; c.rotation_euler = V(R((0, 0, 0), turn, 0, -1)).to_track_quat('Z', 'Y').to_euler(); c.location = X(x, y, z); ps.append(c)
        if kind == 'prop':
            for e in (.27, .52): h = whole('propeller', [box((.16 * k, .05 * k, 1.75 * k), X(q * span / 2 * e, 2.6 * k - span / 2 * e * (sw + .12) + 3.2 * k, -.55 * k), M('steel', '#3a3d40'), turn)], X(q * span / 2 * e, 2.6 * k - span / 2 * e * (sw + .12) + 3.2 * k, -.55 * k), turn); P.append(h); ps.append(h)
    ps.append(box((1.9 * k, .05, .5 * k), X(0, L * .437, .62 * k), M('plastic', '#07090b', rough=.05), turn)); return dict(all=whole('plane', ps, at, turn), props=P)
