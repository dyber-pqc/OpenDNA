//! The network: featurisation through the encoder.
//!
//! Weights are loaded from the safetensors file
//! `scripts/convert_proteinmpnn.py` produces. They are not redistributed with
//! this crate, so everything here needs a file the caller supplies, and the
//! tests that exercise it are `#[ignore]`d for the same reason.
//!
//! # What is checked where
//!
//! The shapes this expects are checked in CI against a committed manifest, so
//! a misunderstood layer cannot reach a user. The *numbers* can only be
//! checked where the weights are, which is not CI. `tests/encoder.rs` compares
//! the encoder's output against the reference's, and has to be run
//! deliberately. Saying this port is CI-verified would therefore be wrong from
//! here on, and the roadmap says so.

use crate::{
    features::{radial_basis_block, relative_offsets},
    weights::{expected_tensors, DECODER_LAYERS, ENCODER_LAYERS, HIDDEN},
    Backbone, DesignError,
};
use candle_core::{DType, Device, Tensor};
use candle_nn::{LayerNorm, Linear, Module};

/// Messages are summed over neighbours and divided by this, not averaged.
///
/// The reference calls it `scale` and fixes it at 30 while the graph has 48
/// neighbours, so this is not a mean: a residue with fewer neighbours than
/// another genuinely contributes a smaller update. Replacing it with an
/// average would be reasonable and would not be this model.
const MESSAGE_SCALE: f64 = 30.0;

/// Layer normalisation epsilon, matching `torch.nn.LayerNorm`'s default.
const NORM_EPS: f64 = 1e-5;

/// One round of message passing over the graph.
struct EncoderLayer {
    node: [Linear; 3],
    edge: [Linear; 3],
    dense: [Linear; 2],
    norm1: LayerNorm,
    norm2: LayerNorm,
    norm3: LayerNorm,
}

/// `ProteinMPNN`: featurisation, encoder, decoder and output head.
pub struct Model {
    positional: Tensor,
    positional_bias: Tensor,
    edge_embedding: Linear,
    norm_edges: LayerNorm,
    w_e: Linear,
    layers: Vec<EncoderLayer>,
    sequence_embedding: Tensor,
    decoder: Vec<DecoderLayer>,
    w_out: Linear,
    device: Device,
}

/// One round of the autoregressive decoder.
///
/// No edge update and no third normalisation: a decoder layer moves
/// information between nodes and leaves the graph's edges as the encoder left
/// them.
struct DecoderLayer {
    node: [Linear; 3],
    dense: [Linear; 2],
    norm1: LayerNorm,
    norm2: LayerNorm,
}

impl DecoderLayer {
    /// `edge` here is already 384 wide: the encoder's edge, a neighbour's
    /// sequence embedding and a neighbour's node state, joined by the caller.
    /// Prefixing the residue's own state makes the 512 the weights expect.
    fn forward(&self, node: &Tensor, edge: &Tensor) -> Result<Tensor, candle_core::Error> {
        let (length, width) = node.dims2()?;
        let count = edge.dim(1)?;
        let centre = node.unsqueeze(1)?.expand((length, count, width))?;
        let joined = Tensor::cat(&[&centre, edge], 2)?;

        let first = activate(&self.node[0].forward(&joined)?)?;
        let second = activate(&self.node[1].forward(&first)?)?;
        let message = self.node[2].forward(&second)?;

        let pooled = (message.sum(1)? / MESSAGE_SCALE)?;
        let node = self.norm1.forward(&(node + pooled)?)?;

        let inner = activate(&self.dense[0].forward(&node)?)?;
        self.norm2.forward(&(&node + self.dense[1].forward(&inner)?)?)
    }
}

/// `GELU` as the reference uses it: the exact error-function form.
///
/// `torch.nn.GELU()` defaults to this, not the tanh approximation. Candle
/// offers both and names the fast one `gelu`, so reaching for the obvious
/// method gives the wrong one -- the two differ by around 1e-3, which is far
/// above the tolerance a port is checked at and far below anything that looks
/// broken.
fn activate(tensor: &Tensor) -> Result<Tensor, candle_core::Error> {
    tensor.gelu_erf()
}

