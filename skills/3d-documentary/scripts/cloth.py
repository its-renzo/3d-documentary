"""Real cloth in somebody's hand. Blender works out how it falls and folds, once, and the film plays the result back."""
import bpy, os, math, struct, hashlib, numpy as np
def _pc2(f, P, first):
    with open(f, 'wb') as o: o.write(struct.pack('<12siiffi', b'POINTCACHE2\0', 1, P.shape[1], float(first), 1., P.shape[0])); o.write(np.asarray(P, '<f4').tobytes())
def _solid(sc, name, v, faces, rub, thick):
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], faces); me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.modifiers.new('hit', 'COLLISION'); c = o.collision; c.thickness_outer = thick; c.thickness_inner = .05; c.cloth_friction = rub; return o
def _fall(P, T, faces, pin, n, up, side, first, before, work):
    """One run of Blender's cloth: T says where the held points are, frame by frame."""
    F = list(range(first - before, first - before + len(T))); sc = bpy.data.scenes.new('cloth'); sc.frame_start, sc.frame_end = F[0], F[-1]; sc.render.fps = 24; me = bpy.data.meshes.new('rag'); me.from_pydata(T[0].tolist(), [], faces.tolist()); me.update(); o = bpy.data.objects.new('rag', me); sc.collection.objects.link(o); g = o.vertex_groups.new(name='held'); g.add(np.nonzero(pin)[0].tolist(), 1., 'REPLACE')
    f = os.path.join(work, 'rag held.pc2'); _pc2(f, T, F[0]); c = o.modifiers.new('held', 'MESH_CACHE'); c.cache_format = 'PC2'; c.filepath = f; c.frame_start = F[0]; c.interpolation = 'LINEAR'; c.deform_mode = 'OVERWRITE'
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; s.quality = 7; s.mass = .22; s.air_damping = 1.; s.tension_stiffness = s.compression_stiffness = 14; s.shear_stiffness = 4; s.bending_stiffness = .35; s.tension_damping = s.compression_damping = s.shear_damping = 4; s.bending_damping = .5; s.vertex_group_mass = 'held'; s.pin_stiffness = 1.
    q = m.collision_settings; q.use_collision = True; q.distance_min = .004; q.collision_quality = 3; q.use_self_collision = True; q.self_distance_min = .004; q.self_friction = 6; m.point_cache.frame_start, m.point_cache.frame_end = F[0], F[-1]
    a = P[0] + n * .010; _solid(sc, 'wall', [tuple(a + side * x * 3 + up * y * 3) for x, y in ((-1, -1), (-1, 1), (1, 1), (1, -1))], [(0, 1, 2, 3)], .6, .004)
    ph = np.linspace(0, 2 * math.pi, 14, endpoint=False); quads = lambda r: [(i * 14 + j, i * 14 + (j + 1) % 14, (i + 1) * 14 + (j + 1) % 14, (i + 1) * 14 + j) for i in range(r) for j in range(14)]
    hand = _solid(sc, 'hand', [tuple(side * .046 * math.sin(t) * math.cos(p) + n * .020 * math.sin(t) * math.sin(p) + up * .085 * math.cos(t)) for t in np.linspace(0, math.pi, 9) for p in ph], quads(8), 3., .003); arm = _solid(sc, 'arm', [tuple(side * .034 * math.cos(p) + n * (.034 * math.sin(p) - .02 - .10 * z) - up * (.05 + .30 * z)) for z in (0, .33, .66, 1) for p in ph], quads(3), 3., .003)
    for x in (hand, arm):
        for fr, p in zip(F, P): x.location = p - n * .032; x.keyframe_insert('location', frame=fr)
    out = []; vl = sc.view_layers[0]
    for fr in F:
        sc.frame_set(fr); d = vl.depsgraph; d.update(); z = np.empty(len(me.vertices) * 3, np.float32); o.evaluated_get(d).data.vertices.foreach_get('co', z)
        if fr >= first: out.append(z.reshape(-1, 3).copy())
    for x in list(sc.objects): bpy.data.objects.remove(x)
    bpy.data.scenes.remove(sc); os.remove(f); return np.array(out)
def rag(hold, first, stop, into=(0, 1, 0), size=(.34, .40), m=None, name='rag', turn=14., before=36):
    """A piece of cloth held flat under a hand that wipes a window, a wall or a table.

    hold(f) is where the middle of the palm presses on frame f, into the way it presses. The cloth can't go more than a centimetre past that. The rest of it hangs, folds and swings by itself. m is its material: surface(...) with something woven, or mat(name, 'cloth', colour)."""
    from kit import FILM; from models import played; first, stop = int(first), int(stop); n = np.array(into, float); n /= np.linalg.norm(n); up = np.array([0, 0, 1.]) if abs(n[2]) < .8 else np.array([0, 1., 0]); up = up - n * (up @ n); up /= np.linalg.norm(up); side = np.cross(up, n); W, H = size; nx, ny = int(W / .0085) + 1, int(H / .0085) + 1
    U, Q = np.meshgrid(np.linspace(-W / 2, W / 2, nx), np.linspace(H * .27, -H * .73, ny)); U, Q = U.ravel(), Q.ravel(); a = math.radians(turn); u, v = U * math.cos(a) - Q * math.sin(a), U * math.sin(a) + Q * math.cos(a); pin = np.hypot(u / .070, (v - .012) / .080) < 1; i = np.arange(nx * ny).reshape(ny, nx); faces = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    crease = np.sin(u / .070 * 6.2 + v * 9 + .7) * .75 + np.sin(u / .07 * 10.5 - v * 14 + 2.) * .25; P0 = np.array([tuple(hold(f)) for f in range(first, stop + 1)], float); P = np.vstack([np.repeat(P0[:1], before, 0), P0]); T = np.zeros((len(P), nx * ny, 3), np.float32)
    for k, p in enumerate(P): s = min(1., k / (before * .55)); s = s * s * (3 - 2 * s); T[k] = p + np.outer(u * (1 - .36 * s), side) + np.outer(v * (1 - .10 * s), up) - np.outer((crease * .5 + .5) * .011 * s + .004, n)
    d = os.path.join(FILM['root'], 'work'); os.makedirs(d, exist_ok=True); f = os.path.join(d, 'cloth %s.npy' % hashlib.sha1(T.tobytes() + b'3').hexdigest()[:12])
    if os.path.isfile(f): X = np.load(f)
    else: X = _fall(P, T, faces, pin, n, up, side, first, before, d); np.save(f, X)
    me = bpy.data.meshes.new(name); me.from_pydata(X[0].tolist(), [], faces.tolist()); w = me.uv_layers.new(name='metres'); w.data.foreach_set('uv', np.stack([U, Q], 1)[faces.ravel()].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.update()
    if m: me.materials.append(m)
    o = played(name, me, X, first); k = o.modifiers.new('thick', 'SOLIDIFY'); k.thickness = .0022; k.offset = -1; k = o.modifiers.new('smooth', 'SUBSURF'); k.levels = 0; k.render_levels = 1; return o
