# The kit

Everything `from kit import *` gives you. Real models, photographed surfaces and people with a skeleton have a page of their own, `models.md`: use those first, and this page for everything around them. It is ordinary Blender underneath, so `bpy` and `bmesh` are there too when a story needs an object nobody has thought of.

**Space.** Metres, Z up. North is +Y, east is +X. Angles called `face` and `turn` are compass degrees: 0 north, 90 east, 180 south, 270 west. Things that stand on something take `at=(x, y, z)` as the middle of their underside.
**Time.** 24 frames a second, the first frame is 1. `when('glove')` is the frame on which the narrator says "glove". `when('glove', plus=.5)` is half a second later, `when('a', nth=3)` the third time it is said, `when('over a green light', end=True)` the end of a phrase. `seconds(4)` is a frame, `last()` the final one.
**Picture.** Wide, 16:9. The film is always 1920×1080: `fast` draws it at 1280×720 and `standard` at 1600×900, then enlarges it. Lettering in the scene that has to be read should be at least a thirtieth of the picture high.

## Places

```python
stage('signal box')                     # starts a new place. Everything after this belongs to it. The same name again goes back to that place, so the last shot can return to the first room
place_sound('night', surface='earth')   # room hall office night wind rain storm sea harbour city crowd forest fire engine train plane space underground none
mood('dark')                            # night dark dim mid bright: how bright it looks on screen. Exposure is worked out per shot
grade('muted', 1)                       # the colours of the whole place: muted warm cold none. muted is the grey-green of the big documentary channels
sky('night')                            # black night dusk dawn day overcast storm space.  sky('dusk', turn=250) glows in the west
```
Surfaces for footsteps: `hard wood snow sand grass earth`. When a place sounds different later, such as a plane that has landed: `place_sound('none', start=433)`, from the shot that starts there.

## Rooms

```python
rm = room((5, 4, 2.8), walls=M('plaster', '#66756f', wear=.5), floor=M('parquet'), ceiling=M('plaster'),
          doors=[('W', 2.6, .86, 2.04)],                 # wall, distance from its left end seen from inside, width, height
          windows=[('N', .9, .95, 1.1, 1.5)],            # wall, distance, sill height, width, height
          cornice=True, open_to='S')                     # leaves the south wall out, so a camera can stand there
rm['on']('N', 1.4, .95, -.09)   # a point on a wall: wall, distance along, height, distance out from it.  rm['turn']['N'] is the way that wall faces
window(rm['on']('N', 1.45, .95, -.09), 180, 1.1, 1.5, panes=(2, 3))
d = door(rm['on']('W', 3.03, 0, -.09), 90, kind='panel')      # panel plain steel cell glass.  hand='R' hinges it on the other side
spin(d['leaf'], {40: -90, 60: -10})                           # absolute compass angles, so the closed angle is minus or plus the turn you gave
wall((0, 0), (4, 0), 3, M('brick'), holes=[(1, 0, .9, 2)])    # seen from its right-hand side going from a to b
stairs((0, 3, 0), 0, steps=12, rail=True)
```
To stand a camera behind a wall, pass that wall to the shot: `hide=[rm['S']]`.

## Furniture and small things

`table desk chair bed shelf cabinet radiator crate barrel frame clock cup bottle book papers document telephone microphone console fence lamp`

Sizes when you don't give any, width × depth × height: desk 1.5 × .75 × .76, table 1.4 × .8 × .75, chair seat .45 high, bed .92 × 1.95 with the mattress top at .51, shelf 1.0 × .3 × 1.9, cabinet .46 × .6 × 1.32, console 1.6 × .62 × 1.32 with its buttons at .76 to .9 on a slope, so a cup stands on its flat top or on a table, crate .6 × .6 × .5, barrel .58 wide and .88 high.

