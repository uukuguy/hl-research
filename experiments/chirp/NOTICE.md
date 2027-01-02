# Data and model provenance

## GWOSC

The strain data and catalog metadata are from the [Gravitational Wave Open Science Center](https://gwosc.org/acknowledgement/), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We extracted 32-second segments, resampled, spectrally whitened, and cropped them to pairs of 8-second clips at 2048 Hz. The demonstration includes counterfactual views such as artificial disturbances. No endorsement by the source institutions is implied. Source URLs, detector names and hashes of unwhitened windows are in the three inventory files in the evidence directory. See also the public data releases [O1/O2](https://doi.org/10.1016/j.softx.2021.100658), [O3](https://doi.org/10.3847/1538-4365/acdc9f) and [O4a](https://doi.org/10.3847/1538-4357/ae211e).

"This research has made use of data or software obtained from the
Gravitational Wave Open Science Center (gwosc.org), a service of
the LIGO Scientific Collaboration, the Virgo Collaboration, and
KAGRA. This material is based upon work supported by NSF's LIGO
Laboratory which is a major facility fully funded by the National
Science Foundation, as well as the Science and Technology
Facilities Council (STFC) of the United Kingdom, the
Max-Planck-Society (MPS), and the State of Niedersachsen/Germany
for support of the construction of Advanced LIGO and construction
and operation of the GEO600 detector. Additional support for Advanced
LIGO was provided by the Australian Research Council. Virgo is funded,
through the European Gravitational Observatory (EGO), by the French
Centre National de Recherche Scientifique (CNRS), the Italian Istituto
Nazionale di Fisica Nucleare (INFN) and the Dutch Nikhef, with
contributions by institutions from Belgium, Germany, Greece,
Hungary, Ireland, Japan, Monaco, Poland, Portugal, Spain. KAGRA
is supported by Ministry of Education, Culture, Sports, Science
and Technology (MEXT), Japan Society for the Promotion of Science
(JSPS) in Japan; National Research Foundation (NRF) and Ministry
of Science and ICT (MSIT) in Korea; Academia Sinica (AS) and
National Science and Technology Council (NSTC) in Taiwan."

## Neural reference

[Schäfer et al., MLGWSC-1](https://arxiv.org/abs/2209.11146). Reference weights and neural architecture by the [TPI FSU Jena entry](https://github.com/gwastro/ml-mock-data-challenge-1/tree/6d5e62fdf866126cde53c10e198d8897731fb841/submissions/TPI_FSU_Jena). The original repository provides the Apache License 2.0. See LICENSE-MLGWSC.txt. Model weights are fetched only by the optional research pipeline from a pinned revision and checked before use. They are not bundled with the player.

HL Research adapted the architecture for local evaluation in teacher.py. Changes include constructing layers from group descriptions, loading only pinned weights on CPU and emitting raw logit differences per window without trigger clustering. The NumPy and SciPy front end implements the documented Welch PSD and truncated inverse amplitude spectrum method. This study uses distinct data selection, timing, scoring, control tasks and evaluation code. It is not an official challenge result.

## Program

The generated C detector has no embedded checkpoint, downloaded neural layer, lookup by event ID or runtime imports in its WebAssembly form. It uses analytic phase families, learned scalar constants and paired matched filtering. The optional audio reproduces processed sensor data or a matching curve, with no musical backing.
