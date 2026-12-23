"""Score the burial head against the sets NetSurfP reports on.

    python scripts/bench_burial.py inspect   CB513_HHblits.npz
    python scripts/bench_burial.py prepare   CB513_HHblits.npz outdir/
    python scripts/bench_burial.py score     outdir/reference.csv predictions.csv
    python scripts/bench_burial.py coverage  outdir/reference.csv predictions.csv \
                                             models/burial.metadata.json
    python scripts/bench_burial.py check-layout CB513_HHblits.npz
    python scripts/bench_burial.py baseline     CB513_HHblits.npz
    python scripts/bench_burial.py self-test

`prepare` turns one of the NetSurfP-2.0 test archives into a FASTA to predict
on and a reference table of their own accessibility values. `score` compares a
`predict --task burial --format csv` run against that reference. Nothing here
downloads anything and nothing is vendored into this repository: the archive
is fetched by hand from DTU, and only numbers come back.

Like `validate_caid.py` this is deliberately Python and deliberately shares no
code with the Rust that produces the predictions. A checker written in the same
language against the same types mostly checks that the code equals itself.

# Why their accessibility and not ours

Because the published figures cannot be reproduced any other way. The
NetSurfP-3.0 paper states the metric -- "For relative surface accessibility
(RSA), we calculated the Pearson correlation coefficient (PCC)" -- and its
Table 2 gives the values this script prints alongside. It does **not** state
which table of per-residue maximum accessible area normalises the ground
truth, which program computed the absolute areas, or whether they were
computed on the isolated chain or in a complex. Those three choices move an
RSA number, so a ground truth recomputed here could not be told apart from a
worse model.

Scoring against the accessibility values in their own archive sidesteps all
three: whatever conventions they used are baked into the reference, so the
comparison is like for like. The cost is that the reference is not
independently derived, which is why `--recomputed` exists, below.

# The second number, and why the gap between them is the real result

This project computes accessibility from coordinates with its own DSSP, over
the whole chain, normalised by the theoretical maxima of Tien et al. (2013).
Passing `--recomputed <csv>` scores against that instead, over the same
targets. Neither number alone says much. The difference between them measures
how much of a published comparison is convention rather than skill, and that
is the figure worth reporting, because nobody else reports it.

# What this script will not do

Guess. The feature indices below come from the dataset description on DTU's
NetSurfP-2.0 page and have not been checked against an actual archive, because
none was downloaded when this was written. Every assumption is asserted at
runtime and the script refuses rather than returning a number it cannot stand
behind. Run `inspect` first; if the layout differs, the indices are flags.
"""

import csv
import sys
from collections import Counter

import numpy as np

# Feature columns of the NetSurfP-2.0 archives. The dataset description on
# https://services.healthtech.dtu.dk/services/NetSurfP-2.0/ gives 52 and 55;
# the rest were read out of CB513_HHblits.npz (513 targets, 874 x 68) and are
# asserted at runtime rather than trusted.
VALID_INDEX = 50     # 1 for a real position, 0 for padding. Authoritative.
MASK_INDEX = 52      # 1 for a position their evaluation counts.
ASA_INDEX = 53       # absolute accessible area, square angstroms.
RSA_INDEX = 55       # relative accessibility: ASA / max, clipped at 1.0.
MAXASA_INDEX = 67    # the per-residue maximum that normalises it.
ONEHOT = slice(0, 20)

# The one-hot alphabet. A position inside the sequence with no bit set is a
# non-standard residue, not padding: CB513 has those, and they become 'X'.
ALPHABET = "ACDEFGHIKLMNPQRSTVWY"
UNKNOWN = "X"

# Maximum accessible area per residue (Tien et al. 2013, theoretical), as in
# `crates/opendna-analysis/src/sasa.rs`. Kept here so the two can be compared
# without sharing code.
TIEN_THEORETICAL = {
    "A": 129.0, "C": 167.0, "D": 193.0, "E": 223.0, "F": 240.0,
    "G": 104.0, "H": 224.0, "I": 197.0, "K": 236.0, "L": 201.0,
    "M": 224.0, "N": 195.0, "P": 159.0, "Q": 225.0, "R": 274.0,
    "S": 155.0, "T": 172.0, "V": 174.0, "W": 285.0, "Y": 263.0,
}

