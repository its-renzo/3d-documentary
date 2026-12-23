"""Real models and real movement. Everything here comes from the film's `models` folder:
.glb and .gltf things, .glb and .fbx people with a skeleton, .fbx or .bvh movements, and what `film.py get` fetched from Poly Haven.

    model('fire_hydrant', at=(2, 1))                 a thing in its real size, standing on its underside
    model('sedan', at=(4, 0), turn=90, long=4.6)     one that has no size of its own: say how long or how high it is
    K = parts('facade kit')                          every piece of a building kit by name, to build from with clone()
    surface('bricks', 'red_brick_03', size=1.8)      a photographed surface, that many metres across

    p = actor('prisoner', height=1.8, at=(0, 0), face=180)      a person with a skeleton
    p.play('wipe', 1)                                a movement, from frame 1
    p.touch('R', lambda f: (0, 0, 1.6), 1, 200)      a palm stays on a place, whatever the rest of the body does
    p.look((0, 9, 3), 40, 90)                        the head turns to something
"""
import bpy, bmesh, os, math, json, hashlib
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import people
from surfaces import Nodes, rgb
FPS = 24
STAGED = []            # every actor in the film
CARRIED = {}           # whose hands every carried thing goes through
_LIB = {}; _CLIP = {}
rad = math.radians
def V(*a): return Vector(a[0] if len(a) == 1 else a)
def _film():
    import kit; return kit.FILM
def folder(): return os.path.join(_film()['root'], 'models')
def _file(name, ends):
    d = folder(); tries = [name] + [name + e for e in ends] + [os.path.join(name, os.path.basename(name) + e) for e in ends]
    for t in tries:
        p = os.path.join(d, t)
        if os.path.isfile(p): return p
    if os.path.isdir(os.path.join(d, name)):
        for q in sorted(os.listdir(os.path.join(d, name))):
            if q.lower().endswith(tuple(ends)): return os.path.join(d, name, q)
    raise ValueError(_missing(os.path.basename(name), 'sky' if '.hdr' in ends else 'movement' if '.bvh' in ends else 'model'))
def _missing(name, kind):
    """What to say about something that wasn't fetched yet: the line that fetches it, and names that look alike."""
    import difflib, rocketbox; d = folder(); have = sorted({q.split('.')[0] for p in (d, os.path.join(d, 'surfaces'), os.path.join(d, 'skies')) if os.path.isdir(p) for q in os.listdir(p) if not q.startswith('.')} - {'surfaces', 'skies'}); near = difflib.get_close_matches(name, have, 3, .75); B = rocketbox.BOOK; like = lambda k: difflib.get_close_matches(name, list(B[k]), 3, .8)
    if kind == 'model' and (name in B['people'] or like('people')): kind = 'person'
    book = {'person': 'people', 'movement': 'movements'}.get(kind); known = not book or name in B[book]; near = near if known else sorted({*near, *like(book)})
    try: listed = 'get "' in open(os.path.join(_film()['root'], 'scene.py'), encoding='utf-8').read(3000)
    except OSError: listed = False
    do = 'Fetch it: get "<film folder>" %s %s' % (kind, name) if known else 'Look for one: get "<film folder>" %s find "%s"' % (kind, ' '.join(q for q in name.split('_') if not q.isdigit() and len(q) > 1))
    return 'There is no %s "%s" in the models folder. %s%s%s' % (kind, name, 'Did you mean %s? ' % ' or '.join(near[:4]) if near else '', do, '. The first lines of scene.py list everything this film needs' if listed else '')

# ------------------------------------------------------------------ bringing files in
class _aside:
    """A scene of its own to unpack a file in, so nothing lands in the film."""
    def __enter__(s):
        s.w = bpy.context.window; s.old = s.w.scene if s.w else None; s.s = bpy.data.scenes.new('unpack'); s.had = set(bpy.data.objects)
        if s.w: s.w.scene = s.s
        return s
    def new(s): return [o for o in bpy.data.objects if o not in s.had]
    def __exit__(s, *a):
        if s.w and s.old: s.w.scene = s.old
        for o in s.new():
            for c in list(o.users_collection): c.objects.unlink(o)
        bpy.data.scenes.remove(s.s)
def _unpack(name):
    if name in _LIB: return _LIB[name]
    p = _file(name, ('.glb', '.gltf', '.fbx'))
    with _aside() as A:
        import logging; logging.disable(logging.INFO)
        if p.lower().endswith('.fbx'): bpy.ops.import_scene.fbx(filepath=p)      # a character from mixamo.com
        else: bpy.ops.import_scene.gltf(filepath=p, disable_bone_shape=True)
        logging.disable(logging.NOTSET); new = A.new(); A.s.view_layers[0].update(); arm = next((o for o in new if o.type == 'ARMATURE'), None); out = dict(name=name, arm=arm, pieces={}, skins=[])
        for o in new:
            if o.type != 'MESH': continue
            if arm and any(m.type == 'ARMATURE' for m in o.modifiers): out['skins'].append(o); continue
            if arm: continue
            me = o.data.copy() if o.data.users > 1 else o.data; out['pieces'][o.name] = (me, o.matrix_world.copy())
    if not out['pieces'] and not out['skins']: raise ValueError('"%s" has no shape in it' % p)
    _strands(out['skins'])
    _LIB[name] = out; return out
def _strands(skins):
    """Hair on a person is painted on the head, with small see-through tiles on top. Tiles that stand up give a soft outline, but from above they would be dark lines, so those fade when seen from the edge. And no tile keeps much light off the head."""
    from mathutils.bvhtree import BVHTree; clear = lambda m: m and m.node_tree and next((x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED' and x.inputs['Alpha'].links), None); done = set()
    for o in skins:
        me = o.data; hair = {i for i, m in enumerate(me.materials) if clear(m)}; F = [f for f in me.polygons if f.material_index in hair]; rest = [tuple(f.vertices) for f in me.polygons if f.material_index not in hair]
        if not F or not rest or 'stands' in me.attributes: continue
        head = BVHTree.FromPolygons([v.co for v in me.vertices], rest); v = np.zeros(len(me.polygons), np.float32)
        for f in F: q = head.find_nearest(f.center); v[f.index] = 1 - abs(q[1].dot(f.normal)) if q[1] else 0
        me.attributes.new('stands', 'FLOAT', 'FACE').data.foreach_set('value', v)
        for i in hair:
            m = me.materials[i]
            if m.name in done: continue
            done.add(m.name); b = clear(m); t = m.node_tree; n = Nodes(t); a = b.inputs['Alpha'].links[0].from_socket; g = n.node('NewGeometry'); edge = n.math('ABSOLUTE', n.node('VectorMath', operation='DOT_PRODUCT', I0=g.outputs['True Normal'], I1=g.outputs['Incoming']).outputs['Value']); up = n.ramp(n.node('Attribute', attribute_name='stands').outputs['Fac'], .15, .5)
            a = n.math('MULTIPLY', a, n.math('SUBTRACT', 1., n.math('MULTIPLY', up, n.ramp(edge, .85, .4)))); t.links.new(n.math('MULTIPLY', a, n.math('SUBTRACT', 1., n.math('MULTIPLY', n.node('LightPath').outputs['Is Shadow Ray'], .95))), b.inputs['Alpha'])
def _spread(me):
    n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', a); return a.reshape(-1, 3)
def _metres(me):
    from kit import box_uv
    if 'metres' not in me.uv_layers and len(me.uv_layers) < 8: box_uv(me); me.uv_layers.active_index = 0
def _whole(name, without=()):
    """All the pieces of a file, moved so that the middle of the underside is the origin."""
    L = _unpack(name)
    if without:
        key = ('whole', *without)
        if key not in L:
            keep = [(n, me) for n, me in _whole(name)[0] if not any(w in n for w in without)]
            if not keep: raise ValueError('Nothing of "%s" is left without %s' % (name, ', '.join(without)))
            A = np.concatenate([_spread(me) for _, me in keep]); lo, hi = A.min(0), A.max(0); out = []
            for n, me in keep: me = me.copy(); me.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))); out.append((n, me))
            L[key] = (out, hi - lo)
        return L[key]
    if 'whole' in L: return L['whole']
    if L['skins']: raise ValueError('"%s" is a person with a skeleton. Use actor(), not model()' % name)
    out = []; lo = np.full(3, 1e9); hi = -lo
    for n, (me, M) in L['pieces'].items(): me.transform(M); L['pieces'][n] = (me, Matrix()); c = _spread(me); lo = np.minimum(lo, c.min(0)); hi = np.maximum(hi, c.max(0)); out.append((n, me))
    off = Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])); [me.transform(off) for _, me in out]; L['whole'] = (out, hi - lo); return L['whole']
def model(name, at=(0, 0, 0), turn=180., high=None, long=None, size=1., front=180., tilt=(0, 0), called=None, m=None, without=()):
    """A thing from the models folder. turn is the compass direction its front points, front the one it points in the file, as seen there from above.
    high or long gives a size to a thing that has none: metres from bottom to top, or along its longest side. m puts another material on all of it.
    without leaves out pieces with these words in their name: many files hold a clean and an old version side by side."""
    F = _film(); P, d = _whole(name, (without,) if isinstance(without, str) else tuple(without)); k = size * (high / d[2] if high else long / max(d[0], d[1]) if long else 1.)
    e = bpy.data.objects.new(called or os.path.basename(name), None); e.empty_display_size = .1; F['col'].objects.link(e); e.location = (at[0], at[1], at[2] if len(at) > 2 else 0.); e.rotation_euler = (rad(tilt[0]), rad(tilt[1]), -rad(turn - front)); e.scale = (k,) * 3
    for n, me in P:
        o = bpy.data.objects.new(n, me); F['col'].objects.link(o); o.parent = e
        if m is not None:
            for s in o.material_slots: s.link = 'OBJECT'; s.material = m
    return e
def parts(name, metres=True):
    """The pieces of a kit by name, each with its own origin where its maker put it, turned and sized as in the file. They are not in the film until you clone() them."""
    L = _unpack(name)
    if 'parts' not in L:
        L['parts'] = {}
        for n, (me, M) in L['pieces'].items():
            R = M.copy(); R.translation = (0, 0, 0); me.transform(R)
            if metres: _metres(me)
            o = bpy.data.objects.new(n, me); L['parts'][n] = o
    return L['parts']
def piece(name, part, at=(0, 0, 0), turn=0., size=1., m=None):
    """One piece of a kit, placed by its own origin. turn turns it clockwise. m is a material for all of it, or {old material name: new material}."""
    F = _film(); K = parts(name)
    if part not in K: raise ValueError('"%s" has no piece called %s. There are: %s' % (name, part, ', '.join(sorted(K))[:1500]))
    o = bpy.data.objects.new(part, K[part].data); F['col'].objects.link(o); o.location = (at[0], at[1], at[2] if len(at) > 2 else 0.); o.rotation_euler = (0, 0, -rad(turn)); o.scale = (size,) * 3
    if m is not None:
        for s in o.material_slots:
            q = next((v for k, v in m.items() if s.material and k in s.material.name), None) if isinstance(m, dict) else m
            if q is not None: s.link = 'OBJECT'; s.material = q
    return o
def surface(name, look, size=2., color=None, rough=1., bump=1., turn=0., vary=.25, shine=None, deep=.0, uv='metres', low=None):
    """A photographed surface from the models folder, `size` metres across. color tints it. vary hides the repeat with slow stains, 0 to 1.
    low=(1.3, '#5f7565') paints the wall in another colour up to that height above the ground."""
    d = next((p for p in (os.path.join(folder(), look), os.path.join(folder(), 'surfaces', look)) if os.path.isdir(p)), None)
    if not d: raise ValueError(_missing(look, 'surface'))
    F = {os.path.splitext(q)[0].lower(): os.path.join(d, q) for q in os.listdir(d) if q.lower().endswith(('.jpg', '.png', '.exr'))}
    def find(*k): return next((p for a in k for q, p in F.items() if a in q), None)
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); co = n('Mapping', Vector=n('UVMap', uv_map=uv), Scale=(1 / size,) * 3, Rotation=(0, 0, rad(turn)))
    def im(p, data=False):
        i = bpy.data.images.load(p, check_existing=True); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return n.node('TexImage', image=i, Vector=co)
    c = im(find('diff', 'col', 'albedo')).outputs[0]
    dye = lambda q: tuple(min(3., x * 2.2) for x in rgb(q)[:3]) + (1,)
    if low: z = n.node('SeparateXYZ', Vector=n('NewGeometry', 0)).outputs[2]; edge = n.math('ADD', z, n.math('MULTIPLY', n.math('SUBTRACT', n.noise(n('NewGeometry', 0), 9., 3), .5), .012)); c = n.mix(1., c, n.mix(n.ramp(edge, low[0] - .004, low[0] + .004), dye(low[1]), dye(color or '#bababa')), 'MULTIPLY')
    elif color: c = n.mix(1., c, dye(color), 'MULTIPLY')
    big = n.noise(n('TexCoord', 3), .35, 5, .6)
    if vary: c = n.mix(n.math('MULTIPLY', n.ramp(big, .35, .7), vary), c, n.mix(1., c, (.45, .42, .40, 1), 'MULTIPLY'))
    q = find('rough'); r = n.math('MULTIPLY', im(q, True).outputs[0], rough, clamp=True) if q else .8 * rough
    q = find('nor_gl', 'normal', 'nor'); nm = n('NormalMap', Color=im(q, True).outputs[0], Strength=bump, uv_map=uv) if q else None; q = find('disp', 'height')
    if q and deep: nm = n('Bump', Strength=1., Distance=deep, Height=im(q, True).outputs[0], **(dict(Normal=nm) if nm else {}))
    b = n.node('BsdfPrincipled', Base_Color=c, Roughness=r, **(dict(Normal=nm) if nm else {}))
    if shine is not None: b.inputs['Specular IOR Level'].default_value = shine
    n.node('OutputMaterial', Surface=b.outputs[0]); return m
