# Submitting the disorder head to CAID

[CAID](https://caid.idpcentral.org) is the Critical Assessment of Intrinsic
Disorder: the organisers run participants' software on blind targets and score
it themselves. That is the point. Our own CAID3 number is a reimplementation
of their protocol against their published reference file — honest, but we held
the answers while computing it. A CAID ranking is the same measurement made
by someone who does not.

The disorder head is the one worth entering. On CAID3 Disorder-PDB it scores
AUROC 0.941 by our reckoning, against published figures of 0.925 for AIUPred
v3 and 0.954 for MUSE-IDR.

## What CAID needs, and what we hand over

CAID wants runnable software, not a file of predictions, which is why the CLI
is the submission. Given a FASTA of targets it writes their format directly:

```bash
opendna --models models predict --task disorder \
    -i targets.fasta --format caid -o OpenDNA.caid
```

The format, verified against `vectorized_metrics/parsers.py` in
[BioComputingUP/CAID](https://github.com/BioComputingUP/CAID) and against
`AIUPred.caid`, a real CAID3 entry, rather than inferred from prose:

```text
>DP02732
1	M	0.727	1
2	E	0.774	1
```

One `>accession` block per target; tab-separated 1-based position, residue,
score, and the binary call. Their parser accepts three columns and derives the
call by thresholding at 0.5; we emit four, so the call is ours on the record.

**The two do not agree, and that is deliberate.** This head's threshold is
0.34, read from `disorder.metadata.json` rather than compiled in — calibration
moved it there and the reasoning is in
[VALIDATION.md](../../docs/VALIDATION.md). So a scorer that uses our fourth
column scores the operating point we chose, and one that derives its own from
0.5 scores a different, worse one. AUROC and AUPRC are threshold-free and are
identical either way, which is why those are the figures to compare; only the
MCC, F1 and balanced-accuracy columns depend on which call is used.

### Three things that will silently ruin a submission

**The accession must be the first token of the FASTA header.** Their reference
parser does `acc, *desc = header[1:].split()`, and `parse_prediction` skips
any target whose accession is not in the reference *without complaining*. Emit
the whole header and the submission scores zero targets while looking like it
merely failed. The CLI takes the first token.

**This format carries no provenance comments.** Every other output the CLI
writes has a `#` block with the model version and the card's limitations. Here
it cannot: their reader groups lines on whether they start with `>`, so a
leading comment becomes a block of its own, is read as an accession, and
shifts every later target's body onto the wrong protein. It would parse
without error and score nonsense. Provenance goes to a sidecar
`<output>.provenance.txt` instead.

**CAID's reference file is not a FASTA you can feed straight in.** It is three
lines per record — header, sequence, then a per-residue label line of `0`, `1`
and `-` for "not assessed". A FASTA reader strips digits from sequence lines,
because numbered sequence lines are an old convention, so the `0`s and `1`s
vanish; the dashes do not, and get appended to the sequence as residues. On
CAID3 Disorder-PDB that is 239 of the 319 targets and 61,183 phantom
positions. `predict` now refuses any sequence containing `-` for this reason
and tells you which it thinks you have; pass the sequences alone. Nothing
strips the dashes for you, because for a genuinely aligned FASTA that would
silently renumber every residue after the gap, and position is what a
submission is joined on.

No published number came from this: `scripts/validate_caid.py` refuses a
prediction whose length or residue column disagrees with the reference, so the
mistake fails loudly there rather than scoring. It is still worth a refusal in
the tool, because someone scoring their own way gets a plausible-looking
result instead.

## The container, and the layout their harness reads

CAID does not take a file of predictions. It takes a **CPU-only container**:
the organisers run it on blind targets themselves, which is the whole point of
the exercise. Their harness hands the container a FASTA of many sequences and
reads one file per protein back out, under a directory named for the
"flavour" being predicted — a method entering both disorder and binding writes
`disorder/P04637.caid` and `binding/P04637.caid`. Per-sequence execution time
is recorded.

`--caid-dir` writes exactly that layout:

```bash
opendna --models models predict --task disorder \
    -i targets.fasta --format caid --caid-dir out/
```

```text
out/disorder/DP03818.caid
out/disorder/DP03819.caid
...
out/provenance.txt
```

One flavour, `disorder`, because there is one head. The provenance that cannot
go inside the files sits beside the flavour directory rather than in it, so
nothing in `disorder/` is anything but a target.

A run that would leave a target behind from an earlier one is refused. The
submission is the whole directory, not the files the last run wrote, so a run
over 400 targets followed by one over 319 would submit the 81 stragglers --
scored against a reference that may no longer list them, from a model that may
no longer be the one claimed. Re-running the *same* targets overwrites them
and is allowed, because fixing a FASTA and running again should work. Files
that are not targets are left alone.

`-o` and `--caid-dir` can be given together: the single document is what you
score a reference set with, the directory is what the harness reads, and
wanting both is ordinary. Given neither, the document goes to standard output
as before.

Two things this does **not** yet do, and they are what stands between here and
an entry:

* **The container is not the submission container.** CI builds one, but it is
  built around the CLI and the models, and nobody has run it against CAID's
  harness contract — argument order, where it expects to be told the input
  and output paths, or whether it runs with no network at all. The weights
  are 3.4 MB and would have to be baked in rather than fetched, and the
  ESM-2 embedding model is a 600 MB download that must also be inside the
  image.
* **Per-sequence timing is not reported.** The harness records it; we do not
  yet print it, so there is no way to see before submitting whether a target
  will be slow.

## Before submitting

1. **Check the deadline and the current categories** on
   <https://caid.idpcentral.org>. CAID4 has launched, with disorder, binding
   and linker categories, but the dates are on the site and are not reproduced
   here because a stale deadline in a repository is worse than none.

2. **Enter only the disorder category.** There is no binding or linker head,
   and entering a category you cannot predict wastes the organisers' compute.

3. **Confirm the targets parse.** Real CAID targets contain residues the
   strict FASTA reader refuses — `DP03745` has a selenocysteine at position
   48. The CLI reads sequences as written for exactly this reason, and ESM-2
   has a distinct token for `U`, so the residue is used rather than collapsed
   to `X`. If a future target carries something stranger, the run should still
   complete; check the output covers every target.

4. **Expect windowing on long targets.** 34 of the 319 CAID3 Disorder-PDB
   proteins exceed ESM-2's 1024-residue limit and are covered by overlapping
   windows. No published CAID entrant does this, so those targets are not
   scored the way another method would score them. It is in the benchmark
   report's caveats and should be mentioned in the submission notes.

5. **State what the head is.** A small network on frozen ESM-2 150M
   embeddings — not a fine-tuned language model. Trained on DisProt 2025_12
   with CAID3 proteins held out of training entirely, which was verified
   rather than assumed: 318 of the 319 appear only in our test split, and
   none in train or validation.

## Validating the output without running their code

```bash
python scripts/validate_caid.py OpenDNA.caid reference.fasta
```

It reads the head's threshold from `disorder.metadata.json` and says which it
used. It held the column to 0.5 until this was found, and so rejected the
CLI's own output — the disagreement a second implementation exists to catch.
Pass a threshold as a third argument to check against a different one.

`parse_prediction` is short enough to reimplement, and doing so avoids
executing a cloned repository. The checks worth making are: every accession
matches the reference; the residue column equals the reference sequence;
positions are contiguous from 1; the binary column equals the scores
thresholded at the head's own threshold; and the recomputed AUROC over assessed residues matches
what `opendna-train bench` reported. If the last two agree, the file and the
benchmark describe the same model.