```python
desk((0, 0, 0), 0)                       # you sit on the side turn points to
chair((0, .6, 0), 180, 'office')         # wood office metal arm. turn is where someone sitting there looks
bed((-1, 0, 0), 180)                     # turn is where the feet point. ['mattress'] is .51 high, ['pillow'], ['blanket']. blanket=None for somebody who lies in it: see lie() on the models page
cushion((.4, .54, .13), (0, 0, .5))      # pillow, cushion, sack, anything stuffed: width, depth, thickness
shelf((2, 1, 0), 270, fill='books')      # books boxes files bottles None
document((0, 0, .76), ['Dear sir,', '', '~', '~', 'Yours'], title='NOTICE')    # '~' is a line of small print
run_clock(clock(rm['on']('N', 2, 2.1), 180, '11:50'), {40: '11:50', 90: '12:20'})     # leave run_clock out if no time has to pass
telephone((.4, 0, .76), 0)['handset']    # someone can pick this up. turn is the way the dial faces, so towards the person using it
microphone((-.3, .1, .76), 0, 'desk')    # desk, stand, or hand to pick up. turn is where the person speaking is
console((0, 0, 0), 0, w=2.4, screens=3)  # control desk. turn is where the person working at it sits. ['screens'] ['buttons'] ['all']
l = lamp('desk', (-.5, -.2, .76))        # pendant desk floor bulb tube wall street lantern candle. The thing and its light together
fade(l['light'], {60: 16, 63: 0}); flash(l['glow'], {60: 26, 63: 0})      # switch it off: both the light and the glowing part
t = torch(power=140, beam=.35)           # a flashlight. Give it to someone with p.shine(t, target), an actor too. beam is how much of the light shows in the air
                                         # The beam goes straight through solid things: use beam=0 when it shines on something less than a metre away
```

## Outside

```python
L = land(140, 1.5, M('grass'), flat=5, seed=2)      # uneven ground, level for 5 m round the middle. craters=260 makes it the Moon
                                                    # rough .5 (0 to 1) is how broken the surface is, scale=14 how wide the hills are, shape=lambda x, y: ... adds a height of your own: a bank, a ditch, a trench
ground(L, 4, 9)                                     # the point on it at x=4, y=9
tree(ground(L, 4, 9), 8, 'pine')                    # bare leafy pine
tufts(800, (-8, -4, 8, 12), on=L); rock(ground(L, 2, 3), .4); gravel((-2, -2, 2, 2), 3000)
street(70, 7, wet=.8); building((-6, 0, .13), (12, 8, 13), 90, floors=4, bays=4, lit=.2, shop=True); skyline(160)
rails((0, -40), (0, 70)); tr = train((0, 30, 0), 180, 'diesel', 2, lit=True)      # diesel steam metro. at is the front of the engine
move(tr['all'], {1: (0, 30, 0), 120: (0, 4, 0)}, 'stop')          # tr['light'] is its headlight, tr['length'] how long it is. A ship and a plane also move by ['all']
c = car((1.6, 9, 0), 180, '1950', '#6d2a26', lights=True); roll(c, {1: (1.6, 9, 0), 96: (1.6, -5, 0)})    # 1930 1950 1970 modern van truck
sea(400, .4); ship((14, 70, 0), 75, 60, 'cargo')    # cargo liner sail boat
plane((0, 40, 30), 200, 'prop'); hills(300, 25)
earth = planet((0, 200, 0), 60, 'earth', turn=40, clouds=.5)      # earth moon mars, seen from space: its middle and radius. With sky('space') and one sun(). spin(earth['clouds'], {...})
rain((-9, -14, 9, 10)); snow(...); smoke((0, 0, .3), 4, 1.1); dust((-2, -2, 2, 2)); haze(.02, (6, 6, 3))
far('#0d1622', 14, 60, .85)                         # distance fades into this colour. Free. Use it in every exterior. It covers a photographed sky too: there take the colour of its horizon and .3 to .5 instead of .85
```

