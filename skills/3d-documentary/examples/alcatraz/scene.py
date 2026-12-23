"""Alcatraz, June 1962. The same cellblock twice: once at night, once in the morning.
Cells run along the y axis with their bars at x = 0. The corridor is to the west of them, the prisoner's back wall to the east.

Fetched first, with film.py get "<film folder>" ...
    person security_male_01,business_male_04 --size 2k
    movement m_walk_slow_02,m_idle_look_around_01,m_crouch_in,m_crouch_idle
    model wall_clock,painted_wooden_chair_01,WoodenTable_03,hanging_industrial_lamp,book_encyclopedia_set_01
    surface painted_plaster_wall,concrete_floor_worn_001,knitted_fleece --size 2k
The guard, the walls, the floor and the furniture are real models. The dummy is the head of one of the free people, cut off and painted. The bars, the bunk and the basin are built here, because nobody gives those away."""
from kit import *

W, GAP, DEEP, HIGH = 1.52, .16, 2.74, 2.14        # five feet by nine, the real size
STEP = W + GAP
WALL = surface('cell wall', 'painted_plaster_wall', 2.0, '#c2bda6', low=(1.3, '#6c9484')); GREEN = surface('green wall', 'painted_plaster_wall', 2.0, '#6c9484'); CREAM = surface('cream wall', 'painted_plaster_wall', 2.6, '#c2bda6'); WOOL = surface('blanket', 'knitted_fleece', .35, '#8d8877')
IRON = M('paint', '#3d524d', wear=.7, dirt=.5); FLOOR = surface('floor', 'concrete_floor_worn_001', 3.0, '#8b877d'); WHITE = M('porcelain', '#d9d8cf', dirt=.5, wear=.1)

# ------------------------------------------------------------------ parts of the prison
def front():
    """The bars of one cell: a fixed half and a sliding gate."""
    p = [rod((0, -W / 2 + .06 + .127 * i, 0), (0, -W / 2 + .06 + .127 * i, HIGH), .0115, IRON, sides=14) for i in range(12)]
    p += [box((.014, W, .062), (0, 0, z), IRON, bevel=.003) for z in (.09, .74, 1.40, HIGH - .09)]
    p += [box((.035, .05, HIGH), (-.022, y, 0), IRON) for y in (-.70, -.02)] + [box((.075, .13, .24), (-.035, -.63, .92), IRON, bevel=.008), rod((-.075, -.63, 1.03), (-.082, -.63, 1.03), .016, M('brass'))]
    return whole('bars', p, (0, 0, 0))
def bunk(at, sleeper=None):
    """A steel shelf on the wall with a mattress. Returns the things a blanket should fall on."""
    x, y = at; p = [box((1.92, .04, .05), (x, y + s * .31, .36), IRON) for s in (1, -1)] + [rod((x + a, y - .31, 0), (x + a, y - .31, .37), .017, IRON) for a in (-.9, .9)]
    m = box((1.88, .60, .13), (x, y, .40), M('cotton', '#b7b29f', dirt=.6), bevel=.045, name='mattress'); pl = cushion((.40, .54, .13), (x - .70, y, .515), M('cotton', '#cfcab8', dirt=.4)); return p, m, pl
def basin(at):
    ring = lambda w, d, z, s=0: [(at[0] - s - d * math.cos(t) * (1 if math.cos(t) > 0 else .35), at[1] + w * math.copysign(abs(math.sin(t)) ** .7, math.sin(t)), at[2] + z) for t in [2 * math.pi * i / 24 for i in range(24)]]
    o = loft([ring(.10, .10, -.14), ring(.17, .24, -.06), ring(.20, .29, .0), ring(.20, .29, .02), ring(.175, .255, .02), ring(.15, .21, -.04), ring(.06, .09, -.09)], WHITE, 'basin'); c = M('chrome')
    return [o] + [rod((at[0] - .05, at[1] + q, at[2] + .02), (at[0] - .05, at[1] + q, at[2] + .075), .011, c) for q in (.08, -.08)] + [pipe([(at[0] - .05, at[1] + q, at[2] + .07), (at[0] - .11, at[1] + q, at[2] + .075), (at[0] - .13, at[1] + q, at[2] + .05)], .008, c) for q in (.08, -.08)] + [pipe([(at[0] - .10, at[1], at[2] - .13), (at[0] - .10, at[1], at[2] - .28), (at[0] - .02, at[1], at[2] - .30)], .017, c)]