def skyphoto(look, power=1., turn=0., seen=None):
    """A photographed sky from the models folder, lighting everything. seen is how bright it is in the picture itself."""
    p = _file(os.path.join('skies', look), ('.hdr', '.exr')) if os.path.isdir(os.path.join(folder(), 'skies')) else _file(look, ('.hdr', '.exr')); w = _film()['stage'].world; t = w.node_tree; t.nodes.clear(); n = Nodes(t)
    e = n('TexEnvironment', image=bpy.data.images.load(p, check_existing=True), Vector=n('Mapping', Vector=n('TexCoord', 0), Rotation=(0, 0, rad(turn)))); out = n('Background', Color=e, Strength=power)
    if seen is not None: out = n('MixShader', I0=n('LightPath', 0), I1=out, I2=n('Background', Color=e, Strength=seen))
    n.node('OutputWorld', Surface=out); return w

# ------------------------------------------------------------------ things made of many points
class Bits:
    """Boxes and bars that end up as one object per material, so a street stays light."""
    def __init__(s): s.d = {}
    def add(s, m, v, f): q = s.d.setdefault(m, ([], [])); n = len(q[0]); q[0].extend(v); q[1].extend([tuple(n + i for i in t) for t in f]); return s
    def box(s, size, at, m, turn=0.):
        w, d, h = size[0] / 2, size[1] / 2, size[2]; a = -rad(turn); c, k = math.cos(a), math.sin(a); return s.add(m, [(at[0] + x * c - y * k, at[1] + x * k + y * c, at[2] + z) for z in (0, h) for x, y in ((w, -d), (-w, -d), (-w, d), (w, d))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    def bar(s, a, b, r, m, sides=6):
        a, b = V(a), V(b); d = (b - a).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); c = [u * math.cos(2 * math.pi * i / sides) * r + w * math.sin(2 * math.pi * i / sides) * r for i in range(sides)]
        return s.add(m, [a + q for q in c] + [b + q for q in c], [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)] + [tuple(range(sides))[::-1], tuple(range(sides, 2 * sides))])
    def done(s, name, bevel=0.):
        from kit import put
        return [put(name, v, f, m, bevel=bevel) for m, (v, f) in s.d.items()]
def played(name, me, P, first):
    """A mesh with a place for every point on every frame. P is (frames, points, 3). Kept in a small file next to the film."""
    import struct; F = _film(); P = np.asarray(P, '<f4'); d = os.path.join(F['root'], 'work'); os.makedirs(d, exist_ok=True); f = os.path.join(d, '%s %s.pc2' % (name, hashlib.sha1(P.tobytes()).hexdigest()[:12]))
    if not os.path.isfile(f):
        with open(f, 'wb') as o: o.write(struct.pack('<12siiffi', b'POINTCACHE2\0', 1, P.shape[1], float(first), 1., P.shape[0])); o.write(P.tobytes())
    o = bpy.data.objects.new(name, me); F['col'].objects.link(o); k = o.modifiers.new('played', 'MESH_CACHE'); k.cache_format = 'PC2'; k.filepath = f; k.frame_start = first; k.interpolation = 'LINEAR'; k.deform_mode = 'OVERWRITE'; return o
def _fewer(name, share):
    """A copy of a one-piece model with fewer triangles, standing on its underside."""
    L = _unpack(name); k = 'fewer %.4f' % share
    if k not in L:
        P, d = _whole(name); s = _film()['stage']; o = bpy.data.objects.new('tmp', P[0][1].copy()); s.collection.objects.link(o)
        if share < 1: m = o.modifiers.new('fewer', 'DECIMATE'); m.ratio = share
        from kit import dg; L[k] = bpy.data.meshes.new_from_object(o.evaluated_get(dg()), preserve_all_data_layers=True, depsgraph=dg()); bpy.data.objects.remove(o)
    return L[k]
def strand(name, path, size=1., order=((0, 1, 1),), cycle=None, start=1, stop=None, share=.1, up=(0, 1, .05), called=None, m=None, twist=0.):
    """Something long from the models folder, a rope, a chain or knotted sheets, bent along a line and repeated until it is long enough.

    path is a list of points, or a function of the frame that gives one: then start and stop say for which frames. The model stands upright in its file, its foot at the first point.
    order says which part of the model comes when: (from, to, stretch), in shares of its height. (1, .8, 1) runs backwards, so a part and its mirror image meet without a seam. cycle is repeated after that."""
    import bmesh; me = _fewer(name, share); H = float(_spread(me)[:, 2].max()); path_ = path if callable(path) else None; F = list(range(int(start), int(stop) + 1)) if path_ else [start]; raw = [np.array([tuple(q) for q in (path_(f) if path_ else path)], float) for f in F]
    def even(P, n=None):
        Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); u = np.linspace(0, 1, 16, endpoint=False)[:, None]; out = [.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3) for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:])]; q = np.vstack(out + [P[-1:]]); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); n = n or max(8, int(s[-1] / .02) + 1); x = np.linspace(0, s[-1], n); return np.stack([np.interp(x, s, q[:, i]) for i in range(3)], 1), s[-1]
    C0, L0 = even(raw[0]); N = len(C0); C = np.stack([C0] + [even(r, N)[0] for r in raw[1:]]); T = np.gradient(C, axis=1); T /= np.maximum(1e-9, np.linalg.norm(T, axis=2))[..., None]; X = np.zeros_like(C); u = np.broadcast_to(np.array(up, float), C[:, 0].shape)
    for i in range(N): u = u - T[:, i] * (u * T[:, i]).sum(1)[:, None]; u = u / np.maximum(1e-9, np.linalg.norm(u, axis=1))[:, None]; X[:, i] = u
    Y = np.cross(T, X); pieces = []; s0 = 0.; seq = list(order)
    while s0 < L0:
        if not seq: seq = list(cycle or order)
        a, b, k = seq.pop(0); pieces.append((a * H, b * H, k * size, s0)); s0 += abs(b - a) * H * k * size
    V_, S_, tris, uvs, n0 = [], [], [], [], 0; memo = {}
    for a, b, k, s in pieces:
        lo, hi = min(a, b), max(a, b)
        if (lo, hi) not in memo:
            bm = bmesh.new(); bm.from_mesh(me)
            for z, nz in ((lo, -1), (hi, 1)):
                if 0 < z < H: bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, nz), clear_outer=True)
            bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.index_update(); uv = bm.loops.layers.uv.active; memo[(lo, hi)] = (np.array([tuple(q.co) for q in bm.verts]), np.array([[q.index for q in f.verts] for f in bm.faces]), np.array([[tuple(l[uv].uv) for l in f.loops] for f in bm.faces]) if uv else None); bm.free()
        co, t, w = memo[(lo, hi)]; back = b < a; S = s + ((hi - co[:, 2]) if back else (co[:, 2] - lo)) * k; keep = (S[t] <= L0).all(1); V_.append(co[:, :2] * size); S_.append(S); tris.append((t[:, ::-1] if back else t)[keep] + n0); uvs.append((w[:, ::-1] if back else w)[keep] if w is not None else None); n0 += len(co)
    xy = np.vstack(V_); S = np.minimum(np.concatenate(S_), L0); t = np.vstack(tris); x = S / L0 * (N - 1); i = np.minimum(x.astype(int), N - 2); w = (x - i)[None, :, None]; at = lambda A: A[:, i] * (1 - w) + A[:, i + 1] * w
    if twist: a = S * rad(twist); xy = np.stack([xy[:, 0] * np.cos(a) - xy[:, 1] * np.sin(a), xy[:, 0] * np.sin(a) + xy[:, 1] * np.cos(a)], 1)
    P = at(C) + at(X) * xy[None, :, :1] + at(Y) * xy[None, :, 1:]; mesh = bpy.data.meshes.new(called or name); mesh.from_pydata(P[0].tolist(), [], t.tolist())
    if uvs[0] is not None: mesh.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set('uv', np.vstack(uvs).astype(np.float32).ravel())
    [mesh.materials.append(q) for q in ([m] if m else me.materials)]; mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons)); mesh.update()
    if path_: return played(called or name, mesh, P, F[0])
    o = bpy.data.objects.new(called or name, mesh); _film()['col'].objects.link(o); return o

# ------------------------------------------------------------------ turning many things at once: quaternions as (..., 4) arrays, w first
def qm(a, b):
    aw, ax, ay, az = np.moveaxis(np.asarray(a), -1, 0); bw, bx, by, bz = np.moveaxis(np.asarray(b), -1, 0)
    return np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)
def qi(a): return np.asarray(a) * [1, -1, -1, -1]
def qr(q, v):
    q = np.asarray(q); v = np.asarray(v, float); u = q[..., 1:]; w = q[..., :1]; t = 2 * np.cross(u, np.broadcast_to(v, np.broadcast_shapes(u.shape, v.shape))); return v + w * t + np.cross(u, t)
def qn(q): return q / np.maximum(1e-12, np.linalg.norm(q, axis=-1, keepdims=True))
def qa(axis, a):
    a = np.asarray(a, float)[..., None] / 2; ax = np.asarray(axis, float); ax = ax / np.maximum(1e-12, np.linalg.norm(ax, axis=-1, keepdims=True)); s = np.sin(a) * ax; return np.concatenate([np.broadcast_to(np.cos(a), s.shape[:-1] + (1,)), s], -1)
