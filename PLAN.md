# Part Maker: plan, decisions and results

**Goal.** Describe a simple mechanical part in a sentence. A small open model on the laptop writes it as code, a simulation puts the load on it, and the findings go back to the model until the part holds or four tries are used up.

**Niche.** Small brackets, hooks, levers and mounts for people with a 3D printer or a workshop and no engineering training.

**The question measured.** On kinds of part never used while tuning: how often is a request fully met on the first try, and how often with the loop? And is that because of the simulation, or just because of more tries?

## What already exists (searched 28 Dec 2026)
Checking strength and not only shape is **not** new. The closest work:
- *Self-Improving CAD Generation Agents with Finite Element Analysis as Feedback* ([arXiv 2605.17448](https://arxiv.org/abs/2605.17448)): CadQuery and CalculiX in a repair loop, 50 cases, large hosted models.
- *CADAgentBench* ([arXiv 2612.06015](https://arxiv.org/abs/2612.06015)): 200 tasks, 11 large agents, a solver in the loop and hidden load cases.
- *CADEngBench* ([arXiv 2608.09296](https://arxiv.org/abs/2608.09296)): shape and matching structural response, eight models.
- *P3D-Bench* ([arXiv 2606.11152](https://arxiv.org/abs/2606.11152)): several part languages, shape only.
- [OpenMechanical](https://github.com/harshavarthan6767/openmechanical) and [Engineering Agent Lab](https://github.com/CptGrumpus/engineering-agent-lab): agent tools on the same open programs.

What is different here (I read abstracts and summaries, not every paper in full, so this is "I did not find it", not "nobody did it"):
1. Two controls next to the loop: the same number of tries with no feedback, and a loop with a checker that cannot simulate. I did not find either in the pages I read.
2. One small model that fits a 6 GB laptop card, everything local and free.
3. The same requests written in CadQuery and in OpenSCAD, judged by the same grader and the same simulation.
4. The grader is itself tested with parts that are wrong on purpose.
5. A page someone without an engineering background can read.

## Steps
1. Tools in one container, checked against two textbook answers.
2. 30 requests with known-good answers, grader, and a test of the grader.
3. Loop and prompts, tuned on the 10 practice requests only.
4. Settings fixed, then the 20 sealed requests scored once.
5. App, zip, documents, handoff.

## Decisions
- **Split by kind of part.** Practice: wall bracket, strap, bar, ceiling plate. Sealed: coat hook, lifting eye, lever, post, pipe bridge, step bracket, fork. No kind is in both, and the prompts name none of them (`tests/test_laptop.py`). I wrote both halves myself, so I knew what kinds were in the sealed half; no model answer to a sealed request was seen before the settings were fixed.
- **Weight limit.** 1.4 times the weight of a known-good answer that is about 10-60% stronger than needed. Without a limit, "make it thick" always wins.
- **Same road for both languages.** OpenSCAD only gives triangles. They are sewn back into flat faces, so both languages get the same checks and the same mesh. The roundness setting of OpenSCAD is fixed for everyone.
- **Where stress is read.** At a perfectly sharp inner corner the calculated stress grows for ever as the mesh gets finer. It is read 2 mm away from such corners and from clamps.
- **How it is held.** At the screw holes and a ring the size of the screw head. The wall behind it gives no support, which is on the cautious side.
- **Untrusted code.** Programs run in a container with no network, a read-only disk, no rights, and limits on memory, processes and processor time. It keeps CadQuery loaded and starts a fresh process for each program, then kills everything that process left behind. A second container, which never runs a model's program, does the grading. `tests/test_escape.py` tries to break out in eight ways.
- **Model.** Qwen2.5-Coder 7B, 4-bit (Ollama), the largest coding model that fits the card.
- **A busy laptop is not a failed part.** Limits count processor time, and an overloaded try is repeated, not scored as a miss.
- **One known-good answer was changed later.** `step-25kg` passed in CadQuery but came out 6% over the limit in OpenSCAD, because the mesh near a screw differs a little. Its foot went from 5 to 5.5 mm. The request and its limits stayed the same.
- **Look of the app.** The blue that machinists paint on metal so that scratched lines shine. Claimed in `Projects/DESIGNS.md`.
- Debian 12 instead of 13 for the container, because Debian 13 has no CalculiX package.

## Tools and licences
| | Version | Licence |
|---|---|---|
| CadQuery | 2.8.0 | Apache 2.0 |
| OpenSCAD | 2021.01 | GPL 2 or later |
| Gmsh | 5.0.0 | GPL 2 or later |
| CalculiX | 2.20 | GPL 2 or later |
| Qwen2.5-Coder 7B Instruct | Q4_K_M, 4.7 GB | Apache 2.0 |
| three.js | 0.188.0 | MIT |
| National Park (font) | | SIL OFL 1.1 |

The requests and known-good answers are my own work with help from Claude; no dataset was used.

## How far the checks can be trusted
- **Textbook.** Cantilever within 0.1%; plate with a hole within 0.4% on the finest of three meshes.
- **Finer mesh** (`results/finer-mesh.json`). All 30 known-good parts solved again on a mesh 1.4 times finer. Bending changes 0.2% typically, 3.4% at most. Stress changes 1.4% typically, but 23% and 14% for two parts where the highest stress sits next to a screw. One of 30 verdicts changes. So a part close to the limit can go either way, and the winners of the sealed test are checked again on the finer mesh.
- **Grader** (`results/grader-test.json`). 60 of 60 good parts pass, 382 of 382 wrong parts fail, 380 for the reason I expected. The other two were "too thin" parts so thin that they fell apart, so they failed as "not one piece". (Later one case was added, "square instead of round": 391 of 391 and 389, and more cases after the outside check, see below.)

## Prompt versions (tuned on the 10 practice requests only)
- **v0** Plain CadQuery or OpenSCAD. Both first tries failed on shape or on a made-up command. Dropped.
- **v1** Helper commands `block`, `rod_x`, `rod_y`, `rod_z`. Practice, one seed: 1 of 10 right on the first try in each language; with the loop 2 of 10 (CadQuery) and 1 of 10 (OpenSCAD). Reading the 57 misses showed three faults of mine: the feedback always advised "1.4 times thicker", even for a part that was too heavy; a piece with no thickness gave an error message that explains nothing; and the model repeated its own program word for word.
- **v2** Error messages say which side has no thickness; the advice follows from what was measured (how many times lighter or thicker); the old program is quoted in the question; no stress sums asked for. Practice, one seed: still 1 of 10 on the first try in each language; with the loop 7 of 10 (CadQuery) and 5 of 10 (OpenSCAD). All six bracket runs failed the same way: the arm was put on top of z = 80 instead of under it.
- **v3** The example in the prompt has a piece whose *top* face is given; the advice says which side to move a piece that sticks out; an answer without a program costs a try but the next question goes back to the last real program; OpenSCAD: every piece inside union().

  Practice, one seed: 4 and 3 of 10. In 12 tries the model wrote its opening sentence and then stopped without a program.
- **Fix for that, in both versions:** an answer without a program is asked once to go on. It is still the same try, since nothing was built or measured. Then both versions ran on two seeds of practice (20 runs per language), with the loop:

| | CadQuery | OpenSCAD | Together |
|---|---|---|---|
| v2 with the fix | 12 of 20 | 10 of 20 | **22 of 40** |
| v3 with the fix | 11 of 20 | 7 of 20 | 18 of 40 |

  The gap is within luck. The rule was "the higher total", so **v2 with the fix is final** and v3 is dropped. Known weakness that stays: v2 never met a wall bracket (0 of 12).

## The sealed test, written down before it ran (29 Dec 2026)
- Settings: v2 with the fix, Qwen2.5-Coder 7B, temperature 0.6, 4 tries, frozen in the commit that adds this section.
- 20 sealed requests, 2 seeds each, both languages, with the loop. The two controls (*start over* and *no simulation*) run in CadQuery only, to keep the shared graphics card free. All of it runs once.
- Main number: share of runs fully met on the first try against within four tries, CadQuery and OpenSCAD apart, 95% range from redrawing whole requests.
- Second question: loop minus *start over*, and loop minus *no simulation*.
- Afterwards: passing parts are solved again on a finer mesh, and seed 1 in CadQuery runs a second time to see how far a repeat agrees.

## A fault in the grader, found after the sealed test (29 Dec 2026)
Looking at a passing post in the app showed a **square** foot, although the request says round. Nothing in the grader measured roundness, and my test with wrong parts had no "square instead of round" case. Hooks, levers and posts ask for round pieces (9 of the 20 sealed requests); no practice kind does, so practice scores are not touched.

What was decided before looking at corrected scores:
- `maker/roundness.py` measures it. All 18 known-good round parts pass; the wrong case is added to the grader test.
- Every saved sealed try is measured again. No model runs again, and a false pass becomes a miss. This can only lower the score. A few of those runs had tries left when they stopped, so they might have done better.
- The programs of all other passing parts were read by hand and match their requests.
- As an extra, not the main number: the three round kinds run again in CadQuery with the corrected grader, because the loop could never tell the model that its foot was square.

## More gaps, found by an outside check (29 Dec 2026)
A separate check built 32 wrong parts of its own. 26 passed: square or hollow posts and pegs, a tab off centre or split in two, a wall 6 or 15 mm from its place, cheeks 3 mm short. My "391 of 391" was true only for the mistakes I had thought of. It also found that on a computer screen the 3D view lay over the top controls, so no click reached them.

- **New check, `maker/pieces.py`.** Adding one more detail each time would leave the next gap. Instead the free thicknesses and widths are read off the part, the exact shape of the request is built from them, and the whole volume is compared: nothing may be missing, nothing extra.
- **Rule for the scores, same as before:** every saved part is measured again (practice, sealed, controls, repeat, extra), no model runs again, a false pass becomes a miss.
- **Result:** All 60 known-good programs (30 requests, two languages) still pass, all 32 wrong parts are caught, and so are 481 of 481 in my own test (90 new cases, `bench/wrong_parts.py`). No saved pass was lost: practice stays 22 of 40, sealed 4 and 0 of 40, starting over 2, no simulation 3, extra round run 0 of 18. A few tries that had already failed for another reason now also count as a wrong shape. 26 old practice tries, 4 passes among them, had kept only their program; those programs were built again without the model (`bench/rebuild.py`), with the same volume as in their reports.
- **Damage nobody chose** (`bench/random_damage.py`): 360 random blocks cut out of or added to the good parts, each at least 2% of the volume. 360 caught; the checks from before would have missed 204.
- The limits (0.5 mm, 1.5% of a piece) were set after 31 of the 32 parts were caught, to catch the last one, a printed hook with a square peg.

Every sentence under "Shape" in a request, and what measures it:

| Sentence | Measured by |
|---|---|
| covers x, y, z from ... to ..., reaches up to, sticks out to | outer size (0.5 mm) and whole volume |
| face lies on ... = ..., flat | flat places, whole volume |
| round, with diameter ..., solid | roundness, whole volume |
| in the middle, centred on, at the end of the foot, one on each side | whole volume |
| one or two pieces, straight arm that joins them | whole volume, one connected body |
| must not cover the holes | holes |
| at most ... mm thick, no wider than the hub | outer size, free slot, the read-off width |
| must stay empty | free spaces |
| you choose its thickness | read off the part; whether it is enough is up to strength, bending and weight |

**Not measured:** differences under 0.5 mm, small rounded corners up to 1.5% of a piece, the inside of pieces thinner than 1 mm, thread, surface and fit. Ribs count as wrong, because no request asks for them; no saved part used any.

## Results of the sealed test
| 20 requests, 2 runs each | First try | With the loop | Before the correction |
|---|---|---|---|
| CadQuery | 0 of 40 | **4 of 40** (95% range 0 to 9) | 6 of 40 |
| OpenSCAD | 0 of 40 | 0 of 40 | 2 of 40 |

- Controls, CadQuery: start over 2 of 40, no simulation 3 of 40. Loop minus start over: +5 points (95% range -7.5 to +20). Loop minus no simulation: +2.5 points (0 to 7.5). None of this is proven. Three of the four right parts only had to hear that they were too heavy; the stress findings rescued one, `step-60kg`.
- Corrected grader inside the loop, the nine round requests again (extra, CadQuery): 0 of 18 (`results/round-extra`). Naming the fault did not help: ten of the 18 still ended with a wrong shape or size.
- Right parts: both `fork-200kg`, one `fork-60kg`, one `step-60kg`. All of them, and the five from the controls, still pass on a mesh 1.4 times finer (`results/sealed-finer.json`).
- Repeat (`results/repeat.json`): 20 requests run a second time, 20 of 20 the same end verdict, 16 of 20 the same first program.
- "Not one piece" is the most common end. All 212 such tries were checked: 189 have a real gap (the smallest 0.8 mm), 23 touch only at an edge or a corner. The checker is right.
- Sentences into forms: 24 of 24 kinds and 23 of 24 fully right on the ones used for tuning, 12 of 12 and 11 of 12 on new ones. The miss: "holes 90 mm apart" was read as a hole of 90 mm. Left as it is.
- Live test in the app: a swing plate for 90 kg held on the first try (44 s), a backpack hook failed all four, "a wooden chair" was refused.

## Status
Finished: tools, requests, grader, loop, sealed test, app, documents, handoff. What would come next: a bigger model, requests written by other people, and one printed part loaded for real.