def toilet(at):
    o = lathe([(.128, 0), (.128, .02), (.112, .05), (.108, .16), (.125, .24), (.165, .32), (.182, .37), (.182, .395), (.172, .402), (.142, .402), (.132, .39), (.115, .32), (.05, .24), (0, .23)], at, WHITE, sub=1); o.scale = (1.22, 1, 1); return [o, box((.10, .30, .16), (at[0] + .20, at[1], .30), WHITE, bevel=.03)]
def cell(hole=False):
    """Walls and fittings of the one cell we go into. hole opens the wall behind the vent."""
    wall((DEEP, W / 2), (DEEP, -W / 2), HIGH, WALL, .20, [(.68, .12, .38, .29)] if hole else [])
    basin((DEEP, -.06, .80)); toilet((DEEP - .30, -.55, 0)); shelf_m = M('wood', '#6a5138', wear=.6)
    for z in (1.42, 1.72): box((.20, W, .022), (DEEP - .10, 0, z), shelf_m)
    model('book_encyclopedia_set_01', (DEEP - .11, .38, 1.442), 270)
    cup((DEEP - .10, .22, 1.442), M('steel')); cup((DEEP - .10, -.20, 1.742), M('steel')); [book((DEEP - .11, -.45, 1.742 + .03 * i), 88 + 7 * i, (.15, .22, .028), c) for i, c in enumerate(('#4b3a2c', '#6d6350', '#31454a'))]
    box((.34, .42, .02), (1.15, -.55, .72), IRON); box((.26, .26, .02), (.62, -.60, .45), IRON)          # table and seat fold down from the south wall
    papers((1.13, -.55, .741), 3); box((.10, .15, .02), (1.22, -.44, .742), M('card', '#8a7752')); rod((DEEP - .62, W / 2 - .02, 1.30), (DEEP - .30, W / 2 - .02, 1.30), .007, M('chrome')); drape(.30, .62, (DEEP - .46, W / 2 - .05, 1.33), M('cotton', '#c8c3b0'), pin=lambda p: p.y > .30, turn=0, cells=22, frames=30, name='towel').rotation_euler.x = rad(90)
    [box((.10, .27, .07), (1.75 + .13 * i, .30, .005), M('leather'), 8 * i, .02, 'shoe') for i in (0, 1)]
    bars = [rod((DEEP - .008, -.30 + .03 * i, .14), (DEEP - .008, -.30 + .03 * i, .39), .003, IRON, sides=6) for i in range(1, 12)] + [rod((DEEP - .008, -.30, .14 + .028 * i), (DEEP - .008, .06, .14 + .028 * i), .003, IRON, sides=6) for i in range(1, 9)] + [box((.014, .38, .02), (DEEP - .006, -.12, z), IRON) for z in (.125, .385)] + [box((.014, .02, .28), (DEEP - .006, y, .125), IRON) for y in (-.30, .06)]
    return whole('vent cover', bars, (DEEP, -.12, .13))