def qs(a, b, t):
    """From a to b, t of the way."""
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = np.asarray(t, float); t = t[..., None] if t.ndim else t; d = (a * b).sum(-1, keepdims=True); b = np.where(d < 0, -b, b); d = np.clip(np.abs(d), 0, 1); th = np.arccos(d); s = np.sin(th); near = s < 1e-4; s = np.where(near, 1., s)
    return qn(np.where(near, a + (b - a) * t, (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / s))
def qb(a, b):
    """The shortest turn that brings direction a to direction b."""
    a = np.asarray(a, float); b = np.asarray(b, float); a, b = np.broadcast_arrays(a, b); a = a / np.maximum(1e-12, np.linalg.norm(a, axis=-1, keepdims=True)); b = b / np.maximum(1e-12, np.linalg.norm(b, axis=-1, keepdims=True)); c = np.cross(a, b); w = 1 + (a * b).sum(-1, keepdims=True); q = np.concatenate([w, c], -1)
    side = np.cross(a, [1., 0, 0]); side = np.where(np.linalg.norm(side, axis=-1, keepdims=True) < 1e-3, np.cross(a, [0, 1., 0]), side); return qn(np.where(w < 1e-6, np.concatenate([np.zeros_like(w), side], -1), q))
def qf(M): return np.array(Matrix(M).to_quaternion() if not isinstance(M, Matrix) else M.to_3x3().normalized().to_quaternion())
def qframe(x, z):
    """Quaternion of the axes whose x points along x and whose z is as near to z as it can be. Arrays."""
    x = np.asarray(x, float); z = np.asarray(z, float); x, z = np.broadcast_arrays(x, z); x = x / np.linalg.norm(x, axis=-1, keepdims=True); y = np.cross(z, x); y = y / np.maximum(1e-9, np.linalg.norm(y, axis=-1, keepdims=True)); z = np.cross(x, y); a = qb(np.array([1., 0, 0]), x); y1 = qr(a, np.array([0, 1., 0])); s = (np.cross(y1, y) * x).sum(-1); c = (y1 * y).sum(-1); return qm(qa(x, np.arctan2(s, c)), a)
def ease(t): t = np.clip(t, 0, 1); return t * t * t * (t * (6 * t - 15) + 10)

# ------------------------------------------------------------------ movements
_SIDE = dict(L='Left', R='Right')
SAME = {'Pelvis': 'Hips', 'Spine1': 'Spine', 'Spine2': 'Spine1', 'Spine3': 'Spine2', 'Neck': 'Neck', 'Head': 'Head'} | {'%s_%s' % (q, a): _SIDE[q] + b for q in 'LR' for a, b in (('Hip', 'UpLeg'), ('Knee', 'Leg'), ('Ankle', 'Foot'), ('Foot', 'ToeBase'), ('Collar', 'Shoulder'), ('Shoulder', 'Arm'), ('Elbow', 'ForeArm'), ('Wrist', 'Hand'))}
BODY = list(SAME.values()); IDX = {b: i for i, b in enumerate(BODY)}
def _from_figure(rest, use, Q, J, J0, R0, fps):
    """Rocketbox movements start from their own first pose and not from a T pose. This puts that right, and repeats one round of a walk or a run until it lasts."""
    P = {n: np.array(v[4:]) for n, v in rest.items()}
    for n in use:
        i = IDX[n]; Q[:, i] = qm(Q[:, i], qm(R0[n], qi(np.array(rest[n][:4])))); d, c = _TPOSE.get(n, (None, None))
        if c in P: Q[:, i] = qm(Q[:, i], qi(qb(P[c] - P[n], np.array(d, float))))
    leg = lambda j: np.linalg.norm(j('LeftLeg') - j('LeftUpLeg')) + np.linalg.norm(j('LeftFoot') - j('LeftLeg')); k = leg(lambda n: J0[IDX[n]]) / leg(lambda n: P[n]); J0 = np.array([P[n] * k for n in BODY])
    step = J[-1, 0] - J[0, 0]; step[2] = 0; off = np.degrees(2 * np.arccos(np.clip(np.abs((Q[0] * Q[-1]).sum(-1)), 0, 1))).max()
    if np.linalg.norm(step) > .5 and off < 14 and len(Q) < 6 * fps: r = int(np.ceil(26 * fps / (len(Q) - 1))); Q = np.concatenate([Q[:-1]] * r + [Q[-1:]]); J = np.concatenate([J[:-1] + step * a for a in range(r)] + [J[-1:] + step * (r - 1)])
    return Q, J, J0
_TPOSE = dict(LeftArm=((1, 0, 0), 'LeftForeArm'), RightArm=((-1, 0, 0), 'RightForeArm'), LeftForeArm=((1, 0, 0), 'LeftHand'), RightForeArm=((-1, 0, 0), 'RightHand'), LeftHand=((1, 0, 0), 'LeftHandMiddle1'), RightHand=((-1, 0, 0), 'RightHandMiddle1'), LeftUpLeg=((0, 0, -1), 'LeftLeg'), RightUpLeg=((0, 0, -1), 'RightLeg'), LeftLeg=((0, 0, -1), 'LeftFoot'), RightLeg=((0, 0, -1), 'RightFoot'))
def clip(name):
    """A movement file as numbers: how far every bone has turned from the T pose, and where the hips are, frame by frame. Read once, then kept in the work folder."""
    if name in _CLIP: return _CLIP[name]
    p = _file(name, ('.fbx', '.bvh', '.glb')); keep = os.path.join(_film()['root'], 'work', 'move %s %s.npz' % (os.path.basename(name), hashlib.sha1(('6%d' % os.path.getsize(p) + os.path.basename(p)).encode()).hexdigest()[:8]))
    if not os.path.isfile(keep):
        with _aside() as A:
            e = p.lower()[-3:]
            if e == 'fbx': bpy.ops.import_scene.fbx(filepath=p)
            elif e == 'bvh': bpy.ops.import_anim.bvh(filepath=p, update_scene_fps=True)
            else: bpy.ops.import_scene.gltf(filepath=p, disable_bone_shape=True)
            new = A.new(); arm = next((o for o in new if o.type == 'ARMATURE'), None)
            if not arm or not arm.animation_data or not arm.animation_data.action: raise ValueError('"%s" has no movement in it' % p)
            [bpy.data.objects.remove(o) for o in new if o.type == 'MESH']; s = A.s; fps = s.render.fps / s.render.fps_base; a, b = (int(round(x)) for x in arm.animation_data.action.frame_range); s.view_layers[0].update(); W = arm.matrix_world.copy(); use = {}
            import rocketbox, re; own = bool(re.match(r'Bip\d+ ', arm.data.bones[0].name))
            for q in arm.data.bones:
                n = rocketbox.BONES.get(re.sub(r'^Bip\d+ ', '', q.name)) if own else SAME.get(q.name) or (q.name.split(':')[-1] if q.name.split(':')[-1] in BODY else None)
                if own and n not in BODY: continue
                if n: use[n] = q.name
            lack = [n for n in ('Hips', 'LeftUpLeg', 'RightUpLeg', 'LeftArm', 'RightArm') if n not in use]
            if lack: raise ValueError('The skeleton in "%s" has other names than this kit knows. Its bones: %s' % (p, ', '.join(q.name for q in arm.data.bones)[:600]))
            R0 = {n: qf(W @ arm.data.bones[k].matrix_local) for n, k in use.items()}; J0 = np.zeros((len(BODY), 3)); [J0.__setitem__(IDX[n], tuple(W @ arm.data.bones[k].head_local)) for n, k in use.items()]; T = b - a + 1; Q = np.zeros((T, len(BODY), 4)); Q[..., 0] = 1; J = np.zeros((T, len(BODY), 3))
            bits = [q for q in arm.data.bones[use['Head']].children_recursive if not q.name.endswith('Nub')] if own else []; H0 = arm.data.bones[use['Head']].matrix_local.inverted() if bits else None; still = [H0 @ q.matrix_local for q in bits]; still = [(qi(qf(m)), m.translation.copy()) for m in still]; FQ = np.zeros((T, len(bits), 4)); FP = np.zeros((T, len(bits), 3))
            for i in range(T):
                s.frame_set(a + i); W = arm.matrix_world
                for n, k in use.items(): M = W @ arm.pose.bones[k].matrix; Q[i, IDX[n]] = qm(qf(M), qi(R0[n])); J[i, IDX[n]] = tuple(M.translation)
                if bits: H = arm.pose.bones[use['Head']].matrix.inverted()
                for j, q in enumerate(bits): M = H @ arm.pose.bones[q.name].matrix; FQ[i, j] = qm(qf(M), still[j][0]); FP[i, j] = tuple(M.translation - still[j][1])
            if bits: FP = qr(R0['Head'], FP * W.to_scale()[0]); FQ = qm(qm(R0['Head'], FQ), qi(R0['Head'])); FQ *= np.where(FQ[..., :1] < 0, -1, 1)      # how far eyes, lids, brows and lips are from where they rest
            face = [re.sub(r'^Bip\d+ ', '', q.name) for q in bits]
        if own: Q, J, J0 = _from_figure(rocketbox.BOOK['rest'], use, Q, J, J0, R0, fps); T = len(Q)
        for i in range(1, T): f = (Q[i] * Q[i - 1]).sum(-1) < 0; Q[i][f] *= -1
        os.makedirs(os.path.dirname(keep), exist_ok=True); np.savez_compressed(keep, Q=Q.astype(np.float32), J=J.astype(np.float32), J0=J0.astype(np.float32), fps=fps, has=np.array([n in use for n in BODY]), FQ=FQ.astype(np.float32), FP=FP.astype(np.float32), face=np.array(face or [''], '<U20')[:len(face)])
    d = np.load(keep); c = dict(name=name, Q=d['Q'].astype(float), J=d['J'].astype(float), J0=d['J0'].astype(float), fps=float(d['fps']), has=d['has'], FQ=d['FQ'].astype(float), FP=d['FP'].astype(float), face=[str(x) for x in d['face']]); c['T'] = len(c['Q']); c['seconds'] = (c['T'] - 1) / c['fps']; _CLIP[name] = c; return c

# ------------------------------------------------------------------ people
FINGERS = ('Index', 'Middle', 'Ring', 'Pinky')
BLINK = ((0, -.0008, -.0117), (0, .0002, .0036))      # how far an upper and a lower lid go when they close
CURL = dict(open=0., relaxed=.18, hold=.62, grip=.85, fist=(1., 1., 1., .96, .88), point=(.75, .04, .88, .95, .95), pinch=(.33, .45, .54, .56, .58))      # one number for the whole hand, or thumb, first, middle, ring and little finger
def _turn_by_turn(a):
    """The body first, then the head, then hands and feet, so a hand stays on its spot whatever was written after it."""
    return -1 if a['kind'] == 'steady' else 1 if a['kind'] == 'look' else 0 if a['kind'] == 'bend' and any(k in a['bone'].lower() for k in ('hip', 'spine', 'neck', 'head', 'shoulder')) else 2
class Actor:
    """A person with a skeleton. face is the compass direction they look, at where they stand. p.play() starts a movement and it goes on until the next one."""
    def __init__(s, file, height=None, at=(0, 0), face=180., name=None, floor=0., pale=True, front=180., light=None, tint=None):
        F = _film(); L = _unpack(file)
        if not L['arm']: raise ValueError('"%s" has no skeleton. Ask for one with a skeleton, or use model()' % file)
        s.file = file; s.name = name or os.path.basename(file); s.stage = F['stage']; s.at = V(at[0], at[1], 0); s.face0 = face; s.floor = at[2] if len(at) > 2 else floor; s.front = front; s.runs = []; s.acts = []; s.fing = {'L': [(1, CURL['relaxed'])], 'R': [(1, CURL['relaxed'])]}; s.goes = []; s.tips = []; s.memo = {}; s.busy = False; s.fixed = None; s.feet = True; s.tail = {}; s.moods = []; s.shut = []; s.lively = not light; s.partly = None
        if 'rest' not in L: L['rest'] = _measure(L)
        s.B = B = L['rest']; s.k = (height or B['high']) / B['high']; s.col = bpy.data.collections.new(s.name); F['col'].children.link(s.col); a = L['arm']; s.arm = bpy.data.objects.new(s.name, a.data); s.col.objects.link(s.arm); s.arm.location = (0, 0, 0); s.arm.rotation_mode = 'QUATERNION'; s.arm.rotation_quaternion = B['W'].to_quaternion(); s.arm.scale = [x * s.k for x in B['W'].to_scale()]; s.pieces = []
        for q in L['skins']:
            me = _lighter(L, q, light) if light else q.data; o = bpy.data.objects.new(s.name + ' body', me); s.col.objects.link(o); o.parent = s.arm; m = o.modifiers.new('skeleton', 'ARMATURE'); m.object = s.arm; m.use_deform_preserve_volume = False; s.pieces.append(o)
        if pale: _pale(L, pale)
        if tint: [_dyed(o, tint) for o in s.pieces]
        STAGED.append(s)
    def bare_belt(s):
        """Take the radio, the handcuffs and the holster off a uniform's belt, for a story from before anyone had those."""
        L = _unpack(s.file); high = s.B['high']
        for q, o in zip(L['skins'], s.pieces):
            k = 'bare ' + o.data.name
            if k not in L:
                me = o.data.copy(); n = len(me.vertices); co = _spread(o.data) @ np.array(q.matrix_world.to_3x3()).T + np.array(q.matrix_world.translation); _, same = np.unique(np.round(co, 4), axis=0, return_inverse=True); same = same.reshape(-1); e = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', e); e = same[e.reshape(-1, 2)]; part = np.arange(same.max() + 1)
                while True:      # every loose part gets the lowest number in it
                    was = part.copy(); m = np.minimum(part[e[:, 0]], part[e[:, 1]]); np.minimum.at(part, e[:, 0], m); np.minimum.at(part, e[:, 1], m); part = part[part]
                    if (was == part).all(): break
                part = part[same]; gone = np.zeros(n, bool)
                for i in np.unique(part):
                    w = part == i; lo, hi = co[w].min(0), co[w].max(0)
                    if w.sum() < n * .1 and lo[2] > .38 * high and hi[2] < .69 * high and abs(lo[0]) < .3 and abs(hi[0]) < .3 and not (lo[0] < -.08 and hi[0] > .08) and not (abs(lo[0] + hi[0]) < .1 and hi[1] < 0): gone |= w
                bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(gone)[0]], context='VERTS'); bm.to_mesh(me); bm.free(); L[k] = me
            o.data = L[k]
        return s
    def no_badges(s):
        """Paint over what is sewn on the sleeves and written on the chest and the front of the cap: POLICE, SECURITY, a name, a flag."""
        import rocketbox; L = _unpack(s.file); J, i = s.B['J'], s.B['i']; cap = 'cap' in rocketbox.BOOK['people'].get(s.file, ('', '', ''))[2]
        for q, o in zip(L['skins'], s.pieces):
            k = 'plain ' + o.data.name
            if k not in L:
                me = L[k] = o.data.copy(); W = np.array(q.matrix_world); co = _spread(me) @ W[:3, :3].T + W[:3, 3]; m = len(me.polygons); start, count, sort = (np.empty(m, int) for _ in range(3)); me.polygons.foreach_get('loop_start', start); me.polygons.foreach_get('loop_total', count); me.polygons.foreach_get('material_index', sort)
                v = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', v); face = np.repeat(np.arange(m), count); mean = lambda x: np.stack([np.bincount(face, x[:, j], m) for j in range(x.shape[1])], 1) / count[:, None]
                n = np.empty(m * 3); me.polygons.foreach_get('normal', n); n = n.reshape(-1, 3) @ np.linalg.inv(W[:3, :3]); n /= np.maximum(1e-9, np.linalg.norm(n, axis=1))[:, None]; c = mean(co[v]); uv = np.empty(len(v) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); mid = mean(uv); zones = []
                for w in 'LR':
                    a, b = J[i[_SIDE[w] + 'Arm']], J[i[_SIDE[w] + 'ForeArm']]; u = (b - a) / np.linalg.norm(b - a); out = np.array([np.sign(a[0]), 0, .6]); out = out - u * (out @ u); out /= np.linalg.norm(out); r = c - a; far = r @ u; zones.append((1, (far > .01) & (far < .5 * np.linalg.norm(b - a)) & (np.linalg.norm(r - far[:, None] * u, axis=1) < .13) & (n @ out > .1)))
                top, x = J[i.get('Neck', i['Head'])][2], np.abs(c[:, 0]); zones.append((0, (x > .05) & (x < .17) & (c[:, 2] < top - .085) & (c[:, 2] > top - .30) & (n[:, 1] < -.3)))      # on the chest only what is lighter than the cloth: pockets stay
                if cap: zones.append((1, (c[:, 2] > s.B['wear']['eyes'][1][2] + .056) & (x < .08) & (n[:, 1] < -.35) & (c[:, 1] < J[i['Head']][1] - .03)))
                for j, mt in enumerate(me.materials):
                    im = next((x.image for x in mt.node_tree.nodes if x.type == 'TEX_IMAGE' and x.image and x.image.colorspace_settings.name == 'sRGB'), None)
                    if not im: continue
                    d = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(d); d = d.reshape(im.size[1], im.size[0], 4)[..., :3]; at = lambda x: d[(x[:, 1] % 1 * im.size[1]).astype(int) % im.size[1], (x[:, 0] % 1 * im.size[0]).astype(int) % im.size[0]]
                    for both, z in zones:
                        z = z & (sort == j)
                        if z.sum() < 20: continue
                        g = at(mid); usual = np.median(g[z], 0) if both else g[z][np.argsort(g[z].sum(1))[int(z.sum() * .75)]]; differs = lambda q: (np.abs(q - usual) if both else (q - usual) * .6).max(1) > .11; odd = differs(g); np.logical_or.at(odd, face, differs(at(uv))); odd &= z
                        if odd.sum() > .5 * z.sum(): continue      # a cap or a coat of two colours is left alone
                        for _ in range(2): hit = np.zeros(len(co), bool); hit[v[odd[face]]] = True; more = np.zeros(m, bool); np.logical_or.at(more, face, hit[v]); odd = more & z
                        uv[odd[face]] = mid[np.where(z)[0][np.abs(g[z] - usual).max(1).argmin()]]
                me.uv_layers.active.data.foreach_set('uv', uv.ravel())
            o.data = L[k]
        return s
    # ---- saying what happens
    def play(s, name, start=1, at=None, face=None, skip=0., speed=1., blend=10, mirror=False, loop=None, still=False, hold=None, travel=(1, 1, 1), veer=0.):
        """Start a movement at a frame. at and face put the person somewhere, otherwise they go on from where they are. skip leaves out the first seconds.
        loop goes back and forth once it is over, for people who just stand there. Without it they stop in the last pose. mirror swaps left and right. still is one pose of it, `skip` seconds in.
        travel scales how far it carries the person, across, forward and up: (1, 1, 0) keeps a climb at one height, so shift() can say where it goes.
        veer turns a walk or a run on the way, in degrees, right is positive: for going round a corner, or to straighten one that drifts."""
        c = clip(name); root = c['J'][:, [IDX['LeftUpLeg'], IDX['RightUpLeg']]].mean(1); stays = np.ptp(root[:, :2], 0).max() < .55
        s.runs.append(dict(c=c, f=int(start), at=None if at is None else V(at[0], at[1], at[2] if len(at) > 2 else s.floor), face=face, skip=skip, speed=0. if still else speed, blend=blend, mirror=mirror, loop=stays if loop is None else loop, stays=stays, hold=hold, travel=travel, veer=veer)); s.runs.sort(key=lambda r: r['f']); s.memo.clear(); return s
    def touch(s, hand, spot, start=1, stop=None, palm=None, fingers=None, over=8, out=None, off=.0, elbow=None):
        """Keep the palm of a hand on a spot: a point, a function of the frame, or a place on somebody: (p, 'chest', (to their left, forward, up)). palm is the direction the palm faces, fingers the way they point, elbow the way the elbow goes. off keeps it that far away.
        It arrives over frames after start. over=0 is there at once: for somebody who is already doing it when a shot begins."""
        s.acts.append(dict(kind='touch', q=hand, spot=spot, a=start, b=stop, palm=palm, fingers=fingers, over=over, out=over if out is None else out, off=off, elbow=elbow)); s.memo.clear(); return s
    def stand_on(s, foot, spot, start=1, stop=None, over=6, turn=None):
        """Keep the sole of a foot on a spot."""
        s.acts.append(dict(kind='foot', q=foot, spot=spot, a=start, b=stop, over=over, out=over, turn=turn)); s.memo.clear(); return s
    def look(s, target, start=1, stop=None, over=12, most=70, much=1.):
        """Turn the head, and a little of the neck and chest, towards something."""
        s.acts.append(dict(kind='look', spot=target, a=start, b=stop, over=over, out=over, most=most, much=much)); s.memo.clear(); return s
    def bend(s, bone, start=1, stop=None, over=10, forward=0., left=0., round=0.):
        """Bend the body by hand, in degrees, on top of the movement: bend('back', forward=25). back (the whole spine, softly), chest, waist, neck, head, hips (everything turns), or any bone."""
        L = {'back': ('Spine', 'Spine1', 'Spine2'), 'chest': ('Spine2',), 'waist': ('Spine',), 'neck': ('Neck',), 'head': ('Head',), 'hips': ('Hips',)}.get(bone, (bone,)); L = [x for x in L if x in s.B['i']] or L
        if L[0] == 'Spine' and s.B['i']['LeftUpLeg'] in s.B['under'][s.B['i']['Spine']]: L = L[1:] or ['Spine1']      # on many skeletons the legs hang on the lowest bone of the back
        if L[0] not in s.B['i']: raise ValueError("bend knows back chest waist neck head hips and these bones: %s. Not '%s'" % (' '.join(x for x in s.B['i'] if x in IDX), bone))
        for x in L: s.acts.append(dict(kind='bend', bone=x, a=start, b=stop, over=over, out=over, ang=(forward / len(L), left / len(L), round / len(L))))
        s.memo.clear(); return s
    def grip(s, hand, how, f=1):
        """How far the fingers are closed from a frame on: open, relaxed, hold, grip, fist, point, pinch, or 0 to 1. Five numbers set the thumb and each finger by itself."""
        if isinstance(how, str) and how not in CURL: raise ValueError("grip knows %s, not '%s'" % (' '.join(CURL), how))
        s.fing[hand] = sorted([k for k in s.fing[hand] if k[0] != f] + [(f, CURL[how] if isinstance(how, str) else how)], key=lambda k: k[0]); s.memo.clear(); return s
    def feel(s, name, start=1, stop=None, skip=0., over=10):
        """The face of another movement, whatever the body does: feel('f_gestic_listen_nervous_01', 40). Every free movement has one: they talk, listen, laugh, worry."""
        s.moods.append(dict(c=clip(name), f=int(start), stop=stop, skip=skip, over=over, speed=1., hold=None, loop=True, mirror=False)); s.moods.sort(key=lambda m: m['f']); return s
    def eyes_shut(s, start=1, stop=None, over=5):
        """Their eyes are closed from start to stop: asleep, praying, listening hard, waking up at stop."""
        s.shut.append((int(start), stop, over)); s.memo.clear(); return s
    def lie(s, at, head=0., on=.51, start=1, how=None):
        """On their back in a bed, on a stretcher, on the ground: at is where their hips are, head the way it points, on how high the mattress is. They breathe. Add eyes_shut() for sleep."""
        s.play(how or ('f' if 'female' in s.file else 'm') + '_idle_breathe_01', start, at=at, face=(head + 180) % 360, blend=1, travel=(0, 0, 0)); up = s.spot('hips', start).z; s.bend('neck', start, forward=14, over=0)
        x, y = math.sin(rad(head)), math.cos(rad(head))
        for q, e in (('L', 1), ('R', -1)): s.touch(q, (s, 'Hips', (.27 * e * s.k, -.06, -.05)), start, palm=(0, 0, -1), fingers=(-x, -y, 0), elbow=(e * y, -e * x, .5), over=0)      # hands on the mattress beside them
        return s.tip({start: (-90, 0, 0)}).shift({start: (0, 0, on + .135 * s.k - up)})
    def shift(s, keys):
        """Move the whole person on top of the movement: shift({1: (0, 0, 0), 40: (0, 0, -3)})."""
        s.goes = sorted((int(f), V(v)) for f, v in keys.items()); s.memo.clear(); return s
    def tip(s, keys):
        """Turn the whole person round their hips, in degrees, on top of everything: tip({40: 0, 60: 250}) tumbles forward. Or (forward, left, round) instead of one number. With shift() for where they go."""
        s.tips = sorted((int(f), tuple(v) if isinstance(v, (tuple, list)) else (v, 0., 0.)) for f, v in keys.items()); s.memo.clear(); return s
    def leap(s, f, push=1.6, up=0., spin=140., limbs=True):
        """Over the edge, the way they face: for eight frames they lean out over their toes, at frame f they let go, and the earth pulls. push and up in metres a second, spin in degrees a second, forward. All of it negative is backward. up=2 is a real jump. limbs=False leaves arms and legs to you."""
        g = qr(s.base([f])[0][0, IDX['Hips']], np.array([0, -1., 0])); g = np.array([g[0], g[1], 0]) / max(1e-6, np.hypot(g[0], g[1])); h = s.B['hip'] * s.k; F = list(range(int(f) - 8, _film()['frames'] + 1)); a1 = math.copysign(24. if up <= 0 else 12., spin or 1); old = lambda L, n, x: [float(np.interp(x, [k for k, _ in L], [v[i] for _, v in L])) for i in range(n)] if L else [0.] * n; go, tip = {}, {}
        for x in F:
            t = (x - f) / FPS; a = a1 * max(0., (x - f + 8) / 8) ** 1.7 if t <= 0 else a1 + spin * t; b = min(abs(a), abs(a1)) * (1 if a1 > 0 else -1); go[x] = V(old(s.goes, 3, x)) + V(g) * (h * math.sin(rad(b)) + push * max(0., t)) + V(0, 0, up * max(0., t) - 4.905 * max(0., t) ** 2 - h * (1 - math.cos(rad(b)))); q = old(s.tips, 3, x); tip[x] = (q[0] + a, q[1], q[2])
        s.shift({**{k: v for k, v in s.goes if k < F[0]}, **go}); s.tip({**{k: v for k, v in s.tips if k < F[0]}, **tip})
        if limbs:
            for q, p in (('L', (.57, .20, .25)), ('R', (-.57, .10, .36))): s.touch(q, (s, 'chest', p), f - 3, over=8); s.grip(q, 'open', f)
            s.bend('LeftUpLeg', f - 1, over=9, forward=-38, left=6); s.bend('LeftLeg', f - 1, over=9, forward=66); s.bend('RightUpLeg', f + 1, over=12, forward=-8, left=-8); s.bend('RightLeg', f + 1, over=12, forward=34)
        return s
    def carry(s, hand, obj, start=1, stop=None, at=(0, 0, 0), turn=(0, 0, 0), hang=0.):
        """An object goes where a hand goes. at is from the middle of the palm: along the fingers, across them, out of the palm. turn in degrees round those three.
        at='as it is': it stays in the hand the way it lies, or the way somebody else holds it, on the first frame. That is how a thing is picked up or handed over without a jump.
        hang=.35: it hangs straight down from the hand, that long, and swings as they walk: a bag, a bucket, a lantern. Then at is from the hand to their left, forward, up, and turn one compass angle from the way they face."""
        g = dict(who=s, hand=hand, obj=obj, a=int(start), b=stop, at=at, turn=turn, hang=hang); s.tail.setdefault('carry', []).append(g); CARRIED.setdefault(obj.name, []).append(g)
        if hang: s.acts.append(dict(kind='steady', q=hand, a=int(start), b=stop, over=8, out=8)); s.memo.clear()
        return s
    def shine(s, torch, at, start=1, stop=None, hand='R', out=.17, forward=.27, up=-.27, over=10):
        """Hold a flashlight from torch() and point it: at a point, a person, an object, a function of the frame, or {frame: point, ...} to sweep the light from one thing to the next. out, forward and up say where the hand is, from the chest."""
        t = torch['all'] if isinstance(torch, dict) else torch; side = 1 if hand == 'L' else -1; here = (side * out, forward, up); goal = glide(at) if isinstance(at, dict) else at
        def way(f):      # nobody holds a light perfectly still
            v = V(_spots(goal, [f])[0]) - s.spot('chest', f, here); v.normalize(); return (v + V(math.sin(f * .21), math.sin(f * .17 + 1), math.sin(f * .29 + 2)) * .006).normalized()
        palm = lambda f: V(0, 0, -side).cross(way(f)); s.touch(hand, (s, 'Spine2' if 'Spine2' in s.B['i'] else 'Spine1', here), start, stop, palm=palm, fingers=lambda f: way(f) * way(f).z - V(0, 0, 1), over=0 if start <= 1 else over)
        if not any(g['obj'] == t and g['hand'] == hand for g in s.tail.get('carry', [])): s.carry(hand, t, start, stop, at=(0, 0, .024), turn=(0, 0, 0 if hand == 'L' else 180)); s.grip(hand, 'grip', start)
        return s
    def _held(s, g, G):
        """Where a carried thing is, and how it is turned, on some frames."""
        c, r = s.hand(g['hand'], G)
        if g['hang']:
            D, _ = s.solve(G); L = float(g['hang']); fw = qr(D[:, s.B['i']['Hips']], np.array([0, -1., 0])); lean = np.zeros((len(G), 2)); at = np.array(g['at'] if not isinstance(g['at'], str) else (0, 0, 0), float) * [1, -1, 1]; ends = [0] + [i for i in range(1, len(G)) if G[i] - G[i - 1] > 1] + [len(G)]
            for a, b in zip(ends, ends[1:]):      # a pendulum under a hand that moves
                if b - a < 4: continue
                v = np.gradient(c[a:b, :2], axis=0) * FPS; v = np.stack([np.convolve(np.pad(v[:, i], 3, 'edge'), np.ones(7) / 7, 'valid') for i in (0, 1)], 1); push = np.gradient(v, axis=0) * FPS; th, om = np.zeros(2), np.zeros(2)
                for i in range(b - a):
                    for _ in range(4): om = om - ((9.81 * th + push[i]) / L + 10 * om) / FPS / 4; th = th + om / FPS / 4
                    lean[a + i] = np.clip(th, -.3, .3)
            r = qm(qb(np.array([0, 0, -1.]), np.concatenate([lean, -np.ones((len(G), 1))], 1)), qa((0, 0, 1), np.unwrap(np.arctan2(fw[:, 0], -fw[:, 1])) - rad(g['turn'] if isinstance(g['turn'], (int, float)) else g['turn'][2]))); return c + qr(r, at), r
        if g['at'] == 'as it is' and 'grab' not in g:
            M = pose(g['obj'], g['a'], g); c0, r0 = s.hand(g['hand'], [g['a']]); g['grab'] = (qr(qi(r0[0]), np.array(M.translation) - c0[0]), qm(qi(r0[0]), qf(M)))
        if g['at'] == 'as it is': at, off = g['grab']
        else: x, y, z = map(rad, g['turn']); at = np.array(tuple(g['at']), float); off = qf(Matrix.Rotation(z, 3, 'Z') @ Matrix.Rotation(y, 3, 'Y') @ Matrix.Rotation(x, 3, 'X'))
        return c + qr(r, at), qm(r, off)
    def wear(s, obj, on='top', at=(0, 0, 0), turn=0., tilt=0.):
        """Something they have on: a hat, glasses, a scarf, a pack on their back. It goes along with the body. Build it round (0, 0, 0) in its real size, its front to the south.
        on is where that point goes: top (of the head), eyes, neck, chest, back, waist. at is from there to their left, forward, up. tilt leans it back."""
        if on not in s.B['wear']: raise ValueError("wear knows %s, not '%s'" % (' '.join(s.B['wear']), on))
        bone, p = s.B['wear'][on]; i = s.B['i'][bone]; a = s.arm; b = a.data.bones[s.B['raw'][i]]; W = Matrix.LocRotScale(None, a.rotation_quaternion, a.scale); D = Matrix.Translation(V(s.B['J'][i]) * s.k - W @ b.head_local); obj.parent = a; obj.parent_type = 'BONE'; obj.parent_bone = b.name; obj.matrix_parent_inverse = (D @ W @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted(); obj.rotation_mode = 'XYZ'; obj.location = V(p) * s.k + V(at[0], -at[1], at[2]); obj.rotation_euler = (-rad(tilt), 0, -rad(turn))
        for x in [obj] + list(obj.children_recursive):
            for c in list(x.users_collection): c.objects.unlink(x)
            s.col.objects.link(x)
        return obj
    # ---- working it out
    def base(s, F):
        """The movements themselves, put on this body: how far each bone has turned and where the hips are, for an array of frames."""
        B = s.B; F = np.asarray(F, float); n = len(F); Q = np.zeros((n, len(BODY), 4)); Q[..., 0] = 1; P = np.zeros((n, 3)); P[:] = (s.at.x, s.at.y, s.floor + B['hip'] * s.k)
        if not s.runs: Q[:] = qm(qa((0, 0, 1), -rad(s.face0 - s.front)), Q); return Q, P
        for i, r in enumerate(s.runs):
            use = F >= r['f'] if i else np.ones(n, bool)
            if not use.any(): continue
            q, p = s.run(r, i, F[use])
            if i and r['blend'] > 1: w = ease((F[use] - r['f']) / r['blend']); q = qs(Q[use], q, np.broadcast_to(w[:, None], q.shape[:2])); p = P[use] + (p - P[use]) * w[:, None]
            Q[use] = q; P[use] = p
        return Q, P
    def clock(s, r, F):
        """Which second of its clip a movement is at."""
        t = r['skip'] + (F - r['f']) / FPS * r['speed']
        if r['hold'] is not None: t = np.minimum(t, r['hold'])
        if r['loop']: L = max(.5, r['c']['seconds'] - .1); u = np.mod(np.maximum(t, 0), 2 * L); t = np.where(u > L, 2 * L - u, u); e = .5; t = np.where(t < e, t * t / (2 * e) + e / 2, np.where(t > L - e, L - (L - t) ** 2 / (2 * e) - e / 2, t))      # slow down before turning round
        return t
    def run(s, r, i, F):
        """One movement on its own."""
        c = r['c']; B = s.B; t = s.clock(r, F); T = c['seconds']; t0 = min(r['skip'], T)
        def at(t):
            x = np.clip(np.asarray(t, float) * c['fps'], 0, c['T'] - 1.001); a = np.floor(x).astype(int); u = x - a; q = qs(c['Q'][a], c['Q'][a + 1], np.broadcast_to(u[:, None], (len(a), len(BODY)))); J = c['J'][a] + (c['J'][a + 1] - c['J'][a]) * u[:, None, None]; return q, J
        q, J = at(t); q0, J0 = at(np.linspace(0, T, 40) if r['stays'] else [t0]); lu, ru = IDX['LeftUpLeg'], IDX['RightUpLeg']; k = s.k * B['leg'] / c.setdefault('leg', float(np.linalg.norm(c['J0'][IDX['LeftLeg']] - c['J0'][lu]) + np.linalg.norm(c['J0'][IDX['LeftFoot']] - c['J0'][IDX['LeftLeg']]))); an = c['J'][:, [IDX['LeftFoot'], IDX['RightFoot']], 2]; low = c.setdefault('low', float(np.percentile(an.min(1), 12)))
        h = lambda J: (J[:, lu] + J[:, ru]) / 2; p = h(J).copy()
        if r['veer']:
            g = np.linspace(t0, T, 240); hg = h(at(g)[1])[:, :2]; bend = lambda x: rad(r['veer']) * ease((np.asarray(x) - t0) / max(.1, T - t0)); m = -bend((g[1:] + g[:-1]) / 2); dx = np.diff(hg, axis=0); dx = np.stack([dx[:, 0] * np.cos(m) - dx[:, 1] * np.sin(m), dx[:, 0] * np.sin(m) + dx[:, 1] * np.cos(m)], 1); way = np.vstack([hg[:1], hg[0] + np.cumsum(dx, 0)])
            for a_ in (0, 1): p[:, a_] = np.interp(t, g, way[:, a_])
            q = qm(qa((0, 0, 1), -bend(t))[:, None], q)
        o = h(J0).mean(0); fw = qr(q0[:, 0], np.array([0, -1., 0])).mean(0); yaw0 = math.atan2(fw[0], fw[1])
        if r['mirror']:
            M = np.array([1, 1, -1, -1.]); sw = [IDX[b.replace('Left', '#').replace('Right', 'Left').replace('#', 'Right')] for b in BODY]; q = q[:, sw] * M; p[:, 0] *= -1; o = o * [-1, 1, 1]; yaw0 = -yaw0
        if r['at'] is not None or i == 0: to = r['at'] or V(s.at.x, s.at.y, s.floor); face = r['face'] if r['face'] is not None else s.face0; fl = to.z
        else: Q1, P1 = Actor.base(_upto(s, i), [r['f']]); to = V(P1[0]); g = qr(Q1[0, 0], np.array([0, -1., 0])); face = math.degrees(math.atan2(g[0], g[1])) if r['face'] is None else r['face']; fl = s.floor
        turn = -(rad(face) - yaw0); z = qa((0, 0, 1), turn); q = qm(z, q); d = p - [o[0], o[1], 0]
        if tuple(r['travel']) != (1, 1, 1): d = np.concatenate([d[:, :2] * r['travel'][:2], (low + (h(c['J0'][None])[0, 2] - c['J0'][IDX['LeftFoot'], 2]) + (d[:, 2:] - (low + h(c['J0'][None])[0, 2] - c['J0'][IDX['LeftFoot'], 2])) * r['travel'][2])], 1)
        p = qr(z, d * k); p[:, 0] += to.x; p[:, 1] += to.y; p[:, 2] += fl + B['ankle'] * s.k - k * low
        return qn(qm(q, B['A'])), p
    def solve(s, F):
        """Everything: how far each bone has turned, (frames, bones, 4), and where it starts, (frames, bones, 3)."""
        F = np.atleast_1d(np.asarray(F, float)); key = F.tobytes()
        if key in s.memo and not s.busy: return s.memo[key]
        busy, s.busy = s.busy, True      # asked again while working this out: two people who look at each other. The second time the plain movement will do
        try: D, P = s._solve(F, [] if busy else sorted(s.acts, key=_turn_by_turn))
        finally: s.busy = busy
        if not busy:
            s.memo[key] = (D, P)
            if len(s.memo) > 60: s.memo.pop(next(iter(s.memo)))
        return D, P
    def _solve(s, F, acts):
        B = s.B; Qb, H = s.base(F); n = len(F); N = B['names']; D = np.zeros((n, len(N), 4)); D[..., 0] = 1
        if s.goes:
            ks = [k for k, _ in s.goes]; H = H + np.stack([np.interp(F, ks, [v[i] for _, v in s.goes]) for i in range(3)], 1)
        if s.tips:
            ks = [k for k, _ in s.tips]; f_, l_, r_ = (np.radians(np.interp(F, ks, [v[i] for _, v in s.tips])) for i in range(3)); g = qr(s.base([ks[0]])[0][0, IDX['Hips']], np.array([0, -1., 0])); x, y = g[:2] / max(1e-6, np.hypot(g[0], g[1])); Qb = qm(qm(qm(qa((0, 0, 1), r_), qa((-x, -y, 0), l_)), qa((-y, x, 0), f_))[:, None], Qb)
        for i, b in enumerate(N):
            if b in IDX: D[:, i] = Qb[:, IDX[b]]
            elif B['par'][i] >= 0: D[:, i] = D[:, B['par'][i]]
        s._fingers(D, F); root = B['i']['Hips']; hip = H - qr(D[:, root], (B['mid'] - B['J'][root]) * s.k); P = s._place(D, hip)
        if s.feet: D, P, hip = s._plant(D, P, hip, F)
        for a in acts:
            b = a['b'] if a['b'] is not None else 1e9; w = np.ones(n) if a['a'] <= 1 else ease((F - a['a']) / a['over']) if a['over'] > 0 else (F >= a['a']) * 1.; w = w * (1 - ease((F - b) / max(1, a['out'])))
            if w.max() <= 0: continue
            s.partly = (F, D, P)
            on = w > 0
            if a['kind'] == 'look': s._look(D, P, F, a, w)
            elif a['kind'] == 'steady': s._steady(D, a, w)
            elif a['kind'] == 'bend': f_, l_, r_ = map(rad, a['ang']); s._turn(D, a['bone'], qs(np.array([1., 0, 0, 0]), qm(qm(qa((0, 0, 1), r_), qa((0, 1, 0), l_)), qa((1, 0, 0), f_)), w), local=True)
            elif a['kind'] == 'touch': P = s._place(D, hip); s._reach(D, P, F, a, w)
            elif a['kind'] == 'foot': P = s._place(D, hip); s._step(D, P, F, a, w)
            P = s._place(D, hip)
        if acts: s.partly = None
        return qn(D), P
    def _now(s, F):
        """The body on some frames. Asked for while it is being worked out, it is as far as it has got, so a hand finds its own knee after the back has bent."""
        if s.busy and s.partly is not None: F = np.atleast_1d(np.asarray(F, float)); G, D, P = s.partly; i = np.minimum(np.searchsorted(G, F), len(G) - 1); return (D[i], P[i]) if (G[i] == F).all() else s.solve(F)
        return s.solve(F)
    def _place(s, D, hip):
        B = s.B; P = np.zeros(D.shape[:2] + (3,))
        for i, p in enumerate(B['par']): P[:, i] = hip if p < 0 else P[:, p] + qr(D[:, p], (B['J'][i] - B['J'][p]) * s.k)
        return P
    def _turn(s, D, bone, q, local=False):
        """Turn a bone and everything that hangs on it."""
        B = s.B; i = B['i'][bone]
        if local: q = qm(qm(D[:, i], q), qi(D[:, i]))
        for j in B['under'][i]: D[:, j] = qm(q, D[:, j])
    def _steady(s, D, a, w):
        """An arm with something hanging from its hand swings less than the walk wants it to."""
        Q, _ = s.base(np.arange(a['a'], a['a'] + 96, 4)); c = 'Spine2' if 'Spine2' in s.B['i'] else 'Spine1'; ci = s.B['i'][c]
        for b in ('Arm', 'ForeArm', 'Hand'): b = _SIDE[a['q']] + b; r = qm(qi(Q[:, IDX[c]]), Q[:, IDX[b]]); r = r * np.where((r * r[:1]).sum(1) < 0, -1, 1)[:, None]; m = r.mean(0) / np.linalg.norm(r.mean(0)); i = s.B['i'][b]; now = qm(qi(D[:, ci]), D[:, i]); s._turn(D, b, qm(qm(D[:, ci], qs(now, np.broadcast_to(m, now.shape), .7 * w)), qi(D[:, i])))
    def _elbow(s, D, P, q, goal):
        """Which way an elbow points by itself: down and a little out, and further to the front the higher the hand is."""
        B = s.B; c = B['i']['Spine2' if 'Spine2' in B['i'] else 'Spine1']; u, l, e = (B['i'][_SIDE[q] + b] for b in ('Arm', 'ForeArm', 'Hand')); L = (np.linalg.norm(B['J'][l] - B['J'][u]) + np.linalg.norm(B['J'][e] - B['J'][l])) * s.k; h = qr(qi(D[:, c]), goal - P[:, u])[:, 2] / L; out = np.interp(h, [-1, -.4, .3, 1], [.3, .45, .5, .8]) * (1 if q == 'L' else -1); fw = np.interp(h, [-1, -.4, .1, .6], [-.9, -.5, -.1, .5])
        return qr(D[:, c], np.stack([out, -fw, np.full(len(h), -.9)], 1))
    def _fingers(s, D, F):
        B = s.B
        for q in 'LR':
            K = [(f, np.array(v if isinstance(v, (tuple, list)) else [v] * 5, float)) for f, v in s.fing[q]]; c = np.tile(K[0][1], (len(F), 1))
            for (a, u), (b, v) in zip(K, K[1:]): c = np.where((F >= b - 6)[:, None], u + (v - u) * ease((F - b + 6) / 6)[:, None], c)
            for j, th in enumerate(('Thumb',) + FINGERS):
                ch = B['fing'][q].get(th)
                if not ch: continue
                ax = B['curl'][q][th]; ang = (np.array([34, 26, 30]) if th == 'Thumb' else np.array([66, 92, 58]) * (1, .98, 1.02, 1.06)[j - 1])
                for a, b in zip(ch, ang): D[:, a] = qm(D[:, B['par'][a]], qa(ax, c[:, j] * rad(b)))
                for t in B['under'][ch[-1]]:
                    if t not in ch: D[:, t] = D[:, B['par'][t]]
    def _two(s, D, P, w, up, lo, end, goal, pole=None, much=1.):
        """Bend an arm or a leg so that its end is on the goal, moving everything as little as possible."""
        B = s.B; u, l, e = B['i'][up], B['i'][lo], B['i'][end]; S, E, W = P[:, u], P[:, l], P[:, e]; l1 = np.linalg.norm(B['J'][l] - B['J'][u]) * s.k; l2 = np.linalg.norm(B['J'][e] - B['J'][l]) * s.k; G = W + (goal - W) * w[:, None]; v = G - S; d = np.linalg.norm(v, axis=1); dd = np.clip(d, abs(l1 - l2) + .01, (l1 + l2) * .998); v = v / np.maximum(1e-9, d)[:, None]; G = S + v * dd[:, None]
        k = E - S; k = k - v * (k * v).sum(1)[:, None]; m = np.linalg.norm(k, axis=1)
        if pole is not None:      # the elbow swings round to where it should be, the short way
            pk = np.broadcast_to(np.asarray(pole, float), k.shape); pk = pk - v * (pk * v).sum(1)[:, None]; pk = pk / np.maximum(1e-6, np.linalg.norm(pk, axis=1))[:, None]; k = k / np.maximum(1e-6, m)[:, None]; x = np.unwrap(np.arctan2((np.cross(k, pk) * v).sum(1), (k * pk).sum(1))); x = (x - 2 * np.pi * np.round(x.mean() / (2 * np.pi))) * w * much; k = k * np.cos(x)[:, None] + np.cross(v, k) * np.sin(x)[:, None]; m = np.linalg.norm(k, axis=1)
        k = k / np.maximum(1e-6, m)[:, None]; c = np.clip((l1 ** 2 + dd ** 2 - l2 ** 2) / (2 * l1 * dd), -1, 1); E2 = S + v * (l1 * c)[:, None] + k * (l1 * np.sqrt(1 - c * c))[:, None]; q = qb(E - S, E2 - S); W1 = E2 + qr(q, W - E); s._turn(D, up, q); s._turn(D, lo, qb(W1 - E2, G - E2)); return G
    def _reach(s, D, P, F, a, w):
        B = s.B; q = a['q']; H = B['i'][_SIDE[q] + 'Hand']; n0, d0, c0 = B['palm'][q]; at = _spots(a['spot'], F); Dh = D[:, H].copy()
        if a['palm'] is not None or a['fingers'] is not None:
            n = np.array([tuple(V(a['palm'](f) if callable(a['palm']) else a['palm'])) for f in F]) if a['palm'] is not None else qr(Dh, n0); d = np.array([tuple(V(a['fingers'](f) if callable(a['fingers']) else a['fingers'])) for f in F]) if a['fingers'] is not None else qr(Dh, d0); n = n / np.linalg.norm(n, axis=1)[:, None]; d = d - n * (d * n).sum(1)[:, None]; to = qm(qframe(d, n), qi(qframe(d0, n0))); want = qs(Dh, to, w)
        else: n = qr(Dh, n0); want = Dh
        goal = at - qr(want, c0 * s.k) - n * a['off']; el = a['elbow']; el = s._elbow(D, P, q, goal) if el is None else np.array([tuple(V(el(f))) for f in F]) if callable(el) else el
        s._two(D, P, w, _SIDE[q] + 'Arm', _SIDE[q] + 'ForeArm', _SIDE[q] + 'Hand', goal, el, 1. if a['elbow'] is not None else ease((np.linalg.norm(goal - P[:, H], axis=1) - .05) / .2))      # a hand that hardly moves keeps the elbow it had
        fa = B['i'][_SIDE[q] + 'ForeArm']; rel = qm(qi(D[:, fa]), want); ax = B['J'][H] - B['J'][fa]; ax = ax / np.linalg.norm(ax); tw = 2 * np.arctan2((rel[:, 1:] * ax).sum(1), rel[:, 0]); tw = (tw + np.pi) % (2 * np.pi) - np.pi; r = D[:, fa].copy(); s._turn(D, _SIDE[q] + 'ForeArm', qm(qm(r, qa(ax, tw * .5)), qi(r))); s._turn(D, _SIDE[q] + 'Hand', qm(want, qi(D[:, H])))
    def _step(s, D, P, F, a, w):
        B = s.B; q = a['q']; f_ = _SIDE[q] + 'Foot'; i = B['i'][f_]; at = _spots(a['spot'], F); keep = D[:, i].copy()
        if a['turn'] is not None: keep = qs(keep, np.broadcast_to(qa((0, 0, 1), -rad(a['turn'] - s.front)), keep.shape), w)
        goal = at + qr(keep, (B['J'][i] - B['sole'][q]) * s.k); s._two(D, P, w, _SIDE[q] + 'UpLeg', _SIDE[q] + 'Leg', f_, goal); s._turn(D, f_, qm(keep, qi(D[:, i])))
    def _neck(s, D, fw, side):
        """A head turns about 78 degrees against the chest and no further, whatever the movement was doing already."""
        c = qr(D[:, s.B['i']['Spine2' if 'Spine2' in s.B['i'] else 'Spine1']], np.array([0, -1., 0])); flat = np.minimum(np.hypot(c[:, 0], c[:, 1]), np.hypot(fw[:, 0], fw[:, 1])); m = rad(78) + rad(100) * (1 - np.clip((flat - .35) / .25, 0, 1)); now = (np.arctan2(fw[:, 0], fw[:, 1]) - np.arctan2(c[:, 0], c[:, 1]) + np.pi) % (2 * np.pi) - np.pi
        return np.clip(side, np.minimum(0, (-m - now) / .88), np.maximum(0, (m - now) / .88))      # .88 of a look is done above the chest
    def _look(s, D, P, F, a, w):
        B = s.B; h = B['i']['Head']; at = _spots(a['spot'], F); eye = P[:, h] + qr(D[:, h], np.array([0, -.09, .09]) * s.k); fw = qr(D[:, h], np.array([0, -1., 0])); to = at - eye; up = lambda v: np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1])); m = rad(a['most']); side = (np.arctan2(to[:, 0], to[:, 1]) - np.arctan2(fw[:, 0], fw[:, 1]) + np.pi) % (2 * np.pi) - np.pi; k = w * a['much']; side = np.clip(side, -m, m) * k; side = s._neck(D, fw, side); rise = np.clip(up(to) - up(fw), -min(m, .85), min(m, .85)) * k      # to the side and up or down apart from each other, or somebody told to look behind them would look at the sky
        for b, u in (('Spine2', .12), ('Neck', .32), ('Head', .56)):
            v = qr(D[:, h], np.array([0, -1., 0])); r = np.stack([v[:, 1], -v[:, 0], 0 * v[:, 0]], 1); s._turn(D, b, qm(qa((0, 0, 1), -side * u), qa(r, rise * u)))
    def _plant(s, D, P, hip, F):
        """While a foot rests on the ground it stays where it is."""
        if len(F) < 5 or np.ptp(np.diff(F)) > .01 or abs(F[1] - F[0] - 1) > .01:
            if s.fixed is None: return D, P, hip
        if s.fixed is None: return D, P, hip
        up = 1. if not s.tips else np.interp(F, [k for k, _ in s.tips], [max(map(abs, v)) < 1 for _, v in s.tips])      # somebody who tips over has let go of the ground
        for q in 'LR':
            for f0, f1, sole in s.fixed[q]:
                w = ease((F - f0 + 3) / 3.) * (1 - ease((F - f1) / 3.)) * up
                if w.max() > 0: s._step(D, P, F, dict(q=q, spot=sole, turn=None), w); P = s._place(D, hip)
        return D, P, hip
    def plant(s, frames):
        """Find the stretches where a foot rests on the ground, so it can be kept from sliding."""
        s.fixed = None; s.memo.clear(); F = np.asarray(frames, float); acts, s.acts = s.acts, []; D, P = s.solve(F); s.acts = acts; s.memo.clear(); B = s.B; fix = {}
        for q in 'LR':
            i = B['i'][_SIDE[q] + 'Foot']; so = P[:, i] + qr(D[:, i], (B['sole'][q] - B['J'][i]) * s.k); g = np.gradient(so, axis=0) * FPS; v = np.linalg.norm(g[:, :2], axis=1); low = (so[:, 2] < s.floor + .05) & (so[:, 2] > s.floor - .15) & (np.abs(g[:, 2]) < .6); on = low & (v < .28); L = []; a = None
            for j in range(len(F) + 1):
                if j < len(F) and on[j] and (a is None or np.linalg.norm(so[j, :2] - so[a:j + 1, :2].mean(0)) < .07): a = j if a is None else a; continue
                if a is not None and j - a >= 4: m = so[a:j].mean(0); m[2] = min(m[2], s.floor + .012) if m[2] > s.floor else s.floor; L.append((F[a], F[j - 1], tuple(m)))
                a = j if j < len(F) and on[j] else None
            fix[q] = L
        s.fixed = fix; return s
    def _face(s, F, D, P):
        """Eyes, lids, brows and mouth. They come with the free movements. The eyes go to what somebody looks at, a little before the head does, and nobody forgets to blink."""
        import random, zlib
        B = s.B; ids = {x[1:]: i for x, i in B['i'].items() if x[0] == 'x' and B['i']['Head'] < i}; h = B['i']['Head']
        if not s.lively or 'LEye' not in ids: return []
        names = list(ids); at = {x: j for j, x in enumerate(names)}; n = len(F); R = np.zeros((n, len(names), 4)); R[..., 0] = 1; X = np.zeros((n, len(names), 3)); dry = np.ones(n, bool); lid = at.get('LEyeBlinkTop')
        def lay(m, use, w):
            c = m['c']; have = [(at[x], j) for j, x in enumerate(c['face']) if x in at]
            if not have or not use.any(): dry[use] = True; return
            a, b = map(list, zip(*have)); k = len(c['FQ']) - 1; t = np.maximum(s.clock(m, F[use]), 0) * c['fps']; t = np.mod(t, k) if k < c['T'] - 1 else np.minimum(t, k - .001); i = t.astype(int); u = t - i; q = qs(c['FQ'][i], c['FQ'][i + 1], np.broadcast_to(u[:, None], (len(i), c['FQ'].shape[1]))); x = c['FP'][i] + (c['FP'][i + 1] - c['FP'][i]) * u[:, None, None]
            if m['mirror']: b2 = [c['face'].index({'L': 'R', 'R': 'L'}.get(c['face'][j][0], '') + c['face'][j][1:]) if c['face'][j][0] in 'LR' else j for j in b]; q = q[:, b2] * [1, 1, -1, -1]; x = x[:, b2] * [-1, 1, 1]
            else: q = q[:, b]; x = x[:, b]
            w = np.broadcast_to(w, (len(i),)); g = np.ix_(use, a); R[g] = qs(R[g], q, np.broadcast_to(w[:, None], q.shape[:2])); X[g] += (x - X[g]) * w[:, None, None]; dry[use] = np.where(w > .5, np.ptp(c['FP'][:, c['face'].index('LEyeBlinkTop'), 2]) < .004 or m['speed'] == 0, dry[use])
        for i, r in enumerate(s.runs):
            use = F >= r['f'] if i else np.ones(n, bool)
            if r['speed']: lay(r, use, ease((F[use] - r['f']) / r['blend']) if i and r['blend'] > 1 else 1.)
            else: dry[use] = True
        for m in s.moods: b = m['stop'] or 1e9; w = (1. if m['f'] <= 1 else ease((F - m['f']) / max(1, m['over']))) * (1 - ease((F - b) / max(1, m['over']))) * np.ones(n); lay(m, w > 0, w[w > 0])
        for a in s.acts:
            if a['kind'] != 'look': continue
            v = min(5, a['over']); b = a['b'] if a['b'] is not None else 1e9; w = (1. if a['a'] <= 1 else ease((F - a['a'] + 2) / max(1, v))) * (1 - ease((F - b) / max(1, v))) * np.ones(n); on = w > 0
            if not on.any(): continue
            d = qr(qi(D[on, h]), _spots(a['spot'], F[on]) - (P[on, h] + qr(D[on, h], ((B['J'][ids['LEye']] + B['J'][ids['REye']]) / 2 - B['J'][h]) * s.k))); yaw = np.clip(np.arctan2(d[:, 0], -d[:, 1]), -.42, .42); up = np.clip(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1])), -.28, .22); q = qm(qa((0, 0, 1), yaw), qa((1, 0, 0), -up))
            for x in ('LEye', 'REye'): R[on, at[x]] = qs(R[on, at[x]], q, w[on])
        if dry.any() and lid is not None:
            g = random.Random(zlib.crc32(s.name.encode())); f = g.uniform(8, 60)
            while f < F[-1]:
                w = ease(np.interp(F, [f, f + 4, f + 5, f + 10], [0, 1, 1, 0])) * dry
                for x, d in (('EyeBlinkTop', BLINK[0]), ('EyeBlinkBottom', BLINK[1])):
                    for q in 'LR': j = at[q + x]; X[:, j] += (np.array(d) - X[:, j]) * w[:, None]
                f += g.uniform(45, 130)
        for a, b, v in s.shut:
            w = (1. if a <= 1 else ease((F - a) / max(1, v))) * (1 - ease((F - (b or 1e9)) / max(1, v))) * np.ones(n)
            for x, d in (('EyeBlinkTop', BLINK[0]), ('EyeBlinkBottom', BLINK[1])):
                for q in 'LR':
                    if q + x in at: j = at[q + x]; X[:, j] += (np.array(d) - X[:, j]) * w[:, None]
        for x, j in at.items(): i = ids[x]; D[:, i] = qm(D[:, h], R[:, j]); P[:, i] = P[:, h] + qr(D[:, h], (B['J'][i] - B['J'][h] + X[:, j]) * s.k)
        return list(ids.values())
    # ---- where things are
    def spot(s, part='head', f=1, off=None):
        """Where a part of the body is on a frame: head, eyes, chest, hips, hand.L, hand.R, foot.L, foot.R, pinch.L or pinch.R, between thumb and first finger, or any bone, like LeftLeg, the left knee. off is from there to their left, forward, up."""
        a = int(f) // 48 * 48; k = ('spot', part, tuple(off or ()), a)
        if f != int(f) or s.busy: return V(s.path(part, [f], off)[0])
        if k not in s.memo: s.memo[k] = s.path(part, range(a, a + 48), off)
        return V(s.memo[k][int(f) - a])
    def path(s, part, F, off=None):
        """The same for many frames at once, as an array."""
        D, P = s._now(F); B = s.B
        if off is not None:
            b = dict(head='Head', eyes='Head', chest='Spine2', hips='Hips').get(part) or (_SIDE[part[-1]] + ('Foot' if part[0] == 'f' else 'Hand') if '.' in part else part); return s.path(part, F) + qr(D[:, B['i'][b]], np.array([off[0], -off[1], off[2]], float))
        g = lambda b, o=(0, 0, 0): P[:, B['i'][b]] + qr(D[:, B['i'][b]], np.array(o, float) * s.k)
        if part in B['i']: return g(part)
        if part.startswith('hand'): q = part[-1]; return g(_SIDE[q] + 'Hand', B['palm'][q][2])
        if part.startswith('pinch'): q = part[-1]; t = [B['fing'][q][n] for n in ('Thumb', 'Index') if B['fing'][q].get(n)]; return sum(P[:, c[2]] + qr(D[:, c[2]], (B['J'][c[2]] - B['J'][c[1]]) * s.k * .8) for c in t) / len(t) if t else s.path('hand.' + q, F)
        if part.startswith('foot'): q = part[-1]; return g(_SIDE[q] + 'Foot', B['sole'][q] - B['J'][B['i'][_SIDE[q] + 'Foot']])
        return dict(head=lambda: g('Head', (0, -.02, .10)), eyes=lambda: g('Head', (0, -.09, .10)), chest=lambda: g('Spine2', (0, -.05, .08)), hips=lambda: g('Hips')).get(part, lambda: _unknown(part, B))()
    def hand(s, q, F):
        """Middle of the palm and a frame of axes for an array of frames: along the fingers, across, out of the palm."""
        D, P = s._now(F); B = s.B; i = B['i'][_SIDE[q] + 'Hand']; n0, d0, c0 = B['palm'][q]; return P[:, i] + qr(D[:, i], c0 * s.k), qm(D[:, i], qframe(d0, n0))
    def misses(s, frames):
        """Hands and feet that can't get to the spot they were given: (frame, 'right hand', metres)."""
        out = []
        for n, a in enumerate(s.acts):
            if a['kind'] not in ('touch', 'foot'): continue
            later = [b for b in s.acts[n + 1:] if b['kind'] == a['kind'] and b['q'] == a['q']]; F = [f for f in frames if (a['a'] <= 1 or f >= a['a'] + a['over']) and (a['b'] is None or f <= a['b']) and not any(b['a'] <= f and (b['b'] is None or f <= b['b'] + b['out']) for b in later)]
            if not F: continue
            T = _spots(a['spot'], np.asarray(F, float))
            if a['kind'] == 'touch': c, x = s.hand(a['q'], F); c = c + qr(x, np.array([0, 0, 1.])) * a['off']
            else: c = s.path('foot.' + a['q'], F)
            out += [(f, ('left ' if a['q'] == 'L' else 'right ') + ('hand' if a['kind'] == 'touch' else 'foot'), float(d)) for f, d in zip(F, np.linalg.norm(c - T, axis=1)) if d > .06]
        return out
    def steps(s, F):
        """Every time a foot comes down somewhere new: (frame, where). For the sound of it."""
        F = list(F); out = []
        for q in 'LR':
            p = s.path('foot.' + q, F); h = p[:, 2] - s.floor; up = False; last = None
            for i, f in enumerate(F):
                if h[i] > .075: up = True
                elif h[i] < .045 and (up or last is None):
                    if last is not None and np.linalg.norm(p[i, :2] - last) > .22: out.append((f, tuple(p[i])))
                    last = p[i, :2]; up = False
        return sorted(out)
    def facing(s, f=1): D, P = s.solve([f]); g = qr(D[0, s.B['i']['Hips']], np.array([0, -1., 0])); return math.degrees(math.atan2(g[0], g[1])) % 360
    def bake(s, F):
        """Write the movement down as keys, so the renderer can play it."""
        F = list(F); B = s.B; D, P = s.solve(F); D, P = D.copy(), P.copy(); lively = set(s._face(np.asarray(F, float), D, P)); from bpy_extras import anim_utils; ad = s.arm.animation_data_create(); act = bpy.data.actions.new(s.name); ad.action = act; slot = act.slots.new('OBJECT', s.name[:60]); ad.action_slot = slot; bag = anim_utils.action_ensure_channelbag_for_slot(act, slot); W = Matrix.LocRotScale(None, s.arm.rotation_quaternion, s.arm.scale); Wi = np.array(W.inverted().to_3x3()); fx = np.repeat(np.asarray(F, np.float32), 2)
        def key(path, i, v):
            c = bag.fcurves.new(path, index=i); c.keyframe_points.add(len(F)); fx[1::2] = v; c.keyframe_points.foreach_set('co', fx); c.keyframe_points.foreach_set('interpolation', [1] * len(F)); c.update()
        for i, b in enumerate(B['raw']):
            p = B['par'][i]; r = D[:, i] if p < 0 else qm(qi(D[:, p]), D[:, i]); r = qm(qm(qi(B['R'][i]), r), B['R'][i])
            if i in lively:
                l = (qr(qi(D[:, p]), P[:, i] - P[:, p]) - (B['J'][i] - B['J'][p]) * s.k) @ Wi.T @ B['M'][i]
                if np.abs(l).max() > 1e-5: [key('pose.bones["%s"].location' % b, j, l[:, j]) for j in range(3)]
            if p >= 0 and np.abs(r[:, 1:]).max() < 1e-5: continue
            for j in range(1, len(r)):
                if (r[j] * r[j - 1]).sum() < 0: r[j] *= -1
            for j in range(4): key('pose.bones["%s"].rotation_quaternion' % b, j, r[:, j])
            if p < 0: l = (P[:, i] @ Wi.T - B['heads'][i]) @ B['M'][i]; [key('pose.bones["%s"].location' % b, j, l[:, j]) for j in range(3)]
        for g in s.tail.get('carry', []):
            G = [f for f in F if f >= g['a'] and (g['b'] is None or f <= g['b'])]; o = g['obj']
            if not G: continue
            c, r2 = s._held(g, G); r2 = r2.copy(); o.rotation_mode = 'QUATERNION'
            for j in range(1, len(r2)):
                if (r2[j] * r2[j - 1]).sum() < 0: r2[j] *= -1
            people.write(o, G, {('location', j): c[:, j].tolist() for j in range(3)} | {('rotation_quaternion', j): r2[:, j].tolist() for j in range(4)}, keep=True)
        return s
