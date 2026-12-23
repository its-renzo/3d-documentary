"""The film kit. A scene file starts with `from kit import *` and builds everything from here.

World: metres, Z up. Compass from above: north is +Y, east is +X. Angles called face or turn are compass degrees.
Things that stand on something take at=(x, y, z) as the middle of their underside.
Time: 24 frames a second, frame 1 is the first. when('word') is the frame on which the narrator says it."""
import bpy, bmesh, math, os, sys, json, random
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
from surfaces import *
import people
from people import Person, point_of, place, easy, smooth, write
FPS = 24
FILM = dict(stage=None, col=None, shots=[], words=[], root=os.getcwd(), quality='standard', notes=[], sounds=[], labels=[], music=dict(mood='tense'))
V = lambda *a: Vector(a[0] if len(a) == 1 else a)
rad = math.radians
def note(*a): FILM['notes'].append(' '.join(map(str, a))); print('NOTE', *a, flush=True)

# ------------------------------------------------------------------ stages: one per place in the story
def stage(name):
    """Start building a new place. Everything made after this belongs to it, with its own light and air.
    With the name of a place that is already there you go back to it, for example to add its last shot at the end."""
    s = next((x for x in bpy.data.scenes if x.get('place') == name), None)
    if s:
        FILM['stage'] = s; FILM['col'] = s.collection
        if bpy.context.window: bpy.context.window.scene = s
        return s
    s = bpy.data.scenes.new(name); s['place'] = name; FILM['stage'] = s; FILM['col'] = s.collection
    if bpy.context.window: bpy.context.window.scene = s
    s.render.fps = FPS; s.render.engine = 'CYCLES'; s.unit_settings.system = 'METRIC'; s.world = bpy.data.worlds.new(name); s.world.use_nodes = True; sky('black'); return s
def collection(name):
    c = bpy.data.collections.new(name); FILM['stage'].collection.children.link(c); return c
class group:
    """with group('desk'): ... puts everything inside into one named group you can hide per shot."""
    def __init__(s, name): s.c = collection(name)
    def __enter__(s): s.old = FILM['col']; FILM['col'] = s.c; return s.c
    def __exit__(s, *a): FILM['col'] = s.old

# ------------------------------------------------------------------ time
_SAID = set()
def _no_words(w): raise ValueError('There is no narration yet, so nobody says "%s". Make it first with the command voice, or write a plain frame number for now.' % w)
def when(word, nth=1, end=False, plus=0.):
    """Frame on which the narrator says a word or a phrase. plus is in seconds."""
    W = FILM['words']; W or _no_words(word); cl = lambda x: ''.join(c for c in x.lower() if c.isalnum()); q = [cl(x) for x in word.split()]; q = [x for x in q if x]; k = 0
    for i in range(len(W) - len(q) + 1):
        if all(cl(W[i + j]['word']) == q[j] for j in range(len(q))):
            k += 1
            if k == nth: hit = i
    if k > 1 and nth == 1 and (word, k) not in _SAID: _SAID.add((word, k)); print('NOTE  "%s" is said %d times. when() takes the first, at %.1f s. Use nth=2 or a longer phrase for another.' % (word, k, W[hit]['start']), flush=True)
    if k >= nth: return max(1, round((W[hit + len(q) - 1]['end'] if end else W[hit]['start']) * FPS + plus * FPS) + 1)
    raise ValueError('The narrator never says "%s" (time %d). Words: %s' % (word, nth, ' '.join(w['word'] for w in W)))
def seconds(s): return round(s * FPS) + 1
def last(): return FILM['frames']

# ------------------------------------------------------------------ meshes
def box_uv(me):
    """A UV map in metres, projected from the side each face points to."""
    n = len(me.loops)
    if not n: return
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); li = np.empty(n, np.int32); me.loops.foreach_get('vertex_index', li)
    fn = np.empty(len(me.polygons) * 3, np.float32); me.polygons.foreach_get('normal', fn); fn = np.abs(fn.reshape(-1, 3)); lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
    ax = np.repeat(np.argmax(fn * [1, 1, 1.001], 1), lt); p = co[li]; uv = np.where((ax == 0)[:, None], p[:, [1, 2]], np.where((ax == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]]))
    me.uv_layers.new(name='metres').data.foreach_set('uv', uv.astype(np.float32).ravel())
def put(name, verts, faces, m=None, at=(0, 0, 0), turn=0., bevel=0., soft=False, sub=0, tilt=(0, 0), seg=2, face_uv=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in verts], [], [list(map(int, f)) for f in faces]); me.update()
    if face_uv: u = me.uv_layers.new(name='face'); [setattr(u.data[l], 'uv', face_uv[me.loops[l].vertex_index % len(face_uv)]) for l in range(len(me.loops))]
    box_uv(me); return finish(name, me, m, at, turn, bevel, soft, sub, tilt, seg)
def finish(name, me, m, at=(0, 0, 0), turn=0., bevel=0., soft=False, sub=0, tilt=(0, 0), seg=2):
    o = bpy.data.objects.new(name, me); FILM['col'].objects.link(o); o.location = (at[0], at[1], at[2] if len(at) > 2 else 0); o.rotation_euler = (rad(tilt[0]), rad(tilt[1]), -rad(turn))
    if m is not None: [me.materials.append(x) for x in (m if isinstance(m, (list, tuple)) else [m])]
    if bevel: b = o.modifiers.new('edge', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = rad(35); b.harden_normals = False
    if sub: b = o.modifiers.new('smooth', 'SUBSURF'); b.levels = min(sub, 2); b.render_levels = sub; b.use_limit_surface = False      # the exact surface takes four times the memory and looks the same
    if soft or bevel or sub: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.set_sharp_from_angle(angle=rad(38)) if not sub else None
    return o
def box(size, at=(0, 0, 0), m=None, turn=0., bevel=.004, name='box', tilt=(0, 0)):
    w, d, h = size[0] / 2, size[1] / 2, size[2]; v = [(x, y, z) for z in (0, h) for x, y in ((-w, -d), (w, -d), (w, d), (-w, d))]
    return put(name, v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m, at, turn, min(bevel, min(size) * .3), tilt=tilt)
def rod(a, b, r, m=None, r2=None, sides=20, bevel=0., name='rod', cap=True):
    """A cylinder or cone between two points."""
    a, b = V(a), V(b); d = b - a; L = d.length; r2 = r if r2 is None else r2; c = [(math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    v = [(x * r, y * r, 0) for x, y in c] + [(x * r2, y * r2, L) for x, y in c]; f = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)] + ([list(range(sides))[::-1], list(range(sides, 2 * sides))] if cap else [])
    o = put(name, v, f, m, a, 0, bevel, True); o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); return o
