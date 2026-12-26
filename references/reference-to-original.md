# From a Reference to Your Own Piece

Use this guide when someone likes a professional video and wants work of the same quality without copying it. It joins two other guides: `video-cloning.md` for the picture and `song-from-reference.md` for the sound.

The order that worked on a finished 31 s vertical piece:

1. Clone the reference in full, as practice.
2. Write down how it works, in your own words.
3. Build a new concept on those rules.
4. Finish the song before animating.
5. Draw three stills, get them approved, then animate in short stretches.
6. Tie every movement to a hit in the song.
7. Add sound effects last and balance them against the song.

## 1. What the clone is for

A full clone teaches timing, spacing and blur at a level that watching cannot. It also shows whether your tools can reach that quality at all. Clone everything once, including transitions. Picking only the nice moments hides how the shots connect.

The clone stays private. Its song, logos, names, faces and jokes belong to the maker. What you may take into new work:

| Take | Leave |
|---|---|
| Hold lengths, easing, overshoot, blur amount | The song, its melody and its samples |
| How a shot hands over to the next one | Signature gags and the exact shot order |
| How busy the frame is, how much stays empty | Logo, typeface pairing and palette as a set |
| Where sound and picture meet | Text, characters, brand marks |

If you publish a making-of, credit the maker, use short excerpts without their song, and ask first when you can.

## 2. Questions to answer after cloning

- What is the hero, and what job does it do in each shot? In the reference that started this guide a plain dot became a letter, a switch, a ball and a cursor.
- Where does the hero leave each shot, and where does it enter the next one? Write the two positions down. They should match, or the jump should have a cause.
- How often does its size change?
- How many things happen at once? One event at a time is common in good work.
- What does the text do when something touches it?
- Which hits in the song have no matching movement? Those gaps are choices too.

## 3. Concept rules that survived review

- **Give the hero a job in every shot** (`kinearc shots` checks it). A hero that floats in the middle while backgrounds change was the weakest scene we made. It improved when the hero was swallowed, shrunk, launched and caught.
- **Every change of world needs a cause.** If the frame flips upside down, show what turned it, such as a snow globe being turned over.
- **Text has to take part.** Letters can be printed, stepped on, lit or carried. A title that only appears reads as an afterthought.
- **Readability beats the clever path.** A sentence bent along a pipe could not be read. The same sentence set as a paragraph, held for about a second with a still camera, could.
- **Change the location** when the owner says the piece feels stuck. Adding effects to the same place did not fix that for us.
- **Do not reuse the reference's gags.** List them and check the storyboard against the list.
- **Replace the weakest scene** before showing the storyboard. It is often the first idea you had.

Show three finished stills before animating. They settle palette, scale and lettering before any animation is written. When the owner rejects a detail twice, stop polishing it and go back to the version they liked.

### Pixel art worlds
- One canvas, one pixel size, whole-number enlargement. Do not rotate or scale sprites; draw the object again for each size.
- Reflections are the same object mirrored on the waterline, drawn in the same frame. Floating objects sit partly under the line, otherwise they seem to stand on glass.
- To remove an object from a character's hand, erase only that object. Redrawing the hand rarely matches the original artist.

## 4. Movement and music

Keep one file of hit times and let everything read it: animation, camera, light, effects. `kinearc song` writes it as `hits.json`. For a finished track, `kinearc ear map` gives a first version.

- **Land on the hit.** The contact frame belongs on the sound, so the jump starts earlier. Work backwards from the landing.
- **Give weak hits a visible answer.** A thin ring spreading from the contact point works better than shaking the camera on every beat. Save shakes for the few big hits.
- **Let the world play too.** Windows that move like an equaliser, a line that vibrates like a string, a sky that lights up for a moment, a camera that advances one step per beat. This did more for the feeling of sync than more hero moves.
- **Two characters, two instruments.** Let one follow the kick and bass and the other the melody and hats, with different paths, and bring them together on the same hit. If they are meant to meet, the times must be equal. Half a second of delay reads as a mistake.
- **Use the silence.** Freeze or dim the picture when the song drops out, just before the biggest hit.
- **Loop from rest.** Start and end at zero speed in the same pose, so the first frame is sharp and the seam disappears.

Check it:

```bash
python scripts/kinearc_cli.py beat-sync out/final.mp4 --hits out/song/hits.json
```

`match` says how often a hit shows a sharper change somewhere in the picture than a moment between hits: 0.5 is chance, and `kinearc check` wants 0.65 when there are 8 hits or more. Hats do not count. `weak` lists the hits to look at first; in a good piece about a quarter of them still land there. A small median offset is fine. `loop_seam` should be no larger than `typical_change`.

The number does not see everything. A hit can score well because something moves in a corner. Look at the frames around each weak and each important hit.

## 5. Finding the last faults

Whole-frame error says a clone is fine while an i-dot is missing its bounce. When the owner still sees differences, the measurement is too coarse:

```bash
python scripts/kinearc_cli.py micro-audit reference.mp4 clone.mp4
python scripts/kinearc_cli.py micro-audit reference.mp4 clone.mp4 --loupe 839,840,841 --box 560,980,800,1200
```

For original work there is no reference to compare with, so inspect it in other ways:

- Contact sheets of every important hit: two frames before, the hit, two and six frames after.
- The largest and smallest position of the hero, to catch it leaving the frame.
- Crops at full size around text, edges and glow.

When a fault is found by the owner and not by the tool, add a check for it before fixing it.

## 6. Working with the owner

- Show something at each step: stills, 9 seconds, 16 seconds, then the whole.
- Offer two or three versions that differ clearly, name the difference, and recommend one.
- "Cheap", "not tidy" and "not in sync" are measurements you have not made yet. Turn each one into a number or a frame before changing anything.
- When someone picks a take, build on that exact take. A new take from the same recipe is a different thing.
- Keep every delivered version and its code until the piece is approved.
