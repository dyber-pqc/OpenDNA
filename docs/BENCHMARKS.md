# Closing the two external-benchmark gaps

Two of the four heads can be placed against other published methods, and two
cannot. Disorder is scored on CAID3 Disorder-PDB. Stability is scored out of
domain on ProteinGym, with every Tsuboyama-derived assay excluded so the
figure measures generalisation rather than memorisation. Burial and
solubility have nothing external, and both model cards say the same thing:
the reference sets for those tasks come from sources whose terms forbid
redistribution, or from services that have been retired.

That framing is accurate but it concedes too much. The obstacle is access to
*files*, and for one of the two heads the ground truth does not need a file
at all. This page is the plan for closing both. The terms of every candidate
named here have been read from the publisher or the repository rather than
from a summary, and what they say is recorded below.

## Burial: recompute the ground truth, do not redistribute it

Relative solvent accessibility is not an experimental measurement. It is
computed from coordinates, and the coordinates are open: the PDB places no
restriction on reuse. The encumbered thing is somebody else's *packaged*
version of a test set, not the set itself.

So the route is:

1. Take the protein identifiers of a published test set. A list of accession
   codes is a list of facts, not a redistributable work.
2. Fetch the coordinates from the PDB.
3. Compute RSA with the DSSP implementation this project already has.
4. Score the head on that, and compare against the figures the other methods
   published for the same set.

Nothing in that chain redistributes anyone's data. It also produces something
better than a number: a fetch-and-rebuild script, so the evaluation can be
re-run by anybody rather than taken on trust.

**Candidate sets**, all reported on by NetSurfP-2.0 and NetSurfP-3.0 and
therefore comparable: CB513 (513 regions over 434 proteins), TS115 (115
proteins), CASP12 (21 proteins).

**Published figures to compare against.** One third-party source gives
NetSurfP-3.0 RSA Pearson as 0.793 on CB513, 0.776 on TS115 and 0.707 on
CASP12, with NetSurfP-2.0 at 0.791, 0.771 and 0.728. The CB513 and TS115
values agree with the paper's own table; **the CASP12 values do not agree
between sources**, so the comparison must be read out of the paper's table
and not out of a secondary page. Our in-domain Spearman is 0.737 on held-out
data, which is a different coefficient on a different set and is not
comparable to any of those numbers until this work is done.

### What can invalidate this, and must be settled first

- **RSA normalisation.** A raw accessible surface area becomes a relative one
  by dividing by a per-residue maximum, and there is more than one published
  table of maxima (Tien et al. 2013, Rost and Sander, Miller). Comparing a
  number computed under one convention against a number computed under
  another is meaningless. The head's own convention has to be matched to the
  comparison's, and stated.
- **Chain and region definitions.** CB513 is regions, not whole chains.
  Scoring whole chains against figures computed on regions is not the same
  benchmark.
- **DSSP version.** Different releases disagree on edge cases. The version
  used has to be pinned and recorded.
- **Overlap with training data.** Any test protein that is a near neighbour
  of a training protein makes the figure meaningless. The dataset builder
  already clusters by sequence identity; the same clustering must be run
  across the benchmark and the training set, and the overlap reported even
  when it is inconvenient.

If the conventions cannot be matched exactly, the honest outcome is a figure
published as *not* comparable, with the reason given. That is still worth
more than the current silence, but it is not the goal.

## Solubility: a different quantity, not just a different set

Solubility has no recomputable ground truth. It is experimental, so a usable
benchmark means a dataset that is still distributed and still permitted.

**Candidate:** the SoluProt independent test set, 3,100 NESG-derived
sequences in a balanced split, built to be an independent benchmark and
published alongside the method in *Bioinformatics*. The DeepSol split (62,478 / 6,942 / 1,999, with
sequences at 30% identity or more to the test set removed from training) is
the other widely reported option, and is what the PEER benchmark reuses for
its solubility task.

**The problem that matters more than availability.** This head does not
predict the same quantity those benchmarks score. It predicts eSOL-style
solubility: a continuous percentage, measured in an *E. coli* cell-free
system. DeepSol and SoluProt score binary soluble-or-not *recombinant
expression*. Those are different experiments on different systems, and a good
score on one does not imply a good score on the other.

A comparison is still possible and still worth making, as the AUROC of the
continuous score against their binary labels, but it has to be declared for
what it is: evidence that the head ranks proteins by a related property, not
evidence that it is competitive at their task. Presenting it as the latter
would be exactly the kind of claim this project refuses elsewhere.