def ball(at, r, m=None, squash=(1, 1, 1), name='ball', detail=32):
    """at is the centre."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=detail, v_segments=detail // 2, radius=r); bmesh.ops.scale(bm, vec=squash, verts=bm.verts); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); box_uv(me); return finish(name, me, m, at, soft=True)
def lathe(profile, at=(0, 0, 0), m=None, sides=48, name='turned', sub=0, tilt=(0, 0), turn=0.):
    """Spin a list of (radius, height) points. Bottles, lamps, bells, wheels, columns, bullets."""
    v = []; f = []; n = len(profile)
    for r, z in profile: v += [(max(r, 1e-4) * math.cos(2 * math.pi * i / sides), max(r, 1e-4) * math.sin(2 * math.pi * i / sides), z) for i in range(sides)]
    for j in range(n - 1): f += [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i) for i in range(sides)]
    f += [list(range(sides))[::-1], [(n - 1) * sides + i for i in range(sides)]]; o = put(name, v, f, m, at, turn, 0, True, sub, tilt); return o
def slab(outline, thick, at=(0, 0, 0), m=None, turn=0., bevel=.003, name='slab', upright=False):
    """Push a flat outline [(x, y), ...] up by thick. upright stands it on edge, facing south."""
    n = len(outline); a = sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n)); q = list(outline) if a > 0 else list(outline)[::-1]
    v = [(x, y, 0) for x, y in q] + [(x, y, thick) for x, y in q]
    if upright: v = [(x, -z, y) for x, y, z in v]
    return put(name, v, [list(range(n))[::-1], list(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m, at, turn, bevel)
def chart(west, south, east, north, w):
    """A map of part of the world, w metres wide. Gives back a function: (longitude, latitude) -> (x, y) on that map, x to the right, y up, (0, 0) in the middle."""
    a, b = math.radians((west + east) / 2), math.radians((south + north) / 2); R = math.radians
    def flat(lon, lat):
        q, p = R(lon) - a, R(lat)
        if east - west > 200:      # most of the world
            t = math.asin(.8660254 * math.sin(p)); A = (1.340264, -.081106, .000893, .003796); return 2 * 3 ** .5 * q * math.cos(t) / (3 * (9 * A[3] * t ** 8 + 7 * A[2] * t ** 6 + 3 * A[1] * t ** 2 + A[0])), A[3] * t ** 9 + A[2] * t ** 7 + A[1] * t ** 3 + A[0] * t
        k = math.sqrt(2 / max(.02, 1 + math.sin(b) * math.sin(p) + math.cos(b) * math.cos(p) * math.cos(q))); return k * math.cos(p) * math.sin(q), k * (math.cos(b) * math.sin(p) - math.sin(b) * math.cos(p) * math.cos(q))
    e = [flat(west + (east - west) * i / 40, south + (north - south) * j / 20) for i in range(41) for j in range(21) if i in (0, 20, 40) or j in (0, 20)]; X, Y = [q[0] for q in e], [q[1] for q in e]; s = w / (max(X) - min(X)); cx, cy = (max(X) + min(X)) / 2, (max(Y) + min(Y)) / 2
    return lambda lon, lat: ((flat(lon, lat)[0] - cx) * s, (flat(lon, lat)[1] - cy) * s)
def pipe(points, r, m=None, name='pipe', curve=True, sides=10, close=False):
    """A tube through points: pipes, wires, ropes, railings, bent handles."""
    c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = max(1, sides // 4); c.use_fill_caps = True; c.resolution_u = 10
    s = c.splines.new('NURBS' if curve and len(points) > 2 else 'POLY'); s.points.add(len(points) - 1); [setattr(s.points[i], 'co', (*V(p), 1)) for i, p in enumerate(points)]; s.use_cyclic_u = close
    if s.type == 'NURBS': s.order_u = min(4, len(points)); s.use_endpoint_u = not close
    t = bpy.data.objects.new(name, c); FILM['stage'].collection.objects.link(t); FILM['stage'].view_layers[0].update(); me = bpy.data.meshes.new_from_object(t.evaluated_get(dg())); bpy.data.objects.remove(t); me.uv_layers.new(name='metres') if not me.uv_layers else None; box_uv(me) if 'metres' not in me.uv_layers else None
    return finish(name, me, m, soft=True)
def dg(st=None):
    st = st or FILM['stage']
    with bpy.context.temp_override(scene=st, view_layer=st.view_layers[0]): return bpy.context.evaluated_depsgraph_get()
def loft(sections, m=None, name='loft', at=(0, 0, 0), turn=0., sub=1, cap=True, closed=True):
    """Skin a row of outlines, each a list of the same number of (x, y, z) points. Hulls, car bodies, noses."""
    n = len(sections[0]); v = [p for s in sections for p in s]; k = n if closed else n - 1
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(sections) - 1) for i in range(k)] + ([list(range(n))[::-1], [(len(sections) - 1) * n + i for i in range(n)]] if cap else []); return put(name, v, f, m, at, turn, 0, True, sub)
def sheet(w, h, at=(0, 0, 0), m=None, turn=0., flat=False, name='sheet', bend=0., tilt=(0, 0)):
    """A thin rectangle: paper, picture, screen, sign. Upright and facing the way turn points, or flat on a surface."""
    nx = 12 if bend else 1; v = []; uv = []
    for j in (0, 1):
        for i in range(nx + 1): u = i / nx; x = (u - .5) * w; z = bend * (2 * u - 1) ** 2; v.append((x, (j - .5) * h, z) if flat else (-x, z, j * h)); uv.append((u, j))
    f = [(i, i + 1, nx + 2 + i, nx + 1 + i) for i in range(nx)]
    if not flat: f = [t[::-1] for t in f]
    return put(name, v, f, m, at, turn, 0, bool(bend), 0, tilt, face_uv=uv)
FONTS = {}
def words(text, at=(0, 0, 0), size=.1, m=None, turn=180., depth=.002, flat=False, font=None, align='CENTER', name='words', spacing=1., line=1.):
    """Real lettering on a real thing. size is the height of a capital. Upright letters face the way turn points."""
    c = bpy.data.curves.new(name, 'FONT'); c.body = text; c.size = size * 1.42; c.extrude = depth / 2; c.align_x = align; c.align_y = 'CENTER'; c.space_character = spacing; c.space_line = line
    if font: c.font = FONTS.get(font) or FONTS.setdefault(font, bpy.data.fonts.load(font))
    t = bpy.data.objects.new(name, c); FILM['stage'].collection.objects.link(t); FILM['stage'].view_layers[0].update(); me = bpy.data.meshes.new_from_object(t.evaluated_get(dg())); bpy.data.objects.remove(t)
    if not flat: me.transform(Matrix.Rotation(math.pi / 2, 4, 'X')); me.transform(Matrix.Rotation(math.pi, 4, 'Z')); me.transform(Matrix.Rotation(math.pi, 4, 'Z'))
    [me.uv_layers.remove(me.uv_layers[0]) for _ in range(len(me.uv_layers))]; box_uv(me); return finish(name, me, m, at, turn - 180)
def clone(o, at=None, turn=None, size=1.):
    """Another copy, with everything attached to it, that shares the same shapes, so a hundred cost no more than one."""
    c = o.copy(); FILM['col'].objects.link(c); c.animation_data_clear()
    for x in o.children: y = clone(x); y.parent = c; y.matrix_parent_inverse = x.matrix_parent_inverse.copy(); y.matrix_basis = x.matrix_basis.copy()
    if at is not None: c.location = (at[0], at[1], at[2] if len(at) > 2 else 0)
    if turn is not None: c.rotation_euler = (o.rotation_euler.x, o.rotation_euler.y, -rad(turn))
    c.scale = [s * size for s in o.scale]; return c
def scatter(things, n, area, seed=1, on=None, size=(.8, 1.2), avoid=(), lie=False):
    """Copies spread over area=(x0, y0, x1, y1), resting on object `on` or the ground. avoid is a list of (x, y, radius)."""
    R = random.Random(seed); things = things if isinstance(things, (list, tuple)) else [things]; tree = bvh(on) if on else None; out = []
    for _ in range(n * 6):
        if len(out) >= n: break
        x, y = R.uniform(area[0], area[2]), R.uniform(area[1], area[3])
        if any(math.hypot(x - a, y - b) < r for a, b, r in avoid): continue
        z = 0.
        if tree: h = tree.ray_cast(V(x, y, 500), V(0, 0, -1)); 
        if tree and h[0] is None: continue
        if tree: z = h[0].z
        out.append(clone(R.choice(things), (x, y, z), R.uniform(0, 360), R.uniform(*size)))
    return out
def attach(child, parent):
    """child keeps its place now and moves with parent from here on."""
    m = place(child); free = child.parent is None; e = child.rotation_euler.copy(); child.parent = parent; child.matrix_parent_inverse = place(parent).inverted()
    if not free:      # one that had no parent keeps its own three angles, or spin() would turn it the wrong way
        child.matrix_basis = m
        if child.rotation_mode == 'XYZ': child.rotation_euler = m.to_3x3().normalized().to_euler('XYZ', e)
    return child
def world_mesh(objs, f=None):
    """Every triangle of some objects in world space, with modifiers."""
    vs, ts = [], []; k = 0; objs = objs if isinstance(objs, (list, tuple, set)) else [objs]; g = dg()
    for o in objs:
        if o.type != 'MESH': continue
        me = o.evaluated_get(g).to_mesh(); me.calc_loop_triangles(); n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t)
        M = np.array(o.evaluated_get(g).matrix_world if f is None else place(o, f)); vs.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]); ts.append(t.reshape(-1, 3) + k); k += n; o.evaluated_get(g).to_mesh_clear()
    return (np.concatenate(vs), np.concatenate(ts)) if vs else (np.zeros((0, 3)), np.zeros((0, 3), int))
def bvh(objs):
    v, t = world_mesh(objs); return BVHTree.FromPolygons(v.tolist(), t.tolist())
def bounds(objs, f=None):
    v, _ = world_mesh(objs, f); return V(v.min(0)), V(v.max(0))
def drape(w, d, at, m, over=(), thick=.006, cells=70, frames=60, stiff=5., name='cloth', turn=0., pin=None, floor=0.):
    """Drop a piece of cloth on things and keep the folds. Blankets, tablecloths, dust sheets, curtains and flags with pin.
    pin says which points are held, from their place on the flat cloth: pin=lambda p: p.y > .4"""
    import hashlib
    hit = [x for o in over for x in ([o] + list(o.children_recursive)) if x.type == 'MESH']; v, t = world_mesh(hit) if hit else (np.zeros((0, 3)), np.zeros((0, 3), int)); key = hashlib.sha1(repr((w, d, tuple(at), cells, frames, stiff, turn, floor, bool(pin), v.shape)).encode() + v.round(3).tobytes()).hexdigest()[:14]; keep = os.path.join(FILM['root'], 'work', 'cloth ' + key + '.npz')
    ny = max(4, int(cells * d / w)); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=cells, y_segments=ny, size=.5); bmesh.ops.scale(bm, vec=(w, d, 1), verts=bm.verts); R = random.Random(3)
    for q in bm.verts: q.co.z += R.uniform(-.002, .002)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if os.path.isfile(keep): me.vertices.foreach_set('co', np.load(keep)['co'].ravel())
    else:
        o = finish(name, me.copy(), None, at, turn); s = FILM['stage']; old = s.frame_current; fl = put('tmp', [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], None, (at[0], at[1], floor)); tmp = [fl]
        if len(t): tmp.append(put('tmp', v, t))
        if len(t) > 30000:      # a rough copy catches the cloth just as well, and a finely folded one takes minutes
            q = tmp[-1]; q.modifiers.new('less', 'DECIMATE').ratio = 20000 / len(t); less = bpy.data.meshes.new_from_object(q.evaluated_get(dg())); q.modifiers.clear(); q.data = less
        for q in tmp: q.modifiers.new('hit', 'COLLISION'); q.collision.thickness_outer = .010; q.collision.cloth_friction = 40
        c = o.modifiers.new('cloth', 'CLOTH'); q = c.settings; q.quality = 7; q.mass = .35; q.tension_stiffness = q.compression_stiffness = 14; q.shear_stiffness = 6; q.bending_stiffness = stiff; q.air_damping = 2.; c.collision_settings.use_self_collision = True; c.collision_settings.distance_min = .006; c.collision_settings.self_distance_min = .005
        if pin: g = o.vertex_groups.new(name='pin'); g.add([x.index for x in o.data.vertices if pin(x.co)], 1., 'REPLACE'); q.vertex_group_mass = 'pin'
        c.point_cache.frame_start = 1; c.point_cache.frame_end = frames
        for f in range(1, frames + 1): s.frame_set(f)
        e = o.evaluated_get(dg()).to_mesh(); co = np.empty(len(e.vertices) * 3, np.float32); e.vertices.foreach_get('co', co); o.evaluated_get(dg()).to_mesh_clear(); [bpy.data.objects.remove(x) for x in (o, *tmp)]; s.frame_set(old); os.makedirs(os.path.dirname(keep), exist_ok=True); np.savez_compressed(keep, co=co); me.vertices.foreach_set('co', co)
    me.update(); box_uv(me); o = finish(name, me, m, at, turn, soft=True); k = o.modifiers.new('thick', 'SOLIDIFY'); k.thickness = thick; k.offset = 1; k = o.modifiers.new('smooth', 'SUBSURF'); k.levels = k.render_levels = 1; k.use_limit_surface = False; return o
def fur(o, m, n=9000, length=.03, where=None, comb=None, lift=.4, thick=.0002, messy=.25, seed=1, name='strands', points=6):
    """Real strands growing out of something: hair, fur, a rug, a brush, short grass near the camera. It moves with the thing.
    where(p, normal) says how thick it grows there, 0 to 1. comb(p, normal) says which way it lies. Both get points in the thing's own space."""
    e = o.evaluated_get(dg()); me = e.to_mesh(); me.calc_loop_triangles(); V0 = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V0); V0 = V0.reshape(-1, 3); T = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', T); T = T.reshape(-1, 3); N = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('normal', N); N = N.reshape(-1, 3); e.to_mesh_clear()
    A, B, C = V0[T[:, 0]], V0[T[:, 1]], V0[T[:, 2]]; ar = np.linalg.norm(np.cross(B - A, C - A), axis=1); mid = (A + B + C) / 3; nm = N[T].mean(1); nm /= np.linalg.norm(nm, axis=1)[:, None] + 1e-9
    if where: ar = ar * np.array([max(0., float(where(V(p), V(q)))) for p, q in zip(mid, nm)])
    g = np.random.default_rng(seed); i = g.choice(len(T), n, p=ar / ar.sum()); u, v = g.random((2, n)); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]; P = A[i] + (B[i] - A[i]) * u[:, None] + (C[i] - A[i]) * v[:, None]; D = nm[i]
    W = np.array([tuple(comb(V(p), V(q))) for p, q in zip(P, D)], np.float32) if comb else np.tile(np.float32([0, 0, -1]), (n, 1)); W -= D * (W * D).sum(1)[:, None]; W /= np.linalg.norm(W, axis=1)[:, None] + 1e-6; W += g.normal(size=W.shape) * messy * .5; L = length * g.uniform(.7, 1.15, n)[:, None] / (points - 1); Q = np.empty((n, points, 3), np.float32); Q[:, 0] = P - D * .0008; d = D * lift + W * (1 - lift); wob = g.normal(size=W.shape) * messy
    for k in range(1, points): t = k / (points - 1); d = d + W * .35 * (1 - lift) - D * .10 * t + wob * .22 * math.sin(k * 1.7); d /= np.linalg.norm(d, axis=1)[:, None]; Q[:, k] = Q[:, k - 1] + d * L
    h = bpy.data.hair_curves.new(name); h.add_curves([points] * n); h.position_data.foreach_set('vector', Q.ravel()); h.points.foreach_set('radius', np.tile(thick * (1 - .85 * np.linspace(0, 1, points) ** 1.6), n).astype(np.float32)); h.materials.append(m); c = bpy.data.objects.new(name, h); FILM['col'].objects.link(c); c.parent = o; return c

