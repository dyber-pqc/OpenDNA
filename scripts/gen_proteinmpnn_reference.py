"""Generate ProteinMPNN reference activations for validating the Rust port.

The Rust implementation in `crates/opendna-design` is checked against the
reference PyTorch implementation, the same way `opendna-ml`'s ESM-2 port is
checked by `gen_esm2_reference.py`. This script is run once and its output is
committed to `crates/opendna-design/tests/data`, so the tests need no Python
and run anywhere the repository is checked out, CI included.

It needs three things it will not download for you, because each one is
somebody else's file and its provenance is the point:

  1. `protein_mpnn_utils.py` from https://github.com/dauparas/ProteinMPNN
     (MIT). Pinned below by SHA-256.
  2. A weight file from that repository's `vanilla_model_weights/`, also
     pinned below.
  3. `pip install torch numpy`.

    python scripts/gen_proteinmpnn_reference.py \
        --reference /path/to/protein_mpnn_utils.py \
        --weights /path/to/v_48_020.pt \
        --out crates/opendna-design/tests/data

Re-run it only when the fixtures or the reference model change. A different
weight file is a different model: the digests below are checked, not advisory,
because a reference generated from weights nobody can identify would pin the
Rust port to a number with no provenance.

**Determinism.** `augment_eps` is forced to zero. The published default adds
Gaussian noise to the input coordinates on every forward pass, which is right
for training robustness and useless for a fixture. The decoding order is fixed
to the identity permutation and passed in explicitly, so `forward` is fully
teacher-forced and the log-probabilities are a function of the inputs alone.
Everything here is therefore reproducible to floating-point tolerance, and the
test asserts exactly that rather than a sampled sequence.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import torch

# The reference implementation and weights this fixture was generated from.
# Checked, not advisory: see the module docstring.
REFERENCE_SHA = "74c8f9b7553422a7a0bbd705874844ee103c8926c2c96f154a87e0b824071e1b"
WEIGHTS_SHA = "c9cb4a671d79604111231f8dbfc7c590e06f1197453b7a6854ac6661a642f5bd"
WEIGHTS_NAME = "v_48_020.pt"

# ProteinMPNN's alphabet, in the order its output layer uses. Index 20 is the
# unknown residue 'X'.
ALPHABET = "ACDEFGHIKLMNPQRSTVWYX"

# The backbone atoms the model reads, in the order it expects them.
BACKBONE = ("N", "CA", "C", "O")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_reference(path: Path):
    """Import `protein_mpnn_utils.py` from an explicit path."""
    spec = importlib.util.spec_from_file_location("protein_mpnn_utils", path)
    if spec is None or spec.loader is None:
        sys.exit(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["protein_mpnn_utils"] = module
    spec.loader.exec_module(module)
    return module


def read_backbone(pdb: Path) -> tuple[str, np.ndarray]:
    """Read one chain's sequence and backbone coordinates from a PDB file.

    Written here rather than taken from the reference's own parser so that the
    fixture's inputs are read the same way whatever that parser does next, and
    so the Rust side has one unambiguous thing to reproduce. Only the first
    chain is read, only ATOM records, and only the first altloc.

    A residue missing any backbone atom is dropped rather than filled in: the
    model takes four coordinates per residue, and inventing one would put a
    made-up number into a reference other code is checked against.
    """
    three_to_one = {
        "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
        "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
        "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
        "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
    }
    residues: dict[tuple[int, str], dict[str, tuple[float, float, float]]] = {}
    order: list[tuple[int, str]] = []
    chain_wanted = None
    for line in pdb.read_text(encoding="utf-8").splitlines():
        if not line.startswith("ATOM"):
            continue
        altloc = line[16]
        if altloc not in (" ", "A"):
            continue
        chain = line[21]
        if chain_wanted is None:
            chain_wanted = chain
        if chain != chain_wanted:
            continue
        name = line[12:16].strip()
        if name not in BACKBONE:
            continue
        key = (int(line[22:26]), line[26])
        if key not in residues:
            residues[key] = {}
            order.append(key)
            residues[key]["_name"] = line[17:20].strip()  # type: ignore[assignment]
        residues[key][name] = (float(line[30:38]), float(line[38:46]), float(line[46:54]))

    sequence, coords = [], []
    for key in order:
        found = residues[key]
        if not all(atom in found for atom in BACKBONE):
            continue
        name = found["_name"]
        if name not in three_to_one:
            continue
        sequence.append(three_to_one[name])
        coords.append([found[atom] for atom in BACKBONE])
    return "".join(sequence), np.asarray(coords, dtype=np.float32)


def summarise(name: str, tensor: torch.Tensor) -> dict:
    """A tensor's shape and enough of its contents to pin it.

    The intermediates are far too large to commit -- the edge features alone
    are 46 x 48 x 416 floats -- so each one is recorded as its shape, its mean
    and standard deviation, and the first few values along its last axis. That
    is enough to catch a transposed tensor, a wrong RBF width or an off-by-one
    in the neighbour list, which are the ways this port can go wrong and still
    produce plausible numbers. The output log-probabilities are committed in
    full, because they are what the model is for.
    """
    flat = tensor.detach().reshape(-1).to(torch.float64)
    first = tensor.detach().reshape(-1)[:8].to(torch.float32)
    return {
        "shape": list(tensor.shape),
        "mean": float(flat.mean()),
        "std": float(flat.std(unbiased=False)),
        "first8": [round(float(v), 6) for v in first],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True, help="protein_mpnn_utils.py")
    parser.add_argument("--weights", type=Path, required=True, help=f"{WEIGHTS_NAME}")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument(
        "--structures",
        type=Path,
        nargs="+",
        required=True,
        help="PDB files to use as fixtures",
    )
    args = parser.parse_args()

    for path, expected, what in (
        (args.reference, REFERENCE_SHA, "reference implementation"),
        (args.weights, WEIGHTS_SHA, "weight file"),
    ):
        actual = digest(path)
        if actual != expected:
            sys.exit(
                f"the {what} at {path} has SHA-256 {actual}, but this script was written "
                f"against {expected}. Either point it at the pinned file, or update the digest "
                f"here and regenerate -- but then the Rust port is being checked against a "
                f"different model, which is a decision to make deliberately."
            )

    reference = load_reference(args.reference)
    checkpoint = torch.load(args.weights, map_location="cpu", weights_only=True)
    k_neighbors = int(checkpoint["num_edges"])

    model = reference.ProteinMPNN(
        num_letters=21,
        node_features=128,
        edge_features=128,
        hidden_dim=128,
        num_encoder_layers=3,
        num_decoder_layers=3,
        vocab=21,
        k_neighbors=k_neighbors,
        # Zero, not the published 0.05: see the module docstring.
        augment_eps=0.0,
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    fixtures = []
    for pdb in args.structures:
        sequence, backbone = read_backbone(pdb)
        length = len(sequence)
        if length == 0:
            sys.exit(f"{pdb} yielded no complete backbone residues")

        coords = torch.from_numpy(backbone).unsqueeze(0)
        indices = torch.tensor(
            [[ALPHABET.index(c) if c in ALPHABET else 20 for c in sequence]], dtype=torch.long
        )
        mask = torch.ones(1, length)
        chain_mask = torch.ones(1, length)
        residue_idx = torch.arange(length, dtype=torch.long).unsqueeze(0)
        chain_encoding = torch.ones(1, length, dtype=torch.long)
        # Identity order, passed explicitly, so nothing is sampled.
        decoding_order = torch.arange(length, dtype=torch.long).unsqueeze(0)

        captured: dict[str, torch.Tensor] = {}
        with torch.no_grad():
            edges, edge_index = model.features(coords, mask, residue_idx, chain_encoding)
            captured["features.E"] = edges
            captured["features.E_idx"] = edge_index.to(torch.float32)
            captured["W_e"] = model.W_e(edges)

            log_probs = model(
                coords,
                indices,
                mask,
                chain_mask,
                residue_idx,
                chain_encoding,
                None,
                use_input_decoding_order=True,
                decoding_order=decoding_order,
            )

        probs = log_probs[0].numpy().astype(np.float32)
        fixtures.append(
            {
                "name": pdb.stem,
                "length": length,
                "sequence": sequence,
                # Committed so the Rust side reads the same coordinates rather
                # than reimplementing this parser and diverging silently.
                "backbone": [[[round(float(v), 4) for v in atom] for atom in res] for res in backbone],
                "neighbours": edge_index[0].numpy().astype(np.int32).tolist(),
                "intermediates": {k: summarise(k, v) for k, v in captured.items()},
                "log_probs": [[round(float(v), 6) for v in row] for row in probs],
                "argmax": "".join(ALPHABET[int(i)] for i in probs.argmax(axis=1)),
            }
        )

    args.out.mkdir(parents=True, exist_ok=True)
    document = {
        "generated_by": "scripts/gen_proteinmpnn_reference.py",
        "reference_sha256": REFERENCE_SHA,
        "weights": WEIGHTS_NAME,
        "weights_sha256": WEIGHTS_SHA,
        "licence": "MIT (dauparas/ProteinMPNN)",
        "alphabet": ALPHABET,
        "backbone_atoms": list(BACKBONE),
        "k_neighbors": k_neighbors,
        "augment_eps": 0.0,
        "decoding_order": "identity",
        "note": (
            "Teacher-forced forward with a fixed decoding order and no coordinate noise, so "
            "log_probs is a function of the backbone and sequence alone. Intermediates are "
            "summarised rather than stored whole; log_probs is complete."
        ),
        "fixtures": fixtures,
    }
    path = args.out / "proteinmpnn_reference.json"
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    for fixture in fixtures:
        print(f"  {fixture['name']:8} {fixture['length']:>4} residues  argmax={fixture['argmax'][:40]}")


if __name__ == "__main__":
    main()
