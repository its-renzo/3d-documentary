"""Clothes, hats and hair. dress() is called by Person; colours come from colors={'jacket': '#223', ...}."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, noise
from surfaces import mat, rgb, combed

# which loose piece of each MakeHuman suit is what
PARTS = {'man_tie': {0: 'trousers', 1: 'tie', 2: 'tie', 3: 'shirt', 6: 'jacket'}, 'man_suit': {6: 'tie', 7: 'shirt', 11: 'jacket', 12: 'trousers', 13: 'shirt', 14: 'shirt'},
         'man_double': {0: 'trousers', 11: 'jacket', 12: 'tie', 13: 'tie', 14: 'shirt', 15: 'shirt', 16: 'shirt'}, 'man_bow': {0: 'trousers', 1: 'shirt', 4: 'jacket', 13: 'tie', 14: 'tie', 15: 'tie'},
         'woman_suit': {0: None, 1: 'trousers', 2: 'shirt', 5: 'jacket'}, 'woman_tie': {6: 'tie', 7: 'shirt', 11: 'jacket', 12: 'trousers', 13: 'shirt', 14: 'shirt'},
         'woman_double': {6: 'trousers', 11: 'jacket', 12: 'tie', 13: 'tie', 14: 'shirt', 15: 'shirt', 16: 'shirt'}}
BASE = dict(jacket='#23272d', trousers='#23272d', shirt='#d9d6cc', tie='#5a1f1f', top='#3a4147', button='#15110e', boots='#1a1310', coat='#4a3f33', belt='#17120f', hat='#20242a', hair='#1c1612', trim='#a8853d', skin='#e2dfd6', gloves='#221a15')
OUTFITS = ('suit', 'jacket', 'double', 'tuxedo', 'tee', 'jumper', 'shirt', 'overalls', 'uniform', 'soldier', 'coat', 'labcoat', 'dress', 'robe', 'space', 'bare')
KIND = dict(jacket='wool', trousers='wool', shirt='cotton', tie='cloth', top='cloth', button='plastic', boots='leather', coat='wool', belt='leather', hat='wool', trim='brass', gloves='leather')

def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
class Fit:
    """One person's clothes being made in the rest pose, then tied to the bones."""
    def __init__(s, p):
        from people import data
        s.p = p; s.D = data(); s.B = [str(b) for b in s.D['bones']]; s.mats = {}; s.k = p.k; s.loose = None
    def m(s, role, kind=None, **kw):
        if role not in s.mats:
            c = s.p.colors.get(role, BASE.get(role, '#444444')); kw.setdefault('wear', .06); kw.setdefault('dirt', .10); kw.setdefault('scale', .8)
            s.mats[role] = c if isinstance(c, bpy.types.Material) else mat(s.p.name + ' ' + role, kind or KIND.get(role, 'cloth'), c, **kw)
        return s.mats[role]
    def load(s, tag):
        D = s.D; t = s.p.kind + '_' + tag; W = np.zeros((len(D[t + '_v']), len(s.B)), np.float32); np.put_along_axis(W, D[t + '_b'].astype(int), D[t + '_w'].astype(np.float32) / 65535, 1)
        v = D[t + '_v'].astype(float)
        if tag == 'top' and s.loose:
            if 'v' not in s.loose: s.loose['v'] = s.hang(v, W, **{a: b for a, b in s.loose.items()})
            v = s.loose['v']
        return v, [[int(i) for i in q if i >= 0] for q in D[t + '_f']], W, D[t + '_m']
    def hang(s, v, W, lo=.80, belt=None, slope=.05, cuff=.040, cinch=0.):
        """Let a garment hang from the chest and shoulder blades instead of shrink-wrapping the body. A belt gathers it at the waist."""
        k = s.k; v = v.copy(); cuff *= 1. if s.p.kind == 'man' else .84; arm = s.group(W, 'arm', 'fore', 'twist', 'hand', 'fingers'); T = (arm < .45) & (v[:, 2] > (lo - .10) * k) & (v[:, 2] < 1.47 * k); yc = float((v[T, 1].max() + v[T, 1].min()) / 2)
        a = np.arctan2(v[:, 0], -(v[:, 1] - yc)); r = np.hypot(v[:, 0], v[:, 1] - yc); nz, na = 56, 64; Z = np.linspace((lo - .08) * k, 1.45 * k, nz); A = np.arange(na) / na * 2 * np.pi - np.pi; dz = Z[1] - Z[0]; R = np.zeros((nz, na)); ta, tr, tz = a[T], r[T], v[T, 2]
        for i in range(nz):
            w = np.exp(-((tz - Z[i]) / (.016 * k)) ** 2)[:, None] * np.exp(-((ta[:, None] - A[None] + np.pi) % (2 * np.pi) - np.pi) ** 2 / .012); R[i] = (w * tr[:, None]).sum(0) / np.maximum(w.sum(0), 1e-9)
        body = R.copy()
        for m in range(1, 12): c = math.cos(2 * math.pi * m / na); p, q = np.roll(R, m, 1), np.roll(R, -m, 1); R = np.maximum(R, 2 * p * q * c / np.maximum(p + q, 1e-6))      # cloth spans a hollow
        for _ in range(10): R = np.maximum(body, (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4 + .0006)      # no muscles showing through
        for i in range(nz - 2, -1, -1): R[i] = np.maximum(R[i], R[i + 1] - slope * dz)      # and falls straight from whatever sticks out above
        if belt: g = np.exp(-((Z - belt * k) / (.050 * k)) ** 2)[:, None]; R = body * g + R * (1 - g)
        if cinch: R = body * (1 - cinch * np.exp(-((Z - belt * k) / (.105 * k)) ** 2)[:, None])      # a fitted waist
        for _ in range(3): R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4; R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        fi = np.clip((v[:, 2] - Z[0]) / dz, 0, nz - 1.001); fj = (a + np.pi) / (2 * np.pi) * na; i = fi.astype(int); j = fj.astype(int) % na; u, w = fi - i, fj - np.floor(fj); j2 = (j + 1) % na
        new = (R[i, j] * (1 - w) + R[i, j2] * w) * (1 - u) + (R[i + 1, j] * (1 - w) + R[i + 1, j2] * w) * u; far = np.clip(new - r, -.05 if cinch else 0, .09) * (1 - ss(.05, .5, arm)) * (1 - ss(1.30, 1.42, v[:, 2] / k)) * ss((lo - .10) * k, (lo - .04) * k, v[:, 2])
        v[:, 0] += np.sin(a) * far; v[:, 1] -= np.cos(a) * far
        for q in 'LR':      # sleeves keep their width down to the cuff
            for b, e, names in (('arm', 'fore', ('arm',)), ('fore', 'hand', ('fore', 'twist'))):
                P = np.array(s.p.J[b + '.' + q]); d = np.array(s.p.J[e + '.' + q]) - P; L = np.linalg.norm(d); d /= L; h = (v - P) @ d; o = v - P - h[:, None] * d; n = np.linalg.norm(o, axis=1); g = W[:, [x for x, c in enumerate(s.B) if c in [y + '.' + q for y in names]]].sum(1); want = np.maximum(n, cuff * k * (1.12 if b == 'arm' else 1.)); v += o / np.maximum(n, 1e-6)[:, None] * ((want - n) * ss(.3, .9, g) * (n > .008))[:, None]
        return v
    def along(s, v, chain):
        """How far each point is along a limb: 0 at its root, 1 at the first joint, 2 at the second."""
        J = s.p.J; best = np.full(len(v), 9.); out = np.zeros(len(v))
        for q in 'LR':
            P = [np.array(J[c + '.' + q]) for c in chain]
            for i in range(len(P) - 1):
                d = P[i + 1] - P[i]; L = np.linalg.norm(d); u = (v - P[i]) @ d / L ** 2; hi = 9 if i == len(P) - 2 else 1; lo = -9 if i == 0 else 0; uc = np.clip(u, lo, hi); r = np.linalg.norm(v - P[i] - uc[:, None] * d, axis=1) ; m = r < best; best[m] = r[m]; out[m] = i + uc[m]
        return out
    def group(s, W, *names): return W[:, [i for i, b in enumerate(s.B) if b.split('.')[0] in names or (b[0] == 'f' and b[1].isdigit() and 'fingers' in names)]].sum(1)
    def make(s, name, v, F, W, mats, idx=None, sub=1, solid=0., grow=0., crease=0., calm=0, cut=None, pick=None, ease=0):
        """Mesh plus bone weights. grow pushes it off the skin, cut is a list of (which faces, point, direction) to trim cleanly."""
        p = s.p; me = bpy.data.meshes.new(p.name + ' ' + name); keep = [i for i, f in enumerate(F) if pick is None or all(pick[j] for j in f)]; used = np.unique([j for i in keep for j in F[i]]); mp = -np.ones(len(v), int); mp[used] = np.arange(len(used))
        me.from_pydata(v[used].tolist(), [], [[int(mp[j]) for j in F[i]] for i in keep]); me.update()
        o = bpy.data.objects.new(p.name + ' ' + name, me); p.col.objects.link(o); w = W[used]
        for b in np.flatnonzero(w.max(0) > .002):
            g = o.vertex_groups.new(name=s.B[b]); r = np.flatnonzero(w[:, b] > .002)
            for i in r: g.add([int(i)], float(w[i, b]), 'REPLACE')
        if grow or cut or calm or crease:
            bm = bmesh.new(); bm.from_mesh(me)
            for _ in range(calm): bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            for test, co, no in cut or []:
                g = [f for f in bm.faces if test(f.calc_center_median())]; g = list({x for f in g for x in (*f.verts, *f.edges)}) + g; bmesh.ops.bisect_plane(bm, geom=g, dist=1e-5, plane_co=co, plane_no=no, clear_outer=True)
            bm.normal_update()
            n = [x.normal.copy() for x in bm.verts]
            for x, a in zip(bm.verts, n): x.co += a * (grow + (crease * .62 * noise.fractal(x.co / .085, 1., 2., 2) if crease else 0.))      # soft folds that stay with the cloth
            bm.to_mesh(me); bm.free()
        from kit import box_uv
        box_uv(me)
        for q in mats: me.materials.append(q)
        if idx is not None: me.polygons.foreach_set('material_index', np.asarray(idx)[keep].astype(np.int32))
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); o.parent = p.arm; a = o.modifiers.new('bones', 'ARMATURE'); a.object = p.arm; a.use_deform_preserve_volume = True
        if ease: q = o.modifiers.new('ease', 'CORRECTIVE_SMOOTH'); q.factor = .6; q.iterations = ease; q.smooth_type = 'LENGTH_WEIGHTED'; q.rest_source = 'ORCO'      # softer armpits, elbows and knees
        if solid: q = o.modifiers.new('thick', 'SOLIDIFY'); q.thickness = solid; q.offset = 1; q.use_rim = True
        if sub: q = o.modifiers.new('smooth', 'SUBSURF'); q.levels = 1; q.render_levels = sub; q.use_limit_surface = False
        p.pieces.append(o); o['who'] = p.name; return o
    def solid_on(s, name, verts, faces, bone, m, sub=1, bevel=0.):
        W = np.zeros((len(verts), len(s.B)), np.float32); W[:, s.B.index(bone)] = 1; o = s.make(name, np.asarray(verts, float), faces, W, [m], sub=sub)
        if bevel: b = o.modifiers.new('edge', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'
        return o
    # ------------------------------------------------------- skin
    def skin(s, sleeve=1.9, collar=None, legs=None, m=None):
        """Head and hands always. sleeve is where bare arm starts (0 shoulder, 1 elbow, 2 wrist), legs the same from hip to ankle."""
        sk = m or s.m('skin', 'skin', wear=0, dirt=.0); v, F, W, _ = s.load('head'); s.make('head', v, F, W, [sk], sub=1)
        v, F, W, _ = s.load('body'); arm = s.group(W, 'arm', 'fore', 'twist', 'hand', 'fingers'); a = s.along(v, ('arm', 'fore', 'hand')); pick = (arm > .5) & (a > sleeve - .07)
        if collar is not None: pick |= (v[:, 2] > collar - .05) & (arm < .6)
        if 'gloves' in s.p.colors and sleeve > 0: s.make('gloves', v, F, W, [s.m('gloves')], sub=2, grow=.0032, crease=.004, pick=(arm > .5) & (a > 1.90)); pick &= ~((arm > .5) & (a > 2.03))
        if legs is not None: lg = s.group(W, 'thigh', 'shin', 'foot', 'toe'); pick |= (lg > .5) & (s.along(v, ('thigh', 'shin', 'foot')) > legs - .1)
        return s.make('hands', v, F, W, [sk], sub=2, pick=pick)
    def boots(s): v, F, W, _ = s.load('boots'); return s.make('boots', v, F, W, [s.m('boots', wear=.3, dirt=.3)], sub=1)
    def suit(s, tag, without=()):
        v, F, W, part = s.load(tag); P = {a: None if b in without else b for a, b in PARTS[s.p.kind + '_' + tag].items()}
        if 'jacket' in without: P.update({q: None for q in set(part.tolist()) if q not in P})
        roles = ['jacket', 'trousers', 'shirt', 'tie', 'button']; idx = np.array([roles.index(P.get(int(q), 'button') or 'button') for q in part]); ok = np.array([P.get(int(q), 1) is not None for q in part]); pick = np.zeros(len(v), bool); pick[np.unique([j for f, g in zip(F, ok) if g for j in f])] = True
        o = s.make('suit', v, F, W, [s.m(r) for r in roles], idx, sub=1, crease=.007, pick=pick, ease=10); return o
    # ------------------------------------------------------- garments cut from the body-hugging helper
    def top(s, role='top', hem=.86, sleeve=1.92, neck=1.475, grow=.011, solid=.004, crease=.011, name='top', drop=.02, kind=None, calm=2, slit=0.):
        k = s.k; v, F, W, _ = s.load('top'); J = s.p.J; cut = [(lambda c: c.z < 1.1 * k and abs(c.x) < .24 * k, (0, 0, hem * k), (0, 0, -1)), (lambda c: c.z > 1.33 * k and abs(c.x) < .14 * k, (0, -.06 * k, (neck - drop) * k), Vector((0, -.42, 1)).normalized())]
        for q, sg in (('L', 1), ('R', -1)):
            c = [J['arm.' + q], J['fore.' + q], J['hand.' + q]]; i = min(1, int(sleeve)); d = (c[i + 1] - c[i]); pt = c[i] + d * (sleeve - i); cut.append((lambda c, sg=sg: c.x * sg > .19 * k and c.z > .95 * k, tuple(pt), tuple(d.normalized())))
        if slit: v = v.copy(); m = (v[:, 1] < -.03) & (abs(v[:, 0]) < .03); v[m, 0] = np.where(v[m, 0] == 0, 0, v[m, 0])
        return s.make(name, v, F, W, [s.m(role, kind)], sub=2, solid=solid, grow=grow, crease=crease, calm=calm, cut=cut, pick=v[:, 2] > (hem - .11) * k, ease=8)
    def tails(s, o, to, flare=.05, slit=0., rings=7):
        """Carry the hem of a finished top down to height `to`. The cloth follows the thighs more the lower it hangs."""
        me = o.data; k = s.k; bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.verify(); bm.edges.ensure_lookup_table(); E = [e for e in bm.edges if e.is_boundary]; seen = set(); loops = []
        for e in E:
            if e in seen: continue
            L = [e]; seen.add(e); st = [e]
            while st:
                q = st.pop()
                for v in q.verts:
                    for x in v.link_edges:
                        if x.is_boundary and x not in seen: seen.add(x); L.append(x); st.append(x)
            loops.append(L)
        hem = min(loops, key=lambda L: sum(v.co.z for e in L for v in e.verts) / len(L)); vs = list({v for e in hem for v in e.verts}); c = Vector((0, sum(v.co.y for v in vs) / len(vs), 0)); vs.sort(key=lambda v: math.atan2(v.co.x, -(v.co.y - c.y))); z0 = sum(v.co.z for v in vs) / len(vs); gi = {g.name: g.index for g in o.vertex_groups}
        for n in ('thigh.L', 'thigh.R', 'pelvis', 'shin.L', 'shin.R'):
            if n not in gi: gi[n] = o.vertex_groups.new(name=n).index
        rows = [vs]; n = len(vs)
        for j in range(1, rings + 1):
            t = j / rings; row = []
            for v in vs:
                d = Vector((v.co.x, v.co.y - c.y, 0)); r = d.length; a = math.atan2(d.x, -d.y); q = bm.verts.new((d.x * (1 + flare * t / r), c.y + d.y * (1 + flare * t * .8 / r) , z0 + (to * k - z0) * t)); L = float(ss(-.09, .09, q.co.x)); m = .62 * min(1, t * 1.6 + .25); q[dl].clear()
                q[dl][gi['pelvis']] = 1 - m; q[dl][gi['thigh.L']] = m * L; q[dl][gi['thigh.R']] = m * (1 - L); row.append(q)
            rows.append(row)
        for A, Q in zip(rows, rows[1:]):
            for i in range(n):
                a = math.atan2(vs[i].co.x, -(vs[i].co.y - c.y)); b = math.atan2(vs[(i + 1) % n].co.x, -(vs[(i + 1) % n].co.y - c.y))
                if slit and min(abs(a), abs(b)) < slit and abs(a - b) < 1: continue
                bm.faces.new((A[i], A[(i + 1) % n], Q[(i + 1) % n], Q[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); me.uv_layers.remove(me.uv_layers['metres']); from kit import box_uv; box_uv(me); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); return o
    def slacks(s, role='trousers', grow=.004, hem=.055, waist=1.02, kind=None, crease=.010):
        k = s.k; v, F, W, _ = s.load('slacks'); arm = s.group(W, 'arm', 'fore', 'twist', 'hand', 'fingers', 'clav'); return s.make('trousers', v, F, W, [s.m(role, kind)], sub=2, solid=.003, grow=grow, crease=crease, calm=1, pick=(v[:, 2] < 1.12 * k) & (arm < .3), cut=[(lambda c: c.z > .9 * k, (0, 0, waist * k), (0, 0, 1)), (lambda c: c.z < .2 * k, (0, 0, hem * k), (0, 0, -1))])
    def skirt(s, role, hem=.45, grow=.004, name='skirt', wide=1., kind=None, open_front=False, solid=.004, crease=.012):
        k = s.k; v, F, W, _ = s.load('skirt'); z = v[:, 2]; t = np.clip((1.0 * k - z) / (.9 * k), 0, 1); v = v.copy(); v[:, :2] *= (1 + (wide - 1) * t)[:, None]; pick = None
        if open_front: a = np.abs(np.arctan2(v[:, 0], -v[:, 1])); pick = a > .07
        return s.make(name, v, F, W, [s.m(role, kind)], sub=2, solid=solid, grow=grow, crease=crease, cut=[(lambda c: True, (0, 0, hem * k), (0, 0, -1))], pick=pick)
    def ring(s, name, z, h, m, grow=.018, bone=None):
        """A belt or waistband that follows the body at height z."""
        k = s.k; v, F, W, _ = s.load('top'); arm = s.group(W, 'arm', 'fore', 'twist', 'hand', 'fingers', 'clav'); return s.make(name, v, F, W, [m], sub=2, solid=.004, grow=grow, calm=2, pick=(arm < .3) & (abs(v[:, 2] - z * k) < .10 * k), cut=[(lambda c: True, (0, 0, (z + h / 2) * k), (0, 0, 1)), (lambda c: True, (0, 0, (z - h / 2) * k), (0, 0, -1))])
    def studs(s, zs, xs, m, r=.008, grow=.017, name='buttons'):
        """Buttons down the front, sitting on the garment."""
        v, F, W, _ = s.load('top'); k = s.k; VV = []; FF = []; WW = []
        for z in zs:
            for x in xs:
                c = np.flatnonzero((v[:, 1] < 0) & (abs(v[:, 0]) < .16)); d = np.hypot(v[c, 0] - x * k, (v[c, 2] - z * k)); i = c[np.argsort(d)[:4]]; w = 1 / (np.sort(d)[:4] + .003); w /= w.sum(); y = (v[i, 1] * w).sum() - grow; q = len(VV) * 1
                for rr, dy in ((r, .0), (r, -.003), (r * .7, -.0045)):
                    for a in range(10): VV.append((x * k + rr * math.cos(a * .6283), y + dy, z * k + rr * math.sin(a * .6283))); WW.append((W[i] * w[:, None]).sum(0))
                for j in range(2): FF += [[q + j * 10 + a, q + j * 10 + (a + 1) % 10, q + (j + 1) * 10 + (a + 1) % 10, q + (j + 1) * 10 + a] for a in range(10)]
                FF.append([q + 20 + a for a in range(10)])
        return s.make(name, np.array(VV), FF, np.array(WW), [m], sub=0)
    # ------------------------------------------------------- hats and hair, in the rest pose, tied to the head
    def brow(s, up=.0):
        v = s.D[s.p.kind + '_head_v']; J = s.p.J['head']; z = J.z + (.062 + up) * s.k; m = (abs(v[:, 2] - z) < .008) & (abs(v[:, 0]) < .085); q = v[m]; return (q[:, 0].max() - q[:, 0].min()) / 2, (q[:, 1].max() - q[:, 1].min()) / 2, (q[:, 1].max() + q[:, 1].min()) / 2, z, float(v[:, 2].max())
    def rings(s, name, rows, m, n=40, tilt=0., sub=2, cap=True, bone='head', solid=0.):
        """rows of (half width, half depth, height, forward shift)."""
        a, b, cy, z, top = s.brow(); v = []; c, sn = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        for w, d, h, sh in rows:
            for i in range(n): t = 2 * math.pi * i / n; x, y, zz = w * math.sin(t), -d * math.cos(t) - sh, h; v.append((x, cy + y * c + zz * sn, z - y * sn + zz * c))
        f = [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(len(rows) - 1) for i in range(n)]
        if cap: f.append([(len(rows) - 1) * n + i for i in range(n)])
        W = np.zeros((len(v), len(s.B)), np.float32); W[:, s.B.index(bone)] = 1; return s.make(name, np.array(v), f, W, [m], sub=sub, solid=solid)
    def visor(s, m, a, b, cy, z, out=.055, drop=.018, half=1.05, name='visor'):
        n = 18; v = []
        for r in (0, 1, 2):
            for i in range(n + 1): t = (i / n * 2 - 1) * half; e = r / 2; g = out * e * max(0, math.cos(t * 1.45)) ** .6; v.append(((a + .004 + g * .5) * math.sin(t), cy - (b + .004 + g) * math.cos(t), z - .004 - drop * e ** 1.3 * max(0, math.cos(t * 1.3)) - .001))
        w = n + 1; f = [[j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i] for j in range(2) for i in range(n)]; W = np.zeros((len(v), len(s.B)), np.float32); W[:, s.B.index('head')] = 1; return s.make(name, np.array(v), f, W, [m], sub=2, solid=.003)
    def hat(s, kind):
        a, b, cy, z, top = s.brow(-.004); a += .006; b += .006; h = top - z; H = s.m('hat', wear=.05, dirt=.1)
        if kind == 'peaked':
            s.rings('cap band', [(a, b, -.016, 0), (a, b, .018, 0)], s.p.colors.get('band') and s.m('band', 'cloth') or s.m('hatband', 'cloth'), cap=False, tilt=-5, solid=.003); s.rings('cap', [(a + .001, b + .001, .016, 0), (a + .016, b + .016, .034, .0), (a + .034, b + .034, h * .72, .004), (a + .030, b + .031, h * .90, .006), (a * .55, b * .55, h + .012, .008), (.004, .004, h + .015, .008)], H, tilt=-6)
            s.visor(mat(s.p.name + ' visor', 'plastic', '#0a0a0b', rough=.14), a, b, cy, z - .006, .052, .026); bx = s.brow()[2] - b - .006; s.solid_on('badge', [(-.012, bx, z + .016), (.012, bx, z + .016), (.009, bx - .006, z + .044), (-.009, bx - .006, z + .044), (0, bx - .006, z + .030)], [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]], 'head', s.m('trim', 'brass'), 0)
        elif kind in ('fedora', 'bowler', 'tophat', 'boater'):
            hh = {'fedora': .112, 'bowler': .118, 'tophat': .165, 'boater': .075}[kind]; bw = {'fedora': .062, 'bowler': .036, 'tophat': .045, 'boater': .058}[kind]; e = {'fedora': (1.0, .90, .60), 'bowler': (1.04, .92, .55), 'tophat': (.97, 1.02, .95), 'boater': (1, 1, .97)}[kind]
            s.rings('crown', [(a, b, 0, 0), (a * e[0], b * e[0], hh * .45, 0), (a * e[1], b * e[1], hh * .86, 0), (a * e[2], b * e[2], hh * (.985 if kind != 'fedora' else .97), 0), (a * .2, b * .45, hh * (1.0 if kind != 'fedora' else .86), 0)], H, tilt=-4); s.rings('brim', [(a - .002, b - .002, .003, 0), (a + bw * .5, b + bw * .55, .0, 0), (a + bw, b + bw * 1.05, .010 if kind != 'boater' else .001, .004)], H, tilt=-4, cap=False, solid=.003); s.rings('hat ribbon', [(a + .002, b + .002, .004, 0), (a * e[0] + .003, b * e[0] + .003, .030, 0)], s.m('hatband', 'cloth'), tilt=-4, cap=False, solid=.0015)
        elif kind in ('helmet', 'hard'):
            m = s.m('hat', 'paint', wear=.5, dirt=.4, rough=.55 if kind == 'helmet' else .3); r = 1.10; s.rings('helmet', [(a * r + .034, b * r + .036, -.030, .004), (a * r + .020, b * r + .018, -.008, 0), (a * r + .012, b * r + .010, .030, 0), (a * r * .92, b * r * .92, .078, 0), (a * .62, b * .62, h + .020, 0), (.006, .006, h + .032, 0)] if kind == 'helmet' else [(a * r + .010, b * r + .020, -.006, .008), (a * r + .006, b * r + .006, .004, 0), (a * r, b * r, .040, 0), (a * .9, b * .9, .085, 0), (a * .5, b * .5, h + .025, 0), (.006, .006, h + .032, 0)], m, tilt=-3, solid=.002)
        elif kind == 'flat': s.rings('cap', [(a, b, -.012, 0), (a + .014, b + .010, .014, .004), (a + .020, b + .026, h * .55, .014), (a + .006, b + .014, h * .86, .012), (a * .5, b * .5, h + .010, .004), (.004, .004, h + .012, 0)], H, tilt=-8); s.visor(H, a, b, cy, z - .010, .040, .014, .85)
        elif kind in ('beanie', 'hood'):
            v, F, W, _ = s.load('head'); J = s.p.J['head']; yy = v[:, 1] - J.y; zz = v[:, 2] - J.z
            if kind == 'beanie': s.make('beanie', v, F, W, [s.m('hat', 'wool')], sub=1, grow=.007, solid=.004, calm=3, pick=zz > (.058 - .30 * np.clip(yy + .02, -.02, .2)) * s.k)
            else: s.make('hood', v, F, W, [s.m('hat', 'cloth')], sub=1, grow=.020, solid=.004, calm=10, crease=.012, pick=(yy > -.045 * s.k) | (zz > .070 * s.k))
    def hair(s, kind='short'):
        """Combed hair: a skin from the crown to a hairline, with locks that run the way it is combed. Angles go from the forehead (0) round to the neck (180)."""
        from mathutils.bvhtree import BVHTree
        CUT = dict(short=dict(top=.017, side=.0060, front=.0, quiff=.009, sweep=48, lock=.0030, line=[(0, .104), (16, .107), (31, .112), (42, .100), (50, .074), (56, .038), (60, .024), (65, .048), (74, .053), (100, .051), (113, .030), (130, -.012), (155, -.036), (180, -.041)]),
                   thick=dict(top=.026, side=.014, front=.0, quiff=.016, sweep=68, lock=.0062, line=[(0, .099), (16, .102), (31, .106), (43, .090), (52, .052), (58, .012), (66, .030), (80, .036), (100, .030), (116, .0), (138, -.040), (180, -.056)]),
                   bun=dict(top=.016, side=.0085, front=.0, quiff=.007, lock=.0022, line=[(0, .108), (16, .106), (32, .099), (44, .080), (54, .050), (61, .034), (67, .049), (80, .053), (100, .050), (116, .018), (138, -.028), (180, -.044)]),
                   bob=dict(top=.020, side=.013, front=.003, lock=.0042, line=[(0, .090), (14, .089), (28, .082), (40, .058), (49, .010), (56, -.048), (64, -.074), (90, -.084), (180, -.090)]))
        c = CUT[kind]; v, F, W, _ = s.load('head'); J = np.array(s.p.J['head']); k = s.k; q = (v - J) / k; T = BVHTree.FromPolygons([tuple(x) for x in q], F); O = Vector((0, .010, .045)); nt, nr = 132, 30; wide = float(np.abs(q[(q[:, 2] > .062), 0]).max()); P = np.zeros((nt, nr, 3)); A = np.zeros((nt, nr, 3)); seed = sum(map(ord, s.p.name)) % 97; side = 1 if seed % 2 else -1      # which way it is combed
        lz = lambda t: float(np.interp(abs((t + 180) % 360 - 180), *zip(*c['line'])))
        for i in range(nt):
            t = 360 * i / nt; ct, st = math.cos(math.radians(t)), math.sin(math.radians(t)); pr = []
            for a in np.linspace(.0, 2.6, 110):
                d = Vector((math.sin(a) * st, -math.sin(a) * ct, math.cos(a))); h = T.ray_cast(O + d * .3, -d)[0]
                if h is None: continue
                r = math.hypot(h.x, h.y - O.y)
                if abs(h.x) > wide: r *= wide / abs(h.x)      # the ears are not part of the head's shape
                pr.append((r, h.z))
            pr = np.array(pr); end = lz(t) + .0035 * noise.noise(Vector((ct * 5, st * 5, seed)))
            if kind == 'bob':      # it falls straight from the widest place
                pr[:, 0] = np.maximum.accumulate(pr[:, 0]); pr = pr[np.concatenate([[True], np.diff(pr[:, 1]) < -1e-5])]; pr = np.vstack([pr, [pr[-1, 0], min(pr[-1, 1], end) - .01]])
            m = np.argmax(pr[:, 1] < end) if (pr[:, 1] < end).any() else len(pr) - 1; u = (pr[m - 1, 1] - end) / max(1e-6, pr[m - 1, 1] - pr[m, 1]); pr = np.vstack([pr[:m], pr[m - 1] + (pr[m] - pr[m - 1]) * min(1, max(0, u))]); L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pr, axis=0).T))]); w = np.linspace(0, L[-1], nr); R, Z = np.interp(w, L, pr[:, 0]), np.interp(w, L, pr[:, 1]); f = np.linspace(0, 1, nr)
            fr = float(ss(75, 20, abs((t + 180) % 360 - 180))); bend = np.radians(t + side * c.get('sweep', 0) * fr * ss(.15, 1., f)); kx, ky = np.cos(bend), np.sin(bend); up = ss(.02, .115, Z); g = c['side'] + (c['top'] - c['side']) * up + c['front'] * up * float(ss(75, 15, abs((t + 180) % 360 - 180))); n = np.array([noise.noise(Vector((a_ * 7, b_ * 7, x * 1.1 + seed))) + .55 * noise.noise(Vector((a_ * 17, b_ * 17, x * 1.8 + seed))) for x, a_, b_ in zip(f, kx, ky)]); g = g + c['lock'] * n * (.25 + .75 * f) * ss(0, .12, f)
            if kind == 'bob': g = g * (1 - .35 * ss(.85, 1, f) * (Z < 0)); R = R - .010 * ss(.72, 1., f) * (Z < -.02)
            else: g = g * (1 - ss(.80 - .42 * fr, 1, f)) + c.get('quiff', 0) * fr * (1 + .45 * side * st) * np.exp(-((f - .70) / .17) ** 2) * ss(1., .86, f) - .0016 * ss(.86, 1, f)      # thin where it starts, high just behind
            dr, dz = R, Z - O.z; e = np.hypot(dr, dz); R, Z = R + g * dr / e, Z + g * dz / e; P[i] = np.stack([R * st, O.y - R * ct, Z], 1); A[i] = np.stack([kx, ky, w * 8], 1)
        P[:, 0] = P[:, 0].mean(0); V_ = np.vstack([P[:, 0].mean(0)[None], P[:, 1:].reshape(-1, 3)]) * k + J; at = lambda i, j: 0 if j == 0 else 1 + (i % nt) * (nr - 1) + j - 1; fs = [[0, at(i, 1), at(i + 1, 1)] for i in range(nt)] + [[at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)] for i in range(nt) for j in range(1, nr - 1)]; W = np.zeros((len(V_), len(s.B)), np.float32); W[:, s.B.index('head')] = 1
        if 'hair' not in s.mats: h = s.p.colors.get('hair', BASE['hair']); s.mats['hair'] = h if isinstance(h, bpy.types.Material) else combed(s.p.name + ' hair', h)
        o = s.make('hair', V_, fs, W, [s.mats['hair']], sub=1, solid=.005 if kind == 'bob' else 0); o.data.attributes.new('comb', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.vstack([[[0, 0, 0]], A[:, 1:].reshape(-1, 3)]).astype(np.float32).ravel())
        if kind == 'bun':
            h = T.ray_cast(O + Vector((0, .3, .035)), Vector((0, -1, 0)))[0]; n = 28; v = [((.030 + .0016 * math.sin(5 * b + 3 * a)) * math.cos(a) * math.cos(b), h.y + .017 + .024 * math.sin(b), h.z + (.030 + .0016 * math.sin(5 * b + 3 * a)) * math.sin(a) * math.cos(b)) for b in np.linspace(-1.5, 1.5, 12) for a in np.arange(n) / n * 2 * math.pi]; f = [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(11) for i in range(n)]
            W = np.zeros((len(v), len(s.B)), np.float32); W[:, s.B.index('head')] = 1; b = s.make('bun', np.array(v) * k + J, f, W, [s.mats['hair']], sub=1); a = np.tile(np.arange(n) / n * 2 * math.pi, 12); b.data.attributes.new('comb', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.stack([np.repeat(np.linspace(-1, 1, 12), n) * .6, np.sin(a) * .25, a * .4], 1).astype(np.float32).ravel())
        return o