# NetSurfP's own Table 2 (Hoie et al., NAR 2022), RSA as Pearson. Printed
# beside our number so the comparison is on the page rather than in a memory.
PUBLISHED = {
    "CB513": {"NetSurfP-2.0": 0.791, "NetSurfP-3.0": 0.793},
    "TS115": {"NetSurfP-2.0": 0.771, "NetSurfP-3.0": 0.776},
    "CASP12": {"NetSurfP-2.0": 0.728, "NetSurfP-3.0": 0.707},
    "CASP14_FM": {"NetSurfP-3.0": 0.599},
}


def pearson(x, y):
    """Pearson correlation, which is what NetSurfP reports."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    xc, yc = x - x.mean(), y - y.mean()
    denominator = np.sqrt((xc * xc).sum() * (yc * yc).sum())
    if denominator == 0:
        raise ValueError("a constant input has no correlation; refusing to report 0.0 as one")
    return float((xc * yc).sum() / denominator)


def _ranks(values):
    """Ranks with ties averaged, so Spearman matches the usual definition."""
    values = np.asarray(values, dtype=float)
    order = values.argsort(kind="stable")
    ranks = np.empty(len(values), dtype=float)
    ranks[order] = np.arange(len(values), dtype=float)
    # Average within each run of equal values.
    sorted_values = values[order]
    start = 0
    for index in range(1, len(values) + 1):
        if index == len(values) or sorted_values[index] != sorted_values[start]:
            ranks[order[start:index]] = (start + index - 1) / 2.0
            start = index
    return ranks


def spearman(x, y):
    """Spearman correlation, which is what this project's model cards report."""
    return pearson(_ranks(x), _ranks(y))


def inspect(path):
    """Print what is actually in an archive, before trusting any index."""
    with np.load(path, allow_pickle=True) as archive:
        print(f"{path}\n  keys: {list(archive.keys())}")
        for key in archive:
            value = archive[key]
            print(f"  {key}: shape={value.shape} dtype={value.dtype}")
            if value.ndim == 3:
                print(f"    features: {value.shape[2]}; "
                      f"rsa index {RSA_INDEX} and mask index {MASK_INDEX} must be below that")
    return 0


def _features_and_ids(archive):
    """The (N, L, F) feature block and the per-target identifiers."""
    ids = next((archive[k] for k in ("pdbids", "ids", "names") if k in archive), None)
    if ids is None:
        raise SystemExit(f"no identifier array among {list(archive.keys())}; pass --ids-key")
    block = next((archive[k] for k in archive if archive[k].ndim == 3), None)
    if block is None:
        raise SystemExit("no 3-dimensional feature array in the archive")
    if len(ids) != block.shape[0]:
        raise SystemExit(f"{len(ids)} identifiers against {block.shape[0]} targets")
    return block, [str(i) for i in np.asarray(ids).ravel()]