# ------------------------------------------------------------------ light and air
SKY = dict(black=('#000000', '#000000', 0), night=('#0c1626', '#1c2c40', .22), dusk=('#1c2a4a', '#c9764a', .55), dawn=('#4b6484', '#e0b184', .7), day=('#4f86c6', '#c7d8e6', 1.), overcast=('#8f9aa2', '#b9c0c4', .9), storm=('#2c3438', '#59646a', .5), space=('#000000', '#000000', .0))
def sky(kind='day', power=1., stars=None, clouds=None, turn=0.):
    """The air above everything: black, night, dusk, dawn, day, overcast, storm, space. dusk and dawn glow towards turn."""
    top, low, p = SKY[kind]; w = FILM['stage'].world; t = w.node_tree; t.nodes.clear(); n = Nodes(t); co = n('TexCoord', 0); sp = n.node('SeparateXYZ', Vector=co); h = sp.outputs[2]
    up = n.ramp(h, -.02, .55 if kind in ('dusk', 'dawn') else .4); a = rad(turn)
    if kind in ('dusk', 'dawn'): side = n.math('ADD', n.math('MULTIPLY', sp.outputs[0], math.sin(a)), n.math('MULTIPLY', sp.outputs[1], math.cos(a))); up = n.math('ADD', up, n.ramp(side, 1., -.6, 0, .75), clamp=True)
    c = n.mix(up, rgb(low), rgb(top)); cl = clouds if clouds is not None else {'overcast': .8, 'storm': 1., 'dusk': .5, 'dawn': .4, 'day': .45, 'night': .3}.get(kind, 0)
    if cl:
        pr = n('VectorMath', operation='DIVIDE', I0=co, I1=n('CombineXYZ', X=n.math('MAXIMUM', h, .06), Y=n.math('MAXIMUM', h, .06), Z=1.)); cn = n.noise(pr, .75, 9, .62, Distortion=.4); k = n.math('MULTIPLY', n.ramp(cn, .46, .78), n.ramp(h, .02, .22)); lit = {'night': '#2a3a50', 'dusk': '#e08a5c', 'dawn': '#f0d0b0', 'day': '#f4f6f8', 'overcast': '#d2d6d8', 'storm': '#7b868c'}.get(kind, '#ffffff'); c = n.mix(n.math('MULTIPLY', k, cl), c, rgb(lit))
    if stars or (stars is None and kind in ('night', 'space')):
        v = n('TexVoronoi', 0, Vector=co, Scale=170.); cn = n.node('TexVoronoi', Vector=co, Scale=170.); st = n.math('MULTIPLY', n.ramp(v, .045, .0), n.math('POWER', n('SeparateColor', 0, Color=cn.outputs[1]), 6.)); g = n('Emission', Color=(.85, .92, 1, 1), Strength=n.math('MULTIPLY', st, (26. if kind == 'space' else 5.) * (stars or 1.)))
    else: g = None
    out = n('Background', Color=c, Strength=p * power)
    if g is not None: out = n('AddShader', I0=out, I1=n('MixShader', I0=n('LightPath', 0), I1=n('Background', Color=(0, 0, 0, 1)), I2=g))
    n.node('OutputWorld', Surface=out); return w