def dress(p, outfit, hat, hair, skin):
    s = Fit(p); 
    if skin: p.colors['skin'] = skin
    if outfit not in OUTFITS: raise ValueError('Unknown outfit %s. Choose from %s' % (outfit, ', '.join(OUTFITS)))
    c = p.colors; man = p.kind == 'man'; H = hat
    if outfit in ('suit', 'jacket', 'double', 'tuxedo'):
        s.skin(); s.suit({'suit': 'tie' if man else 'suit', 'jacket': 'suit' if man else 'tie', 'double': 'double', 'tuxedo': 'bow' if man else 'suit'}[outfit]); s.boots()
        if not man and outfit in ('suit', 'tuxedo'): s.skin_legs = s.make('legs', *s.load('body')[:3], [s.m('skin')], sub=1, pick=(s.group(s.load('body')[2], 'thigh', 'shin', 'foot') > .5))
    elif outfit == 'tee': s.loose = dict(slope=.10, cuff=.0); s.skin(.62, 1.40 * s.k); s.top(sleeve=.62, hem=.89, neck=1.452, grow=.009, drop=.028); s.slacks(); s.boots()
    elif outfit in ('jumper', 'shirt'): s.loose = dict(belt=None if outfit == 'jumper' else .985, slope=.24 if outfit == 'jumper' else .15, cuff=.036); s.skin(1.95, 1.42 * s.k); s.top(sleeve=1.96 if outfit == 'jumper' else 1.92, hem=.88 if outfit == 'jumper' else .95, grow=.014 if outfit == 'jumper' else .009, kind='wool' if outfit == 'jumper' else 'cotton'); s.slacks(waist=1.03, grow=.008); s.boots(); outfit == 'shirt' and (s.ring('belt', .985, .035, s.m('belt'), .016), s.studs([1.02 + .075 * i for i in range(6)], [0], s.m('button'), .005, .012))
    elif outfit == 'overalls': c.setdefault('top', '#3b4a57'); c.setdefault('trousers', c['top']); s.loose = dict(belt=.985); s.skin(1.95, 1.42 * s.k); s.top(sleeve=1.95, hem=.93, grow=.013, crease=.014); s.slacks(waist=1.02, grow=.012, crease=.014); s.ring('waist', .985, .045, s.m('top'), .019); s.boots(); s.studs([1.06 + .07 * i for i in range(5)], [.0], s.m('button'), .006, .016)
    elif outfit in ('uniform', 'soldier'):
        c.setdefault('top', '#3f4634' if outfit == 'soldier' else '#2b3440'); c.setdefault('trousers', c['top']); s.loose = dict(belt=.985, slope=.15); s.skin(1.95); s.top(sleeve=1.94, hem=.83, neck=1.498, drop=.004, grow=.015, solid=.005, kind='wool'); s.slacks(grow=.008); s.ring('belt', .985, .048, s.m('belt'), .022); s.studs([1.05 + .082 * i for i in range(5)], [0] if outfit == 'soldier' else [-.055, .055], s.m('trim', 'brass'), .009, .021); s.studs([.985], [0], s.m('trim', 'brass'), .020, .030, 'buckle'); s.boots(); s.boards(); H = hat if hat is not None else ('helmet' if outfit == 'soldier' else 'peaked')
    elif outfit in ('coat', 'labcoat'):
        if outfit == 'labcoat': c.setdefault('coat', '#d8d7cf')
        s.loose = dict(belt=.985 if outfit == 'coat' else None, cuff=.046); s.skin(1.97); s.suit('tie' if man else 'suit', ('jacket',)); s.boots(); s.tails(s.top('coat', hem=.86, sleeve=1.97, neck=1.462, drop=.05, grow=.026, solid=.006, name='coat', kind='wool' if outfit == 'coat' else 'cotton', crease=.012), .40 if outfit == 'coat' else .46, .045, .09); outfit == 'coat' and s.ring('coat belt', .985, .045, s.m('coat'), .034); s.studs([1.08 + .10 * i for i in range(4)], [-.05, .05], s.m('button'), .011, .037, 'coat buttons'); s.collar('coat')
    elif outfit == 'dress': c.setdefault('top', '#6b2430'); s.loose = dict(belt=.995, cinch=.13, cuff=.0); s.skin(.84, 1.40 * s.k, .9); s.tails(s.top(sleeve=.9, hem=.84, neck=1.44, drop=.045, grow=.007), .42, .07); s.ring('belt', .995, .035, s.m('belt'), .013); s.boots()
    elif outfit == 'robe': c.setdefault('top', '#8a7a5c'); s.loose = dict(belt=.985, cuff=.060); s.skin(1.7, 1.42 * s.k); s.tails(s.top(sleeve=1.75, hem=.84, neck=1.45, grow=.026, crease=.02, calm=4), .10, .06); s.ring('belt', .985, .04, s.m('belt', 'cloth'), .034); s.boots()
    elif outfit == 'space': s.space()
    else: s.skin(-1, 0., -1)
    if H: s.hat(H)
    elif hair: s.hair(hair)