def block():
    """Everything that repeats: partitions, slabs, bars, the tier above, the tall windows opposite."""
    f = front(); lo, hi = -6, 9; y0, y1 = (lo - .5) * STEP, (hi + .5) * STEP; mid = (y0 + y1) / 2; L = y1 - y0
    for j in range(lo, hi + 1):
        if j: clone(f, (0, j * STEP, 0))
        clone(f, (0, j * STEP, 2.42))
    for j in range(lo, hi + 2):
        y = (j - .5) * STEP; box((DEEP, GAP, HIGH), (DEEP / 2, y, 0), WALL, bevel=.006); box((DEEP, GAP, HIGH), (DEEP / 2, y, 2.42), CREAM)
        rod((-.86, y, 2.42), (-.86, y, 3.44), .017, IRON)
    box((DEEP + .95, L, .28), (DEEP / 2 - .475, mid, HIGH), CREAM, bevel=.01, name='slab'); [rod((-.86, y0, z), (-.86, y1, z), .017, IRON) for z in (2.95, 3.43)]
    box((9, L + 6, .2), (-1.2, mid, -.2), FLOOR, bevel=0, name='floor'); box((9, L + 6, .2), (-1.2, mid, 5.2), CREAM, bevel=0)
    for a, b in ((y0, -W / 2), (W / 2, y1)): box((.2, b - a, 5.2), (DEEP + .1, (a + b) / 2, 0), GREEN, bevel=0)
    wins = [2.2 + 3.36 * i for i in range(8)]; wall((-4.2, y0 - 1), (-4.2, y1 + 1), 5.2, CREAM, .35, [(w, 1.35, 1.25, 3.0) for w in wins])
    for w in wins: window((-4.3, y0 - 1 + w + .625, 1.35), 90, 1.25, 3.0, (3, 7), M('iron'), sill=False)
    e = y1 + .85; box((9, .3, 5.2), (-1.2, e + .15, 0), WALL, bevel=0); door((-2.2, e - .02, 0), 180, 1.1, 2.2, 'cell'); box((1.1, .02, 2.2), (-2.2, e - .005, 0), M('plastic', '#0c0f10')); model('wall_clock', (-2.2, e - .03, 2.6), 180); model('WoodenTable_03', (-3.35, e - .5, 0), 180); model('painted_wooden_chair_01', (-3.3, e - 1.25, 0), 20); box((9, .3, 5.2), (-1.2, y0 - 1, 0), CREAM, bevel=0)
    for j in (-2, -1, 1, 2, 3): p, m, pl = bunk((1.1, j * STEP + .43)); ball((.42, j * STEP + .43, .70), .10, M('skin', '#c9b8a4')); loft([[(x, j * STEP + .43 + .30 * math.cos(t), .52 + r * max(0, math.sin(t))) for t in [math.pi * i / 10 for i in range(11)]] for x, r in ((.62, .10), (.75, .21), (1.1, .19), (1.5, .15), (1.95, .12), (2.02, .02))], WOOL, 'sleeper', sub=2, closed=False)

# ------------------------------------------------------------------ the head
def lying(turned=25):
    """A head on its back with the crown towards the bars and the face a little towards the room."""
    f = V(0, -math.sin(rad(turned)), math.cos(rad(turned))); z = V(-1, 0, 0); y = -f; return Matrix((y.cross(z), y, z)).transposed().to_euler()
def cast(who, below=.122):
    """The head of one of the free people with his eyes shut, cut off at the neck. The middle of it is (0, 0, 0) and it looks south."""
    p = actor(who, 1.8, (0, 60), 180, name='sitter'); p.play('m_idle_look_around_01', 1, still=True); p.look((0, 40, 1.66), 1, over=0); p.eyes_shut(1)
    o = frozen(p); mid = p.spot('head', 1) - V(*p.spot('hips', 1).xy, 0); parts = [o] + list(o.children); bm = bmesh.new()
    for q in parts: bm.from_mesh(q.data)
    for q in parts: bpy.data.objects.remove(q)
    dismiss(p); bmesh.ops.translate(bm, vec=-mid, verts=bm.verts[:]); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=.00005)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, -below), plane_no=(0, .22, -1), clear_outer=True); return bm
