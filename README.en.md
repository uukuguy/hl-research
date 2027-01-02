<a href="https://heuristic-learning.vercel.app/?lang=en"><img src="showcase/assets/cover.jpg" width="100%" alt="Heuristic Learning. Concept art inspired by a dexterous hand spinning a pen."></a>

<p align="center"><a href="https://heuristic-learning.vercel.app/?lang=en"><b>Explore the series</b></a>　 · 　<a href="README.md">简体中文</a>　 · 　<a href="NOTICE.md">Credits</a></p>

# Heuristic Learning

**After intelligence solves a problem, what can it leave behind for the next one?**

Imagine a model that writes a hundred excellent programs for a hundred tasks. Once the model leaves, who learns task 101?

We study how feedback changes a policy expressed as a program. A model can suggest a new observation, a person can design a counterexample, and a search algorithm can choose parameters. We freeze what they produce, remove the original model and change the conditions. What still works? Can the next program reuse the experience? Could it eventually inherit the ability to improve itself?

**NN → Code** is our first season of experiments. Training, learned constants, GPUs and expert knowledge are all available during research. Each release identifies the part of the task handed to an independent program, the cost it still carries, and the cases where it fails. The [original essays](docs/TASK.md) inspired this independent project. The [research statement](docs/THESIS.md) and [season plan](docs/NN-TO-CODE.md) are in Chinese, as are the detailed labs.

