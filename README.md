# 3D documentary, from one sentence

![Shots from a film about D.B. Cooper, made with one sentence](media/preview.gif)

*Made from one sentence, with free models only: "Make a 3D documentary about D.B. Cooper, the man who jumped out of a plane with $200,000."*

You type a true story. Claude checks the facts, writes the script, finds real 3D models for the places and the people, builds and films every scene in Blender, adds the voice, music and captions, and hands you a finished 30-second film.

```
Make a 3D documentary about the Great Train Robbery
```

That's the whole prompt.

> **Want to build a channel with this?** That's what I teach in **[Black Curtain University](https://www.skool.com/black-curtain-automations-1338)**, my community on Skool. Planning a faceless channel, writing hooks, original stories, and two more Claude skills: low-poly shorts and 3D cartoon shorts. $79 a month. This skill is free either way.

## What you need

- **[Blender 5.2](https://www.blender.org/download/)** or newer. It's free.
- **A computer with a graphics card**, or a Mac with an M chip. It works without one, but a film can take all day.
- About 6 GB of free space while it works, and an internet connection. It downloads the models it needs.
- 16 GB of memory or more. A crowd or a whole street needs the most.

## Get it

1. Install Blender. You don't have to open it.
2. Open the Claude app and go to the **Code** tab. Pick any folder for your films.
3. Paste this:

```
Download https://github.com/its-renzo/3d-documentary/archive/refs/heads/main.zip and put the folder skills/3d-documentary from it into the .claude/skills folder in my home folder. Then check that Blender is installed.
```

4. Start a new session, type your story, and send it.

<details>
<summary>Other ways to install it</summary>

**By hand.** Press the green **Code** button on this page, then **Download ZIP**. Copy the folder `skills/3d-documentary` to:

- Mac: `~/.claude/skills/3d-documentary`
- Windows: `%USERPROFILE%\.claude\skills\3d-documentary`

**As a plugin**, in Claude Code in a terminal:

```
/plugin marketplace add its-renzo/3d-documentary
/plugin install 3d-documentary@its-renzo
```

</details>

## Make a film

Type a sentence. A few that work:

```
Make a 3D documentary about the man who sold the Eiffel Tower
```
```
/3d-documentary Stanislav Petrov, the man who didn't start a nuclear war
```

The first time, Claude asks if it may download a free voice, about 230 MB. After that it works on its own. Set the mode next to the message box to **Auto** if you don't want it to stop and ask for permission, then go do something else.

**How long it takes:** The film at the top of this page took 2 hours and 44 minutes from the sentence to the finished file, on a Mac with an M5 Pro chip. A bit more than an hour of that was rendering.

It times your computer before it starts and tells you. An older laptop can need the whole night, so leave it plugged in with the lid open. It keeps itself awake.

You can ask for changes afterwards. "Make it darker in the cell." "Show the empty bed again at the end." Only the shots that changed are rendered again, and a change to a sound or the music takes a minute. A different voice or different words means rendering all of it, because every shot is timed to them.

**The people and the furniture are free too.** Claude fetches them while it works, from two libraries that allow any use. If you've connected a 3D service such as Higgsfield, Meshy or Tripo, it can also make the one person or thing nobody has. It asks before it spends anything. You can put your own models in the film's `models` folder as well.

There are nine free narrators, American and British, men and women. Ask for one in your sentence. You can also give it your own recording, or a voice from a service you've connected to Claude, such as ElevenLabs or Higgsfield. The narrator in my video is from ElevenLabs.

## What it does

1. **Finds the story.** One moment a camera could have filmed. It won't record a line until it has two sources for it, and you get the links.
2. **Writes the script.** About 75 words. It starts with something you can see and holds the twist back.
3. **Plans the shots.** Few cuts, slow camera, one job for each shot.
4. **Gets the real things.** Furniture, brick walls, floors and skies from Poly Haven. Over a hundred people who blink, talk, laugh and look around, and more than four hundred movements for them, from Microsoft Rocketbox. What nobody has, it builds.
5. **Builds and films it.** Rooms, streets, light and cameras, all in Blender. No stock footage and no AI video.
6. **Checks its own work.** It draws a floor plan of every shot, takes test pictures and looks for hands that miss what they reach for, a leg that goes through a table, someone sitting through a desk, a phone floating in the air, a camera behind a wall, flicker and black frames. It fixes those and looks again, and it won't hand over a film that fails.

`examples/alcatraz` is a complete film you can open and change.

## Good to know

- Films are widescreen, about 30 to 35 seconds, with English narration.
- People are chalk-white, like in the big 3D documentaries. It's the style, and it means nobody real is copied.
- The free people wear today's clothes. A suit, a uniform or a skirt suit works for most of the last hundred years. For a Roman soldier you need a 3D service or a model of your own.
- It's meant for true stories. It shows what came just before or after something violent, not the violence.
- The look of a room is a guess when the sources don't describe it. Claude tells you which parts.
- Check the facts yourself before you publish. The links are in `film.json`.
- The films are yours. No credit needed.

## If something goes wrong

Tell Claude what you see. It has a page of fixes in `references/trouble.md`. If the film stops halfway, ask it to carry on and it will.

Tested on a Mac with an M5 Pro chip, macOS 27 and Blender 5.2.5. Not tested on Windows or Linux yet. If you try it there, tell me how it went in the issues.

## Credits

- Furniture, surfaces and skies: powered by [Poly Haven](https://polyhaven.com/), public domain (CC0). If you make a lot of films, [support them](https://www.patreon.com/polyhaven).
- People and movements: [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), MIT License, copyright (c) 2020 Microsoft. None of it is in this repository. Claude downloads what a film needs, and saves the license next to it.
- The simple people in the distance are shaped from the [MakeHuman](http://www.makehumancommunity.org/) base mesh and clothes, public domain (CC0).
- The voice is [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0) through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) (MIT). It isn't in this repository. It is downloaded to your computer if you say yes.
- [Blender](https://www.blender.org/) does the rendering.

The skill itself is under the [MIT License](LICENSE).