**A second trap.** The datasets disagree with each other. 360 sequences
(11.6% of the total) annotated insoluble in the DeepSol training data are
annotated soluble in the SoluProt test set. Cross-benchmark numbers are
therefore not interchangeable, and a figure has to name which set and which
labels produced it.

**The share-alike question rides along.** The training data is eSOL, licensed
CC BY-SA 2.1 JP, and this project already releases the solubility weights
under the same share-alike terms rather than assume the question away. A
benchmark does not change that, but any commercial route does, so retraining
this head on data without the obligation belongs in the same conversation --
and as the verified terms below show, it is the same conversation as the
benchmark's own licence problem.

## The terms, as actually read

These were read from the publishers and repositories rather than from
summaries, on 23 December 2026. The pattern is consistent and it is not the
one the model cards assume: the obstacle is almost never a restrictive
licence. It is the **absence** of any licence on the data, which is not the
same thing and does not permit redistribution either.

| Source | Code terms | Data terms | Redistribution | Reachable 23 Dec 2026 |
|---|---|---|---|---|
| PDB coordinates (wwPDB, RCSB) | n/a | **CC0 1.0 Universal** | Permitted, commercial included | yes |
| NetSurfP-2.0 sets (CB513, TS115, CASP12) | not stated | **not stated** | No grant | yes, all three fetched |
| DeepSol | MIT | **not stated** (Zenodo: "Other (Open)") | No grant for the data | **yes, via Zenodo only** |
| PEER | Apache 2.0 | **not stated** | No grant | **no — bucket deleted** |
| SoluProt datasets | service terms: academic, non-commercial | **not stated** | No grant | **no — 404** |

**Availability turned out to be the binding constraint after all, just not through
licensing.** Two of the three solubility routes are simply gone. PEER's codebase
points at `miladeepgraphlearningproteindata.s3.us-east-2.amazonaws.com`, which now
answers `NoSuchBucket`; the SoluProt data archives answer 404. Only the DeepSol
deposit on Zenodo is still live, as a single 97 MB archive, and it is reachable
by DOI rather than by the project's own URLs.

That is an argument for the recompute-and-rebuild pattern beyond the licence
question. A fetch script pinned to a DOI survives a lab changing its web host;
a URL in a README does not. It is also why the record below names the archive's
sha256 — anyone re-running this will likely be fetching from a different place
than this run did.

### Solubility: the result

**AUROC 0.5854 over 1,980 sequences, where a coin flip scores 0.500.** AUPRC
0.5760 against a 0.5015 base rate. With a cut, which DeepSol's own metrics
require: accuracy 0.5626 and MCC +0.1256 at 50%, rising only to 0.5697 and
+0.1417 at the best achievable cut — and that cut was fitted on these labels,
so it is an upper bound rather than a result. DeepSol's abstract reports
accuracy 0.77 and MCC 0.55 on this set.

**On the only external data that exists, this head barely orders proteins at
all.** The quantity mismatch below is real and it is not a get-out: eSOL
cell-free percentages against binary recombinant expression is not a like-for-
like test, and a head could score 0.58 here while being sound on its own task.
But 0.58 is weak even read as the weaker claim, that the head ranks proteins by
a *related* property, which was the only claim this comparison was ever able to
support.

**A second problem the run exposed, independent of the benchmark.** The
predicted percentages span **−21.7 to 116.6**. A solubility percentage below
zero or above one hundred is not a value with a meaning, and the head emits
both. Nothing clamps the regression output to the range its units define.

What else is settled:

- **Source.** DeepSol's Zenodo deposit, DOI 10.5281/zenodo.1162886, one file
  `sameerkhurana10/DSOL_rv0.2-v0.3.zip`, 97,476,980 bytes, sha256
  `dbfba6b75083157aa321687a410c59ec3f807e81b4380901ec5b0f2cb1899849`.
- **Split confirmed by arithmetic rather than by trust.** The label files are
  one byte pair per line, so `test_tgt` at 3,998 bytes is 1,999 labels,
  `train_tgt` at 124,956 is 62,478 and `val_tgt` at 13,884 is 6,942 — the split
  this page already named. The test labels are 999 insoluble and 1,000 soluble.
- **A discrepancy worth recording, not resolving.** The DeepSol paper describes
  its test set as "1000 soluble and 1001 insoluble protein sequences", which is
  2,001. The distributed archive holds 1,999 and PEER's description agrees with
  the archive. The two agree with each other and differ from the paper by two
  insoluble sequences. Nothing here depends on which is right, but a reader
  comparing counts should know they do not match.
