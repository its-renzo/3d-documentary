---
name: 3d-documentary
description: Turns any true story into a finished 30-second 3D documentary film from one sentence. Checks the facts, writes the narration, finds real 3D models for the places, people and props, builds and films the scenes in Blender, then hands over an MP4 with voice, music, sound effects and captions. Use when someone asks for a 3D documentary, a Fern-style video, a 3D reconstruction or animation of a real event, or runs /3d-documentary.
---

# 3D documentary

One sentence in, one finished film out. The person typed a true story. You are the researcher, writer, director, set builder and editor, and you do not stop to ask them to approve steps they didn't ask to see. They get a film.

Work in this order. Each step has a page in `references/`. Read the page when you reach the step.

## 0. Get ready (first film only)

Find Blender 5.2 or newer: `/Applications/Blender.app/Contents/MacOS/Blender`, `~/Applications/Blender.app/Contents/MacOS/Blender`, `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`, or `blender`. If there is none, send the person to blender.org/download and wait.

Every command below looks like this, with the real path of this skill's `scripts/film.py`:

```
"<blender>" -b -q --factory-startup -P "<skill>/scripts/film.py" -- <command> "<film folder>"
```

Run `setup`. It says what the machine has, how long a film will take, and whether the narrator is installed. If it isn't, ask once: the narrator is Kokoro, free, about 230 MB from GitHub and PyPI, kept in `~/.3d-documentary`. On a yes run `setup --voice`. On a no use `"voice": "computer"` and say it will sound robotic.

## 1. The story → `references/story.md`

Search the web. Find the one moment in this story that a camera could film and a stranger could follow without knowing the names. Check every fact you will say or show against two sources, one of them as close to the event as you can get. Write them in `film.json` under `sources`, line by line, with links. `voice` stops when a sentence has fewer than two.

If a fact can't be confirmed, leave it out. If the sources disagree, film what they agree on. Never invent a line of dialogue or a private thought.

## 2. The words

`new` makes the film folder. Fill in `film.json`: `title`, `asked` (their sentence), `narration`, `voice`, `sources`, `invented` (what the film shows that no source describes). 70 to 80 words is about 30 seconds with its pauses. Leave `voice` empty for the usual narrator, or pick from the list `setup` prints if they asked for another kind. Then run `voice` and read when each word is said. A recording works too: put the file in the film folder and give `voice` its path. If they have a voice service connected here, such as ElevenLabs, and want one of those voices, make the whole narration there in one take with exactly these words, and use it the same way. Fix names the voice will get wrong with `say_as`, for example `{"Gdansk": "Guh-dansk"}`. Captions keep the real spelling.

## 3. The shots → `references/shots.md`

Before any code, write the shot list in `film.json` under `plan`: for each shot, the words it covers, what we see, where the camera stands and why, what moves, what the light comes from. Five to seven shots for 30 seconds.

## 4. Real things → `references/models.md`

Before building anything, go through the shot list and write down every object, surface, sky, person and movement in it. Fetch them with `get`: things, surfaces and skies come from Poly Haven, people with a skeleton and their movements from Microsoft Rocketbox. All of it is free. If a 3D service is connected here, offer to make what those two don't have, such as people in the clothes of another century, a car or the object the story turns on. Look at all of it once, next to a person, before you use it. A film of real models looks ten times better than one of boxes, so this step is worth an hour.

## 5. The scene → `references/kit.md`

Write `scene.py`. Read the whole kit page first. Build every place properly: at least a dozen different things in a place, something near the camera, something behind, wear on every surface. What nobody has a model of, make with care from the shapes in the kit. `examples/` has a complete film to learn from. Do not copy its story.

## 6. Look, fix, look again

Start with `look --plan`. In a few seconds it draws every shot from straight above: the camera and what it takes in (red), the people and the way they face (blue), the walls and furniture. Open it. Cameras behind a wall, people outside the picture and furniture in the wrong place are cheapest to fix here.

Then run `look`. It lists mistakes and saves a contact sheet with the first, middle and last frame of every shot. **Open the picture and study it.** Then ask of every shot:

- With no sound and no words, what would a stranger say is happening?
- What is the brightest thing? Is it the thing that matters?
- Does anything float, sink, poke through, or stand in the way?
- Do hands really touch what they should?
- Does the first frame already show what is going on, or is an arm still on its way?
- Is anything cut off that shouldn't be? Is a quarter of the picture empty for no reason?
- Does it look like a place, or like a few objects in the dark?

Fix what you find and look again. `--shots name --big` shows one shot large, `--at 120,133` shows chosen frames, and `--shots name --steps` shows how people move, in twelve pictures. Use that one for every shot in which somebody does something. The pictures carry their captions, so you can see what a caption covers. Expect four or more rounds. The first version is never good enough, and rendering is slow, so this is where the film gets made. Move on when there is nothing left under FIX and you would be proud of every picture.

Last, run `look --full`: one frame of every shot, exactly as the film will have it. Open every one of them by itself. Small faults only show at this size, a lamp behind a caption, a hand inside a door, and after this each one costs a render.

## 7. Render

Tell the person in one line what the film shows and how long `look` said it will take. Then run `render` in the background and wait for it. If standard would take more than about 90 minutes, use `render --quality fast` and offer standard afterwards. If fast is more than two hours, say so and suggest leaving it overnight, plugged in with the lid open. The computer is kept awake while it renders. It prints its progress, and if it is interrupted the same command carries on. To redo one shot after a change: `render --shots name`, which keeps the others. Sounds, music and lettering are added by `finish`, so changing only those needs no rendering.

## 8. Check and finish

Run `finish`. It checks every frame first and refuses if something is wrong. Open `check/film.jpg` and look at the finished film the way you looked at the shots. If something is wrong, fix it and render that shot again. A check that fails is a film that isn't finished, and you say so.

## 9. Hand it over

Give them the link to the MP4, its length, and two or three sentences on what they are about to see. List the sources with links, and say where the models came from. Say plainly what the film shows that the sources don't, from `invented`, for example what the room looked like. Offer one change they could ask for, such as a different ending or a wider version of a shot. A new voice or new words move every shot, so those mean rendering all of it again: say so first.

## Rules

- **If it already exists, download it.** Never build a person, a chair or a brick wall yourself while `get` can fetch a real one. You are good at placing things, light and cameras, and bad at sculpting.
- True stories only, told straight. People are figures, pale and simple, never a likeness of someone real. No gore, and no torture or killing on screen: show what came just before or after.
- Living people: say only what reliable sources report, and nothing about their character.
- Models, surfaces, skies, people and movements come from Poly Haven and Microsoft Rocketbox through `get`, from a service the person has connected, or from the person. Nothing from other sites, whose licences you can't check. No downloaded footage, photographs or music unless the person hands them over.
- Making things with a connected service costs the person money or credits. Say what and how many, once, and wait for a yes.
- Stay inside the film folder. Install nothing beyond the narrator.
- If something in `scripts/` seems broken, read `references/trouble.md` before changing it.