impl EncoderLayer {
    fn forward(
        &self,
        node: &Tensor,
        edge: &Tensor,
        neighbours: &Tensor,
    ) -> Result<(Tensor, Tensor), candle_core::Error> {
        // Node update: message, add, normalise; then the feed-forward.
        let message = Self::message(node, edge, neighbours, &self.node)?;
        let pooled = (message.sum(1)? / MESSAGE_SCALE)?;
        let node = self.norm1.forward(&(node + pooled)?)?;

        let inner = activate(&self.dense[0].forward(&node)?)?;
        let node = self.norm2.forward(&(&node + self.dense[1].forward(&inner)?)?)?;

        // Edge update, which runs on the *updated* nodes. Using the old ones
        // would be a plausible reading and a different model.
        let message = Self::message(&node, edge, neighbours, &self.edge)?;
        let edge = self.norm3.forward(&(edge + message)?)?;
        Ok((node, edge))
    }

    /// Build each edge's input and push it through three linears.
    ///
    /// The concatenation order is the residue, then the edge, then the
    /// neighbour -- 384 wide. The reference builds it in two steps, joining
    /// edge to neighbour first and prefixing the residue after, which is easy
    /// to flatten into the wrong order.
    fn message(
        node: &Tensor,
        edge: &Tensor,
        neighbours: &Tensor,
        through: &[Linear; 3],
    ) -> Result<Tensor, candle_core::Error> {
        let (length, width) = node.dims2()?;
        let count = edge.dim(1)?;
        let centre = node.unsqueeze(1)?.expand((length, count, width))?;
        let gathered = node.index_select(neighbours, 0)?.reshape((length, count, width))?;
        let joined = Tensor::cat(&[&centre, edge, &gathered], 2)?;

        let first = activate(&through[0].forward(&joined)?)?;
        let second = activate(&through[1].forward(&first)?)?;
        through[2].forward(&second)
    }
}

impl Model {
    /// Load the encoder from a converted checkpoint.
    ///
    /// # Errors
    ///
    /// [`DesignError::Checkpoint`] if the file will not open, or is missing a
    /// tensor, or holds one of the wrong shape. Every tensor is checked
    /// against [`expected_tensors`] before any of it is used, so a mismatched
    /// checkpoint fails at load rather than part-way through a forward pass
    /// with a shape error that names no cause.
    pub fn load(path: &std::path::Path) -> Result<Self, DesignError> {
        let device = Device::Cpu;
        let fail = |what: String| DesignError::Checkpoint { path: path.display().to_string(), what };

        let tensors = candle_core::safetensors::load(path, &device)
            .map_err(|e| fail(format!("it will not load: {e}")))?;

        for (name, shape) in expected_tensors() {
            let found = tensors.get(&name).ok_or_else(|| fail(format!("it has no tensor {name:?}")))?;
            if found.dims() != shape {
                return Err(fail(format!(
                    "{name:?} has shape {:?} where this build expects {shape:?}",
                    found.dims()
                )));
            }
        }

        let get = |name: &str| -> Result<Tensor, DesignError> {
            tensors
                .get(name)
                .ok_or_else(|| fail(format!("it has no tensor {name:?}")))?
                .to_dtype(DType::F32)
                .map_err(|e| fail(format!("{name:?} will not convert: {e}")))
        };
        let linear = |name: &str| -> Result<Linear, DesignError> {
            Ok(Linear::new(get(&format!("{name}.weight"))?, Some(get(&format!("{name}.bias"))?)))
        };
        let norm = |name: &str| -> Result<LayerNorm, DesignError> {
            Ok(LayerNorm::new(get(&format!("{name}.weight"))?, get(&format!("{name}.bias"))?, NORM_EPS))
        };

        let mut layers = Vec::with_capacity(ENCODER_LAYERS);
        for index in 0..ENCODER_LAYERS {
            let at = format!("encoder_layers.{index}");
            layers.push(EncoderLayer {
                node: [
                    linear(&format!("{at}.W1"))?,
                    linear(&format!("{at}.W2"))?,
                    linear(&format!("{at}.W3"))?,
                ],
                edge: [
                    linear(&format!("{at}.W11"))?,
                    linear(&format!("{at}.W12"))?,
                    linear(&format!("{at}.W13"))?,
                ],
                dense: [linear(&format!("{at}.dense.W_in"))?, linear(&format!("{at}.dense.W_out"))?],
                norm1: norm(&format!("{at}.norm1"))?,
                norm2: norm(&format!("{at}.norm2"))?,
                norm3: norm(&format!("{at}.norm3"))?,
            });
        }

        let mut decoder = Vec::with_capacity(DECODER_LAYERS);
        for index in 0..DECODER_LAYERS {
            let at = format!("decoder_layers.{index}");
            decoder.push(DecoderLayer {
                node: [
                    linear(&format!("{at}.W1"))?,
                    linear(&format!("{at}.W2"))?,
                    linear(&format!("{at}.W3"))?,
                ],
                dense: [linear(&format!("{at}.dense.W_in"))?, linear(&format!("{at}.dense.W_out"))?],
                norm1: norm(&format!("{at}.norm1"))?,
                norm2: norm(&format!("{at}.norm2"))?,
            });
        }

        Ok(Self {
            positional: get("features.embeddings.linear.weight")?,
            positional_bias: get("features.embeddings.linear.bias")?,
            // No bias: this one is a plain matrix.
            edge_embedding: Linear::new(get("features.edge_embedding.weight")?, None),
            norm_edges: norm("features.norm_edges")?,
            w_e: linear("W_e")?,
            layers,
            // An embedding, not a linear: lookup by row, which is why it has
            // no bias.
            sequence_embedding: get("W_s.weight")?,
            decoder,
            w_out: linear("W_out")?,
            device,
        })
    }