- **19 of the 1,999 cannot be scored at all**, being longer than the embedding
  model's 1024-residue limit, which this head cannot window around. They are 12
  insoluble and 7 soluble, leaving 1,980 at 993 soluble to 987 insoluble. The
  exclusion is declared in the output rather than hidden, because DeepSol scored
  the whole set and this head cannot.
- **Reproduce** with `scripts/bench_solubility.py score`, which carries its own
  self-test and refuses on a constant score rather than reporting 0.5.

**The comparison will not be like for like, and the script says so with every
number it prints.** This head predicts a continuous eSOL percentage from an
*E. coli* cell-free system; these labels are binary recombinant expression
outcomes. A good score is evidence the head orders proteins by a related
property, not that it competes at DeepSol's task.

One published figure is quotable and one is not. DeepSol's abstract was read
directly and reports accuracy 0.77 and MCC 0.55 on this set, unattributed to a
variant. The per-variant table was reachable only through a generated summary
rather than the paper's own text, so those numbers are **not** quoted here or in
the script. Whether the paper reports an AUROC for this set at all is still
unconfirmed.

Two things follow. Where a dataset carries no licence, scoring on it locally
and publishing only the number and the script is the established norm and is
what this project will do. But no grant means no redistribution, and for a
commercial route it means the position is unresolved rather than permitted.

### Burial: clear, and clear commercially

The route is fully licensed end to end, which is the best outcome available
and better than the model card currently implies.

- **The coordinates are CC0 1.0.** Both the wwPDB and RCSB policy pages state
  it, attribution is encouraged rather than required, no commercial
  restriction is mentioned, and bulk access is documented over HTTPS from
  `files.rcsb.org` and over rsync, with no stated rate limit.
- **The identifiers are already in hand.** The NetSurfP-2.0 test files are
  downloadable from DTU with no registration and no licence request, and the
  page states they contain "an array of pdb/chain ids". So the set can be
  named from them and the ground truth recomputed, without redistributing
  anything of theirs.

The two-number design this makes possible is worth more than either number
alone: score against their stored RSA for exact comparability with published
figures, and against RSA recomputed here from CC0 coordinates for a figure
anyone can rebuild. **Report both, and report the gap between them**, because
that gap measures how much of a comparison is convention rather than skill.

### Solubility: the licence position is worse than the missing benchmark

Everything is downloadable and nothing is licensed.

- The SoluProt data is live at the lab's own download page, as
  `soluprot_data.zip` (training and test sets) and `nesg.zip` (the original
  NESG data). No licence or terms accompany either.
- The service terms are academic and non-commercial, and restrict
  transferring "the output of the Service" to third parties, with commercial
  licensing pointed at a separate company. Those terms are written about the
  web service, not the downloads, so they do not govern the datasets -- but
  they say plainly what posture the licensor takes.
- DeepSol's code is MIT and its data is unlabelled; PEER's code is Apache 2.0
  and its solubility data is fetched at runtime from an S3 bucket with no
  terms attached. PEER's split is DeepSol's: 62,478 train and 6,942
  validation sum exactly to DeepSol's 69,420 post-filtering sequences, with
  1,999 test.

**Provenance, now confirmed and worth knowing.** The SoluProt test set comes
from the NESG pipeline (Price et al. 2011, 9,644 proteins), 3,100 sequences,
balanced. Its expression and solubility levels **were not in TargetTrack and
were supplied to the SoluProt authors by personal communication** from the
original study's author. The training set comes from TargetTrack, a PSI
service that has since been retired. So the public chain of title for these
labels is thinner than a citation makes it look.

The consequence for this project: a research figure on solubility is
obtainable now and should be published with its status stated. A commercially
clean solubility head is a different task, and it is the same task as removing
the eSOL share-alike -- retraining on data whose terms are known. Those two
should be done together or not at all.

## The harness

`scripts/bench_burial.py` is the accessibility half, and it follows
`validate_caid.py`: deliberately Python, deliberately sharing no code with the
Rust that produces the predictions, because a checker written in the same
language against the same types mostly checks that the code equals itself.

    python scripts/bench_burial.py inspect  CB513_HHblits.npz
    python scripts/bench_burial.py prepare  CB513_HHblits.npz outdir/
    python scripts/bench_burial.py score    outdir/reference.csv predictions.csv --set CB513