def _boards(s):
    J = s.p.J; k = s.k; m = s.m('trim', 'brass')
    for q, sg in (('L', 1), ('R', -1)):
        a = J['clav.' + q].lerp(J['arm.' + q], .50); z = float(s.D[s.p.kind + '_top_v'][np.argmin(np.linalg.norm(s.D[s.p.kind + '_top_v'][:, :2] - np.array([sg * .125 * k, .012]), axis=1) - s.D[s.p.kind + '_top_v'][:, 2] * .4), 2]) + .022
        v = [(sg * (.125 * k + dx), .012 + dy, z + dz - .16 * dx) for dz in (0, .006) for dx, dy in ((-.05, -.026), (.05, -.026), (.05, .026), (-.05, .026))]; s.solid_on('shoulder board ' + q, v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], 'clav.' + q, s.m('hat', 'wool'), 0, .003)
def _collar(s, role):
    k = s.k; v = []; n = 22; J = s.p.J['neck']
    for r, z in ((.074, .012), (.080, .062), (.094, .070), (.100, .020), (.104, .002)):
        for i in range(n + 1): t = .42 + (2 * math.pi - .84) * i / n; v.append((r * k * math.sin(t) * 1.02, J.y + .004 - r * k * math.cos(t) * 1.05, J.z + z - .035 + .030 * (1 - math.cos(t)) * -.5 + .012))
    f = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(4) for i in range(n)]; s.solid_on('collar', v, f, 'chest', s.m(role), 2)
