# Step 2 (Training): SNV Perturbation Modeling

`prismsnv snv_effect` trains the SNV perturbation model on top of a frozen,
pretrained RNA backbone and exports ranking/scoring outputs.

## 1. Run Command

```bash
prismsnv snv_effect -y /path/to/train_config.yaml
```

Multi-GPU distributed mode (pass `--n_gpu` to launch `torchrun` automatically):

```bash
prismsnv snv_effect --n_gpu 4 -y /path/to/train_config.yaml
```

A CUDA GPU is required: the command stops with an error when
`torch.cuda.is_available()` is false.

---

## 2. Key YAML Fields

```yaml
result_folder: ./snv_result

snv_eff:
  adata_snv: /path/to/all_samples_merged_barcode_snv_matrix.h5ad
  ann_csv: /path/to/annotation.csv  # optional
  min_cnt: 50
  n_top: 50
  batch_size_train: 256
  num_epochs: 100
  latent_dim: 128
  snv_emb_dim: 16
  snv_l2_lambda: 1.0
  n_basal_clusters: 5
  top_k_attention: 5000
  attn_batch: 256
  score_cell_batch: 128
  celltype_key: cell_cluster
  cluster_resolution: 0.4
  device: cuda
  eval_only: false
  batch_key: sample
```

### 2.1 Required Fields

Numeric values follow the packaged template. Omitted keys fall back to CLI
defaults, which can differ from the template: `min_cnt` defaults to 100
(template: 50), and `score_cell_batch` defaults to `attn_batch` (template:
128). Use `prismsnv get_template` to make choices explicit.

- `snv_eff.adata_snv`

`snv_eff.ann_csv` is optional. If omitted, scoring still runs and annotation metadata columns in the score CSVs are left empty.

Accepted `ann_csv` formats in the current code:

- `.csv` comma-delimited tables
- `.tsv` or `.txt` tab-delimited tables
- some whitespace-delimited text tables (fallback parsing), which is useful for certain ANNOVAR exports

Recommended content patterns:

- Either provide a direct SNV identifier column such as `name`, `snv`, `variant`, or `id`, with values like `chr1:123456_A>T`
- Or provide separate variant columns that can be combined by the script: `chr` / `#chr` / `chrom` / `#chrom`, `pos` / `position` / `start`, plus `ref` and `alt`

If present, the score export will try to carry through annotation fields such as `Func.refGene*`, `Gene.refGene*`, `GeneDetail.refGene*`, `ExonicFunc.refGene*`, `CLNDN`, `CLNALLELEID`, and `CLNSIG`.

### 2.2 Common Parameter Guidance

"Observed" below means a non-zero entry in the SNV matrix: `1` (ALT support) or `-1` (retained REF evidence).

| Parameter | Role | Tuning Advice |
|---|---|---|
| `min_cnt` | SNV filtering threshold; an SNV is kept when both its positive and negative barcode support counts reach `min_cnt` | Lower for small datasets |
| `n_top` | Number of top SNVs shown in the diagnostic stacked-bar plot (`snv_top_stacked_bar.png`); does not affect the SNVs used for training | Plot-only knob |
| `top_k_attention` | Number of SNVs kept by latent-contribution screening, both for the global per-cell score table and within each cell type | Increase for larger cohorts |
| `attn_batch` | Cell batch size for RNA encoding (`X_latent`) and the global per-cell scoring pass; also the fallback for `score_cell_batch` when it is omitted | Lower if scoring runs out of memory |
| `score_cell_batch` | Batch size for per-cell counterfactual SNV scoring within each cell type; falls back to `attn_batch` when omitted | Lower if scoring runs out of memory |
| `cluster_resolution` | Leiden clustering resolution used to group cells into cell types | Raise for more, smaller clusters; lower for fewer, larger clusters |
| `batch_key` | `obs` column of the SNV AnnData holding the sample label (default `sample`), used by the cell-type co-occurrence de-duplication; if the column is absent, that de-duplication step is skipped | Keep the column written by `prismsnv snv2barcode` |

