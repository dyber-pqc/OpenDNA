//! Fetching model weights from the Hugging Face Hub.
//!
//! Files are cached by the `hf-hub` client (under `HF_HOME`, or the user's
//! cache directory), so a repository is downloaded once per machine.
//!
//! **A cached repository is read, not re-fetched.** `download_file` takes a
//! lock and writes inside the cache even when every byte it wants is already
//! there, and on Windows a second process doing that at the same time is
//! refused the weights file outright. So [`fetch`] resolves the cache itself
//! and only calls the client when something is actually missing. Reading
//! files nobody is writing is safe for any number of processes, which is what
//! `opendna split` needs to be true.
//!
//! The trade is that once a repository is cached it is not checked against the
//! Hub again. That is the direction this project wants: an embedding model
//! that silently changed under a study would change its results, and the
//! weights digest recorded in every run manifest is what pins which copy
//! produced a number.

use crate::MlError;
use hf_hub::HFClientSync;
use std::path::PathBuf;

/// Local paths to a downloaded checkpoint.
#[derive(Debug, Clone)]
pub struct Checkpoint {
    /// `config.json`
    pub config: PathBuf,
    /// `model.safetensors`
    pub weights: PathBuf,
}

/// Download `repo`'s `config.json` and `model.safetensors`, or return the
/// cached copies. `repo` is `owner/name`, e.g. `facebook/esm2_t6_8M_UR50D`.
///
/// # Errors
/// [`MlError::Download`] if `repo` is malformed, the Hub cannot be reached,
/// or a file is absent.
pub fn fetch(repo: &str) -> Result<Checkpoint, MlError> {
    let fail = |message: String| MlError::Download { repo: repo.to_string(), message };
    let (owner, name) = repo
        .split_once('/')
        .ok_or_else(|| fail("expected an \"owner/name\" repository identifier".to_string()))?;
    // Already here: read it rather than asking the client for it. See the
    // module comment for why this is not just an optimisation.
    if let Some(found) = cached(repo) {
        return Ok(found);
    }
    let client = HFClientSync::new().map_err(|e| fail(e.to_string()))?;
    let model = client.model(owner, name);
    let get =
        |file: &str| model.download_file().filename(file).send().map_err(|e| fail(format!("{file}: {e}")));
    Ok(Checkpoint { config: get("config.json")?, weights: get("model.safetensors")? })
}

/// The files [`fetch`] needs from a checkpoint repository.
///
/// `cached` indexes this, so the order is `config.json` then
/// `model.safetensors` and [`Checkpoint`] is built in that order.
const REQUIRED: [&str; 2] = ["config.json", "model.safetensors"];

/// The cached files for `repo`, if a revision holds all of them.
///
/// Scanning the cache is a directory walk and a stat per file: no lock, no
/// request, nothing a second process can be refused. That is the whole point
/// of resolving it here instead of letting the client do it.
///
/// Every required file must come from one revision. Taking `config.json` from
/// one and `model.safetensors` from another would build a model from two
/// checkpoints, which is worse than downloading again.
///
/// A revision whose files are all present is returned even if the scan is
/// otherwise unhappy; a failed scan is a miss, and the cost of being wrong
/// that way is a download that was not needed rather than a wrong model.
pub fn cached(repo: &str) -> Option<Checkpoint> {
    let client = HFClientSync::new().ok()?;
    let cache = client.scan_cache().send().ok()?;
    cache
        .repos
        .iter()
        .filter(|r| r.repo_id == repo && r.repo_type == "model")
        .flat_map(|r| r.revisions.iter())
        .find_map(|rev| {
            let path = |needed: &str| {
                rev.files
                    .iter()
                    .find(|f| f.file_name == needed && f.blob_path.is_file())
                    .map(|f| f.blob_path.clone())
            };
            Some(Checkpoint { config: path(REQUIRED[0])?, weights: path(REQUIRED[1])? })
        })
}

/// Whether `repo` is already in the local cache, so loading it will not need
/// the network.
///
/// This exists so the application can tell the user that the first prediction
/// will download several hundred megabytes, *before* they trigger it. A
/// failure to scan the cache is reported as "not cached": the only cost of
/// being wrong that way is an unnecessary warning, where the opposite would
/// be a silent, long stall.
///
/// Both files are checked rather than just the repository folder, because an
/// interrupted download leaves the folder behind.
pub fn is_cached(repo: &str) -> bool {
    cached(repo).is_some()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_repository_that_was_never_fetched_is_not_cached() {
        // No network: a miss is decided by scanning the local cache only.
        assert!(!is_cached("opendna-test/definitely-not-a-real-checkpoint"));
    }

    #[test]
    fn a_malformed_identifier_is_not_cached() {
        assert!(!is_cached("no-slash-here"));
    }

    /// `is_cached` is now a thin question over `cached`, and the two must not
    /// be able to disagree: a caller warned "this will download" and then
    /// handed a cached path, or the reverse, would be worse than either
    /// answer alone.
    #[test]
    fn is_cached_agrees_with_what_cached_resolves() {
        for repo in ["opendna-test/definitely-not-a-real-checkpoint", "no-slash-here"] {
            assert_eq!(is_cached(repo), cached(repo).is_some(), "{repo}");
        }
    }

    /// Both files or neither. Taking `config.json` from one revision and
    /// `model.safetensors` from another would build a model from two
    /// checkpoints, which is a wrong model rather than a slow one.
    #[test]
    fn a_resolved_checkpoint_names_both_files_and_they_exist() {
        let Some(found) = cached(crate::esm2::ModelSize::Large150M.repo()) else {
            // Nothing cached on this machine, which is the ordinary state in
            // CI. The negative cases above still ran.
            return;
        };
        assert!(found.config.is_file(), "{}", found.config.display());
        assert!(found.weights.is_file(), "{}", found.weights.display());
        assert_eq!(found.config.file_name().and_then(|n| n.to_str()), Some(REQUIRED[0]));
    }
}
