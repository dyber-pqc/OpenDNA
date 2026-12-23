# Changelog

Entries are written for somebody deciding whether to upgrade, so removals come
first and known limitations are stated rather than left to be discovered.

Versions follow [semantic versioning](https://semver.org). The project is
pre-1.0: the command-line interface, the file formats and the head metadata
schema may still change between minor versions, and when they do it will be
said here.

## Unreleased

Changes made after `v0.6.0-rc1` was tagged. Nothing here is in that tag.

### Changed — the burial head retrained on ten times the data, with a negative result

`SAMPLE` in `datasets/opendna-data/src/datasets/burial.rs` goes from
1200/150/150 domains to 12000/1500/1500, giving **7,363 training domains and
1,023,468 labelled residues** against 751 and roughly 111,000. The head was
retrained with every other setting held fixed, to test the one explanation the
external benchmarks had left standing: that it was starved of data.

It was not, or not mainly. Held-out Pearson improved from 0.721 to 0.755, but
the external sets moved only 0.010 (CB513), 0.009 (TS115) and 0.023 (CASP12) --
roughly a fifteenth of the 0.29 CASP12 gap for 9.9x the data. The share of
held-out accuracy that survives the move to CASP12 did not change (57.8% to
58.2%). Out-of-domain interval coverage did not improve and on CASP12 fell
slightly, so the MAE inflation there **grew from 72% to 83%**: accuracy and
calibration came apart, and only accuracy improved.

The head is kept, because it is better on every external set and every held-out
metric, and every card and doc figure is updated to the new numbers. But it is
recorded as a negative result. Training breadth now joins input features and
test-set contamination as a ruled-out explanation; what is left is the frozen
embedder and the head's capacity. Two facts bound the remedy: the head still
peaks at epoch 2 and overfits after, as the old one peaked at epoch 4, and the
85,325 domains in the `structures` split fall into only 1,006 clusters at the
identity the build clusters by, so more sampling buys residues per fold rather
than folds.

**A third correction, and the sharpest.** `docs/VALIDATION.md` carries a column
headed "Independent training proteins", added to make the point that row counts
are not sample sizes -- and burial's entry in it was a row count. The builder
passes `domain_id` to `SplitSummary::from_rows`, so the manifest reports one
"group" per domain and inherits its split guarantee from `structures` instead of
re-deriving it. Measured against `structures`' `split_group` column, burial's
training domains cover **547 of 1,006** independent components, and the old
sample covered **181**. So the retrain raised domains 9.8x but independent fold
coverage only 3.0x, and the published figures of 751 and 7,363 are both replaced
by component counts. The old sample was rebuilt exactly to measure this
(`--max-domains 1500` reproduces 751/95/93, since the sampler takes a prefix of
a seeded shuffle). The conclusion survives, because only 1.84x more components
exist in the pool: the untested part of the data hypothesis is the unreachable
part.

Two further corrections come with it. The contamination analysis no longer infers an
upper bound from all of CATH: the three sets are now searched against the exact
7,363 training sequences, giving a direct count of 25.4% of CB513's targets,
6.1% of TS115's and **0% of CASP12's**. And the CB513 ablation changed sign --
removing related targets now *lowers* the score slightly, 0.7407 against
0.7492, where against the thin 751-domain head it raised it. The earlier null
result was a property of that thin training set and is corrected rather than
left standing.

`datasets/sources.lock` re-pins the wwPDB entry index, whose checksum had
drifted upstream; the build refused until it was re-pinned, which is the
lockfile working as designed.

### Added — a plan for the two heads with no external benchmark

[BENCHMARKS.md](BENCHMARKS.md) sets out how burial and solubility get placed
against other published methods, and corrects something this project had been
saying loosely. The gap is two heads, not three: stability is already scored
out of domain on ProteinGym with every Tsuboyama-derived assay excluded.

The two need different work. Accessibility may need nobody's files: RSA is
computed from coordinates, the PDB places no restriction on reuse, and a list
of accession codes is not a redistributable work, so the ground truth can be
recomputed with the DSSP already here. Solubility cannot be recomputed and the
available benchmarks score a different quantity than this head predicts, so a
comparison there is a ranking check and is declared as one.

Nothing is measured yet, but the terms have been read from the publishers
rather than assumed. PDB coordinates are CC0 1.0, so accessibility is clear
end to end and clear for commercial use. Every solubility candidate licenses
its code and says nothing at all about its data, which is not permission to
redistribute; the SoluProt test labels reached its authors by personal
communication rather than a licensed release. A research figure is available
now. A commercially clean solubility head means retraining on data whose terms
are known, which is the same task as removing the eSOL share-alike.

### Added — external figures for the burial head on three sets, and a warning

`scripts/bench_burial.py` prepares a NetSurfP-2.0 test archive and scores a
burial run against it, following `validate_caid.py` in being deliberately
Python and sharing no code with the Rust it checks.

It scores against *their* accessibility values rather than ours, which is the
opposite of what the plan first said. The NetSurfP-3.0 paper states its metric
is Pearson but states neither the maximum-area table that normalises its
ground truth, nor the program that computed the areas, nor whether they were
computed on an isolated chain. All three move the number, so a recomputed
ground truth could not be told apart from a worse model. The recomputed arm
remains as a second reference, and the gap between the two is the figure worth
publishing.

It prints Pearson beside Spearman, since the published figures are the former
and this project's cards are the latter. It refuses rather than returning a
number it cannot stand behind, in seven places, all exercised against
synthetic archives. `self-test` checks the arithmetic against numpy.

Against NetSurfP's own accessibility values, Pearson: **0.739 on CB513, 0.574
on TS115, 0.416 on CASP12**, where NetSurfP-2.0 reports 0.791, 0.771 and
0.728. The gap widens from 0.05 to 0.20 to 0.31 while their own figures hardly
move.

**The spread is the finding, not the numbers.** Had only CB513 been run this
entry would have claimed a head 0.05 off the state of the art. Length does not
explain the spread — TS115 is the shorter set and scores 0.16 worse — and
neither does windowing, chain context, or the normalisation convention. Relatedness
to the training data was then tested directly and **does not explain it**.

`mmseqs` was installed and each set searched against all 123,251 CATH 4.4 S100
domain sequences — the pool the training domains came from, checksum-verified
against `sources.lock` — at the same thresholds the build clustered with. The
share of targets with a relative tracks the scores (55.4%, 27.8%, 0.0%), but
scoring CB513 over only the 228 targets with *no* relative gives 0.7425 against
0.7391 for the full set. Removing every related target does not lower the score.
Contamination is separately bounded at 9.5% of CB513 targets and 0% of CASP12's.

The architectural explanation that replaced them — that NetSurfP's HHblits
profiles carry what a single-sequence embedding lacks — was then tested with the
profiles in the archives themselves, and is **refuted**: giving one trivial
model a profile instead of a single sequence helps *less* on the harder sets
(0.057, 0.048, 0.037), and CASP12's alignment depth is slightly higher than
CB513's, not lower.

**What the same baseline did establish.** A Kyte-Doolittle lookup with no
training scores 0.410, 0.388 and 0.293, so part of the spread is intrinsic to
the sets. But from CB513 to CASP12 that baseline retains 71.5%, NetSurfP-2.0
retains 92.0%, and this head retains 56.3%. As lift over the baseline this head
falls from 1.80x to 1.42x while NetSurfP rises from 1.93x to 2.48x.

**This head adds least where it is needed most** — near the state of the art on
the easy set, nearer a lookup table than NetSurfP on the hard one. That points
at capacity and training breadth, 939 CATH domains on a frozen embedder against
NetSurfP's 10,337 proteins trained end to end, and specifically rules out
adding profile features as the remedy.

**This changes how the held-out figures on the model cards should be read.**
Held-out Spearman for burial is 0.737; on CASP12 it is 0.356. On this evidence
a split drawn from the training pool overstates generalisation by roughly a
factor of two, and VALIDATION.md now quotes the CASP12 figure as the honest
one. It is also the first hard evidence for something this project had only
asserted: without out-of-domain detection, a head returns confident numbers on
inputs it should not be trusted on, and the drop is invisible from inside its
own splits.

The figures are unaffected by any of this, which is the part that matters for
anyone quoting them. What changed is that the reason they differ is now an open
question with six candidates eliminated, rather than a story.

### Changed — the burial intervals are optimistic out of domain, measurably

The head's split-conformal intervals had only ever been measured on a held-out
split drawn from the same pool as its training data. Against the three NetSurfP
sets, the 90% band covers 0.781 on CB513, 0.714 on TS115 and **0.654** on
CASP12, where the card claimed 0.875. Mean absolute error rises from 0.1154 to
0.1982, 72% worse. Reaching 90% on CASP12 would need ±0.447 rather than ±0.237,
which on a 0 to 1 scale is most of the range.

This matters more than the correlation gap. A correlation is read by somebody
assessing a method; an interval is read by somebody about to act on a single
number, and this project's documentation rightly tells them to. VALIDATION.md
and the model card now say the bands hold for proteins resembling the training
pool and are optimistic by roughly a quarter of their nominal coverage
otherwise.

### Added — what a held-out figure is worth, measured across the heads

Three of the four heads now have an external figure, so the held-out numbers
can be checked against what they predicted. Disorder retains 106.5% of its
held-out AUROC on CAID3, stability 66% of its Spearman on ProteinGym, and
burial 48% on CASP12. **Held-out figures are unreliable in both directions**,
not uniformly optimistic — a reader treating them as conservative would be
wrong about disorder and badly wrong about burial.

### Fixed — split sizes were reported as rows, which are not the sample size

Every split was quoted as a row count. Stability's test split reads as
n = 36,369, and those rows are substitutions drawn from **24 distinct
proteins**; its 314,716 training rows come from 123. For a figure about a
protein the head has not seen, the protein count is the sample size. All four
model cards now give rows and groups, and VALIDATION.md explains why the
distinction matters.

The group counts also line up with the burial conclusion reached from a
different direction: 2,031 independent training proteins generalises, 751 does
not, and 123 proteins behind a large row count sits between them.

### Added — a solubility benchmark harness, and the reason there is no figure yet

`scripts/bench_solubility.py` scores the head against the DeepSol independent
test set, with its own self-test and four exercised refusal paths.

**The result: AUROC 0.5854 over 1,980 sequences, where a coin flip scores
0.500.** Accuracy 0.5626 and MCC +0.1256 at a 50% cut, against the 0.77 and
0.55 DeepSol's abstract reports. The comparison is not like for like — eSOL
cell-free percentages against binary recombinant expression — and that mismatch
is stated with every number the script prints. But the only claim the
comparison could ever support is that the head ranks proteins by a related
property, and 0.58 is weak for that.

The run also showed the head emitting percentages from −21.7 to 116.6. A
percentage outside 0 to 100 has no meaning; nothing clamps the output to its
own units. That is a defect independent of the benchmark.

Finding this data was most of the work. Of the three candidate sources, PEER's
S3 bucket now answers `NoSuchBucket` and SoluProt's archives answer 404 — both
had readable terms earlier the same day, so it is the files that are gone, not
the permissions. Only DeepSol's Zenodo deposit is live, reachable by DOI rather
than by the project's own URLs. The terms table now carries an availability
column, and the case for fetch-and-rebuild no longer rests on licensing alone.

### Fixed — the solubility head's hard length ceiling was undocumented

Proteins longer than 1024 residues cannot be scored by this head at all. It
pools over a single embedding pass and has no windowed equivalent, so unlike the
disorder and burial heads it refuses rather than covering a long sequence in
windows. The refusal is correct and the exit status says the input needs fixing,
but the card never mentioned it while both other cards document their windowing.
On the DeepSol test set it excludes 19 of 1,999 sequences.

### Fixed — a burial script that only ran on one machine

`scripts/check_burial_labels.py` documented a path argument and then ignored
it, reading a hard-coded absolute path into a worktree that no longer exists.

### Changed — the UI development server, which is not a fix

`cargo tauri dev` now runs `cargo run -p xtask -- dev-ui` instead of
`trunk serve`. The new task starts `trunk watch` and serves `ui/dist` from
`xtask/src/serve.rs`: standard library only, loopback only, one read and one
write per request, with path traversal refused before the filesystem is
touched and again after symlinks are resolved.

This is recorded as an improvement on the median and nothing more. Handing
the same 12.8 MB development wasm bundle to a client measured 28.7, 50.3 and
28.6 seconds from `trunk serve`; 109.1, 6.5, 30.3, 6.0 and 11.7 seconds from
the Tauri CLI's built-in server; and 42.5, 4.9, 33.2, 16.8 and 1.1 seconds
from this one. A stock `python -m http.server` served that file from that
directory in 0.19, 0.018 and 0.029 seconds throughout.

So the slowness is not explained. It is not the bundle (the release bundle is
0.38 MB and the shipped application loads it from the binary), not the disk,
not the loopback and not `localhost` resolving to IPv6 first, all of which
the Python figures or the connect times rule out. What is left is that every
freshly built unsigned binary measured here is slow and erratic while a
long-installed signed one is not, which would point at on-access virus
scanning; that was not confirmed, because reading the exclusion list needs
administrator rights and changing it is the machine owner's decision.

Nothing about this reaches anyone who installs OpenDNA. It is a development
loop only. Auto-reload is gone with `trunk serve`: a UI change needs the
window reloaded by hand.

### Added — pictures of the application, and a correction to what it does

The README and `opendna.app` now show the desktop application with ubiquitin
(PDB `1UBQ`) open: the structure view with sequence and per-chain structure
properties, and the predictions panel after a disorder run. Both are captures
of the application as it is, taken from this repository's own `1ubq.pdb`
fixture, not mock-ups. The images live in `docs/images/` and are duplicated
into `web/public/images/` because the site is served as static files with no
build step to copy them.

Taking them turned up a stale claim: `app/README.md` said prediction "arrives
with `opendna-ml`" and was "not in the UI yet". It has been in the UI for some
time — solubility, disorder, solvent accessibility and a per-position
stability scan all run from the properties panel, against heads found in the
app-data directory or wherever `OPENDNA_MODELS` points. The README said
otherwise, and now says what the window does.

Not covered by this: the screenshots are of a debug build driven on Windows,
the window is not a signed install, and the disorder figure in them (none of
ubiquitin's 76 residues called disordered) is one agreeable result on one
small folded protein, not evidence about the head. The benchmark numbers
remain the ones in `docs/VALIDATION.md`, which come from the command line.


### Added — the layout a CAID submission is read from

`predict --format caid --caid-dir out/` writes one file per target under
`out/disorder/<accession>.caid`, which is the layout CAID's harness reads, with
the provenance that cannot go inside those files in `out/provenance.txt`
beside them. `-o` still writes the single document, and both can be given at
once. Verified against all 319 CAID3 Disorder-PDB targets: every accession,
every residue column against the reference sequence, every score at three
decimals, and every binary call against the head's own threshold.

A run that would leave a target behind from an earlier one into the same
directory is refused, because the submission is the whole directory rather
than the files the last run wrote. Re-running the same targets overwrites them
and is allowed.

This is the output half of a CAID entry. The container half is not done — CI
builds an image, but it has never been run against CAID's harness contract,
and the 600 MB embedding model would have to be inside it. See
[CAID.md](../crates/opendna-cli/CAID.md), which now also records that our
fourth column uses the head's calibrated threshold of 0.34 while their
three-column path would derive a call at 0.5, so the two disagree on purpose.

### Added — the weights are published

All four heads are on Hugging Face under `dyber-pqc` as of 23 December 2026,
so the README's quick start works for somebody who is not us. Each weight
file's SHA-256 as the Hub stores it was checked against the digest in its own
metadata before the repositories were opened.

`disorder`, `burial` and `stability` are gated with automatic approval:
obtaining them records an acceptance of the model licence, which is what that
licence's redistribution term rests on, and approval waits for nobody.
`solubility` is ungated — CC BY-SA 2.1 JP grants redistribution outright, so
gating it would protect nothing, and its share-alike obligation now travels
with the file. Verified from outside with no credentials: `solubility`
downloads, `disorder` refuses with `GatedRepoError`.

One fault showed up in the opening itself: `scripts/publish_hf.py` applied the
model-licence gate by task name without checking the repository was a model, so
three dataset card repositories were gated too. Those hold a card and a
manifest describing data derived from public sources and carry no such
restriction — gating them was friction that protected nothing while implying a
term that does not apply. The gate is off them again and the script now asks
what kind of repository it is looking at. The other fault that using it turned
up is below, under the repository that did not exist yet.

### Added — the CAID submission container

`caid/Dockerfile` and `caid/entrypoint.sh` implement the interface CAID's
harness calls:

```bash
docker run --rm --network none \
    -v "$PWD/in:/in:ro" -v "$PWD/out:/out" \
    -v /srv/esm2_t30_150M_UR50D:/embedder:ro \
    opendna-caid /in/targets.fasta /out
```

Input and output are arguments, nothing is hard-coded, the run has no network
and the image carries no certificate roots. It writes
`disorder/<accession>.caid`, `timings.csv` and `provenance.txt`, and nothing
else. A refusal writes nothing at all.

The `CAID container` job builds it and checks every refusal on every commit:
no arguments, one argument, an input that is not there, an embedding model
that is not mounted, and weights that are not baked in — exits 2, 2, 4, 3 and
3, the same contract the binary follows. CI has no weights, so the image it
builds cannot predict and is not asked to; the prediction path is verified
outside the container over all 319 CAID3 targets.

`predict --timings <file>` writes the `timings.csv` CAID requires, one row of
milliseconds per target. Asking for it turns batching off: a batch's time
belongs to no single sequence in it, and dividing shared work would put a
fabricated number in a file whose whole purpose is to report a measured one.
Each target is therefore embedded and scored alone, which is slower and true.
Over all 319 CAID3 Disorder-PDB targets at 8 threads that came to 426.7 s,
median 0.70 s a target, slowest 14.0 s -- against CAID's limit of six hours
for a single sequence. A timed run is not byte-identical to a batched one,
for the padding reason `--batch-tokens` already documents: 3 residues of
160,422 differ by 0.001, and no binary call changes.

`--threads N` caps the CPU maths, for CAID's 24-thread rule and for any
scheduler that granted fewer cores than `nproc` reports. It changes the speed
and not the answer: six 400-residue sequences at 1, 2 and 8 threads took
13.9 s, 8.8 s and 4.6 s here and produced byte-identical output.

### Fixed — two things this repository said about CAID that were wrong

Their developer guidelines were read directly rather than inferred. Both
errors would have produced an image the organisers reject:

- `CAID.md` and the roadmap said the 600 MB ESM-2 model "must also be inside
  the image". They ask for the opposite — "do not include the model or its
  weights inside the container" — and either mount it or precompute the
  embeddings. The image now expects it mounted, at a path the submission form
  has to name.
- Both said per-sequence timing was the harness's to record and not ours.
  Their guidelines put it on the software: "The software has to create the
  `timings.csv` file."

Ambiguous residues were listed as something to confirm. They are confirmed, by
running them: `B Z J U O X` all score and none crashes.

### Fixed — publishing a head whose repository did not exist yet

`scripts/publish_hf.py --upload` assumed all nine Hugging Face repositories
already existed. `opendna-burial` did not, so an upload stopped partway with
the first three heads sent and the rest not. It now creates each repository
private before uploading, so a first upload cannot open one by creating it,
and `--public` stays the only thing that opens anything.

### Fixed — the download links pointed at a version that no longer exists

The quick start and the Python bindings sent people to the releases page
without naming a tag, and GitHub was advertising `v0.4.10` — the Python and
React program this was rewritten away from — as the latest release. Both now
link `v0.6.0-rc1` directly and say what the v0.4.x releases are. Those
releases are marked pre-release on GitHub so nothing there is offered as a
current download; they are kept because the project's own history refers to
them.

### Fixed — a refused Hugging Face token is no longer worse than none

Running a released artefact on Linux with an expired Hugging Face OAuth token
exited 3 with "Authentication required: OAuth token has expired" while
fetching `facebook/esm2_t30_150M_UR50D` — a **public** model needing no
credentials. Removing the token made the same machine work, so the stale
credential was strictly worse than none. A fetch refused for its credentials
is now retried without them, which is what works for a public repository, and
says so on standard error. If the repository really is private, the message
tells you to refresh the token.

Verified by standing in for the Hub rather than by assertion: a server on
localhost that refuses any request carrying an `Authorization` header, with
`HF_ENDPOINT` pointed at it, so no network, no real token and no cache are
involved. Disabling the retry makes that test fail, which was checked. A
nonsense token will not reproduce the bug — the Hub ignores a malformed one
and serves public files anyway, as a first attempt at testing this proved.

### Fixed — the CAID checker rejected the CLI's own output

`scripts/validate_caid.py` held the binary column to CAID's 0.5 convention.
Calibration had moved this head's threshold to 0.34 and the CLI writes the
column at that, so running the project's checker over the project's own `caid`
output exited with "the binary column is not the published score thresholded
at 0.5". Neither side was wrong on its own; they disagreed, which is what a
second implementation is for. The checker now reads the threshold from
`disorder.metadata.json`, or takes it as a third argument, and prints which it
used.

**A question this leaves open, for whoever submits.** The call we write is the
head's own operating point. A scorer that derives its own call from 0.5
instead gets a *different* one, and on the CAID3 set the 0.5 cut actually
scores better — MCC 0.7292 against 0.7096 — because that set is nearly twice
as positive as ours. Which threshold belongs in a submission is a judgment
about the model, not a formatting detail, and nothing here makes it for you.
AUROC and AUPRC do not depend on it.

### Changed — `predict` refuses a sequence containing `-`

`-` is not a residue in any alphabet, and a FASTA that has one is either
aligned or is CAID's reference file with its label lines still attached. That
second case was silent and is the reason for the change: the reference file is
three lines per record, a FASTA reader strips the label line's digits as an
old line-numbering convention, and the `-` characters survive to be appended
to the sequence — 239 of the 319 CAID3 targets and 61,183 phantom positions.

No published number came from this. `scripts/validate_caid.py` refuses a
prediction whose length or residue column disagrees with the reference, so it
fails loudly there instead of scoring. The refusal is for anyone scoring their
own way, who would otherwise get a plausible-looking result. The dashes are
not stripped for you, because for a genuinely aligned FASTA that would
renumber every residue after the gap, and position is what a submission is
joined on.

## v0.6.0-rc1 — 2026-11-16

**A rewrite, not an upgrade.** Everything between `v0.5.0-rc1` and here
replaced the Python backend and the React front end with Rust. Most of what
`v0.5.x` advertised no longer exists. Read the removals before upgrading.

A release candidate rather than a release because of what has not been
exercised. The release workflow did build this tag — eleven assets, with
desktop installers produced on Linux, macOS and Windows — but producing an
installer is not the same as installing it, and none of them has been opened
on a machine. They are also unsigned, so Windows SmartScreen and macOS
Gatekeeper will both object. The command-line tool is the part that has been
measured and tested.

**The trained heads are not published yet.** The quickstart tells you to fetch
them from Hugging Face and that fetch does not currently work, so this tag
predicts nothing until they are up. The alternative is to build them yourself,
which means `datasets/` first and then `training/`. Both are documented and
reproducible from a seed, and a head trains in minutes because the language
model is frozen — but you pay for the datasets and the embedding caches
before you get there, and the upstream downloads are gigabytes. It is a real
path, not a quick one. Most people should wait for the weights.

The desktop application reports version `0.6.0` rather than `0.6.0-rc1`. The
MSI bundler requires a pre-release identifier to be numeric, so `rc1` would
fail the Windows build outright; the JSON it is configured in cannot carry a
comment saying so, which is why it is said here.

### Removed

- **The Python backend and the React user interface.** Both are gone from the
  repository, along with the FastAPI server, the PyInstaller sidecar and the
  wheel.
- **ESMFold structure prediction.** No structures are predicted. The desktop
  application can open and view a PDB or mmCIF file you already have.
- **ESM-IF1 inverse folding.** Sequence design is back, but as a port of
  `ProteinMPNN` rather than ESM-IF1 — a different model with a different
  licence, so a pipeline built on the old one is not resumed by the new one.
- **Molecular dynamics.** No simulation of any kind.
- **The antibody and plasmid tools, the model hub and the project
  templates.** These were added after `v0.5.0-rc1` and were never part of a
  tagged release: a commit calls itself `v0.5.0-rc2` but no such tag exists.
- **The deployment configuration** for running OpenDNA as a server. It is not
  a server; it opens no network port.

If you depend on any of these, stay on `v0.5.0-rc1`, the last release that
has them. They are not coming back
in this line: the reason for the rewrite was that a platform advertising nine
things it did badly was worth less than a tool doing four things with numbers
attached.

### Added — four trained heads with measured accuracy

Each predicts one property from frozen ESM-2 150M embeddings, and each ships a
model card generated from its own training report.

| Head | In-domain test | External |
|---|---|---|
| Disorder | AUROC 0.883 | AUROC 0.941 on CAID3 Disorder-PDB |
| Accessibility (burial) | Spearman 0.737 | not benchmarked externally |
| Stability (ΔΔG) | Spearman 0.674 | Spearman 0.442 over 4 ProteinGym assays |
| Solubility | Spearman 0.701 | none exists under usable terms |

Disorder is the strong one and sits inside the published CAID3 field. Stability
is a ranking signal and the in-domain figure overstates generalisation by about
0.23 Spearman — the README says so beside the table, and so does the card.
ESM-2 650M was tried and rejected: it made disorder worse on every external
metric for four times the weights.

A missing head is an error naming the files it looked for. Nothing falls back
to a heuristic and reports it as a prediction.

### Added — a command-line tool

`opendna` runs the heads over a FASTA file and writes a table. The desktop
application works on one protein at a time, which is the wrong shape for
triaging a few hundred candidates.

- `predict` for all four tasks, in `csv`, `tsv`, `json` or `caid` format.
- `models` lists what is installed, verifies each head's weights against the
  digest in its metadata, and can write or check a lockfile.
- The model cards are generated and held to it. `opendna-train card` is the
  source of every card's prose, and a test asserts that each committed card is
  byte-for-byte what the generator writes. The cards had been edited by hand to
  carry the new model licence while the generator still emitted `apache-2.0`,
  so regenerating any of the three would have relicensed those weights back
  with nothing to catch it. Also corrects the solubility card, which said the
  other heads were Apache-2.0 after they stopped being.
- `selftest` runs the installed heads over a bundled sequence and checks up to
  18 recorded values and invariants. It exists because `models` passes a
  correct install with the wrong weights in it — the files are intact and the
  numbers are wrong, and only running them catches that. It tests whichever
  heads are present rather than requiring all four, and names the absent head
  as the reason for each check it could not make; a head that is installed but
  corrupt, and a directory with no heads, are both still exit 3.
- `stage` copies an installation, embedding model included, into one directory
  that works on a machine with no network.
- `split` and `merge` for running parts in parallel. `merge` reads each part's
  manifest and refuses to join parts produced by different software, on
  different devices or at different batch sizes, which `cat` cannot notice.
- `--checkpoint` records results as they are produced and continues an
  interrupted run from the last complete chunk. Verified byte-identical to an
  uninterrupted run, including after a real process kill.
- `--engine-arg` can pass an engine's own flags again. Without clap's
  `allow_hyphen_values` it refuses any value beginning with a dash, so
  `--engine-arg --num-recycles` exited 2 with OpenDNA's usage rather than
  reaching the engine — and nearly every argument worth passing through starts
  with a dash. This affected `fold` from the start, including the example in
  its own documentation, and was found by running `dock` against a real Vina.
- `dock` docks a prepared ligand into a prepared receptor by driving an
  installed AutoDock Vina. It prepares nothing — PDBQT inputs come from Meeko
  and the ADFR suite — and chooses no search box, because the box decides which
  pocket is being asked about and that is a claim rather than a default. Every
  pose is read back and compared with the ligand that was sent, atom for atom
  by AutoDock type, which is what catches the two ways a docking run goes
  quietly wrong: Vina exits 0 having written nothing when its search finds no
  pose, and a stale output file from an earlier run has the right name and the
  wrong molecule. Both are exit 5. A box holding none of the receptor's atoms
  is refused before the engine runs, with both extents printed.
- `md` minimises a structure and runs molecular dynamics by driving an
  installed OpenMM. OpenMM is a library rather than a program, which makes this
  unlike the other engine commands: there is no command line to build and no
  choices the engine makes on its own, so the method — force field, integrator,
  timestep, constraints, non-bonded treatment — is a Python script the binary
  carries, writes into the output directory before the run, executes from
  there, and records in the manifest by SHA-256. A result can be traced to the
  exact program that produced it. The cost of that is that OpenDNA cannot
  attribute any choice to the engine, so the choices that are scientific claims
  have no defaults: with no `--forcefield` named this exits 2, and so does a
  timestep longer than the constraints support, because that run finishes and
  is wrong. A structure with no hydrogens is refused with the `pdbfixer`
  command that adds them. What came back is read against what went in — same
  atoms in the report and in the file, finite coordinates, a minimisation that
  did not raise the energy, as many samples as were asked for, a trajectory
  whose every frame holds the atoms that were sent as finite numbers, and a mean temperature
  within ten standard deviations of the target, which detects a thermostat that
  is not acting and nothing subtler. **What comes out is a trajectory and some
  energies**: no stability, no affinity, no free energy, and no RMSD, RMSF or
  radius of gyration. `v0.5.x` printed those, sometimes from a heuristic
  fallback when OpenMM was absent, and that fallback is the specific thing this
  rewrite exists to delete. A cutoff larger than half the periodic box is
  refused at exit 2, reading the box out of `CRYST1`, because OpenMM refuses it
  as a traceback asking to be reported; and the two failures the script
  diagnoses itself — a force field that will not load, a structure it cannot
  parameterise — come back as exit 4 with that diagnosis rather than as a bug
  report.
- `design` writes sequences for a backbone, running a port of `ProteinMPNN`
  (MIT) in process. The weights are not redistributed:
  `scripts/convert_proteinmpnn.py` converts the published `.pt` once, checking
  its digest, and without the result the command exits 3 naming the file it
  looked for. The port reproduces the reference's encoder output to 3.1e-6 and
  its log-probabilities to 2.3e-5 on two structures, which needs the weights
  and so runs locally rather than in CI; CI checks the geometry, the tensor
  shapes and the refusals. **Nothing here says whether a design folds**, and
  the sequence recovery the output reports is not a success rate.

### Added — provenance, so a number can be defended

- **Every head has a build id**, derived from its weights, its training
  configuration and its data, that a lab can pin and verify.
- **Every output file carries** the head version, the embedding model, the
  device and the card's limitations as comments, taken from the card rather
  than written twice.
- **Every run writes a manifest** beside its output: the input's digest, the
  output's digest, the head build, the weights digest, the device, the batch
  size, the chunk size, the licence and how long it took.
- **Licences travel with the weights.** One head is trained on share-alike
  data and released on the same terms; `stage` writes a `LICENSES.md` grouping
  the heads by licence and flagging that one, because a result passed on
  without it is an obligation somebody does not know they have.
- **The exit status says what to do about the failure**: 2 for usage, 3 for the
  installation, 4 for the input, 5 for a failed check, 1 for anything
  unanticipated. Checked against the compiled binary.

### Added — what the numbers mean, measured rather than asserted

- **Disorder probabilities are calibrated.** They were inflated about
  threefold by class-weighted training; where the head said 0.55, 13% of
  residues were disordered. Platt scaling on held-out data fixed the scale and
  moved the decision threshold, which the head now records and the CLI and the
  application both read, so the two cannot disagree. Calibration changed the
  meaning of the number and not the ranking: AUROC is identical before and
  after.
- **Confidence predicts error, and abstaining helps.** The distance from the
  threshold recovers 55% of the reduction in error that a perfect oracle would
  give. `--min-confidence` marks rows below a cut-off against the head's own
  measured trade-off, and never removes them: a table quietly missing rows
  looks exactly like a complete one. A k-mer novelty signal was tested, found
  worse than random, and the rejection is recorded so nobody re-tests it.
- **The regressors report prediction intervals.** Split conformal on the
  validation split: ±1.33 kcal/mol for stability at 90% (achieving 93.7%),
  ±38.9 percentage points for solubility, ±0.237 RSA for burial. Coverage
  achieved is printed beside the level asked for because they differ — burial
  undercovers at every level, since clustering the splits by sequence identity
  breaks the exchangeability conformal assumes.

### Added — the supporting workspaces

- **`datasets/`** builds all four datasets from primary sources, clusters by
  sequence identity so near-identical proteins cannot straddle a split, and
  commits a card recording exactly what it produced.
- **`training/`** trains, benchmarks, calibrates, measures abstention and fits
  intervals, and generates each head's card from the measured report.
- **`pipelines/`** holds Nextflow and Snakemake modules. Neither has been run
  against its engine; what has been verified is the behaviour they rely on.
- **`docs/VALIDATION.md`** is written for whoever has to sign this off, and
  includes a section on what has not been checked.

### Changed

- The desktop application is Tauri 2 with a Leptos front end compiled to
  WebAssembly. No Node toolchain, no bundled Python.
- CI builds and tests on Windows, macOS and Linux, audits dependencies, and
  checks the minimum supported Rust version (1.95).
- **The dependency audit passes again.** `cargo deny check licenses` had been
  failing, so the CI audit job was red: three dependencies carry licences the
  allow list did not cover. Two of them, `colored` and `option-ext`, are
  MPL-2.0 and reach the shipped binary through the Hugging Face client, and
  `hf-hub` 1.0 has no feature that drops it. They are now allowed with the
  reason recorded in `deny.toml` and disclosed in the command-line README and
  the release notes, rather than by widening the list quietly.
- **The Dockerfile builds the command-line tool.** The previous one built a
  Python API server from directories the rewrite deleted, so it could not have
  worked. The new one is multi-stage, runs as a non-root user, exposes no port,
  and is built and smoke-tested by CI on every commit because the machine it
  was written on has Docker installed but not running.
- **`MODEL_CARD.md` and `docs/ROADMAP.md` were rewritten.** Both described the
  removed software: the first carried cards for ESMFold, ESM-IF1 and
  ProteinMPNN, and the second listed nineteen phases of it as done. `CITATION.cff`
  likewise still claimed version 0.4.0 and an abstract about structure
  prediction and inverse folding.
- `unsafe` code is forbidden in the three workspaces that ship: the root
  crates, the desktop application and the training tools. The dataset builder
  is a maintainers' tool and is not covered.

### Known limitations

- **`md` has been run against OpenMM 8.6.1, and that run found two defects.**
  It compared the minimised energy against the energy of the file as given,
  rather than against the constrained structure the minimiser actually starts
  from, and so refused a working OpenMM over a 0.11 kJ/mol rise on an
  already-minimised input. And a misspelled force field name came back as exit
  1 asking for a bug report rather than as a bad input. Both are fixed, and
  both are the kind of thing a stand-in interpreter cannot find. This is what
  happened to `dock` one tranche ago, for the same reason.
- **What `md` has been run on is a smoke test, not validation.** Twenty-two
  atoms for four picoseconds, and a 232-atom water box for one. Nothing has
  been compared against a published trajectory, no run is long enough to
  sample anything, and only the Reference and CPU platforms have been
  exercised -- CUDA has not run at all. The thermostat check passed at 269.6 K
  against a 300 K target, which is the documented band working and also a
  demonstration of how little it can say on a small system.
- **The artefacts have now been run, on Linux only.** The released
  `x86_64-unknown-linux-gnu` archive was downloaded, verified against the
  published `SHA256SUMS`, unpacked under Linux and run: all four heads verify
  to the same digests and `opendna selftest` reports 18 passed, 0 failed, 0
  not checked, every pinned value within tolerance. That is the first run of
  any released artefact of this project. The `.dmg`, `.AppImage`, `.deb`,
  `.rpm` and the Windows installers have still never been opened, macOS has
  not been tried, and the Linux run shared this machine's CPU, so it tests the
  operating system and the shipped binary rather than different hardware.
- **An expired Hugging Face token is worse than no token.** The first Linux
  run exited 3 fetching ESM-2, which is a public model: because a lapsed token
  was present, the hub refused the request rather than serving it anonymously.
  A new user with no credentials succeeds where the owner with a stale one
  fails. True of this tag; fixed after it, under Unreleased above.
- **No signed installers.** Operating systems will warn. The release pipeline
  is wired for Windows Authenticode, Apple notarization and a GPG signature
  over the checksums, and uses whichever credentials are present, but none has
  been obtained yet so nothing is signed. The checksum-signing script is
  tested; the two platform paths have never run. See
  [SIGNING.md](SIGNING.md).
- **Concurrent runs through the Hugging Face cache are fixed.** `download_file`
  took a lock and wrote inside the cache even for a file already in it, and on
  Windows the second process was refused the weights. A cached repository is
  now resolved and read directly, which is what the staged path always did;
  three concurrent runs produce byte-identical output. Still single-writer: the
  first download on a machine that has never fetched the model. A cached
  repository is also no longer re-checked against the Hub, so an embedding
  model cannot change under a study.
- **One machine.** Every measurement in the documentation comes from a single
  Windows workstation with an RTX 2000 Ada. Cross-platform numerical agreement
  is untested.
- **`dock` is verified against AutoDock Vina v1.2.7 on one machine, and in CI
  against a stand-in.** The real run is the 1IEP example from Vina's own
  repository: it reaches −13.201 kcal/mol where upstream's committed solution
  for that system reads −13.234, which is the same pose within a stochastic
  search. The same seed reproduces a byte-identical output file and another
  seed does not, so the manifest's claim to reproducibility has been tested
  rather than asserted. Upstream's own solution file parses to the affinities
  it states, and docking a different real ligand over a real output file is
  refused as a stale result. What the real engine has *not* exercised is the
  case where its search finds no pose at all: that path is covered only by the
  stand-in, which is modelled on the warning in Vina's `src/lib/vina.cpp`.
  Everything measured here is one Windows workstation and one version.
- **`dock` is one ligand into a rigid receptor.** No flexible side chains
  (`--flex`), no batch mode over a directory of ligands, and no `ad4` scoring,
  which needs affinity maps `autogrid4` computes first. Nothing scores, clusters
  or re-ranks the poses after Vina writes them.
- **A docking score is not a measurement.** The affinity is Vina's own scoring
  function in kcal/mol. Nothing here compared a pose with an experimental
  structure, and scores from different receptors, boxes or scoring functions
  are not comparable with each other.
- **`design` is checked against the shapes in CI and the numbers locally.**
  Reproducing the reference needs its weights, which are not in the repository,
  so those comparisons are `#[ignore]`d. CI checks the neighbour graph, the
  radial basis, the checkpoint's 118 tensors and 1,660,485 parameters, and
  seven exit-code cases against the compiled binary.
- **`design` takes one chain at a time.** The published model conditions on
  every chain in an assembly, so a binder designed out of its complex ignores
  the interface that shaped it. No position-fixing, residue-biasing or tied
  positions either.
- **No clinical or diagnostic validation of any kind.**
- **Nothing detects out-of-domain input.** The disorder head's confidence
  predicts error, which is not the same thing.

## Everything below this line

The entries below describe a different program: the Python and React
application this release replaced. They are kept because they are the
project's history, not because a feature can be traced from them to anything
here.

## [v0.5.0-rc1] - 2026-04-07

Mega-session release spanning 19 phases from foundation fixes to big-corp compliance.

### Added
- **Phase 0** Fixed multi-rep viewer + wired click-residue popup (Molstar)
- **Phase 1** PyInstaller bundled sidecar + Tauri `externalBin` + per-platform CI build
- **Phase 2** Component Manager (11 ML engines, Altium/Vivado-style UI, install/progress API)
- **Phase 3** Real heavy models: DiffDock, RFdiffusion, Boltz-1, ColabFold, xTB, ANI-2x with graceful fallback
- **Phase 4** PQC auth — ML-KEM-768 + ML-DSA-65 via liboqs, hash-chained tamper-evident audit log
- **Phase 5** Per-user workspaces with AES-256-GCM encryption-at-rest (password-derived key)
- **Phase 6** Priority job queue (interactive/normal/batch) + `WebSocket /v1/ws/jobs/{id}` streaming + GPU pool with warm-model cache
- **Phase 7** Local-first crash reporter with secret redaction, `@retry` decorator, `SelfHealer` background thread
- **Phase 8** Provenance DAG + time machine + `diff_steps` / `blame_residue` / `bisect_regression`
- **Phase 9** Visual workflow editor (React Flow, 10 node types, auto-records to provenance)
- **Phase 10** NCBI/PubMed/Twist/IDT/GenScript/Slack/Teams/Discord/webhooks
- **Phase 11** R SDK + Jupyter magics + Galaxy/Snakemake/Nextflow plugins
- **Phase 12** Lab notebook + Zenodo DOI minting + PNG/SVG figure export + GLTF/OBJ 3D export
- **Phase 13** Real-time co-editing via Yjs CRDT (y-websocket-compatible relay)
- **Phase 14** Academy Levels 4–7, 13 badges, 7 daily-challenge templates, 23-term glossary, SQLite leaderboard with streaks
- **Phase 15** Ollama auto-install + streaming chat + multi-turn session memory
- **Phase 16** CycloneDX 1.5 SBOM, air-gap capability check, GDPR export/erasure, HIPAA checklist
- **Phase 17** Dockerfile, Homebrew formula, Playwright E2E suite, pytest smoke suite (11/11 passing)
- **Phase 18** 7-step onboarding tour, sequence ruler with AA coloring, global drag-and-drop FASTA/PDB, light-theme polish

## [v0.4.10] - 2026-04-07

### Fixed (the actual root cause of all desktop app auto-start issues)
- **Pipe deadlock in Tauri sidecar**: previous code spawned the Python API server with `Stdio::piped()` for stdout/stderr but never read from those pipes. uvicorn's startup output filled the pipe buffer within seconds and the child process froze on `write()` before opening port 8765. Fix: use `Stdio::null()` so the child can never block on parent I/O.
- **Console window popup on Windows**: every Python sidecar spawn produced a black `cmd.exe` window. Fix: added `CREATE_NO_WINDOW = 0x08000000` flag (Windows-specific) via the new `configure_child_command()` helper. Applied to all child process spawns.
- **VERIFIED LOCALLY** with `npx tauri build`: built `opendna-desktop.exe`, killed all running Python processes, launched the desktop app, watched logs say `Sidecar startup: Started API server`, and confirmed `curl http://127.0.0.1:8765/health` returned 200 OK with no manual intervention.

## [v0.4.9] - 2026-04-07

### Added
- **BackendStatus banner is now Tauri-aware**: detects whether running in the desktop shell or browser dev mode
- **Auto-invoke `start_api_server` in Tauri mode**: even on older installers without the `.setup()` hook, the banner will trigger sidecar startup from the UI
- **Diagnostic info in banner**: shows detected Python interpreters and which ones have opendna installed
- **"Start backend" button**: manual retry from inside the app
- **Tauri invoke wrapper** that handles both old and new `__TAURI__` APIs

## [v0.4.8] - 2026-04-07

### Fixed
- **`python -m opendna.api.server`** now defaults to `127.0.0.1:8765` (was `0.0.0.0:8000`)
- **Server `__main__` accepts CLI args** `--port N` and `--host H` plus `OPENDNA_PORT` / `OPENDNA_HOST` env vars
- **Tauri sidecar scans Windows Python install paths**: `%USERPROFILE%\AppData\Roaming\Python\Python3xx\Scripts`, `AppData\Local\Programs\Python\`, `C:\Python{ver}`, `C:\Program Files\Python{ver}` — finds Python even when not on PATH
- **Sidecar verifies opendna is importable** in each Python before trying to launch
- **Sidecar tries 3 invocation styles** in order: `python -m opendna.api.server`, `python -m opendna.cli.main serve`, and inline `python -c "..."`

## [v0.4.7] - 2026-04-07

### Fixed
- **PowerShell-friendly setup commands** in BackendStatus banner — Windows PowerShell <7 doesn't support `&&`, so the banner now shows the install and serve commands on separate lines with a hint

## [v0.4.6] - 2026-04-07

### Added
- **Tauri auto-start hook**: `.setup()` hook spawns `try_auto_start()` on a background thread when the desktop app launches, so the Python API sidecar runs without manual intervention
- **`.on_window_event()` handler**: cleanly stops the sidecar when the main window closes (no orphaned processes)
- **Multiple Python interpreter candidates**: tries `python`, `python3`, `py`
- **`check_opendna_installed()` Tauri command** for diagnostics
- **`BackendStatus` React component**: pings `/v1/hardware` to detect backend availability, shows a banner with setup instructions, auto-retries every 10 seconds
- **`ErrorBoundary` component** wrapping the App in `main.tsx`

## [v0.4.5] - 2026-04-06

### Changed
- **Merged Tauri desktop builds into `release.yml`** as a single unified release. Previously had two separate releases per version (`v0.4.4` for Python/UI, `v0.4.4-desktop` for installers) which was confusing.
- New job graph: `python-package` + `ui-bundle` + `desktop-build` (matrix mac/linux/windows) → `github-release` waits for all 5 and creates ONE release with all artifacts.
- Calls `npx tauri build` directly instead of `tauri-action` to avoid the side-effect of creating its own release.
- Massively expanded release notes with download table for all 7 desktop installer formats, 3 install paths, full feature list, per-OS unsigned-build workarounds.
- Deleted `tauri-build.yml` (functionality merged into `release.yml`).

## [v0.4.4] - 2026-04-07

### Fixed
- **Tauri build job permissions**: added `permissions: contents: write` to `build-desktop` job in `tauri-build.yml`. The job was successfully compiling all installers but failing at the very last step (release creation) with `Resource not accessible by integration`.

## [v0.4.3] - 2026-04-07

### Fixed
- **Missing `tauri` npm script**: tauri-action runs `npm run tauri build` but `ui/package.json` had no `tauri` script. Added `tauri`, `tauri:dev`, `tauri:build` to scripts.

### Changed
- **Massively expanded release notes** for both Python and desktop releases with complete download tables, install paths, security workarounds, feature lists, citation blocks, and support actions.

## [v0.4.2] - 2026-04-07

### Fixed
- **Molstar API misuse** in multi-rep viewer toggle: `updateRepresentationsTheme()` only accepts `color` and `size` keys, not `type`. Switched to using preset selection via `addRepresentation()` for surface/spacefill modes.

## [v0.4.1] - 2026-04-07

### Fixed
- **`pyproject.toml` heavy dependencies**: split `torch`, `transformers`, `fair-esm`, `biotite`, `torch-geometric` into optional `[ml]` extra. Core install is now lightweight.
- **`python -m opendna` lazy loading**: replaced eager imports with `__getattr__` so just importing the package doesn't pull in torch.
- **CI workflows**: removed reference to non-existent `[test-light]` extra, removed signing key requirements that weren't set as secrets, made `--strict` mkdocs build less aggressive.
- **Workspace conflict**: added `exclude = ["ui/src-tauri"]` so the Tauri Cargo project can build standalone.
- **`mkdocs.yml`**: added `docs_dir: docs` and created `docs/index.md` (was pointing to `README.md` outside `docs_dir`).

## [v0.4.0] - 2026-04-06

### Added
- **Tauri desktop app**: full `tauri.conf.json` + `src-tauri/Cargo.toml` with shell/dialog/fs/process/log plugins, Python sidecar manager
- **Cross-platform CI matrix** for desktop installers (Win/Mac/Linux)
- **Real OpenMM with explicit TIP3P solvent** in `engines/dynamics.py` — AMBER14 force field, energy minimization, NVT equilibration, production MD with RMSD/RMSF/Rg trajectories
- **Real DiffDock integration** in `engines/docking.py` (tries `diffdock_pp`, official `diffdock`, and pip-installable variants)
- **Boltz multimer prediction** in `engines/multimer.py` (NEW) — falls back to per-chain ESMFold + spatial separation
- **Self-benchmarking framework** in `benchmarks/runner.py` — compares OpenDNA against AlphaFold DB references with RMSD, TM-score proxy, pLDDT
- **Multi-representation viewer toggle**: cartoon, ball-and-stick, spacefill, surface
- **bioRxiv-ready preprint** in `paper/preprint.md` (~3300 words, 11 references)
- **`MODEL_CARD.md`** following Mitchell et al. framework for ESMFold, ESM-IF1, ESM-2
- **`paper/BENCHMARKS.md`** with reproducibility methodology

## [v0.2.1] - 2026-04-06

### Fixed
- Imported sequences (UniProt) now properly populate the sidebar textarea
- Academy "Amino Acid Match" game no longer reshuffles between clicks (memoization)
- pLDDT coloring now uses proper AlphaFold-style theme via B-factor scaling
- Warn before folding proteins >250 residues on CPU (memory and time concerns)
- Score recommendation message no longer says "run prediction" when one is loaded

### Added — 8 new sequence and structure analyses

- **Hydrogen bond detection** — finds N-H...O / O-H...N pairs in structures
- **Salt bridge detection** — finds positively-negatively charged side chain pairs
- **Disulfide bond detection** — finds Cys-Cys covalent bonds
- **Transmembrane prediction** (TMHMM-like) — sliding window hydrophobicity
- **Signal peptide detection** (SignalP-like) — N-terminal n/h/c region scoring
- **Aggregation prediction** (TANGO-like) — aggregation-prone regions with risk levels
- **Phosphorylation site prediction** — kinase consensus motif matching (PKA, PKC, CK2, CDK, GSK3, MAPK)
- **N/O-glycosylation site prediction** — sequon scanning
- **Mutation stability prediction (ΔΔG)** — heuristic estimate
- **Pairwise sequence alignment** — Needleman-Wunsch with BLOSUM62

### Added — API endpoints
- `POST /v1/align` — pairwise sequence alignment
- `POST /v1/predict_ddg` — mutation effect prediction
- `/v1/analyze` now includes all 8 new analyses in the response

### Documentation
- Massively expanded documentation in `docs/`:
  - `README.md` (rewritten)
  - `GETTING_STARTED.md` (new)
  - `USER_GUIDE.md` (new)
  - `API_REFERENCE.md` (new)
  - `ARCHITECTURE.md` (new)
  - `SCIENCE.md` (new — explains every algorithm)
  - `TUTORIALS.md` (new — 10 walkthroughs)
  - `COOKBOOK.md` (new — 20 recipes)
  - `FAQ.md` (new)
  - `TROUBLESHOOTING.md` (new)
  - `DEVELOPER.md` (new)
  - `ROADMAP.md` (new)
  - `CHANGELOG.md` (this file)

### UI improvements
- Analysis Panel now shows: Transmembrane, Signal Peptide, Aggregation, PTM sites, and Bond Network sections
- Sidebar Tools tab textarea is bound to shared `currentSequence` state
- Sidebar shows residue count next to "Protein Sequence" label

---

## [v0.2.0-beta] - 2026-04-06

### Added — 9 new backend engines/modules
- **`analysis.py`** — Schrödinger QikProp-equivalent suite
  - Molecular weight, isoelectric point, GRAVY hydropathy
  - Aromaticity, instability index, aliphatic index
  - Charge at pH 7, extinction coefficients
  - N-terminal half-life prediction
  - Lipinski's Rule of Five
  - Kyte-Doolittle hydropathy profile
  - Secondary structure assignment
  - Ramachandran phi/psi computation
  - Radius of gyration, SASA estimate
  - Binding pocket detection
  - Kabsch RMSD for structure comparison
- **`iterative.py`** — Automated optimization loop (fold→design→fold→keep best)
- **`disorder.py`** — Intrinsic disorder prediction (IUPred-like)
- **`dynamics.py`** — OpenMM molecular dynamics wrapper with heuristic fallback
- **`docking.py`** — Ligand docking with virtual screening (DiffDock-ready interface)
- **`explain.py`** — AI-powered protein explanation via Ollama with rich fallback
- **`data/sources.py`** — UniProt, PDB, AlphaFold DB import + 15 famous proteins
- **`data/synthesis.py`** — Synthesis cost estimator (Twist/IDT/GenScript) + carbon footprint
- **`storage/projects.py`** — Project workspace save/load with provenance

### Added — API endpoints
- `/v1/iterative_design`
- `/v1/analyze` (full Schrödinger-equivalent suite)
- `/v1/explain`
- `/v1/compare` (RMSD between two structures)
- `/v1/dock`
- `/v1/screen` (virtual screening)
- `/v1/md` (molecular dynamics)
- `/v1/fetch_uniprot`
- `/v1/fetch_pdb`
- `/v1/famous_proteins`
- `/v1/cost`
- `/v1/projects/save`
- `/v1/projects/load`
- `GET /v1/projects`
- `DELETE /v1/projects/{name}`

### Added — Frontend
- **Command Palette** (Cmd+K) with fuzzy search across all actions
- **Toast notification system**
- **Keyboard shortcuts** hook (F=fold, S=score, A=analyze, Esc=close, Cmd+S=save)
- **Comprehensive Analysis Panel** with:
  - Properties grid, Lipinski badge, hydropathy SVG plot
  - Disorder score plot, AA composition bars
  - Secondary structure ribbon, Ramachandran scatter plot
  - Binding pocket list
- **Dashboard** with hardware info, job stats, project list
- **Protein Academy** with Level 1-3 (Match game, Quiz, Sequence Reader)
- **XP system** + gamification badges
- **Iterative Design Panel** with optimization history chart
- **3-tab Sidebar** (Tools / Structures / Import)
- **Famous proteins** quick-access buttons
- **Cost & carbon estimate** overlay
- **AI explanation overlay**
- **Result caching** (instant re-fold of cached sequences)

### Changed
- Version badge: v0.2.0-beta
- Better dark theme palette
- Persistent header buttons for Dashboard, Academy, Save PDB

---

## [v0.1.0-alpha] - 2026-04-06

### Added — Initial release
- **Rust core** (data models, PDB/FASTA parsing, version control, SQLite storage)
- **Hardware abstraction layer** (CUDA / Metal / CPU detection, model tier selection)
- **Python ML layer** with ESMFold (folding) and ESM-IF1 (inverse folding / design)
- **Composite scoring engine** (stability, solubility, immunogenicity, developability)
- **FastAPI server** with background job queue
- **Tauri + React desktop UI** with Molstar 3D viewer
- **Mutation playground** with auto-refold
- **Side-by-side structure comparison**
- **Natural language chat** (Ollama support with deterministic fallback parser)

### Tested
- End-to-end on ubiquitin: fold → mutate K48R → design 10 alternatives via ESM-IF1 → fold a candidate → compare structures
