# Roadmap

What is coming next, and what is not.

This file was rewritten for `v0.6.0-rc1`. The version before it listed
nineteen phases of a Python application as done — structure prediction,
docking, molecular dynamics, a plugin marketplace, a VR mode — none of which
exists any more. Leaving it in place would have made the published roadmap
contradict the software it was shipped with.

## Current status: v0.6.0-rc1

Four trained heads over frozen ESM-2 embeddings — disorder, solvent
accessibility, stability and solubility — with a command-line tool for batch
work and a Tauri desktop application with a structure viewer. Everything a
prediction rests on is recorded: head build, weights digest, device, batch and
chunk size, input and output digests, and the limitations from the model card.

The command-line tool is the measured and tested part. What makes this a
release candidate rather than a release is below.

## Before dropping the `-rc1`

In order. Each is a thing that is currently unknown or unfinished, not a
feature.

- ~~**Publish the model weights.**~~ **Done, 23 December 2026.** All four heads
  are on Hugging Face under `dyber-pqc`, uploaded with `scripts/publish_hf.py`
  and verified afterwards: each weight file's SHA-256 as the Hub stores it
  matches the digest in its own metadata. `disorder`, `burial` and `stability`
  are gated with automatic approval, so obtaining them records an acceptance of
  the model licence — which is what the licence's redistribution term actually
  rests on. `solubility` is ungated, because CC BY-SA 2.1 JP grants
  redistribution outright. Checked from outside: an anonymous download of
  `solubility` succeeds and one of `disorder` fails with `GatedRepoError`,
  which is the gate working.

  Every accuracy figure in this repository now describes weights somebody else
  can obtain, and the four `.safetensors` files — which are gitignored and
  existed in exactly one working copy — have a second home.

  The dataset card repositories were briefly gated too, by a bug in the
  publishing script that applied the model-licence gate by task name without
  checking it was a model. They hold a card and a manifest describing data
  derived from public sources and carry no such restriction; the gate is off
  again and the script now asks what kind of repository it is looking at.

- **Install and run the artefacts, not just build them.** The release workflow
  has run. The `v0.6.0-rc1` tag built eleven assets on 2026-11-16 — desktop
  installers produced on `ubuntu-22.04`, `macos-latest` and `windows-latest`,
  plus command-line archives for four targets — and all eight jobs succeeded.
  What has not happened is anybody installing one. The `.dmg`, `.AppImage`,
  `.deb` and `.rpm` exist as artefacts and have never been opened on a
  machine. A build that compiles is not an installer that runs.
- **Signed installers.** The pipeline is wired for all of it and uses
  whichever credentials exist, so what is left is buying them: an Apple
  Developer account for notarization and a Windows code-signing certificate,
  which since June 2023 means renting signing from a cloud service rather than
  holding a key file. [SIGNING.md](SIGNING.md) says what each one buys and what
  secret it goes in. The checksum signature needs no certificate at all and is
  waiting only on a key being generated.
- **Agree across platforms. Linux done, macOS not.** Every number in the
  documentation was produced on one Windows workstation. The released Linux
  command-line archive from `v0.6.0-rc1` has now been downloaded, checked
  against the published `SHA256SUMS`, unpacked under Linux (WSL2, Ubuntu
  24.04) and run: `opendna models` verifies all four heads to the same
  digests, and `opendna selftest` reports 18 passed, 0 failed, 0 not checked
  -- every invariant and all nine pinned values within tolerance, from a
  CI-built Linux binary.

  That is the first time any released artefact of this project has been run
  anywhere. It leaves two things open. macOS has not been tried, and the
  Linux run shares this machine's CPU, so it tests the operating system, the
  libc and the shipped binary rather than different hardware.

  It also turned up a failure worth fixing before anyone else meets it: the
  first attempt exited 3 because a Hugging Face token was present and
  expired. ESM-2 is a *public* model, so a user with no token at all fetches
  it fine; a user whose token has lapsed cannot. Supplying a credential that
  is refused is currently worse than supplying none, and retrying anonymously
  when a public repository rejects a stale token would fix it.
- **Load the embedding model concurrently. Done.** `download_file` took a lock
  and wrote inside the Hugging Face cache even for a file already in it, and on
  Windows a second process doing that at the same time was refused the weights
  outright. `weights::fetch` now resolves a cached repository itself and reads
  the blobs, which is what the staged path always did and is safe for any
  number of processes. Measured: three concurrent runs through the cache all
  succeed and produce byte-identical output; the two inference tests no longer
  take a mutex, and their running in parallel is the regression test.

  What is still single-writer is the *first* download, before anything has
  cached the model. That is one run on a fresh machine, not a property of
  normal use, and the error says that narrower thing rather than sending people
  to `stage` for a problem they no longer have.

  Two things fell out of it. A cached repository is no longer re-checked
  against the Hub, which is the direction this project wants — an embedding
  model that changed under a study would change its results. And the manifest
  now records the embedding model's path and size in the cache case, which it
  could not before because nothing resolved a path; the digest is still absent,
  because hashing 568 MB costs about as long as a small run.