def _light(name, typ, at, look, color, power, **k):
    l = bpy.data.lights.new(name, typ); l.color = rgb(color)[:3]; l.energy = power; o = bpy.data.objects.new(name, l); FILM['col'].objects.link(o); o.location = V(at)
    if look is not None: o.rotation_euler = (V(point_of(look)) - V(at)).to_track_quat('-Z', 'Y').to_euler()
    for a, b in k.items(): setattr(l, a, b)
    return o
def sun(turn=140, height=35, color='#fff1dc', power=3., soft=1.5, name='sun'):
    """Light from the compass direction turn, height degrees above the horizon. Moonlight: color '#9db8e0', power .15."""
    a, h = rad(turn), rad(height); d = V(math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h)); return _light(name, 'SUN', d * 40, (0, 0, 0), color, power, angle=rad(soft))
def soft(at, look, size=1.5, color='#ffffff', power=60., name='soft light', tall=None, seen=False):
    """A big soft source, like light from a window or a studio box. Never visible itself."""
    o = _light(name, 'AREA', at, look, color, power, size=size)
    if tall: o.data.shape = 'RECTANGLE'; o.data.size_y = tall
    o.visible_camera = seen; o.visible_glossy = True; return o
def spot(at, look, angle=40, color='#ffe2b8', power=200., edge=.4, r=.04, name='spot'): return _light(name, 'SPOT', at, look, color, power, spot_size=rad(angle), spot_blend=edge, shadow_soft_size=r)
def bulb(at, color='#ffcf96', power=40., r=.04, name='bulb', seen=False): o = _light(name, 'POINT', at, None, color, power, shadow_soft_size=r); o.visible_camera = seen; return o
def haze(density=.02, size=(60, 60, 12), at=(0, 0, 0), color='#ffffff', name='haze', spread=.35):
    """Air you can see light in. .01 is a clear room, .03 smoky, .08 fog. Costs render time, so use it where a beam matters."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); n.node('OutputMaterial', Volume=n('VolumeScatter', Color=rgb(color), Density=density, Anisotropy=spread)); o = box(size, at, m, bevel=0, name=name); o.visible_shadow = False; o['air'] = 1; return o
def far(color='#0b1420', start=20., depth=80., strength=1.):
    """Distance fades into this colour. Free to render, good for exteriors."""
    FILM['stage']['far'] = [*rgb(color)[:3], start, depth, strength]

# ------------------------------------------------------------------ movement
def move(o, keys, ease='smooth', path=None):
    """move(box, {30: (0, 0, 1), 60: (2, 0, 1)}). ease: smooth, line, fall (speeds up), stop (slows down)."""
    return _anim(o, 'location', {f: tuple(V(v)) for f, v in keys.items()}, ease)
def spin(o, keys, axis='z', ease='smooth'):
    """Turn an object to angles in degrees at frames: spin(door, {10: 0, 40: 85}). z is compass turn.
    For a sun or moon it is the compass direction the light comes from, so hours can pass: spin(moon, {1: 250, 90: 290}, ease='line')."""
    i = 'xyz'.index(axis); base = list(o.rotation_euler); far_off = 180 if i == 2 and o.type == 'LIGHT' and o.data.type == 'SUN' else 0
    return _anim(o, 'rotation_euler', {f: tuple((rad(far_off + a * (-1 if i == 2 else 1)) if j == i else base[j]) for j in range(3)) for f, a in keys.items()}, ease)
def grow(o, keys, ease='smooth'): return _anim(o, 'scale', {f: tuple([v] * 3 if isinstance(v, (int, float)) else v) for f, v in keys.items()}, ease)
def _anim(o, path, keys, ease):
    E = dict(smooth=smooth, line=lambda t: t, fall=lambda t: t * t, stop=lambda t: 1 - (1 - t) ** 2, snap=lambda t: 0. if t < 1 else 1.)[ease]; ks = sorted(keys); fs = list(range(int(ks[0]), int(ks[-1]) + 1)) if len(ks) > 1 else [int(ks[0])]; vals = []
    for f in fs:
        j = max(i for i, k in enumerate(ks) if k <= f); a = keys[ks[j]]; b = keys[ks[min(j + 1, len(ks) - 1)]]; t = 0 if j == len(ks) - 1 else E((f - ks[j]) / (ks[j + 1] - ks[j])); vals.append([x + (y - x) * t for x, y in zip(a, b)])
    if path == 'rotation_euler': o.rotation_mode = 'XYZ'
    write(o, fs, {(path, i): [v[i] for v in vals] for i in range(3)}, keep=True); setattr(o, path, vals[0]); return o
def drop(o, start, to, bounce=.22, spin_by=(0, 0, 0), g=9.81):
    """Let go of something at frame start: it falls to `to`, bounces a little and settles. Returns the landing frame."""
    m0 = people.where(o, start); a = m0.to_translation(); b = V(to); h = max(.001, a.z - b.z); T = math.sqrt(2 * h / g); n = max(1, round(T * FPS)); K = {}; r0 = list(m0.to_euler('XYZ')); o.rotation_mode = 'XYZ'
    fs = []; ps = []; t0 = 0; v = 0; hop = h * bounce ** 2
    for i in range(n + 1): u = i / n; fs.append(start + i); ps.append(V(a.x + (b.x - a.x) * u, a.y + (b.y - a.y) * u, a.z - h * u * u))
    f = start + n
    while hop > .003:
        k = max(2, round(2 * math.sqrt(2 * hop / g) * FPS))
        for i in range(1, k + 1): u = i / k; fs.append(f + i); ps.append(V(b.x, b.y, b.z + 4 * hop * u * (1 - u)))
        f += k; hop *= bounce
    m = len(fs); write(o, fs, {('location', i): [p[i] for p in ps] for i in range(3)} | {('rotation_euler', i): [r0[i] + rad(spin_by[i]) * easy(min(1, (q - start) / max(1, m - 1))) for q in fs] for i in range(3)}, keep=True); return start + n
def fade(light, keys, ease='smooth'):
    """Change a lamp's power over time: fade(lamp, {100: 60, 104: 0})."""
    d = light.data if hasattr(light, 'data') else light; d.animation_data_create(); ks = sorted(keys)
    for f in range(int(ks[0]), int(ks[-1]) + 1):
        j = max(i for i, k in enumerate(ks) if k <= f); b = min(j + 1, len(ks) - 1); t = 0 if b == j else (f - ks[j]) / (ks[b] - ks[j]); d.energy = keys[ks[j]] + (keys[ks[b]] - keys[ks[j]]) * (easy(t) if ease == 'smooth' else t if ease == 'line' else float(t >= 1)); d.keyframe_insert('energy', frame=f)
    return light