def load(path, rsa_index=RSA_INDEX, mask_index=MASK_INDEX, convention=None):
    """Targets as (identifier, sequence, rsa, mask), padding removed.

    `convention="tien"` renormalises their absolute areas by the Tien et al.
    theoretical maxima instead of theirs, which isolates the effect of the
    convention alone: same areas, same chain, same program, different divisor.
    """
    with np.load(path, allow_pickle=True) as archive:
        block, ids = _features_and_ids(archive)
    needed = max(rsa_index, mask_index, VALID_INDEX, ASA_INDEX, MAXASA_INDEX)
    if block.shape[2] <= needed:
        raise SystemExit(
            f"the archive has {block.shape[2]} features, so index {needed} does not "
            f"exist; run `inspect` and pass the right ones"
        )
    # Whether the evaluation mask means anything is a property of the archive,
    # not of one target. CB513 carries a real mask and two of its 513 targets
    # are masked out entirely; treating those as "no mask, so score it all"
    # would put 350 residues back that NetSurfP excluded. A set that carries no
    # mask at all is a different case, and only then is everything scored.
    masked = bool((block[:, :, mask_index] > 0).any())
    # CB513 is 513 regions over 434 proteins, so an identifier can appear up to
    # four times. The prediction CSV is keyed by name, so a repeat would collide
    # and the two regions would be indistinguishable. Repeats get an occurrence
    # suffix; identifiers that appear once are left alone.
    totals = Counter(ids)
    seen_so_far = Counter()
    unique = []
    for identifier in ids:
        seen_so_far[identifier] += 1
        unique.append(
            f"{identifier}#{seen_so_far[identifier]}" if totals[identifier] > 1 else identifier
        )
    targets, dropped = [], []
    for name, rows in zip(unique, block):
        valid = np.asarray(rows[:, VALID_INDEX], dtype=float)
        if not np.all(np.isin(np.round(valid, 6), (0.0, 1.0))):
            raise SystemExit(f"{name}: column {VALID_INDEX} is not a 0/1 mask")
        length = int(valid.sum())
        if length == 0:
            raise SystemExit(f"{name}: no valid positions")
        if not np.all(valid[:length] > 0):
            raise SystemExit(
                f"{name}: valid positions are not a prefix, so the padding is not trailing"
            )
        onehot = rows[:length, ONEHOT]
        hits = onehot.sum(axis=1)
        if not np.all(np.isin(np.round(hits, 6), (0.0, 1.0))):
            raise SystemExit(f"{name}: the one-hot block is not at {ONEHOT}; run `inspect`")
        sequence = "".join(
            UNKNOWN if hit == 0 else ALPHABET[i]
            for hit, i in zip(hits, onehot.argmax(axis=1))
        )
        mask = np.asarray(rows[:length, mask_index], dtype=float)
        if not np.all(np.isin(np.round(mask, 6), (0.0, 1.0))):
            raise SystemExit(f"{name}: the mask at index {mask_index} is not 0/1")
        if not masked:
            mask = np.ones_like(mask)

        if convention == "tien":
            asa = np.asarray(rows[:length, ASA_INDEX], dtype=float)
            maxima = np.array(
                [TIEN_THEORETICAL.get(aa, np.nan) for aa in sequence], dtype=float
            )
            with np.errstate(invalid="ignore", divide="ignore"):
                rsa = np.clip(asa / maxima, 0.0, 1.0)
            # A non-standard residue has no maximum, so it cannot be scored.
            mask = np.where(np.isnan(maxima), 0.0, mask)
            rsa = np.nan_to_num(rsa, nan=0.0)
        elif convention is None:
            rsa = np.asarray(rows[:length, rsa_index], dtype=float)
        else:
            raise SystemExit(f"unknown convention {convention!r}; use 'tien' or omit it")

        scored = mask > 0
        if scored.sum() == 0:
            dropped.append(name)
            continue
        low, high = float(rsa[scored].min()), float(rsa[scored].max())
        if low < -0.01 or high > 1.5:
            raise SystemExit(
                f"{name}: accessibility spans {low:.3f}..{high:.3f}, which is not a relative "
                f"scale; index {rsa_index} is probably not RSA"
            )
        targets.append((name, sequence, rsa, mask))
    if dropped:
        print(f"excluded by the evaluation mask: {len(dropped)} targets ({', '.join(dropped[:4])})")
    if not targets:
        raise SystemExit("every target was masked out; check --mask-index")
    return targets