def _unknown(part, B): raise ValueError("A body has head eyes chest hips hand.L hand.R foot.L foot.R pinch.L pinch.R and these bones: %s. Not '%s'" % (' '.join(b for b in B['i'] if b in IDX), part))
def pose(o, f, but=None):
    """Where a thing is on a frame, also when somebody carries it."""
    L = sorted((g for g in CARRIED.get(o.name, []) if g is not but and g['a'] <= f), key=lambda g: g['a'])
    if not L: return people.where(o, f)
    g = L[-1]; c, r = g['who']._held(g, [min(f, g['b']) if g['b'] is not None else f]) if not g['hang'] else [q[-1:] for q in g['who']._held(g, list(range(g['a'], int(min(f, g['b'] or f)) + 1)))]; return Matrix.LocRotScale(V(c[0]), Quaternion(r[0]), None)
def glide(keys):
    """A place, a direction or a number that changes over time, soft at both ends of every stretch: glide({1: (0, 0, 1), 40: (0, .3, 1.2)}). It gives a function of the frame, for touch, look, elbow and cord."""
    ks = sorted(keys)
    def at(f): i = max([i for i, k in enumerate(ks) if k <= f] or [0]); a, b = ks[i], ks[min(i + 1, len(ks) - 1)]; t = float(ease((f - a) / (b - a))) if b > a else 0.; u, v = keys[a], keys[b]; return u + (v - u) * t if isinstance(u, (int, float)) else V(u).lerp(V(v), t)
    return at
