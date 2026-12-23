"""Faceless people. Claude places them, poses them and moves them with a few plain calls.

Everything a person does is stored as keys on named channels. A small solver turns the channels
into bones on every frame, so feet stay planted, hands reach real points and nobody is ever frozen.
Body space is (side, forward, up) in metres: side is the person's own left, up is from the floor."""
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__))
CAST = []
HELD = []       # what is in whose hand, from which frame to which
_D = {}

def data():
    if not _D:
        with np.load(os.path.join(HERE, '..', 'assets', 'people.npz')) as z:
            _D.update({k: z[k] for k in z.files})
    return _D

PARENT = {'pelvis': None, 'spine': 'pelvis', 'chest': 'spine', 'neck': 'chest', 'head': 'neck'}
for _s in 'LR':
    for _b, _p in [('clav', 'chest'), ('arm', 'clav.'), ('fore', 'arm.'), ('twist', 'fore.'), ('hand', 'fore.'),
                   ('thigh', 'pelvis'), ('shin', 'thigh.'), ('foot', 'shin.'), ('toe', 'foot.')]:
        PARENT[_b + '.' + _s] = _p + (_s if _p.endswith('.') else '')
    for _i in range(1, 6):
        PARENT['f%d1.%s' % (_i, _s)] = 'hand.' + _s
        PARENT['f%d2.%s' % (_i, _s)] = 'f%d1.%s' % (_i, _s)
        PARENT['f%d3.%s' % (_i, _s)] = 'f%d2.%s' % (_i, _s)

rad = math.radians
def V(*a): return Vector(a[0] if len(a) == 1 else a)
def B(p): return Vector((p[0], -p[1], p[2]))          # body space to model space
def smooth(t):
    t = max(0., min(1., t)); return t * t * t * (t * (6 * t - 15) + 10)
def easy(t):
    t = max(0., min(1., t)); return t * t * (3 - 2 * t)
def rot(axis, deg): return Matrix.Rotation(rad(deg), 3, axis)
def turn(pitch, side, yaw):
    """Lean forward, lean to the left, turn to the left. Degrees."""
    return rot('Z', yaw) @ rot('X', pitch) @ rot('Y', side)
def frame(d, p):
    x = V(d).normalized(); z = x.cross(V(p))
    if z.length < 1e-6: z = x.orthogonal()
    z.normalize(); y = z.cross(x)
    return Matrix((x, y, z)).transposed()
def about(R, pivot, to): return R, V(to) - R @ V(pivot)
def go(M, v): return M[0] @ V(v) + M[1]
def limb(a, b, l1, l2, pole):
    """Two bones from a to b. Returns the joint in the middle and where the end really got to."""
    d = b - a; n = max(d.length, 1e-6); u = d / n; n2 = min(n, (l1 + l2) * .9985)
    b = a + u * n2; q = pole - u * pole.dot(u)
    if q.length < 1e-5: q = u.orthogonal()
    q.normalize(); t = (n2 * n2 + l1 * l1 - l2 * l2) / (2 * n2)
    return a + u * t + q * math.sqrt(max(0., l1 * l1 - t * t)), b

GRIP = {  # index, middle, ring, little, thumb: how far each finger curls (0 open, 1 closed)
    'relaxed': (.16, .22, .27, .32, .18), 'flat': (.02, .02, .02, .03, .05), 'fist': (1, 1, 1, 1, .85),
    'point': (.0, .85, .92, .95, .75), 'pinch': (.50, .56, .55, .6, .62), 'hold': (.62, .66, .68, .7, .62),
    'wide': (.36, .38, .40, .42, .30), 'spread': (.0, .0, .0, .0, -.12)}
def curl(g):
    """One number per finger, or one per joint, always returned as fifteen."""
    g = GRIP[g] if isinstance(g, str) else tuple(g); return g if len(g) == 15 else tuple(x for x in g for _ in range(3))
BEND = {1: (34, 38, 46), 2: (72, 98, 58)}
STAND = dict(pos=(0, 0, 0), yaw=0, tilt=(0, 0, 0), hip=(0, 0, 0), pelvis=(1.5, 0, 0), spine=(-1.5, 0, 0), head=(2, 0, 0),
             footL=(.105, .0, 0, 0, 9), footR=(-.110, .03, 0, 0, 11), knees=.14, look=None,
             handL='hang', handR='hang', gripL=curl('relaxed'), gripR=curl('relaxed'))
SIT = dict(pelvis=(-6, 0, 0), spine=(9, 0, 0), head=(-1, 0, 0), knees=.10)

