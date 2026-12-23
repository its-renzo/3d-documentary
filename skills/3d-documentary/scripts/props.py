"""Ready-made rooms, furniture, lamps and streets. Every one returns an object (or a small dict of them) you can move, hide or point at.

Copy any of these into a scene file and change it when the story needs something particular. at is the middle of the underside,
turn the compass direction the front faces."""
import bpy, math, random
from mathutils import Vector, Matrix
from surfaces import *
import kit as K
from kit import V, rad, box, rod, ball, lathe, slab, pipe, sheet, words, clone, attach, put, loft, bulb, spot, soft, spin, _light, FILM
_M = {}
def M(kind, color=None, **k):
    """A shared material, made once per film."""
    key = (kind, color, tuple(sorted(k.items(), key=str)))
    if key not in _M: _M[key] = mat('%s %s' % (kind, color or ''), kind, color, **k)
    return _M[key]
def R(at, turn, x=0., y=0., z=0.):
    """A point given in a thing's own space: x to its right as you face it, y towards its front, z up."""
    a = rad(turn); return (at[0] + y * math.sin(a) - x * math.cos(a), at[1] + y * math.cos(a) + x * math.sin(a), (at[2] if len(at) > 2 else 0.) + z)
def whole(name, objs, at, turn=0.):
    """Tie parts to one handle, so moving the handle moves the thing."""
    e = bpy.data.objects.new(name, None); FILM['col'].objects.link(e); e.location = (at[0], at[1], at[2] if len(at) > 2 else 0); e.rotation_euler = (0, 0, -rad(turn)); e.empty_display_size = .1
    for o in objs:
        if o is not None and o.parent is None: attach(o, e)
    return e

def held(o, hold, bar, r, level=False):
    """Tell hands how to take this: where to close round it, which way that part runs, how thick it is, and whether to keep it upright."""
    o['hold'] = hold; o['bar'] = bar; o['grip'] = float(r); o['level'] = int(level); return o

# ------------------------------------------------------------------ rooms
def wall(a, b, height=2.8, m=None, thick=.18, holes=(), z=0., name='wall'):
    """A wall from a to b, seen from its right-hand side. holes are (distance along, height from floor, width, height)."""
    a, b = V(a[0], a[1], 0), V(b[0], b[1], 0); d = b - a; L = d.length; X = sorted({0., L, *[h[0] for h in holes], *[h[0] + h[2] for h in holes]}); Z = sorted({0., height, *[h[1] for h in holes], *[h[1] + h[3] for h in holes]}); vs = []; fs = []
    solid = lambda i, j: 0 <= i < len(X) - 1 and 0 <= j < len(Z) - 1 and not any(h[0] - 1e-6 <= (X[i] + X[i + 1]) / 2 <= h[0] + h[2] and h[1] - 1e-6 <= (Z[j] + Z[j + 1]) / 2 <= h[1] + h[3] for h in holes)
    def q(*p): n = len(vs); vs.extend(p); fs.append((n, n + 1, n + 2, n + 3))
    for i in range(len(X) - 1):
        for j in range(len(Z) - 1):
            if not solid(i, j): continue
            x0, x1, z0, z1 = X[i], X[i + 1], Z[j], Z[j + 1]; q((x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)); q((x1, thick, z0), (x0, thick, z0), (x0, thick, z1), (x1, thick, z1))
            if not solid(i - 1, j): q((x0, thick, z0), (x0, 0, z0), (x0, 0, z1), (x0, thick, z1))
            if not solid(i + 1, j): q((x1, 0, z0), (x1, thick, z0), (x1, thick, z1), (x1, 0, z1))
            if not solid(i, j + 1): q((x0, 0, z1), (x1, 0, z1), (x1, thick, z1), (x0, thick, z1))
            if not solid(i, j - 1): q((x0, thick, z0), (x1, thick, z0), (x1, 0, z0), (x0, 0, z0))
    o = put(name, vs, fs, m); o.location = (a.x, a.y, z); o.rotation_euler = (0, 0, math.atan2(d.y, d.x)); return o
def room(size=(5, 4, 2.8), at=(0, 0, 0), walls=None, floor=None, ceiling=None, doors=(), windows=(), skirting='#2c2723', cornice=False, name='room', open_to=''):
    """Four walls, floor and ceiling. Walls are 'N', 'E', 'S', 'W'. doors: (wall, distance from the wall's left end as seen from inside, width, height).
    windows: (wall, distance, sill height, width, height). Leave walls out with open_to='S'. Returns every part by name."""
    w, d, h = size; x, y = at[0], at[1]; z = at[2] if len(at) > 2 else 0.; walls = walls or M('plaster'); floor = floor or M('concrete'); ceiling = ceiling or M('plaster', '#8f8d86'); P = {}
    ends = {'N': ((x - w / 2, y + d / 2), (x + w / 2, y + d / 2)), 'E': ((x + w / 2, y + d / 2), (x + w / 2, y - d / 2)), 'S': ((x + w / 2, y - d / 2), (x - w / 2, y - d / 2)), 'W': ((x - w / 2, y - d / 2), (x - w / 2, y + d / 2))}
    for s, (a, b) in ends.items():
        if s in open_to: continue
        hs = [(q[1], 0., q[2], q[3]) for q in doors if q[0] == s] + [(q[1], q[2], q[3], q[4]) for q in windows if q[0] == s]; P[s] = wall(a, b, h, walls, .18, hs, z, name + ' wall ' + s)
        if skirting:
            sk = M('paint', skirting); D = V(*b) - V(*a); L = D.length; u = D / L; nn = V(u.y, -u.x); cuts = sorted([(q[0], q[0] + q[2]) for q in hs if q[1] < .1]); p = 0.
            for c0, c1 in cuts + [(L, L)]:
                if c0 - p > .05: m0 = V(*a) + u * (p + c0) / 2 + nn * .010; o = box((c0 - p, .02, .11), (m0.x, m0.y, z), sk, bevel=.004, name='skirting'); o.rotation_euler = (0, 0, math.atan2(u.y, u.x)); attach(o, P[s])
                p = c1
            if cornice: m0 = V(*a) + u * L / 2 + nn * .05; o = box((L, .1, .09), (m0.x, m0.y, z + h - .09), ceiling, bevel=.03, name='cornice'); o.rotation_euler = (0, 0, math.atan2(u.y, u.x)); attach(o, P[s])
    P['floor'] = box((w + .36, d + .36, .12), (x, y, z - .12), floor, bevel=0, name=name + ' floor'); P['ceiling'] = box((w + .36, d + .36, .12), (x, y, z + h), ceiling, bevel=0, name=name + ' ceiling'); P['at'] = (x, y, z); P['size'] = size
    def spot_on(s, along, up=0., off=0.): a, b = ends[s]; u = (V(*b) - V(*a)).normalized(); n = V(u.y, -u.x); p = V(*a) + u * along + n * off; return (p.x, p.y, z + up)
    P['on'] = spot_on; P['turn'] = {'N': 180, 'E': 270, 'S': 0, 'W': 90}; return P
