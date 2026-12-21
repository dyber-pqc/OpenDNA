//! The model, checked against the reference.
//!
//! This needs the converted weights, which this project does not
//! redistribute, so it is `#[ignore]`d and run deliberately:
//!
//! ```text
//! python scripts/convert_proteinmpnn.py --weights v_48_020.pt --out <dir>
//! OPENDNA_PROTEINMPNN=<dir>/v_48_020.safetensors \
//!   cargo test -p opendna-design --test model -- --ignored
//! ```
//!
//! Being ignored means CI does not run it, and that is worth stating plainly
//! rather than leaving to be inferred: the shapes this port expects are
//! checked in CI by `tests/weights.rs`, but the numbers it produces are
//! checked only where somebody has the weights.

#![allow(clippy::unwrap_used, missing_docs)]

use opendna_core::Vec3;
use opendna_design::{model::Model, Backbone, ALPHABET};
use std::path::PathBuf;

const WEIGHTS_VAR: &str = "OPENDNA_PROTEINMPNN";

/// Largest absolute difference tolerated against the reference.
///
/// The reference computes in float32 and so does this, but not in the same
/// order: candle and `PyTorch` reduce differently, and three layers of
/// accumulation amplify that. Measured on this machine, the worst of 15,616
/// values differs by 3.1e-6 against activations reaching 3.7, so this leaves
/// about twenty-five-fold headroom for other platforms.
///
/// It is still nowhere near loose enough to let a real defect through, and
/// that figure is measured too rather than assumed: swapping the exact
/// error-function GELU for the tanh approximation -- the single most likely
/// mistake here, since candle names the fast one `gelu` -- shifts the worst
/// element to 5.4e-3, which is sixty-eight times this bound.
const TOLERANCE: f32 = 8e-5;

/// Tolerance for the log-probabilities, after all six layers.
///
/// Looser than the encoder's because three more layers of float32
/// accumulation sit behind it, and because the fixture stores these rounded to
/// six decimal places -- that rounding alone is 5e-7. Measured at 2.3e-5 over
/// 2,562 values, which leaves about eightfold headroom.
///
/// Measured, not estimated: this comment first said 1.5e-5, written before the
/// test had been run, and the real figure was half as good again. The bound
/// still catches the failure that matters here by a wide margin -- letting a
/// position see its own residue, by comparing decode ranks with `<=` rather
/// than `<`, moves the worst element to 1.5e-1, which is 735 times this. Note
/// the direction: that mistake makes the log-probabilities *better*, because
/// the model is being handed the answer it is meant to infer.
const LOG_PROB_TOLERANCE: f32 = 2e-4;

fn data_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/data")
}

fn weights() -> PathBuf {
    let found = std::env::var(WEIGHTS_VAR).unwrap_or_else(|_| {
        panic!("set {WEIGHTS_VAR} to a safetensors file from scripts/convert_proteinmpnn.py")
    });
    PathBuf::from(found)
}

fn reference() -> serde_json::Value {
    let text = std::fs::read_to_string(data_dir().join("proteinmpnn_reference.json")).unwrap();
    serde_json::from_str(&text).unwrap()
}

fn load_f32(name: &str) -> Vec<f32> {
    let bytes = std::fs::read(data_dir().join(name)).unwrap_or_else(|e| panic!("{name}: {e}"));
    assert_eq!(bytes.len() % 4, 0, "{name} is not a whole number of f32 values");
    bytes.as_chunks::<4>().0.iter().map(|c| f32::from_le_bytes(*c)).collect()
}

fn backbone(fixture: &serde_json::Value) -> Backbone {
    let residues: Vec<[Vec3; 4]> = fixture["backbone"]
        .as_array()
        .unwrap()
        .iter()
        .map(|atoms| {
            let at = |i: usize| {
                let point = atoms[i].as_array().unwrap();
                Vec3 {
                    x: point[0].as_f64().unwrap(),
                    y: point[1].as_f64().unwrap(),
                    z: point[2].as_f64().unwrap(),
                }
            };
            [at(0), at(1), at(2), at(3)]
        })
        .collect();
    Backbone::from_coordinates(&residues)
}

fn worst(ours: &[f32], theirs: &[f32]) -> (f32, usize) {
    assert_eq!(ours.len(), theirs.len(), "lengths differ");
    let mut at = 0;
    let mut diff = 0.0_f32;
    for (index, (a, b)) in ours.iter().zip(theirs).enumerate() {
        let seen = (a - b).abs();
        if seen > diff {
            diff = seen;
            at = index;
        }
    }
    (diff, at)
}

#[test]
#[ignore = "needs converted ProteinMPNN weights; see the module comment"]
fn the_encoder_output_matches_the_reference() {
    let encoder = Model::load(&weights()).unwrap();
    for fixture in reference()["fixtures"].as_array().unwrap() {
        let name = fixture["name"].as_str().unwrap();
        let length = usize::try_from(fixture["length"].as_u64().unwrap()).unwrap();

        let (node, edge) = encoder.encode(&backbone(fixture)).unwrap();
        assert_eq!(node.dims(), &[length, 128], "{name}: node shape");
        assert_eq!(edge.dims()[0], length, "{name}: edge rows");

        let ours = node.flatten_all().unwrap().to_vec1::<f32>().unwrap();
        let theirs = load_f32(fixture["encoder_h_V_file"].as_str().unwrap());
        let (diff, at) = worst(&ours, &theirs);
        assert!(
            diff < TOLERANCE,
            "{name}: encoder output differs by {diff:e} at element {at} of {} \
             (ours {}, reference {})",
            ours.len(),
            ours[at],
            theirs[at]
        );
        println!("  {name}: worst element differs by {diff:e} over {} values", ours.len());
    }
}

