# Part Maker, for the portfolio

**One line:** Describe a simple part, and a small AI model writes it in 3D while a simulation checks whether it holds the load.

**Niche:** people with a 3D printer or a workshop and no engineering training.

**Three numbers**
1. **0 to 4 of 40**: parts right on every check on the first try, and with the loop. 20 sealed requests of new kinds, two runs each, CadQuery, scored once. 95% range for the loop: 0 to 9 of 40. OpenSCAD: 0 and 0 of 40.
2. **4 to 22 of 40** on the ten practice requests used for tuning (both languages). Say with it: this did not carry over.
3. **481 of 481** parts that were wrong on purpose are caught by the grader, and 60 of 60 good ones pass. Say with it: this only covers mistakes somebody thought of. An outside check got 26 of 32 wrong parts past an earlier version.

**Honest points to keep:** the first sealed scores were 6 and 2 of 40. A look at a passing part showed a square foot where a round one was asked for; the check was added, the saved parts were measured again, and the scores fell. An outside check then found more gaps; now the whole volume is compared. That second correction cost no passes: 4 and 0 of 40 stand. Simply starting over gave 2 of 40, and the loop without the simulation 3 of 40, so neither the feedback nor the simulation is proven to be what helps.

**Do not say:** that it designs safe parts, that it replaces an engineer, that it is the first, or that the simulation is a real-world test.

**Built with:** CadQuery, OpenSCAD, Gmsh, CalculiX, Qwen2.5-Coder 7B in Ollama, Docker, Python, three.js.

**Data:** 30 requests of my own, made with help from Claude.

**Zip:** `dist/part-maker.zip`, 1.3 MB. The examples need no download. Making new parts: about 2.5 GB container and 4.7 GB model the first time. Port 8042.

**Files here:** `demo.json` (all 80 sealed runs, misses included), `shots/` (1600x1000: one bracket falling apart, too weak, then holding; and the square foot).