def door(at, turn=0., w=.86, h=2.04, kind='panel', m=None, open=0., hand='L', frame=True):
    """A door in its frame. Swing it with spin(door['leaf'], {f0: turn, f1: turn + 80}). kind: panel, plain, steel, cell, glass."""
    m = m or {'panel': M('paint', '#3b2a20', rough=.4), 'plain': M('varnish'), 'steel': M('paint', '#5d6a68', wear=.6), 'cell': M('paint', '#4a5450', wear=.6), 'glass': M('varnish')}[kind]; s = 1 if hand == 'L' else -1; ps = []; hinge = R(at, turn, -s * w / 2, 0, 0); X = lambda x, y=0, z=0: R(at, turn, x, y, z)
    if kind == 'cell':
        n = max(4, int(w / .115)); ps += [rod(X(-w / 2 + .03 + (w - .06) * i / n, 0, .02), X(-w / 2 + .03 + (w - .06) * i / n, 0, h - .02), .011, m, sides=12) for i in range(n + 1)] + [box((w, .018, .055), X(0, 0, z0), m, turn) for z0 in (.02, .72, 1.05, h - .08)] + [box((.10, .05, .20), X(s * (w / 2 - .07), 0, .92), m, turn)]
    else:
        ps.append(box((w - .006, .042, h - .012), X(0, 0, .008), m, turn, .003))
        if kind == 'panel': ps += [box((w * .34, .012, hh), X(xx, f * .022, zz), m, turn, .006) for xx in (-w * .22, w * .22) for zz, hh in ((.22, .62), (.98, .86)) for f in (1, -1)]
        if kind == 'steel': ps += [box((w * .9, .008, .02), X(0, f * .024, zz), m, turn) for zz in (.2, h - .25) for f in (1, -1)] + [ball(X(xx, .024, zz), .008, m, detail=8) for xx in (-w * .44, w * .44) for zz in [.1 + .19 * i for i in range(10)]]
        if kind == 'glass': ps.append(box((w * .62, .046, h * .42), X(0, 0, h * .50), glass('pane', rough=.25), turn, .001))
        b = M('brass'); kx = s * (w / 2 - .065); ps += [lathe([(.026, 0), (.026, .006), (.008, .008), (.008, .034), (.022, .040), (.027, .052), (.020, .066), (.0, .068)], X(kx, 0, 1.0), b, 24) for _ in (0, 1)]
        for q, f in zip(ps[-2:], (1, -1)): q.rotation_euler = V(R((0, 0, 0), turn, 0, f, 0)).to_track_quat('Z', 'Y').to_euler(); q.location = X(kx, f * .021, 1.0)
        ps.append(box((.03, .046, .14), X(kx, 0, .87), b, turn, .003))
    leaf = whole('door leaf', ps, hinge, turn); leaf.rotation_euler.z -= rad(open) * s; fr = []
    if frame: fm = M('paint', '#2c211a', rough=.45) if kind in ('panel', 'plain', 'glass') else m; fr = [box((.07, .24, h + .06), X(q * (w / 2 + .036), 0, 0), fm, turn) for q in (1, -1)] + [box((w + .15, .24, .07), X(0, 0, h + .002), fm, turn)]
    return dict(leaf=leaf, frame=whole('door frame', fr, at, turn) if fr else None, hinge=hinge, hand=s)
def window(at, turn=0., w=1.1, h=1.5, panes=(2, 3), m=None, pane=None, sill=True, depth=.10):
    """at is the middle of the sill. panes is (across, up). pane can be a glow material for a lit window."""
    m = m or M('paint', '#cfcabd', rough=.4); X = lambda x, y=0, z=0: R(at, turn, x, y, z); t = .05; ps = [box((t, depth, h), X(q * (w / 2 - t / 2)), m, turn) for q in (1, -1)] + [box((w, depth, t), X(0, 0, q), m, turn) for q in (0, h - t)]
    ps += [box((.022, .035, h - .06), X(-w / 2 + w * i / panes[0], 0, .03), m, turn, .003) for i in range(1, panes[0])] + [box((w - .06, .035, .022), X(0, 0, h * j / panes[1] - .011), m, turn, .003) for j in range(1, panes[1])]; ps.append(box((w - .04, .004, h - .04), X(0, -.005, .02), pane or M('glass'), turn, 0, 'glass'))
    if sill: ps.append(box((w + .12, .26, .035), X(0, .08, -.035), m, turn, .006))
    return whole('window', ps, at, turn)
def stairs(at, turn=0., steps=12, rise=.175, going=.27, width=1.1, m=None, rail=False):
    """Climbs away from you in the direction turn. Returns the object; the top is steps*rise up and steps*going along."""
    m = m or M('concrete'); ps = [box((width, going + .02, rise * (i + 1)), R(at, turn, 0, going * (i + .5)), m, turn, .006, 'step') for i in range(steps)]
    if rail: s = M('paint', '#23282a'); q = width / 2 - .04; ps += [rod(R(at, turn, q, going * (i + .5), rise * (i + 1)), R(at, turn, q, going * (i + .5), rise * (i + 1) + .9), .011, s) for i in range(0, steps, 2)] + [rod(R(at, turn, q, going * .5, rise + .9), R(at, turn, q, going * (steps - .5), rise * steps + .9), .02, s)]
    return whole('stairs', ps, at, turn)

# ------------------------------------------------------------------ furniture
def table(at, size=(1.4, .8, .75), turn=0., m=None, leg=.055, top=.035, apron=True):
    m = m or M('wood'); w, d, h = size; X = lambda x, y, z=0: R(at, turn, x, y, z); ps = [box((w, d, top), X(0, 0, h - top), m, turn, .006)] + [box((leg, leg, h - top), X(a * (w / 2 - leg), b * (d / 2 - leg)), m, turn) for a in (1, -1) for b in (1, -1)]
    if apron: ps += [box((w - .16, .022, .09), X(0, b * (d / 2 - leg), h - top - .09), m, turn) for b in (1, -1)] + [box((.022, d - .16, .09), X(a * (w / 2 - leg), 0, h - top - .09), m, turn) for a in (1, -1)]
    return whole('table', ps, at, turn)