def _round(P, n=24):
    """A soft line through some points, as many points close together."""
    P = np.asarray([tuple(q) for q in P], float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); u = np.linspace(0, 1, n, endpoint=False)[:, None]; return np.vstack([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3) for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:])] + [P[-1:]])
def through(points, start, stop):
    """One flowing movement through some places, slow at both ends and nowhere in between, the way a hand really goes. A function of the frame, like glide."""
    Q = _round(points); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); return lambda f: V([float(np.interp(float(ease((f - start) / max(1, stop - start))) * L[-1], L, Q[:, i])) for i in range(3)])
def cord(path, r=.003, m=None, start=1, stop=None, name='cord', sides=8, up=(0, .1, 1)):
    """A wire, a thread or a rope that moves: path is a function of the frame that gives a few points it runs through. A list of points makes one that stays."""
    from kit import box_uv; F = range(int(start), int(stop or _film()['frames']) + 1) if callable(path) else [1]; C = np.stack([_round(path(f) if callable(path) else path, 10) for f in F]); T = np.gradient(C, axis=1); T /= np.maximum(1e-9, np.linalg.norm(T, axis=2))[..., None]; u = np.broadcast_to(np.array(up, float), C[:, 0].shape); N = C.shape[1]; a = np.arange(sides) * 2 * np.pi / sides; S = []
    for i in range(N): u = u - T[:, i] * (u * T[:, i]).sum(1)[:, None]; u = u / np.maximum(1e-9, np.linalg.norm(u, axis=1))[:, None]; w = np.cross(T[:, i], u); S.append(C[:, i, None] + (u[:, None] * np.cos(a)[None, :, None] + w[:, None] * np.sin(a)[None, :, None]) * r)
    P = np.concatenate(S, 1); me = bpy.data.meshes.new(name); me.from_pydata(P[0].tolist(), [], [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for i in range(N - 1) for j in range(sides)] + [tuple(range(sides))[::-1], tuple(range((N - 1) * sides, N * sides))]); box_uv(me); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(m) if m else None
    if callable(path): return played(name, me, P, F[0])
    o = bpy.data.objects.new(name, me); _film()['col'].objects.link(o); return o
