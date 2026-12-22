# Lessons

One film is finished and the next one is in production. These are the mistakes that cost the most time,
and what catches them now. Some of the fixes are new and I don't know yet how well they work. I say so
where that's the case.

The sound and variety scripts are in this repository, with tests. The ones for hands and movement only
work with my 3D scenes, so I just describe them.

## 1. A boring chapter can pass every check

Every shot in the chapter was fine, but the whole thing was dull. It was mostly flat 2D animation with
people who barely moved. There was no real footage for minutes, and almost no maps or diagrams.

The agents didn't see it because they plan and check one shot at a time. You only notice this kind of
boredom when you watch the shots one after another.

Now a script reads the chapter plan before anything is built. It counts the graphic techniques, how much
real material there is and where, and how long one kind of shot goes on. If the plan doesn't pass, nobody
starts building. The minimum used to be 2 graphic techniques, and at first it was only a warning.
Chapters still came out boring, so now it's 3 and it blocks the plan. The script is
[`gates/variety_gate.mjs`](gates/variety_gate.mjs), with 15 tests.

That still wasn't enough. A chapter of the next film passed everything and I rejected it anyway, because almost
every scene was boring. The script counts techniques, but it has no idea whether a scene is interesting.

I don't have a script for that, so we changed the order of work. First the editor makes a rough draft of the
whole chapter with the voice-over, and I watch it. Only then does anyone polish the scenes and run the
checks. And for every scene the agents have to answer one question: what happens here, and what changes
because of it? This is new, and I haven't measured whether it helps.

## 2. Hands kept going wrong

Hands hovered next to the thing they were supposed to hold, or went straight through it. A handkerchief hung
a couple of centimetres from the fingers. A forearm was inside a post. On a preview that's a few pixels,
often blurred by movement, so the agent looked at the frame and saw a person holding a cloth.

Now three scripts measure this in the 3D scene itself, on every frame. One checks if the hand really
touches the object. One checks if the arm is long enough to reach it. One checks if any part of the body
goes through something solid, which also catches feet sinking into the deck. The first time we ran them on
finished shots, they found real mistakes that earlier reviews had missed.

Then I was watching a chapter of the next film and noticed that everybody had their arms crossed. The left
hand was on the right side of the body, the right hand was on the left, and the arms went straight through
each other. It turned out to be one swapped minus sign in the code, and the same mistake was in five shots.

The scripts had let it through. The hand checker looks at one arm at a time, and each arm on its own was
bent correctly. The agent looking at the frames didn't catch it either. It saw a person with folded arms,
and people do stand like that.

So now there's also a rule for the whole pose. If a hand spends more than half of a shot on the wrong side
of the body, the shot doesn't pass, unless I or the supervisor approve an exception. We ran it on all 141
shots that existed at the time and it found crossed arms in 12 of them. Five of those were the minus sign.

## 3. Some movements are better left out of 3D

People climb, open things or handle a weapon, or an animal lands close to the camera. Nothing else needed
so many rounds of fixes. A pose jumps for two frames, an arm comes off the body, a foot slides when it
should be standing still. Each frame looks fine on its own, and the mistake only appears when they move.

We have a script that follows every joint over time and reports jumps, loose arms and legs, and sliding
feet. It caught all the mistakes we already knew about. It also complains about shots I had already
accepted, so we're still adjusting it. I can't say yet that this one is solved.

What works better is not planning shots like that in 3D at all. We use 3D for wide shots. A 2D drawing can
show a precise action, or it can happen far away or off screen. If real archive material exists, use it, and
sometimes a simple cut is enough. The checks are still there for the shots where you really need the hard
version.

## 4. The model can't hear

Background sounds like the sea, wind or a crowd started and stopped suddenly. Some effects played with
nothing on screen that could make them. When I listened through one chapter, all eleven of its sound
sections had at least one hard cut.

The fades had been typed into the plan by hand, and nobody measured the actual file. The first script that
did measure it had a hole. It compared the sound with its own average, and loud waves raised the average,
so they let themselves through.

The current script measures how long each sound really takes to come in and fade out, with fixed limits.
Background sounds need at least one second each way. Another check, which isn't in this repository, asks
what on screen makes each effect. If the answer is nothing, the render is blocked.

There was one more sound mistake. A voice-over recorded at 44.1 kHz was read as 48 kHz, so it came out
about 9% faster and higher than the picture. Now every file is read at its own rate.

The script is [`gates/fade_gate.py`](gates/fade_gate.py), with 25 tests. I still listen to everything
before I accept it.

## 5. Things go wrong on the first and last frame

A prop shows up one frame late. A character jumps into place on the first frame. Something vanishes just
before the cut.

The agents were checking frames from the middle of the shot, because that's where the action is. The edges
last one frame and you miss them easily.

Now the first two and the last two frames of every shot are always checked, plus a few from the middle. I
don't have a separate test for this check. We added it after a human caught the mistake.

## 6. The supervisor gets it wrong too

Once the supervisor told the editor to join the sound with an old version of the picture, from before some
of the fixes. Both files had the right name and the right length, so the agents didn't notice. I saw it
right away.

Now a check makes sure the picture has all the accepted fixes before the sound is added. This one has no
separate test either.

## 7. Licences on websites can be wrong

One site listed an archive image under an open licence. The archive's own catalogue said something else.

A licence on a web page looks official, and the agent has no reason to doubt it unless it checks the
source. So now it always checks there, for example in the archive's own catalogue. That's how this one was
caught, and we didn't use it.

If a licence is unclear, the material is out. We make an animation or a 3D scene instead, or take stock
with a clear licence. Downloads also open a Yes/No window that a human has to click. For one stock library I
gave a standing permission instead.

## 8. Agents forget

A rule in the instructions works for a few chapters. Then the same mistake is back: a whoosh on every
camera move, a missing last frame, a fade that someone typed in but nobody measured.

Long sessions get summarised and the instructions compete with each other. If nothing checks a rule, it
turns into a suggestion.

So when a mistake comes back, it becomes a script that blocks the render. The first time it runs, its
results are checked by hand. The three scripts in [`gates/`](gates/) all started with a mistake, and
[`gates/README.md`](gates/README.md) says which one. The voice gate is different. It was there from the
start, because it guards paid actions.