def desk(at, turn=0., size=(1.5, .75, .76), m=None):
    """An office desk with two drawer stacks. You sit on the side turn points to."""
    m = m or M('varnish'); w, d, h = size; X = lambda x, y, z=0: R(at, turn, x, y, z); b = M('brass'); ps = [box((w, d, .035), X(0, 0, h - .035), m, turn, .006), box((w - .1, .02, h - .12), X(0, -d / 2 + .05, .08), m, turn)]
    for a in (1, -1):
        ps.append(box((.38, d - .1, h - .1), X(a * (w / 2 - .22), 0, .06), m, turn))
        for i in range(3): ps += [box((.33, .015, .185), X(a * (w / 2 - .22), d / 2 - .045, .09 + .20 * i), m, turn, .005), pipe([X(a * (w / 2 - .22) - .05, d / 2 - .035, .18 + .2 * i), X(a * (w / 2 - .22) - .05, d / 2 - .012, .18 + .2 * i), X(a * (w / 2 - .22) + .05, d / 2 - .012, .18 + .2 * i), X(a * (w / 2 - .22) + .05, d / 2 - .035, .18 + .2 * i)], .005, b)]
    return whole('desk', ps, at, turn)
def chair(at, turn=0., kind='wood', m=None, seat=.45):
    """turn is where someone sitting on it would look. kind: wood, office, metal, arm. p.sit(chair) sits on it."""
    o = _chair(at, turn, kind, m, seat); o['seat'] = .47 if kind == 'arm' else seat; return o
def _chair(at, turn, kind, m, seat):
    X = lambda x, y, z=0: R(at, turn, x, y, z)
    if kind == 'arm':
        m = m or M('leather'); return whole('armchair', [box((.80, .78, .24), X(0, 0, .14), m, turn, .05), box((.56, .60, .14), X(0, .06, .33), m, turn, .05), box((.80, .20, .82), X(0, -.31, .14), m, turn, .07)] + [box((.15, .72, .46), X(a * .325, .02, .14), m, turn, .06) for a in (1, -1)] + [rod(X(a * .3, b * .3, 0), X(a * .3, b * .3, .15), .022, M('wood')) for a in (1, -1) for b in (1, -1)], at, turn)
    if kind == 'office':
        m = m or M('leather', '#241d19'); s = M('steel'); ps = [box((.48, .46, .08), X(0, 0, seat - .08), m, turn, .03), box((.44, .07, .50), X(0, -.235, seat + .12), m, turn, .03), rod(X(0, 0, .1), X(0, 0, seat - .08), .025, s), box((.05, .03, .3), X(0, -.24, seat - .06), s, turn)]
        for i in range(5): a = i * 72; ps += [rod(X(0, 0, .11), X(.27 * math.sin(rad(a)), .27 * math.cos(rad(a)), .06), .016, s), ball(X(.27 * math.sin(rad(a)), .27 * math.cos(rad(a)), .028), .028, M('rubber'), detail=12)]
        return whole('chair', ps, at, turn)
    m = m or (M('wood') if kind == 'wood' else M('paint', '#6b7274')); s = m if kind == 'wood' else M('steel'); r = .019 if kind == 'wood' else .011; ps = [box((.42, .42, .03), X(0, 0, seat - .03), m, turn, .012)] + [rod(X(a * .18, .18, 0), X(a * .17, .17, seat - .02), r * .8, s, r) for a in (1, -1)] + [rod(X(a * .19, -.21, 0), X(a * .17, -.18, seat), r * .8, s, r) for a in (1, -1)] + [rod(X(a * .17, -.18, seat), X(a * .17, -.25, seat + .46), r, s, r * .8) for a in (1, -1)]
    ps += [box((.36, .02, .075), X(0, -.20 - .055 * q, seat + .10 + .14 * q), m, turn, .008) for q in (0, 1, 2)] if kind == 'wood' else [box((.38, .018, .22), X(0, -.235, seat + .24), m, turn, .01)]; ps += [rod(X(a * .18, .17, .20), X(a * .185, -.2, .20), r * .6, s) for a in (1, -1)]; return whole('chair', ps, at, turn)
def bed(at, turn=0., size=(.92, 1.95), m=None, sheets='#c9c3b3', blanket='#4b5148', pillow=True, iron=True):
    """turn is where the feet point. Returns dict(frame, mattress, pillow, blanket). The mattress top is .51 high. blanket=None leaves it off, for somebody who lies in it."""
    m = m or M('paint', '#2b2f30', wear=.5); w, l = size; X = lambda x, y, z=0: R(at, turn, x, y, z); ps = []
    for e, h in ((-1, 1.0), (1, .78)): ps += [rod(X(a * w / 2, e * l / 2, 0), X(a * w / 2, e * l / 2, h), .019, m) for a in (1, -1)] + [rod(X(-w / 2, e * l / 2, h), X(w / 2, e * l / 2, h), .019, m)] + [rod(X(-w / 2 + w * i / 7, e * l / 2, .32), X(-w / 2 + w * i / 7, e * l / 2, h), .008, m) for i in range(1, 7)]
    ps += [box((.035, l, .05), X(a * w / 2, 0, .29), m, turn) for a in (1, -1)] + [box((w, l, .02), X(0, 0, .30), m, turn)]; mt = box((w - .04, l - .06, .19), X(0, 0, .32), M('cotton', sheets), turn, .05, 'mattress'); bl = box((w + .02, l * .62, .035), X(0, l * .17, .495), M('wool', blanket), turn, .015, 'blanket') if blanket else None; sides = [box((.02, l * .62, .20), X(a * (w / 2 + .012), l * .17, .32), M('wool', blanket), turn, .008) for a in (1, -1)] if blanket else []; pl = None
    if pillow: pl = ball(X(0, -l / 2 + .25, .56), .3, M('cotton', '#d9d4c6'), (1.05, .62, .27), 'pillow'); pl.rotation_euler = (0, 0, -rad(turn))
    return dict(frame=whole('bed', ps + [mt, bl, pl] + sides, at, turn), mattress=mt, pillow=pl, blanket=bl)