def _upto(s, i):
    import copy; c = copy.copy(s); c.runs = s.runs[:i]; return c
def _spots(t, F):
    """A target on many frames: a point, a function of the frame, another actor, (actor, part), or anything the camera can look at."""
    if isinstance(t, Actor): return t.path('eyes', F)
    if isinstance(t, (tuple, list)) and len(t) in (2, 3) and isinstance(t[0], Actor): return t[0].path(t[1], F, *t[2:])
    if isinstance(t, (tuple, list, Vector)) and all(isinstance(x, (int, float)) for x in t): return np.broadcast_to(np.array(tuple(t), float), (len(F), 3))
    return np.array([tuple(V(t(f) if callable(t) else people.point_of(t, f))) for f in F])
def _measure(L):
    """The body as it stands in the file: joints, which bone hangs on which, palms, soles, how tall."""
    a = L['arm']; W = a.matrix_world.copy(); bones = list(a.data.bones); short = [b.name.split(':')[-1] for b in bones]; n = {x: i for i, x in enumerate(short)}; lack = [b for b in BODY if b not in n and b not in ('LeftToeBase', 'RightToeBase', 'Spine2', 'Neck')]
    if lack: raise ValueError('The skeleton in "%s" has other names than this kit knows (%s is missing). Ask for a mixamo skeleton. Its bones: %s' % (L['name'], lack[0], ', '.join(short)[:600]))
    J = np.array([tuple(W @ b.head_local) for b in bones]); par = [bones.index(b.parent) if b.parent else -1 for b in bones]; order = all(p < i for i, p in enumerate(par)); assert order, 'bones out of order'; co = np.vstack([_spread(q.data) @ np.array(q.matrix_world.to_3x3()).T + np.array(q.matrix_world.translation) for q in L['skins']]); under = [[j] for j in range(len(bones))]
    for j in range(len(bones) - 1, -1, -1):
        if par[j] >= 0: under[par[j]] += under[j]
    A = np.zeros((len(BODY), 4)); A[:, 0] = 1
    for b, (d, c) in _TPOSE.items():
        if b in n and c in n: A[IDX[b]] = qb(J[n[c]] - J[n[b]], np.array(d, float))
    A[IDX['LeftShoulder']] = A[IDX['RightShoulder']] = (1, 0, 0, 0); out = dict(names=short, raw=[b.name for b in bones], i=n, par=par, under=under, J=J - [0, 0, co[:, 2].min()], W=Matrix.LocRotScale(None, W.to_quaternion(), W.to_scale()), A=A, R=np.array([qf(W @ b.matrix_local) for b in bones]), M=np.array([np.array(b.matrix_local.to_3x3()) for b in bones]), heads=np.array([tuple(b.head_local) for b in bones]), high=float(np.ptp(co[:, 2]))); J = out['J']; co[:, 2] -= co[:, 2].min()
    out['mid'] = (J[n['LeftUpLeg']] + J[n['RightUpLeg']]) / 2; out['hip'] = float(out['mid'][2]); out['leg'] = float(np.linalg.norm(J[n['LeftLeg']] - J[n['LeftUpLeg']]) + np.linalg.norm(J[n['LeftFoot']] - J[n['LeftLeg']])); out['ankle'] = float((J[n['LeftFoot']][2] + J[n['RightFoot']][2]) / 2); out['palm'] = {}; out['sole'] = {}; out['fing'] = {'L': {}, 'R': {}}; out['curl'] = {'L': {}, 'R': {}}
    for q in 'LR':
        s = _SIDE[q]; h = J[n[s + 'Hand']]; g = lambda x: J[n[s + 'Hand' + x]] if s + 'Hand' + x in n else None
        if g('Middle1') is not None:
            m = g('Middle1'); d = m - h; L_ = np.linalg.norm(d); d = d / L_; ax = (g('Index1') - g('Pinky1')); nn = np.cross(ax, d); nn /= np.linalg.norm(nn); inward = np.array([-1. if q == 'L' else 1., 0, -.6]); nn = nn if nn @ inward > 0 else -nn; near = co[np.linalg.norm(co - (h + d * L_ * .75), axis=1) < .035]; deep = np.percentile((near - (h + d * L_ * .75)) @ nn, 96) if len(near) > 8 else .016; out['palm'][q] = (nn, d, d * L_ * .75 + nn * deep)
        else: d = h - J[n[s + 'ForeArm']]; d = d / np.linalg.norm(d); nn = np.array([-1. if q == 'L' else 1., 0, 0]); nn = nn - d * (nn @ d); nn /= np.linalg.norm(nn); out['palm'][q] = (nn, d, d * .08 + nn * .016)
        for th in ('Thumb',) + FINGERS:
            ch = [n[s + 'Hand' + th + str(k)] for k in (1, 2, 3) if s + 'Hand' + th + str(k) in n]
            if len(ch) == 3:
                out['fing'][q][th] = ch; v = J[ch[1]] - J[ch[0]]; v /= np.linalg.norm(v); t = nn if th != 'Thumb' else (J[ch[0]] * 0 + nn * .5 + (g('Index1') - J[ch[0]]) / np.linalg.norm(g('Index1') - J[ch[0]])); x = np.cross(v, t); out['curl'][q][th] = x / np.linalg.norm(x)
        f = J[n[s + 'Foot']]; near = co[(np.abs(co[:, 0] - f[0]) < .09) & (co[:, 2] < .05)]; c = near[:, :2].mean(0) if len(near) else f[:2]; out['sole'][q] = np.array([c[0], c[1], 0.])
    hd, ch = J[n['Head']], J[n.get('Spine2', n['Spine1'])]; ey = (J[n['xLEye']] + J[n['xREye']]) / 2 + [0, -.014, 0] if 'xLEye' in n else hd + [0, -.105, .095]; ring = lambda z: (lambda y: (y.min(), y.max()) if len(y) else (ch[1] - .12, ch[1] + .12))(co[(np.abs(co[:, 0]) < .06) & (np.abs(co[:, 2] - z) < .03), 1]); fb, wb = ring(ch[2] + .06), ring(J[n['Hips']][2] + .06)      # where hats, glasses and packs go
    out['wear'] = dict(top=('Head', np.array([hd[0], hd[1], out['high']])), eyes=('Head', ey), neck=('Neck' if 'Neck' in n else 'Head', J[n.get('Neck', n['Head'])]), chest=(out['names'][n.get('Spine2', n['Spine1'])], np.array([0, fb[0], ch[2] + .06])), back=(out['names'][n.get('Spine2', n['Spine1'])], np.array([0, fb[1], ch[2] + .06])), waist=('Hips', np.array([0, wb[0], J[n['Hips']][2] + .06])))
    return out