def flash(m, keys):
    """Change how bright a glow material is over time: flash(tube, {1: 0, 30: 9})."""
    e = next(n for n in m.node_tree.nodes if n.type in ('EMISSION', 'BSDF_PRINCIPLED')); s = e.inputs['Strength' if e.type == 'EMISSION' else 'Emission Strength']
    for f, v in sorted(keys.items()): s.default_value = v; s.keyframe_insert('default_value', frame=f)
    return m
def appear(objs, f, gone=None):
    """Objects exist from frame f, and are gone from frame `gone`."""
    for o in objs if isinstance(objs, (list, tuple)) else [objs]:
        for x in [o] + list(o.children_recursive):
            x.hide_render = True; x.keyframe_insert('hide_render', frame=max(0, f - 1)); x.hide_render = False; x.keyframe_insert('hide_render', frame=f)
            if gone: x.hide_render = True; x.keyframe_insert('hide_render', frame=gone)

# ------------------------------------------------------------------ camera and shots
class Shot: pass
def shot(name, start, at, look, to=None, look_to=None, lens=50, f=2.8, focus=None, focus_to=None, hide=(), light=0., roll=0., drift=.35, ease='glide', via=(), lens_to=None):
    """One camera set-up in the current stage. It runs until the next shot starts.

    at and look are where the camera stands and what it looks at, to and look_to where they end up.
    via are places the camera passes on the way, for a long curved move. lens in mm (24 wide, 50 natural, 85 close), lens_to where it ends. f is the blur: 1.8 a lot, 8 almost none. light brightens (+1 doubles).
    hide leaves objects or groups out of this shot only, for example the wall the camera stands behind."""
    s = Shot(); s.name = name; s.start = int(start); s.stage = FILM['stage']; s.at = V(at); s.to = V(to) if to is not None else None; s.look = look; s.look_to = look_to; s.lens = lens; s.f = f; s.focus = focus; s.focus_to = focus_to; s.hide = list(hide) if isinstance(hide, (list, tuple)) else [hide]; s.light = light; s.roll = roll; s.drift = drift; s.ease = ease; s.via = [V(q) for q in via]; s.lens_to = lens_to
    c = bpy.data.cameras.new(name); o = bpy.data.objects.new(name, c); s.stage.collection.objects.link(o); s.cam = o; c.sensor_width = 36; c.clip_start = .01; c.clip_end = 4000; FILM['shots'].append(s); return s
