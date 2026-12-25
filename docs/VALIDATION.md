# Validation

This page is for whoever has to sign off on using OpenDNA for real work: a QA
reviewer, a core facility lead, somebody writing a methods section. It states
what has been checked, by whom, how, and what has not been.

It is not a claim that OpenDNA is validated for your purpose. Validation is
against an intended use, and only you know yours. What this gives you is the
evidence to do that assessment, and an honest account of where the evidence
runs out.

Everything below was measured on the hardware named with it. Where a number
comes from one machine, it says so, because a number from one machine is
weaker evidence than it looks.

## What the software is

Four small networks on top of frozen ESM-2 embeddings. The language model is
never fine-tuned, so each head is a few hundred kilobytes of weights over a
568 MB embedding model that is itself a published third-party checkpoint
(`facebook/esm2_t30_150M_UR50D`).

| Head | Predicts | Honest out-of-domain performance |
|---|---|---|
| `disorder` | per-residue intrinsic disorder | AUROC 0.941 on CAID3 Disorder-PDB |
| `burial` | per-residue relative solvent accessibility | Pearson 0.439 on CASP12 |
| `solubility` | whole-protein solubility, *E. coli* cell-free | see model card |
| `stability` | ΔΔG for a named point substitution | ~0.44 Spearman out of domain |

Burial now has external figures on three sets, and the spread between them
matters more than any one of them. Against NetSurfP's own accessibility
values: **0.749 Pearson on CB513, 0.583 on TS115, 0.439 on CASP12**, where
NetSurfP-2.0 reports 0.791, 0.771 and 0.728. The gap widens from 0.04 to 0.19
to 0.29 while theirs barely moves.

The table above quotes the CASP12 figure rather than the CB513 one, because
CASP12 is the set with the least chance of sharing ancestry with the training
domains and is therefore the most defensible estimate of what this head does
on a protein nobody has seen before. Note what that implies about the
**held-out** figures elsewhere on this page: held-out Spearman is 0.770, and
on CASP12 it is 0.380. A split drawn from the training pool and clustered
against it bounds identity without removing shared ancestry, and on this
evidence it overstates generalisation by roughly a factor of two.

**The spread is not a dirty test set, and that was measured rather than
assumed or bounded.** All three sets were searched against the 7,363 sequences
this head actually trained on, at the clustering thresholds the build used —
a direct count, not an upper bound inferred from the whole of CATH. 25.4% of
CB513's targets have a training relative (130 of 511), 6.1% of TS115's (7 of
115), and none at all of CASP12's (0 of 21). Scoring CB513 over only the 381
targets with *no* relative gives 0.7407 against 0.7492 for the whole set, so
relatedness is worth about 0.009 Pearson — enough to flatter the easy set
slightly, nowhere near enough to account for a 0.29 gap. CASP12 has no
training relative at all, so the lowest figure here is also the cleanest.

Nor is it shared ancestry above the sequence level, which is now measured too.
Each evaluation chain was given a CATH 4.4 classification where CATH holds an
identical copy of part of it, and the sets split by whether that topology
appears among the training domains. On CB513 — the only set with enough
classified chains for the comparison to mean anything — sharing a training
topology scores 0.7479 against 0.7536 for chains in a topology training never
saw. Fold overlap buys this head nothing. What the check cannot cover is how
little of TS115 and CASP12 CATH 4.4 classifies at all (35 of 115 and 1 of 21),
which is in [BENCHMARKS.md](BENCHMARKS.md) with the rest of the method.

Set against a trivial hydrophobicity lookup, which scores 0.410, 0.388 and
0.293 on the three sets, part of the spread is intrinsic — those targets are
less predictable from sequence for anything. But from CB513 to CASP12 the
trivial baseline retains 71.5% of its correlation, NetSurfP-2.0 retains 92.0%,
and this head retains **58.7%**. As lift over that baseline this head falls
from 1.83x to 1.50x while NetSurfP rises to 2.48x.

