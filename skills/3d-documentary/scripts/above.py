"""A plan of every shot, seen from straight above: walls, furniture, people, the camera and what it takes in. Quick, because nothing is lit."""
import bpy, os, math, re
import numpy as np
import render, people, models
from kit import camera_at, V
SMOKE = {'rain', 'snow', 'dust', 'smoke', 'beam', 'haze', 'clouds', 'puff', 'mist', 'fog', 'steam'}      # would only be in the way
RED, BLUE = np.array([.95, .20, .12]), np.array([.10, .45, 1.])

def line(pic, a, b, col, w=1, k=1.):
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1) * 1.5) + 1; H, W = pic.shape[:2]; n = min(n, 6000)
    for dx in range(-w + 1, w):
        for dy in range(-w + 1, w):
            x, y = np.linspace(a[0], b[0], n).round().astype(int) + dx, np.linspace(a[1], b[1], n).round().astype(int) + dy; g = (x >= 0) & (x < W) & (y >= 0) & (y < H); pic[y[g], x[g]] = pic[y[g], x[g]] * (1 - k) + col * k
def dot(pic, c, r, col):
    H, W = pic.shape[:2]; y, x = np.mgrid[0:H, 0:W]; pic[(x - c[0]) ** 2 + (y - c[1]) ** 2 <= r * r] = col