`prepare` turns a NetSurfP-2.0 archive into a FASTA to predict on and a
reference table; `score` compares a `predict --task burial --format csv` run
against it. It downloads nothing and vendors nothing: the archive is fetched
by hand and only numbers come back.

### Why it scores against their accessibility, not ours

This is the design decision the licence reading forced, and it is the opposite
of what this page first proposed. The NetSurfP-3.0 paper states its metric --
"For relative surface accessibility (RSA), we calculated the Pearson
correlation coefficient (PCC)" -- and gives the figures to beat. It does
**not** state which table of maximum accessible area normalises its ground
truth, which program computed the absolute areas, or whether they were
computed on the isolated chain or in a complex. All three move an RSA number.

So a ground truth recomputed here could not be distinguished from a worse
model, and the first plan on this page -- recompute everything, compare to
their published figure -- would have produced a number that looked like a
result and meant nothing. Scoring against the accessibility values in their
own archive bakes their conventions into the reference and makes the
comparison like for like. The recomputed arm stays, as a second reference in
the same shape, and **the gap between the two numbers is the result worth
publishing**, because it measures how much of a comparison is convention
rather than skill, and nobody else reports it.

### Two things it will not do

**Guess.** The feature indices come from DTU's own dataset description and
have not been checked against a real archive, because none has been
downloaded. Every assumption is asserted at runtime and the script refuses
rather than return a number: a one-hot block that is not where it should be,
padding inside a sequence, a mask that is not 0/1, an accessibility column on
an absolute rather than relative scale, a residue that disagrees between
reference and prediction, an evaluated residue with no prediction, and a
constant input that would otherwise report a correlation of zero. All seven
refusals are exercised; the arithmetic is checked against numpy and against
hand-worked cases by `self-test`.

**Report one number.** It prints Pearson beside Spearman, because the
published figures are Pearson and this project's model cards are Spearman, and
quoting one against the other would flatter or damn the head for no reason. It
prints pooled and per-target averages both, because the paper does not say
which of those its figure is.

### What the archive turned out to contain

`CB513_HHblits.npz` was downloaded from DTU (23,006,934 bytes, sha256
`88908e2d…c6d2e2`) into `datasets/cache/`, which is ignored by git: fetched,
not vendored. It is 513 targets by 874 positions by 68 features, and
`check-layout` now asserts all of the following against it rather than
trusting the dataset description:

- **Column 50 is the valid-position mask**, 144,360 residues over 513 targets,
  and padding is always trailing. The first attempt inferred length from the
  one-hot block and refused on the first target, correctly: CB513 contains
  positions inside a sequence with no one-hot bit at all, which are
  non-standard residues rather than padding. They are now read as `X`.
- **Column 52 is the evaluation mask**, 84,336 residues -- which is the CB513
  size usually quoted, so the mask is the right column. **Two of the 513
  targets (`1rsy-A`, `2alp-A`) are masked out entirely.** An earlier version
  treated an all-zero mask as "no mask, so score everything" and silently put
  350 excluded residues back. Whether a mask means anything is a property of
  the archive, not of one target, and it is now decided that way.
- **Their relative accessibility is `clip(ASA / max, 1.0)`**, exactly: below
  the cap the identity holds to 1e-9, and all 1,785 residues above it are
  stored as exactly 1.0. This project's own accessibility is not clipped and
  reaches about 1.2.
- **Column 67 carries the per-residue maximum that normalises it**, one
  distinct value per residue type.

That last point is the useful one. **The normalisation table the paper does
not state is recoverable from the archive**, and it is *not* the Tien et al.
(2013) theoretical table this project uses. It is smaller throughout and
unevenly so -- the ratio runs from 0.747 for aspartate to 0.939 for isoleucine,
averaging 0.831 -- so the two conventions disagree in a residue-dependent way
that no single scale factor undoes.

This settles the question that shaped the harness. A figure computed against a
recomputed ground truth could not have been compared with the published one,
and now there is a measurement of why rather than an argument about it. It
also gives a cleaner second arm than the original plan: `--convention tien`
renormalises *their* absolute areas by *our* maxima, which isolates the
convention exactly -- same areas, same chain, same program, different divisor --
where recomputing from coordinates would have confounded the convention with
the DSSP version and the chain context at the same time. Recomputing from
coordinates remains worth doing as a third arm, for what it isolates in turn.

## The result, on all three sets

Scored against NetSurfP's own accessibility values. Pearson, because that is
what their Table 2 reports.