**This head adds least where it is needed most.** Two candidate explanations
have now been tested and both are ruled out. Alignment profiles are not the
missing input. And training breadth is not the limit either: the pool was
raised from 751 to 7,363 domains — 9.8x the domains, 9.9x the labelled
residues, and **3.0x the independent groups**, from 181 to 547 — and the
external figures moved 0.010, 0.009 and 0.023, about a fifteenth of the CASP12
gap. The fraction of held-out accuracy that survives the move to CASP12 did not
change (57.8% before, 58.2% after). What is left is a small head on a frozen
embedder, and the working is in [BENCHMARKS.md](BENCHMARKS.md).

The stability figure is the one to read carefully. 0.44 Spearman makes it a
ranking signal for prioritising constructs, not a measurement of ΔΔG. Each
head's model card states its own limitations and the CLI copies them into
every output file, so a number cannot travel without them.

There is no fallback anywhere. A missing head is an error naming the files it
looked for. A sequence too long for the solubility head is refused rather than
scored by a different method. Nothing in OpenDNA estimates a property without
a trained model for it.

## Can I identify what I ran?

Yes, and it is checkable rather than asserted.

Each head records a semantic version, a build id digesting everything that
determined the weights (the dataset manifest, the hyperparameters, the
embedding model, the training code version), and the SHA-256 of its weights
file. `opendna models` rehashes the weights and reports `verified`,
`NOT VERIFIABLE` (metadata predating hashes) or `CORRUPT`.

```bash
opendna models --lock models.lock    # pin
opendna models --check models.lock   # fail unless the install is still that
```

`--check` catches a retrain that kept the same version number, because the
build id changes even when the version does not. Commit the lockfile beside
the analysis it produced.

**Checked:** appending one byte to a weights file is reported `CORRUPT`, makes
`opendna models` exit 3, and makes `opendna predict` refuse before loading
anything. A head whose build id differs from a lockfile fails `--check` with
both values named.

## Can I prove it works on this machine?

```bash
opendna selftest
```

Seventeen checks over a bundled ubiquitin sequence, through the same code path
`predict` uses rather than a parallel harness. Eight are invariants that hold
for any build of these heads — one value per residue, probabilities within
`[0,1]`, accessibility within `[0,1.25]`, the hydrophobic core less accessible
than the chain-forming lysines, L8P more destabilising than L8M, and a second
identical run giving identical values. Nine are numbers recorded from named
builds, with tolerances.

A pinned number is checked only against the build it was recorded from.
Against another build it reports `not checked` and names both, because nobody
has measured what that head does on this fixture. A retrain is therefore
expected to leave those unchecked until new values are recorded; the invariants
still run.

**Checked, and this is the part worth reading:** burial's weights were copied
over the disorder head and the metadata rewritten so the file hashes correctly.
`opendna models` passed that installation completely clean — every head
`verified`. The self-test failed three pinned checks and exited 5. A checksum
cannot detect a model that is intact and wrong; this can.

The fixture's positions were chosen for that case. Disorder and burial share
an architecture and differ only in the squash on the output, so at some
positions their numbers agree to 0.004 and a pin there would survive the
swap. The positions used are ones where the two disagree by more than a
quarter.

**Tolerances are a judgement, not a measurement.** They were set wide enough
to absorb a different BLAS or device and narrow enough that a wrong model
fails. A failure that lands just outside one is worth reporting, not widening.

## How reproducible are the numbers?

Exactly this much:

| | |
|---|---|
| Same input, same device, same `--batch-tokens` | **byte-identical** |
| Same input, same device, different `--batch-tokens` | ~0.2% of values differ |
| Same input, CPU vs GPU | ~0.3% of values differ |

Measured on 200 sequences and 35,033 residues. Across devices, 102 of 35,033
disorder probabilities differed, by at most 0.0001 and 0.0000003 on average.
That is the f32 rounding floor, not a disagreement about biology, and it moves
no disorder call at any sensible threshold.

It does mean a result file from a GPU and one from a CPU are **not the same
bytes**. Do not diff them and do not compare their checksums.

