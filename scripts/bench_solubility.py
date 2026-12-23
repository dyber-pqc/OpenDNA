"""Score the solubility head against the DeepSol independent test set.

This measures a DIFFERENT QUANTITY from the one the head predicts, and that is
the single most important thing about every number it prints.

The head predicts eSOL-style solubility: a continuous percentage, measured in
an Escherichia coli cell-free system. DeepSol's labels are binary
soluble-or-not for recombinant *expression*. Different experiment, different
system, different readout. A good score here is evidence that the head ranks
proteins by a related property. It is not evidence that the head is
competitive at DeepSol's task, and this script prints that caveat with the
result so a number cannot be lifted out of it without the warning attached.

Threshold-free metrics come first for that reason: the head's percentages are
on no scale that DeepSol's threshold shares, so any accuracy figure needs a cut
somebody chose. Both cuts reported here are declared, and the best-case one is
an upper bound rather than a result.

    python scripts/bench_solubility.py self-test
    python scripts/bench_solubility.py score labels.csv predictions.csv [excluded.csv]
"""

import csv
import sys

import numpy as np


def _ranks(values):
    """Tie-averaged ranks, so ties cannot inflate the ordering statistics."""
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=float)
    sorted_values = np.asarray(values, dtype=float)[order]
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and sorted_values[j + 1] == sorted_values[i]:
            j += 1
        ranks[order[i : j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return ranks


def auroc(scores, labels):
    """Mann-Whitney U, which handles ties correctly where a sort-and-count does not."""
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=int)
    positives, negatives = int((labels == 1).sum()), int((labels == 0).sum())
    if not positives or not negatives:
        raise SystemExit("one class is empty, so an AUROC is not defined")
    if len(np.unique(scores)) == 1:
        raise SystemExit(
            "every score is identical, so there is no ordering to measure. "
            "Reporting 0.5 here would look like a measurement rather than a failure"
        )
    ranks = _ranks(scores)
    return float((ranks[labels == 1].sum() - positives * (positives + 1) / 2.0)
                 / (positives * negatives))


def auprc(scores, labels):
    """Average precision: the area under precision-recall, summed stepwise."""
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=int)
    order = np.argsort(-scores, kind="mergesort")
    hits = labels[order]
    true_positives = np.cumsum(hits)
    precision = true_positives / np.arange(1, len(hits) + 1)
    total = int(hits.sum())
    if not total:
        raise SystemExit("no positives, so an average precision is not defined")
    return float((precision * hits).sum() / total)