def head(broken=False):
    """The dummy. Broken, the end of the nose is gone and rough plaster shows."""
    from outside import noise2
    bump = lambda x, z, k, seed: float(noise2(np.array([x * k]), np.array([z * k]), seed, 4)[0]); bm = cast('business_male_04'); cut = V(0, .22, -1)
    low = lambda p: abs((p.co - V(0, 0, -.122)) @ cut) < 1e-4; bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary and low(e.verts[0]) and low(e.verts[1])], sides=0)
    tip = min((p for p in bm.verts if abs(p.co.x) < .012 and -.05 < p.co.z < .03), key=lambda p: p.co.y).co.copy(); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if (e.verts[0].co - tip).length < .036], cuts=4 if broken else 1, use_grid_fill=True); bm.normal_update(); raw = {p for p in bm.verts if low(p)}
    if broken:      # everything in front of a rough slanted plane through the nose comes off
        for p in bm.verts:
            if (p.co - tip).length > .05 or not -.020 < p.co.z - tip.z - .004 * bump(p.co.x, 0, 120, 4) < .030 or abs(p.co.x) > .020 + .006 * bump(p.co.x, p.co.z, 90, 3): continue
            back = tip.y + .0165 + (p.co.z - tip.z) * .12 + .0044 * bump(p.co.x, p.co.z, 95, 5) + .0022 * bump(p.co.x, p.co.z, 330, 9)
            if p.co.y < back: p.co.y = back; raw.add(p)
    me = bpy.data.meshes.new('head'); bm.normal_update(); bm.verts.index_update(); hit = {p.index for p in raw}; bm.to_mesh(me); bm.free(); box_uv(me); o = finish('head', me, [mat('painted plaster', 'plaster', '#b98d74', wear=.25, dirt=.35, rough=.62, scale=.35), mat('raw plaster', 'plaster', '#f1ede2', wear=0, dirt=0, rough=.9, scale=.12), mat('scalp', 'plaster', '#3a281d', wear=0, dirt=0, rough=.8)], soft=True)
    ear = lambda p: abs(p.x) > .066 and -.06 < p.z < .035
    grows = lambda p, n=None: 0. if ear(p) else ss(-.012, .02, p.z - (.066 if p.y < -.055 else .066 - (p.y + .055) * 1.15))
    for p in me.polygons:
        p.material_index = 0; k = sum(i in hit for i in p.vertices)
        if k == len(p.vertices) or k == len(p.vertices) - 1 and p.center.z > -.09: p.material_index = 1; p.use_smooth = False
        elif grows(p.center) > .55: p.material_index = 2
    crown = V(.012, .055, .105)
    def lies(p, n): q = p - crown; q = q - n * q.dot(n); q = q.normalized() if q.length > 1e-4 else V(0, -1, 0); return q + n.cross(q) * .55      # it turns round the crown, like real hair
    black = hair('barbershop hair', '#0e0806'); fur(o, black, 26000, .030, grows, lies, .22, .00020, .24)
    brow = lambda p, n: 1. if p.y < -.05 and .014 < abs(p.x) < .046 and abs(p.z - (.021 + .10 * abs(p.x) - 1.6 * p.x * p.x)) < .0030 else 0.
    fur(o, black, 420, .010, brow, lambda p, n: V(1 if p.x > 0 else -1, 0, .25), .25, .00016, .2, name='eyebrows'); return o, tip
def ss(a, b, x): x = max(0., min(1., (x - a) / (b - a))); return x * x * (3 - 2 * x)

BED = (1.10, .43)
def made_bed(sleeper):
    """The bunk with a blanket dropped over stuffing and up to the chin, the way the men left it."""
    p, m, pl = bunk(BED); stuffing = [ball((x, BED[1] + y, .55), .3, None, s, 'stuffing') for x, y, s in ((.67, 0, (.40, .92, .66)), (.90, .02, (.75, .80, .46)), (1.32, -.02, (.85, .66, .42)), (1.74, .03, (.75, .42, .30)))]
    b = drape(1.60, 1.04, (1.26, BED[1] - .06, .95), WOOL, over=[m, pl, sleeper, *p, *stuffing], cells=100, frames=60, name='blanket')
    for q in stuffing: q.hide_render = True
    return b
REST = (.405, BED[1] - .02, .705)