The cause in both cases is the order of floating-point summation: padding
changes it, and so does different silicon. Device and batch size are recorded
in every run manifest, which makes the table above checkable — two manifests
agreeing on input digest, head build, device and batch size should have
produced the same output digest, and if they did not, something is wrong worth
finding.

Driving one model from several threads at once on CUDA perturbs the low bits,
because cuBLAS picks differently shaped reductions under concurrent load. The
CLI is serial, which is why.

**Checked:** byte-identical repeat runs on both CPU and an RTX 2000 Ada. All
seventeen self-test checks pass on both, with values pinned on CPU.

## Do the probabilities mean anything?

For the disorder head, now yes, and the correction was substantial.

The head is trained with weighted cross-entropy so that it does not predict
"ordered" everywhere. That helps the ranking and inflates the probabilities,
and the inflation was never measured. It is large:

| the head said | actually disordered |
|---|---|
| 0.95 | 65% |
| 0.85 | 50% |
| 0.75 | 32% |
| 0.55 | **13%** |

Expected calibration error on the held-out split was 0.217. A Platt map
(`p = sigmoid(0.7237·logit − 1.5665)`) fitted on the validation split brings it
to 0.032, and the Brier score from 0.168 to 0.099. The map is monotonic, so
AUROC is identical before and after — 0.8833 on the internal test split either
way, which is the check that nothing was traded away.

**It also moved the decision threshold**, which matters more than the
probabilities for anyone thresholding them. 0.5 was a convention and was never
right for this head: on the raw scale its own optimum is 0.73. On the
calibrated scale the threshold chosen on validation is 0.34, and it scores MCC
0.5213 on test against 0.4934 for the old raw-0.5 default — close to the 0.5284
upper bound that could only be found by looking at the test labels. Both the
map and the threshold are recorded in the head's metadata, and the CLI and the
desktop application both read them from there rather than compiling in a
number.

Because the head now reports different numbers from the same weights, it is a
different model: its version went to 1.1.0 and its build id changed, so a
lockfile taken before the calibration correctly fails against it.

**The threshold is a property of a distribution, not of the head, and this one
does not suit every set.** On the CAID3 reference set, MCC falls from 0.7292 to
0.7096, F1 from 0.8182 to 0.7788 and balanced accuracy from 0.8777 to 0.8250 at
the new threshold — because 0.34 calibrated is about 0.78 raw, and that set
wants a lower cut than ours does. The reason is measurable rather than
hand-waved: 31.6% of CAID's assessed residues are disordered against 17.9% of
our internal test split's, so it is nearly twice as positive a set, with a
PDB-derived definition of disorder rather than DisProt's. AUROC and AUPRC are identical
(0.9410 and 0.8996), which is why those are the figures to compare against
published work. If you threshold these probabilities for a decision of your
own, the right cut depends on your class balance and on what a false positive
costs you. Calibration is what makes that reasoning possible; it does not make
the choice for you.

**What this is calibrated against is the annotation, not nature.** DisProt
records disorder demonstrated experimentally and unannotated residues are
treated as ordered in training. If that under-reports disorder — and it does,
by an unknown amount — these probabilities inherit it. A calibrated 0.3 means
"three in ten of residues like this are annotated disordered in DisProt",
which is a weaker statement than it looks.

Intervals on every figure above are bootstrapped over **proteins**, not
residues. Neighbouring residues almost always share a label, so resampling
residues would report an interval several times too narrow.

## How wrong is a regressor's number likely to be?

Each of the three regressors now reports an interval beside its point, fitted
by split conformal prediction on the validation split and measured on the
held-out one:

| Head | 90% interval | Coverage achieved | Held-out MAE |
|---|---|---|---|
| stability | ±1.33 kcal/mol | 93.7% | 0.53 kcal/mol |
| solubility | ±38.9 percentage points | 91.1% | 18.8 pp |
| burial | ±0.237 RSA | 87.5% | 0.115 RSA |