def mcc_at(scores, labels, threshold):
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=int)
    predicted = (scores >= threshold).astype(int)
    tp = int(((predicted == 1) & (labels == 1)).sum())
    tn = int(((predicted == 0) & (labels == 0)).sum())
    fp = int(((predicted == 1) & (labels == 0)).sum())
    fn = int(((predicted == 0) & (labels == 1)).sum())
    denominator = np.sqrt(float(tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = 0.0 if denominator == 0 else (tp * tn - fp * fn) / denominator
    return (tp + tn) / len(labels), float(mcc)


def read_labels(path):
    with open(path, encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        return {row["name"]: int(row["label"]) for row in rows}


def read_predictions(path):
    values = {}
    with open(path, encoding="utf-8") as handle:
        rows = csv.DictReader(line for line in handle if not line.startswith("#"))
        if rows.fieldnames is None:
            raise SystemExit(f"{path} has no header row")
        column = next((c for c in ("solubility_percent", "solubility", "percentage", "value", "prediction")
                       if c in rows.fieldnames), None)
        if column is None:
            raise SystemExit(
                f"{path} has no solubility column; found {rows.fieldnames}"
            )
        for row in rows:
            values[row["name"]] = float(row[column])
    return values


def score(labels_path, predictions_path, excluded_path=None):
    labels = read_labels(labels_path)
    predictions = read_predictions(predictions_path)

    missing = set(predictions) - set(labels)
    if missing:
        raise SystemExit(
            f"{len(missing)} predicted sequences have no label, first {sorted(missing)[:3]}"
        )
    shared = sorted(set(labels) & set(predictions))
    if not shared:
        raise SystemExit("no sequences in common between the labels and the predictions")

    scores = np.array([predictions[name] for name in shared], dtype=float)
    truth = np.array([labels[name] for name in shared], dtype=int)

    unscored = len(labels) - len(shared)
    print(f"{len(shared)} sequences scored, {int((truth == 1).sum())} soluble "
          f"and {int((truth == 0).sum())} insoluble")
    if unscored:
        print(f"{unscored} of the set's {len(labels)} could not be scored at all.")
        if excluded_path:
            with open(excluded_path, encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            by_label = {}
            for row in rows:
                by_label[row["label"]] = by_label.get(row["label"], 0) + 1
            print(f"  all over the embedding model's 1024-residue limit: "
                  f"{by_label.get('1', 0)} soluble, {by_label.get('0', 0)} insoluble")
    print(f"predicted percentages span {scores.min():.1f} to {scores.max():.1f}, "
          f"median {np.median(scores):.1f}\n")

    print("threshold-free, and the only figures here that need no chosen cut")
    print(f"  AUROC {auroc(scores, truth):.4f}")
    print(f"  AUPRC {auprc(scores, truth):.4f}   (a coin flip scores "
          f"{(truth == 1).mean():.4f} on this balance)")

    naive_accuracy, naive_mcc = mcc_at(scores, truth, 50.0)
    thresholds = np.unique(scores)
    best = max(((mcc_at(scores, truth, t), t) for t in thresholds), key=lambda p: p[0][1])
    (best_accuracy, best_mcc), best_threshold = best
    print("\nwith a cut, which DeepSol's own metrics require")
    print(f"  at 50%          accuracy {naive_accuracy:.4f}  MCC {naive_mcc:+.4f}")
    print(f"  at {best_threshold:.1f}% (best)  accuracy {best_accuracy:.4f}  MCC {best_mcc:+.4f}"
          "   <- an upper bound, not a result: the cut was fitted on these labels")

    print("\nDeepSol's abstract reports accuracy 0.77 and MCC 0.55 on this set. That figure was\n"
          "read from the paper; the per-variant table was not, so it is not quoted here.\n"
          "\nTHE COMPARISON IS NOT LIKE FOR LIKE. This head predicts a continuous eSOL\n"
          "percentage from a cell-free system; these labels are binary recombinant expression\n"
          "outcomes. A score here says the head orders proteins by a related property. It does\n"
          "not say the head competes at DeepSol's task, and the best-case cut above was chosen\n"
          "with knowledge of the answers, so it is not a figure anyone can expect on new data.")
    return 0


def self_test():
    # A perfect ranking, a reversed one, and a coin flip.
    assert abs(auroc([1, 2, 3, 4], [0, 0, 1, 1]) - 1.0) < 1e-12
    assert abs(auroc([4, 3, 2, 1], [0, 0, 1, 1]) - 0.0) < 1e-12
    assert abs(auroc([1, 2, 3, 4], [0, 1, 0, 1]) - 0.75) < 1e-12
    # Ties must land exactly half way, which a sort-and-count gets wrong.
    assert abs(auroc([1, 1, 2, 2], [0, 1, 0, 1]) - 0.5) < 1e-12
    assert _ranks([5.0, 5.0, 1.0]).tolist() == [2.5, 2.5, 1.0]
    # Average precision, hand-worked: ranked 1,1,0,1 -> (1/1 + 2/2 + 3/4)/3.
    assert abs(auprc([4, 3, 2, 1], [1, 1, 0, 1]) - (1 + 1 + 0.75) / 3) < 1e-12
    # MCC of a perfect split is 1, of an inverted one is -1.
    assert abs(mcc_at([0, 0, 100, 100], [0, 0, 1, 1], 50.0)[1] - 1.0) < 1e-12
    assert abs(mcc_at([100, 100, 0, 0], [0, 0, 1, 1], 50.0)[1] + 1.0) < 1e-12
    # A constant score must refuse rather than report 0.5.
    try:
        auroc([7, 7, 7, 7], [0, 1, 0, 1])
    except SystemExit:
        pass
    else:
        raise AssertionError("a constant score should have been refused")
    print("arithmetic agrees with the hand-worked cases")
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    command, positional = argv[1], argv[2:]
    if command == "self-test":
        return self_test()
    if command == "score" and len(positional) >= 2:
        return score(positional[0], positional[1],
                     positional[2] if len(positional) > 2 else None)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
