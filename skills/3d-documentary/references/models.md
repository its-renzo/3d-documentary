# Real models, real people, real movement

This is what makes a film look expensive. Do it before you build anything by hand. Everything goes into the film's own `models/` folder, and `scene.py` picks it up by name.

| You need | Get it from |
| --- | --- |
| Furniture, lamps, tools, plants, bins, clocks, building fronts, walls, floors, skies | Poly Haven, with the `get` command. Free, no account |
| People: police, guards, soldiers, doctors, pilots, builders, men and women in suits or plain clothes, children | Microsoft Rocketbox, with the `get` command. Free, no account |
| What people do: walk, run, sit down, stand up, talk, listen, knock, try a door, read, work at a table, phone | Rocketbox too |
| A person in clothes nobody else has, a movement that isn't there, cars, trains, ships, the one object the story turns on | A 3D service connected here (Higgsfield, Meshy, Tripo), if there is one and the person agrees |
| Anything nobody has | Build it from the shapes in the kit |

`Person` from the kit is only for people far away, or when there is no internet.

## Poly Haven

```
<film.py> get "<film folder>" model find "iron bed"          # what they have, with its real size in metres
<film.py> get "<film folder>" model old_bed_frame,mantel_clock_01
<film.py> get "<film folder>" surface find "red brick"       # photographed walls, floors, roads
<film.py> get "<film folder>" sky find "overcast"            # skies that light the whole scene
```
Add `--size 1k` for things far from the camera, `4k` for a wall right next to it. Files come from polyhaven.com and are CC0. What you fetched is listed in `models/from Poly Haven.txt`. Mention Poly Haven when you hand the film over.

Search two or three words for each object, then look at the size before you use it. If the name has a number, there are often better ones with another number.

## Free people and what they do

```
<film.py> get "<film folder>" person find "older man in a suit"     # 112 people with a skeleton, described in words
<film.py> get "<film folder>" person business_male_03,security_male_01
<film.py> get "<film folder>" movement find "man sits down"          # 471 movements: who, sitting or standing, how long, how fast
<film.py> get "<film folder>" movement m_sit_down_chair_01,m_walk_neutral_01
```
They arrive ready, with chalk-white skin and Mixamo's bone names, about 7 MB each, and they stand up to a close-up. Add `--size 1k` for people in a crowd. If one of them gets a close-up after all, fetch them again with `--size 2k`.

Their clothes are from our time. A plain suit, a waistcoat, a uniform with a peaked cap, a nurse or a woman in a skirt suit work for most of the last hundred years. Change the colours with `tint`, all their clothes at once. Uniforms carry things that don't belong in the past: `actor('security_male_01', 1.8, (2, 1), 90).bare_belt().no_badges()` takes the radio, the handcuffs and the holster off the belt and paints over POLICE, SECURITY, names and flags on the sleeves, the chest and the cap. Look at them once from close by afterwards. For anything older than that, or a dress that has to be right, use a 3D service.

A walk or a run goes on for up to 26 seconds, in a nearly straight line from where they stand: check where they end up with `look --plan`, and straighten it with `veer`. `m_idle_…` and `m_gestic_talk_…` are for people who stand and talk. `m_sit_chair_idle_…` starts sitting. Somebody who sits needs a chair .45 m high under them: check with `look`.

## A 3D service

Making models usually costs the person credits. Say once what you want to make and roughly how many, and wait for a yes. Then make them all at the same time, because each one takes minutes.

**A picture first, then the model.** One thing per picture, whole, from slightly above, on plain light grey, soft light, no shadow on the floor. For a person: standing straight, arms a little away from the body, feet apart, seen from the front, the clothes of the year and the place, **chalk-white skin**, painted eyes and eyebrows, real sculpted hair. White skin is the look of the big channels, and it keeps a real person from being copied. Never a likeness of someone real, and never put their name in the prompt. Don't put a white shirt or collar next to white skin: they melt together. Pale blue or grey keeps a clean edge.

**People** need a skeleton with Mixamo's bone names. A character from mixamo.com, saved as .fbx, works too. With Meshy through Higgsfield (`generate_3d`): `model: meshy_v7_1_image_to_3d`, `pose_mode: a-pose`, `enable_rigging: true`, `include_fingers: true`, `skeleton_template: mixamo`, `target_polycount: 300000` and `geometry_resolution: 4k` for whoever gets a close-up, or 60000 and no resolution for people in a crowd, `should_texture` and `enable_pbr: true`. Five different people are enough for a crowd of a hundred: `tint` changes their clothes.
**Things**: any image-to-3D model with PBR textures. Half a million triangles is fine for one bed and too much for twenty.
**Movement**: a text-to-motion model that gives FBX (`hunyuan_motion`). Write one body doing one thing: "a man slides down a rope hanging by both hands, then drops". Clips are about five seconds. Make two or three of the important ones and keep the best.

Save each as `models/<name>.glb` or `.fbx` with a name you will recognise.

## Things