class Person:
    """p = Person('guard', outfit='uniform', at=(1, 2), face=90)

    face is a compass angle seen from above (0 = +Y, 90 = +X) or a point to face.
    on is uneven ground made with land(): they stand and walk on it."""
    def __init__(s, name, kind='man', outfit='suit', at=(0, 0), face=0, colors=None, hat=None, hair=None, height=None, floor=0., skin=None, on=None):
        from kit import collection
        s.name, s.kind, s.outfit = name, kind, outfit
        D = data(); s.J = {str(n): V(*map(float, p)) for n, p in zip(D[kind + '_jn'], D[kind + '_j'])}
        s.sole = float(D[kind + '_boots_v'][:, 2].min()); s.k = 1.072 if kind == 'man' else 1.
        s.scale = (height / (s.k * 1.666)) if height else 1.
        s.on = on; s.keys = {}; s.walks = []; s.pieces = []; s.colors = colors or {}
        s.col = collection(name); CAST.append(s); s.seed = (sum(map(ord, name)) * 37) % 101
        s._measure(); s._rig()
        import wardrobe; wardrobe.dress(s, outfit, hat, hair, skin)
        for c, v in STAND.items(): s._key(1, c, v)
        s._key(1, 'pos', (at[0], at[1], at[2] if len(at) > 2 else floor)); s._key(1, 'yaw', s._face(face, 1))

    # ---------------------------------------------------------------- body measurements
    def _measure(s):
        J = s.J; s.len = {}; s.rest = {}
        for q in 'LR':
            S, E, W = J['arm.' + q], J['fore.' + q], J['hand.' + q]; H, K, A = J['thigh.' + q], J['shin.' + q], J['foot.' + q]
            s.len[q] = ((E - S).length, (W - E).length, (K - H).length, (A - K).length)
            pa = E - (S + (W - S) * ((E - S).dot(W - S) / (W - S).length_squared)); s.rest['arm' + q] = pa.normalized()
            i, m, l = J['f21.' + q], J['f31.' + q], J['f51.' + q]
            tip = J['f34.' + q] - m; d = (m - W).normalized(); n = (i - W).cross(l - W).normalized()
            if n.dot(tip - d * tip.dot(d)) < 0: n = -n
            s.rest['hand' + q] = (d, n)
        s.hipz = J['pelvis'].z
    def _rig(s):
        a = bpy.data.armatures.new(s.name + ' bones'); o = bpy.data.objects.new(s.name, a); s.col.objects.link(o); s.arm = o
        o.hide_render = True; vl = bpy.context.view_layer; vl.update(); vl.objects.active = o; o.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        for b in PARENT:
            e = a.edit_bones.new(b); e.head = s.J[b]; e.tail = s.J[b] + V(0, .05, 0); e.roll = 0
            if PARENT[b]: e.parent = a.edit_bones[PARENT[b]]
        bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False)
        for b in o.pose.bones: b.rotation_mode = 'QUATERNION'
        o.scale = (s.scale,) * 3

    # ---------------------------------------------------------------- keys
    def _key(s, f, c, v, ease='smooth'):
        k = [x for x in s.keys.get(c, []) if x[0] != f]; k.append((f, v, ease)); s.keys[c] = sorted(k, key=lambda x: x[0]); return s
    def _face(s, face, f):
        if isinstance(face, (int, float)): return float(face)
        t = point_of(face); p = s.at('pos', f); return math.degrees(math.atan2(t[0] - p[0], t[1] - p[1]))
    def _pair(s, c, f):
        k = s.keys[c]; a = k[0]
        for b in k:
            if b[0] > f:
                t = (f - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 1
                return a[1], b[1], (0. if t < 0 else {'smooth': easy, 'line': lambda x: x, 'soft': smooth, 'hold': lambda x: 0. if x < 1 else 1.}[b[2]](t))
            a = b
        return a[1], a[1], 0.
    def at(s, c, f):
        a, b, t = s._pair(c, f)
        if t == 0 or a is b: return a
        if isinstance(a, (int, float)): return a + (b - a) * t
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    def key(s, f, **ch):
        """Set any channel at a frame, e.g. p.key(40, head=(20, 0, -30), spine=(15, 0, 0))."""
        for c, v in ch.items(): s._key(int(f), c, v)
        return s
    def hold(s, f, *ch):
        """Keep the present value until frame f, so the next change starts there."""
        for c in ch or [c for c in s.keys]: s._key(int(f), c, s.at(c, f) if c not in ('handL', 'handR', 'look') else s._pair(c, f)[0])
        return s
    def _move(s, f, over, ch):
        """Arrive at f, having started `over` frames earlier. With f=None the pose is simply set from the start."""
        if f is None or f <= 1:
            for c, v in ch.items(): s.keys[c] = [(1, v, 'smooth')]
        else:
            for c, v in ch.items():
                if c not in s.keys: s._key(1, c, STAND.get(c))
            s.hold(max(1, f - over), *ch)
            for c, v in ch.items(): s._key(f, c, v)
        return s

    # ---------------------------------------------------------------- things people do
    def face(s, where, f=None, over=16):
        a = s._face(where, f or 1); b = s.at('yaw', (f or 1) - over) if f else a
        return s._move(f, over, dict(yaw=b + (a - b + 180) % 360 - 180))
    def look(s, where, f=None, over=12):
        """Turn the head, and a little of the shoulders, to a point, an object or a person. None looks ahead."""
        return s._move(f, over, dict(look=where))
    def stand(s, f=None, over=30, lean=0, at=None):
        ch = {c: STAND[c] for c in ('hip', 'pelvis', 'spine', 'head', 'footL', 'footR', 'knees', 'tilt')}; ch['spine'] = (-1.5 + lean, 0, 0)
        if at is not None: ch['pos'] = (*at[:2], at[2] if len(at) > 2 else s.at('pos', f or 1)[2])
        if f and f > 1:
            s._move(f, over, ch); s._key(f - over // 2, 'spine', (24, 0, 0)); s._key(f - over // 2, 'pelvis', (16, 0, 0)); return s
        return s._move(f, over, ch)
    def sit(s, seat=.45, f=None, over=34, lean=0, feet=.40, hands='lap', at=None):
        """seat is a chair, or the height of a seat above the person's floor. at is where in the world they sit, else they sit down where they are."""
        if hasattr(seat, 'matrix_world'):      # a chair(): sit on it and look where it looks
            c = seat; seat = float(c.get('seat') or .45); m = place(c, f); at = at or (m.translation.x, m.translation.y, m.translation.z); s._move(f, over, dict(yaw=(lambda a, b: b + (a - b + 180) % 360 - 180)(-math.degrees(m.to_euler().z), s.at('yaw', (f or 1) - over) if f else -math.degrees(m.to_euler().z))))
        z = seat + .098 * s.k + s.sole - s.hipz
        ch = dict(SIT, hip=(0, 0, z), footL=(.13, feet, 0, 0, 8), footR=(-.13, feet - .03, 0, 0, 8)); ch['spine'] = (9 + lean, 0, 0)
        if at is not None: ch['pos'] = (*at[:2], at[2] if len(at) > 2 else s.at('pos', f or 1)[2])
        if hands == 'lap': ch.update(handL=('hip', (.115, .33, .135), 'down', (-.25, 1, -.15)), handR=('hip', (-.115, .30, .135), 'down', (.25, 1, -.15)))
        elif hands == 'desk': ch.update(handL=('root', (.20, .40, seat + .30), 'down', (-.35, 1, 0)), handR=('root', (-.20, .40, seat + .30), 'down', (.35, 1, 0)))
        s._move(f, over, ch)
        if f and f > 1: s._key(f - over // 2, 'spine', (30, 0, 0)); s._key(f - over // 2, 'pelvis', (14, 0, 0))
        return s
    def crouch(s, f=None, over=26, depth=.45, lean=22):
        return s._move(f, over, dict(hip=(0, -.06, -depth), pelvis=(18, 0, 0), spine=(lean, 0, 0), head=(-14, 0, 0), footL=(.14, .12, 0, 0, 14), footR=(-.13, -.20, .045, -38, 8), knees=.22))
    def kneel(s, f=None, over=30, lean=10):
        z = .50 * s.k - s.hipz
        return s._move(f, over, dict(hip=(0, 0, z), pelvis=(6, 0, 0), spine=(lean, 0, 0), head=(-4, 0, 0), footL=(.13, .30, 0, 0, 6), footR=(-.12, -.44, .06, -78, 4), knees=.1))
    def lie(s, at, head=0, z=0., f=None, over=1, side=0):
        """On their back. at is the point under the hips, head the compass direction the head points."""
        t = (-90, 0, 0); h = s.hipz * s.scale; a = rad(head)
        return s._move(f, over, dict(tilt=t, pos=(at[0] - math.sin(a) * h, at[1] - math.cos(a) * h, z + .125 * s.scale), yaw=head, pelvis=(0, side, 0), spine=(-2, side * .5, 0), head=(12, side, 0),
                                        footL=(.10, .02, 0, 28, 16), footR=(-.10, .02, 0, 28, 16), handL=('chest', (.30, -.088, .93), 'in', (0, .1, -1)), handR=('chest', (-.30, -.088, .93), 'in', (0, .1, -1)), knees=.1))
    def reach(s, hand, to, f=None, over=14, palm=None, point=None, grip=None, part='palm', elbow=None, r=None, bar=None):
        """Put a hand on a real point. to is a world point, an object, or (object, (x, y, z) offset).
        part says which bit of the hand lands there: 'palm', 'tip' (index finger), 'pinch', or 'grip', which closes the fingers round
        something r metres thick from its middle. bar is the way that thing runs. Cups, bottles, handsets, torches know their own r and bar."""
        o = thing(to); hold = None
        if part in ('grip', 'pinch') and o is not None and o is to and o.get('hold') is not None: to = (o, tuple(o['hold']))
        if part == 'grip':
            part = float(r or (o.get('grip') if o is not None else None) or .022); grip = s._wrap(hand, part) if grip is None else grip
            if bar is None and o is not None and o.get('bar') is not None: bar = tuple(o['bar'])
            if bar is not None and palm is None: hold = (tuple(bar), o)
        g = {'tip': 'point', 'pinch': 'pinch'}.get(part, 'flat') if grip is None else grip
        s._move(f, over, {'hand' + hand: ('world', to, palm if palm is not None or hold else 'down', point, part, elbow, hold)}); s.grip(hand, g, f, max(3, over // 2)); return s
    def pose_hand(s, hand, where, f=None, over=14, palm='in', point=None, grip='relaxed', space='chest', elbow=None):
        """Put a hand somewhere relative to the body: (side, forward, up). Up is measured as if they were standing."""
        s._move(f, over, {'hand' + hand: (space, where, palm, point, 'wrist', elbow)}); return s.grip(hand, grip, f, over)
    def phone(s, hand='R', f=None, over=16, handset=None):
        """Hold a handset to the ear, arriving at frame f. Take it first with reach(part='grip') and carry, or pass handset to have it there from the start."""
        o = thing(handset) if handset is not None else next((g['obj'] for g in HELD if g['who'] is s and g['hand'] == hand), None); r = float(o.get('grip') or .018) if o is not None else .018
        if o is not None and not any(g['obj'] is o and g['who'] is s for g in HELD): s.carry(hand, o, turn=(-90 if hand == 'R' else 90, 0, 0))      # the cups face the cheek
        s._move(f, over, {'hand' + hand: ('ear', None, None, None, r, None, None)}); return s.grip(hand, s._wrap(hand, r), f, over)
    def rest_hand(s, hand, f=None, over=16):
        s._move(f, over, {'hand' + hand: 'hang'}); return s.grip(hand, 'relaxed', f, over)
    def grip(s, hand, g, f=None, over=8):
        return s._move(f, over, {'grip' + hand: curl(g)})
    def carry(s, hand, obj, frm=None, till=None, level=None, turn=(0, 0, 0), part=None):
        """obj goes where the hand goes from frame frm to till, held the way it was taken. Afterwards it stays where it was put.
        Without frm it is in the hand from the start. level keeps it upright, like a cup, a lantern or a bag."""
        HELD.append(dict(who=s, hand=hand, obj=obj, frm=int(frm or 1), till=int(till or 10 ** 6), fresh=frm is None, level=bool(obj.get('level')) if level is None else level, turn=turn, part=part if part is not None else float(obj.get('grip') or .022))); return s
    def shine(s, torch, at, f=None, hand=None, out=.24, forward=.26, up=1.16, over=14):
        """Hold a torch and point it at something: a point, a person, an object, or {frame: point, ...} to sweep the beam."""
        t = torch['all'] if isinstance(torch, dict) else torch; r = float(t.get('grip') or .019)
        if hand is None:      # the hand on the side the light goes to
            k = f or 1; hand = next((g['hand'] for g in HELD if g['obj'] is t and g['who'] is s), None)
            if not hand: ks = sorted(at) if isinstance(at, dict) else [k]; side = sum((point_of(at, q)[0] - s.at('pos', q)[0]) * math.cos(math.radians(s.at('yaw', q))) - (point_of(at, q)[1] - s.at('pos', q)[1]) * math.sin(math.radians(s.at('yaw', q))) for q in ks); hand = 'R' if side >= 0 else 'L'
        if not any(g['obj'] is t and g['who'] is s for g in HELD): s.carry(hand, t)
        s._move(f, over, {'hand' + hand: ('aim', (out if hand == 'L' else -out, forward, up), at, None, r, None, None)}); return s.grip(hand, s._wrap(hand, r), f, over)
    def _wrap(s, q, r):
        """How far every finger joint can close before it meets a bar of radius r lying in the palm."""
        J = s.J; d0, n = s.rest['hand' + q]; C = s._bar(q, r); ax = d0.cross(n).normalized(); far = lambda p: ((p - C) - ax * (p - C).dot(ax)).length; out = [0.] * 15
        for i in range(1, 6):
            ch = [J['f%d%d.%s' % (i, k, q)] for k in (1, 2, 3, 4)]; m = n if i > 1 else (J['f31.' + q] + n * .035 - ch[3]).normalized(); R = Matrix.Identity(3); p = ch[0].copy(); j = 12 if i == 1 else (i - 2) * 3
            for k in range(3):
                l = ch[k + 1] - ch[k]; axis = l.normalized().cross(m); axis = axis.normalized() if axis.length > 1e-5 else l.orthogonal().normalized(); c = 1.
                for t in range(27):
                    e = p + R @ Matrix.Rotation(rad(BEND[min(i, 2)][k]) * t / 24, 3, axis) @ l
                    if min(far(e), far((p + e) / 2)) < r + .0085: c = max(0, t - .5) / 24; break
                out[j + k] = c; R = R @ Matrix.Rotation(rad(BEND[min(i, 2)][k]) * c, 3, axis); p = p + R @ l
        return tuple(out)
    def _bar(s, q, r):
        """The middle of a bar of radius r held in this hand, in the rest pose."""
        return s.J['hand.' + q].lerp(s.J['f31.' + q], .93) + s.rest['hand' + q][1] * (r + .014)
    def hand_at(s, f, q, part='palm'):
        """Where a hand is on a frame, and its directions: along the fingers, across, towards the thumb."""
        M = s.solve(f); R, o = s.root(f); p = go(M['hand.' + q], s._bar(q, part)) if isinstance(part, float) else M['at.' + q][part]; d0, n0 = s.rest['hand' + q]; H = R @ M['hand.' + q][0]; d = (H @ d0).normalized(); z = d.cross(H @ n0).normalized() * (1 if q == 'R' else -1); y = z.cross(d); return o + R @ (p * s.scale), Matrix((d, y, z)).transposed()
    def _target(s, to, f, q):
        """A thing this hand is already carrying counts as being where it was picked up."""
        o = thing(to)
        if o is not None:
            for g in HELD:
                if g['obj'] is o and g['who'] is s and g['hand'] == q and g['frm'] <= f <= g['till']: f = g['frm']
        return f
    def walk(s, path, start, stop=None, speed=1.25, then_face=None, run=False):
        """Walk along world points. The person starts from where they are and ends standing on the last point.
        Start the walk before the cut and stop it after the cut to show them already moving."""
        p0 = s.at('pos', start); pts = [V(p0[0], p0[1])] + [V(p[0], p[1]) for p in path]
        w = Walk(s, pts, start, stop, speed, then_face, run); s.walks.append(w)
        e = w.end; f1 = w.f1
        for c in ('pos', 'yaw', 'footL', 'footR'):
            s._key(start, c, s.at(c, start)); s._key(f1 - 1, c, s.at(c, start))
        s._key(f1, 'pos', (e[0], e[1], p0[2])); s._key(f1, 'yaw', w.yaw1); s._key(f1, 'footL', STAND['footL']); s._key(f1, 'footR', STAND['footR'])
        return s

    # ---------------------------------------------------------------- the solver
    def root(s, f):
        x, y, z = s.at('pos', f); yaw = s.at('yaw', f)
        for w in s.walks:
            if w.f0 <= f < w.f1: x, y, yaw = w.where(f)
        if s.on is not None: z += sum(s._under(x + a, y + b) for a, b in ((0, 0), (.16, 0), (-.16, 0), (0, .16), (0, -.16))) / 5
        t = s.at('tilt', f); R = rot('Z', 180 - yaw) @ rot('X', -t[0]) @ rot('Y', t[1])
        return R, V(x, y, z - s.sole * s.scale)
    def _under(s, x, y):
        from outside import ground
        return ground(s.on, x, y)[2]
    def _look(s, tgt, f, chest, neck):
        """How far to turn to see something, given where the chest points."""
        if tgt is None: return None
        p = tgt.head_at(f) if isinstance(tgt, Person) else V(point_of(tgt, f)); d = chest[0].transposed() @ (p - go(chest, neck))
        return math.degrees(math.atan2(-d.z, math.hypot(d.x, d.y))), math.degrees(math.atan2(d.x, -d.y))
    def head_at(s, f):
        M = s.solve(f, only='head'); R, o = s.root(f); return o + R @ (go(M['head'], s.J['head'] + V(0, -.05, .06)) * s.scale)
    def solve(s, f, only=None):
        """All bones on a frame. If a hand still falls a little short, the back gives a little more."""
        give = V(0, 0, 0); M = s._solve(f, only, give)
        for _ in range(3 if only is None else 0):
            m = V(0, 0, 0)
            for q in 'LR':
                a, b, t = s._pair('hand' + q, f); k = max((k for h, k in ((a, 1 - t), (b, t)) if h != 'hang' and h[0] == 'world'), default=0.); v = M['gap.' + q]
                if k > .5 and v.length > .003: l = M['chest'][0].transposed() @ v; m += V(-l.y + max(0, -l.z) * .8, l.x * .7, (1 if q == 'L' else -1) * -max(0, -l.y) * .5) * (math.degrees(1.3 / .62) * (2 * k - 1))
            if m.length < .2: break
            give += m; M = s._solve(f, only, V(max(-20, min(40, give.x)), max(-20, min(20, give.y)), max(-20, min(20, give.z))))
        return M
    def _solve(s, f, only, give):
        J = s.J; M = {}; w = None
        for q in s.walks:
            if q.f0 <= f < q.f1: w = q.gait(f)
        t = (f + s.seed * 7) / 24.; br = math.sin(t * 1.55); sw = math.sin(t * .62 + s.seed); n2 = math.sin(t * .41 + s.seed * 2) * .6 + math.sin(t * .93 + s.seed) * .4
        still = 0. if s.at('tilt', f)[0] else 1.; calm = .25 if w else 1.
        hs, hf, hz = s.at('hip', f); pel = V(*s.at('pelvis', f)); sp = V(*s.at('spine', f)); hd = V(*s.at('head', f))
        if w: hz += w['up']; hs += w['side']; pel += V(*w['pelvis']); sp += V(*w['spine'])
        hip = V(hs + .0045 * sw * still * calm, -(hf + .002 * n2 * still * calm), s.hipz + hz - .006 * (0 if w else still))
        sp += V(.45 * br * calm, .35 * sw * still * calm, .6 * n2 * calm); hd += V(-.35 * br + .5 * n2, .5 * sw, 1.1 * n2) * calm
        # feet first: if a foot is out of reach the hips come down, never the foot off its mark
        R0, o0 = s.root(f); inv = R0.transposed(); feet = {}
        for q in 'LR':
            if w: p, pitch, out = w['foot' + q]; p = (p[0], p[1], p[2] + (s._under(p[0], p[1]) - (o0.z + s.sole * s.scale - s.at('pos', f)[2])) / s.scale) if s.on is not None else p; p = inv @ (V(p[0], p[1], o0.z + p[2] * s.scale + s.sole * s.scale) - o0) / s.scale; p.z -= s.sole; yaw = out
            else:
                a = s.at('foot' + q, f); p = B(a[:3]); pitch = a[3]; yaw = a[4] * (1 if q == 'L' else -1)
                if s.on is not None and not s.at('tilt', f)[0]: g = o0 + R0 @ (p * s.scale); p.z += (s._under(g.x, g.y) - (o0.z + s.sole * s.scale - s.at('pos', f)[2])) / s.scale
            RF = rot('Z', yaw) @ rot('X', -pitch); A = J['foot.' + q]
            # a pitched foot rolls on its toe or its heel instead of sinking into the floor
            piv = V(0, -.128 * s.k, 0) if pitch < 0 else V(0, .045 * s.k, 0)
            p = p + rot('Z', yaw) @ piv - RF @ piv if not w else p
            feet[q] = (p + RF @ V(0, 0, A.z), RF, pitch)
        RP = turn(pel.x, pel.y, pel.z); piv = J['pelvis']
        if not s.at('tilt', f)[0]:
            for _ in range(2):
                for q in 'LR':
                    H = hip + RP @ (J['thigh.' + q] - piv); d = feet[q][0] - H; m = (s.len[q][2] + s.len[q][3]) * .9975; h = math.hypot(d.x, d.y)
                    if d.length > m and h < m: hip.z += (feet[q][0].z + math.sqrt(m * m - h * h)) - H.z
        ex = s._strain(f, hip, pel, sp, R0, o0) + give      # a far reach bends the hips as much as the back
        if ex.length > .01: pel = pel + ex * .55; sp = sp + ex * .45; RP = turn(pel.x, pel.y, pel.z)
        M['pelvis'] = about(RP, piv, hip)
        RS = RP @ turn(sp.x * .5, sp.y * .5, sp.z * .4); M['spine'] = about(RS, J['spine'], go(M['pelvis'], J['spine']))
        RC = RS @ turn(sp.x * .5, sp.y * .5, sp.z * .6)
        a, b, k = s._pair('look', f); chest = about(RC, J['chest'], go(M['spine'], J['chest']))
        world = (R0 @ chest[0], o0 + R0 @ (chest[1] * s.scale)); world2 = (world[0], world[1])
        def aim(x): return s._look(x, f, (world2[0], world2[1]), J['head'] * s.scale) or (hd.x, hd.z)
        if a is not None or b is not None:
            pa, pb = aim(a), aim(b); pi = pa[0] + (pb[0] - pa[0]) * k; ya = pa[1] + (pb[1] - pa[1]) * k
            ya = max(-100, min(100, ya)); pi = max(-45, min(50, pi)); RC = RC @ turn(pi * .12, 0, ya * .22); hd = V(pi * .88 + .5 * n2, hd.y, ya * .78 + 1.0 * n2)
        for q in 'LR':      # a head leans to the phone it is listening to
            ha, hb, ht = s._pair('hand' + q, f); on = (1 - ht) * (ha != 'hang' and ha[0] == 'ear') + ht * (hb != 'hang' and hb[0] == 'ear'); hd.y += (9 if q == 'L' else -9) * on; hd.x += 3 * on
        hd.z = max(-78, min(78, hd.z))
        M['chest'] = about(RC, J['chest'], go(M['spine'], J['chest']))
        RN = RC @ turn(hd.x * .4, hd.y * .4, hd.z * .4); M['neck'] = about(RN, J['neck'], go(M['chest'], J['neck']))
        RH = RC @ turn(hd.x, hd.y, hd.z); M['head'] = about(RH, J['head'], go(M['neck'], J['head']))
        if only == 'head': return M
        kn = s.at('knees', f)
        for q, sg in (('L', 1), ('R', -1)):
            H = go(M['pelvis'], J['thigh.' + q]); A, RF, pitch = feet[q]; l = s.len[q]
            fwd = RP @ V(0, -1, 0); toe = RF @ V(0, -1, 0); pole = (fwd * .55 + V(toe.x, toe.y, 0) * .45 + V(sg * kn, 0, 0)).normalized()
            K, A2 = limb(H, A, l[2], l[3], pole); JH, JK, JA = J['thigh.' + q], J['shin.' + q], J['foot.' + q]; pr = V(sg * .10, -1, 0)
            M['thigh.' + q] = about(frame(K - H, pole) @ frame(JK - JH, pr).transposed(), JH, H)
            M['shin.' + q] = about(frame(A2 - K, pole) @ frame(JA - JK, pr).transposed(), JK, K)
            # the rest pose toes out; feet are given as directions, so take that out again
            M['foot.' + q] = about(RF @ rot('Z', -sg * 4), JA, A2)
            M['toe.' + q] = about(RF @ rot('Z', -sg * 4) @ rot('X', max(-55, min(0, pitch))), J['toe.' + q], go(M['foot.' + q], J['toe.' + q]))
            s._hand(f, q, sg, M, R0, o0, w)
        return M
    def _strain(s, f, hip, pel, sp, R0, o0):
        """Extra lean when a hand is sent further than the arm is long, as a real back would give."""
        J = s.J; add = V(0, 0, 0); inv = R0.transposed()
        for q in 'LR':
            a, b, t = s._pair('hand' + q, f)
            for h, k in ((a, 1 - t), (b, t)):
                if h == 'hang' or h[0] != 'world' or k < .01: continue
                p = inv @ (V(point_of(h[1], s._target(h[1], f, q))) - o0) / s.scale; mine = V(0, 0, 0)
                for _ in range(4):
                    u = pel + mine * .55; r = sp + mine * .45; RP = turn(u.x, u.y, u.z); P = about(RP, J['pelvis'], hip); RC = RP @ turn(r.x, r.y, r.z); S = go(P, J['spine']) + RC @ (J['arm.' + q] - J['spine']); d = p - S; over = d.length - .07 - (s.len[q][0] + s.len[q][1]) * .955
                    if over < .002: break
                    l = RC.transposed() @ d.normalized(); sg = 1 if q == 'L' else -1; mine += V(max(0, -l.y) + max(0, -l.z) * .7, l.x * .6, -sg * max(0, -l.y) * .55) * math.degrees(over / .62)
                mine = V(max(-25, min(74, mine.x)), max(-24, min(24, mine.y)), max(-22, min(22, mine.z))); add += mine * k
        return add
    def _hand(s, f, q, sg, M, R0, o0, w):
        J = s.J; a, b, t = s._pair('hand' + q, f); g = s.at('grip' + q, f); l = s.len[q]
        fk = s._fingers(q, sg, g); inv = R0.transposed(); C = M['chest']; k = s.k
        S0 = go(C, J['arm.' + q])
        def elbow(p):
            """Where an elbow goes by itself: down and a little forward when the hand is up by the face, out and back for work on a table."""
            v = C[0].transposed() @ (p - S0); h = easy((v.z + .32) / .34) * easy((1.06 - v.length / (l[0] + l[1])) / .20); return C[0] @ (V(sg * .75, .35, -.75) * (1 - h) + V(sg * .50, -.30, -1.05) * h)
        def goal(h):
            """wrist position, hand rotation and elbow direction in model space"""
            if h == 'hang':
                sw = w['arm' + q] if w else 0.; bend = (9 + max(0, sw) * .75) if w else 11
                up = rot('X', -sw) @ V(sg * .055, .012, -1); lo = rot('X', -sw - bend) @ V(sg * .012, .0, -1)
                p = S0 + V(sg * .012, 0, -.006) + C[0] @ (up.normalized() * l[0] + lo.normalized() * l[1]); d = C[0] @ (rot('X', -sw - bend * .8) @ V(-sg * .02, 0, -1)); n = C[0] @ V(-sg, .28, 0)
                return p, d, n, C[0] @ V(sg * .35, 1, -.1), 'wrist'
            sp, to, palm, pt, part, el, hold = (list(h) + [None] * 7)[:7]; part = part or 'wrist'
            if sp == 'ear':      # a handset: one end at the ear, the other by the mouth, palm to the cheek, elbow down
                T = M['head']; top = J['head'] + V(sg * .072, .008, .036) * k; low = J['head'] + V(sg * .042, -.100, -.022) * k; z = (top - low).normalized(); n = V(-sg, 0, 0); n = (n - z * n.dot(z)).normalized(); d = n.cross(z); d = d if d.z > 0 else -d
                return go(T, top.lerp(low, .60) + V(sg * .042, 0, 0) * k - z * .045), T[0] @ d, T[0] @ n, C[0] @ V(sg * .30, -.55, -1.), part
            if sp == 'world':
                ft = s._target(to, f, q); p = inv @ (V(point_of(to, ft)) - o0) / s.scale; X = Matrix.Identity(3); wd = lambda v: inv @ V(v)
            elif sp in ('chest', 'aim'): p = go(C, B(V(to) * k)); X = C[0]; wd = lambda v: C[0] @ B(v)
            elif sp == 'hip': P = M['pelvis']; p = P[1] + P[0] @ (J['pelvis'] + B(to)); wd = lambda v: P[0] @ B(v)
            else: p = B(to); wd = lambda v: B(v)
            arm = (p - S0).normalized()
            if sp == 'aim':
                z = (inv @ (V(point_of(palm, f)) - (o0 + R0 @ (p * s.scale)))).normalized(); d = arm - z * arm.dot(z); d = d if d.length > .12 else V(0, 0, -1) - z * -z.z; d.normalize(); return p, d, (z.cross(d) * -sg).normalized(), C[0] @ V(sg * .55, .55, -.75), part
            if hold:      # close round a bar: work out how a hand would come to it
                z = V(hold[0]); z = inv @ ((place(hold[1], ft).to_3x3() @ z) if hold[1] is not None else z); z.normalize()
                if abs(z.z) > .6: d = V(0, -1, 0) * .5 + V(arm.x, arm.y, 0) * .5; d = d - z * d.dot(z); n = d.cross(z); n = n if n.x * -sg > 0 else -n
                else: n = V(0, 0, -1) * .9 + V(0, -.45, 0) if p.z < S0.z - .15 else V(0, -1, -.15); n = n - z * n.dot(z); d = n.cross(z); d = d if d.dot(arm) > 0 else -d
                return p, d.normalized(), n.normalized(), (wd(el) if el is not None else elbow(p)).normalized(), part
            fwd = wd((0, 1, 0)) if sp != 'world' else V(0, -1, 0)
            n = {'down': V(0, 0, -1), 'up': V(0, 0, 1), 'in': V(-sg, 0, 0), 'out': V(sg, 0, 0), 'forward': V(0, -1, 0), 'back': V(0, 1, 0)}.get(palm) if isinstance(palm, str) else (wd(palm) if palm is not None else V(0, 0, -1))
            if isinstance(palm, str) and sp in ('chest', 'hip'): n = (C if sp == 'chest' else M['pelvis'])[0] @ n
            d = wd(pt) if pt is not None else (arm - n * arm.dot(n)) * .8 + V(0, -1, 0) * .25
            d = d - n.normalized() * d.dot(n.normalized())
            if d.length < .05: d = arm.orthogonal()
            return p, d.normalized(), n.normalized(), (wd(el) if el is not None else elbow(p)).normalized(), part
        ga = goal(a); gb = goal(b) if t > 0 else ga
        def wrist(gx):
            p, d, n, e, part = gx; d0, n0 = s.rest['hand' + q]; R = frame(d, n) @ frame(d0, n0).transposed()
            return p - R @ ((s._bar(q, part) if isinstance(part, float) else fk['at'][part]) - J['hand.' + q]), R, e
        pa, Ra, ea = wrist(ga); pb, Rb, eb = wrist(gb)
        RH = Ra.to_quaternion().slerp(Rb.to_quaternion(), t).to_matrix(); e = ea.lerp(eb, t); W = pa.lerp(pb, t)
        if 0 < t < 1:   # hands travel on a shallow arc, not a ruler line
            W += (C[0] @ V(sg * .3, -.6, .25)) * (math.sin(math.pi * t) * min(.05, .10 * (pb - pa).length))
        # the collarbone gives a little before the arm runs out
        v = C[0].transposed() @ (W - S0); lift = math.degrees(math.atan2(math.hypot(v.x, v.y), -v.z)); fo = max(-1, min(1, -v.y / max(v.length, .05))); far = max(0., v.length - (l[0] + l[1]) * .9); out_ = easy((v.length / (l[0] + l[1]) - .45) / .35)      # a folded arm leaves the shoulder down
        RC = C[0] @ rot('Y', -sg * max(-13, min(26, (lift - 44) * .30 * (out_ if lift > 44 else 1)))) @ rot('Z', -sg * fo * (7 + 120 * far)); M['clav.' + q] = about(RC, J['clav.' + q], go(C, J['clav.' + q]))
        S1 = go(M['clav.' + q], J['arm.' + q]); E, W2 = limb(S1, W, l[0], l[1], e); JS, JE, JW = J['arm.' + q], J['fore.' + q], J['hand.' + q]; pr = s.rest['arm' + q]
        u = (W2 - S1).normalized(); pole = (E - S1) - u * (E - S1).dot(u); pole = pole.normalized() if pole.length > 1e-4 else e
        M['arm.' + q] = about(frame(E - S1, pole) @ frame(JE - JS, pr).transposed(), JS, S1)
        RF = frame(W2 - E, pole) @ frame(JW - JE, pr).transposed(); M['fore.' + q] = about(RF, JE, E)
        # share the wrist's roll with the forearm so a sleeve twists instead of pinching
        ax = (W2 - E).normalized(); dq = (RH @ RF.transposed()).to_quaternion(); tw = 2 * math.atan2(V(dq.x, dq.y, dq.z).dot(ax), dq.w); tw = (tw + math.pi) % (2 * math.pi) - math.pi
        M['twist.' + q] = about(Matrix.Rotation(tw * .55, 3, ax) @ RF, J['twist.' + q], go(M['fore.' + q], J['twist.' + q]))
        M['hand.' + q] = about(RH, JW, W2); M['gap.' + q] = W - W2; M['off.' + q] = (W - W2).length * s.scale
        for n_, (R, p) in fk['bones'].items(): M[n_] = about(RH @ R, J[n_], W2 + RH @ (p - JW))
        M['at.' + q] = {n_: W2 + RH @ (p - JW) for n_, p in fk['at'].items()}
    def _fingers(s, q, sg, g):
        """Finger bones in the rest hand, and the useful points on that hand."""
        J = s.J; d0, n = s.rest['hand' + q]; out = {}; tips = {}
        for i in range(1, 6):
            j = 12 if i == 1 else (i - 2) * 3; ch = [J['f%d%d.%s' % (i, k, q)] for k in (1, 2, 3, 4)]; ang = BEND[min(i, 2)]
            if i == 1: m = (J['f31.' + q] + n * .035 - ch[3]).normalized()
            else: m = n
            R = Matrix.Identity(3); p = ch[0].copy()
            for k in range(3):
                d = (ch[k + 1] - ch[k]).normalized(); axis = d.cross(m if i == 1 else n)
                if axis.length < 1e-5: axis = d.orthogonal()
                R = R @ Matrix.Rotation(rad(ang[k]) * g[j + k], 3, axis.normalized()); out['f%d%d.%s' % (i, k + 1, q)] = (R, p.copy()); p = p + R @ (ch[k + 1] - ch[k])
            tips[i] = p
        W = J['hand.' + q]; mid = J['f31.' + q]; palm = W.lerp(mid, .78) + n * .020
        at = {'wrist': W, 'palm': palm, 'tip': tips[2], 'pinch': tips[1].lerp(tips[2].lerp(tips[3], .35), .5), 'grip': s._bar(q, .022), 'thumb': tips[1]}
        return dict(bones=out, at=at)

    # ---------------------------------------------------------------- writing it to Blender
    def basis(s, f):
        """Local rotation of every bone, as Blender wants it."""
        M = s.solve(f); out = {}
        for b, p in PARENT.items():
            R = M[b][0] if p is None else M[p][0].transposed() @ M[b][0]
            out[b] = R.to_quaternion()
        out['_hip'] = go(M['pelvis'], s.J['pelvis']) - s.J['pelvis']; out['_root'] = s.root(f); out['_M'] = M; return out
    def show(s, f):
        """Pose the person for one frame, for a still."""
        X = s.basis(f); o = s.arm
        if o.animation_data: o.animation_data_clear()
        for b in PARENT: o.pose.bones[b].rotation_quaternion = X[b]
        o.pose.bones['pelvis'].location = X['_hip']; R, p = X['_root']; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = R.to_quaternion(); o.location = p
    def bake(s, frames):
        frames = sorted(set(int(f) for f in frames)); Q = {b: [] for b in PARENT}; hip = []; root = []
        for f in frames:
            X = s.basis(f)
            for b in PARENT:
                q = X[b]
                if Q[b] and q.dot(Q[b][-1]) < 0: q = -q
                Q[b].append(q)
            hip.append(X['_hip']); r = X['_root'][0].to_quaternion()
            if root and r.dot(root[-1][0]) < 0: r = -r
            root.append((r, X['_root'][1]))
        s.arm.rotation_mode = 'QUATERNION'
        write(s.arm, frames, {('pose.bones["%s"].rotation_quaternion' % b, i): [q[i] for q in Q[b]] for b in PARENT for i in range(4)}
              | {('pose.bones["pelvis"].location', i): [h[i] for h in hip] for i in range(3)}
              | {('rotation_quaternion', i): [r[0][i] for r in root] for i in range(4)} | {('location', i): [r[1][i] for r in root] for i in range(3)})
    def misses(s, frames):
        """Hands that were told to touch something and did not get there."""
        out = []
        for f in frames:
            M = None
            for q in 'LR':
                a, b, t = s._pair('hand' + q, f); h = b if t >= .999 else a if t <= .001 else None
                if h is None or h == 'hang' or h[0] != 'world': continue
                M = M or s.solve(f)
                if M['off.' + q] > .012: out.append((f, s.name, q, round(M['off.' + q], 3)))
        return out

def write(o, frames, curves, keep=False):
    from bpy_extras import anim_utils
    ad = o.animation_data_create(); act = bpy.data.actions.new(o.name) if not (keep and ad.action) else ad.action; ad.action = act
    slot = ad.action_slot or act.slots.new('OBJECT', o.name[:60]); ad.action_slot = slot; bag = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    for (path, i), v in curves.items():
        c = bag.fcurves.find(path, index=i) or bag.fcurves.new(path, index=i); old = {round(k.co.x): k.co.y for k in c.keyframe_points} if keep else {}
        old.update(zip(frames, v)); fs = sorted(old); n = len(fs) - len(c.keyframe_points)
        if n > 0: c.keyframe_points.add(n)
        c.keyframe_points.foreach_set('co', [x for f in fs for x in (f, old[f])]); c.keyframe_points.foreach_set('interpolation', [1] * len(fs)); c.update()

def thing(t):
    """The object a target belongs to, if it is one."""
    return t if hasattr(t, 'matrix_world') else t[0] if isinstance(t, (tuple, list)) and len(t) == 2 and hasattr(t[0], 'matrix_world') else None
def _carried(g, f, _mem={}):
    """Where a held thing is on a frame while it is held."""
    s, o, q = g['who'], g['obj'], g['hand']; p, H = s.hand_at(f, q, g['part']); yaw = lambda x: next((w.where(x)[2] for w in s.walks if w.f0 <= x < w.f1), s.at('yaw', x)); sc = g['rest'].to_scale(); hold = V(o.get('hold') or (0, 0, 0)); bar = V(o.get('bar') or (0, 0, 1)).normalized()
    if g['fresh']:
        if g['level']: a = yaw(f); R = rot('Z', -a) if abs(bar.z) > .5 else rot('Z', -a) @ rot('Z', 90 - math.degrees(math.atan2(bar.y, bar.x)))
        else: x = V(1, 0, 0) if abs(bar.x) < .7 else V(0, 0, 1); x = (x - bar * x.dot(bar)).normalized(); R = H @ Matrix((x, bar.cross(x), bar))
        t = g['turn']; R = R @ rot('Z', t[2]) @ rot('Y', t[1]) @ rot('X', t[0]); return Matrix.LocRotScale(p - R @ V([a * b for a, b in zip(hold, sc)]), R, sc)
    if 'grab' not in g: g['grab'] = (*s.hand_at(g['frm'], q, g['part']), yaw(g['frm']))
    p0, H0, a0 = g['grab']; D = rot('Z', a0 - yaw(f)) if g['level'] else H @ H0.transposed(); return Matrix.LocRotScale(p + D @ (g['rest'].to_translation() - p0), D @ g['rest'].to_quaternion().to_matrix(), sc)
def where(o, f):
    """Matrix of an object on a frame, also while someone is carrying it."""
    for g in sorted(HELD, key=lambda g: g['frm']):
        if g['obj'] is o and g['frm'] <= f: g.setdefault('rest', place(o, g['frm'])); m = _carried(g, min(f, g['till'])); return m
    return place(o, f)
def settle(last):
    """Write down where everything that is carried goes, once all the poses are known."""
    for g in sorted(HELD, key=lambda g: g['frm']):
        s, o, a, b, q = g['who'], g['obj'], g['frm'], min(g['till'], last + 3), 'grip' + g['hand']
        if a > last: continue
        if isinstance(g['part'], float):      # fingers stay closed for as long as something is in them
            w = s._wrap(g['hand'], g['part']); ks = [k for k in s.keys[q] if not a <= k[0] <= b] + [(a, w, 'smooth'), (b, w, 'smooth')]
            if b < last and not any(b < k[0] <= b + 14 for k in ks): ks.append((b + 7, curl('wide'), 'smooth'))
            s.keys[q] = sorted(ks, key=lambda k: k[0])
        g['rest'] = place(o, a); g.pop('grab', None); fs = list(range(a, b + 1)); L = []; E = []
        for f in fs:
            m = _carried(g, f)
            if o.parent: m = (place(o.parent, f) @ o.matrix_parent_inverse).inverted() @ m
            L.append(m.to_translation()); E.append(m.to_euler('XYZ', E[-1]) if E else m.to_euler('XYZ'))
        if a > 1: m = g['rest'] if not o.parent else (place(o.parent, a) @ o.matrix_parent_inverse).inverted() @ g['rest']; fs.insert(0, a - 1); L.insert(0, m.to_translation()); E.insert(0, m.to_euler('XYZ', E[0]))
        o.rotation_mode = 'XYZ'; write(o, fs, {('location', i): [v[i] for v in L] for i in range(3)} | {('rotation_euler', i): [v[i] for v in E] for i in range(3)}, keep=True)

def point_of(t, f=None):
    """World position of a point, an object, (object, offset), a person's head, or {frame: any of these} on frame f."""
    if isinstance(t, dict):
        ks = sorted(t); f = f or ks[0]; j = max([k for k in ks if k <= f] or ks[:1]); n = next((k for k in ks if k > f), None); a = V(point_of(t[j], f)); return a if n is None or f < ks[0] else a.lerp(V(point_of(t[n], f)), easy((f - j) / (n - j)))
    if callable(t): return V(t(f or 1))
    if isinstance(t, Person): return t.head_at(f or 1)
    if hasattr(t, 'spot'): return t.spot('head', f or 1)
    if isinstance(t, (tuple, list)) and len(t) in (2, 3) and hasattr(t[0], 'spot'): return t[0].spot(t[1], f or 1, *t[2:])
    if hasattr(t, 'matrix_world'): return place(t, f) @ V(0, 0, 0)
    if isinstance(t, (tuple, list)) and len(t) == 2 and hasattr(t[0], 'matrix_world'): return place(t[0], f) @ V(t[1])
    return V(t[0], t[1], t[2] if len(t) > 2 else 1.5)
def place(o, f=None):
    """Matrix of an object on a frame, read from its keys so nothing has to be re-evaluated."""
    ad = o.animation_data
    if f is None or not ad or not ad.action:
        m = o.matrix_basis
    else:
        from bpy_extras import anim_utils
        bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot); L = o.location.copy(); S = o.scale.copy(); E = o.rotation_euler.copy(); Q = o.rotation_quaternion.copy()
        for c in (bag.fcurves if bag else []):
            t = {'location': L, 'scale': S, 'rotation_euler': E, 'rotation_quaternion': Q}.get(c.data_path)
            if t is not None: t[c.array_index] = c.evaluate(f)
        m = Matrix.LocRotScale(L, Q if o.rotation_mode == 'QUATERNION' else E, S)
    return (place(o.parent, f) @ o.matrix_parent_inverse @ m) if o.parent else m

class Walk:
    """Footfalls along a path. phase counts steps: foot k lands when phase is k."""
    def __init__(w, p, pts, f0, f1, speed, then_face, run):
        # round the corners, then measure the path
        for _ in range(3):
            if len(pts) > 2: pts = [pts[0]] + [q for a, b in zip(pts, pts[1:]) for q in (a.lerp(b, .25), a.lerp(b, .75))][1:-1] + [pts[-1]]
        w.p = p; w.pts = pts; d = [0.]
        for a, b in zip(pts, pts[1:]): d.append(d[-1] + (b - a).length)
        w.d = d; L = d[-1]; w.L = L; k = p.scale * p.k / 1.072; rate = (1.86 if not run else 2.7) / 24; step = min(.74, speed / (rate * 24)) * k if not run else 1.05 * k
        w.N = max(1, round(L / step)); w.f0 = f0
        if f1: w.N = max(1, round((f1 - f0) * rate) - 1)
        if L / w.N > .80 * k and not run: w.N = math.ceil(L / (.80 * k))
        w.step = L / w.N; w.f1 = int(f1 or round(f0 + (w.N + 1) / rate)); w.rate = (w.N + 1) / (w.f1 - f0); w.end = pts[-1]
        w.yaw0 = p.at('yaw', f0); a = w.head(L); w.yaw1 = p._face(then_face, f0) if isinstance(then_face, (int, float)) else (math.degrees(math.atan2(point_of(then_face)[0] - pts[-1].x, point_of(then_face)[1] - pts[-1].y)) if then_face is not None else a)
        w.first = 'R'; w.run = run
        w.yaw1 = w.unwrap(a) + ((w.yaw1 - a + 180) % 360 - 180)
    def unwrap(w, a): return w.yaw0 + (a - w.yaw0 + 180) % 360 - 180
    def spot(w, s):
        s = max(0., min(w.L, s))
        for i in range(len(w.pts) - 1):
            if s <= w.d[i + 1] or i == len(w.pts) - 2:
                n = w.d[i + 1] - w.d[i]; return w.pts[i].lerp(w.pts[i + 1], (s - w.d[i]) / n if n > 1e-9 else 1)
    def head(w, s):
        a, b = w.spot(s - .30), w.spot(s + .30); d = b - a; return math.degrees(math.atan2(d.x, d.y))
    def body(w, ph):
        N = w.N
        if ph < 1: return w.step * .5 * ph * ph
        if ph > N: return w.step * (N - .5 * (N + 1 - ph) ** 2)
        return w.step * (ph - .5)
    def dir(w, ph):
        s = w.body(ph); a = w.unwrap(w.head(s)); a = w.yaw0 + (a - w.yaw0) * easy(ph / 1.4) if ph < 1.4 else a
        return a + (w.yaw1 - a) * easy((ph - w.N + .3) / 1.3) if ph > w.N - .3 else a
    def where(w, f):
        ph = (f - w.f0) * w.rate; q = w.spot(w.body(ph)); return q.x, q.y, w.dir(ph)
    def mark(w, k, side):
        """Where a foot stands after step k, and which way it points."""
        k = max(0, min(w.N, k)); s = k * w.step; c = w.spot(s); a = w.dir(k + .5 if 0 < k < w.N else (0 if k == 0 else w.N + 1)); sg = 1 if side == 'L' else -1; h = STAND['foot' + side]
        ends = k == 0 or k == w.N; sd = abs(h[0]) if ends else .070; fw = h[1] if ends else 0.; r = rad(a); left = V(-math.cos(r), math.sin(r)); fo = V(math.sin(r), math.cos(r))
        out = h[4] if ends else 6; q = c + left * (sg * sd * w.p.scale) + fo * (fw * w.p.scale); return q, a - sg * out
    def gait(w, f):
        ph = (f - w.f0) * w.rate; N = w.N; amp = easy(ph) * easy(N + 1 - ph); k = w.p.k; out = {}; now = w.dir(ph)
        for side in 'LR':
            odd = side == w.first; ks = [0] + [i for i in range(1, N + 2) if (i % 2 == 1) == odd]; j = max([i for i in ks if i <= ph + 1e-9]); nx = next((i for i in ks if i > j), None)
            A, ya = w.mark(j, side); lift = (nx - .80) if nx else 1e9
            def heel(p): return max(0., (p - (nx - .80 - .52)) / .52) if nx else 0.
            if ph < lift or nx is None:
                r = max(0., 1 - (ph - j) / .16) if j > 0 else 0.; r *= 1. if j <= N - 1 else .5
                pitch = 17 * r * amp if r > 0 else -46 * easy(heel(ph)) * (1 if nx is not None else 0) * (.55 if j == 0 else 1); P = A; yaw = ya; z = 0.
            else:
                u = (ph - lift) / .80; Bp, yb = w.mark(nx, side); P = A.lerp(Bp, easy(u) * .35 + smooth(u) * .65); yaw = ya + ((yb - ya + 180) % 360 - 180) * easy(u)
                small = .55 if j == 0 else 1; last = .5 if nx > N - 0 else 1
                pitch = (-46 * small * (1 - easy(u / .55)) if u < .55 else 0) + (17 * last * easy((u - .55) / .45) if u > .55 else 0); z = (.040 + .03 * w.run) * math.sin(math.pi * u) ** 1.2
            # roll about the ball or the heel so the sole never slides or sinks
            rr = rad(yaw); fo = V(math.sin(rr), math.cos(rr), 0); pr = rad(pitch); piv = (.128 if pitch < 0 else -.045) * k * w.p.scale
            pos = V(P.x, P.y, z) + fo * (piv - piv * math.cos(pr)) + V(0, 0, -piv * math.sin(pr))
            out['foot' + side] = ((pos.x, pos.y, pos.z / w.p.scale), pitch, -(yaw - now))
        c = math.cos(math.pi * ph); s = math.sin(math.pi * ph); sg = -1 if w.first == 'R' else 1     # sg: which side carries weight on odd steps
        turnp = sg * 4.5 * c * amp                                                                   # hips turn towards the leading leg
        out.update(up=(-.012 - .016 * math.cos(2 * math.pi * (ph - .12))) * amp, side=-sg * .017 * s * amp * -1, pelvis=(2.2 * amp + 6 * w.run * amp, -sg * -2.4 * s * amp, turnp), spine=(.6 * amp, sg * -2.0 * s * amp, -turnp * 1.9))
        a = 21 * (1 + .7 * w.run); out['armL'] = -(a * c * sg) * amp + 2 * amp; out['armR'] = (a * c * sg) * amp + 2 * amp; return out
