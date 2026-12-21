//! The encoder, checked against the reference's own encoder output.
//!
//! This needs the converted weights, which this project does not
//! redistribute, so it is `#[ignore]`d and run deliberately:
//!
//! ```text
//! python scripts/convert_proteinmpnn.py --weights v_48_020.pt --out <dir>
//! OPENDNA_PROTEINMPNN=<dir>/v_48_020.safetensors \
//!   cargo test -p opendna-design --test encoder -- --ignored
//! ```
//!
//! Being ignored means CI does not run it, and that is worth stating plainly
//! rather than leaving to be inferred: the shapes this port expects are
//! checked in CI by `tests/weights.rs`, but the numbers it produces are
//! checked only where somebody has the weights.

#![allow(clippy::unwrap_used, missing_docs)]

use opendna_core::Vec3;
use opendna_design::{model::Encoder, Backbone};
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
    let encoder = Encoder::load(&weights()).unwrap();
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
    let error = match Encoder::load(&scratch) {
        Err(error) => error.to_string(),
        Ok(_) => panic!("a file of plain text loaded as a checkpoint"),
    };
    std::fs::remove_file(&scratch).ok();
    assert!(error.contains("cannot be used"), "{error}");
}