def aim(target, side=0, up=8, fill=.6, lens=60, part=None, shift=(0, 0), f=None, wide=False):
    """Work out where to stand so the target fills this much of the picture's height (or width with wide=True).
    side is the compass direction the camera looks from, up its angle above the target. Use as shot(name, start, **aim(...))."""
    if isinstance(target, Person):
        g = f or 1; M = target.solve(g); R, o = target.root(g); w = lambda p: o + R @ (V(p) * target.scale); hd = w(M['head'][0] @ (target.J['head'] + V(0, -.02, .06)) + M['head'][1]); ft = min((w(M['foot.' + q][0] @ target.J['foot.' + q] + M['foot.' + q][1]) for q in 'LR'), key=lambda p: p.z); hp = w(M['pelvis'][0] @ target.J['pelvis'] + M['pelvis'][1]); ch = w(M['chest'][0] @ (target.J['neck'] + V(0, 0, -.12)) + M['chest'][1])
        c, h = {'full': ((hd + ft) / 2 + V(0, 0, .03), (hd - ft).length + .34), 'waist': ((hd * .62 + hp * .38), (hd - hp).length + .30), 'bust': (hd * .72 + ch * .28, .62 * target.scale), 'face': (hd, .34 * target.scale), 'hands': (w(M['at.R']['palm']).lerp(w(M['at.L']['palm']), .5), .45)}[part or 'full']
    elif isinstance(target, models.Actor):
        g = f or 1; at = lambda q: target.spot(q, g); hd, hp, ch = at('head'), at('hips'), at('chest'); ft = min((at('foot.L'), at('foot.R')), key=lambda p: p.z); k = target.k * target.B['high'] / 1.8
        c, h = {'full': ((hd + ft) / 2 + V(0, 0, .03), (hd - ft).length + .34), 'waist': ((hd * .62 + hp * .38), (hd - hp).length + .30), 'bust': (hd * .72 + ch * .28, .62 * k), 'face': (hd, .34 * k), 'hands': (at('hand.R').lerp(at('hand.L'), .5), .45)}[part or 'full']
    elif hasattr(target, '__len__') and not isinstance(target[0] if len(target) else 0, (int, float)) or hasattr(target, 'matrix_world'): a, b = bounds(target, f); c = (a + b) / 2; d = b - a; h = d.z if not wide else max(d.x, d.y); h = max(h, .35 * max(d.x, d.y) if not wide else .35 * d.z)
    else: c = V(target); h = 1.
    sens = 36 if wide else 36 * 9 / 16; D = h / fill * lens / sens; a, e = rad(side), rad(up); cam = c + V(math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)) * D; right = V(math.cos(a), -math.sin(a), 0) * -1; q = c + right * (shift[0] * h) + V(0, 0, shift[1] * h); return dict(at=tuple(cam), look=tuple(q), lens=lens)
