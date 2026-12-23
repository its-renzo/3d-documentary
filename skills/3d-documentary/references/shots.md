# Directing it

These come from taking the big 3D documentary channels apart frame by frame. They are why those films feel expensive, and none of it needs a bigger computer.

## The plan

Five to seven shots for 30 seconds. Each does one job and lasts 3 to 7 seconds. If you can't say in one sentence why a shot is there, cut it.

Give the viewer a different size every time: a wide so we know where we are, a medium so we know what someone is doing, a close one on the thing that matters. Two shots of the same size in a row look like a mistake.

**Put the camera where somebody or something would be.** In the guard's place at the bars. On the desk by the phone. Behind the wall, where he can't look. The strongest choice you have is what the viewer can see that the person in the scene can't.

**The picture arrives with the word, or just before it.** Start the shot on the word, or half a second early if the viewer needs a moment to understand it. Things happen on the word that names them: `when('glove')` is what makes it feel directed.

**The turn gets its own shot.** The moment the story changes, cut to something new and hold it. Quiet before, one sound on it.

**What the whole story is about has to be seen.** The jump, the push, the hand in the pocket: a stranger needs most of a second to read it. Film it from the side, across the picture and not towards the lens, with a plain background behind it. If it is over faster than that, step back or slow it down.

**Bring something back.** The last shot should be a place or an object we saw earlier, and now it means something different. Same angle, one thing changed, is the best ending there is.

## The camera

- Slow. A push of 30 to 60 cm over a whole shot, or a slide past something in the foreground. It never whips, orbits or flies through walls. Once in a film it may travel: pull back from a face until the whole room explains it, or fall with someone who falls.
- Long lenses. 50 to 85 for people and objects, 28 to 35 only for wides.
- At the height of a person in the scene, or lower. Looking down from a corner of the ceiling makes it a doll's house. Do that once, on purpose, or never.
- Something close to the lens and out of focus on one side, a door frame, a lamp, a shoulder, makes it feel like someone is there.
- Leave room in the direction someone looks or moves.

## Light

Decide where the light comes from before anything else, and make it something in the scene: a lamp, a window, a torch, a screen, the moon. The thing that matters stands in it. Everything else falls away into the dark but never to black: a colder, weaker light from behind draws the edges.

One colour in the film is strong, and it belongs to the thing the story is about. A green signal, a red folder, a yellow raincoat. Keep the rest grey, brown, blue-grey.

`mood('dark')` or `mood('dim')` for most stories. `mood('bright')` only for open daylight.

## People

Go close. In at least half of the shots a face, a pair of hands or one object should fill most of the picture, with everything behind it out of focus. That is what the big channels do, and it is what makes a film of plain figures look expensive.

The people from `get` have living faces: they blink, look, talk, laugh and worry (`models.md`). Choose the face as carefully as the movement, and let the camera see it change. Then let the rest of the body say the same thing. A head that turns. A hand that stops halfway. Shoulders that drop. Give every person one clear action per shot and time it to a word. Someone who only stands there needs a reason: listening, waiting, watching. Even then let them look at something and shift.

If a story turns on something being picked up, pressed, opened, signed or hidden, film the hand. Keep the way free: no reaching across a chair, a table or another person, and nothing further away than a bent arm. If an action looks awkward in `look --steps` after two tries, film the moment just before it and the moment just after it, and cut in between.

Put people in the frame at the start of the shot, already doing it. Start walks before the cut and end them after it.

Check who is there. If the sources say four men, show four. Extra figures doing small ordinary things in the background make a place feel real.

## Places

A stranger should know where they are in half a second. That comes from the few objects only that place would have: the wall of clocks, the row of tin cups, the signal levers. While you research, look for descriptions of the real place: plans, museum pages, what the captions under photographs say. Build what makes it recognisable, and note the rest under `invented`. If the person gives you photographs, study those first.

Then fill it. Twelve different things at least, at three distances. Things people leave behind: a coat on a hook, a half-full cup, papers not quite straight, a bin. Nothing exactly parallel, nothing brand new.

Outside, always use `far()` so distance fades, and put something on the horizon.

## A shot list that works

```json
"plan": [
  {"shot": "cell",   "words": "The guard counts…", "see": "torch beam slides along the bars, a shape in the bunk",
   "camera": "in the corridor at the guard's height, slow slide past his shoulder", "moves": "his arm raises the torch on 'light'",
   "light": "torch, warm. Cold strip from the end of the corridor behind him", "why": "we believe what he believes"}
]
```