## Making anything else

```python
box((w, d, h), at, m, turn, bevel=.004)
rod(a, b, radius, m, r2=None); ball(centre, r, m, squash=(1, 1, .5))
lathe([(radius, height), ...], at, m)                # anything turned: bottles, lamps, bells, wheels, bullets, columns
slab([(x, y), ...], thick, at, m, upright=True)      # any flat outline given a thickness: gears, badges, blades, keys
pipe([p1, p2, p3], radius, m)                        # wires, ropes, handles, pipes. curve=False keeps the corners
xy = chart(-11, 49.5, 2.5, 59, 1.4)                  # a map 1.4 m wide of west, south, east, north. xy(lon, lat) is the place on it, (0, 0) in the middle. Give it the country's own edges, or the country comes out smaller than the map
border = [(-5.7, 50.1), (1.4, 51.2), (-3.1, 58.6)]   # a country needs 80 points or more, following every gulf and cape, or nobody recognises it
slab([xy(*q) for q in border], .006, at, m, upright=True)
loft([[(x, y, z), ...], ...], m, sub=2)              # skin over a row of outlines: hulls, shells, tools, bodies
sheet(w, h, at, m, turn, flat=True, bend=.02)        # paper, screens, signs, flags
words('EXIT', at, size=.1, m=M('paint', '#fff'), turn=180)      # real lettering on a real thing
drape(w, d, at, m, over=[mattress, pillow, body])    # cloth that falls and folds over things: blankets, dust sheets. at is where it starts falling from.
                                                     # Pass everything it could touch. pin=lambda p: p.y > .4 holds an edge: curtains, towels, flags
fur(thing, hair('hair', '#2a1a11'), 20000, .03,      # real strands: hair, fur, a brush, a rug. The slowest thing to render, so only for close shots
    where=lambda p, n: p.z > .05, comb=lambda p, n: V(0, 1, -.3))
clone(o, at, turn, size); scatter([a, b], 200, (x0, y0, x1, y1), on=L)      # copies cost nothing. The one you copy stays where it is, so build it where one should stand
whole('thing', [parts], at, turn)                    # one handle for many parts. at is only where the handle sits: the parts stay where you built them, and move when the handle moves
attach(child, parent)                                # goes along from now on, and stays where it is in the room
held(thing, (0, 0, .1), (1, 0, 0), .018)             # tells hands how to take something you made: where to close round it, which way that part runs, how thick it is (radius). level=True keeps it upright
```
`with group('jury'):` puts everything made inside it in one group, and a shot leaves it out with `hide=['jury']`. The names of people and things work there too.

**Materials.** `M('plaster', '#66756f', wear=.5, dirt=.6)` makes one or finds the one it made before. `mat(name, kind, ...)` always makes a new one. `rough` from 0, a mirror, to 1, dull. `scale=.3` makes the detail finer, for small things seen from close by.
Kinds: `plaster concrete brick paint steel iron rust brass gold copper chrome wood planks varnish parquet leather cloth wool cotton carpet paper card plastic rubber asphalt earth sand snow rock grass tile marble linoleum porcelain skin corrugated`.
`glow('name', '#ffd9a0', 8)` gives light. At night 8 burns out to white: .3 to 2 keeps the colour of a small lamp, a dial or a window. `glass('pane')` reflects a little; `glass('pane', mirror=1)` reflects like the real thing and can cover what is behind it. `water('sea')`, `picture('photo', 'file.jpg', glow=1)` shows an image on a `sheet`.

## People

These are the kit's own simple people, for the far end of a street or when there is no internet. Everyone the camera comes near is an `actor` from `models.md`, who has a face and moves like a real person. Both can be in one scene.