- **Let `selftest` check the heads that are present. Done.** It needed all four
  and exited 3 with fewer, which was wrong for the common case: a lab that
  wants only disorder could not verify the head it has. It now tests whichever
  are installed and reports the rest as not checked, naming the absent head as
  the reason -- the same machinery it already used for a pinned value recorded
  from another build. A head that is present but corrupt is still exit 3, and
  so is a directory with no heads at all, because neither is a choice about
  what to install.

  Measured on each subset: all four, 18 passed; disorder alone, 7 passed and
  11 not checked; burial alone the same; solubility alone, 2 passed and 16 not
  checked. No heads and a corrupt head both exit 3.

  Two things came out of doing it. The determinism check -- the most important
  one here, since nothing else matters if two runs disagree -- was tied to the
  disorder head and so would have gone missing for exactly these partial
  installs; it now runs against whichever head is present and names it. And a
  pinned value skipped because its head is absent no longer reports as
  "this install runs an unidentified build", which was a true sentence about a
  head with no build id and a false one about a head nobody installed, and
  which the summary then counted as numerical drift.

  Solubility still has no invariant of its own -- one number per sequence has
  no shape or ordering to assert -- so an install with only that head gets its
  pinned value, its determinism check and nothing more. The report says so.
- **Check resuming at the scale it is for.** `--checkpoint` is verified
  byte-identical across an interruption on runs of a few chunks, including a
  real process kill. Nothing has tested a run of tens of thousands of
  sequences interrupted hours in, and none of it has been repeated on a GPU.

## After that

Ordered by how much it would change what somebody can conclude from a result.

### Measurement

- ~~**An external benchmark for solubility and accessibility.**~~ **Both now
  have one.** Accessibility is scored against CB513, TS115 and CASP12 with
  NetSurfP-2.0's and 3.0's own published figures beside it, and solubility
  against the DeepSol independent test set; both are produced by the scripts
  that compute them rather than written into the cards by hand, and both are on
  the model cards and in [BENCHMARKS.md](BENCHMARKS.md).

  Neither flatters the head. Accessibility loses to NetSurfP on every set and
  the gap widens as the sets get harder; solubility, scored as a ranking check
  against a benchmark that measures a different quantity, comes out close to
  chance. Four candidate explanations for the accessibility spread have been
  measured and ruled out — length, windowing, the normalisation convention,
  sequence overlap with training — and so has fold-level homology, which was
  the last one standing. What is left is the frozen representation and the
  head's capacity.

  The original entry said the obstacle was access to files. That was wrong in
  an instructive way, and the paragraphs below record why: the problem was
  almost never a restrictive licence but the absence of any stated terms, and
  for accessibility the ground truth turned out not to need anyone's files.

  **There is now a plan**, in [BENCHMARKS.md](BENCHMARKS.md), and the two
  heads need different things. Accessibility may not need anyone's files at
  all: RSA is computed from coordinates, the PDB places no restriction on
  reuse, and a list of accession codes is not a redistributable work, so the
  ground truth can be recomputed with the DSSP already here and compared
  against the figures NetSurfP-2.0 and 3.0 published for the same sets. What
  has to be settled first is the RSA normalisation convention, the chain and
  region definitions, the DSSP version, and the overlap with training data --
  any one of them can make a comparison meaningless.

  Solubility is harder, and not for the reason assumed. Its ground truth is
  experimental so nothing can be recomputed, and the available benchmarks
  score a different quantity: binary soluble-or-not recombinant expression,
  where this head predicts a continuous eSOL percentage from a cell-free
  system. A comparison is worth making as a ranking check and must be
  declared as one.

  **The terms have now been read**, and they change the shape of the problem.
  The obstacle is almost never a restrictive licence; it is the absence of
  any licence on the data, which permits redistribution no more than a
  restriction would. PDB coordinates are CC0 1.0, so accessibility is clear
  end to end and clear commercially. Every solubility candidate -- DeepSol,
  PEER, SoluProt -- ships code under MIT or Apache 2.0 with **no stated terms
  on the data at all**, and the SoluProt test labels were supplied to its
  authors by personal communication rather than through a licensed release.
  Scoring locally and publishing the number and the script is fine for a
  research figure. A commercially clean solubility head means retraining on
  data whose terms are known, which is the same task as removing the eSOL
  share-alike.
- **A CAID entry rather than a reimplementation.** The 0.941 on CAID3
  Disorder-PDB was produced by running the published protocol against the
  reference file, independently recomputed in numpy, and is not an official
  entry.

  **CAID4 has closed.** The organizers' own timeline gives a challenge start
  of 1 March 2026, a submission deadline of 30 June 2026 (already extended
  once, from 30 May), preliminary results on 1 December 2026 alongside CASP17,
  and publication on 1 July 2027. That deadline passed before this command
  line existed, so the next opportunity is CAID5, which has no announced
  dates.

  CAID wants a *container*, CPU-only, that reads a FASTA of many sequences and
  writes one file per protein as `index residue score binary`, under a
  directory named for the flavour predicted. **`predict --caid-dir` now writes
  that layout**, verified against all 319 CAID3 Disorder-PDB targets, so the
  output side of the contract is done; see
  [CAID.md](../crates/opendna-cli/CAID.md).

  **The submission container now exists**: `caid/Dockerfile` and
  `caid/entrypoint.sh`, built and exercised by the `CAID container` job on
  every commit. It takes the input FASTA and the output directory as
  arguments, runs with `--network none`, carries no certificate roots at all,
  caps its threads, and writes `disorder/<accession>.caid` plus the
  `timings.csv` their guidelines put on the software rather than on their
  harness. Their actual developer guidelines were read rather than inferred,
  and two things this roadmap previously said were wrong: the embedding model
  must be kept *out* of the image, not baked into it, and the timing file is
  ours to write.

  Three things still stand between that image and an entry:

  1. **It has never produced a prediction.** CI has no weights -- they are
     published separately -- so what CI proves is that the image builds, the
     entrypoint runs and every refusal fires with the right exit code. The
     prediction path is verified outside the container over all 319 CAID3
     targets, which is the same binary and the same arguments, but that is not
     the same as having run the thing being submitted. A single run on a
     machine holding the weights closes this, and no code.
  2. **Precomputed embeddings are not read.** CAID would rather hand the
     software a `.npy` or `.h5` of language-model embeddings than mount a
     model for it. Nothing here reads one, so they would have to mount 568 MB
     on our behalf -- allowed, but the second choice.
  3. **Registration**, and an email to `caid@idpcentral.org`.

  None of it can be done retroactively for round 4.
