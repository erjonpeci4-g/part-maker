# Part Maker, explained

A personal project. Everything ran on one laptop with free tools. Nothing here is a real-world safety test.

## The idea in one minute
You write: "a steel wall bracket, 12 cm long, that must hold 20 kg". A small AI model writes a short program that describes the part. The program is run, and out comes a solid shape. Then a simulation hangs 20 kg on it. If something is wrong (a hole is missing, it is too heavy, it is too weak), the exact finding goes back to the model, and it tries again. It gets four tries.

The question I measured: **does that loop really help, and is it the simulation that helps, or simply having more tries?**

## The tools, and why each was needed
- **CadQuery** is a Python library for describing solid parts: "a block from here to here, minus a cylinder". Unlike a picture or a mesh of triangles, the result is an exact solid, which workshops can use (a STEP file).
- **OpenSCAD** does the same job with its own small language. I used it as a second way, to see whether the model writes one language better than the other. It only gives triangles, so I turn those back into flat faces and give both languages the same checks.
- **Gmsh** cuts the solid into thousands of tiny pyramids, called a mesh. A computer cannot calculate the stress in a whole bracket at once, but it can for tiny pieces that share corners.
- **CalculiX** does that calculation. For every corner of the mesh it finds how far it moves under the load, and from that the stress. This way of working is called the finite element method.
- **Docker** keeps the programs in a closed box. Code written by a model is untrusted code: it runs with no network, no access to my files, and limits on time and memory.
- **Ollama and Qwen2.5-Coder 7B** are the program that runs the model, and the model itself. It fits on a laptop card with 6 GB.

## Three words to know
- **Stress** is force divided by area, in N/mm². Steel S235 bends for good at about 235 N/mm².
- **Safety factor 2** means: only half of that is allowed, so 118 N/mm².
- **Stiffness** is how little it bends. A part can be strong enough and still bend too much.

## What was built
1. **30 requests** with 11 kinds of part. Each one has exact sizes, holes, a load, a weight limit and a known-good answer in both languages.
2. **A grader** with eight checks in a fixed order: it runs, it is one solid piece, sizes, holes, shape, weight, strength, stiffness. A part only counts when all eight pass.
3. **The loop**, plus two controls. *Start over* gets the same four tries but is told nothing. *No simulation* is told about sizes, holes and weight, but not about stress or bending.
4. **The app**, which shows every try in 3D, coloured by stress.

## How it was tested
- **The simulation against the textbook.** A beam fixed at one end must bend by a known formula: within 0.1%. A plate with a hole must have about three times the stress next to the hole: within 0.4% on the finest mesh.
- **A finer mesh.** I solved all 30 good parts again on a finer mesh. Bending barely changed. The stress typically changed 1.4%, but for two parts 14% and 23%, and 1 of 30 verdicts changed.
- **The grader with wrong parts.** I broke the good parts on purpose: a hole missing, too thin, in inches, hollow, a wall in the wrong place, even a program that tries to write its own "passed" report. 481 of 481 were caught and all 60 good parts passed. That number only covers mistakes somebody thought of.
- **The model on kinds of part it was not tuned on.** I improved the prompts on brackets, straps, bars and ceiling plates only. The score comes from seven other kinds, such as hooks and levers, scored once.

## The result
| Right on every check | First try | With the loop |
|---|---|---|
| Practice, 10 requests used for tuning, both languages | 4 of 40 | 22 of 40 |
| **Sealed, 20 new requests, CadQuery** | **0 of 40** | **4 of 40** |
| Sealed, OpenSCAD | 0 of 40 | 0 of 40 |

So the loop works where I tuned it and hardly carries over. Two runs of all 20 agree on every verdict, so this is not a bad day. The controls in CadQuery: starting over gave 2 of 40, no simulation gave 3 of 40, the full loop 4 of 40. So the simulation rescued one part. With so few successes I cannot say the order is more than luck.

The model's weak spot is not strength, it is space. It starts a shelf at x = 61 when the wall ends at x = 60, and the part falls apart. I checked all 212 tries called "not one piece": 189 had a real gap and 23 touched only at an edge or a corner.

## What went wrong on the way
- **My grader had holes, twice.** After the sealed test I looked at a passing post in the app. The request says a round foot, and this one was square. No check measured roundness, and my test with wrong parts never tried it. I added the check, measured every saved part again without running the model again, and the score fell from 6 to 4 (CadQuery) and from 2 to 0 (OpenSCAD). Then somebody else built 32 wrong parts, and 26 passed: hollow posts, a tab off centre, a wall 15 mm from its place. My own test said "391 of 391 caught", but I had written both the grader and the mistakes. Now the grader reads the free thicknesses off the part, builds the exact shape the request describes and compares the whole volume. That second correction cost no passes: 4 and 0 of 40 stand. Lesson: let somebody else attack your grader, and measure the whole thing instead of a list of details.
- **Half a program.** In 12 practice tries the model wrote one sentence and stopped. Now it is asked once to go on.
- **My own feedback was bad.** At first the loop hardly helped (2 of 10 practice parts). The message always said "make it 1.4 times thicker", even when the part was too heavy. When the advice followed from the measurement, the same model reached 7 of 10 (one run each; the final version, over more runs, gets 12 of 20). The checker is only half of a loop: the other half is what you tell the model.
- **The sharp corner trap.** At a perfectly sharp inner corner, the calculated stress grows for ever as the mesh gets finer. It is not real. I read the stress 2 mm away from such corners.
- **My clamp was too good.** I first held the bar along a wide strip, which made it stiffer than the hand formula. The comparison with the formula showed it.
- **A slow laptop looked like bad code.** A 60-second limit failed good programs when other work was running. The limit now counts processor time.

## Limits
- It knows 11 kinds of part. It is not a general designer.
- Slow, steady loads only. No shocks, no fatigue, no buckling, no screws that tear out of a wall, no weak layers in printed plastic.
- 20 sealed requests is a small test, and I wrote them myself. The ranges are wide.
- A part very close to the limit can go either way with a different mesh.

## Ten likely interview questions
1. **What is finite element analysis?** You cut a shape into small simple pieces, write the force balance for each, and solve them together. You get movement first, then stress.
2. **How do you know the simulation is right?** Two cases with known formulas, hand formulas for the bar and the post, and a finer mesh. That shows the maths is right for these cases. It does not prove a real part holds.
3. **Why does a finer mesh not always give a better stress?** At a perfectly sharp corner the true mathematical answer is infinite, so it never settles. Real corners are rounded.
4. **Why test the grader?** If the grader lets a bad part through, every number after it is wrong. So I gave it parts that I knew were wrong.
5. **How did you avoid tuning on the test?** I split by kind of part, not at random, and scored the sealed kinds once after the settings were fixed. But I wrote both halves, so I knew which kinds were in there.
6. **Why the "start over" control?** Four tries beat one try even without feedback. Only the gap between the loop and starting over shows what feedback adds.
7. **Why a weight limit?** Without one, "make everything 5 cm thick" always wins.
8. **How do you run code written by a model safely?** In a container without network, with a read-only disk, no rights and hard limits. A different container does the grading, so a program cannot change its own grade.
9. **Is this new?** No. Others already put a solver in a repair loop, with bigger models. What I did not find were the two controls, run on a small local model, with the grader itself tested.
10. **What would you do next?** Rounded inner corners, a finer mesh next to the screws, more requests written by other people, and one printed part loaded for real.
