# Finding the film in a story

A true story is years long. The film is 30 seconds. You are looking for **one moment that a camera could have filmed**, where something isn't what it seems.

## Find the moment

Read until you know the story well, then list five moments someone could have photographed. For each, answer:

1. What does it look like? Name an object, a pair of hands, a place.
2. Who in the scene doesn't know something that matters?
3. What is the one fact that changes how the picture looks?

Pick the moment where the third answer hits hardest. Usually it is smaller than the famous part of the story. The escape from Alcatraz is famous for the raft. The film is a guard giving a sleeping prisoner a push, and the prisoner's head rolling onto the floor.

Good signs: an ordinary object doing a strange job, a person doing their job properly and being fooled, a decision made alone, something found the next morning. Bad signs: a long journey, a crowd, a court case, a plan being explained.

## Check it

- Two sources for every fact you say **or show**. At least one should be close to the event: a court file, an agency's own page, a museum, a report from the time, an interview with someone who was there.
- Popular videos and listicles repeat each other. They are leads and not sources.
- Write down under `invented` in `film.json` what the sources don't tell you. The colour of a wall is yours to choose. What someone said is not.
- Some newspapers and agencies don't let Claude open their pages. Leave those alone and find the same fact at an archive, a museum, a court or another paper. Don't cite a page you couldn't read.
- Watch for numbers and dates that differ between sources. Use the one the closest source gives, or leave it out.

Keep each one in `film.json`. `line` is copied word for word from the narration, and can be one sentence, several in a row or part of one:

```
{"line": "a man is cleaning a window", "by": "Evening Star, 3 Sep 1935", "url": "...", "words": "what it says there"}
```

A date, a place or a time you put on the picture with `label` needs a source as well: the same thing with `"label": "..."` in place of `"line"`.

Some agencies, such as the FBI, refuse automated readers. Don't work around it. Look for the text of the same released file in an archive, a court decision or a newspaper of the time, or ask the person to open the page.

`voice` refuses to run while a sentence has fewer than two. Two pages of one site count as one source, and so do two articles that copy the same report. Newspapers in one archive count separately when `by` has each one's name and date. A sentence that only repeats what another one said gets `"by": "nothing new"` and the reason in `words`. Don't use that for a detail you couldn't find twice: change the line. A good detail with one source is how films get things wrong.

## Write it

70 to 80 words, which with its pauses is about 30 seconds. Read it aloud in your head at a calm speed.

**Start with something you can see.** Not the year, not the man's name, not "this is the story of". The first line should make someone want to know what they are looking at.

**Hold back the fact that changes everything** until about two thirds of the way in. Everything before it should be true and should make more sense afterwards. Don't hint that a surprise is coming.

**Short, plain sentences**, mostly eight to fourteen words. Present tense. One thing per sentence. If a sentence has two commas, it is probably two sentences.

**Say what happened, not what it meant.** No moral at the end, no "little did he know", no "changed history forever". The last line is one more fact, and it should be the one people repeat to someone else.

**Let the picture do its half.** If we can see it, the voice doesn't describe it. The voice says what the picture can't: how many, for how long, what he believed.

The narration of the film in `examples/alcatraz`:

> A guard walks the cellblock at night, counting heads. Frank Morris is in his bunk, with the blanket pulled up. The guard counts him, and walks on. All night, Morris never turns over. In the morning, he still hasn't moved. So a guard reaches through the bars and gives him a push. His head rolls off the bed, hits the floor, and the nose breaks. It's a painted dummy, with real hair from the barbershop floor. Frank Morris has been gone since the night before.

The first half is a man doing his job. The second half is the same bed, and now it means something else. Every line is true the first time you hear it, and none of them says a surprise is coming.

**Pauses are part of it.** `[0.8]` in the narration is a silence of 0.8 seconds. It takes the place of the usual .42 between two sentences (`gap` in `film.json`), so `[0.3]` makes one shorter. In a recording it only makes a pause longer, never shorter. Put one before the turn. `lead` is the silence before the first word, .9 seconds. Keep the last two seconds of the film free of words: `tail` in `film.json` does that.

## Before you go on

- Could a twelve-year-old retell it after hearing it once?
- Cover the last third. Does the first part make you want to know?
- Is there one picture in it nobody has seen before?
- Is every line backed by a link?