- **Out-of-domain detection.** The disorder head's confidence predicts error,
  which is not the same thing: a sequence from a family it never saw can still
  produce a confident wrong answer. The one proxy tried here — whether a
  residue's 5-mer appeared in training — carried no information at all, and
  that rejection is recorded so it is not retried blindly.
- **Intervals that vary with the input.** Split conformal gives a constant
  half-width, so a regressor's interval is wider than it needs to be where the
  head is reliable and narrower where it is not. The conditional coverage on
  each card shows where. A normalised or locally adaptive variant would fix
  the shape; it also needs more held-out data than some of these splits have.
- **Honest coverage for accessibility.** Its intervals undercover at every
  level, because clustering the splits by sequence identity breaks the
  exchangeability conformal assumes. Clustering is the right way to build the
  splits, so the fix is a method that does not need the assumption.

### Operations

- **Run the pipelines against their engines.** The Nextflow and Snakemake
  modules have never been executed by Nextflow or Snakemake: neither is
  installed on the machine they were written on. What is verified is the
  behaviour they depend on.
- **Resume inside a pipeline.** Both engines give a retried task a fresh
  working directory, so a checkpoint has to live somewhere that outlives the
  attempt. Where that is depends on the cluster's filesystem.
- **A GPU other than one.** The finding that batching costs time on a GPU
  comes from a single RTX 2000 Ada. `--batch-tokens` exists so somebody can
  measure theirs.

### Possibly

Not promised, and each would need its own justification before being started.

- A larger embedding model, if one ever helps. ESM-2 650M was tried and
  rejected: it made disorder worse on every external metric for four times the
  weights.
- More heads beyond the antibody one planned below, where a dataset exists that
  can be redistributed and a baseline exists to be measured against.
- Structure-aware features, which stop being speculative once predicted
  coordinates are available: see tranches 3 and 5 below.

## Putting the removed capabilities back

`v0.5.x` advertised structure prediction, docking, molecular dynamics,
free-energy calculation, sequence and backbone design, antibody modelling and
an HTTP API. The rewrite removed all of them, and the plan now is to put them
back — under the condition that made removing them worth doing.

**The condition.** A capability arrives with a measured number and a stated
baseline, or it does not arrive. That is what separates this from the version
that listed nine things and did them badly. For a trained head it means a
held-out split, a baseline it beats, and a generated card. For an integration
it means recording which engine ran, at which version, with which digest, in
the run manifest — and refusing when the engine is absent rather than
substituting something cheaper.

**Implement or integrate.** Six of these are decades of specialist work that
other people have already done and published. Writing a force field, a docking
search or an AlphaFold trunk here would produce a worse version of software
that already exists, which is the failure this project was rewritten to
escape. So the plan distinguishes:

- **Implemented here** where the model is small enough to port honestly and
  the licence permits it, and where doing so keeps the no-network, no-runtime
  promise.
- **Integrated** where the right answer is to drive an existing engine, with
  the same provenance discipline the heads get. OpenDNA has no concept of an
  external engine today; building one is the prerequisite for four of these,
  and it is the next structural piece of work.

### Order of work

Each tranche is shippable on its own, and each later one depends on an earlier
one rather than on all of them.

**1. Python bindings. Done.** `bindings/python` is a pure-Python package
driving the command-line tool, so it inherits the exit-code contract, the
weight verification and the run manifest rather than reimplementing them. A
compiled extension would have meant a wheel per platform and a second code path
to keep honest, for the same four predictions.

The provenance is the point. Every `Run` carries its manifest, its limitations
and the head's licence, `cite()` prints what a methods section needs, and
`Run.frame` writes all of it into `frame.attrs["opendna"]` — because what gets
passed to the next function is the frame, not the `Run`, and `attrs` is the one
thing pandas preserves across a copy. A result whose manifest the tool did not
write is refused rather than returned bare, and there is no flag for turning
that off.

`installed()` answers "which heads, which digests" as data, by reading the
lockfile `opendna models --lock` writes; `models()` still returns the prose
report unparsed, because parsing prose into a promise is how a check stops
checking. `fold()` returns the written structures and the engine manifest
behind each. 23 tests, all passing against a release build and the real
weights.