def word(pic, t, x, y, col=(1, 1, 1), s=2):
    x = int(min(max(x, 2), pic.shape[1] - len(t) * 4 * s - 2)); y = int(min(max(y, 2), pic.shape[0] - 5 * s - 2)); pic[y - 2:y + 5 * s + 2, x - 2:x + len(t) * 4 * s] *= .25
    for c in t.upper():
        b = render.FONT.get(c, render.FONT[' '])
        for i in range(15):
            if b[i] == '1': pic[y + i // 3 * s:y + i // 3 * s + s, x + i % 3 * s:x + i % 3 * s + s] = col
        x += 4 * s

def above(s, out, m, w=640, h=360):
    """One shot. Everything higher than the camera and the heads is cut away, so ceilings and roofs are gone."""
    st = s.stage; f = (s.start + s.stop) // 2; render.ready(s, f); render.dress_shot(s); a, qa, _ = camera_at(s, s.start); b, qb, _ = camera_at(s, s.stop); c, q, _ = camera_at(s, f); half = math.atan(18 / s.lens); view = (q - c); far = view.length; flat = V(view.x, view.y, 0); turn = math.atan2(view.y, view.x); steep = flat.length < .25 * far
    who = []; hid = render.hidden(s)
    def there(p, hd, face): d = V(hd.x - c.x, hd.y - c.y, 0); off = abs((math.atan2(d.y, d.x) - turn + math.pi) % (2 * math.pi) - math.pi); who.append((p, hd, face, d.length < far * 1.8 + 1 and (off < half * 1.4 or steep)))
    for p in render.cast_in(st):
        if not p.col.hide_render: there(p, V(people.point_of(p, f)), p.root(f)[0] @ V(0, -1, 0))
    for p in models.STAGED:
        if p.stage == st and p.arm.name not in hid: g = math.radians(p.facing(f)); there(p, V(p.spot('head', f)), V(math.sin(g), math.cos(g), 0))
    many = sum(x[3] for x in who) > 12      # a crowd: names would cover each other
    P = [a, b, qa, qb] + [x[1] for x in who if x[3]]; lo = V([min(p[i] for p in P) for i in range(3)]); hi = V([max(p[i] for p in P) for i in range(3)]); mid = (lo + hi) / 2; span = max(hi.x - lo.x, (hi.y - lo.y) * w / h, 1.2) * 1.22 + .8
    top = max([a.z, b.z, q.z] + [x[1].z + .12 for x in who if x[3]]) + .08; cam = bpy.data.objects.get('above') or bpy.data.objects.new('above', bpy.data.cameras.new('above'))
    if cam.name not in st.collection.objects: st.collection.objects.link(cam)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = span; cam.location = (mid.x, mid.y, top); cam.rotation_mode = 'XYZ'; cam.rotation_euler = (0, 0, 0); cam.data.clip_start = .001; cam.data.clip_end = max(60, span * 3); st.camera = cam
    render.settings(st, 'draft'); r = st.render; r.resolution_x, r.resolution_y = w, h; y = st.cycles; y.samples = 6; y.use_adaptive_sampling = False; y.use_denoising = False; y.max_bounces = 0; k = m.node_tree.nodes['high'].inputs; k[1].default_value, k[2].default_value = top - 2.1, top; r.use_compositing = False; st.view_settings.view_transform = 'Standard'; st.view_settings.look = 'None'; st.view_settings.exposure = 0; r.filepath = out; bpy.ops.render.render(write_still=True, scene=st.name); render.dress_shot(s, False); pic = render.read(out).copy()
    px = lambda p: ((p[0] - mid.x) / span * w + w / 2, h / 2 - (p[1] - mid.y) / span * w); e = .02 * span
    for (u, v), k in (((a, qa), .45), ((b, qb), 1.)):      # faint where the camera starts, strong where it ends
        t = math.atan2(v.y - u.y, v.x - u.x); g = max((V(v.x, v.y, 0) - V(u.x, u.y, 0)).length, .3) * 1.25
        for z in (-half, half): line(pic, px(u), px((u.x + g * math.cos(t + z) / math.cos(half), u.y + g * math.sin(t + z) / math.cos(half))), RED, 1, k)
        dot(pic, px(u), 5 if k == 1 else 3, RED)
    line(pic, px(a), px(b), RED, 2)
    for p, hd, face, seen in who:
        z = px(hd); d = V(face.x, face.y, 0)
        if not (0 <= z[0] < w and 0 <= z[1] < h): continue
        if d.length > .2: line(pic, z, px(hd + d.normalized() * e * 2.4), BLUE, 2)
        dot(pic, z, 4 if many else 6, BLUE)
        if not many: word(pic, p.name, z[0] + 9, z[1] - 5)
    word(pic, 'CAMERA', px(b)[0] + 8, px(b)[1] + 6); u = next(x for x in (.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 5000, 20000) if x / span * w > 45); line(pic, (w - 14 - u / span * w, h - 12), (w - 14, h - 12), np.ones(3), 2); word(pic, ('%g M' % u) if u >= 1 else '%d CM' % (u * 100), w - 14 - u / span * w, h - 32); render.save(out, pic)

def clay():
    """Glows by height, so nothing has to be lit: floors dark, table tops grey, heads light, and walls white where they are cut through."""
    m = bpy.data.materials.new('plan clay'); m.use_nodes = True; t = m.node_tree; n = t.nodes; n.clear()
    def node(k, *into, **q):
        x = n.new('ShaderNode' + k); [setattr(x, a, b) for a, b in q.items()]
        for j, v in enumerate(into):
            if hasattr(v, 'links'): t.links.new(v, x.inputs[j])
            elif v is not None: x.inputs[j].default_value = v
        return x
    g = node('NewGeometry'); high = node('MapRange', node('SeparateXYZ', g.outputs['Position']).outputs[2], 0., 1., .10, .80); high.name = 'high'; up = node('MapRange', node('Math', node('SeparateXYZ', g.outputs['Normal']).outputs[2], operation='ABSOLUTE').outputs[0], 0., 1., .40, 1.); some = node('MapRange', node('ObjectInfo').outputs['Random'], 0., 1., .75, 1.15); a = node('Math', high.outputs[0], up.outputs[0], operation='MULTIPLY'); a = node('Math', a.outputs[0], some.outputs[0], operation='MULTIPLY'); a = node('Math', a.outputs[0], node('Math', g.outputs['Backfacing'], .92, operation='MULTIPLY').outputs[0], operation='MAXIMUM')
    t.links.new(node('Emission', (1, 1, 1, 1), a.outputs[0]).outputs[0], node('OutputMaterial').inputs[0]); return m
def plans(S, root):
    """One sheet with a plan of every shot. Nothing is put back, so this is a run of its own."""
    m = clay(); tmp = os.path.join(root, 'work', 'plan'); os.makedirs(tmp, exist_ok=True); P = []
    for st in {s.stage for s in S}:
        for l in st.view_layers: l.material_override = m
        for o in st.objects:
            if o.type == 'MESH' and (SMOKE & set(re.findall('[a-z]+', (o.name + ' ' + (o.active_material.name if o.active_material else '')).lower())) or 'puff' in o): o.hide_render = True
    for s in S: p = os.path.join(tmp, '%s.png' % s.name); above(s, p, m); P.append(p)
    q = os.path.join(root, 'check', 'plan.jpg'); os.makedirs(os.path.dirname(q), exist_ok=True); render.contact(P, q, 3, 640, [s.name for s in S]); return q