### 2.3 Training-Control Fields

| Parameter | Role | Tuning Advice |
|---|---|---|
| `snv_l2_lambda` | Weight of the L2 ridge penalty on the projected latent shift vector of every SNV; larger values shrink SNV effects toward zero | Template 1.0; must be a finite number ≥ 0, and 0 disables the penalty |
| `n_basal_clusters` | Number of coarse macro-lineage clusters used with RNA batch labels to define basal cell-state groups; basal targets and ALT fractions are estimated within these groups on training cells | Template and default 5; must be an integer ≥ 1. Use 1 for one basal group per RNA batch. The effective count is capped by the number of training cells |
| `batch_size_train` | Number of cells per training step | Adjust by memory budget |
| `num_epochs` | Maximum number of training epochs. Early stopping can only trigger inside the last 15% of these epochs, so with the template value of 100 it never fires and training always runs for the full 100 epochs | Template 100 |
| `latent_dim` | Width of the RNA latent space shared with the backbone | Keep equal to `pre_train.training.latent_dim`; otherwise the encoder mean/variance heads and the decoder input layer are not transferred from the backbone |
| `snv_emb_dim` | Width of each SNV's low-rank embedding; a bias-free linear layer projects it into the RNA latent space | Template 16; must match between training and evaluation |
| `device` | Torch device used for training and scoring | Template `cuda` |

The learning rate, validation fraction, early-stopping patience (25), the epoch
at which patience counting starts (85% of `num_epochs`), and the relative
improvement tolerance (`1e-5`) are fixed in the code and are not YAML options.
`num_epochs` is the only key that changes when counting starts: with the
template value of 100, counting starts at epoch 85 and cannot accumulate 25 bad
epochs, so early stopping never triggers; it becomes possible only when
`num_epochs` is at least 160.

### 2.4 Keys That No Longer Apply

The following `snv_eff` keys were removed from the template. An older YAML that still contains them is handled like this:

- `score_attn_batch`, `pair_chunk`: no longer read or validated, so they change neither results nor memory use. Latent-contribution ranking is a closed-form per-SNV value, and counterfactual scoring is chunked by cells.
- `freeze_backbone` and its alias `freeze_encoder`: accepted when `true`, left unset, or `null`. Setting either to `false` stops the command with an error (`<key>=false is not supported; the RNA backbone is always frozen.`), because the current model always freezes the RNA encoder and decoder.
- `rank_lambda_max`, `rank_margin_max`, `decoder_lr`, `decoder_l2_sp_lambda`, `delta_ratio_cap`, `delta_ratio_lambda`: belonged to the previous SNV model and are not read.

Regenerate the template with `prismsnv get_template` and carry over your paths and values.

---

## 3. Internal Stages

1. Load and filter SNV matrix (`min_cnt`) and retain standard chromosomes; `n_top` only controls the top-SNV diagnostic stacked-bar plot.
2. Build `SNVPerturbationModel`: an RNA encoder and decoder, plus a low-rank SNV embedding and a bias-free projection into the RNA latent space.
3. Load the pretrained RNA backbone from `result_folder` when it is present; the encoder and decoder are then frozen.
4. Train the SNV embedding and projection, then save the model checkpoint.
5. Export latent-contribution ranking, cell-level scores, cell-type-level scores, and plots.

Additional notes:

- RNA input is auto-loaded from `result_folder/finetune_aligned.h5ad`.
- Training auto-detects `result_folder/rna_backbone_pretrained.pt`; when present, its `.genes.npy` sidecar is required to verify RNA feature order. Keep both pretraining outputs together. The RNA encoder and decoder are always frozen, so without a pretrained backbone they keep their random initialization. Run `prismsnv pre_train` first and use the same `result_folder` for both stages.
- The decoder's RNA batch embedding is initialized from the backbone when the backbone has one: it is copied directly when its shape matches, and when only the batch count differs, every batch starts from the mean pretrained embedding vector.
- The RNA batch column is `pre_train.training.batch_key` (default `batch`), and the decoder's batch embedding width follows `pre_train.training.batch_emb_dim` unless `snv_eff.batch_emb_dim` is set.
- If `eval_only=true`, a compatible versioned `snv_perturbation_model.pt` must already exist; see the evaluation contract below.
- The current standard-chromosome filter keeps human autosomes 1–22, X, and Y; mitochondrial and other contigs are excluded.
- Cells are clustered with Leiden on the encoder latent (`X_latent`) at `cluster_resolution`; the resulting labels are written to `obs[celltype_key]` and used for marker-gene identification and per-cell-type scoring.

### How the SNV Model Is Trained

The model assumes an additive latent structure: a cell's latent state is its
basal cell-state component plus the sum of per-SNV shift vectors, each scaled by
the cell's allele coefficient.

1. **Encode once.** The frozen RNA encoder maps every cell to its posterior mean latent `z_obs`; `log1p(total UMI)` is also computed for every cell.
2. **Coarse basal groups.** KMeans partitions training cells into up to `n_basal_clusters` coarse macro-lineages after residualizing `z_obs` against log-UMI. Each RNA batch and coarse-lineage combination defines a basal group, and the learned lineage assignments are applied to all cells.
3. **Basal target.** Within each basal group, a linear fit of `z_obs` on log-UMI is estimated from training cells. The regression target is `z_obs` minus the group mean and the log-UMI-dependent component. Groups with fewer than 20 training cells fall back to their RNA batch's mean, log-UMI mean, and slope. All estimates are fitted on training cells only.
4. **Allele coefficients.** Genotypes `+1` and `-1` are replaced by centered coefficients: `+1` becomes `+2 (1 - p)` and `-1` becomes `-2 p`, where `p` is the ALT fraction for that SNV in the cell's basal group, estimated on training cells only. A batch-level ALT fraction is used as fallback. A full `+1` ↔ `-1` flip always has magnitude 2.
5. **Loss.** Mean over cells of the squared L2 distance between the predicted and target latent shifts, plus `snv_l2_lambda` times the summed squared norms of all projected SNV vectors (ridge penalty).
6. **Optimization.** AdamW with learning rate `2e-3` and no weight decay, gradient clipping at norm 5.0, and a cosine learning-rate schedule. About 10% of the cells of each RNA batch are held out for validation (batch-stratified). The best-validation weights are always tracked and restored at the end. Early stopping works in two phases: before epoch `max(1, round(0.85 * num_epochs))` no patience is counted and only the best validation MSE is recorded; from that epoch on, an epoch counts as "bad" unless the validation MSE drops below the best value by a relative margin of `1e-5`, and training stops after 25 consecutive bad epochs. With the template `num_epochs: 100`, counting starts at epoch 85, so the 25-epoch patience cannot be reached and training runs for the full 100 epochs.

Only `snv_embedding` and `snv_proj` receive gradients.

### How SNVs Are Scored

- **Latent contribution.** `Latent_Contribution_Score` is the exact latent flip magnitude of an observed SNV, `2 × ‖W e_j‖₂`. It depends only on the SNV, not on the cell.
- **Counterfactual effect (abduction – action – prediction).** For each cell with an observed genotype `g` at locus `j`:
  - *Abduction:* the cell's non-genetic background is inferred from its observed latent `z` by subtracting the SNV-induced shifts.
  - *Action:* only allele `j` is flipped (`+1` ↔ `-1`), giving `z_alt = z - 2 × sign(g) × W e_j`, while the background, the RNA batch, and all other loci stay fixed.
  - *Prediction:* the frozen RNA decoder maps `z` and `z_alt` to expression means `mu_ref` and `mu_alt`.