def prepare(path, outdir, rsa_index=RSA_INDEX, mask_index=MASK_INDEX, convention=None):
    """Write the FASTA to predict on and the reference to score against."""
    import os

    targets = load(path, rsa_index, mask_index, convention)
    os.makedirs(outdir, exist_ok=True)
    suffix = f"_{convention}" if convention else ""
    fasta = os.path.join(outdir, "targets.fasta")
    reference = os.path.join(outdir, f"reference{suffix}.csv")
    with open(fasta, "w", encoding="utf-8", newline="\n") as handle:
        for name, sequence, _, _ in targets:
            handle.write(f">{name}\n{sequence}\n")
    with open(reference, "w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["name", "position", "residue", "rsa", "evaluate"])
        for name, sequence, rsa, mask in targets:
            for index, residue in enumerate(sequence):
                writer.writerow(
                    [name, index + 1, residue, f"{rsa[index]:.6f}", int(mask[index])]
                )
    evaluated = sum(int(m.sum()) for _, _, _, m in targets)
    convention_note = (
        " (renormalised by Tien et al. theoretical maxima)" if convention else " (their own values)"
    )
    print(f"{len(targets)} targets, {evaluated} residues to evaluate{convention_note}")
    print(f"  {fasta}\n  {reference}")
    print("\nnext:\n  opendna predict --task burial --format csv "
          f"--input {fasta} > predictions.csv")
    return 0


def read_predictions(path, column="accessibility"):
    """A `--format csv` burial run, keyed by (name, position)."""
    values, seen = {}, set()
    with open(path, encoding="utf-8") as handle:
        rows = (line for line in handle if not line.startswith("#"))
        for row in csv.DictReader(rows):
            if column not in row:
                raise SystemExit(f"{path} has no {column} column; columns are {list(row)}")
            key = (row["name"], int(row["position"]))
            if key in seen:
                raise SystemExit(f"{path} repeats {key}")
            seen.add(key)
            values[key] = (float(row[column]), row.get("residue", ""))
    if not values:
        raise SystemExit(f"{path} has no rows")
    return values


def read_reference(path):
    """The table `prepare` wrote, or a recomputed one in the same shape."""
    reference = {}
    with open(path, encoding="utf-8") as handle:
        rows = (line for line in handle if not line.startswith("#"))
        for row in csv.DictReader(rows):
            key = (row["name"], int(row["position"]))
            evaluate = int(row.get("evaluate", 1))
            reference[key] = (float(row["rsa"]), row.get("residue", ""), evaluate)
    if not reference:
        raise SystemExit(f"{path} has no rows")
    return reference


def score(reference_path, predictions_path, label=None):
    """Report Pearson and Spearman, pooled and per target."""
    reference, predictions = read_reference(reference_path), read_predictions(predictions_path)
    missing = [k for k in reference if reference[k][2] and k not in predictions]
    if missing:
        raise SystemExit(
            f"{len(missing)} evaluated residues have no prediction, first {missing[:3]}; "
            "scoring a subset would not be comparable to a published figure"
        )
    truth, predicted, per_target = [], [], {}
    for key, (rsa, residue, evaluate) in reference.items():
        if not evaluate or key not in predictions:
            continue
        value, predicted_residue = predictions[key]
        if residue and predicted_residue and residue != predicted_residue:
            raise SystemExit(
                f"{key}: reference says {residue}, prediction says {predicted_residue}; "
                "the two are not aligned and any correlation would be meaningless"
            )
        truth.append(rsa)
        predicted.append(value)
        per_target.setdefault(key[0], ([], []))
        per_target[key[0]][0].append(rsa)
        per_target[key[0]][1].append(value)

    if len(truth) < 2:
        raise SystemExit("fewer than two evaluated residues; nothing to correlate")

    print(f"residues scored: {len(truth)} over {len(per_target)} targets")
    print(f"\npooled over all residues")
    print(f"  Pearson  {pearson(truth, predicted):.4f}   <- the metric NetSurfP reports")
    print(f"  Spearman {spearman(truth, predicted):.4f}   <- the metric this project's cards report")

    usable = [(pearson(t, p), name) for name, (t, p) in per_target.items()
              if len(t) > 1 and len(set(t)) > 1 and len(set(p)) > 1]
    if usable:
        values = np.array([v for v, _ in usable])
        print(f"\nper target, then averaged ({len(usable)} of {len(per_target)} usable)")
        print(f"  Pearson  {values.mean():.4f}  median {np.median(values):.4f}")
        worst = sorted(usable)[:3]
        print("  worst: " + ", ".join(f"{name} {value:.3f}" for value, name in worst))

    print("\nThe paper does not say whether its figure is pooled or averaged per target, so both\n"
          "are here. Compare like with like before claiming a standing.")

    if label and label in PUBLISHED:
        print(f"\npublished for {label} (Hoie et al., NAR 2022, Table 2; Pearson):")
        for method, value in PUBLISHED[label].items():
            print(f"  {method}: {value}")
        print("Those were computed on their ground truth with conventions the paper does not\n"
              "state. Read any difference as a comparison of pipelines, not only of models.")
    return 0


def self_test():
    """Check the arithmetic, since the benchmark itself cannot be run here yet."""
    # Pearson and Spearman against values worked out by hand.
    x, y = [1.0, 2.0, 3.0, 4.0], [2.0, 4.0, 6.0, 8.0]
    assert abs(pearson(x, y) - 1.0) < 1e-12, pearson(x, y)
    assert abs(pearson(x, list(reversed(y))) + 1.0) < 1e-12
    # Monotone but not linear: Spearman 1, Pearson less.
    x, y = [1.0, 2.0, 3.0, 4.0], [1.0, 2.0, 4.0, 100.0]
    assert abs(spearman(x, y) - 1.0) < 1e-12, spearman(x, y)
    assert pearson(x, y) < 0.95, pearson(x, y)
    # Ties average rather than break arbitrarily.
    assert list(_ranks([5.0, 5.0, 1.0])) == [1.5, 1.5, 0.0]
    # A constant input refuses instead of reporting a correlation.
    try:
        pearson([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])
    except ValueError:
        pass
    else:
        raise AssertionError("a constant input must refuse")
    # Against numpy's own implementation, on random data.
    rng = np.random.default_rng(0)
    a, b = rng.normal(size=500), rng.normal(size=500)
    assert abs(pearson(a, b) - np.corrcoef(a, b)[0, 1]) < 1e-12
    print("arithmetic agrees with numpy and with the hand-worked cases")
    return 0


def check_layout(path):
    """Assert, against a real archive, the facts the column indices rest on."""
    with np.load(path, allow_pickle=True) as archive:
        block, ids = _features_and_ids(archive)
    valid = block[:, :, VALID_INDEX] > 0
    print(f"{len(ids)} targets, {int(valid.sum())} valid residues, {block.shape[2]} features")

    for index, name in ((VALID_INDEX, "valid"), (MASK_INDEX, "evaluation")):
        column = block[:, :, index]
        assert np.all(np.isin(np.round(column, 6), (0.0, 1.0))), f"column {index} is not 0/1"
        print(f"  column {index} ({name} mask): 0/1, {int(column.sum())} set")

    # Padding is trailing, never interior.
    for row, name in zip(valid, ids):
        length = int(row.sum())
        assert np.all(row[:length]), f"{name}: valid positions are not a prefix"

    # RSA is the absolute area over the archive's own maximum, clipped at 1.
    asa, rsa, mx = (block[:, :, i][valid] for i in (ASA_INDEX, RSA_INDEX, MAXASA_INDEX))
    usable = mx > 0
    ratio = asa[usable] / mx[usable]
    over = ratio > 1.0
    assert np.allclose(ratio[~over], rsa[usable][~over], atol=1e-9), "RSA is not ASA/max"
    assert np.all(np.abs(rsa[usable][over] - 1.0) < 1e-9), "RSA over the cap is not exactly 1"
    print(f"  RSA == clip(ASA / column {MAXASA_INDEX}, 1.0), exactly; "
          f"{int(over.sum())} residues sit at the cap")

    # Their maxima: one value per residue type, and not this project's table.
    onehot = block[:, :, ONEHOT]
    has_residue = onehot.sum(axis=2) > 0
    theirs, ratios = {}, []
    for index, aa in enumerate(ALPHABET):
        selected = valid & has_residue & (onehot[:, :, index] > 0)
        distinct = np.unique(np.round(block[:, :, MAXASA_INDEX][selected], 4))
        assert len(distinct) == 1, f"{aa}: {len(distinct)} distinct maxima, expected 1"
        theirs[aa] = float(distinct[0])
        ratios.append(theirs[aa] / TIEN_THEORETICAL[aa])
    ratios = np.array(ratios)
    assert not np.allclose(ratios, 1.0), "their maxima equal Tien theoretical after all"
    print(f"  their maxima are not Tien theoretical: ratio {ratios.min():.3f}..{ratios.max():.3f}, "
          f"mean {ratios.mean():.3f}")
    print("\nso a figure computed against a recomputed ground truth is not comparable to theirs")
    return 0


# Kyte & Doolittle (1982) hydropathy, in ALPHABET order. Used only by the
# `baseline` command, as a model with no training and nothing to overfit.
KYTE_DOOLITTLE = {
    "A": 1.8, "C": 2.5, "D": -3.5, "E": -3.5, "F": 2.8, "G": -0.4, "H": -3.2,
    "I": 4.5, "K": -3.9, "L": 3.8, "M": 1.9, "N": -3.5, "P": -1.6, "Q": -3.5,
    "R": -4.5, "S": -0.8, "T": -0.7, "V": 4.2, "W": -0.9, "Y": -1.3,
}
PROFILE = slice(20, 40)   # HHblits amino-acid frequencies; sum to 1 per position.
DEPTH = slice(47, 50)     # the profile's own diversity columns.


def baseline(path):
    """Score hydrophobicity against accessibility, from sequence and from profile.

    The point is a model with no parameters and no training. If a set is harder
    for this, it is harder intrinsically rather than for want of capacity, and
    the lift of a real head over this number is what that head actually adds.

    Both arms are the same function. Only the input differs: the single residue,
    or the alignment's distribution over residues at that position. So any gap
    between them is the representation and nothing else.
    """
    with np.load(path, allow_pickle=True) as archive:
        block, _ = _features_and_ids(archive)
    valid = block[:, :, VALID_INDEX] > 0
    evaluated = (block[:, :, MASK_INDEX] > 0) & valid
    selected = evaluated if evaluated.any() else valid

    profile = block[:, :, PROFILE][selected]
    totals = profile.sum(axis=1)
    if not np.allclose(totals, 1.0, atol=1e-3):
        raise SystemExit(
            f"the block at {PROFILE} sums to {totals.min():.3f}..{totals.max():.3f}, "
            "not 1, so it is not an amino-acid frequency profile"
        )
    scale = np.array([KYTE_DOOLITTLE[a] for a in ALPHABET], dtype=float)
    rsa = np.asarray(block[:, :, RSA_INDEX][selected], dtype=float)
    from_sequence = pearson(block[:, :, ONEHOT][selected] @ scale, rsa)
    from_profile = pearson(profile @ scale, rsa)
    depth = block[:, :, DEPTH][selected].mean(axis=0)

    print(f"{int(selected.sum())} residues")
    print(f"  from the single sequence  {from_sequence:+.4f}")
    print(f"  from the profile          {from_profile:+.4f}")
    print(f"  the profile's gain        {abs(from_profile) - abs(from_sequence):+.4f}")
    print(f"  alignment depth           {np.round(depth, 4)}")
    print("\nNegative because hydrophobic residues bury. Compare the gain across sets:\n"
          "if profiles were what a single-sequence head is missing, it would grow on the\n"
          "sets with fewer homologues. Measured across CB513, TS115 and CASP12 it shrinks.")
    return 0


def coverage(reference_path, predictions_path, metadata_path):
    """Do the published prediction intervals hold on a set from outside?

    The head ships split-conformal intervals whose coverage was measured on a
    held-out split drawn from the same pool as its training data. Nobody has
    checked them against a set from elsewhere. Someone acting on a +/- band is
    relying on exactly this number, so it is worth knowing before they do.
    """
    import json

    metadata = json.load(open(metadata_path, encoding="utf-8"))
    intervals = metadata.get("intervals")
    if not intervals:
        raise SystemExit(f"{metadata_path} records no intervals")
    levels = intervals["levels"]

    reference, predictions = read_reference(reference_path), read_predictions(predictions_path)
    errors = []
    for key, (rsa, _, evaluate) in reference.items():
        if evaluate and key in predictions:
            errors.append(abs(rsa - predictions[key][0]))
    if not errors:
        raise SystemExit("no residues in common between the reference and the predictions")
    errors = np.sort(np.asarray(errors, dtype=float))

    print(f"{len(errors)} residues")
    print(f"  MAE {errors.mean():.4f}, against {intervals['held_out_mae']:.4f} held out "
          f"({100 * (errors.mean() / intervals['held_out_mae'] - 1):+.0f}%)")
    print(f"\n  {'nominal':>8} {'half-width':>11} {'held out':>9} {'here':>7} "
          f"{'width for nominal':>18}")
    for level in levels:
        nominal, half = level["nominal"], level["half_width"]
        achieved = float((errors <= half).mean())
        needed = float(np.quantile(errors, nominal))
        print(f"  {nominal:8.2f} {half:11.4f} {level['achieved']:9.3f} {achieved:7.3f} "
              f"{needed:18.4f}")
    print("\nThe last column is the half-width this set would have needed. A band quoted at\n"
          "one coverage and delivering another is worse than no band, because it is acted on.")
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    command, rest = argv[1], argv[2:]
    flags = {}
    positional = []
    index = 0
    while index < len(rest):
        if rest[index].startswith("--"):
            flags[rest[index][2:]] = rest[index + 1] if index + 1 < len(rest) else ""
            index += 2
        else:
            positional.append(rest[index])
            index += 1
    rsa_index = int(flags.get("rsa-index", RSA_INDEX))
    mask_index = int(flags.get("mask-index", MASK_INDEX))

    if command == "self-test":
        return self_test()
    if command == "check-layout" and positional:
        return check_layout(positional[0])
    if command == "baseline" and positional:
        return baseline(positional[0])
    if command == "coverage" and len(positional) >= 3:
        return coverage(positional[0], positional[1], positional[2])
    if command == "inspect" and positional:
        return inspect(positional[0])
    if command == "prepare" and len(positional) >= 2:
        return prepare(
            positional[0], positional[1], rsa_index, mask_index, flags.get("convention")
        )
    if command == "score" and len(positional) >= 2:
        return score(positional[0], positional[1], flags.get("set"))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