/// A checkpoint that is not this model is refused when it is loaded, naming
/// what is wrong, rather than failing somewhere inside a forward pass.
#[test]
#[ignore = "needs converted ProteinMPNN weights; see the module comment"]
fn a_file_that_is_not_a_checkpoint_is_refused_at_load() {
    let scratch = std::env::temp_dir().join("opendna-design-not-a-checkpoint.safetensors");
    std::fs::write(&scratch, b"this is not a safetensors file").unwrap();
    let error = match Model::load(&scratch) {
        Err(error) => error.to_string(),
        Ok(_) => panic!("a file of plain text loaded as a checkpoint"),
    };
    std::fs::remove_file(&scratch).ok();
    assert!(error.contains("cannot be used"), "{error}");
}

/// The whole pass, against the log-probabilities the fixture holds in full.
///
/// This is the check that matters. The encoder comparison above localises a
/// fault to the first three layers; this one says the model is the model --
/// featurisation, both halves of the network, the ordering mask and the output
/// head, over 2,562 numbers that are not summarised or sampled.
#[test]
#[ignore = "needs converted ProteinMPNN weights; see the module comment"]
fn the_log_probabilities_match_the_reference() {
    let model = Model::load(&weights()).unwrap();
    for fixture in reference()["fixtures"].as_array().unwrap() {
        let name = fixture["name"].as_str().unwrap();
        let length = usize::try_from(fixture["length"].as_u64().unwrap()).unwrap();
        let sequence: Vec<usize> = fixture["sequence"]
            .as_str()
            .unwrap()
            .chars()
            .map(|residue| ALPHABET.find(residue).unwrap_or(20))
            .collect();

        // The fixture was generated with the identity order, and says so.
        assert_eq!(reference()["decoding_order"].as_str().unwrap(), "identity");
        let order: Vec<usize> = (0..length).collect();

        let scored = model.score(&backbone(fixture), &sequence, &order).unwrap();
        assert_eq!(scored.dims(), &[length, ALPHABET.len()], "{name}: shape");

        let ours = scored.flatten_all().unwrap().to_vec1::<f32>().unwrap();
        let theirs: Vec<f32> = fixture["log_probs"]
            .as_array()
            .unwrap()
            .iter()
            .flat_map(|row| row.as_array().unwrap().iter().map(|v| v.as_f64().unwrap() as f32))
            .collect();

        let (diff, at) = worst(&ours, &theirs);
        assert!(
            diff < LOG_PROB_TOLERANCE,
            "{name}: log-probabilities differ by {diff:e} at element {at} of {} \
             (ours {}, reference {})",
            ours.len(),
            ours[at],
            theirs[at]
        );
        println!("  {name}: worst of {} log-probabilities differs by {diff:e}", ours.len());
    }
}

/// The designed sequence, which is what somebody would actually use.
///
/// Compared as a string rather than as numbers, because an argmax that agrees
/// on every position is a stronger statement about usefulness than a
/// tolerance: two implementations can differ in the last decimal and still
/// pick the same residue everywhere, and that is the property a user cares
/// about.
#[test]
#[ignore = "needs converted ProteinMPNN weights; see the module comment"]
fn the_designed_sequence_is_the_reference_sequence() {
    let letters: Vec<char> = ALPHABET.chars().collect();
    let model = Model::load(&weights()).unwrap();
    for fixture in reference()["fixtures"].as_array().unwrap() {
        let name = fixture["name"].as_str().unwrap();
        let length = usize::try_from(fixture["length"].as_u64().unwrap()).unwrap();
        let sequence: Vec<usize> = fixture["sequence"]
            .as_str()
            .unwrap()
            .chars()
            .map(|residue| ALPHABET.find(residue).unwrap_or(20))
            .collect();
        let order: Vec<usize> = (0..length).collect();

        let scored = model.score(&backbone(fixture), &sequence, &order).unwrap();
        let rows: Vec<Vec<f32>> = scored.to_vec2::<f32>().unwrap();
        let designed: String = rows
            .iter()
            .map(|row| {
                let best = row
                    .iter()
                    .enumerate()
                    .max_by(|a, b| a.1.partial_cmp(b.1).unwrap())
                    .map(|(i, _)| i)
                    .unwrap();
                letters[best]
            })
            .collect();
        assert_eq!(designed, fixture["argmax"].as_str().unwrap(), "{name}: designed sequence");
        println!("  {name}: {designed}");
    }
}

/// A decoding order that is not a permutation is refused.
///
/// A repeated position would let that position see its own residue through a
/// neighbour. Nothing about that fails: the model gets the answer handed to it
/// and scores better, which is the worst kind of bug in a thing whose output
/// is a measurement.
#[test]
#[ignore = "needs converted ProteinMPNN weights; see the module comment"]
fn a_decoding_order_that_repeats_a_position_is_refused() {
    let model = Model::load(&weights()).unwrap();
    let fixture = &reference()["fixtures"][0];
    let length = usize::try_from(fixture["length"].as_u64().unwrap()).unwrap();
    let sequence: Vec<usize> = fixture["sequence"]
        .as_str()
        .unwrap()
        .chars()
        .map(|residue| ALPHABET.find(residue).unwrap_or(20))
        .collect();

    let mut repeated: Vec<usize> = (0..length).collect();
    repeated[length - 1] = 0;
    let error = match model.score(&backbone(fixture), &sequence, &repeated) {
        Err(error) => error.to_string(),
        Ok(_) => panic!("an order decoding position 0 twice was accepted"),
    };
    assert!(error.contains("decoded twice"), "{error}");

    let short: Vec<usize> = (0..length - 1).collect();
    assert!(model.score(&backbone(fixture), &sequence, &short).is_err(), "a short order");
}