def cushion(size, at, m=None, turn=0., tilt=(0, 0), name='cushion'):
    """A stuffed thing with soft corners: pillow, cushion, sack, bag. size is (width, depth, thickness)."""
    w, d, h = size; n = 22; v = []; f = []; e = lambda t: max(0., 1 - abs(t) ** 2.6) ** .5
    for s in (1, -1):
        for j in range(n + 1):
            for i in range(n + 1): u, k = i / n * 2 - 1, j / n * 2 - 1; q = 1 - .07 * (u * k) ** 2 * 1.; t = e(u) * e(k); v.append((w / 2 * u * (1 - .05 * (1 - abs(k)) * abs(u)) * q, d / 2 * k * (1 - .05 * (1 - abs(u)) * abs(k)) * q, h / 2 + s * h / 2 * t + .006 * math.sin(u * 7 + k * 5) * t))
    k = (n + 1) ** 2; f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]; f += [tuple(k + x for x in q[::-1]) for q in f]; o = put(name, v, f, m or M('cotton', '#d9d4c6'), at, turn, soft=True, sub=1, tilt=tilt); w = o.modifiers.new('close', 'WELD'); w.merge_threshold = .002; o.modifiers.move(1, 0); return o
def shelf(at, turn=0., size=(1.0, .3, 1.9), levels=5, fill='books', m=None, seed=1):
    """fill: books, boxes, files, bottles or None."""
    m = m or M('wood'); w, d, h = size; X = lambda x, y, z=0: R(at, turn, x, y, z); q = random.Random(seed); ps = [box((.03, d, h), X(a * w / 2, 0), m, turn) for a in (1, -1)] + [box((w, .015, h), X(0, -d / 2 + .01), m, turn, 0)] + [box((w, d, .025), X(0, 0, (h - .03) * i / (levels - 1)), m, turn) for i in range(levels)]; gap = (h - .03) / (levels - 1)
    pal = ['#5b2a22', '#2c3a4a', '#4a4632', '#6e5a3a', '#273329', '#7c7364', '#3a2a35']
    for i in range(levels - 1):
        x = -w / 2 + .03; z = gap * i + .025
        while fill and x < w / 2 - .06:
            if fill == 'books': t = q.uniform(.02, .05); hh = gap * q.uniform(.6, .86); o = box((t, d * q.uniform(.6, .8), hh), X(x + t / 2, .01, z), M('card', q.choice(pal)), turn, .002, 'book'); x += t + .001 + (.05 if q.random() < .06 else 0)
            elif fill == 'files': t = q.uniform(.06, .085); o = box((t, d * .85, gap * .82), X(x + t / 2, 0, z), M('card', q.choice(['#6b6a60', '#8a7f68', '#4d5a57'])), turn, .003); x += t + .002
            elif fill == 'bottles': t = .085; o = bottle(X(x + t / 2, 0, z), q.choice(['#1d3a22', '#4a2a10', '#2b3a40']), gap * .8); x += t + q.uniform(.005, .03)
            else: t = q.uniform(.2, .34); hh = gap * q.uniform(.45, .8); o = box((t, d * .85, hh), X(x + t / 2, 0, z), M('card'), turn, .004) if x + t < w / 2 else None; x += t + q.uniform(.01, .06)
            ps.append(o)
    return whole('shelf', ps, at, turn)
def cabinet(at, turn=0., size=(.46, .6, 1.32), drawers=4, m=None):
    m = m or M('paint', '#566059', wear=.5); w, d, h = size; X = lambda x, y, z=0: R(at, turn, x, y, z); s = M('steel'); ps = [box((w, d, h), X(0, 0), m, turn, .006)]; g = (h - .06) / drawers
    for i in range(drawers): z = .03 + g * i; ps += [box((w - .03, .016, g - .014), X(0, d / 2 + .006, z), m, turn, .004), box((.12, .022, .014), X(0, d / 2 + .024, z + g * .58), s, turn), box((.085, .006, .04), X(0, d / 2 + .015, z + g * .74), M('paper'), turn, 0)]
    return whole('cabinet', ps, at, turn)

# ------------------------------------------------------------------ small things
def cup(at, m=None, full='#1b0e07'):
    o = lathe([(.026, 0), (.034, .004), (.039, .05), (.040, .092), (.0375, .092), (.036, .05), (.032, .010), (0, .010)], at, m or M('porcelain', '#ddd8ca')); h = pipe([(at[0] + .036, at[1], at[2] + .075), (at[0] + .068, at[1], at[2] + .078), (at[0] + .070, at[1], at[2] + .025), (at[0] + .036, at[1], at[2] + .022)], .0055, m or M('porcelain', '#ddd8ca')); c = lathe([(.036, .074), (.0, .0741)], at, M('plastic', full, rough=.08)); return held(whole('cup', [o, h, c], at), (0, 0, .048), (0, 0, 1), .040, True)
def bottle(at, color='#1d3a22', h=.28, label=True):
    k = h / .28; b = bpy.data.materials.get('bottle ' + color) or mat('bottle ' + color, 'plastic', color, rough=.06, wear=0, dirt=.05); ps = [lathe([(r * k, z * k) for r, z in ((.030, 0), (.036, .005), (.037, .16), (.034, .185), (.016, .215), (.0135, .235), (.0135, .272), (.016, .273), (.016, .28), (0, .28))], at, b)]
    if label: ps.append(lathe([(.0374 * k, .05 * k), (.0374 * k, .13 * k)], at, M('paper', '#cdbf9a')))
    return held(whole('bottle', ps, at), (0, 0, .10 * k), (0, 0, 1), .037 * k, True)
def book(at, turn=0., size=(.15, .21, .03), color='#5b2a22'):
    w, d, t = size; X = lambda x, y, z=0: R(at, turn, x, y, z); return whole('book', [box((w, d, .003), X(0, 0, z), M('card', color), turn, .001) for z in (0, t - .003)] + [box((w - .008, d - .010, t - .006), X(-.002, 0, .003), M('paper'), turn, 0), box((.003, d, t), X(w / 2, 0), M('card', color), turn, .001)], at, turn)
def papers(at, n=6, size=(.21, .297), seed=1, spread=.03, turn=0., m=None):
    """A loose stack. The top sheet is the first in the returned list."""
    q = random.Random(seed); o = [sheet(*size, (at[0] + q.uniform(-spread, spread), at[1] + q.uniform(-spread, spread), at[2] + .0008 * (i + 1)), m or M('paper'), turn + q.uniform(-14, 14) * (spread > 0), flat=True, name='paper') for i in range(n)]; return o[::-1]
