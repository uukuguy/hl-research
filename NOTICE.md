# Sources, changes and attribution

This is an independent research project. References identify the work we studied. No endorsement by the authors or data providers is implied. The license notices below apply to the corresponding third-party components. They do not grant a blanket license to the entire collection.

## Ideas and artwork

- Jiayi Weng, [Learning Beyond Gradients](https://trinkle23897.github.io/learning-beyond-gradients/) and [Beating Neural Nets with Code](https://trinkle23897.github.io/beating-neural-nets/). The [Unitree demonstration](https://github.com/unitreerobotics/unitree_dex5s_pen_spin) and Weng's [spinning experiment](https://github.com/Trinkle23897/beating-neural-nets/tree/main/unitree) are background for the [research question](docs/THESIS.md). We conduct our own experiments with a different robot model and task.
- The series cover uses an AI-generated concept illustration of pen spinning. The episode 00 poster pairs an AI-generated illustration of the goal with three frames from one Adroit simulation. The lower strip, interactive replay, 16-second film and [trajectory graphic](showcase/assets/adroit/three-poses.png) use recorded simulator transforms rendered in Blender. The gold trace on the replay, film and trajectory graphic follows the projected top centre of the pen cap at each step. The arc on the illustration is decorative. The [binary star illustration](experiments/chirp/site/sky.js) and proposed episode drawings are explanatory artwork.
- The GitHub mark links to the source repository. GitHub and its logo are trademarks of GitHub, Inc. See the [logo guidelines](https://github.com/logos).

## Adroit and Atlas

The Adroit Pen model is copyright Vikash Kumar, licensed under Apache 2.0. See the [model header](https://github.com/Farama-Foundation/Gymnasium-Robotics/blob/main/gymnasium_robotics/envs/assets/adroit_hand/adroit_pen.xml), [asset notices](https://github.com/Farama-Foundation/Gymnasium-Robotics/blob/main/gymnasium_robotics/envs/assets/LICENSE.md) and [environment](https://robotics.farama.org/envs/adroit_hand/adroit_pen/). We used Gymnasium Robotics 1.4.3 and [MuJoCo 4.2.0](https://github.com/google-deepmind/mujoco). We compiled the environment configuration to a MuJoCo binary model and changed the presentation, camera and materials. The offline file embeds the engine, the adapted ESM wrapper, and the corresponding third-party notices under “来源与第三方许可”. The [build script](experiments/atlas/site/build.py) collects these notices from the installed distributions.

The [reproduction guide](experiments/atlas/REPRODUCE.md) lists the DAPG, Minari, MIT-BIH and M4 sources and the scope of each comparison. The archival scripts and numerical results include additional experiments beyond episode 00. Heartbeat tests are research examples only, with no clinical use.

## CHIRP

See [GWOSC attribution, transforms and acknowledgements](experiments/chirp/NOTICE.md) and the [Apache 2.0 license](experiments/chirp/LICENSE-MLGWSC.txt) for the MLGWSC-1 reference work. The neural weights are fetched separately by the optional research pipeline. Our offline lab includes eight sets of processed H1/L1 samples from the [Gravitational Wave Open Science Center](https://gwosc.org/acknowledgement/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These were resampled, whitened and cropped. The synthetic signal and optional disturbance in the orbit sandbox are generated separately at runtime. The audio uses instrument data and synthesized signals.

## Gaokao mathematics pilot

See the [public dataset audit and attribution](experiments/exam/COVERAGE.md) and [source revisions](experiments/exam/sources.json). The construction pilot uses the mathematical conditions of the 2024 New Curriculum Paper I, mathematics question 19. The diagrams, parameterized data, programs and exposition were prepared for this study. The repository does not distribute the question banks or exam scans.

## Typography

[Space Grotesk](showcase/assets/fonts/space-grotesk-LICENSE.txt), [Manrope](showcase/assets/fonts/manrope-LICENSE.txt) and [IBM Plex Mono](showcase/assets/fonts/plex-LICENSE.txt) are included with their SIL Open Font License 1.1 notices. Chinese text uses local system fonts.

## S01 06 · Flightmare

The [offline flight lab](experiments/flight/) uses [Flightmare](experiments/flight/FLIGHTMARE-LICENSE.txt) and [Three.js](experiments/flight/THREE-LICENSE.txt) under MIT, plus unmodified Eigen headers and the Zig/WASI runtime. [Sources, changes and build instructions](experiments/flight/README.md) and [third-party notices](experiments/flight/RUNTIME-LICENSE.txt) accompany the distribution. The emitted lab embeds the notices. The landscape and craft are procedural. The silent short and still show a selected run computed from the disclosed seeds.

## S01 02 · Stereo

The three ETH3D examples and derived data are licensed under [CC BY-NC-SA 4.0](experiments/stereo/DATA-LICENSE.txt), including the embedded copies in the offline lab. Attribution, source links, modifications and the scope of the license accompany [the study](experiments/stereo/). All other benchmark data and RAFT-Stereo weights must be obtained from their respective sources.

## S01 03 · Speech

The [speech lab](experiments/speech/) uses one excerpt from [LibriSpeech](https://www.openslr.org/12/), © 2014 Vassil Panayotov, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [attribution](experiments/speech/DATA-LICENSE.txt) identifies it and describes resampling, noise mixing and filtering. The comparison waveform was produced by the official [DeepFilterNet3 release](https://github.com/Rikorose/DeepFilterNet/releases/tag/v0.5.6). No speech model, network weights or executable from that release are included.

## S01 05 · Historical cyclones

The [cyclone study](experiments/cyclone/) uses historical NOAA IBTrACS positions and public-domain Natural Earth II relief. A separate illustration adapts Google’s [WeatherNext 2](https://github.com/google-deepmind/weathernext) example, with [Apache 2.0](experiments/cyclone/LICENSE-WEATHERNEXT.txt) code and CC BY 4.0 materials. See [changes, references and ECMWF attribution](experiments/cyclone/DATA.txt). Alet et al., [Operational Tropical Cyclone Forecasting with AI](https://doi.org/10.1038/s41586-026-10953-2), Nature (2026). These are historical research examples only. Follow official weather agencies for current warnings.

## S01 09 · 19×19 Go

The [Go experiment](experiments/go_anchor/) queried [KataGo](https://github.com/lightvector/KataGo) 1.18.1 with the public [Kata1](https://katagotraining.org/) b6c96 S65M network. [GNU Go](https://www.gnu.org/software/gnugo/) 3.8 was a separate GTP opponent. Jiayi Weng’s [Go setup](https://github.com/Trinkle23897/beating-neural-nets/tree/ddc91fccf671defefda8c1cdb3f2c64766b1ec75/go) supplied the external referee and configuration for reproducible comparisons. The [pinned engine inputs](experiments/go_anchor/REPRODUCE.md) are not redistributed here. The rules, scorer, board renderer and game records were created for this study. LightGBM was used while deriving the branches.
