# Skills used, and what each one did

| Skill | Where | Measured effect |
|---|---|---|
| CadQuery parts from code | `maker/build.py`, `maker/families.py` | 30 known-good parts, all pass; the language with 4 of 40 sealed runs right |
| OpenSCAD as a second way | `maker/build.py`, `maker/geometry.py` | Same requests, same checks: 0 of 40 sealed, 10 of 20 in practice (CadQuery 12 of 20) |
| Meshing with Gmsh | `maker/simulate.py` | A mesh 1.4 times finer changes the stress by 1.4% typically, 23% at worst |
| Finite element analysis with CalculiX | `maker/simulate.py`, `bench/textbook.py` | Within 0.1% (beam) and 0.4% (plate with a hole) of the textbook |
| Writing tasks with measurable requirements and known-good answers | `data/requests.json`, `bench/set_requests.py` | 30 requests, each solved in both languages |
| Automatic grader | `maker/grade.py`, `maker/pieces.py`, `maker/roundness.py` | Eight checks. Missed square feet at first, which cost 4 false passes in 80 runs. An outside check then got 26 of 32 wrong parts past it; since the whole volume is compared, none of 32 |
| Testing the grader with wrong parts | `bench/wrong_parts.py`, `bench/random_damage.py` | 481 of 481 caught, 479 for the expected reason, and 360 of 360 random changes. It only covers mistakes somebody thought of: "all caught" was also true before the outside check found gaps |
| Testing a page with real clicks | `tests/page_check.mjs`, `tests/test_page.py` | Every control, four screen sizes. Would have caught that the 3D view covered the buttons on a computer screen |
| Generate, test and repair loop | `maker/loop.py`, `maker/ask.py` | Sealed, CadQuery: 0 to 4 of 40. Practice, both languages: 4 to 22 of 40 |
| Feedback that follows from the measurement | `maker/ask.py` | Practice, one run each, CadQuery: 2 to 7 of 10 with the same model |
| Fair controls | `bench/run.py`, `bench/score.py` | Start over: 2 of 40. No simulation: 3 of 40. Loop: 4 of 40. Too close to prove that the feedback, or the simulation, is what helps |
| Sealed test set, split by kind | `maker/families.py`, `tests/test_laptop.py` | Showed that 55% in practice is 5% on new kinds (both languages together) |
| Running untrusted code safely | `maker/sandbox.py`, `docker/`, `tests/test_escape.py` | 8 of 8 attempts to break out fail |
| Reading a sentence into a form | `maker/understand.py` | 11 of 12 new sentences fully right |
| Repeat check | `bench/repeat.py` | Same end verdict in 20 of 20 |

## Tried and dropped, or no help
- **Letting the model write plain CadQuery.** It used commands that do not exist. Four simple helper commands replaced it.
- **A third version of the prompts**, with more advice: 18 of 40 in practice against 22. Dropped.
- **Always saying "1.4 times thicker".** It was wrong for parts that were too heavy.
- **Wall brackets** were never right in practice (0 of 12) and stayed that way.
- **OpenSCAD** gave nothing on new kinds of part. It stays in the project as a comparison; the app uses CadQuery.