# ------------------------------------------------------------------ 1. night
stage('night'); place_sound('hall', surface='hard'); mood('dark'); block(); cover = cell(); h, _ = head(); h.rotation_euler = lying(); h.location = REST; made_bed(h)
sky('night', 1.); moon = sun(264, 27, '#a9c4ee', 2.6, 1.); model('hanging_industrial_lamp', (-2.6, 14.2, 3.0), 0); bulb((-2.6, 14.2, 3.02), '#ffc98a', 60); soft((-3.9, 1, 3.4), (0, 0, 1), 1.6, '#86a5da', 26, tall=2.4); far('#0a1216', 9, 34, .55)
go = when('Frank'); on = when('walks', nth=2)
guard = actor('security_male_01', 1.80, (-.95, 5.9), 180, name='guard').bare_belt().no_badges(); fl = torch(power=140)
back = when('The guard counts')      # he comes down the row, stands at the bars while the light finds the bed, then goes on
guard.play('m_walk_slow_02', 1, skip=1); guard.play('m_idle_look_around_01', go, at=(-.72, .15), face=62, blend=0); guard.play('m_walk_slow_02', on, face=180, blend=14)
guard.shine(fl, {1: (1.2, 5.0, .7), 34: (.8, 3.4, .7), 70: (1.0, 1.9, .6), go - 14: (.8, 1.0, .7), go + 8: (1.9, .42, .55), when('pulled'): (.42, .42, .75), on - 6: (.45, .42, .72), on + 26: (.9, -1.9, .7), on + 70: (.8, -4.2, .7)})
guard.look((.6, 3.2, .8), 1, 60, over=0); guard.look((.6, .9, .9), 60, go - 1); guard.look(REST, go, on, over=0); guard.look((.6, -3, .9), on + 10)
hours = when('All'); spin(moon, {hours - 10: 264, when('In the morning'): 279}, ease='line')
shot('row', 1, (-1.75, -2.9, 1.18), (-.85, 4.4, 1.30), to=(-1.70, -2.4, 1.18), lens=58, f=2.8, focus=guard); label('Alcatraz, June 1962', 12, 84)
shot('bunk', go, (-.60, -.02, 1.62), (.95, .42, .58), to=(-.46, .04, 1.55), look_to=(.62, .42, .66), lens=38, f=3.2, hide=[guard, fl['beam']])
shot('inside', back, (1.62, .60, .98), (-.50, .16, 1.04), to=(1.42, .60, .95), look_to=(-.40, .20, .90), lens=27, f=2.4, focus=(-.7, .3, 1.2), focus_to=(.42, .43, .75))

# ------------------------------------------------------------------ 2. morning
stage('morning'); place_sound('hall', surface='hard'); mood('bright'); block(); cover = cell(hole=True); whole_head, tip = head(); bad_head, _ = head(True)
for q in (whole_head, bad_head): q.rotation_euler = lying(); q.location = REST
made_bed(whole_head)
cover.location = (DEEP - .10, .27, .012); cover.rotation_euler = (rad(4), rad(14), rad(8))
sky('dawn', .9); day = sun(279, 22, '#ffdcae', 8, .8); soft((-3.6, .6, 3.0), (.8, 0, .6), 1.8, '#dfe6ee', 60, tall=2.6); far('#b7a78a', 10, 60, .25)
for y in (.10, -.12): pipe([(3.25 + y, y - .2, -.1), (3.25 + y, y - .2, 1.6)], .045, M('rust'))                    # what is behind the hole
box((1.6, 3, .1), (3.7, 0, -.1), M('concrete', '#4a463f')); box((.1, 3, 2.2), (3.75, 0, 0), M('brick', '#4e3b32')); bulb((3.3, -.9, 1.5), '#ffb06a', 3)
R0 = random.Random(8); [rock((DEEP - .05 - R0.random() * .22, -.12 + R0.uniform(-.24, .24), 0), R0.uniform(.006, .02), i, M('plaster', '#a8a594')) for i in range(16)]
push = when('push'); rolls = when('rolls'); hit = when('floor') - 1; last_shot = when('Frank', nth=2)
spin(day, {1: 279, rolls: 247, last_shot: 279}, ease='snap')                    # the sun is moved between shots so it rakes across the face
morning = when('In the morning'); reaches = when('reaches')
warden = actor('security_male_01', 1.80, (-.40, .16), 48, name='officer').bare_belt().no_badges(); warden.play('m_crouch_in', morning - 26); warden.play('m_crouch_idle', morning + 74, blend=16); warden.look(REST, morning, over=0)
warden.bend('back', reaches - 8, over=26, forward=20, left=-12)      # leans in, over his right side
warden.touch('R', through([(-.10, .27, .84), (.05, .32, .91), (.20, .42, .91), (.29, .45, .835)], reaches - 2, push - 4), reaches - 16, push, palm=(.1, 0, -1), fingers=(1, .5, 0), over=14, out=1)
warden.touch('R', glide({push: (.29, .45, .835), push + 9: (.31, .30, .80), push + 26: (.21, .37, .93)}), push, rolls + 6, palm=(.1, -.3, -1), fingers=(1, .3, 0), over=0, out=1); warden.grip('R', 'relaxed', reaches - 10)
roller = whole('roll', [], REST); tipper = whole('tip', [], REST); attach(tipper, roller); [attach(q, tipper) for q in (whole_head, bad_head)]
edge = push + 13; X, Y, Z = REST; land_at = (X + .16, -.13)
cast = np.array([v.co for v in bad_head.data.vertices]) @ np.array(lying().to_matrix()).T
def low(roll, tilt=0.):
    """How high its middle is when it touches the floor, rolled and tilted like this."""
    a, b = rad(roll), rad(tilt); x, y, z = cast.T; h = y * math.sin(a) + (z * math.cos(b) - x * math.sin(b)) * math.cos(a); return -float(h.min())