    /// Run featurisation and the encoder over a backbone.
    ///
    /// Returns the node and edge representations, shaped `[length, 128]` and
    /// `[length, neighbours, 128]`.
    ///
    /// # Errors
    ///
    /// [`DesignError::Tensor`] if an operation fails, which at this point
    /// means a bug here rather than bad input.
    ///
    /// # Panics
    ///
    /// Never: the index conversions are bounded by the chain length.
    pub fn encode(&self, backbone: &Backbone) -> Result<(Tensor, Tensor), DesignError> {
        let length = backbone.len();
        let count = backbone.neighbour_count();
        let neighbours = backbone.neighbours();
        let tensor = |e: candle_core::Error| DesignError::Tensor(e.to_string());

        // Flat neighbour indices, used both to gather nodes and to look the
        // positional embedding up.
        let flat: Vec<u32> = neighbours
            .iter()
            .flatten()
            .map(|&j| u32::try_from(j).expect("a chain shorter than 2^32"))
            .collect();
        let index = Tensor::from_vec(flat, length * count, &self.device).map_err(tensor)?;

        // One-hot times a matrix is a column of that matrix, so the offsets
        // index the weight directly rather than building a 66-wide one-hot.
        let offsets: Vec<u32> = relative_offsets(&neighbours)
            .into_iter()
            .flatten()
            .map(|d| u32::try_from(d).expect("a clamped offset is small"))
            .collect();
        let chosen = Tensor::from_vec(offsets, length * count, &self.device).map_err(tensor)?;
        let positional = self
            .positional
            .index_select(&chosen, 1)
            .and_then(|t| t.t())
            .and_then(|t| t.broadcast_add(&self.positional_bias))
            .map_err(tensor)?;

        let basis = radial_basis_block(backbone, &neighbours);
        let flat_basis: Vec<f32> = basis
            .into_iter()
            .flatten()
            .flatten()
            .map(|v| {
                #[allow(clippy::cast_possible_truncation)]
                let narrowed = v as f32;
                narrowed
            })
            .collect();
        let radial =
            Tensor::from_vec(flat_basis, (length * count, crate::RBF_WIDTH), &self.device).map_err(tensor)?;

        let edges = Tensor::cat(&[&positional, &radial], 1)
            .and_then(|t| t.reshape((length, count, crate::EDGE_FEATURES_IN)))
            .map_err(tensor)?;
        let embedded =
            self.edge_embedding.forward(&edges).and_then(|t| self.norm_edges.forward(&t)).map_err(tensor)?;

        // Nodes start at zero. Everything a residue knows arrives over edges;
        // seeding them from anything else is a different model that still runs.
        let mut node = Tensor::zeros((length, HIDDEN), DType::F32, &self.device).map_err(tensor)?;
        let mut edge = self.w_e.forward(&embedded).map_err(tensor)?;

        for layer in &self.layers {
            let (next_node, next_edge) = layer.forward(&node, &edge, &index).map_err(tensor)?;
            node = next_node;
            edge = next_edge;
        }
        Ok((node, edge))
    }
}

