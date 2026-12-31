# Decisions

## Decision: which machine(s) to use (16 Dec 2026)

**Context:** I started on my laptop (AMD integrated GPU, 16 GB RAM), which can
only realistically run the 2B model on CPU. My lecturer then gave me access to an
AI lab PC (RTX 5080 16 GB, 64 GB RAM). I asked Dr. Chin whether to restart on the
lab PC or build on my laptop work. He said either is fine as long as I justify it.

**Decision:** Keep the laptop work as my baseline and add the lab PC on top,
rather than restarting.

**Why:**
- My laptop results (A3, A4, firewall tests 1–3) are already done and evidenced.
  Restarting would throw that away.
- Two very different machines let me test something a single machine can't:
  does Fortis actually work on the hardware it's meant for? It nearly didn't.
  On the lab PC the prebuilt engine crashed (L5), even though setup and all 239
  tests said everything was fine.
- I can compare like with like: same model (2B) on both machines for speed,
  then 4B on the lab PC to see whether a bigger model is more accurate.

**Upsides:**
- More realistic evaluation: a typical student laptop vs a high-end GPU PC.
- Found real problems I would have missed with one machine (L4–L6, entry 8).
- The GPU build is about 10x faster than CPU (`23-lab-gpu-vs-cpu-benchmark.png`), which makes the bigger models
  and repeated tests practical.

**Downsides / risks:**
- More setup time. The lab PC took a whole session to get the GPU working.
- I can only use the lab PC remotely and it isn't my machine, so I can't install
  things that need admin rights.
- Results from the two machines aren't directly comparable unless I keep the
  model, settings and questions the same, so I need to be careful in my method.
- The GPU fix needs a custom build, so a normal user following Fortis's setup
  would not get it. That limits how general my lab results are.

**How I'll manage the downsides:** use the same questions and scoring on both
machines, record the model for every run (from the engine log), and run the 2B on
the lab PC too, so I can separate the effect of the hardware from the model.