def _space(s):
    k = s.k; p = s.p; c = p.colors; w = s.m('top', 'cotton', wear=.1, dirt=.25) if 'top' in c else s.mats.setdefault('top', mat(p.name + ' suit', 'cotton', '#d9d8d2', wear=.1, dirt=.22)); g = mat(p.name + ' rubber', 'rubber', '#9b9f9f', dirt=.5)
    v, F, W, _ = s.load('tight'); arm = s.group(W, 'arm', 'fore', 'twist', 'hand', 'fingers'); s.make('suit', v, F, W, [w], sub=2, grow=.052, calm=7, crease=.034, cut=[(lambda q: q.z < .3 * k, (0, 0, .10 * k), (0, 0, -1))])
    b, BF, BW, _ = s.load('body'); a = s.along(b, ('arm', 'fore', 'hand')); ar = s.group(BW, 'fore', 'twist', 'hand', 'fingers'); s.make('gloves', b, BF, BW, [w], sub=1, grow=.009, calm=1, pick=(ar > .5) & (a > 1.80)); o = s.boots(); o.modifiers.new('fat', 'DISPLACE').strength = .036; o.data.materials.clear(); o.data.materials.append(g)
    J = p.J['head']; cz = J.z + .075 * k; r = .165 * k; n = 40; m = 20; hv = []; hf = []
    for j in range(m + 1):
        for i in range(n): t = 2 * math.pi * i / n; u = math.pi * j / m; hv.append((r * math.sin(u) * math.sin(t), J.y - .02 - r * 1.04 * math.sin(u) * math.cos(t), cz + r * 1.05 * math.cos(u)))
    hf = [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(m) for i in range(n)]; WW = lambda q: np.tile(np.eye(len(s.B), dtype=np.float32)[s.B.index('head')] * .35 + np.eye(len(s.B), dtype=np.float32)[s.B.index('chest')] * .65, (len(q), 1)); shell = mat(p.name + ' shell', 'plastic', '#dddcd6', rough=.35)
    s.make('helmet', np.array(hv), hf, WW(hv), [shell], sub=1)
    def window(name, grow, wide, tall, mm, solid):
        q = []; N = 24
        for j in range(N + 1):
            for i in range(N + 1): u, w_ = i / N * 2 - 1, j / N * 2 - 1; e = 6.; f = (abs(u) ** e + abs(w_) ** e) ** (1 / e) / max(abs(u), abs(w_), 1e-6) if (u or w_) else 1; t = u / f * wide; l = w_ / f * tall + .03; q.append((r * grow * math.cos(l) * math.sin(t), J.y - .02 - r * grow * 1.04 * math.cos(l) * math.cos(t), cz + r * grow * 1.05 * math.sin(l)))
        s.make(name, np.array(q), [[j * (N + 1) + i, j * (N + 1) + i + 1, (j + 1) * (N + 1) + i + 1, (j + 1) * (N + 1) + i] for j in range(N) for i in range(N)], WW(q), [mm], sub=1, solid=solid)
    window('visor rim', 1.012, 1.10, .66, shell, .010); window('visor', 1.045, 1.00, .57, mat(p.name + ' visor', 'gold', '#b9822e', rough=.05, wear=0, dirt=.05), .004)
    def bx(name, x0, x1, y0, y1, z0, z1, mm, bv=.02): s.solid_on(name, [(x * k, y * k, z * k) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], 'chest', mm, 0, bv)
    bx('backpack', -.24, .24, .13, .34, .98, 1.56, w, .035); bx('backpack top', -.20, .20, .15, .32, 1.57, 1.68, w, .03); bx('chest pack', -.13, .13, -.235, -.16, 1.17, 1.32, s.mats.setdefault('pack', mat(p.name + ' pack', 'plastic', '#8d9092')), .012)
    s.rings('neck ring', [(.135 * k, .135 * k, -.150 * k, -.01), (.142 * k, .142 * k, -.135 * k, -.01), (.135 * k, .135 * k, -.115 * k, -.01)], mat(p.name + ' ring', 'steel', '#9aa0a3'), cap=False, bone='chest', solid=.01)
Fit.boards = _boards; Fit.collar = _collar; Fit.space = _space