def _glide(t):   # already moving at the cut, still moving at the next one
    return .5 * t + .5 * (t * t * (3 - 2 * t))
def _along(P, t):
    """A point on a smooth curve through some places, t of the way along by length."""
    Q = [P[0] * 2 - P[1]] + list(P) + [P[-1] * 2 - P[-2]]; out = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]): out += [.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3) for u in (i / 40 for i in range(40))]
    out.append(V(P[-1])); L = [0.]
    for a, b in zip(out, out[1:]): L.append(L[-1] + (b - a).length)
    x = t * L[-1]; i = next((i for i in range(len(L) - 1) if L[i + 1] >= x), len(L) - 2); return out[i].lerp(out[i + 1], (x - L[i]) / max(1e-9, L[i + 1] - L[i]))
def camera_at(s, f):
    """Camera position, target and focus distance on a frame."""
    n = max(1, s.stop - s.start); t = max(0., min(1., (f - s.start) / n)); e = {'glide': _glide, 'line': lambda x: x, 'smooth': smooth, 'stop': lambda x: 1 - (1 - x) ** 3}[s.ease](t); p = _along([s.at] + s.via + [s.to], e) if s.to is not None and s.via else s.at.lerp(s.to, e) if s.to is not None else s.at.copy()
    look = lambda x: V(point_of(x, f)); q = look(s.look)
    if s.look_to is not None: q = q.lerp(look(s.look_to), e)
    T = f / FPS + len(s.name) * 3.1; k = s.drift * (q - p).length * .0030; w = lambda a, b: math.sin(T * a + b) * .6 + math.sin(T * a * 2.3 + b * 2) * .4
    p += V(w(.71, 0), w(.63, 2), w(.55, 4)) * k * .7; q += V(w(.83, 1), w(.77, 3), w(.69, 5)) * k; fo = look(s.focus) if s.focus is not None else q
    if s.focus_to is not None: fo = fo.lerp(look(s.focus_to), smooth(t))
    d = (q - p).normalized(); return p, q, max(.05, (fo - p).dot(d))
def _take_out_panes(o, done={}):
    me = o.data; k = me.name; ok = done.get(k)
    try: ok and [x.name for x in ok]
    except ReferenceError: ok = None
    if not ok:
        is_pane = [bool(m and m.get('pane')) for m in me.materials]; parts = []
        for want in (False, True):
            c = me.copy(); b = bmesh.new(); b.from_mesh(c); bmesh.ops.delete(b, geom=[f for f in b.faces if is_pane[min(f.material_index, len(is_pane) - 1)] != want], context='FACES'); b.to_mesh(c); b.free(); parts.append(c)
        m = next(m for m, p in zip(me.materials, is_pane) if p); parts[1].materials.clear(); parts[1].materials.append(m); parts[1].polygons.foreach_set('material_index', [0] * len(parts[1].polygons)); g = next(m for m, p in zip(me.materials, is_pane) if not p)
        for i, p in enumerate(is_pane):
            if p: parts[0].materials[i] = g
        ok = done[k] = parts
    n = o.copy(); n.data = ok[1]; n.name = o.name + ' panes'; [c.objects.link(n) for c in o.users_collection]; o.data = ok[0]
def _named(s, n):
    """Groups, people and things of a shot's own place by their name. Blender adds .001 to a name that was taken."""
    C = list(s.stage.collection.children_recursive); same = lambda x: x.name == n or x.name[:-4] == n and x.name[-4] == '.' and x.name[-3:].isdigit(); L = [c for c in C if same(c)] or [o for o in s.stage.objects if same(o)]
    if not L:
        import difflib; near = difflib.get_close_matches(n, sorted({x.name for x in [*C, *s.stage.objects]}), 3, .6)
        raise ValueError("Shot '%s' hides '%s', but nothing in that place is called that. %s" % (s.name, n, 'Did you mean %s?' % ' or '.join("'%s'" % q for q in near) if near else 'The groups there are: %s' % (', '.join(sorted(c.name for c in C)) or 'none')))
    return L