```python
p = Person('driver', kind='man', outfit='overalls', at=(1, 2), face=90, hat='peaked', hair=None, colors={'top': '#3b4a57', 'tie': '#8a1f1f'})
```
They are faceless on purpose. Tell them apart by outfit, colour, hat and height (`height=1.72`). Outdoors on uneven ground add `on=L`.
Outfits: `suit jacket double tuxedo tee jumper shirt overalls uniform soldier coat labcoat dress robe space bare`. Hats: `peaked fedora bowler tophat boater helmet hard flat beanie hood`. A `uniform` comes with a peaked cap and a `soldier` with a helmet: `hat=''` takes it off. Hair: `short thick bob bun`.
Colours: `top jacket trousers shirt tie coat boots belt hat hair button trim skin gloves`. Naming `gloves` puts gloves on. A `shirt`, `jumper` or `overalls` takes its colour from `top`, a suit from `jacket`.

Every action takes `f`, the frame it is **finished** on, and `over`, how many frames it takes. Without `f` it is simply how they are from the start.

```python
seat = chair((3, 1, 0), 90); p.sit(seat, hands='desk')          # on a chair. Without one, p.sit(.45, at=(3, 1)): seat height, and the place in the world
p.stand(at=(2, 1), f=90); p.crouch(f=60, depth=.45, lean=22); p.kneel(); p.lie((x, y), head=90, z=.51)
p.walk([(2, 1), (2, 5)], start=20, stop=110, then_face=90)      # feet never slide. Start before the cut to show them already moving
p.face(180, f=80); p.look((0, 2, 1), f=90); p.look(other_person); p.look(None)
p.reach('R', (x, y, z), f=70, palm='down')                      # puts the palm on a real point. Also (object, (x, y, z)) to follow an object
p.reach('R', button, f=70, part='tip')                          # tip presses with a finger, pinch holds a pen
mug = cup((1.2, 2.4, .76)); p.reach('R', mug, f=70, part='grip')   # the fingers close round it. cup bottle handset lantern candle torch know how they are held
p.reach('R', (1, 2, .95), f=70, part='grip', r=.016, bar=(1, 0, 0))      # a rail or handle of your own: its radius and the way it runs
p.carry('R', mug, frm=70, till=140)                             # from then on it moves with the hand, held the way it was taken, until frame 140
p.phone('R', f=150)                                             # brings the handset they are holding up to the ear. Pick it up first: reach(part='grip'), then carry. It stays there, also when they stand up or walk, until that hand does something else
p.phone('R', handset=phone['handset'])                          # or already on the phone when the shot starts
p.shine(t, {1: (2, 4, .7), 60: bed_head}, f=1)                  # holds the torch and points it. A point, a person, an object, or places at frames to sweep the light
                                                                # hand='L', out=.24, forward=.26, up=1.16 say where the hand holds it: to the side, forward, height
p.pose_hand('L', (.2, .35, 1.3), f=50, palm='in', grip='fist')  # anywhere relative to the body: side (+ is their left), forward, up
                                                                # up is counted as if they were standing, also when they sit: waist 1.0, chest 1.3, mouth 1.55. It is the wrist that goes there
p.rest_hand('R', f=120); p.grip('R', 'fist', f=30)              # relaxed flat fist point pinch hold wide spread
p.key(40, head=(20, 0, -30), spine=(15, 0, 0))                  # lean forward, lean to their left, turn to their left, in degrees
```
`palm` is `down up in out forward back` or a direction. `point=(0, 0, 1)` says where the fingers point. If an arm crosses the face or the body, `elbow=(-.5, -.2, -1)` says which way the elbow goes (side, forward, up).
Arms reach about .65 m from the shoulder. Put people .35 to .5 m from what they touch. `look` tells you when a hand falls short.
A second action on the same hand starts where the last one ended. To hold something for a while, add a second `reach` to the same point later.

All this is for `Person`. People with a skeleton have their own way, in `models.md`.

From one hand to another: the first lets go on the frame the second takes hold. Give each hand its own edge of a thin thing, and look at those frames with `--big`: nothing warns you when a fingertip comes out through a letter or a card.