| Set | Targets | Residues | This head (pooled) | NetSurfP-2.0 | NetSurfP-3.0 | Gap |
|---|---|---|---|---|---|---|
| CB513 | 511 | 84,336 | **0.749** | 0.791 | 0.793 | −0.04 |
| TS115 | 115 | 29,704 | **0.583** | 0.771 | 0.776 | −0.19 |
| CASP12 | 21 | 7,256 | **0.439** | 0.728 | 0.707 | −0.29 |

Per target rather than pooled: 0.720, 0.531 and 0.410. Pooled Spearman: 0.757,
0.549 and 0.356.

**The number is not the result. The spread is.** Had only CB513 been run, this
page would have reported a head 0.05 off the state of the art, which is a
respectable finding and would have been misleading. The gap widens from 0.05 to
0.20 to 0.31 across the three sets, and NetSurfP's own figures barely move
across the same three (0.791, 0.771, 0.728). Whatever makes the later sets
harder costs this head about five times what it costs them.

### What does not explain it

- **Length.** CB513 averages 282 residues and TS115 averages 258 -- TS115 is
  the *shorter* set, and it scores 0.17 worse.
- **Windowing past the embedder's 1024-residue limit.** It touches one target
  in TS115 and one in CASP12, and none at all in CB513.
- **Chain context or complex membership.** CB513 has *more* chains that are
  not chain A (40%) than TS115 (13%) or CASP12 (29%).
- **The normalisation convention.** Renormalising by the Tien maxima moves
  CB513 by 0.0007, TS115 by 0.0002 and CASP12 by 0.012.

### What does not explain it either: relatedness to the training data

Two explanations were offered for the spread before it was measured properly:
training leakage, then a domain-of-applicability limit phrased as "competent on
the kind of protein CATH classifies". **Both are now ruled out**, and the second
by the cleanest test available.

`mmseqs` release `20-ae60e` was installed and each set searched against all
123,251 CATH 4.4 S100 domain sequences, at the same `--min-seq-id 0.3 -c 0.8`
the burial build clustered with. The CATH files were checksum-verified against
`sources.lock`, so these are the bytes the training pipeline used. That gave an
*upper bound* on contamination, because only a sampled subset of CATH reaches
the training split.

The bound has since been replaced by a direct count. The built dataset carries
its training sequences, so the three sets were re-searched against exactly the
7,363 domains the current head trained on, at the same thresholds. No inference
is needed:

| Set | Targets | With a *training* relative | Median identity of best hit |
|---|---|---|---|
| CB513 | 511 | 25.4% (130) | 0.578 |
| TS115 | 115 | 6.1% (7) | 0.986 |
| CASP12 | 21 | **0.0%** (0) | — |

Not one of CASP12's 21 targets has a single relative at 30% identity and 80%
coverage among the training domains -- nor, by the earlier search, anywhere in
CATH at all.

**The ablation.** Scoring CB513 over only the 381 targets with *no* training
relative -- 64,820 residues -- gives **0.7407 Pearson against 0.7492 for the
full set**. Relatedness is worth about 0.009 Pearson: it flatters the easy set
slightly, and cannot account for a gap of 0.29.

This is a change of sign worth recording. The same ablation run against the
earlier 751-domain head *raised* the score (0.7425 against 0.7391), which was
reported here as relatedness explaining none of the advantage. With a tenfold
larger training pool the effect became small and positive, which is the
direction one should expect. The conclusion is unchanged in substance --
contamination does not explain the spread, and CASP12 is clean by construction
-- but the earlier null result was a property of a thin training set, not a
general finding, and is corrected rather than quietly left standing.

### The profile hypothesis, tested and refuted

The archives carry the HHblits profiles themselves, at columns 20:40, which sum
to exactly 1.000 at every valid position. That allows the hypothesis to be
tested directly rather than argued: take one trivial model -- Kyte-Doolittle
hydrophobicity, no training, no parameters -- and give it the single sequence in
one arm and the alignment profile in the other. Any difference is attributable
to the representation alone.

| Set | Single sequence | Profile | Profile's gain | Alignment depth (cols 47:50) |
|---|---|---|---|---|
| CB513 | −0.410 | −0.467 | 0.057 | 0.585, 0.416 |
| TS115 | −0.388 | −0.436 | 0.048 | 0.620, 0.457 |
| CASP12 | −0.293 | −0.329 | 0.037 | 0.689, 0.489 |