**Every coverage figure in that column was measured on a held-out split drawn
from the same pool as the training data.** For burial, which is the one head
since checked against data from elsewhere, the 90% band covers 65.4% on CASP12
rather than 87.5%. Read the column as an in-domain figure and see the
out-of-domain measurements below before quoting any of it.

Read the stability row before acting on a ddG. A predicted −0.78 kcal/mol
comes with an interval of −2.11 to +0.55, which **spans zero**: at 90%
confidence that head cannot tell you whether the mutation is destabilising at
all. A prediction of −1.59 gives −2.92 to −0.26, which does not. That
distinction is the useful content, and a point estimate alone hides it.

Read the solubility row the same way. ±39 percentage points on a 0–100 scale
is most of the range, which is the honest measure of how much a single
solubility number is worth. Intervals there can extend past 100%, because the
head is an unbounded regressor that was never constrained to the physical
range — an interval reaching 139% is the head saying it does not know.

**Coverage is measured, not assumed, and burial falls short.** A conformal
guarantee assumes the calibration and held-out sets are exchangeable. This
project's splits are deliberately not: the dataset builder clusters by
sequence identity so near-identical proteins cannot straddle a split, which
makes the held-out set systematically more distant than a random sample would
be. That is the right way to build the splits and it costs the guarantee its
exactness. Burial achieves 87.5% where 90% was asked for, 76.0% where 80% was,
and 43.3% where 50% was — short at every level.

**Coverage was measured in domain, and out of domain it collapses.** Every
figure above comes from a held-out split drawn from the same pool as the
training data. Running the burial intervals against the three NetSurfP sets —
the first time they have been checked against data from elsewhere — gives this:

| Nominal | Half-width | Held out | CB513 | TS115 | CASP12 |
|---|---|---|---|---|---|
| 0.50 | ±0.0642 | 0.444 | 0.383 | 0.333 | 0.288 |
| 0.80 | ±0.1590 | 0.765 | 0.647 | 0.582 | 0.525 |
| 0.90 | ±0.2266 | 0.877 | 0.769 | 0.701 | **0.644** |

Mean absolute error rises with it: 0.1062 held out, then 0.1449, 0.1727 and
0.1940, the last being 83% worse than the figure this page quotes. Retraining
the head on ten times the data did not improve any of this — the 90% band
covered 0.654 of CASP12 before and 0.644 after — and because held-out error
fell while out-of-domain error did not, the inflation grew from 72% to 83%.
Accuracy and calibration came apart, and only accuracy improved.

**So a band labelled 90% delivers 65% on a protein from outside.** To reach 90%
on CASP12 the half-width would have to be **±0.447** rather than ±0.237 — on a
0 to 1 scale that is most of the range, which is the head saying, accurately,
that it knows very little about a novel protein's accessibility.

This is the practical form of the gap described under the external benchmarks
above, and it is worse than that gap looks, because a correlation is read by
somebody assessing a method while an interval is read by somebody about to act
on a single number. Treat every interval on this page as holding for proteins
resembling the training pool and as optimistic by roughly a quarter of its
nominal coverage otherwise. Reproduce with
`scripts/bench_burial.py coverage`; the method is in
[BENCHMARKS.md](BENCHMARKS.md).

**Coverage is also marginal, not conditional.** The half-width is constant, so
the interval is wider than needed where the head is reliable and narrower than
needed where it is not. For burial at the 90% level, coverage runs from 96.8%
for residues predicted to be buried down to 79.1% in the middle of the range.
Somebody holding a mid-range prediction has a 79% interval labelled 90%. Each
model card lists the conditional coverage by band.

One more caveat specific to stability, and it is worse than an earlier version
of this page said. Its 37,983 calibration residuals come from the validation
split, which the dataset manifest records as **18** sequence-identity clusters
of wild-type proteins; coverage was then measured on a test split of 24. This
page previously said 36, a figure nothing supports — the manifest is the
source, and it is in `datasets/cards/stability/manifest.json`. Residuals from
one wild-type protein are correlated, so each quantile rests on something
nearer 18 independent observations than 37,983, and coverage on a protein
unlike those 18 may be worse than the table says.

