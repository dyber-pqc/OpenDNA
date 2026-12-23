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

| Source | Code terms | Data terms | Redistribution |
|---|---|---|---|
| PDB coordinates (wwPDB, RCSB) | n/a | **CC0 1.0 Universal** | Permitted, commercial included |
| NetSurfP-2.0 sets (CB513, TS115, CASP12) | not stated | **not stated** | No grant |
| DeepSol | MIT | **not stated** (Zenodo: "Other (Open)") | No grant for the data |
| PEER | Apache 2.0 | **not stated** | No grant |
| SoluProt datasets | service terms: academic, non-commercial | **not stated** | No grant |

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