def lay_out():
    """Fix every shot's length, once all shots are known."""
    S = sorted(FILM['shots'], key=lambda s: s.start); FILM['shots'][:] = S
    for a, b in zip(S, S[1:]): a.stop = b.start - 1
    if S: S[-1].stop = FILM['frames']; S[0].start = 1
    for s in S: s.hide = [y for x in s.hide for y in (_named(s, x) if isinstance(x, str) else [x])]
    people.settle(FILM['frames']); models.settle(S)
    for st in {s.stage for s in S}:      # drops and flakes that fall right in front of the lens would be big white stripes
        W = [o for o in st.objects if o.type == 'MESH' and o.name.split('.')[0] in ('rain', 'snow')]; C = np.array([tuple(camera_at(s, f)[0]) for s in S if s.stage == st for f in range(s.start, s.stop + 1, 4)]) if W else None
        for o in W:
            b = bmesh.new(); b.from_mesh(o.data); X = np.array([tuple(f.calc_center_median()) for f in b.faces]) + np.array(o.location) * [1, 1, 0]; near = np.min(np.linalg.norm(X[:, None, :2] - C[None, ::max(1, len(C) // 40), :2], axis=2), 1) < 1.3; F = list(b.faces); bmesh.ops.delete(b, geom=[f for f, n in zip(F, near) if n], context='FACES'); b.to_mesh(o.data); b.free()
    for st in {s.stage for s in S}:      # a window whose glass and frame are one object: the glass comes off, so the frame can be lit
        for o in [o for o in st.objects if o.type == 'MESH' and len(o.data.materials) > 1 and any(m and m.get('pane') for m in o.data.materials)]: _take_out_panes(o)
    for st in {s.stage for s in S}:      # lamps that only exist to light the picture must not be seen mirrored in a window
        panes = [o for o in st.objects if o.type == 'MESH' and any(m and m.get('pane') for m in o.data.materials)]; lamps = [o for o in st.objects if o.type == 'LIGHT' and o.data.type == 'AREA' and not o.visible_camera]
        if not panes or not lamps: continue
        c = bpy.data.collections.new('panes ' + st.name); [c.objects.link(o) for o in panes]
        for x in c.collection_objects: x.light_linking.link_state = 'EXCLUDE'
        for o in lamps: o.light_linking.receiver_collection = c
    return S
def aim_camera(s, f):
    p, q, d = camera_at(s, f); o = s.cam; o.location = p; r = (q - p).to_track_quat('-Z', 'Y'); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = r @ Euler((0, 0, rad(s.roll))).to_quaternion(); face_puffs(s.stage, r); c = o.data; c.lens = s.lens if s.lens_to is None else s.lens + (s.lens_to - s.lens) * smooth(max(0., min(1., (f - s.start) / max(1, s.stop - s.start)))); c.dof.use_dof = s.f < 20; c.dof.aperture_fstop = s.f; c.dof.aperture_blades = 9; c.dof.focus_distance = d; return p, r, d
def face_puffs(st, r):
    for o in st.objects:
        if 'puff' in o: o.rotation_quaternion = r @ Euler((-math.pi / 2, 0, 0)).to_quaternion() @ Euler((0, o['turn'], 0)).to_quaternion() @ Euler((0, 0, math.pi)).to_quaternion()
def bake_camera(s, frames):
    P, R, D, Z = [], [], [], []
    for f in frames:
        p, r, d = aim_camera(s, f); r = s.cam.rotation_quaternion.copy(); Z.append(s.cam.data.lens)
        if R and r.dot(R[-1]) < 0: r = -r
        P.append(p); R.append(r); D.append(d)
    write(s.cam, list(frames), {('location', i): [p[i] for p in P] for i in range(3)} | {('rotation_quaternion', i): [r[i] for r in R] for i in range(4)}); c = s.cam.data; c.animation_data_clear()
    for f, d, z in zip(frames, D, Z):
        c.dof.focus_distance = d; c.dof.keyframe_insert('focus_distance', frame=f)
        if s.lens_to is not None: c.lens = z; c.keyframe_insert('lens', frame=f)
def sound(kind, f, at=None, db=0., surface=None, length=None, always=False):
    """A sound effect on a frame, as loud as it would be from where the camera stands if you give at.
    step, door, cell door, click, switch, thud, tap, metal, glass, paper, cloth, splash, shot, bell, phone, beep, alarm, tick, keys,
    spark, whoosh, creak, engine, horn, typing, heartbeat, breath, drip, explosion, camera. Footsteps of walk() are added by themselves."""
    FILM['sounds'].append(dict(kind=kind, frame=int(f), at=at, db=db, surface=surface, length=length, always=always, stage=FILM['stage']))
def place_sound(kind, level=0., surface=None, start=1):
    """How this place sounds: room, hall, office, night, wind, rain, storm, sea, harbour, city, crowd, forest, fire, engine, train, plane, space,
    underground, none. surface is what shoes meet: hard, wood, snow, sand, grass, earth.
    start is from which shot on, when a place sounds different later: a plane that has landed."""
    s = FILM['stage']; s['sounds'] = json.dumps(sorted([x for x in json.loads(s.get('sounds', '[]')) if x[0] != int(start)] + [[int(start), kind, level]]))
    if surface: s['surface'] = surface
def mood(level):
    """How bright this place is on screen: night, dark, dim, mid, bright."""
    FILM['stage']['mood'] = level
def grade(look='muted', amount=1.):
    """The colour of the finished picture in this place: muted (less colour, greenish darks, like the big documentary channels), warm, cold, none."""
    sat, lo, hi = dict(muted=(.66, (.0010, .0026, .0022), (.97, 1.02, .93)), warm=(.80, (.0024, .0014, .0006), (1.07, 1.0, .86)), cold=(.62, (.0006, .0020, .0034), (.90, 1.0, 1.08)), none=(1., (0, 0, 0), (1, 1, 1)))[look]; q = lambda a, b: b + (a - b) * amount
    FILM['stage']['grade'] = [q(sat, 1.), *[q(x, 0.) for x in lo], *[q(x, 1.) for x in hi]]
def label(text, start, stop=None, place='low left'):
    """Small lettering on the picture, for a date and a place: label('Alcatraz, 1962', when('Alcatraz'))."""
    FILM['labels'].append((text, int(start), int(stop or start + 3 * FPS), place))
def music(kind='tense', turn=None, level=0., start=1, stop=None):
    """tense, sad, wonder, warm or none. turn is the frame where the story turns: the music holds its breath before it and lands on it."""
    FILM['music'] = dict(mood=kind, turn=turn, level=level, till=stop); FILM['music']['from'] = start
from props import *
import models
from models import model, parts, piece, surface, skyphoto, actor, frozen, dismiss, Actor, strand, played, Bits, glide, through, cord
from cloth import rag