- **Scores.** Both metrics are scale-invariant. `score_euclidean` is the relative Euclidean distance `‖mu_alt - mu_ref‖₂ / (‖mu_ref‖₂ + 1e-6)`. `score_cosine_distance` is the linearized cosine chord distance `sqrt(2 × max(1 - cosine_similarity(mu_ref, mu_alt), 0))`.
- **Aggregation.** Per-cell scores are exported for the top `top_k_attention` SNVs. Within each cell type (at least 20 cells), an SNV must have more than 20 observed `+1` cells and more than 20 observed `-1` cells; up to `top_k_attention` such SNVs are scored, and the cell-type score is the mean over the cells of that type with an observed genotype at the locus.

### Evaluation-only Checkpoint Contract

Set `snv_eff.eval_only: true` and run the same `prismsnv snv_effect` command.
This skips training and strictly loads the saved SNV model. A missing file,
legacy bare `state_dict`, unsupported checkpoint version, or incompatible
metadata raises an error; evaluation never falls back to training.

The current checkpoint format is `prismsnv.snv_perturbation`, version **1**
(independent of package version 0.1.0). It stores weights together with ordered
gene and SNV identifiers, the RNA batch key/category mapping, and model
dimensions. The weights include the training-derived per-batch statistics
(`batch_alt_fraction`, `batch_basal_latent`), so evaluation does not
re-estimate them. Evaluation aligns RNA genes to the saved gene order and
validates the remaining feature and batch contract. Keep the post-filter SNV
identities and order, batch mapping, `latent_dim`, `snv_emb_dim`, and
`batch_emb_dim` compatible with training. Changing `min_cnt` can change the
retained SNVs and cause validation to fail.

Evaluation uses metadata in the SNV checkpoint; it does not load a separate
RNA backbone or infer legacy metadata from `.snvs.npy`. Checkpoints written by
earlier SNV model architectures are rejected because their parameter set
differs from the current model; retrain them with the current code. Evaluation
preserves the checkpoint and its SNV-list sidecars, but regenerates score/plot
outputs in `result_folder`, potentially overwriting earlier scoring results.

---

## 4. Distributed Execution Notes

Pass `--n_gpu <N>` (where N > 1) to have the CLI automatically re-launch itself under `torchrun --standalone --nproc_per_node=N`. No manual `torchrun` invocation is needed. If the process is already running under a distributed launcher (i.e., `WORLD_SIZE > 1` or `LOCAL_RANK` is set), `--n_gpu` is ignored and the existing environment is used.

Behavior highlights:

- Automatic DDP initialization (NCCL backend)
- Rank 0 handles key logging and checkpoint persistence
- Synchronization barriers/object broadcasts keep scoring inputs consistent across ranks

---

## 5. Main Outputs

- `snv_perturbation_model.pt`
- `snv_perturbation_model.pt.snvs.npy` (ordered model input SNVs; training mode)
- `snv_perturbation_model.pt.final_snvs.npy` (final scored SNVs; training mode)
- `top_snv_attention.csv`
- `snv_perturbation_scores_by_cell.csv`
- `top_snv_attention_by_celltype.csv`
- `snv_perturbation_scores_by_celltype.csv`
- `snv_cooccurrence_dedup_removed.csv`
- `cell_cluster_marker_genes_top10.csv`
- `adata_rna_latent_labeled.h5ad`
- `cell_perturbation_scores.csv`
- `cell_perturbation/<celltype>_cell_perturbation.csv` for populated high/low perturbation cell lists
- `cell_perturbation_and_celltype_umap.pdf`

The historical `top_snv_attention*.csv` filenames are retained, but ranking
uses `Latent_Contribution_Score` (the latent flip magnitude defined above), not
`Attention_Score`. Score tables use the scale-invariant `score_euclidean`
(relative Euclidean distance) and `score_cosine_distance` (cosine chord
distance) between the expression profiles decoded from the observed and
allele-flipped states. See {doc}`outputs-and-faq` for the current columns.

---

## 6. Post-run Checks

At minimum, verify:

1. `snv_perturbation_model.pt` was created
2. `top_snv_attention.csv` is non-empty
3. score CSVs contain reasonable SNV/cell counts
4. cell-type score files and visualizations were generated