## What is a held-out figure actually worth?

Every headline number on this page comes from a held-out split. Three of the
four heads have since been scored against data from outside, which makes it
possible to ask what the held-out figure predicted.

| Head | Independent training proteins | Held out | External | Retained |
|---|---|---|---|---|
| disorder | 2,031 | AUROC 0.883 | **0.941** (CAID3, 99,239 items) | 106.5% |
| stability | **123** | Spearman 0.674 | 0.442 (ProteinGym, 4 assays) | 66% |
| burial | **547** | Spearman 0.770 | 0.380 (CASP12) | **49%** |
| solubility | 2,144 | — | **AUROC 0.585** (DeepSol, 1,980; chance 0.500) | see below |

**Held-out figures are unreliable in both directions, not uniformly
optimistic.** Disorder scores *higher* on an external set than on its own
held-out split; burial keeps less than half. A reader who assumed the held-out
column was a conservative estimate would be wrong about disorder, and badly
wrong about burial in the other direction.

Two qualifications belong with that table before anyone quotes it. CAID3's
PDB-derived target definition is not the same as the one disorder was held out
against, and an easier target can raise a score without any improvement in
generalisation, so 106.5% is not evidence that disorder generalises *better*
than it validates. And ProteinGym's assays measure variant abundance rather than
ΔΔG, so stability's 66% compares two different quantities and is indicative at
best.

**The first column is the one that is missing everywhere else in this
project, and it was itself wrong for burial.** Split sizes are reported as rows: stability's test split is quoted
as n = 36,369, which reads as a large sample, and those rows come from 24
distinct proteins. Its 314,716 training rows come from 123. For a figure
describing how a head behaves on a protein it has not seen, the protein count
is the sample size and the row count is not, and until now only the row count
appeared. The model cards now give both.

**Burial's figure in that first column was wrong until now, and the error was
the exact one this section exists to warn about.** The manifest reported one
"group" per burial domain, because the builder passed `domain_id` as the group
id and inherited its split guarantee from `structures` rather than re-deriving
it. So the published 751 was a domain count wearing a group label. The real
unit is the connected component over CATH topology and 30% identity cluster
that `structures` splits on, and burial's training domains cover **547 of the
1,006** such components — 181 before the retrain. The builder now carries
`split_group` through and reports that count, so the manifest, the dataset
card and the column above all say 547 and the model card derives it rather
than asserting it. It is a smaller number than the one this project had been
quoting, and it is the honest one.

The cross-head pattern then invites an obvious reading — that independent
protein count drives generalisation, since the head trained on 2,031 of them
generalises and the one trained on 181 did not — and burial was retrained
specifically to test it. Tripling the component coverage, from 181 to 547 along
with 9.9x the labelled residues, moved its external Pearson by 0.010 on CB513,
0.009 on TS115 and 0.023 on CASP12, and left the retained fraction in the table
above where it was. **So the correlation in that column is not a lever, at
least not over the range the data allows.** Be precise about that range: this
tested a 3x rise in components, not a tenfold one, and only 1.84x more remain
in the pool before CATH is exhausted. A further 1.84x is unlikely to deliver
what 3x did not, and it is the most the dataset can offer.

Training breadth therefore joins input features and test-set contamination as a
ruled-out explanation for burial, within the limits of what CATH can supply,
and what remains is the frozen embedder and the size of the head on top of it.
[BENCHMARKS.md](BENCHMARKS.md) has the working.

**Solubility now has one external figure, and it is close to chance.** AUROC
0.585 against the DeepSol test set, where a coin flip scores 0.500. No
retention ratio is given because the comparison is not like for like: this head
predicts a continuous eSOL percentage from a cell-free system and those labels
are binary recombinant expression outcomes, so a head could score 0.58 there
and still be sound on its own task. What the figure does rule out is the weaker
claim, that the head ranks proteins by a related property. Nothing external in
the same units validates its held-out numbers, which should still be read as
unvalidated.