```python
model('fire_hydrant', (4, 1), 180, without='aged')    # real size, standing on its underside. turn is where its front points
model('sedan', (8, -3), 90, long=4.7, front=270)      # made by a service: it has no size, so say long= or high=. front is the way it points in the file
BRICK = surface('brick', 'red_brick_03', size=1.0, color='#8a7f78', vary=.4)            # size is how many metres the photo covers: get tells you
K = 'modular_urban_apartments_facade'                 # a building kit: many pieces in one file. get prints their names
piece(K, 'wall_window_centered_large_02', (3, 0, 4), turn=0, m={'plaster': BRICK})      # one piece by its own origin, one of its materials replaced
GREEN = surface('wall', 'painted_plaster_wall', 2.0, '#a5a291', low=(1.4, '#4c6153'))   # painted darker up to 1.4 m, like a school or a jail
skyphoto('kloofendal_48d_partly_cloudy_puresky', power=.55, turn=200, seen=.75)         # the sky, and its light. Add a sun() for shadows. power is the light it gives, seen is how bright it looks in the picture. One doesn't change the other: at night turn both down, about .03
strand('sheets', [(0, 0, 3), (.1, 0, 1), (.5, .2, 0)], .8)                              # bends a long straight model along a line: ropes, chains, hoses. The line may be a function of the frame
rag(lambda f: (1.2 + .2 * math.sin(f / 9), .4, 1.4), 1, 60, into=(0, 1, 0), m=mat('sheet', 'cloth', '#b9b6a8'))      # a real cloth under a hand that wipes: it hangs, folds and swings by itself. Keep the palm 2.5 cm behind it with touch(), and the fingers flat
B = Bits(); B.box((1, .1, .1), (0, 0, 2), WOOD); B.bar((0, 0, 0), (0, 0, 2), .01, IRON); B.done('bars')      # hundreds of small parts as one fast object
```

## People

```python
p = actor('prisoner', 1.80, (2, 1), 90)            # file, height, place, the way they face
p.play('wipe', 1, skip=.5)                         # a movement from frame 1. Leave out its first half second
p.play('run', 90, face=270, skip=2.4, blend=8)     # the next one takes over within 8 frames, from where they are
p.feel('m_gestic_listen_nervous_01', 40)           # the face of another movement, while the body goes on with its own
```
**Faces are alive.** The free movements bring their own: people blink, look around, talk, laugh and worry, and their eyes go to what they `look` at a moment before the head does. So choose the movement for the face too: `m_gestic_talk_angry_01` for an argument, `f_gestic_listen_sad_01` for bad news. With `feel` somebody who sits or walks gets the face of any of them. Fetch it first, like every movement. Then go close: a face that changes says more than a gesture.

`play` takes `at=` to put them somewhere, `loop=True` for people who only stand there, `mirror=True` to swap left and right, `speed`, `hold=2.3` to stop at a moment of the clip, `veer=-40` to turn a run on the way, `travel=(1, 1, 0)` to keep a climb at one height while `shift({1: (0, 0, 0), 40: (0, 0, -3)})` moves them.

A movement never fits your scene exactly. These go on top, from one frame to another:

```python
p.touch('R', (1.2, .4, 1.1), 40, 90, palm=(0, 1, 0), fingers=(0, 0, 1))     # the palm stays on a point, or on f -> point. palm and fingers are directions in the world
p.touch('L', (p, 'LeftLeg', (0, .06, .06)), 1, over=0)      # or on somebody: here their own left knee, 6 cm in front and above
p.look(other, 30, 80); p.look((3, 9, 1), 80)       # eyes and head turn. A person, (person, 'hand.R'), or a point
p.stand_on('L', (0, 0, .4), 20); p.bend('back', 40, 70, forward=25)      # back chest waist neck head hips
p.grip('R', 'hold', 38)                            # open relaxed hold grip fist point pinch. Or five numbers from 0 to 1: thumb and each finger
p.carry('R', cloth, 40)                            # a thing goes along in the hand
p.wear(hat, 'top', at=(0, 0, -.05), tilt=4)        # hats, glasses, scarves, packs: top eyes neck chest back waist. Built round (0, 0, 0), front to the south. at is to their left, forward, up
p.eyes_shut(1, 90)                                 # asleep until frame 90, then they wake up
p.spot('head', 60)                                 # where a part of them is: head eyes chest hips hand.L hand.R foot.L foot.R, and pinch.R, between thumb and first finger
```
**What is already going on when a shot begins needs `over=0`** (or `blend=0` for `play`). Then it is there on exactly that frame. Everything else arrives over the frames after `start`, and a shot would open with an arm on its way.
Feet that rest on the ground are kept from sliding, and every step is heard by itself. Generated movements don't move the fingers, so set `grip`.
Hands and feet go to their spot last, so it doesn't matter in which order you write these lines. An arm reaches about 60 cm from the shoulder: when the spot is further away, `look` says FIX and by how much.
Elbows find their own way, down and a little out. `elbow=(-.5, 0, -1)`, a direction in the world, is for when something is in the way.
`look` follows everybody through the whole shot and says when a body, an arm or a leg goes through something, when somebody walks through a table, and when feet hang in the air. It can't see whether a movement looks natural. `look --shots name --steps` shows one shot in twelve pictures: use it for every shot in which somebody does something with their hands.
Look at a landing, a fall or a sudden stop four frames apart. The body has to give way in the same moment it hits something.