The hypothesis predicted the profile's advantage would *grow* on the sets with
fewer homologues. It shrinks, from 0.057 to 0.037. And the premise was wrong
too: CASP12's alignment depth is not lower than CB513's, it is slightly
*higher*. Those targets have plenty of sequence homologues -- HHblits searches
databases orders of magnitude larger than CATH -- what they lack is a CATH
structural relative. **The profile hypothesis is refuted.**

### What the baseline did reveal

The trivial model is the useful part of that experiment, because it has no
capacity to overfit, no training data and no representation to blame.

| | CB513 | TS115 | CASP12 | Retained |
|---|---|---|---|---|
| Trivial hydrophobicity | 0.410 | 0.388 | 0.293 | **71.5%** |
| This head | 0.749 | 0.583 | 0.439 | **58.7%** |
| NetSurfP-2.0 | 0.791 | 0.771 | 0.728 | **92.0%** |

Two things follow, and together they are the conclusion of this investigation.

**Part of the spread is intrinsic to the sets.** A hydrophobicity lookup table
loses 28.5% of its correlation from CB513 to CASP12. Nothing about that is a
modelling failure; accessibility on those targets is simply less predictable
from sequence composition for anything. So the spread was never entirely
pathology, which is worth knowing before reading the rest.

**But this head loses more than intrinsic difficulty accounts for, and
NetSurfP loses less.** Expressed as lift over the trivial baseline, this head
goes from 1.83x on CB513 to 1.50x on CASP12, while NetSurfP goes from 1.93x to
**2.48x**. As the problem gets harder, NetSurfP extracts progressively more
than hydrophobicity alone, and this head extracts progressively less.

**So the honest characterisation is that this head adds least where it is
needed most.** On the easy set it is close to the state of the art; on the hard
set it is closer to a lookup table than to NetSurfP. That is a statement about
the head, not about the benchmark, and it is the first one in this
investigation that survives its own test.

### What it points at, and what it rules out as a fix

It does not point at the input representation, since profiles were just
refuted. The remaining candidates were capacity and training breadth: this is a
small network on *frozen* ESM-2 embeddings, where NetSurfP-2.0 was trained end
to end on 10,337 proteins. A frozen representation can only expose what it
already encodes, and 751 domains was thin coverage of fold space.

**Training breadth has since been tested directly and is also ruled out** --
see "Ten times the data, and what it bought" below. What survives both tests is
the frozen representation and the head's capacity.

That made the candidate remedies, in order: more training data and broader
fold coverage; unfreezing the embedder or taking a larger one; and a target
definition closer to the one being evaluated. Adding profile features, which
would have been the obvious move an hour earlier, is the one option the
evidence argues against. The first remedy on that list has now been tried.

### Ten times the data, and what it bought

The cheapest hypothesis was the first to test. `SAMPLE` in
`datasets/opendna-data/src/datasets/burial.rs` was raised from 1200/150/150
domains to 12000/1500/1500 and the dataset rebuilt, giving **7,363 training
domains and 1,023,468 labelled residues** against 751 and roughly 111,000. The
head was retrained with every other setting held fixed -- same embedder, same
optimiser, learning rate, batch size and seed -- so the data is the only
changed variable.

**How much breadth that actually bought, counted properly.** Domains are not
independent units. `structures` splits on connected components over CATH
topology and 30% identity clusters, and burial inherits those splits rather
than re-deriving them, so the right denominator is components. Both samples
were measured against `structures`' `split_group` column:

| | Old sample | New sample | Growth |
|---|---|---|---|
| Training domains | 751 | 7,363 | 9.80x |
| Sequence clusters at 30% / 80% | -- | 4,118 | -- |
| **Independent split components** | **181** | **547** | **3.02x** |
| CATH topologies | 202 | 580 | 2.87x |
| Components available in the pool | 1,006 | 1,006 | -- |

The old sample was reproduced exactly for this, not estimated: `sample()`
shuffles with a fixed seed and takes a prefix, so `--max-domains 1500` yields
1200/150/150 and rebuilt the old dataset to the row -- 751/95/93. Its domains
and its components are both strict subsets of the new ones.

So this experiment tested a **3x rise in independent fold coverage**, alongside
a 9.9x rise in labelled residues. That is the honest description of it, and it
bounds the conclusion below. It also bounds the remedy: only **1.84x** more
components exist in the pool before CATH is exhausted, so no amount of further
sampling can repeat even this experiment's breadth increase.

Three controls are worth stating before the numbers, because each of them could
have produced a difference that was not about data volume:

- The old 939 annotated domains are a **strict subset** of the new 9,242. The
  embedding step reported "8229 to embed, 939 already cached", which is a
  direct check rather than an assumption. This is more of the same population.
- The buried fraction held at **52.7% against 52.8%**, so the label
  distribution did not shift.
- The before-picture was re-measured **on the same GPU** the retrained head was
  scored on. Moving the baseline from CPU to GPU changed all three external
  Pearson figures by less than 0.0001, so the device is not a confound.

| | 751 domains | 7,363 domains | Change |
|---|---|---|---|
| Labelled residues, training split | ~111,000 | 1,023,468 | 9.2x |
| Held-out Pearson | 0.7206 | **0.7555** | +0.035 |
| Held-out Spearman | 0.7372 | **0.7697** | +0.033 |
| Held-out MAE | 0.1154 | **0.1062** | −8% |
| CB513 | 0.7391 | **0.7492** | +0.010 |
| TS115 | 0.5739 | **0.5831** | +0.009 |
| CASP12 | 0.4163 | **0.4395** | +0.023 |
| CASP12 Spearman | 0.3560 | **0.3796** | +0.024 |
| CASP12, 90% interval coverage | 0.654 | 0.644 | −0.010 |
| CASP12 half-width needed at 90% | ±0.4473 | ±0.4466 | −0.0007 |
| Held-out Pearson retained on CASP12 | 57.8% | 58.2% | +0.4pt |

**The hypothesis is refuted over the range the data allows, and the shape of
the refutation is the useful part.** Held-out accuracy improved by 0.035
Pearson. The external sets improved by 0.010, 0.009 and 0.023 -- real, and
kept, but roughly a fifteenth of the 0.29 CASP12 gap in exchange for 9.9x the
labelled residues and 3x the independent components. The fraction of held-out
accuracy surviving the move to CASP12 did not move at all. More data bought
accuracy and bought no generalisation.

The qualifier matters and is not a hedge. This did not test a tenfold increase
in fold breadth; it tested a threefold one. What makes the conclusion hold
anyway is that the pool cannot supply a tenfold one -- 1,006 components exist
and 547 are already covered -- so the untested part of the hypothesis is also
the unreachable part. Within what CATH can give, breadth is not the lever.

Calibration did worse than that. Out-of-domain interval coverage did not
improve, and on CASP12 it fell slightly; the half-width CASP12 would have
needed is unchanged to three decimal places. Because held-out error fell while
out-of-domain error did not, the MAE inflation on CASP12 **grew from 72% to
83%**. Accuracy and calibration came apart, and only accuracy improved. A head
that is better on average and no better calibrated out of domain is, for the
uncertainty-propagation work this project plans, barely better at all.

Two facts bound what more of the same would do:

- The head still peaked at **epoch 2** and overfitted steadily afterwards,
  exactly as the 751-domain head peaked at epoch 4. Ten times the data did not
  buy it more epochs before it began memorising, which is what a
  capacity-limited model looks like rather than a data-limited one.
- The pool is close to exhausted in the dimension that matters. The 85,325
  domains in the `structures` train split fall into only **1,006 independent
  components**, of which 547 are already covered. Sampling all of CATH would
  add at most 1.84x more folds, and mostly residues per fold.

The retrained head was kept, because it is better on every external set and on
every held-out metric. But it is recorded here as a negative result: the
cheapest remedy is now closed off, for a few hours of compute, and the next one
to try is unfreezing the embedder or taking a larger one.

## The intervals, checked against data from outside for the first time

A correlation is read by somebody assessing a method. An interval is read by
somebody about to act on one number, so it is the figure that can do real
damage if it is wrong. The burial head ships split-conformal intervals whose
coverage was measured on a held-out split drawn from the same pool as its
training data, and until now that is the only place they had been measured.

| Nominal | Half-width | Held out | CB513 | TS115 | CASP12 | Width needed on CASP12 |
|---|---|---|---|---|---|---|
| 0.50 | ±0.0642 | 0.444 | 0.383 | 0.333 | 0.288 | ±0.1468 |
| 0.80 | ±0.1590 | 0.765 | 0.647 | 0.582 | 0.525 | ±0.3428 |
| 0.90 | ±0.2266 | 0.877 | 0.769 | 0.701 | **0.644** | **±0.4466** |

Mean absolute error moves the same way: 0.1062 held out, then 0.1449 (+36%),
0.1727 (+63%) and 0.1940 (+83%).