The same run showed the head emitting percentages from −21.7 to 116.6. A
solubility percentage outside 0 to 100 has no meaning, and nothing clamps the
output to the range its units define — a defect independent of any benchmark.

## Should I trust every residue equally?

No, and the disorder head now says which ones. How far the calibrated
probability sits from the decision threshold orders residues by how likely the
call is to be wrong, measured on the held-out split:

| Minimum confidence | Residues kept | Error among them |
|---|---|---|
| 0.00 (everything) | 100% | 15.7% |
| 0.05 | 89% | 12.0% |
| 0.10 | 80% | 9.3% |
| 0.20 | 66% | 6.5% |
| 0.25 | 57% | 5.3% |

The signal captures **55%** of the error reduction an oracle shows is
available — an oracle being a rule that discards exactly the wrong calls. Half
of what is there. Worth having, not a guarantee.

Every disorder output carries a `confidence` column.
`predict --min-confidence <c>` additionally marks the rows below a cut-off in a
`low_confidence` column and prints what that cut-off was measured to buy.
Nothing is ever removed: a table quietly missing rows looks exactly like a
complete one, and the cut-off is the caller's because the right one depends on
what a wrong call costs them.

**A signal that failed, recorded so nobody re-tests it.** The obvious
out-of-domain proxy — whether the 5-mer centred on a residue was seen in
training — carries no information about error. Its area under the risk–coverage
curve was 0.171 against 0.158 for discarding residues at random, so marginally
*worse* than nothing, despite 44.9% of held-out residues sitting on an unseen
5-mer. Error on novel k-mers is not higher than on familiar ones. A plausible
story about why a signal should work is not evidence that it does.

## Can I continue a run that was interrupted?

Yes, and the thing worth checking is not that it continues but that
continuing gives the same answer as not having stopped.

`--checkpoint <file>` records results as they are produced and syncs them to
disk after every chunk of `--chunk` sequences. Running the same command again
continues from the last complete chunk. The results file is written only when
the run finishes.

**Verified byte-identical.** On a twelve-sequence file predicted in chunks of
four, a checkpoint was cut back to one complete chunk plus a half-written
record — what a process killed mid-write leaves behind — and the run was
started again. It reported the incomplete tail, dropped it, continued from
chunk one, and produced the same 854 rows as the uninterrupted run, byte for
byte, with the same output digest recorded in both manifests. The checkpoint
files themselves also ended up identical.

This holds because the chunk boundaries are fixed and recorded rather than
falling wherever the interruption did. Sequences are batched for embedding
within their chunk, and batch composition changes the order of
floating-point sums, so an arbitrary cut would not reproduce. The cost is that
the chunk size is itself a setting that changes the numbers:

| | |
|---|---|
| any `--chunk`, with `--batch-tokens 0` | identical to a run with no checkpoint |
| `--chunk 1` or `4`, at the CPU default of 8192 | 1 of 853 burial values differs, by 0.0001 |

That is the same mechanism and the same order of magnitude as the batch-size
effect already measured above, and it is why the chunk size is recorded in
every run manifest and compared by `opendna merge`.

Resuming is refused, naming the field that differs, when the input bytes, the
chunk size, the head build, the head's weights digest, the embedding model,
the device, the batch size, the mutation file or the confidence cut-off is not
what the checkpoint was written with. A file that is not a checkpoint is
refused without being modified.

## Can I run it without a network?

```bash
opendna stage --to /mnt/usb/opendna-models   # on a connected machine
opendna --models ./opendna-models --offline selftest
```

`stage` writes one directory holding the four heads, their model cards, the
embedding model's own files, `models.lock`, a `sha256sums.txt` in the format
`sha256sum -c` reads, and a `LICENSES.md`. It copies what the staging machine
already resolved rather than re-fetching on the target, so the bundle is what
was tested. It refuses to stage an installation that does not verify.