### Things people do that no movement has

Nobody in the library gives, takes, carries, points, climbs, jumps or falls. Play somebody who stands, sits or walks, and put it on top.

**Handing something over.** Each hand gets its own edge of the thing, and `'as it is'` takes it over without a jump:
```python
a = actor('business_male_03', 1.8, (-.4, 6), 90); b = actor('business_female_03', 1.7, (.4, 6), 270)
a.grip('R', 'pinch'); a.carry('R', note, 1, 60, at=(.07, 0, .01))
a.touch('R', through([(-.3, 5.75, 1.0), (-.18, 5.8, 1.12), (-.06, 5.88, 1.18)], 1, 40), 1, 70, palm=(0, .3, 1), fingers=(1, 0, 0), over=0)      # through: one flowing way past some places
b.touch('L', (.08, 5.88, 1.18), 34, palm=(0, .2, 1), fingers=(-1, 0, 0), over=20); b.grip('L', 'pinch', 48); b.carry('L', note, 61, at='as it is')
b.look(note, 20); a.look((b, 'eyes'), 1, over=0)
```
Put nothing between the two, keep both hands at chest height and the elbows low. An arm that has to go over a chair or a table looks like a hose. Picking something up works the same way: the hand arrives, then `carry(..., at='as it is')`.

**A bag, a bucket, a lantern:** build it round its handle, so that (0, 0, 0) is where the hand holds it. It hangs straight down and swings with their steps, and that arm swings less:
```python
p.grip('L', 'grip'); p.carry('L', bag, 1, hang=.35)      # how long it hangs, in metres
```
**A flashlight:** they hold it, and it follows whatever you point it at, also while they walk. Leave the beam out of a shot in which the camera stands where they stand: `hide=[guard, t['beam']]`.
```python
t = torch(power=140); guard.shine(t, {1: (1.2, 5, .7), 70: (1, 1.9, .6), 118: bed_head})      # a point, a person, an object, or places at frames to sweep the light. hand='L' for the other hand
```
**A telephone at the ear, with its wire.** For somebody who faces south:
```python
a.touch('R', (a, 'head', (-.095, 0, -.02)), 90, palm=(1, 0, 0), fingers=(0, .1, 1)); a.look((0, 0, 1.5), 90)
cord(lambda f: [a.spot('hand.R', f), a.spot('hand.R', f) + V(-.05, 0, -.3), (-.9, 6, .8)], .004, mat('wire', 'rubber', '#151515'), 90, 140)      # wires, threads and ropes that move
```
**Falling, jumping, tumbling:** `leap` does all of it. They lean out over their toes, let go, and tumble:
```python
c = actor('business_male_03', 1.8, (3, 6), 180); c.play('m_idle_breathe_01', 1); c.leap(40)      # at frame 40 they leave the edge. push=1.6 up=0 spin=140. up=2 is a real jump, minus is backward
```
Stand them with their toes at the edge: `at` is the middle of their feet, so 12 cm from it. For anything else, `shift` says where the whole person goes and `tip({40: 0, 60: 250})` how far they are turned, in degrees, forward, or `(forward, left, round)`.
In real time a body is out of the picture in half a second. Film a fall from the side and from far enough away to follow it for a whole second. The landing itself is never shown.
**Stairs, ladders, rough ground:** a walk is made for flat ground, and its feet go through steps. Give each foot its own step with `stand_on`, or show them from the waist up.

Something that changes along the way, such as the direction of a palm: `glide({40: (1, 0, 0), 60: (0, 0, 1)})` gives a function of the frame.

**A handshake, a rope, a door handle:** give both hands the same point, as a function of the frame. `lambda f: (0, 1.35, 1.09)`.

**Somebody in bed**, on a stretcher or on the ground lies down with `lie`, and a blanket falls over a still copy of them:
```python
cot = bed((0, 3, 0), 180, blanket=None); s = actor('male_adult_02', 1.8); s.lie((0, 2.97), head=0, on=.51); s.eyes_shut(1)      # at is where the hips are: 1 m from the headboard. They breathe: fetch m_idle_breathe_01 or f_idle_breathe_01
c = frozen(s); c.location = (0, 2.97, 0); drape(1.4, 1.45, (0, 2.64, 1.1), M('wool'), over=[cot['mattress'], c]); [setattr(q, 'hide_render', True) for q in [c, *c.children]]
```
**A crowd:** five models, each `actor(..., tint=(hue, strength, brightness), light=.3)` with its own movement, `skip` and `mirror`. Up to about 60 of them can move. For the rest, `frozen(p, f)` gives a still copy that `clone()` repeats for nothing. Put those furthest away.

## Before you build the scene

Put every model you fetched next to each other in a test place, with a person beside them, and look at it. You will see at once which one is the wrong size, faces the wrong way or looks cheap. Throw that one out.

Then check every movement the same way: one person, five frames of the clip side by side. Write down the second in which the useful part starts and ends.
