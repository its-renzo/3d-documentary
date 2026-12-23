# When something goes wrong

**`STOPPED: scene.py line 41`** The line in your scene is shown. If it says `(inside kit.py …)`, the values you passed are the problem, most often a missing coordinate or a wrong name.

**There is no narration yet.** `look` works without one, for trying a place, a model or a movement: ten silent seconds, with plain frame numbers instead of `when()`.

**`The narrator never says "…"`** `when()` needs the words as they are spoken, in order. The message lists them all.

**A hand falls short.** `look` says by how much. Arms reach about .65 m from the shoulder. Move the person closer (`at`), lower or raise the target, or let them lean first with `key(f, spine=(20, 0, 0))`.

**`head is turned 110 degrees`.** A neck stops at about 80. Turn the feet or the chest as well: another `face`, or `bend('chest', round=30)`.

**A hand goes through something.** Aim for the surface, and set `palm` to face it. For a cup or handle use `part='grip'`.

**`'torch' in the guard's hand goes through 'door'`.** What they hold is longer than you think. Stand them further back, or aim past the edge. Paper, cloth and cords are left out, because they bend.

**A person faces the wrong way.** `face` is a compass angle: 0 is +Y, 90 is +X, 180 is −Y. Or pass a point: `face=(2, 3)`.

**A person from the models folder stands wrong, slides or floats.** Draw them alone with `--at` on three frames of the movement. `skip` leaves out a slow beginning, `hold` stops before a bad end, `travel=(1, 1, 0)` keeps them at one height. If the arms look twisted, the movement was made for another skeleton: take another one.

**A model is far too big, lies on its side or faces away.** Models from a 3D service have no size and no front. Give `high=` or `long=`, and `front=` for the direction it points in its file. Things from Poly Haven have their real size already.

**`did not answer`** The download site or the connection is down. What was fetched stays. Run the same command again.

**The shot is black, or something is in the way.** Read the LOOK lines. Usually the camera is behind a wall: move it, or add `hide=[rm['S']]`. Look at that frame with `--at`.

**Everything is too bright or too dark.** Exposure is worked out from the middle of each shot. Use `mood()` for the whole place and `light=` for one shot. If one lamp burns out, lower its power and not the exposure. A `glow` above 2 is white at night.

**A lamp shows as a bright ball.** That is its bulb. Turn the camera, lower the lamp's `flash()` value, or put it behind something.

**It looks empty or like a toy.** Too few things, too clean, or the camera is too high. Add wear (`wear=.6, dirt=.6`), add objects at three distances, lower the camera, use a longer lens.

**Flicker after rendering.** `check` measures it. Make the main light in that shot larger (`soft(... size)`, `bulb(... r)`), take out `haze()`, or render that shot with `--quality best`. Small bright lamps far behind the focus shimmer too: make them bigger, weaker and nearer.

**It takes too long.** `--quality fast` is about half the time. `haze()`, `smoke()` and hundreds of leafy trees are the slowest things. Close other programs. A computer without a graphics card will need many hours.

**It stopped halfway.** Run `render` again. Finished frames are kept unless the scene changed. If it stops again near the same place, the computer ran out of memory: close other programs, and don't render two films at once.

**Blender shows an error about compositing or an unknown socket.** The Blender version is too old or too new. This was made and tested with 5.2.