impl Model {
    /// Score a sequence against a backbone: the log-probability of every
    /// residue at every position.
    ///
    /// This is the teacher-forced pass. Each position sees the true residue at
    /// every position decoded before it and nothing of those decoded after,
    /// so the whole thing runs in one go rather than one position at a time.
    /// That is what makes it a reproducible check: with a fixed order and no
    /// coordinate noise the result is a function of the backbone and the
    /// sequence alone.
    ///
    /// `order` is the order positions are decoded in, as a permutation of
    /// `0..length`. The identity means left to right.
    ///
    /// # Errors
    ///
    /// [`DesignError::Tensor`] if an operation fails, and
    /// [`DesignError::BadOrder`] if `order` is not a permutation of the
    /// chain's positions -- which would otherwise silently let a position see
    /// itself, or see nothing.
    ///
    /// # Panics
    ///
    /// Never: index conversions are bounded by the chain length.
    pub fn score(
        &self,
        backbone: &Backbone,
        sequence: &[usize],
        order: &[usize],
    ) -> Result<Tensor, DesignError> {
        let length = backbone.len();
        let count = backbone.neighbour_count();
        let tensor = |e: candle_core::Error| DesignError::Tensor(e.to_string());

        if sequence.len() != length {
            return Err(DesignError::BadOrder {
                what: format!("the sequence has {} residues for {length} positions", sequence.len()),
            });
        }
        if let Some(bad) = sequence.iter().find(|&&residue| residue >= crate::ALPHABET.len()) {
            return Err(DesignError::BadOrder {
                what: format!("residue index {bad} is outside the {}-letter alphabet", crate::ALPHABET.len()),
            });
        }

        // When a position is decoded, by position. A permutation check rather
        // than a trusting one: a repeated entry would let a position see
        // itself through a neighbour, which reads as a better model.
        let mut rank = vec![usize::MAX; length];
        if order.len() != length {
            return Err(DesignError::BadOrder {
                what: format!("the order has {} entries for {length} positions", order.len()),
            });
        }
        for (step, &position) in order.iter().enumerate() {
            let slot = rank.get_mut(position).ok_or_else(|| DesignError::BadOrder {
                what: format!("position {position} is past the end of a {length}-residue chain"),
            })?;
            if *slot != usize::MAX {
                return Err(DesignError::BadOrder { what: format!("position {position} is decoded twice") });
            }
            *slot = step;
        }

        let (node, edge) = self.encode(backbone)?;
        let neighbours = backbone.neighbours();
        let flat: Vec<u32> = neighbours
            .iter()
            .flatten()
            .map(|&j| u32::try_from(j).expect("a chain shorter than 2^32"))
            .collect();
        let index = Tensor::from_vec(flat, length * count, &self.device).map_err(tensor)?;

        let gather = |source: &Tensor| -> Result<Tensor, DesignError> {
            source.index_select(&index, 0).and_then(|t| t.reshape((length, count, HIDDEN))).map_err(tensor)
        };

        // The sequence embedding is a row lookup.
        let residues: Vec<u32> = sequence
            .iter()
            .map(|&r| u32::try_from(r).expect("an index inside a 21-letter alphabet"))
            .collect();
        let chosen = Tensor::from_vec(residues, length, &self.device).map_err(tensor)?;
        let embedded_sequence = self.sequence_embedding.index_select(&chosen, 0).map_err(tensor)?;

        // Two versions of each edge: one carrying the neighbour's residue, one
        // carrying zeros in its place. A position reads the first for
        // neighbours already decoded and the second for those still to come,
        // which is the whole of what makes this autoregressive.
        let with_sequence = Tensor::cat(&[&edge, &gather(&embedded_sequence)?], 2).map_err(tensor)?;
        let blank = Tensor::zeros((length, count, HIDDEN), DType::F32, &self.device).map_err(tensor)?;
        let without_sequence = Tensor::cat(&[&edge, &blank], 2).map_err(tensor)?;
        // Built from the encoder's nodes, once: the loop below updates its own
        // copy, but this stays as the encoder left it.
        let encoder_view = Tensor::cat(&[&without_sequence, &gather(&node)?], 2).map_err(tensor)?;

        // 1 where a neighbour is decoded before this position.
        let seen: Vec<f32> = neighbours
            .iter()
            .enumerate()
            .flat_map(|(centre, row)| {
                row.iter()
                    .map(|&neighbour| f32::from(u8::from(rank[neighbour] < rank[centre])))
                    .collect::<Vec<f32>>()
            })
            .collect();
        let before = Tensor::from_vec(seen, (length, count, 1), &self.device).map_err(tensor)?;
        let after = (1.0 - &before).map_err(tensor)?;
        let ahead = encoder_view.broadcast_mul(&after).map_err(tensor)?;

        let mut hidden = node;
        for layer in &self.decoder {
            let behind = Tensor::cat(&[&with_sequence, &gather(&hidden)?], 2)
                .and_then(|t| t.broadcast_mul(&before))
                .map_err(tensor)?;
            let joined = (behind + &ahead).map_err(tensor)?;
            hidden = layer.forward(&hidden, &joined).map_err(tensor)?;
        }

        let logits = self.w_out.forward(&hidden).map_err(tensor)?;
        candle_nn::ops::log_softmax(&logits, 1).map_err(tensor)
    }
}