rest = min(range(-30, 31), key=lambda c: low(64, c))                                                                # it settles on the flattest part of its side
def path(f):
    """Where the head is: pushed, over the edge, falling, then rocking to rest. (place, how far it has rolled, how far it has tipped)"""
    if f <= push: return REST, 0., 0.
    if f <= edge: t = (f - push) / 13; e = t * t; return (X + .04 * e, Y - .36 * e, Z - .02 * e), 92 * e, 0.
    if f < hit - 7: return (X + .04, Y - .36, Z - .02), 92., 0.
    if f <= hit: t = (f - hit + 7) / 7; return (X + .04 + .12 * t, Y - .36 + (land_at[1] - Y + .36) * t, (Z - .02) - (Z - .02 - low(152)) * t * t), 92 + 60 * t, 0.
    t = min(1., (f - hit) / 26); up = .05 * max(0, math.sin(math.pi * min(1, (f - hit) / 7))); a = 152 - 88 * (1 - (1 - t) ** 2.4); c = rest * easy(t); return (land_at[0] + .03 * easy(t), land_at[1] - .05 * easy(t), low(a, c) + up), a, c
moving = range(push - 1, hit + 30); move(roller, {f: path(f)[0] for f in moving}, 'line'); spin(roller, {f: path(f)[1] for f in moving}, 'x', 'line'); spin(tipper, {f: path(f)[2] for f in moving}, 'y', 'line')
appear(bad_head, hit); appear(whole_head, 1, gone=hit)
for i in range(14): r = R0.uniform(.002, .009) if i else .014; c = rock((land_at[0] - .02, land_at[1] - .10, .03), r, 40 + i, M('plaster', '#e6e0d0', scale=.3)); appear(c, hit); a = R0.uniform(-2.6, .4); d = R0.uniform(.03, .30) if i else .12; drop(c, hit, (land_at[0] + math.cos(a) * d, land_at[1] - .10 + math.sin(a) * d * .8, 0), .35, (R0.uniform(90, 400), R0.uniform(-200, 200), 90))
shot('push', morning, (1.36, -.62, 1.22), (.12, .34, .80), to=(1.20, -.58, 1.14), look_to=(.18, .32, .78), lens=30, f=3.2, focus=REST)
shot('floor', rolls, (.42, -.70, .10), (.62, .02, .22), to=(.44, -.68, .10), look_to=(.60, -.06, .16), lens=25, f=4, focus=(.60, -.16, .10), light=-.4)
nose = (bad_head, (0, tip.y + .015, tip.z)); curls = (bad_head, (.01, -.055, .070)); shot('plaster', when("It's a painted"), (.72, -.60, .20), nose, to=(.52, -.56, .25), look_to=curls, lens=46, f=6.3)      # from the broken nose to the hair
shot('hole', last_shot, (.85, -.18, .62), (DEEP, -.10, .42), to=(1.35, -.17, .46), look_to=(DEEP, -.10, .32), lens=30, f=4)
sound('cloth', when('reaches') + 8, (.1, .3, .9)); sound('cloth', push, (.4, .3, .8), -4); ON = (*land_at, .05); sound('thud', hit, ON, 6); sound('glass', hit + 2, ON, -9); [sound('tap', hit + q, ON, -8) for q in (5, 9, 14)]
music('tense', turn=hit)