`opendna humanness` now has `--format json` and `-o`, which it did not when
the package was first written — it printed only a table for a person to read,
and a binding would have had to scrape prose. The JSON carries the same
caveats the text report prints under its table, because a machine-readable
path that dropped them would be the same numbers with the part that says what
they mean removed. With a path it writes a manifest recording the table's
digest, its donor count and the smallest prevalence it can express, which is
what pins the meaning of every number in the file. `humanness()` wraps it and
returns a `Humanness`, deliberately not a `Run`: nothing was predicted, so
there is no head, no device and no interval to carry.

`split` and `merge` are still absent; `merge`'s refusal to join parts from
different runs is the part of them worth exposing.

**2. An external-engine adapter. Done.** `crates/opendna-engine` discovers an
installed engine, identifies it by the version string it prints and the digest
of the file that would run, and pins it in an `engines.lock` the way
`models.lock` pins a head. `opendna engines` is the command. Four engines are
declared — ESMFold, ColabFold, Vina and an OpenMM-capable interpreter — and
ESMFold and ColabFold are driven by tranche 3; Vina and an OpenMM-capable
interpreter are declared but not yet used, which the command says outright.

**3. Structure prediction, integrated. Done.** `opendna fold` drives a local
ESMFold or ColabFold install through the adapter and writes one PDB per
sequence with a manifest naming the engine, its version, the digest of the file
that ran and the command line it was given. Not a port: ESMFold is 2.6 GB with
a folding trunk whose faithful reimplementation is a project of its own, and a
half-faithful one would produce coordinates nobody should trust.

The part worth saying out loud is the check. Every file in the engine's output
directory is parsed and matched to a requested sequence by its residues rather
than by its filename, so a structure filed against the wrong sequence — the
ordinary way a folding batch goes quietly wrong — exits 5 instead of being
written. Ties that the residues cannot break are refused with the candidates
listed, not resolved by directory order.

What is not done: multimers, which need each engine's own chain-separator
convention and a different check than "one chain, this sequence"; and any use
of the coordinates beyond writing them out. The desktop application opens a PDB
file, so a folded model can be viewed, but nothing yet measures one or feeds it
back into a head. `opendna-analysis` already computes solvent accessibility
from a structure, which is the obvious next thing to connect and is not
connected.

**4. Antibody humanness. Done, and not as a trained head.** The plan was a head
on frozen ESM-2 embeddings predicting human versus mouse. That plan was
measured before it was built and abandoned on the numbers.

A lookup table on the IMGT V gene call alone separates the two species at
**98.54%** held-out accuracy against a **68.91%** majority baseline. Four V
genes out of 56 human and 169 mouse appear in both cohorts. So a head's
headline accuracy would be a restatement of the germline catalogue, and the
honest version of that product is `grep`.

What shipped instead answers the question an antibody engineer actually asks —
not "is this human" but "which parts of this are unlike anything human", which
is where a humanising mutation goes. `opendna humanness` cuts a sequence into
overlapping 9-mers and reports, per window, the fraction of human donors whose
repertoire contains that exact peptide. The measure follows OASis (Prihoda et
al. 2022); the implementation is in `opendna-analysis`, not `opendna-ml`,
because given the table it computes a definition rather than estimating a
quantity. Nothing is trained and nothing is predicted, so there is no accuracy
to report, which is itself the point.