def document(at, lines, turn=0., size=(.21, .297), flat=True, title=None, m=None, ink='#1d1a17', seed=2, font=None, tiny=.0036):
    """A page you can read. lines is a list of strings; an empty string leaves a gap, '~' draws a line of unreadable small print."""
    p = sheet(*size, at, m or M('paper'), turn, flat=flat, name='page'); k = M('plastic', ink, rough=.8, wear=0, dirt=0); q = random.Random(seed); y = size[1] / 2 - .035; ps = []
    def line(t, h, y, x=0., al='CENTER'):
        o = words(t, (0, 0, 0), h, k, 180, .0002, flat=True, align=al, font=font); o.location = (x, y, .0007) if flat else (-x, -.0009, y + size[1] / 2); 
        if not flat: o.rotation_euler = (math.pi / 2, 0, math.pi) 
        ps.append(o)
    if title: line(title, .0075, y); y -= .022
    for t in lines:
        if t == '~': w = size[0] * .72 * q.uniform(.82, 1); o = box((w, .0012, .0002), (0, 0, 0), k, bevel=0); o.location = (-(size[0] * .36 - w / 2), y, .0006) if flat else ((size[0] * .36 - w / 2), -.0008, y + size[1] / 2); 
        if t == '~' and not flat: o.rotation_euler = (math.pi / 2, 0, 0)
        if t == '~': ps.append(o); y -= .0072
        elif t: line(t, tiny, y, -size[0] * .36, 'LEFT'); y -= tiny * 2.1
        else: y -= .009
    for o in ps: o.parent = p
    return p
def frame(at, w=.6, h=.45, turn=0., inside=None, m=None, edge=.04, glazed=False):
    """A picture frame hung on a wall. at is the middle of its lower edge, against the wall."""
    m = m or M('varnish'); X = lambda x, y=0, z=0: R(at, turn, x, y, z); ps = [box((edge, .028, h), X(q * (w - edge) / 2, .014), m, turn, .006) for q in (1, -1)] + [box((w, .028, edge), X(0, .014, q), m, turn, .006) for q in (0, h - edge)]; pic = sheet(w - edge, h - edge, X(0, .012, edge / 2), inside or M('paper', '#8b8067'), turn); ps.append(pic)
    if glazed: ps.append(box((w - edge, .002, h - edge), X(0, .02, edge / 2), M('glass'), turn, 0))
    return whole('frame', ps, at, turn)
def clock(at, turn=0., time='3:15', r=.15, m=None):
    """A wall clock. at is its centre. run_clock() makes time pass on it."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); k = M('plastic', '#111111'); fr = lathe([(r * 1.1, 0), (r * 1.12, .02), (r * 1.06, .042), (r, .044), (r, .030), (0, .030)], at, m or M('paint', '#1e2224')); fr.rotation_euler = V(R((0, 0, 0), turn, 0, 1, 0)).to_track_quat('Z', 'Y').to_euler(); fc = lathe([(r, .031), (0, .0312)], at, M('paper', '#e4ddca')); fc.rotation_euler = fr.rotation_euler; ps = [fr, fc]
    for i in range(12): a = rad(30 * i); ps.append(rod(X(r * .80 * math.sin(a), .032, r * .80 * math.cos(a)), X(r * .92 * math.sin(a), .032, r * .92 * math.cos(a)), .0026 if i % 3 else .0045, k, sides=6))
    H, Mi = map(int, time.split(':')); out = {}
    for n, a, l, t in (('hour', 30 * (H % 12) + Mi / 2, .52, .0050), ('minute', 6 * Mi, .82, .0035)): o = box((t * 2, .002, r * l), (0, 0, 0), k, bevel=0, name=n + ' hand'); o.rotation_mode = 'XYZ'; o.location = X(0, .036, 0); o.rotation_euler = (0, rad(-a if False else a), -rad(turn) + math.pi); out[n] = o; ps.append(o)
    out['all'] = whole('clock', ps, at, turn); return out
def run_clock(c, times, ease='line'):
    """Time passes on a clock: run_clock(c, {40: '12:15', 120: '12:32'}). Both hands turn, always forwards."""
    K = {}; last = None
    for f in sorted(times):
        H, Mi = map(int, times[f].split(':')); t = (H % 12) * 60 + Mi
        while last is not None and t < last: t += 720
        K[f] = last = t
    spin(c['minute'], {f: 6. * t for f, t in K.items()}, 'y', ease); spin(c['hour'], {f: t / 2 for f, t in K.items()}, 'y', ease); return c
def telephone(at, turn=0., color='#121212'):
    """An old desk phone with a dial. Returns dict(body, handset)."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); m = M('plastic', color, rough=.18, wear=.1); b = [loft([[X(sx * w, sy * d - s, z) for sx, sy in ((-1, -1), (0, -1.06), (1, -1), (1.04, 0), (1, 1), (0, 1.06), (-1, 1), (-1.04, 0))] for w, d, z, s in ((.092, .10, 0, 0), (.092, .10, .018, 0), (.072, .068, .07, .015), (.050, .034, .108, .034), (.048, .030, .112, .036))], m, sub=2)]
    for a in (1, -1): b += [box((.018, .05, .03), X(a * .045, -.035, .105), m, turn, .006)]
    dc = V(X(0, .034, .066)); n = V(R((0, 0, 0), turn, 0, .74, .67)).normalized(); q = n.to_track_quat('Z', 'Y'); d = lathe([(.040, 0), (.040, .006), (.036, .009), (.014, .009), (.013, .011), (0, .011)], dc, M('steel', '#a9acab')); d.rotation_euler = q.to_euler(); b.append(d)
    for i in range(10): a = rad(30 * i - 30); p = dc + q @ V(.027 * math.cos(a), .027 * math.sin(a), .0085); o = lathe([(.0058, 0), (.0058, .0012), (0, .0012)], p, M('plastic', '#0a0a0a'), 14); o.rotation_euler = q.to_euler(); b.append(o)
    hs = [pipe([X(-.088, -.035, .150), X(-.05, -.035, .166), X(0, -.035, .170), X(.05, -.035, .166), X(.088, -.035, .150)], .0135, m, sides=20)]
    for a in (1, -1): c = lathe([(.018, 0), (.029, .010), (.031, .030), (.026, .034), (0, .034)], X(a * .088, -.035, .158), m, 28); c.rotation_euler = (math.pi, 0, 0); hs.append(c)
    return dict(body=whole('telephone', b, at, turn), handset=held(whole('handset', hs, X(0, -.035, .165), turn), (0, 0, .004), (1, 0, 0), .0140))
