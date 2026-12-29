# Part Maker

Describe a simple mechanical part in a sentence. A small AI model on your own laptop writes it as a 3D program, a simulation puts the load on it, and the findings go back to the model, which tries again, up to four times.

**This is a computer simulation, not a safety test.** Do not trust a real load or a person's safety to it.

## Results

20 requests of kinds the model was never tuned on, two runs each, scored once. A run counts only if every check passes: it is one piece, with the right sizes, holes and shape, light enough, strong enough and stiff enough.

| Right on every check | First try | Within four tries, with the loop |
|---|---|---|
| CadQuery | 0 of 40 | **4 of 40** (95% range 0 to 9) |
| OpenSCAD | 0 of 40 | 0 of 40 |

- **The loop helps a little, the model is too small.** On the ten practice requests used for tuning it went from 4 of 40 to 22 of 40, both languages together. That did not carry over to new kinds of part.
- **Is it the feedback, or just more tries?** In CadQuery, starting over four times without feedback gave 2 of 40, and a checker without the simulation gave 3 of 40. Three of the four right parts only had to hear that they were too heavy; the stress findings rescued one, `step-60kg`. The gaps are too small to prove anything.
- **What goes wrong.** Most often the part falls into separate pieces, with a gap that can be as small as 1 mm. Then wrong shapes, sizes and holes. Few parts get far enough to be too weak.
- **The grader had faults, and the scores above are corrected.** First I saw a square foot that had passed as round. Later an outside check built 32 wrong parts and 26 passed, such as a hollow post and a wall in the wrong place. Now the whole volume of a part is compared with its request. The first scores were 6 and 2 of 40. The saved parts were measured again; no model was rerun. That second correction cost no passes: 4 and 0 of 40 stand. [PLAN.md](PLAN.md) has the story.
- With the corrected grader inside the loop, the nine round requests ran again as an extra, in CadQuery: 0 of 18. Being told "this must be round" did not rescue any of them.
- A second run of 20 requests ended with the same verdict 20 times out of 20.

## How far to trust the checks

| Check | Result |
|---|---|
| Beam and plate with a hole, against the textbook | within 0.1% and 0.4% |
| Known-good parts that pass | 60 of 60 |
| Parts wrong on purpose that are caught | 481 of 481, which only covers mistakes somebody thought of |
| Random blocks cut out of or added to good parts, caught | 360 of 360 (204 of them would have passed the older checks) |
| The outside check's own 32 wrong parts | 6 caught before, 32 of 32 now |
| Passing parts that still pass on a finer mesh | 9 of 9 |
| Known-good parts whose verdict changes on a finer mesh | 1 of 30 |

## Run it

You need Python 3.10 or newer. The examples open at once, with nothing to install:

```
python start.py
```

It opens at http://127.0.0.1:8042. To make your own parts you also need [Docker](https://www.docker.com), [Ollama](https://ollama.com) and about 6 GB of graphics memory:

```
python start.py --live
```

The first time, that builds a container (about 2.5 GB) and downloads the model (4.7 GB). A part takes about one minute.

## Rebuild the numbers (from the full project)

```
python -m bench.run sealed --seeds 2      # some hours on a laptop card; stop and go on at any time
python -m bench.score sealed              # the table above, from results/
python start.py --test                    # 65 tests: 8 try to break out of the container, one clicks every control of the page
```

`python -m bench.score sealed` works at once from the saved tries. A new model run will not be word for word the same: 16 of 20 first programs were.

## Limits

- Eleven kinds of simple part. Slow, steady loads. No shocks, fatigue, buckling, thread or wall failure, and printed plastic is treated as solid.
- The grader does not judge differences under 0.5 mm, small rounded corners (up to 1.5% of a piece) or the inside of pieces thinner than 1 mm. Ribs and other extras count as wrong, also when they would help, because the request does not ask for them.
- 20 sealed requests is a small test, and I wrote them myself with help from Claude.
- One small model. A bigger one would very likely do better.

## Credits

[CadQuery](https://github.com/CadQuery/cadquery) (Apache 2.0), [OpenSCAD](https://openscad.org) (GPL), [Gmsh](https://gmsh.info) (GPL), [CalculiX](https://www.calculix.de) (GPL), [Qwen2.5-Coder 7B](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct) (Apache 2.0), [three.js](https://threejs.org) (MIT), National Park font (SIL OFL). Related work is listed in [PLAN.md](PLAN.md).