[Illustrated guide · 中文](https://heuristic-learning.vercel.app/assets/films/HL-Season-01.pdf) · [Six proposed challenges · 中文](docs/FLAGSHIPS.md)

## Which lines take over?

[Follow a decision on a fresh course](https://heuristic-learning.vercel.app/?lang=en#code). A network estimated failure risk at nine speeds, then a scoring rule selected a pace. Probing the network on 2,048 new courses gave us 13 conditions. This is one path to 5 m/s in the generated [`choose.py`](experiments/flight/choose.py#L5-L11).

```python
def choose(gates):
    x = features(gates)
    if x[9] <= 0.04677071422338486:
        if x[6] <= 0.040250932797789574:
            if x[9] <= 0.034534500911831856:
                if x[9] <= 0.028958584181964397:
                    return 5.0
```

`x[9]` is peak upward bend and `x[6]` is mean bend. Other courses can activate other branches. The [geometric inputs](experiments/flight/geometry.py) and the full Python policy need only the standard library. The browser runs [the same comparisons in JavaScript](experiments/flight/pace-core.mjs). Inspect the executed lines, open the full file and fly the same course.

[Policy guide · 中文](docs/POLICIES.md) · [Stereo routing](experiments/stereo/route.h) · [Gravitational waves](experiments/chirp/cpu/relative.c) · [Chip placement](experiments/chip/rank.py) · [Craft prediction](experiments/inventory/program.py)

## 06　Through the last gate

<a href="https://heuristic-learning.vercel.app/lab/flight.html?lang=en"><img src="showcase/assets/flight.webp" width="100%" alt="Flightmare simulation, approaching gate 02 at a reference pace of 5 m/s."></a>

[Fly a random course](https://heuristic-learning.vercel.app/lab/flight.html?lang=en) · [29-second comparison](https://heuristic-learning.vercel.app/assets/films/HL-Flight.mp4) · [Code and results](experiments/flight/)

Each race draws nine gates and a new wind. A small program sees the gates, chooses one pace and leaves tracking to a shared controller. It finished **867** of 1,024 courses, versus **860** for the network and **781** at a fixed 4.1 m/s. The time difference from the network is inconclusive. Replay a draw and inspect the clearance at each gate.

## 09　A move of its own

[Call a move](https://heuristic-learning.vercel.app/lab/go.html?lang=en) · [Remove one rule](https://heuristic-learning.vercel.app/lab/go.html?lang=en&move=96#source) · [Play White](https://heuristic-learning.vercel.app/lab/go.html?lang=en&mode=play&color=white) · [Sources and game records](experiments/go_anchor/)

KataGo S65M scored legal moves in 40,888 positions. A standalone [C player](experiments/go_anchor/board.c#L389-L413) now checks the board and ranks candidates using [192 learned trees](experiments/go_anchor/policy.h). On 10,161 held-out positions it matched the teacher’s first choice **43.6%** of the time. Hand rules matched 9.8%, shuffled feedback 2.1%. It won eight games against the hand rules and lost all eight to one-visit KataGo.

On move 96, omitting one rule regained agreement with the teacher. On move 108, the same edit lost it. Across the panel, that edit gained 192 matches and lost 245. Inspect each branch and try your own continuation.

## 00　Hold it steady

<a href="https://heuristic-learning.vercel.app/?lang=en#adroit"><img src="showcase/assets/adroit/alignment.png" width="100%" alt="Stand a horizontal pen upright and hold it steady. Concept artwork above. Steps 0, 30 and 200 of one simulation below. The angle from vertical falls from 89.95° to 49.41° to 2.84°."></a>

[Watch in 16 seconds](https://heuristic-learning.vercel.app/assets/films/HL-Alignment.mp4) · [Run the simulation](https://heuristic-learning.vercel.app/lab/hand.html) · [Scrub the motion](https://heuristic-learning.vercel.app/?lang=en#adroit) · [Evidence](experiments/atlas/) · [Poster and trajectory](experiments/adroit_study/)

Pen spinning was the inspiration. Our task is to orient a pen to a given axis in AdroitHandPen-v2 and stay within tolerance for the last 50 control steps.

A **432-byte WebAssembly module** reads the target and clock. It passed 1,024 of 1,024 fixed-start trials. Moving the initial position by two millimetres dropped that to 61 of 256. The controller had no way to tell the starts apart.

We searched for new motions and let the program measure the initial offset. On a fresh set of 384 paired shifted starts, hiding that offset gave 339 successes. Restoring it recovered 36 trials and lost four, for 371 in total. This version is 24,631 bytes. The original 432 bytes include 240 bytes of learned motion data. Both sizes exclude the host, runtime memory and simulator. A model helped design the search. Neural policies served as comparisons.

## 01　Hear a black hole

<a href="https://heuristic-learning.vercel.app/lab/chirp.html"><img src="showcase/assets/sky.webp" width="100%" alt="Concept illustration of a black hole binary. Open the lab to change the orbit and inject a synthetic signal into real detector noise."></a>

[Change the orbit](https://heuristic-learning.vercel.app/lab/chirp.html) · [Explore results](https://heuristic-learning.vercel.app/?lang=en#chirp) · [Detector](experiments/chirp/) · [Paired outcomes](experiments/chirp_diagnostics/)

We probed a trained convolutional network with noise, gradients and 17,280 interventions. Combining those responses with physics led to a **3,642-byte WebAssembly detector** for pairs of whitened signals.

| O4b and O4c | Pick and localise / 145 ↑ | Timed alert / 145 ↑ | Background alerts / 290 ↓ |
| --- | ---: | ---: | ---: |
| Neural reference | 110 | 75 | 5 |
| Teacher-guided program | 118 | 106 | 13 |
| Physics-only control | 126 | 112 | 8 |

The first task asks for the correct clip out of three and a time within 200 ms. The program retained 102 of the 110 cases the network solved. A physics-only control also solved all 16 additional wins. These results demonstrate independent execution. The incremental benefit of the network's feedback remains open.

The [binary lab](experiments/chirp_orbit/) adds synthetic signals to real backgrounds. Those demonstrations are separate from the recorded observations in the table.

## 02　A ruler made of light

[Measure depth and rotate the point cloud](https://heuristic-learning.vercel.app/lab/stereo.html?lang=en) · [Program and evaluation](experiments/stereo/)

Dense stereo matching trails the network. Does the program know when to abstain? On 26 fresh pairs, with the matcher and coverage held fixed, learned abstention reduced mean bad-pixel rate from 5.38% to 3.66% against a hand-written rule.

## 03　A voice under the noise

[Listen blind](https://heuristic-learning.vercel.app/lab/speech.html?lang=en) · [Gain policy](experiments/speech/voice-core.mjs) · [The failure, two repairs and 33 unseen speakers](experiments/speech/)

Less noise came at a cost to intelligibility. The first program tracked the wrong axis. After a fix and new harmonic and phase observations, 29 of 33 new speakers improved in average STOI. Across noisy clips that score rose from 0.669 to 0.692, still below the network’s 0.807. Click the spectrogram to trace an actual gain decision.

## 05　Before the turn

[Predict a storm center](https://heuristic-learning.vercel.app/lab/cyclone.html?lang=en) · [Switch off a term](https://heuristic-learning.vercel.app/lab/cyclone.html?lang=en&case=barijat#source) · [Equations and results](experiments/cyclone/)

Given five positions and the date, mean 72-hour errors on 157 storms were 1,016 km for constant motion, 747 for a 34-term formula and 730 for a trajectory network. A global weather model with atmospheric fields appears in a separate case. Historical research only.

## 10　Code sits the exam · Pilot

**Can one example change the program?** We formalized a construction problem from question 19 of China’s 2024 Gaokao mathematics paper I. Feedback on examples with five terms per group selected a program. On the original four-term task, it found valid partitions for 175 of 182 feasible deletion pairs. With one key example removed, the same tie-breaking rule chose a program that found 153.

[Remove the example · 中文](https://heuristic-learning.vercel.app/lab/exam.html#ablation) · [Code, proof and seven misses](experiments/exam/) · [Plan for a complete paper](docs/FLAGSHIPS.md#ep-10)

Researchers supplied the formalization and proof. These are parameter variations of one question. Evaluation on a complete unseen paper is still pending.

## Reproduce locally

From the repository root, run either program with Node.js 18+ and no packages, online model or GPU.

~~~sh
node experiments/atlas/hand/cpu/run.mjs experiments/atlas/artifacts/cpu/hl_tiny.wasm 0 0 1 0
node experiments/chirp/cpu/run.mjs
~~~

The first command returns 24 actuator values. The second scores three real clips surrounding GW150914. Use Python 3.12's standard library to build the [site](showcase/) in an empty directory and serve it locally.

~~~sh
python3 -B scripts/build.py
python3 -m http.server 4174 --bind 127.0.0.1 --directory dist
~~~

[Local site](http://127.0.0.1:4174/?lang=en) · [Adroit reproduction](experiments/atlas/REPRODUCE.md) · [CHIRP reproduction](experiments/chirp/REPRODUCE.md) · [Data and software notices](NOTICE.md)

Research notes include [replay visibility](experiments/replays/), [168 macro placements](experiments/chip/), [a GUI shortcut in crafting prediction](experiments/inventory/) and [active math probes across six exam papers](experiments/exam_active/).