def microphone(at, turn=0., kind='desk', color='#17181a'):
    """kind: desk (a bent stalk on a foot, for intercoms and radio rooms), stand (on the floor, 1.45 high), hand (lying down, to pick up). turn is where the person speaking stands."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); b = M('plastic', color, rough=.3); s = M('steel'); ps = []
    def head(p, q, k=1.):
        for prof, mm in (([(.010, -.05), (.013, -.01), (.016, 0)], b), ([(.016, 0), (.0225, .008), (.0235, .030), (.017, .046), (0, .052)], s), ([(.0238, .012), (.0246, .016), (.0238, .020)], b)): o = lathe([(r * k, z * k) for r, z in prof], p, mm, 28); o.rotation_euler = V(q).to_track_quat('Z', 'Y').to_euler(); ps.append(o)
    up = V(X(0, .5, .85)) - V(X(0, 0, 0))
    if kind == 'hand': ps += [rod(X(0, -.09, .019), X(0, .05, .019), .0125, b, .0145)]; head(X(0, .055, .022), V(X(0, 1, 0)) - V(X(0)), 1.05); return held(whole('microphone', ps, X(0, 0, .02), turn), (0, -.03, 0), (0, 1, 0), .0135)
    if kind == 'desk': ps += [lathe([(.058, 0), (.058, .012), (.048, .020), (.012, .024), (0, .024)], X(0), b, 40), pipe([X(0, 0, .02), X(0, -.01, .12), X(0, .01, .20), X(0, .05, .245)], .0052, b), box((.014, .010, .006), X(.028, .028, .017), glow('mic light', '#ff4a30', 2.), turn, .001)]; head(X(0, .062, .257), up, .92)
    else: ps += [lathe([(.15, 0), (.15, .012), (.13, .022), (.018, .034), (0, .034)], X(0), M('iron'), 48), rod(X(0, 0, .03), X(0, 0, .95), .0105, s), rod(X(0, 0, .93), X(0, 0, 1.40), .0075, s), lathe([(.016, 0), (.016, .05), (.0, .052)], X(0, 0, .92), b, 20)]; head(X(0, .02, 1.42), up, 1.25)
    return whole('microphone', ps, at, turn)
def console(at, turn=0., w=1.6, h=1.0, screens=2, seed=1, m=None, screen=None, lamps=('#ff3b25', '#ffb03a', '#5dff8f'), power=2.):
    """A control desk with screens, buttons and dials. Returns dict(all, screens, buttons) so they can light up."""
    m = m or M('paint', '#586462', wear=.35); q = random.Random(seed); X = lambda x, y=0, z=0: R(at, turn, x, y, z); d = .62; P = [(-d / 2, 0), (-d / 2, h + .32), (-d / 2 + .16, h + .32), (-d / 2 + .26, h - .10), (d / 2, h - .24), (d / 2, h - .30), (d / 2 - .10, h - .34), (d / 2 - .12, 0)]; n = len(P); v = [X(s * w / 2, y, z) for s in (1, -1) for y, z in P]; ps = [put('console', v, [list(range(n)), list(range(n, 2 * n))[::-1]] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], m, bevel=.008)]; SC = []; BT = []
    a, b = V(X(0, -d / 2 + .16, h + .32)), V(X(0, -d / 2 + .26, h - .10)); up = (a - b); no = V(R((0, 0, 0), turn, 0, up.length, 0)); nn = V(R((0, 0, 0), turn, 0, abs(up.z), .10)).normalized(); rt = V(R((0, 0, 0), turn, 1, 0, 0))
    def face(ww, hh, x, t, mm, out=.004, th=.012, name='panel'): o = box((ww, hh, th), (0, 0, 0), mm, bevel=.003, name=name); Rm = Matrix((rt, up.normalized(), rt.cross(up.normalized()))).transposed(); Rm = Rm if (Rm @ V(0, 0, 1)).dot(nn) > 0 else Matrix((-rt, up.normalized(), (-rt).cross(up.normalized()))).transposed(); o.rotation_euler = Rm.to_euler(); o.location = b + up * t + rt * x + (Rm @ V(0, 0, 1)) * (out - th / 2); ps.append(o); return o
    for i in range(screens):
        x = -w / 2 + w * (i + .5) / screens; ww = min(.42, w / screens * .72); face(ww + .05, .33, x, .52, M('plastic', '#17191a'), .010); s = glow('screen %d %d' % (i, seed), '#9fd8c0', .8) if screen is None else screen; SC.append(face(ww, .27, x, .52, s, .013, name='screen'))
    e, g = V(X(0, -d / 2 + .26, h - .10)), V(X(0, d / 2, h - .24)); fw = g - e; Rm = Matrix((rt, -fw.normalized(), rt.cross(-fw.normalized()))).transposed(); Rm = Rm if (Rm @ V(0, 0, 1)).z > 0 else Matrix((-rt, -fw.normalized(), (-rt).cross(-fw.normalized()))).transposed(); un = Rm @ V(0, 0, 1)
    for r in range(4):
        c = -w / 2 + .08
        while c < w / 2 - .06:
            k = q.random(); p = e + fw * (.16 + .22 * r) + rt * c
            if k < .55: lit = q.random() < .30; o = box((.024, .024, .014), (0, 0, 0), glow('lamp %s' % (kc := q.choice(lamps)), kc, power) if lit else M('plastic', q.choice(['#c9c4b4', '#2b2d2f', '#8a2b22', '#59636a'])), bevel=.003, name='button'); o.rotation_euler = Rm.to_euler(); o.location = p; BT.append(o); c += .036
            elif k < .72: o = lathe([(.013, 0), (.012, .016), (.004, .017), (0, .017)], p, M('plastic', '#15171a'), 20); o.rotation_euler = Rm.to_euler(); c += .044
            elif k < .82: o = rod(p, p + un * .024 + fw.normalized() * .008, .0032, M('steel'), .0045); c += .03
            else: c += q.uniform(.03, .09); continue
            ps.append(o)
    return dict(all=whole('console', ps, at, turn), screens=SC, buttons=BT)
def crate(at, size=(.6, .6, .5), turn=0., m=None):
    m = m or M('planks', '#7a6242'); w, d, h = size; X = lambda x, y, z=0: R(at, turn, x, y, z); return whole('crate', [box((w - .03, d - .03, h - .02), X(0, 0, .01), m, turn)] + [box((.06, .02, h), X(a * (w / 2 - .03), b * (d / 2 - .008)), m, turn) for a in (1, -1) for b in (1, -1)] + [box((w, .02, .06), X(0, b * (d / 2 - .006), z), m, turn) for b in (1, -1) for z in (0, h - .06)] + [box((.02, d, .06), X(a * (w / 2 - .006), 0, z), m, turn) for a in (1, -1) for z in (0, h - .06)], at, turn)
def barrel(at, h=.88, r=.29, m=None, wood=True): m = m or M('planks' if wood else 'paint', None if wood else '#3b5a50'); s = M('iron'); return whole('barrel', [lathe([(r * .84, 0), (r * .95, h * .2), (r, h * .5), (r * .95, h * .8), (r * .84, h), (r * .80, h), (r * .80, h - .02), (0, h - .02)] if wood else [(r, 0), (r, h * .32), (r * 1.03, h * .335), (r, h * .35), (r, h * .65), (r * 1.03, h * .665), (r, h * .68), (r, h), (r * .95, h), (r * .95, h - .015), (0, h - .015)], at, m)] + ([lathe([(r * k + .003, h * z), (r * k + .004, h * z + .045)], at, s) for k, z in ((.90, .08), (.985, .30), (.985, .65), (.905, .87))] if wood else []), at)
def radiator(at, turn=0., w=.9, h=.6, m=None): m = m or M('paint', '#b9b4a4', wear=.3); n = int(w / .07); return whole('radiator', [box((.045, .13, h), R(at, turn, -w / 2 + .07 * (i + .5), .02, .08), m, turn, .02) for i in range(n)] + [rod(R(at, turn, -w / 2, .02, z), R(at, turn, w / 2, .02, z), .022, m) for z in (.12, h + .02)], at, turn)
def fence(points, h=1.8, kind='chain', m=None):
    """kind: chain, iron, boards, wire."""
    s = m or (M('steel', '#777c7d') if kind in ('chain', 'wire') else M('iron') if kind == 'iron' else M('planks', '#5f5446')); ps = []
    for a, b in zip(points, points[1:]):
        a, b = V(a[0], a[1], a[2] if len(a) > 2 else 0), V(b[0], b[1], b[2] if len(b) > 2 else 0); L = (b - a).length; n = max(1, round(L / 2.4)); u = (b - a) / L; z = V(0, 0, 1); ps += [rod(a + u * L * i / n, a + u * L * i / n + z * h, .024, s, sides=10) for i in range(n + 1)]
        if kind == 'iron': k = int(L / .12); ps += [rod(a + u * L * i / k, a + u * L * i / k + z * (h - .05), .008, s, sides=6) for i in range(k)] + [rod(a + z * q, b + z * q, .014, s, sides=8) for q in (.15, h - .2)]
        elif kind == 'boards': k = int(L / .15); ps += [box((.14, .02, h * random.Random(i).uniform(.96, 1)), a + u * L * (i + .5) / k, s, 90 - math.degrees(math.atan2(u.y, u.x)) - 90, .002) for i in range(k)]
        elif kind == 'wire': ps += [rod(a + z * h * q, b + z * h * q, .003, s, sides=5) for q in (.25, .5, .75, .98)]
        else:
            q = bpy.data.materials.get('mesh') or bpy.data.materials.new('mesh'); q.use_nodes = True; t = q.node_tree; t.nodes.clear(); n_ = Nodes(t); uv = n_('UVMap', uv_map='metres'); r_ = n_('Mapping', Vector=uv, Rotation=(0, 0, math.pi / 4), Scale=(17, 17, 17)); f_ = n_.node('SeparateXYZ', Vector=n_('VectorMath', operation='FRACTION', I0=r_)); k_ = n_.math('MAXIMUM', n_.math('GREATER_THAN', f_.outputs[0], .93), n_.math('GREATER_THAN', f_.outputs[1], .93)); n_.node('OutputMaterial', Surface=n_('MixShader', I0=k_, I1=n_('BsdfTransparent'), I2=n_('BsdfPrincipled', Base_Color=(.4, .42, .43, 1), Metallic=.8, Roughness=.5))); o = put('mesh', [(0, 0, 0), (L, 0, 0), (L, 0, h - .03), (0, 0, h - .03)], [(0, 1, 2, 3)], q); o.location = a; o.rotation_euler = (0, 0, math.atan2(u.y, u.x)); ps += [o, rod(a + z * (h - .03), b + z * (h - .03), .014, s, sides=8)]
    return whole('fence', ps, points[0])

# ------------------------------------------------------------------ lamps: the thing and its light together
def _beam(at, q, color, angle, k, reach=4.2):
    """The light you can see in the air. It costs nothing to render and fades with distance."""
    m = bpy.data.materials.new('beam'); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); z = n('SeparateXYZ', 2, Vector=n('TexCoord', 3)); d = n.math('DIVIDE', z, reach); fall = n.math('MULTIPLY', n.math('POWER', n.math('MAXIMUM', n.math('SUBTRACT', 1., d), 0.), 2.2), n.math('DIVIDE', 1., n.math('ADD', 1., n.math('MULTIPLY', d, 9.))))
    e = n('LayerWeight', 1, Blend=.5); edge = n.math('POWER', n.math('SUBTRACT', 1., e), 2.6); n.node('OutputMaterial', Surface=n('AddShader', I0=n('BsdfTransparent'), I1=n('Emission', Color=rgb(color), Strength=n.math('MULTIPLY', n.math('MULTIPLY', fall, edge), k))))
    w = math.tan(rad(angle / 2)) * .72; o = lathe([(.022 + (y - .13) * w, y) for y in [.13 + reach * (i / 26) ** 1.5 for i in range(27)]], at, m, 48, 'beam'); o.rotation_euler = q; o['air'] = 1
    for a in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'): setattr(o, a, False)
    return o
def torch(at=(0, 0, 1), turn=0., power=90., color='#ffeccb', angle=24, m=None, beam=.35):
    """A hand torch, shining the way turn points. Give it to someone with p.shine(t, target). beam is how much of the light shows in the air.
    When the camera stands where the torch is, hide that part in the shot: hide=[t['beam']]. Returns dict(all, light, glow, beam)."""
    m = m or M('chrome', '#b9bcbd', wear=.4); X = lambda y, x=0, z=0: R(at, turn, x, y, z); q = V(R((0, 0, 0), turn, 0, 1)).to_track_quat('Z', 'Y').to_euler(); g = glow('torch lens' + color, color, 60); b = lathe([(.0165, -.095), (.0185, -.09), (.0185, .06), (.0195, .065), (.031, .10), (.032, .125), (.028, .127), (.026, .118)], at, m, 36); b.rotation_euler = q; l = lathe([(.0262, .1186), (0, .1200)], at, g, 30); l.rotation_euler = q; k = box((.008, .022, .005), X(.03, 0, .0175), M('plastic', '#a3201b'), turn, .001)
    L = spot(X(.13), X(5), angle, color, power, .35, .022); L.visible_camera = False; p = [b, l, k, L]
    ray = _beam(at, q, color, angle, beam) if beam else None; p += [ray] if ray else []
    return dict(all=held(whole('torch', p, at, turn), (0, 0, 0), (0, 1, 0), .019), light=L, glow=g, beam=ray)
def lamp(kind, at, turn=0., power=None, color=None, on=True, look=None):
    """kind: pendant (at = lamp, hangs from 0.9 m above), desk, floor, bulb (bare, hanging), tube (ceiling), wall, street, lantern, candle.
    Returns dict(all, light, glow). Dim with fade(l['light'], {...}) and flash(l['glow'], {...})."""
    X = lambda x, y=0, z=0: R(at, turn, x, y, z); warm = '#ffc98a'; P = dict(pendant=(55, warm), desk=(16, '#ffc27a'), floor=(35, warm), bulb=(38, '#ffb869'), tube=(60, '#dcefff'), wall=(18, warm), street=(420, '#ffb25e'), lantern=(14, '#ff9d45'), candle=(2.4, '#ff8a34'))[kind]; power = P[0] if power is None else power; color = color or P[1]; g = glow('lit ' + kind + color, color, (26 if kind != 'tube' else 11) * (1 if on else 0)); L = None; e = power if on else 0
    if kind in ('pendant', 'bulb'):
        k = M('plastic', '#1a1a1a'); ps = [rod(X(0, 0, .09), X(0, 0, .95), .003, k, sides=6), rod(X(0, 0, .03), X(0, 0, .09), .015, k), ball(at, .032, g, (1, 1, 1.25))]
        if kind == 'pendant': ps.append(lathe([(.02, .10), (.03, .095), (.07, .07), (.17, .0), (.185, -.03), (.180, -.03), (.165, .0), (.066, .064), (.02, .085)], at, M('paint', '#2f4038', rough=.3), 48)); L = spot(X(0, 0, .02), X(0, 0, -1), 150, color, e * 3, .5, .035); ps.append(bulb(X(0, 0, -.01), color, e * .12, .03))
        else: L = bulb(X(0, 0, -.0), color, e, .035)
    elif kind == 'desk': m = M('brass'); sh = V(X(0, .13, .40)); ps = [lathe([(.085, 0), (.085, .012), (.03, .025), (.010, .03)], at, m), pipe([X(0, 0, .02), X(0, -.02, .20), X(0, .0, .38), X(0, .09, .43)], .007, m), loft([[tuple(sh + V(R((0, 0, 0), turn, a * .5, b * w + s, z))) for a, b in [(math.cos(2 * math.pi * i / 16) * .26, math.sin(2 * math.pi * i / 16)) for i in range(16)]] for w, z, s in ((.075, -.03, .0), (.058, .012, -.005), (.02, .035, -.01))], M('paint', '#1d4a38', rough=.15), 'shade', cap=False), rod(sh + V(R((0, 0, 0), turn, -.07, 0, -.01)), sh + V(R((0, 0, 0), turn, .07, 0, -.01)), .012, g)]; L = spot(sh + V(0, 0, -.02), sh + V(R((0, 0, 0), turn, 0, .15, -1)), 135, color, e * 4, .6, .06)
    elif kind == 'floor': m = M('brass'); ps = [lathe([(.14, 0), (.14, .015), (.03, .03), (.012, .05), (.012, 1.42)], at, m), lathe([(.21, 1.32), (.13, 1.58)], at, M('paper', '#d8c49a')), ball(X(0, 0, 1.44), .035, g)]; L = bulb(X(0, 0, 1.44), color, e, .10)
    elif kind == 'tube': ps = [box((1.25, .13, .05), X(0, 0, .035), M('paint', '#c9ccca'), turn), rod(X(-.59, 0, .02), X(.59, 0, .02), .014, g)]; L = _light('tube', 'AREA', X(0, 0, -.005), X(0, 0, -1), color, e, shape='RECTANGLE', size=1.18, size_y=.05); L.rotation_euler = (0, 0, -rad(turn)); L.visible_camera = False
    elif kind == 'wall': m = M('iron'); ps = [lathe([(.045, 0), (.045, .02), (0, .02)], at, m), pipe([X(0, .01), X(0, .10, .02), X(0, .15, -.02)], .008, m), lathe([(.02, .03), (.09, -.045), (.085, -.045), (.016, .024)], X(0, .15, -.02), M('paint', '#2b3a35', rough=.3)), ball(X(0, .15, -.055), .028, g)]; ps[0].rotation_euler = V(R((0, 0, 0), turn, 0, 1)).to_track_quat('Z', 'Y').to_euler(); L = spot(X(0, .15, -.05), X(0, .22, -1), 150, color, e * 3, .6, .03)
    elif kind == 'street': m = M('iron', '#23292a'); ps = [lathe([(.13, 0), (.13, .25), (.09, .30), (.06, .45), (.045, 3.0), (.032, 5.2)], at, m), pipe([X(0, 0, 5.1), X(0, .05, 5.5), X(0, .7, 5.75), X(0, 1.1, 5.65)], .025, m), box((.24, .5, .09), X(0, 1.25, 5.58), m, turn, .03), box((.16, .36, .02), X(0, 1.25, 5.565), g, turn)]; L = spot(X(0, 1.25, 5.5), X(0, 1.35, 0), 128, color, e * 3, .7, .10)
    elif kind == 'lantern': m = M('iron'); ps = [lathe([(.06, 0), (.065, .02), (.045, .035)], at, m), lathe([(.043, .035), (.052, .09), (.040, .15)], at, M('glass')), lathe([(.045, .15), (.05, .16), (.02, .20), (.0, .205)], at, m), pipe([X(-.055, 0, .10), X(-.06, 0, .24), X(.06, 0, .24), X(.055, 0, .10)], .003, m), ball(X(0, 0, .07), .012, g, (1, 1, 2.0))]; L = bulb(X(0, 0, .09), color, e, .02)
    elif kind == 'candle': ps = [rod(at, X(0, 0, .16), .011, M('skin', '#e8dcc0')), rod(X(0, 0, .16), X(0, 0, .168), .0008, M('plastic', '#111111'), sides=5), ball(X(0, 0, .181), .0055, g, (1, 1, 2.4))]; L = bulb(X(0, 0, .185), color, e, .010)
    else: raise ValueError('Unknown lamp ' + kind)
    L.visible_camera = False; e = whole(kind + ' lamp', ps + [L], at, turn)
    if kind in ('lantern', 'candle'): held(e, (0, 0, .235 if kind == 'lantern' else .07), (1, 0, 0) if kind == 'lantern' else (0, 0, 1), .006 if kind == 'lantern' else .011, True)
    return dict(all=e, light=L, glow=g)
from outside import *