```python
a.carry('R', note, frm=40, till=90); b.reach('L', note, f=90, part='grip'); b.carry('L', note, frm=90)
```

## Light

```python
moon = sun(turn=80, height=30, color='#9db8e0', power=.25)   # turn is where the light comes from. Daylight: '#fff1dc', 3. Through a window into a dark room: 2 to 8
spin(moon, {200: 80, 290: 95}, ease='line')                  # hours pass: the window's light crawls over the room
soft((0, 2.4, 1.8), (0, 0, .8), 1.2, '#8fb0e0', 45)          # big soft source at a point, aimed at another. Like light from a window
spot((0, 0, 2.6), (0, 0, 0), 50, '#ffe2b8', 200); bulb((1, 1, 1.4), '#ff7a2a', 40)
```
A room needs three: the one the viewer can see the reason for, a colder one from behind to draw the edges, and a weak soft one so black isn't empty. You never set exposure. `light=.5` on a shot makes it half a stop brighter.

## Movement

```python
move(o, {30: (0, 0, 1), 60: (2, 0, 1)}, 'smooth')     # smooth line fall stop.  spin(o, {30: 0, 60: 90}, 'z')   grow(o, {...})
hit = drop(mug, 80, (0, 1, 0))                        # let go at frame 80: falls, bounces, settles. Returns the frame it lands on
appear(o, 90, gone=140)                               # exists from frame 90, and is gone from 140
```

## Shots

```python
shot('glove', when('pulls'), at=(-1.6, .5, 1.75), look=(-2.6, 1.75, 1.6), to=(-1.75, .65, 1.72), lens=60, f=2.8)
shot('driver', when('driver'), **aim(p, side=140, up=5, part='waist', lens=60, fill=.7))
```
A shot runs until the next one starts, and you can write them in any order. `at` and `look` are where the camera stands and what it looks at, `to` and `look_to` where they end. `look` can be a person, an object, or `(object, (x, y, z))`, and then the camera follows.
`lens` 24 wide, 35 roomy, 50 natural, 85 close. `f` 1.8 blurs a lot, 8 hardly at all. `focus=` something other than what it looks at, `focus_to=` pulls focus during the shot. `roll=3` tilts the picture sideways, in degrees. `via=[(x, y, z), ...]` are places the camera passes on a long curved move, `lens_to=` is the lens it ends on.
To hold the camera still and then tilt or turn it, let it look at a point you move yourself: `eye = whole('eye', [], (1, 2, 1.6)); move(eye, {90: (1, 2, 1.6), 130: (1, 2, .4)}); shot(..., look=eye)`.
`aim(target, side, up, fill, lens, part)` works out where to stand: `side` is the compass direction the camera looks **from**. `part` is `full waist bust face hands`. For an object it frames the object.
`hide=[...]` leaves things out of one shot. When the camera stands where someone with a torch stands, hide them and the beam: `hide=[guard, t['beam']]`.

## Sound and lettering

```python
sound('door', 96, (2, 1, 1), -4)          # heard from where the camera stands. The last number only sets sounds against each other: voice, music and effects are balanced for you
music('tense', turn=when('empty'))        # tense sad wonder warm none. It goes quiet just before the turn and lands on it
label('Buckinghamshire, 1963', 14, 90)    # small lettering, bottom left. One or two in a film. It is a fact, so it needs a source too
```
Captions sit in the middle, about a tenth of the way up. Keep the lowest fifth of the picture calm, without a lamp or the thing that matters in it.
Effects: `step door 'cell door' click switch thud tap metal glass paper cloth splash shot bell phone beep alarm tick keys spark whoosh creak engine horn typing heartbeat breath drip explosion camera`. Footsteps of anyone who walks are added for you.
A sound belongs to the place it's written under. Write it below that place's `stage(...)`, or nobody hears it.