`--offline` is a hard promise: nothing reaches the network, and a missing
embedding model is an error naming the two files it wanted and the command
that makes them, rather than a stall.

**Checked:** with `HF_HOME` pointed at an empty directory so the cache held
nothing, `--offline` passed all seventeen self-test checks against a staged
bundle and produced disorder values identical to the online run.
`sha256sum -c sha256sums.txt` verified all fourteen files (four heads with
weights, metadata and card each, plus the embedding model's two). With nothing
staged, `--offline` exits 3 with the staging instructions.

## What does a failure tell my pipeline?

| | | |
|---|---|---|
| 0 | it worked | — |
| 1 | an unanticipated failure | report it |
| 2 | the command asked for something that does not exist | fix the command |
| 3 | the installation is wrong | fix the machine; retrying will not help |
| 4 | the data is wrong | fix the input; retrying will not help |
| 5 | the checks ran and did not hold | do not use results from this machine |

Anything not classified is 1, deliberately: a failure nobody anticipated is
not one a caller can be told how to handle.

`predict` streams results to standard output, so a failing run leaves standard
output empty — a pipe collecting results never receives an error as though it
were data.

**Checked:** all twelve cases in
[`tests/exit_codes.rs`](https://github.com/dyber-pqc/OpenDNA/blob/main/crates/opendna-cli/tests/exit_codes.rs),
against the compiled binary, with the corrupt and swapped fixtures built from
a copy of the real models.

## Can I show what produced a result?

Every run that writes an output file writes `out.manifest.json` beside it:
input path and SHA-256 **of the bytes read**, output path and SHA-256, row
count, head task/version/build/weights-hash, embedding model, device, batch
size, UTC start, wall-clock duration, the arguments as given, the head's
licence, and the model card's limitations.

The input is hashed from the bytes in memory rather than by re-reading the
file, so the digest describes what was used even when the input arrived
through a pipe and has no path.

The embedding model is not hashed by default: at 568 MB it costs about as long
as a small run. A staged bundle already records the digest, so a staged install
carries it for free; otherwise the field is null and `sha256_source` says why.
An absent field with a reason is honest. A missing field somebody assumes was
checked is not.

## What are my obligations if I pass this on?

Three heads are under the **OpenDNA Community Model Licence 1.0**, which
reserves redistribution and network serving. The `solubility` head is **CC
BY-SA 2.1 JP**: it is
trained on eSOL, which carries that licence, and because the licence is
share-alike — and because whether trained weights are a derivative work of
their training data is an open legal question this project will not answer in
its own favour — the weights carry the same terms.

A staged bundle is a redistribution. `opendna stage` writes a `LICENSES.md`
grouping heads by licence and stating when passing the bundle on carries
obligations, and each card travels beside its weights with the attribution its
licence requires. Required attribution for eSOL: *"eSOL © Hideki Taguchi
(Tokyo Institute of Technology) licensed under CC Attribution-Share Alike 2.1
Japan"*.

All of it is read out of the model cards rather than written into the program,
so a notice cannot claim terms the file beside the weights does not. A head
whose card declares no licence is reported as `unstated` and treated as
possibly obliging.

## Can several runs go at once on one machine?

Yes. It was once only against a staged bundle; both measurements are kept
because the second is only meaningful beside the first.

| | |
|---|---|
| Two runs through the Hugging Face cache, before the fix | one failed, exit 3 |
| Three runs against a directory produced by `opendna stage` | all three fine |
| Three runs through the Hugging Face cache, after the fix | all three fine, byte-identical output |

The cause was never the reading. `download_file` took a lock and wrote inside
the cache even when every byte it wanted was already there, and on Windows the
second process doing that was refused the weights file by the operating
system. `weights::fetch` now resolves the cache itself and reads the blobs,
which is what the staged path always did, so both paths are now plain
read-only file access and share without trouble.

A staged bundle is still the right thing on a cluster, for the reasons it was
always right: one copy on shared storage, `--offline` so nothing reaches the
network from a compute node, and a recorded digest in every manifest. It is no
longer required in order to run parts in parallel. What is still single-writer
is the first download on a machine that has never fetched the model; the error
a failed concurrent run prints names
this as the likely cause.

## What has not been checked

Stated plainly, because a validation document that lists only successes is
marketing.

- **One machine, now two operating systems.** Every number here was produced
  on a single Windows workstation with an RTX 2000 Ada. The released
  `x86_64-unknown-linux-gnu` artefact of `v0.6.0-rc1` -- checksum verified
  against the published `SHA256SUMS` -- has since been unpacked and run under
  Linux (WSL2, Ubuntu 24.04) against the same weights, and `opendna selftest`
  there reports **18 passed, 0 failed, 0 not checked**: every invariant and
  all nine pinned values, inside their tolerances, from a binary built by CI
  on Linux rather than the one built here.

  What that settles is the operating system, the libc, the Linux build of the
  binary and the released artefact itself. What it does not settle is
  hardware: WSL2 runs on this same CPU, so a different processor could still
  disagree, and macOS has not been run at all. It also shows agreement
  *within tolerance*, not bit-identity.
- **No GPU other than one.** The finding that batching costs time on a GPU is
  from that one card. Another may behave differently, which is why
  `--batch-tokens` is a flag.
- **Timing figures are approximate.** The CPU gain from batching measured a
  tenth in one session and a sixth in another. Two earlier attempts, taken
  while a compile competed for the cores, produced an overstated figure and
  then none at all. If you benchmark, interleave the settings and report the
  spread.
- **Tolerances in the self-test are a judgement**, set on one machine, not a
  measured bound on acceptable variation. The Linux run above passed inside
  them, which is evidence they are not too tight and no evidence at all that
  they are tight enough.
- **No clinical or diagnostic validation of any kind.** These are research
  tools. The stability head in particular is a ranking signal at ~0.44
  Spearman out of domain.
- **Metrics on each head's own test split are not comparable to published
  leaderboard figures** without running that leaderboard's protocol. The
  disorder head's CAID3 number was produced by running the CAID protocol; the
  others' were not.
- **No signed installers.** Binaries are unsigned, so operating systems will
  warn. The signing pipeline exists and is exercised as far as it can be
  without credentials — the checksum-signing script is round-tripped in CI on
  every commit — but no certificate has ever signed anything here, and the
  Windows and macOS paths have therefore never run. See
  [SIGNING.md](SIGNING.md), which is explicit about which parts are tested.
- **The regressors' intervals rest on an assumption the splits break.** See
  the section above. Conformal coverage assumes calibration and held-out sets
  are exchangeable; clustering by sequence identity makes them deliberately
  not. The achieved coverage is measured rather than assumed, and for burial
  it falls short at every level.
- **Resuming was checked on small runs, on the CPU only.** The byte-identical
  result above comes from files of two to twelve sequences predicted in two to
  twelve chunks, with a real process kill in one case and a hand-truncated
  checkpoint in the others. All four heads were covered. What was not
  exercised is the thing the feature is for: a run of tens of thousands of
  sequences interrupted hours in. Nor was any of it repeated on the GPU, where
  the batch default differs.
- **Nothing detects out-of-domain input.** The disorder head reports a
  confidence that predicts error (see above), but that is not the same thing: a
  sequence from a family it never saw can still produce a confident wrong
  answer. The one out-of-domain proxy measured here, whether a residue's 5-mer
  was seen in training, carried no information about error at all.

## Reproducing the checks

```bash
opendna models --check models.lock   # the install is what it was
opendna selftest                     # it computes what it recorded
opendna --device cpu selftest        # and on the CPU too, where a GPU exists
cargo test --workspace               # unit and contract tests
cargo test --release -p opendna-cli -- --ignored   # the two needing inference
```

The exit-code test needs trained heads installed and skips with a message when
they are absent, because a test that fails on every machine without them gets
disabled and then checks nothing at all.