def _lighter(L, q, share):
    """The same body with fewer triangles, for people further away."""
    k = 'light %s %.3f' % (q.name, share)
    if k not in L:
        s = _film()['stage']; o = bpy.data.objects.new('tmp', q.data.copy()); s.collection.objects.link(o); m = o.modifiers.new('fewer', 'DECIMATE'); m.ratio = share; from kit import dg; me = bpy.data.meshes.new_from_object(o.evaluated_get(dg()), preserve_all_data_layers=True, depsgraph=dg()); bpy.data.objects.remove(o); L[k] = me
    return L[k]
def _pale(L, how):
    """Skin the picture model left pink becomes the same chalk white as the rest. how is the highest hue that counts as skin, in degrees."""
    if L.get('pale'): return
    L['pale'] = True; how = 22. if how is True else how
    for q in L['skins']:
        for m in q.data.materials:
            t = m.node_tree; b = next((x for x in t.nodes if x.type == 'BSDF_PRINCIPLED'), None); l = b.inputs['Base Color'].links if b else None
            if not l: continue
            n = Nodes(t); src = l[0].from_socket; h = n.node('SeparateColor', mode='HSV', Color=n('Gamma', Color=src, Gamma=1 / 2.2)); near = n.math('MAXIMUM', n.ramp(h.outputs[0], how / 360 + .02, how / 360), n.ramp(h.outputs[0], .93, .95)); k = n.math('MULTIPLY', n.math('MULTIPLY', near, n.ramp(h.outputs[1], .56, .46)), n.ramp(h.outputs[2], .44, .56)); g = n('Gamma', Color=n('CombineColor', mode='HSV', Red=0., Green=.02, Blue=n.math('MULTIPLY', h.outputs[2], 1.06, clamp=True)), Gamma=2.2); t.links.new(n.mix(k, src, g), b.inputs['Base Color'])