**A band labelled 90% delivers 65% on a protein from outside the training
pool.** Reaching 90% on CASP12 would need ±0.447 on a 0 to 1 scale, which is
most of the range — the honest reading being that the head knows very little
about a novel protein's accessibility and the current band hides it.

Two things make this worse than the correlation gap. The intervals were fitted
by conformal prediction, which carries a guarantee *conditional on
exchangeability*, and the model card already notes the splits are deliberately
not exchangeable because they are clustered by sequence identity. The
measurements above show what that costs once the test data comes from somewhere
else entirely. And the project's own documentation tells users to act on these
bands — "read the stability row before acting on a ddG" — which is the right
instruction and makes the number's accuracy load-bearing.

Reproduce with `scripts/bench_burial.py coverage <reference> <predictions>
<metadata>`.

### Fold-level homology, measured

Sequence overlap is counted above and is small. Shared ancestry *above* the
sequence level was the obvious remaining worry, because a chain can be 20%
identical to everything in training and fold the same way.

Each evaluation chain is given a CATH 4.4 classification wherever CATH holds an
identical copy of part of it — a 30-residue probe into the S100 domain
sequences, then a full match at the hit — and each set is split by whether that
topology also appears among the 7,363 training domains. The comparison is the
first column against the second: same reference, same conventions, same era of
structure, differing only in whether the fold was in training.

| Set | Classified | Share a topology | Share a superfamily | Pearson, shared | Pearson, classified but not shared | Pearson, unclassified |
|---|---:|---:|---:|---:|---:|---:|
| CB513 | 459 of 511 | 375 | 360 | 0.7479 | 0.7536 (84 targets) | 0.7523 (52) |
| TS115 | 35 of 115 | 27 | 25 | 0.6334 | 0.6196 (8 targets) | 0.5637 (80) |
| CASP12 | 1 of 21 | 1 | 1 | 0.5321 (1 target) | no such target | 0.4138 (20) |

**Fold overlap buys this head nothing.** On CB513, the only set where the
comparison rests on enough targets to mean anything, the chains sharing a
training topology score 0.7479 against 0.7536 for chains CATH places in a
topology training never saw — the shared group is slightly *worse*. TS115
points the other way by a similar margin on a tenth as many targets. Neither
difference carries an argument, which is the result: the spread across these
three sets is not fold memorisation, any more than it was sequence identity.

Three things this does not settle, each of which would change the reading:

- **Unclassified is not novel.** A chain goes unclassified when CATH 4.4 has not
  reached its structure, which is most of TS115 and all but one CASP12 target.
  The last column therefore conflates fold novelty with the age of the
  structure, the resolution and the target selection, and is printed only so
  that the small size of the first two columns is visible.
- **The CASP12 row is one protein.** It is in the table because leaving it out
  would imply the check covered that set.
- **Topology is coarse.** Sharing a topology is not being a close homologue.
  The superfamily column is there because it is nearly as large on CB513 (360
  of 375), so the shared group is largely homologue-level, not merely
  same-architecture — which is what makes the null result worth something.

Reproduce with `scripts/bench_burial.py homology <cath domain list> <cath
domain seqs> <train.parquet> <archive> <reference> <predictions> --set <name>`.
Nothing is downloaded: CATH's two files and the training split are already
inputs to the dataset build.

### What is still unrun

TS115, CASP12, the overlap check and the fold-level homology check were all
unrun when this was written and have since been done; what they found is above.
What remains unrun is **the third arm that recomputes accessibility from
coordinates** with this project's own DSSP, which is the one that would
separate convention from skill.

Verified: the arithmetic against numpy, the masking, the alignment checks, all
refusals against synthetic archives, every layout fact against the real
archive, and the installation that produced the predictions (`selftest`, 18
passed). CB513's 511 sequences took 4m27s on CPU and 23.9s on a CUDA GPU, and
the two devices agreed on all three external Pearson figures to four decimal
places.

## What done looks like

For each of the two heads:

- A figure on a set other published methods also report on, with their
  figures quoted beside it and sourced to the paper that published them.
- The comparison stated in [VALIDATION.md](VALIDATION.md) including where the
  head loses, which on present evidence is the likely outcome for at least
  one of them.
- A script that rebuilds the evaluation from its sources, so the number can
  be checked rather than believed.
- Every mismatch declared: convention, target definition, label provenance,
  and any overlap with training data.

A figure that cannot be made comparable is published as not comparable, with
the reason. That is the only outcome this page rules out: quoting an
in-domain number as though it settled the question.