Two datasets back it, both from OAS (CC BY 4.0, confirmed from the
maintainers' own page):

* `humanness` — the prevalence table. 150 donor units were chosen for breadth
  because prevalence is a fraction of *donors* and a table of *n* donors can
  express only *n*+1 values; 9 of them contributed fewer than 500 sequences
  after filtering and are not counted, leaving 141 donors across 47 studies.
  The smallest expressible prevalence is 0.71%, so a 1% threshold means
  something; at 20 donors it would have meant "at least one donor". A
  threshold finer than a table can express is refused rather than reported.
* `antibody` — four evaluation cohorts from 54 units: human, mouse, a
  transgenic-mouse diagnostic where answering "human" is correct, and four
  out-of-distribution species. The donors of the two datasets are disjoint and
  the build fails if they are not.

The finding worth recording is why `antibody` has no train/test split. It was
built to have one. Clustering the V(D)J region at 90% identity put all 37
labelled donors in one component, because that region is mostly
germline-constant. Under the strictest reading of a shared lineage — an
identical rearrangement — the human donors mostly separate, but all 18 mouse
donors join into one group across three inbred strains and nine studies.
C57BL/6 and BALB/c animals are genetically near-identical and share public
rearrangements: one laboratory mouse is not an independent sample of its
species the way one person is. No grouped split exists, so the dataset is
cohorts, and both cards say so where a reader meets the numbers.

What is not done: light chains, which have their own germline repertoire;
paired-chain scoring; and developability beyond humanness — aggregation,
viscosity and expression are separate measurements with separate data. The
table's own caveat is that its donor units are shallow, so every prevalence is
biased down and its scores are **not** comparable with published OASis values.

**5. Sequence design. Done.** ProteinMPNN is small enough to port honestly —
1,660,485 parameters, MIT licensed — and inverse folding is a real capability
rather than a wrapper. It needs a backbone as input, which tranche 3 now
produces.

`crates/opendna-design` is the model and `opendna design` is the command.
Pointed at a structure it writes sequences for the backbone, with each one's
agreement with the deposited sequence and the model's own confidence in what it
chose. The weights are not redistributed here: `scripts/convert_proteinmpnn.py`
turns the published `.pt` into safetensors once, checking its digest rather
than recording it, and without the result the command exits 3 naming the file
it looked for.

The graph is the part that is finished and checked. `Backbone` reads a chain
out of a parsed structure — erroring on a residue with an incomplete backbone
rather than inventing a coordinate or dropping it quietly — derives the virtual
beta carbon, and builds each residue's nearest neighbours by alpha-carbon
distance. That list is compared index for index against the reference's for
both committed structures, which covers the distance epsilon, the
smallest-first selection, the tie-break and the length clamp in one assertion.
The test was confirmed to fail when the graph is built from the wrong atom.

The edge features are done too, and checked the same way. The generator now
also dumps the parameter-free half of the featurisation — the 400-wide radial
basis block and the clamped relative sequence offsets — because the fixture's
`features.E` is the edge tensor *after* the embedding layer, and checking
against that would have meant shipping somebody else's weights. The offsets are
integers, so the whole array is committed and compared; the basis block is
compared as whole 400-wide vectors at five edges spanning each chain, plus its
mean and standard deviation over every edge.

Regenerating the fixture reproduced every previously committed value exactly,
which is the first independent confirmation that switching coordinate noise off
and fixing the decoding order really does make it reproducible.

**That comparison immediately earned its keep.** The virtual beta carbon's
first coefficient had been committed as `-0.58773431`, two digits transposed
from the reference's `-0.58273431`. It moved every Cb by about 0.0085 Å, and
the geometric test written to guard exactly this — a bound on mean Ca-Cb
distance — passed without complaint, because 0.0085 Å is a sixth of its
tolerance and tightening it enough to see the error would make it fail on
ordinary crystallography. The edge-feature comparison caught it at once: the
same shift moves the Ca-Cb basis channels by 4e-3 against a 1e-5 tolerance. The
test's comment, which had claimed the mean bound would catch a mistyped
coefficient, now records that it did not and why.

The weight converter is written. `scripts/convert_proteinmpnn.py` turns the
reference's `.pt` into safetensors, because unpickling executes code in the
file — a `.pt` is a program rather than a document, and that cost belongs in a
script somebody runs deliberately, once, rather than in the binary everyone
runs. It checks the source digest instead of recording it, since a converter
that accepts whatever it is given produces a file whose provenance is a guess.
It writes a provenance record alongside, and the weights are still not
redistributed.

It also writes out every tensor's name and shape, and a copy of that is
committed. At 7 KB with no weights in it, it is the architecture with the
numbers taken out, and it lets the port's idea of the checkpoint be checked on
a machine that has never seen the weights. `weights.rs` therefore writes the
architecture out parametrically — from the layer count and the hidden width —
rather than as 118 copied names, so the test proves the port understands the
model's shape rather than that the copying was careful. It reproduces all 118
tensors and the published 1,660,485 parameters exactly, and was confirmed to
fail on a wrong message width.

Three things that test pins, each the natural mistake. An encoder layer updates
edges as well as nodes and carries a third normalisation for it; a decoder
layer updates nodes only, and conflating them would cost six tensors with no
shape error to show for it. The edge embedding and the sequence embedding have
no bias, while `W_e` does, so a loader that assumes every linear has one looks
for tensors the file does not contain. And the decoder's message function is
512 wide against the encoder's 384, because its edges carry the neighbour's
sequence embedding — that extra width is how information about already-decoded
positions reaches the positions still to come.

The encoder is written and reproduces the reference. Over both structures its
worst of 15,616 output values differs by **3.1e-6** against activations
reaching 3.7, which is float32 accumulation order and not a discrepancy.

**That check does not run in CI, and this is the point at which "verified" needs
qualifying.** It needs the weights, so it is `#[ignore]`d like the ESM-2
reference tests beside it, and this stage therefore adds no CI-checked tests at
all — the count stays at 265, with two more ignored. What CI still checks is
that the shapes this port expects are the checkpoint's. What it cannot check is
that the numbers are right. Anyone reading the badge should know the difference.

Two details were worth measuring rather than assuming, and the tolerance
comment now carries the measured figures instead of estimates. Candle names the
fast tanh approximation to GELU `gelu` and the exact error-function form
`gelu_erf`, while `torch.nn.GELU()` defaults to the exact one — reaching for
the obvious method gives the wrong function, and doing so shifts the worst
element to 5.4e-3, sixty-eight times the tolerance. And messages are summed
over neighbours then divided by a fixed 30, not averaged, while the graph has
48 neighbours: a residue with fewer neighbours genuinely contributes a smaller
update, and replacing that with a mean would be reasonable and would not be
this model.

One more thing the reference does that a port would not guess: node features
start at **zero**. Every residue begins knowing nothing and all of it arrives
over edges. Seeding them from anything else — a sequence embedding, say —
produces a model that runs and is not this one.

**The decoder is written, and the port reproduces the model.** Scoring a
sequence against a backbone — featurisation, both halves of the network, the
ordering mask and the output head — agrees with the reference to **2.3e-5**
over 2,562 log-probabilities, and the designed sequences come out identical to
the reference's character for character, for both structures.

The same caveat as the encoder applies and is the reason it is repeated here:
those checks need the weights, so they are `#[ignore]`d and CI does not run
them. The CI-checked count is still 265, with 15 ignored. **CI verifies the
shapes; a local run verifies the numbers.**

The ordering mask is where this stage could have gone quietly wrong. A
position may see the residues at positions decoded before it and must see
nothing of those after, which is implemented by comparing decode ranks — and
comparing them with `<=` rather than `<` lets every position see its own
residue. That failure does not look like a failure: the log-probabilities get
*better*, because the model is handed the answer it is meant to infer. The test
catches it at 1.5e-1, 735 times the tolerance, and the decoding order is
checked to be a genuine permutation before anything runs, since a repeated
position would do the same thing by another route.

Two tolerance comments in this crate first carried estimates written before the
test had been run, and both were wrong — 4e-6 against a real 3.1e-6, and 1.5e-5
against a real 2.3e-5. Both now carry measured figures, along with the measured
cost of the specific mistake each bound exists to catch. An estimate in a
tolerance comment is a claim about what the test proves, and it should not be
a guess.

**The sampler is written, and the model now designs.** Greedy decoding recovers
50.0% of crambin's native sequence and 55.3% of ubiquitin's — and, as it should,
these are *not* the sequences scoring produces. Each position is judged against
the residues actually chosen before it rather than against a sequence handed
over in advance; if the two agreed it would mean the feedback never reaches the
next position, which is the whole mechanism.

Sampling has no deterministic reference to compare against, so the machinery
underneath it is checked instead. Feed the one-position-at-a-time decoder the
true residue at every step and it is solving exactly the problem the all-at-once
path solves, so the two must agree — and they do, to **2.9e-6**, sharing no
code beyond the encoder. That makes the sampler trustworthy without a fixture
of its own.

**That test found a real bug rather than confirming an expectation.** Sampling
exponentiated `log_prob / temperature` directly, so at a temperature of 1e-4 a
log-probability of −2 became `exp(−20000)`: every weight underflowed to zero,
the total went to zero, and the draw fell through to the first residue in the
alphabet at every position. The output was a plausible poly-alanine sequence
and not an error — exactly the failure this project's rules exist to prevent,
produced by my own code. Subtracting the largest log-probability before
exponentiating fixes it, and a guard on a non-finite or zero total covers the
rest. The test is written at a temperature nobody would choose, which is why it
caught it.

Also worth recording, since assuming the previous major version would have been
silently wrong: `rand` 0.10 moved the convenience methods onto a new `RngExt`
trait, leaving `rand::Rng` as the low-level core trait. Code written against
0.9 does not fail to sample — it fails to compile, which is the good outcome.

**The command is written, and writing it turned up two things.** `opendna
design` reads a chain, designs for it, and writes FASTA or JSON with a
manifest beside it recording the checkpoint, the seed and the temperature —
which together are the whole of the run's randomness, so the same four reproduce
the same designs. On crambin it recovers 50.0–58.7% of the native sequence
across four designs at temperature 0.1, and all six of crambin's cysteines come
back in every one, which is the model reading real disulfide geometry rather
than amino-acid frequencies.

The first thing it turned up was in my own help text. I had written that
`--temperature 0` "makes the run deterministic and produces one distinct
sequence however many are asked for". The run disproved it: the decoding order
is randomised per design whatever the temperature, so greedy designs still
differ from each other — reproducibly for a given seed, but not identically.
Corrected rather than left standing.

The second was a fidelity gap. The reference omits the unknown residue `X` by
default (`omit_AAs='X'`) and this port did not, so a design could in principle
have carried an `X` — not something anyone can order from a synthesis house,
and output that would read as an answer. `Model::design` now takes it off the
table before choosing while `decode_with` still hands the caller all twenty-one
unmasked, which keeps the faithful-sampler and raw-machinery roles separate.

The checkpoint is verified against the digest its converter recorded, which
catches one flipped byte in 6.6 MB. That case deserves its own note: the file
opens, the tensors load, and the sequences it produces are accounted for by
nothing. It is neither a crash nor a bad input, so it exits 3, and the test for
it was falsified — with the check removed, the junk-bytes case is caught only
by accident and a swapped real checkpoint would not be caught at all.

Seven exit-code cases are checked against the compiled binary in CI without any
weights. What they cannot check is a design, so the honest summary of this
tranche stays: **CI verifies the shapes and the refusals, and a local run
verifies the numbers.**

What is not here: one chain at a time, so a binder designed out of its complex
ignores the interface that shaped it; no position-fixing, residue-biasing or
tied positions; and no soluble or side-chain variant of the model. And nothing
in this repository says whether a design folds — the model was trained to
recover native sequences, sequence recovery is not a success rate, and the
output says both.

That order was deliberate. A port of somebody else's trained model is only
worth having if it reproduces that model, so the first thing built was the
thing that can prove it does.
`scripts/gen_proteinmpnn_reference.py` runs the reference on committed
backbones with coordinate noise off and a fixed decoding order, and writes what
it saw to `crates/opendna-design/tests/data/proteinmpnn_reference.json`. The
tests read that file, so they need no Python and run in CI.

The fixture was checked against the outside world before anything was pinned to
it: it recovers **56.5%** of crambin's native sequence and **60.5%** of
ubiquitin's from the backbone alone, against a published median around 45–52%.
Wrong weights or a mistaken featurisation would land near 5%, so it is
measuring the model it claims to. Crambin is 46 residues and ubiquitin 76,
which puts fixtures either side of the 48-neighbour clamp — that clamp is a
branch, and an untested branch in a neighbour list is a wrong model that still
produces numbers.

Two things worth knowing before the rest is written. The 25 atom-pair
distances are *ordered*: `Ca-N` and `N-Ca` are different features, because a
pair is gathered against the first atom's neighbour list and neighbours are not
symmetric — read as an unordered set it halves to 15 and the edge vector comes
out 240 wide where the weights expect 400. And the radial basis centres span
`[2, 22] Å` stepping by `(max-min)/(count-1)` while their width is
`(max-min)/count`, so centres and width do not quite line up; that is what the
reference does, and reproducing the model means reproducing it rather than
correcting it.

The weights are not redistributed here. `v_48_020.pt` comes from the reference
repository, and both scripts check its SHA-256 rather than trusting a file that
happens to be in the right place.

**6. Docking, integrated. Done.** AutoDock Vina through the adapter. A scoring
function and a conformational search written here would be a worse Vina.

`opendna dock` takes a prepared receptor and a prepared ligand, a search box,
and runs Vina. `opendna_engine::dock` builds the command line, and
`opendna_engine::pdbqt` reads the format on both sides of it — enough of PDBQT
to compare an output with an input, and no more, because OpenDNA cannot write
one and will not make one.

Two things are deliberately refused rather than defaulted, and both are
refusals of a scientific claim rather than of a syntax.

**Preparation.** PDBQT is PDB plus a partial charge and an AutoDock type per
atom. Producing those is a published procedure with real chemistry in it, so
the inputs come from `prepare_receptor` (ADFR) and Meeko's
`mk_prepare_ligand.py`, and a file that was not prepared is refused with the
name of the tool that prepares it. A PDB parses — the coordinates are in the
same columns — and is still not a prepared ligand, so the check is the TORSDOF
record Vina itself requires rather than the file extension.

**The box.** It decides which pocket is being asked about. With none given the
command exits 2 and says why; `--box-from` will compute one from the atoms of a
file, which is arithmetic on coordinates and not a pocket-finder. A box holding
none of the receptor's atoms is refused before the engine starts, with the
box's extent and the receptor's printed one above the other, because that is a
run which otherwise completes and scores the ligand against empty space.

What the output checks are for is a class of failure folding does not have.
Vina exits 0 when its search finds no pose, printing a warning to standard
error and writing nothing; and because the output name defaults to the
ligand's, a stale file from an earlier run has the right name and the wrong
contents. So every pose is read back and compared with the ligand atom for atom
by AutoDock type — not by atom count, which does not separate two molecules of
the same size — its centre is confirmed to be inside the box, the poses are
confirmed to be in the order Vina writes them, and there must be no more of
them than were asked for. Each of those was falsified by breaking it on purpose
and watching the test that holds it fail. The seed is passed explicitly on
every run and recorded, because Vina's own default of 0 means "choose one" and
a run without a recorded seed cannot be repeated.

The command line is built from the option table in Vina's own
`src/main/main.cpp`, which is where the `--center_x=-12.4` spelling comes from:
Vina parses with Boost's `program_options`, which reads a bare negative number
after a flag as another flag, and binding-site centres are routinely negative.

**What has been verified, and where it stops.** Against AutoDock Vina v1.2.7
on one Windows workstation, using the 1IEP example from Vina's own repository:
the run reaches −13.201 kcal/mol where upstream's committed solution for that
system reads −13.234, the same seed gives a byte-identical output file twice
and another seed does not, `--box-from` the crystal ligand reproduces the
centre of the box the tutorial publishes for it, upstream's own solution file
parses to the affinities it states, a real output file of a different real
ligand is refused as stale, an unprepared file is refused by name, and a flag
Vina does not know reaches Vina and comes back as exit 1 carrying its message.
A pose whose furthest atom reached 0.1 Å past a face appeared on the first
`--box-from` run, which is the case the `outside` column reports rather than
refuses.

That real run also found a bug this code inherited from `fold`:
`--engine-arg --cpu` exited 2 with OpenDNA's own usage, because clap refuses a
value beginning with a dash unless told otherwise, and every flag worth passing
to an engine begins with one. `fold` had the same defect from the start,
documented example included.

What the real engine has not exercised is its own empty result: Vina exiting 0
having found no pose. A 2 Å box does not provoke it — Vina docks into it and
reports an affinity — so that path is covered by the stand-in alone, modelled
on the warning in `src/lib/vina.cpp`. One machine, one version, one receptor.

Not here: `ad4` scoring, which needs affinity maps `autogrid4` computes first
from a grid parameter file and is a second integration rather than another
value for a flag; flexible side chains, which change what a pose is and what
checking one means; and `--batch`, which docks a directory of ligands.

**7. Molecular dynamics, integrated. Done.** `opendna md` minimises a
structure and integrates it through an installed OpenMM. The Python dependency
is back, as a declared optional engine rather than as the backend the rewrite
deleted: the adapter looks for an interpreter that can `import openmm` and
pins it, and with none present the command exits 3.

This tranche is unlike the other three engine integrations, and the difference
decided its shape. OpenMM is a library, not a program. There is no command
line to build, and no choices the engine makes on its own — something has to
pick the force field, the integrator, the timestep, the constraints and the
non-bonded treatment. That something is OpenDNA, which means the method is
OpenDNA's code and not the engine's.

So the method is a file. A Python script embedded in the binary, written into
the output directory before the run, executed from there, and recorded in the
manifest by SHA-256, alongside the settings file holding every value it was
given. Two hundred lines, meant to be read. A number from this command can be
traced to the exact program that produced it rather than to a version string.

What that costs is the defence the other commands have. OpenDNA cannot say
"the engine chose that" about anything here, so the choices that are
scientific claims carry no defaults: no force field named is exit 2, and a
timestep longer than the constraints support is exit 2 as well, because bond
vibrations involving hydrogen have a period near 10 fs and a 2 fs step without
them held rigid produces a trajectory that runs to the end and is wrong. A
structure with no hydrogens is refused with the `pdbfixer` command that adds
them; hydrogens, missing atoms, protonation states, solvent and counter-ions
are all decisions taken before this command and none of them is guessed here.

Ten checks run on what comes back, and each was confirmed to fail a test when
broken on purpose — including two that initially masked each other, where the
atom count in the report and the atom count in the written file each caught
what the other was meant to, so neither was being tested. The fix was a test
per check and an error that names which claim it came from. The temperature
check deserves its own note: the band is ten standard deviations of the
expected fluctuation, `T * sqrt(2/N)`, which is far too loose to be a
measurement and is meant to be. A short run from a minimised structure
legitimately heats, and a check tight enough to notice that would fail honest
runs; what this catches is a thermostat that never acted, which misses by
hundreds of kelvin.

**What the real run found.** OpenMM 8.6.1 was installed and the command run
against it, and the first run refused a working engine. It compared the
minimised energy against the energy of the structure as the file gave it —
but OpenMM moves the atoms onto the constraints before minimising, and on an
input that was already at a minimum that move raised the energy by
0.11 kJ/mol. A correct minimiser read as a broken one. The baseline is now the
constrained structure, which is where the minimiser actually starts, and the
report carries both numbers. The second finding was softer: a misspelled force
field name came back as exit 1 asking for a bug report. The script already
diagnosed it cleanly; the Rust side threw the diagnosis away by mapping every
non-zero exit to the same error. Those two refusals now exit 4 with OpenMM's
own words. A third change came out of the water box: a cutoff larger than half
the periodic box is refused at exit 2 rather than reaching OpenMM and
returning a traceback.

This is the third tranche in a row where running the real engine found
something the tests could not. `dock` found a flag passthrough broken since
`fold` was written; this found a check that refused correct work. Writing
against documentation gets the API right and the behaviour wrong.

**Where this still stops being verified.** Twenty-two atoms for four
picoseconds, and 232 atoms of water for one. Nothing has been compared against
a published trajectory, no run is long enough to sample anything, and only the
Reference and CPU platforms have run — CUDA, which is what anybody would
actually use, has not. The thermostat check passed at 269.6 K against a 300 K
target, which is the band working as documented and also a fair demonstration
that on a small system it cannot say much. All of this is in the changelog's
known limitations rather than left to be discovered.

Not here: free energy of any kind, which sits on top of this and comes after
it; replica exchange; barostats, so this runs NVT and a system that should be
at constant pressure has no way to be; implicit solvent and membranes; and any
analysis of the trajectory at all — no RMSD, RMSF or radius of gyration.
`v0.5.x` printed those numbers, sometimes from a heuristic that ran when
OpenMM was absent, which is the specific thing this rewrite exists to delete.

**8. An HTTP API, if it is still wanted.** Technically days of work and the
only item here that cuts against the project's own premise: "no server, no
account, no network: sequences stay where you opened them" is in the first
paragraph of the README and is why some people can use this at all. If it
ships it ships as a separate opt-in binary, bound to loopback, off by default,
and documented as what it is. A hosted service is a different proposition
again, and this roadmap does not plan one: it would move other people's
unpublished sequences onto somebody else's machine, which is the problem
OpenDNA exists to avoid.

### Still not planned

- A plugin marketplace, real-time co-editing, a VR mode, plasmid tools and a
  model hub. These were in `v0.5.x` and nothing on the current list needs them.
- Backbone design by diffusion. RFdiffusion-class models are large, depend on
  the structure machinery of tranche 3, and would be an integration at best.
  Revisit after tranche 5, not before.

## Versioning

[Semantic versioning](https://semver.org): `MAJOR.MINOR.PATCH[-pre]`.

Pre-1.0, the command-line interface, the output formats and the head metadata
schema may change between minor versions. When they do, the changelog says so.
Head versions are separate from the project's: a head carries its own version
and a build id derived from its weights, configuration and data, so a result
can be traced to the exact model that produced it regardless of which release
ran it.

## Contributing to the roadmap

Open an issue or a pull request with the use case, a rough idea of the effort,
and what it depends on. For anything in the Measurement section, the most
useful contribution is a number: a benchmark run, a reference set that can be
redistributed, or a counter-measurement on hardware that is not this one.