def _dyed(o, tint):
    """The same clothes in another colour: how far round the colour wheel, -1 to 1, how strong, how bright. Skin stays white."""
    for s in o.material_slots:
        if not s.material: continue
        k = '%s dyed %.2f %.2f %.2f' % (s.material.name, *tint); m = bpy.data.materials.get(k)
        if not m:
            m = s.material.copy(); m.name = k; t = m.node_tree; b = next((x for x in t.nodes if x.type == 'BSDF_PRINCIPLED'), None); l = b.inputs['Base Color'].links if b else None
            if l: n = Nodes(t); src = l[0].from_socket; h = n.node('SeparateColor', mode='HSV', Color=n('Gamma', Color=src, Gamma=1 / 2.2)); skin = n.math('MULTIPLY', n.ramp(h.outputs[1], .075, .045), n.ramp(h.outputs[2], .50, .62)); d = n('HueSaturation', Hue=.5 + tint[0] / 2, Saturation=tint[1], Value=tint[2], Color=src); t.links.new(n.mix(skin, d, src), b.inputs['Base Color'])
        s.link = 'OBJECT'; s.material = m
def actor(file, height=None, at=(0, 0), face=180., **k): return Actor(file, height, at, face, **k)
def frozen(p, f=1):
    """The shape of an actor on one frame, as a plain object with its underside where it was. For the far part of a crowd: clone() it as often as you like."""
    from kit import dg; F = _film(); st = p.stage; p.bake([f]); old = st.frame_current; st.frame_set(f); out = []
    for o in p.pieces:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg(st)), preserve_all_data_layers=False, depsgraph=dg(st)); me.transform(o.evaluated_get(dg(st)).matrix_world); c = p.spot('hips', f); me.transform(Matrix.Translation((-c.x, -c.y, -p.floor))); out.append(me)
    st.frame_set(old); q = bpy.data.objects.new(p.name + ' still', out[0]); F['col'].objects.link(q)
    for me in out[1:]: x = bpy.data.objects.new(p.name + ' still', me); F['col'].objects.link(x); x.parent = q
    return q
def dismiss(p):
    """Take an actor out again."""
    for o in list(p.col.objects): bpy.data.objects.remove(o)
    bpy.data.collections.remove(p.col); STAGED.remove(p) if p in STAGED else None
def settle(shots):
    """Write every actor's movement down for the frames their place is on screen."""
    for p in STAGED:
        F = sorted({f for s in shots if s.stage == p.stage for f in range(s.start - 3, s.stop + 4)})
        if not F: continue
        if p.feet: p.plant(range(F[0], F[-1] + 1))
        p.bake(F)
def forget(): STAGED.clear(); CARRIED.clear(); _LIB.clear(); _CLIP.clear()
